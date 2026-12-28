"""Turn raw catastro buildings/parts into generator input for the Blender GN setup.

Output JSON (local metric coords, origin = region center):
  parts:    footprint polygons (CCW) with height/floors/roof info + per-edge eave flags
  segments: exposed facade runs (direction chosen so that the LEFT side is outward)
  buildings: per-building style parameters

--style <name>: styles/<name>.json, for the architecture; a layout made by scripts/layout.py brings its own outline and roofs.

Usage: python prep.py data/barajas_center.json <radius_m> data/input.json [offset_x offset_y] [--osm data/osm.json] [--ring 25] [--zones zones.geojson]
  --osm: an exposed facade only counts as a street front (doors, shops...) if an OSM street / path is nearby;
         otherwise it faces a private yard (windows only).
  --ring: metres of street around the selected buildings (the site box). Every building that reaches into it is
         generated too, so no street ends in blank walls; 0 = only the buildings inside the radius.
  --zones: styles drawn on a map, mixed along the borders (scripts/style_map.py). Outside the zones, the style of the file's
         "style_defaults" or --style.
  --block: a large place is planned whole and built in square blocks of about this size (metres), one Blender run each
         (scripts/blocks.py). The place then is the blocks within reach of the ring instead of one rectangle.
  --middle: metres of further blocks around those, planned the same but built without the closest level of detail.
"""
import sys, os, json, math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import facade, near

ARGS = [a for a in sys.argv[1:]]
OSM_PATH = None
if '--osm' in ARGS:
    i = ARGS.index('--osm'); OSM_PATH = ARGS[i + 1]; del ARGS[i:i + 2]
RING = 25.0
if '--ring' in ARGS:
    i = ARGS.index('--ring'); RING = float(ARGS[i + 1]); del ARGS[i:i + 2]
PRESET = {}
BLOCK, MIDDLE = 0.0, 0.0
if '--block' in ARGS:
    i = ARGS.index('--block'); BLOCK = float(ARGS[i + 1]); del ARGS[i:i + 2]
if '--middle' in ARGS:
    i = ARGS.index('--middle'); MIDDLE = float(ARGS[i + 1]); del ARGS[i:i + 2]
if '--style' in ARGS:
    import layout
    i = ARGS.index('--style'); PRESET = layout.load_style(ARGS[i + 1]); del ARGS[i:i + 2]
ZONES = None
if '--zones' in ARGS:
    import style_map
    i = ARGS.index('--zones'); ZONES = style_map.StyleMap.load(ARGS[i + 1], PRESET.get('name')); del ARGS[i:i + 2]
    PRESETS = {n: style_map.load_style(n) for n in ZONES.styles()}
    PRESET = dict(PRESETS.get(ZONES.defaults['style'], {}))
    if ZONES.lang:
        for q in [PRESET, *PRESETS.values()]:
            q['buildings'] = {**q.get('buildings', {}), 'lang': ZONES.lang}
LOOK = PRESET.get('buildings', {})
SRC, RADIUS, OUT = ARGS[0], float(ARGS[1]), ARGS[2]
OFFX, OFFY = (float(ARGS[3]), float(ARGS[4])) if len(ARGS) > 4 else (0.0, 0.0)
d = json.load(open(SRC))
CX, CY = d['center']
CX, CY = CX + OFFX, CY + OFFY      # optional shift of the selection centre (metres)

# OSM street lines (any highway=*), in the local frame of this region
STREET_LINES, STREET_NAMES, STREET_GRID = [], [], near.Grid(20.0)
if OSM_PATH:
    _o = json.load(open(OSM_PATH))
    _dx, _dy = _o['center_utm'][0] - CX, _o['center_utm'][1] - CY
    for w in _o['ways']:
        if 'highway' in w['tags'] and w['tags'].get('highway') not in ('steps',):
            pts = [(x + _dx, y + _dy) for x, y in w['pts']]
            STREET_LINES += list(zip(pts[:-1], pts[1:]))
            STREET_NAMES += [w['tags'].get('name', '')] * (len(pts) - 1)
    for (a, b), n in zip(STREET_LINES, STREET_NAMES):
        STREET_GRID.add((a, b, n), min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))


