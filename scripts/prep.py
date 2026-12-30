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
  --dem <file>: height of the ground ("-" for invented places). Every building then stands at the height of its street, with doors
         and shops at the pavement in front of them. Without it, buildings stand on the lowest ground around them.

Parts of real places may carry "map": {height, roof_height, roof_shape, roof_colour, colour} (metres; the values of OpenStreetMap)
and buildings "kind" and "name" (scripts/landmarks.py: churches, markets, town halls...).
"""

import sys, os, json, math, re
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clutter, facade, landmarks, near, roofs
from roofs import clean

ARGS = [a for a in sys.argv[1:]]
OSM_PATH = None
if '--osm' in ARGS:
    i = ARGS.index('--osm')
    OSM_PATH = ARGS[i + 1]
    del ARGS[i : i + 2]
RING = 25.0
if '--ring' in ARGS:
    i = ARGS.index('--ring')
    RING = float(ARGS[i + 1])
    del ARGS[i : i + 2]
DEM = None
if '--dem' in ARGS:
    i = ARGS.index('--dem')
    DEM = ARGS[i + 1]
    del ARGS[i : i + 2]
PRESET = {}
BLOCK, MIDDLE = 0.0, 0.0
if '--block' in ARGS:
    i = ARGS.index('--block')
    BLOCK = float(ARGS[i + 1])
    del ARGS[i : i + 2]
if '--middle' in ARGS:
    i = ARGS.index('--middle')
    MIDDLE = float(ARGS[i + 1])
    del ARGS[i : i + 2]
if '--style' in ARGS:
    import layout

    i = ARGS.index('--style')
    PRESET = layout.load_style(ARGS[i + 1])
    del ARGS[i : i + 2]
ZONES = None
if '--zones' in ARGS:
    import style_map

    i = ARGS.index('--zones')
    ZONES = style_map.StyleMap.load(ARGS[i + 1], PRESET.get('name'))
    del ARGS[i : i + 2]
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
CX, CY = CX + OFFX, CY + OFFY  # optional shift of the selection centre (metres)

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
    ax, ay = a
    bx, by = b
    px, py = p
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
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        a += x0 * y1 - x1 * y0
    return a / 2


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
    x, y = pt
    c = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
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
    return {
        'area': sum(area(r) for r in q),
        'simple': bool(q) and all(convex(r) and len(r) <= 8 for r in q),
        'floors': max([part['floors_above'] for part in b['parts']] + [1]),
    }


# ---------------------------------------------------------------- zones: a style for every building, and floors where the style decides them
own_look = {}
if ZONES:
    placed = style_map.Placed(ZONES, (CX, CY), d.get('crs', 'EPSG:25830'))
    count = {}
    for bi, b in enumerate(d['buildings']):
        if not any(p['floors_above'] > 0 for p in b['parts']):
            continue
        at = bld_centroid(b)
        z = placed.zone_of(b['ref'], *at)
        name = ZONES.name(z)
        own_look[bi] = {**PRESETS.get(name, {}).get('buildings', {}), 'zone': name}
        count[name] = count.get(name, 0) + 1
        if ZONES.heights_of(z) == 'style' and not b.get('style'):
            q = plot_of(b)
            had = q.pop('floors')
            mix = placed.shares(*at)
            rng = {
                n: (facade.rule(PRESETS[n].get('buildings', {}), q) or {}).get('height') or [had, had]
                for n in {name, *mix}
                if n
            }
            if name:
                lo, hi = rng[name]
                want = lo + int(style_map.unit(b['ref'], 5) * (hi - lo + 1))
                t = 1 - max(mix.values())  # inside a transition: towards the mean of what stands around
                want = want * (1 - t) + sum(w * (sum(rng[n]) / 2 if n else had) for n, w in mix.items()) * t
                for p in b['parts']:
                    if p['floors_above'] > 0:
                        p['floors_above'] = max(1, round(p['floors_above'] * want / had))
    print('styles by zone:', count)


# ---------------------------------------------------------------- all parts
def street_near(p):
    """1 where a seam in the wall would be seen"""
    return 1.0 if STREET_LINES and any(_pseg(p, a, b) < 12 for a, b, _ in STREET_GRID.at(*p, 12.0)) else 0.2


def outlines(q):
    """a polygon of the map as rings without holes: one with courtyards becomes touching pieces, whose walls inside vanish"""
    ring = [(x - CX, y - CY) for x, y in q['exterior']]
    holes = [clean([(x - CX, y - CY) for x, y in h]) for h in q.get('holes', q.get('interiors', [])) if len(h) > 3]
    holes = [h for h in holes if len(h) > 2 and abs(area(h)) > 3.0]
    if not holes:
        return [ring]
    P = Polygon(clean(ring), holes).buffer(0)
    P = max(getattr(P, 'geoms', [P]), key=lambda g: g.area)
    corners = [Point(c) for c in P.exterior.coords]
    return [
        list(g.exterior.coords)[:-1]
        for g in roofs.split_holes(
            P, lambda c: 0.0 if min(Point(c).distance(k) for k in corners) < 0.3 else street_near(c)
        )
    ]


core = {bi for bi, b in enumerate(d['buildings']) if math.hypot(*bld_centroid(b)) < RADIUS + 60 + MIDDLE + 2 * BLOCK}
designed = {
    bi: landmarks.design({**d['buildings'][bi], 'landmark': LOOK.get('landmarks')}, (CX, CY), STREET_LINES)
    for bi in core
    if d['buildings'][bi].get('kind')
}
allparts = []
for bi, b in enumerate(d['buildings']):
    if designed.get(bi):
        b['parts'], b['style'] = designed[bi]['parts'], {**designed[bi]['style'], **(b.get('style') or {})}
    for p in b['parts']:
        for q in p['polys']:
            for poly in (
                [[(x - CX, y - CY) for x, y in q['exterior']]] if p.get('roof') or bi not in core else outlines(q)
            ):
                if not p.get('roof'):  # (the eaves of a given roof go by the number of the edge)
                    poly = clean(poly)
                if len(poly) < 3 or abs(area(poly)) < 1.0:
                    continue
                if not p.get('roof') and bi in core:  # spikes and slits: neither walls nor roofs can follow them
                    whole = Polygon(poly).buffer(0)
                    solid = max(landmarks.polygons(landmarks.sound(whole, 0.3)), key=lambda g: g.area, default=None)
                    if (
                        solid is not None
                        and not solid.interiors
                        and 0.02 < abs(Polygon(poly).area - solid.area) < 0.3 * solid.area
                    ):
                        poly = clean(list(solid.exterior.coords)[:-1])
                if area(poly) < 0:
                    poly = poly[::-1]
                allparts.append(
                    {
                        'b': bi,
                        'ref': b['ref'],
                        'floors': p['floors_above'],
                        'poly': poly,
                        'rf': p.get('roof'),
                        'role': p.get('role', 'main'),
                        'map': p.get('map') or {},
                        'bbox': (
                            min(x for x, _ in poly),
                            min(y for _, y in poly),
                            max(x for x, _ in poly),
                            max(y for _, y in poly),
                        ),
                    }
                )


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
SITE_BOX = (
    d['site_box']
    if 'site_box' in d
    else [
        math.floor(min(b[0] for b in _core) - RING),
        math.floor(min(b[1] for b in _core) - RING),
        math.ceil(max(b[2] for b in _core) + RING),
        math.ceil(max(b[3] for b in _core) + RING),
    ]
)
SITE_CELLS = None
if RING > 0 and 'site_box' not in d:
    _box = box(*SITE_BOX)
    if BLOCK:  # the place is a set of blocks
        import blocks

        SITE_CELLS = blocks.cells(
            [Polygon(p['poly']).buffer(0) for p in allparts if p['b'] in sel and p['floors'] > 0], BLOCK, RING, MIDDLE
        )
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
    beside = {
        q['b']
        for x0, y0, x1, y1 in boxes
        for q in (allparts[j] for j in PART_GRID.around(x0 - 4, y0 - 4, x1 + 4, y1 + 4))
        if q['b'] in styles
        and q['bbox'][0] < x1 + 4
        and q['bbox'][2] > x0 - 4
        and q['bbox'][1] < y1 + 4
        and q['bbox'][3] > y0 - 4
    }
    year = int(b['year'] or 1970)
    look = own_look.get(bi, LOOK)
    if not b['year'] and look.get('years'):  # unknown: any year that suits the style
        year = facade.random.Random(b['ref'] + 'year').randint(*look['years'])
    st = facade.choose_style(
        b['ref'],
        year,
        b['use'] or '',
        max([p['floors_above'] for p in b['parts']] + [1]),
        [styles[n] for n in sorted(beside)],
        look,
        b.get('style'),
        plot_of(b),
    )
    if 'zone' in look:
        st['zone'] = look['zone']
    st.update(year=year, use=b['use'] or '', ref=b['ref'])
    street = (PRESETS.get(look['zone'], {}) if ZONES and 'zone' in look else PRESET).get('street', {})
    st.update({k: clutter.amount(street, k) for k in ('graffiti', 'bills')})
    st.setdefault('ground_h', GROUND_H_SHOP if st['shops'] or st['family'] in ('eclectic', 'civic') else GROUND_H_RES)
    styles[bi] = st


def fit_storeys(bi, st):
    """mapped heights: the storeys of the tallest part that has one become a little higher or lower"""
    q = [P for P in allparts if P['b'] == bi and P['floors'] > 1 and P['map'].get('height') and P['role'] == 'main']
    if q and st['family'] not in landmarks.FAMILIES:
        P = max(q, key=lambda P: P['map']['height'])
        wall = P['map']['height'] - (
            P['map'].get('roof_height') or (1.0 if st['pitched'] and P['map'].get('roof_shape') != 'flat' else 0)
        )
        k = (wall - st['ground_h']) / (P['floors'] - 1) / st['upper_h']
        st['upper_h'] = round(st['upper_h'] * min(max(k, 0.88), 1.22), 1)


for bi, st in styles.items():
    fit_storeys(bi, st)


def part_height(P):
    """height of the walls above the ground floor"""
    st = styles.get(P['b'])
    if P['floors'] <= 0:
        return 0
    if P['map'].get('wall'):  # (decided by landmarks.py)
        return P['map']['wall']
    return st['ground_h'] + (P['floors'] - 1) * st['upper_h'] if st else GROUND_H_RES + (P['floors'] - 1) * UPPER_H


for P in allparts:
    P['H'] = part_height(P)
by_building = {}
for i, P in enumerate(allparts):
    by_building.setdefault(P['b'], []).append(i)

# ---------------------------------------------------------------- the ground: every building stands at the height of its street
GROUND, SW = None, 0.0
if DEM:
    import ground

    dem_at = ground.sampler(
        _o if OSM_PATH else {}, DEM, (CX, CY), SITE_BOX, blocks.area(SITE_CELLS) if SITE_CELLS else None
    )
    Z0 = round(dem_at(0.0, 0.0), 2)
    GROUND = lambda x, y: dem_at(x, y) - Z0


def pavement(bi):
    """height of the pavement over the ground, as in prep_site.py"""
    name = styles[bi].get('zone') if bi in styles else None
    look = PRESETS.get(name, {}) if ZONES and name else PRESET
    return 0.15 if look.get('street', {}).get('sidewalk', 5) else 0.04


def along(s, e, step=1.0, out=0.6):
    """ground in front of the wall s -> e (left = outside), at every metre"""
    L = math.dist(s, e)
    n = max(1, round(L / step))
    ux, uy = (e[0] - s[0]) / L, (e[1] - s[1]) / L
    return [GROUND(s[0] + ux * L * k / n - uy * out, s[1] + uy * L * k / n + ux * out) for k in range(n + 1)]


DEEP = 9.0  # metres that a building may reach below its street
base = {}


def set_bases():
    """the high end of the street front decides, so that nothing sinks; on level ground the lowest point, as without --dem"""
    for bi, idx in by_building.items():
        P = [allparts[i] for i in idx if allparts[i]['floors'] > 0]
        if not P or not any(
            q['bbox'][0] < SITE_BOX[2] + 30
            and q['bbox'][2] > SITE_BOX[0] - 30
            and q['bbox'][1] < SITE_BOX[3] + 30
            and q['bbox'][3] > SITE_BOX[1] - 30
            for q in P
        ):
            continue
        round_, front = [], []
        for q in P:
            r = q['poly']
            for k in range(len(r)):
                a, b = r[(k + 1) % len(r)], r[k]
                if math.dist(a, b) < 0.3:
                    continue
                z = along(a, b)
                round_ += z
                if (
                    bi in styles
                    and math.dist(a, b) > 1.5
                    and faces_street(a, b)
                    and lookup(
                        (
                            (a[0] + b[0]) / 2 - (b[1] - a[1]) / math.dist(a, b) * 0.4,
                            (a[1] + b[1]) / 2 + (b[0] - a[0]) / math.dist(a, b) * 0.4,
                        ),
                        None,
                    )
                    is None
                ):
                    front += z
        lo = min(round_)
        hi = max(front or round_)
        sw = pavement(bi)
        base[bi] = lo + sw if hi - lo < 0.4 else min(hi - 0.30, lo + DEEP) + sw
        if bi in styles:
            styles[bi]['base'] = round(base[bi], 3)
            styles[bi]['found'] = round(base[bi] - lo + 1.2, 2)


def over(j, bi):
    """height of the walls of part j above the ground floor of the building bi"""
    Q = allparts[j]
    return (
        Q['H'] + base.get(Q['b'], 0.0) - base.get(bi, 0.0)
        if Q['b'] != bi and Q['floors'] > 0 and Q['b'] in base and bi in base
        else Q['H']
    )


# neighbour lookup: which part (other than self) contains a point
def lookup(pt, self_idx):
    best = None
    for j in PART_GRID.at(pt[0], pt[1], 0.1):
        if j == self_idx:
            continue
        q = allparts[j]
        x0, y0, x1, y1 = q['bbox']
        if not (x0 - 0.1 <= pt[0] <= x1 + 0.1 and y0 - 0.1 <= pt[1] <= y1 + 0.1):
            continue
        if inside(pt, q['poly']):
            if best is None or q['H'] > allparts[best]['H']:
                best = j
    return best


if GROUND:
    set_bases()


parts_out, segs_out = [], []
bid_map = {bi: k for k, bi in enumerate(sorted(sel))}
STEP, OFF = 0.25, 0.2

for idx, P in enumerate(allparts):
    if P['b'] not in sel or P['floors'] <= 0:
        continue
    st = styles[P['b']]
    H = P['H']
    poly = P['poly']
    n = len(poly)
    eaves, bare = [], []
    for i in range(n):
        a = poly[i]
        b = poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy)
        ux, uy = dx / L, dy / L
        nx, ny = uy, -ux  # outward (polygon is CCW)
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
                qh = round(over(j, P['b']), 2)
                if Q['floors'] <= 0 or qh < 0.3:
                    cls.append(('patio' if same else 'open', 0, 0))
                elif qh >= H - 0.3:
                    cls.append(('covered', qh, 0))
                else:
                    ff = Q['floors'] if same else 1 + max(0, math.ceil((qh - st['ground_h'] - 0.3) / st['upper_h']))
                    cls.append(('same' if same else 'other', qh, ff))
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
            s = (a[0] + dx * t1, a[1] + dy * t1)
            e = (a[0] + dx * t0, a[1] + dy * t0)
            segs_out.append(
                {
                    'start': s,
                    'end': e,
                    'z0': z0,
                    'z1': H,
                    'floors': P['floors'],
                    'first_floor': 0 if z0 <= 0.01 else nf,
                    'windows': 1 if kind in ('open', 'patio', 'same') else 0,
                    'street': 1 if kind == 'open' and faces_street(s, e) else 0,
                    'bid': bid_map[P['b']],
                    'part': len(parts_out),
                    'edge': i,
                    'part_i': idx,
                }
            )
        eaves.append(1 if exposed_len > 0.6 * L else 0)
        bare.append(exposed_len / L)
    roof, more = 0, {}
    if P['rf']:  # the layout decided the roof
        rf = P['rf']
        roof, eaves = 1, list(rf['eaves'])
        more = {k: rf[k] for k in ('pitch', 'cap', 'over') if k in rf}
        if 'poly' in rf:
            more.update(roof_poly=[[x - CX, y - CY] for x, y in rf['poly']], roof_eave=rf['poly_eaves'])
    P['out'] = len(parts_out)
    parts_out.append(
        {
            'poly': poly,
            'height': H,
            'floors': P['floors'],
            'eave': eaves,
            'roof': roof,
            'bid': bid_map[P['b']],
            'role': P['role'],
            'bare': bare,
            'pitch': st.get('pitch', 24),
            'cap': st.get('cap', 2.6),
            'over': st.get('over', 0.45),
            **more,
        }
    )


# ---------------------------------------------------------------- tiled roofs over any outline (scripts/roofs.py)
def beside(ring, k, group):
    """what stands along an edge of a roof: shares of nothing, a lower part of the same building, a lower neighbour, something higher"""
    a, b = ring[k], ring[(k + 1) % len(ring)]
    L = math.dist(a, b)
    n = max(1, int(L / 0.5))
    c = {'open': 0, 'same': 0, 'other': 0, 'high': 0}
    P = allparts[group[0]]
    for i in range(n):
        t = (i + 0.5) / n
        q = a[0] + (b[0] - a[0]) * t + (b[1] - a[1]) / L * 0.25, a[1] + (b[1] - a[1]) * t - (b[0] - a[0]) / L * 0.25
        j = lookup(q, None)
        if j is None or j in group or allparts[j]['floors'] <= 0:
            c['open'] += 1 / n
        elif over(j, P['b']) > P['H'] - 0.3:
            c['high'] += 1 / n
        else:
            c['same' if allparts[j]['b'] == P['b'] else 'other'] += 1 / n
    return c


COVERS = {
    'roof_tiles': 0,
    'tile': 0,
    'tiles': 0,
    'clay': 0,
    'slate': 2,
    'stone': 3,
    'metal': 6,
    'metal_sheet': 6,
    'zinc': 6,
    'copper': 6,
    'lead': 6,
    'tin': 6,
    'wood': 4,
    'thatch': 5,
}
NAMED = {
    'grey': '#808080',
    'gray': '#808080',
    'black': '#202020',
    'darkgrey': '#404040',
    'dimgray': '#606060',
    'silver': '#c0c0c0',
    'white': '#ffffff',
}


def roof_cover(P):
    """the tiles of a part: what the map says about the material, or slates when it says grey; None = as the style wants"""
    m = P['map']
    c = (m.get('roof_colour') or '').lower()
    c = NAMED.get(c, c)
    k = COVERS.get((m.get('roof_material') or '').lower())
    if k is None and re.fullmatch('#[0-9a-f]{6}', c):
        r, g, b = (int(c[i : i + 2], 16) for i in (1, 3, 5))
        k = 2 if max(r, g, b) - min(r, g, b) < 28 and max(r, g, b) < 170 else None
    return k


def tiled(P):
    """does the part get tiles or slates? The map wins over the style"""
    st = styles[P['b']]
    if P['rf'] or P['floors'] <= 0:
        return None
    shape = P['map'].get('roof_shape') or ''
    if shape == 'flat':
        return None
    return (shape or 'any') if shape or st['pitched'] else None


def cover(group, shape):
    """the roof over parts of one building that end at the same height"""
    P = allparts[group[0]]
    st = styles[P['b']]
    H = P['H']
    G = unary_union([Polygon(allparts[i]['poly']).buffer(0.03, join_style='mitre') for i in group]).buffer(
        -0.03, join_style='mitre'
    )
    rows = []
    for g in getattr(G, 'geoms', [G]):
        if g.area < 9:
            continue
        rings = [clean(list(r.coords)[:-1]) for r in [g.exterior, *g.interiors]]
        rings = [r if (area(r) > 0) == (i == 0) else r[::-1] for i, r in enumerate(rings) if len(r) > 2]
        near = [[beside(r, k, group) for k in range(len(r))] for r in rings]
        ev = [[int(c['open'] + c['same'] > 0.5) for c in q] for q in near]
        if not any(map(any, ev)):
            continue
        ev[0] = roofs.gable_edges(rings[0], ev[0], None if shape == 'any' else shape)
        if not any(map(any, ev)):
            continue
        o = st.get('over', 0.45)
        x0, y0, x1, y1 = g.bounds
        walls = [
            Polygon(q['poly'])
            for j, q in ((j, allparts[j]) for j in PART_GRID.around(x0 - 1, y0 - 1, x1 + 1, y1 + 1))
            if j not in group
            and q['floors'] > 0
            and q['bbox'][0] < x1 + 1
            and q['bbox'][2] > x0 - 1
            and q['bbox'][1] < y1 + 1
            and q['bbox'][3] > y0 - 1
            and (q['b'] != P['b'] or q['H'] > H - 0.3)
        ]
        free = g.union(g.buffer(o + 0.1, join_style='mitre').difference(unary_union(walls))) if walls else None
        if free is not None and free.geom_type != 'Polygon':
            free = max(free.geoms, key=lambda q: q.area)
        cap = P['map'].get('cap') or max(st.get('cap', 0), 6.2)
        r = roofs.roof(
            rings, ev, st.get('pitch', 24), o, cap, 'mansard' if shape in ('mansard', 'gambrel') else shape, free
        )
        if not r:
            print('no roof for', P['ref'], round(g.area), 'm2')
            continue
        want = P['map'].get('roof_height')
        k = min(max(want / r['top'], 0.4), 5.0) if want and r['top'] > 0.3 else 1.0
        faces = [
            {'poly': [[round(x, 3), round(y, 3), round(z * k + 0.06, 3)] for x, y, z in f['poly']], 'kind': f['kind']}
            for f in r['faces']
        ]
        rows.append(
            {
                'bid': bid_map[P['b']],
                'parts': [allparts[i]['out'] for i in group],
                'base': round(H, 3),
                'mat': next(
                    (m for m in (roof_cover(allparts[i]) for i in group) if m is not None), st.get('roof_mat', -1)
                ),
                'over': r['over'],
                'top': round(r['top'] * k, 3),
                'pitch': st.get('pitch', 24)
                if k == 1
                else round(math.degrees(math.atan(math.tan(math.radians(st.get('pitch', 24))) * k)), 1),
                'eaves': [
                    [*r_[i], *r_[(i + 1) % len(r_)]]
                    for r_, w_ in zip(r['rings'], r['eaves'])
                    for i in range(len(r_))
                    if w_[i]
                ],
                'ends': [
                    [*r_[i], *r_[(i + 1) % len(r_)]]
                    for r_, w_ in zip(r['rings'], r['eaves'])
                    for i in range(len(r_))
                    if not w_[i]
                ],
                'faces': faces,
            }
        )
    return rows


roofs_out = []
groups = {}
for i, P in enumerate(allparts):
    if 'out' in P and tiled(P):
        groups.setdefault((P['b'], round(P['H'], 1), tiled(P), P['role']), []).append(i)
for key, group in groups.items():
    rows = cover(group, key[2])
    roofs_out += rows
    for i in group:  # a part is under one of the roofs or stays flat
        pt = parts_out[allparts[i]['out']]
        c = Polygon(pt['poly']).representative_point()
        mine_ = [
            r for r in rows if any(Polygon([v[:2] for v in f['poly']]).buffer(0.01).contains(c) for f in r['faces'])
        ]
        if mine_:
            pt.update(roof=1, planned=1, pitch=mine_[0]['pitch'], over=mine_[0]['over'], cap=9)
            for k in range(len(pt['poly'])):
                a, b = pt['poly'][k], pt['poly'][(k + 1) % len(pt['poly'])]
                m = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                t = math.atan2(b[1] - a[1], b[0] - a[0])
                pt['eave'][k] = int(
                    any(
                        LineString([e[:2], e[2:]]).distance(m) < 0.25
                        and abs(math.sin(math.atan2(e[3] - e[1], e[2] - e[0]) - t)) < 0.15
                        for e in mine_[0]['eaves']
                    )
                )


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
    OUT_GRID.add(
        p,
        min(x for x, _ in p['poly']),
        min(y for _, y in p['poly']),
        max(x for x, _ in p['poly']),
        max(y for _, y in p['poly']),
    )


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
base_of = {bid_map[bi]: z for bi, z in base.items() if bi in bid_map}
pavement_of = {bid_map[bi]: pavement(bi) for bi in styles}


def facing(s, e, st):
    """1 the run looks where the building looks (its street, by default), 0 a side, -1 the back"""
    if st.get('front') is None:
        return None
    c = math.cos(math.atan2(e[0] - s[0], -(e[1] - s[1])) - st['front'])
    return 1 if c > 0.7 else -1 if c < -0.7 else 0


for si, g in enumerate(segs_out):
    (ax, ay), (bx, by_) = g['start'], g['end']
    L = math.dist(g['start'], g['end'])
    pt = parts_out[g['part']]
    run = {
        'sx': ax,
        'sy': ay,
        'dx': (bx - ax) / L,
        'dy': (by_ - ay) / L,
        'yaw': math.atan2(by_ - ay, bx - ax),
        'L': L,
        'z0': g['z0'],
        'z1': g['z1'],
        'floors': g['floors'],
        'ff': g['first_floor'],
        'win': g['windows'],
        'street': g['street'],
        'bid': g['bid'],
        'roof': pt['roof'],
        'eave': pt['eave'][g['edge']],
        'gable': 1 - pt['eave'][g['edge']] if pt['roof'] else 0,
        'seg': si,
        'on_roof': on_roof(g),
        'pitch': pt['pitch'],
        'cap': pt['cap'],
        'over': pt['over'],
        'part_role': pt['role'],
        'poly': pt['poly'],
        'gz': [round(z + pavement_of[g['bid']] - base_of[g['bid']], 3) for z in along(g['start'], g['end'])]
        if GROUND and g['z0'] <= 0.01 and g['bid'] in base_of
        else None,
        'in_s': inner_corner(g, g['start']),
        'in_e': inner_corner(g, g['end']),
    }
    st = by_bid[g['bid']]
    f = facing(g['start'], g['end'], st)
    run['front'] = run['street'] if f is None else f
    t = (st['door'][0] - CX - ax) * run['dx'] + (st['door'][1] - CY - ay) * run['dy'] if 'door' in st else L / 2
    run['door_u'] = t if 0.5 < t < L - 0.5 else None
    if st['family'] in facade.families.RUN and (
        run['on_roof'] or run['z0'] > 0.1 and st['family'] in facade.families.GABLE
    ):
        run['win'] = 0  # (behind the roof of a lower part)
    fac.run(run, st, street_name(g['start'], g['end']) or st['street'])
for i, pt in enumerate(parts_out):
    st = by_bid[pt['bid']]
    if pt['roof'] and not pt.get('planned') and st['family'] in facade.families.RUN:  # gables, whole edges
        R, E = pt.get('roof_poly', pt['poly']), pt.get('roof_eave', pt['eave'])
        for k, e in enumerate(E):
            b, a = R[k], R[(k + 1) % len(R)]
            L = math.dist(a, b)
            m = ((a[0] + b[0]) / 2 - (b[1] - a[1]) / L * 0.3, (a[1] + b[1]) / 2 + (b[0] - a[0]) / L * 0.3)
            if not e and not any(q['height'] > pt['height'] - 0.1 and inside(m, q['poly']) for q in OUT_GRID.at(*m)):
                fac.edge(
                    {
                        'sx': a[0],
                        'sy': a[1],
                        'dx': (b[0] - a[0]) / L,
                        'dy': (b[1] - a[1]) / L,
                        'yaw': math.atan2(b[1] - a[1], b[0] - a[0]),
                        'L': L,
                        'z1': pt['height'],
                        'pitch': pt['pitch'],
                        'over': pt['over'],
                        'bid': pt['bid'],
                        'seg': 1000 + i * 8 + k,
                    },
                    st,
                )
    if not pt['roof']:
        if by_bid[pt['bid']]['family'] not in landmarks.FAMILIES and pt['role'] != 'tower':
            fac.roof(pt['poly'], pt['height'], by_bid[pt['bid']], pt['bid'])
for bid, st in by_bid.items():
    if st.get('tops') or st.get('spires'):
        fac.tops(st, bid, (CX, CY), lambda x, y: allparts[lookup((x, y), None)]['H'])
for i, r in enumerate(roofs_out):
    st = by_bid[r['bid']]
    fac.on_tiles(r, st, i)
    if st['family'] in facade.families.RUN:
        for ax, ay, bx, by_ in r['ends']:  # the gables of a simple roof: a slope on both sides
            L = math.dist((ax, ay), (bx, by_))
            u = (bx - ax) / L, (by_ - ay) / L
            side = lambda x, y: any(
                min(math.dist((x, y), e[:2]), math.dist((x, y), e[2:])) < 0.3
                and abs((e[2] - e[0]) * u[0] + (e[3] - e[1]) * u[1]) < 0.12 * math.dist(e[:2], e[2:])
                for e in r['eaves']
            )
            q = ((ax + bx) / 2 + u[1] * 0.3, (ay + by_) / 2 - u[0] * 0.3)
            if (
                side(ax, ay)
                and side(bx, by_)
                and L / 2 * math.tan(math.radians(r['pitch'])) < r['top'] + 0.1
                and lookup(q, None) is None
            ):
                fac.edge(
                    {
                        'sx': bx,
                        'sy': by_,
                        'dx': -u[0],
                        'dy': -u[1],
                        'yaw': math.atan2(-u[1], -u[0]),
                        'L': L,
                        'z1': r['base'],
                        'pitch': r['pitch'],
                        'over': r['over'],
                        'bid': r['bid'],
                        'seg': 90000 + i,
                    },
                    st,
                )
print(
    'facades:',
    len(fac.openings),
    'openings',
    len(fac.trims),
    'mouldings',
    len(fac.decor),
    'pieces of',
    len({d['k'] for d in fac.decor}),
    'kinds',
)

bl_out = []
for bi in sorted(sel):
    st = dict(styles[bi])
    st['bid'] = bid_map[bi]
    bl_out.append(st)

json.dump(
    {
        'center_utm': [CX, CY],
        'site_box': SITE_BOX,
        'site_cells': SITE_CELLS,
        'crs': d.get('crs', 'EPSG:25830'),
        'style': PRESET,
        'parts': parts_out,
        'roofs': roofs_out,
        'segments': segs_out,
        'buildings': bl_out,
        'openings': fac.openings,
        'trims': fac.trims,
        'decor': fac.decor,
        'shops': fac.shops,
    },
    open(OUT, 'w'),
    indent=1,
)
print(
    'roofs',
    len(roofs_out),
    'faces',
    sum(len(r['faces']) for r in roofs_out),
    'bases',
    f'{min(base.values()):.1f}..{max(base.values()):.1f}' if base else '-',
)
print(
    'buildings',
    len(bl_out),
    'parts',
    len(parts_out),
    'segments',
    len(segs_out),
    'pitched',
    sum(p['roof'] for p in parts_out),
    'window segs',
    sum(s['windows'] for s in segs_out),
)