def _pseg(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)


def faces_street(s, e):
    """facade run s->e (left = outward): is there an OSM street/path within ~12 m in front of it?"""
    if not STREET_LINES:
        return True
    L = math.dist(s, e)
    nx, ny = -(e[1] - s[1]) / L, (e[0] - s[0]) / L
    for f in (0.25, 0.5, 0.75):
        p = (s[0] + (e[0] - s[0]) * f + nx * 3.0, s[1] + (e[1] - s[1]) * f + ny * 3.0)
        if any(_pseg(p, a, b) < 10.0 for a, b, _ in STREET_GRID.at(*p, 10.0)):
            return True
    return False


GROUND_H_RES = 3.5
GROUND_H_SHOP = 4.2
UPPER_H = 2.95


def area(poly):
    a = 0
    for i in range(len(poly)):
        x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % len(poly)]
        a += x0 * y1 - x1 * y0
    return a / 2


def clean(poly, dist=0.15, ang=4.0):
    """drop near-duplicate and near-collinear vertices (catastro is full of them)"""
    pts = [tuple(p) for p in poly]
    changed = True
    while changed and len(pts) > 3:
        changed = False
        out = []
        n = len(pts)
        for i in range(n):
            p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
            a = (p1[0] - p0[0], p1[1] - p0[1]); b = (p2[0] - p1[0], p2[1] - p1[1])
            la, lb = math.hypot(*a), math.hypot(*b)
            if la < dist:
                changed = True; continue
            cr = abs(a[0] * b[1] - a[1] * b[0]) / (la * lb + 1e-9)
            dot = a[0] * b[0] + a[1] * b[1]
            if cr < math.sin(math.radians(ang)) and dot > 0:
                changed = True; continue
            out.append(p1)
        if len(out) < 3:
            break
        pts = out
    return pts


def convex(poly, tol=0.02):
    n = len(poly)
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        cr = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
        l = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        if cr / (l + 1e-9) < -tol:
            return False
    return True


def inside(pt, poly):
    x, y = pt; c = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xi = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xi > x:
                c = not c
    return c


def bld_centroid(b):
    pts = [p for f in b['footprint'] for p in f['exterior']]
    return sum(p[0] for p in pts) / len(pts) - CX, sum(p[1] for p in pts) / len(pts) - CY


def plot_of(b):
    """what the rules of a style ask about a real building"""
    q = [clean(p['exterior']) for part in b['parts'] if part['floors_above'] > 0 for p in part['polys']]
    q = [r if area(r) > 0 else r[::-1] for r in q if len(r) > 2]
    return {'area': sum(area(r) for r in q), 'simple': bool(q) and all(convex(r) and len(r) <= 8 for r in q),
            'floors': max([part['floors_above'] for part in b['parts']] + [1])}


# ---------------------------------------------------------------- zones: a style for every building, and floors where the style decides them
own_look = {}
if ZONES:
    placed = style_map.Placed(ZONES, (CX, CY), d.get('crs', 'EPSG:25830'))
    count = {}
    for bi, b in enumerate(d['buildings']):
        if not any(p['floors_above'] > 0 for p in b['parts']):
            continue
        at = bld_centroid(b); z = placed.zone_of(b['ref'], *at); name = ZONES.name(z)
        own_look[bi] = {**PRESETS.get(name, {}).get('buildings', {}), 'zone': name}
        count[name] = count.get(name, 0) + 1
        if ZONES.heights_of(z) == 'style' and not b.get('style'):
            q = plot_of(b); had = q.pop('floors'); mix = placed.shares(*at)
            rng = {n: (facade.rule(PRESETS[n].get('buildings', {}), q) or {}).get('height') or [had, had] for n in {name, *mix} if n}
            if name:
                lo, hi = rng[name]
                want = lo + int(style_map.unit(b['ref'], 5) * (hi - lo + 1))
                t = 1 - max(mix.values())                               # inside a transition: towards the mean of what stands around
                want = want * (1 - t) + sum(w * (sum(rng[n]) / 2 if n else had) for n, w in mix.items()) * t
                for p in b['parts']:
                    if p['floors_above'] > 0:
                        p['floors_above'] = max(1, round(p['floors_above'] * want / had))
    print('styles by zone:', count)

# ---------------------------------------------------------------- all parts
allparts = []
for bi, b in enumerate(d['buildings']):
    for p in b['parts']:
        for q in p['polys']:
            poly = [(x - CX, y - CY) for x, y in q['exterior']]
            if not p.get('roof'):                                       # (the eaves of a given roof go by the number of the edge)
                poly = clean(poly)
            if len(poly) < 3 or abs(area(poly)) < 1.0:
                continue
            if area(poly) < 0:
                poly = poly[::-1]
            allparts.append({'b': bi, 'ref': b['ref'], 'floors': p['floors_above'], 'poly': poly, 'rf': p.get('roof'), 'role': p.get('role', 'main'),
                             'bbox': (min(x for x, _ in poly), min(y for _, y in poly),
                                      max(x for x, _ in poly), max(y for _, y in poly))})


PART_GRID = near.Grid(12.0)
for j, p in enumerate(allparts):
    PART_GRID.add(j, *p['bbox'])

# ---------------------------------------------------------------- selection + style
sel = {}
for bi, b in enumerate(d['buildings']):
    cx, cy = bld_centroid(b)
    if math.hypot(cx, cy) > RADIUS:
        continue
    if not any(p['floors_above'] > 0 for p in b['parts']):
        continue
    sel[bi] = b
_core = [] if 'site_box' in d else [p['bbox'] for p in allparts if p['b'] in sel and p['floors'] > 0]
SITE_BOX = d['site_box'] if 'site_box' in d else [math.floor(min(b[0] for b in _core) - RING), math.floor(min(b[1] for b in _core) - RING),
            math.ceil(max(b[2] for b in _core) + RING), math.ceil(max(b[3] for b in _core) + RING)]
SITE_CELLS = None
if RING > 0 and 'site_box' not in d:
    from shapely.geometry import Polygon, box
    _box = box(*SITE_BOX)
    if BLOCK:                                                           # the place is a set of blocks
        import blocks
        SITE_CELLS = blocks.cells([Polygon(p['poly']).buffer(0) for p in allparts if p['b'] in sel and p['floors'] > 0], BLOCK, RING, MIDDLE)
        _box = blocks.area(SITE_CELLS)
        SITE_BOX = [round(v) for v in _box.bounds]
        from shapely.prepared import prep as _prepared
        _box = _prepared(_box)
    for p in allparts:
        if p['b'] not in sel and p['floors'] > 0 and _box.intersects(Polygon(p['poly']).buffer(0)):
            sel[p['b']] = d['buildings'][p['b']]


styles, own_boxes = {}, {}
for p in allparts:
    own_boxes.setdefault(p['b'], []).append(p['bbox'])
for bi, b in sorted(sel.items(), key=lambda kv: kv[1]['ref']):
    boxes = own_boxes[bi]
    beside = {q['b'] for x0, y0, x1, y1 in boxes for q in (allparts[j] for j in PART_GRID.around(x0 - 4, y0 - 4, x1 + 4, y1 + 4)) if q['b'] in styles and
              q['bbox'][0] < x1 + 4 and q['bbox'][2] > x0 - 4 and q['bbox'][1] < y1 + 4 and q['bbox'][3] > y0 - 4}
    year = int(b['year'] or 1970)
    look = own_look.get(bi, LOOK)
    if not b['year'] and look.get('years'):                             # unknown: any year that suits the style
        year = facade.random.Random(b['ref'] + 'year').randint(*look['years'])
    st = facade.choose_style(b['ref'], year, b['use'] or '', max([p['floors_above'] for p in b['parts']] + [1]), [styles[n] for n in sorted(beside)], look, b.get('style'), plot_of(b))
    if 'zone' in look:
        st['zone'] = look['zone']
    st.update(year=year, use=b['use'] or '', ref=b['ref'])
    st.setdefault('ground_h', GROUND_H_SHOP if st['shops'] or st['family'] in ('eclectic', 'civic') else GROUND_H_RES)
    styles[bi] = st


def part_height(floors, st):
    return 0 if floors <= 0 else st['ground_h'] + (floors - 1) * st['upper_h']


# neighbour lookup: which part (other than self) contains a point
def lookup(pt, self_idx):
    best = None
    for j in PART_GRID.at(pt[0], pt[1], .1):
        if j == self_idx:
            continue
        q = allparts[j]
        x0, y0, x1, y1 = q['bbox']
        if not (x0 - .1 <= pt[0] <= x1 + .1 and y0 - .1 <= pt[1] <= y1 + .1):
            continue
        if inside(pt, q['poly']):
            if best is None or q['floors'] > allparts[best]['floors']:
                best = j
    return best


parts_out, segs_out = [], []
bid_map = {bi: k for k, bi in enumerate(sorted(sel))}
STEP, OFF = 0.25, 0.2

for idx, P in enumerate(allparts):
    if P['b'] not in sel or P['floors'] <= 0:
        continue
    st = styles[P['b']]
    H = part_height(P['floors'], st)
    poly = P['poly']
    n = len(poly)
    eaves, bare = [], []
    for i in range(n):
        a = poly[i]; b = poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        nx, ny = uy, -ux                       # outward (polygon is CCW)
        ns = max(1, int(L / STEP))
        cls = []
        for k in range(ns):
            t = (k + 0.5) / ns
            px, py = a[0] + dx * t + nx * OFF, a[1] + dy * t + ny * OFF
            j = lookup((px, py), idx)
            if j is None:
                cls.append(('open', 0, 0))
            else:
                Q = allparts[j]
                same = Q['b'] == P['b']
                qst = styles.get(Q['b'])
                qh = part_height(Q['floors'], qst) if qst else (0 if Q['floors'] <= 0 else GROUND_H_RES + (Q['floors'] - 1) * UPPER_H)
                if Q['floors'] <= 0:
                    cls.append(('patio' if same else 'open', 0, 0))
                elif qh >= H - 0.3:
                    cls.append(('covered', qh, 0))
                else:
                    cls.append(('same' if same else 'other', qh, Q['floors']))
        # runs
        runs = []
        for k, c in enumerate(cls):
            if runs and runs[-1][0] == c:
                runs[-1][2] = k + 1
            else:
                runs.append([c, k, k + 1])
        exposed_len = 0
        for (kind, z0, nf), k0, k1 in runs:
            t0, t1 = k0 / ns, k1 / ns
            if kind == 'covered':
                continue
            seg_len = (t1 - t0) * L
            if seg_len < 0.5:
                continue
            exposed_len += seg_len
            # LEFT side must be outward -> walk the CCW edge backwards
            s = (a[0] + dx * t1, a[1] + dy * t1); e = (a[0] + dx * t0, a[1] + dy * t0)
            segs_out.append({
                'start': s, 'end': e, 'z0': z0, 'z1': H, 'floors': P['floors'],
                'first_floor': 0 if z0 <= 0.01 else nf,
                'windows': 1 if kind in ('open', 'patio', 'same') else 0,
                'street': 1 if kind == 'open' and faces_street(s, e) else 0,
                'bid': bid_map[P['b']],
                'part': len(parts_out), 'edge': i, 'part_i': idx,
            })
        eaves.append(1 if exposed_len > 0.6 * L else 0); bare.append(exposed_len / L)
    roof, more = 0, {}
    if P['rf']:                                                         # the layout decided the roof
        rf = P['rf']
        roof, eaves = 1, list(rf['eaves'])
        more = {k: rf[k] for k in ('pitch', 'cap', 'over') if k in rf}
        if 'poly' in rf:
            more.update(roof_poly=[[x - CX, y - CY] for x, y in rf['poly']], roof_eave=rf['poly_eaves'])
    elif st['pitched'] and convex(poly) and n <= 8 and sum(eaves) >= 1 and abs(area(poly)) < 600:
        roof = 1
    parts_out.append({'poly': poly, 'height': H, 'floors': P['floors'], 'eave': eaves,
                      'roof': roof, 'bid': bid_map[P['b']], 'role': P['role'], 'bare': bare,
                      'pitch': st.get('pitch', 24), 'cap': st.get('cap', 2.6), 'over': st.get('over', .45), **more})



def street_name(s, e):
    """name of the closest street, shortened like on the tiles: CALLE PUERTO -> C/ PUERTO"""
    m = ((s[0] + e[0]) / 2, (s[1] + e[1]) / 2)
    close = [(_pseg(m, a, b), n) for a, b, n in STREET_GRID.at(*m, 25.0) if n]
    n = min(close)[1].upper() if close and min(close)[0] < 25 else ''
    if LOOK.get('lang', 'es') != 'es':
        return n[:24]
    for a, b in (('CALLE ', 'C/ '), ('PLAZA ', 'PL. '), ('AVENIDA ', 'AV. '), ('PASAJE ', 'PJE. ')):
        n = n.replace(a, b)
    return n if len(n) < 26 else n[:25].rsplit(' ', 1)[0]


END_GRID, OUT_GRID = near.Grid(4.0), near.Grid(12.0)
for g in segs_out:
    for a, b in ((g['start'], g['end']), (g['end'], g['start'])):
        END_GRID.add((g, a, b), *a)
for p in parts_out:
    OUT_GRID.add(p, min(x for x, _ in p['poly']), min(y for _, y in p['poly']), max(x for x, _ in p['poly']), max(y for _, y in p['poly']))


def inner_corner(g, p, tol=0.45):
    """does another exposed wall come out of the facade run g next to its end p (concave corner)?"""
    L = math.dist(g['start'], g['end'])
    n = (-(g['end'][1] - g['start'][1]) / L, (g['end'][0] - g['start'][0]) / L)
    for h, a, b in END_GRID.at(*p, tol):
        if h is g or h['z1'] < g['z0'] + 0.5 or h['z0'] > g['z1'] - 0.5:
            continue
        if math.dist(a, p) < tol and ((b[0] - a[0]) * n[0] + (b[1] - a[1]) * n[1]) > 0.3 * math.dist(a, b):
            return 1
    # a wall of a neighbour (covered or party wall) in front of the end counts too
    d = ((g['end'][0] - g['start'][0]) / L, (g['end'][1] - g['start'][1]) / L)
    s = -1 if p is g['start'] else 1
    q = (p[0] + n[0] * 0.5 + d[0] * s * 0.3, p[1] + n[1] * 0.5 + d[1] * s * 0.3)
    j = lookup(q, g['part_i'])
    return 1 if j is not None and allparts[j]['floors'] > g['first_floor'] else 0


def on_roof(g):
    """does the facade run rise out of a tiled roof (a lower part with a pitched roof right in front of it)?"""
    if g['z0'] < 0.5:
        return 0
    (ax, ay), (bx, by_) = g['start'], g['end']
    L = math.dist(g['start'], g['end'])
    for t in (0.2, 0.5, 0.8):
        q = (ax + (bx - ax) * t - (by_ - ay) / L * 0.4, ay + (by_ - ay) * t + (bx - ax) / L * 0.4)
        if any(p['roof'] and abs(p['height'] - g['z0']) < 1.2 and inside(q, p['poly']) for p in OUT_GRID.at(*q)):
            return 1
    return 0


# every window, door, moulding and ornament (scripts/facade.py)
fac = facade.Facades()
by_bid = {bid_map[bi]: st for bi, st in styles.items()}


def facing(s, e, st):
    """1 the run looks where the building looks (its street, by default), 0 a side, -1 the back"""
    if st.get('front') is None:
        return None
    c = math.cos(math.atan2(e[0] - s[0], -(e[1] - s[1])) - st['front'])
    return 1 if c > .7 else -1 if c < -.7 else 0


for si, g in enumerate(segs_out):
    (ax, ay), (bx, by_) = g['start'], g['end']
    L = math.dist(g['start'], g['end'])
    pt = parts_out[g['part']]
    run = {'sx': ax, 'sy': ay, 'dx': (bx - ax) / L, 'dy': (by_ - ay) / L, 'yaw': math.atan2(by_ - ay, bx - ax), 'L': L, 'z0': g['z0'], 'z1': g['z1'],
           'floors': g['floors'], 'ff': g['first_floor'], 'win': g['windows'], 'street': g['street'], 'bid': g['bid'], 'roof': pt['roof'],
           'eave': pt['eave'][g['edge']], 'gable': 1 - pt['eave'][g['edge']] if pt['roof'] else 0, 'seg': si, 'on_roof': on_roof(g),
           'pitch': pt['pitch'], 'cap': pt['cap'], 'over': pt['over'], 'part_role': pt['role'],
           'in_s': inner_corner(g, g['start']), 'in_e': inner_corner(g, g['end'])}
    st = by_bid[g['bid']]
    f = facing(g['start'], g['end'], st)
    run['front'] = run['street'] if f is None else f
    t = (st['door'][0] - CX - ax) * run['dx'] + (st['door'][1] - CY - ay) * run['dy'] if 'door' in st else L / 2
    run['door_u'] = t if .5 < t < L - .5 else None
    if st['family'] in facade.families.RUN and (run['on_roof'] or run['z0'] > .1 and st['family'] in facade.families.GABLE):
        run['win'] = 0                                                  # (behind the roof of a lower part)
    fac.run(run, st, street_name(g['start'], g['end']) or st['street'])
for i, pt in enumerate(parts_out):
    st = by_bid[pt['bid']]
    if pt['roof'] and st['family'] in facade.families.RUN:              # gables, whole edges
        R, E = pt.get('roof_poly', pt['poly']), pt.get('roof_eave', pt['eave'])
        for k, e in enumerate(E):
            b, a = R[k], R[(k + 1) % len(R)]; L = math.dist(a, b)
            m = ((a[0] + b[0]) / 2 - (b[1] - a[1]) / L * .3, (a[1] + b[1]) / 2 + (b[0] - a[0]) / L * .3)
            if not e and not any(q['height'] > pt['height'] - .1 and inside(m, q['poly']) for q in OUT_GRID.at(*m)):
                fac.edge({'sx': a[0], 'sy': a[1], 'dx': (b[0] - a[0]) / L, 'dy': (b[1] - a[1]) / L, 'yaw': math.atan2(b[1] - a[1], b[0] - a[0]), 'L': L, 'z1': pt['height'],
                          'pitch': pt['pitch'], 'over': pt['over'], 'bid': pt['bid'], 'seg': 1000 + i * 8 + k}, st)
    if not pt['roof']:
        fac.roof(pt['poly'], pt['height'], by_bid[pt['bid']], pt['bid'])
print('facades:', len(fac.openings), 'openings', len(fac.trims), 'mouldings', len(fac.decor), 'pieces of', len({d['k'] for d in fac.decor}), 'kinds')

bl_out = []
for bi in sorted(sel):
    st = dict(styles[bi]); st['bid'] = bid_map[bi]
    bl_out.append(st)

json.dump({'center_utm': [CX, CY], 'site_box': SITE_BOX, 'site_cells': SITE_CELLS, 'crs': d.get('crs', 'EPSG:25830'), 'style': PRESET, 'parts': parts_out, 'segments': segs_out,
           'buildings': bl_out, 'openings': fac.openings, 'trims': fac.trims, 'decor': fac.decor, 'shops': fac.shops}, open(OUT, 'w'), indent=1)
print('buildings', len(bl_out), 'parts', len(parts_out), 'segments', len(segs_out),
      'pitched', sum(p['roof'] for p in parts_out),
      'window segs', sum(s['windows'] for s in segs_out))
