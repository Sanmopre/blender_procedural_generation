"""Turn raw catastro buildings/parts into generator input for the Blender GN setup.

Output JSON (local metric coords, origin = region center):
  parts:    footprint polygons (CCW) with height/floors/roof info + per-edge eave flags
  segments: exposed facade runs (direction chosen so that the LEFT side is outward)
  buildings: per-building style parameters

Usage: python prep.py data/barajas_center.json <radius_m> data/input.json [offset_x offset_y] [--osm data/osm.json]
  --osm: an exposed facade only counts as a street front (doors, shops...) if an OSM street / path is nearby;
         otherwise it faces a private yard (windows only).
"""
import sys, json, math, hashlib

ARGS = [a for a in sys.argv[1:]]
OSM_PATH = None
if '--osm' in ARGS:
    i = ARGS.index('--osm'); OSM_PATH = ARGS[i + 1]; del ARGS[i:i + 2]
SRC, RADIUS, OUT = ARGS[0], float(ARGS[1]), ARGS[2]
OFFX, OFFY = (float(ARGS[3]), float(ARGS[4])) if len(ARGS) > 4 else (0.0, 0.0)
d = json.load(open(SRC))
CX, CY = d['center']
CX, CY = CX + OFFX, CY + OFFY      # optional shift of the selection centre (metres)

# OSM street lines (any highway=*), in the local frame of this region
STREET_LINES = []
if OSM_PATH:
    _o = json.load(open(OSM_PATH))
    _dx, _dy = _o['center_utm'][0] - CX, _o['center_utm'][1] - CY
    for w in _o['ways']:
        if 'highway' in w['tags'] and w['tags'].get('highway') not in ('steps',):
            pts = [(x + _dx, y + _dy) for x, y in w['pts']]
            STREET_LINES += list(zip(pts[:-1], pts[1:]))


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
        if min(_pseg(p, a, b) for a, b in STREET_LINES) < 10.0:
            return True
    return False


GROUND_H_RES = 3.3
GROUND_H_SHOP = 3.9
UPPER_H = 2.95


def h01(*keys):
    s = '|'.join(str(k) for k in keys).encode()
    return int(hashlib.md5(s).hexdigest()[:8], 16) / 0xFFFFFFFF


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


# ---------------------------------------------------------------- all parts
allparts = []
for bi, b in enumerate(d['buildings']):
    for p in b['parts']:
        for q in p['polys']:
            poly = [(x - CX, y - CY) for x, y in q['exterior']]
            poly = clean(poly)
            if len(poly) < 3 or abs(area(poly)) < 1.0:
                continue
            if area(poly) < 0:
                poly = poly[::-1]
            allparts.append({'b': bi, 'ref': b['ref'], 'floors': p['floors_above'], 'poly': poly,
                             'bbox': (min(x for x, _ in poly), min(y for _, y in poly),
                                      max(x for x, _ in poly), max(y for _, y in poly))})


def bld_centroid(b):
    pts = [p for f in b['footprint'] for p in f['exterior']]
    return sum(p[0] for p in pts) / len(pts) - CX, sum(p[1] for p in pts) / len(pts) - CY


# ---------------------------------------------------------------- selection + style
sel = {}
for bi, b in enumerate(d['buildings']):
    cx, cy = bld_centroid(b)
    if math.hypot(cx, cy) > RADIUS:
        continue
    if not any(p['floors_above'] > 0 for p in b['parts']):
        continue
    sel[bi] = b


def style_for(bi, b):
    year = int(b['year'] or 1970)
    r = lambda k: h01(b['ref'], k)
    use = b['use'] or ''
    maxf = max([p['floors_above'] for p in b['parts']] + [1])
    st = {}
    if year < 1960:
        st['wall_mat'] = [0, 1, 2, 3][int(r('w') * 4)]
        st['scheme'] = [1, 2][int(r('s') * 2)]        # brown / green wood
        st['bands'] = 1; st['surround'] = 1; st['rejas'] = 1
        st['balcony_p'] = 0.55; st['bay_w'] = 2.6 + r('b') * 0.6
        st['pitched'] = 1
    elif year < 1992:
        st['wall_mat'] = [4, 5, 4, 1][int(r('w') * 4)]
        st['scheme'] = [0, 1, 0][int(r('s') * 3)]     # white alu / brown
        st['bands'] = 1 if r('bd') < 0.5 else 0; st['surround'] = 0; st['rejas'] = 1 if r('rj') < 0.6 else 0
        st['balcony_p'] = 0.45; st['bay_w'] = 3.0 + r('b') * 0.6
        st['pitched'] = 1 if (maxf <= 2 or r('p') < 0.4) else 0
    else:
        st['wall_mat'] = [0, 1, 4, 5, 2][int(r('w') * 5)]
        st['scheme'] = [0, 0, 1][int(r('s') * 3)]
        st['bands'] = 1 if r('bd') < 0.3 else 0; st['surround'] = 1 if st['wall_mat'] < 4 and r('su') < 0.5 else 0
        st['rejas'] = 1 if r('rj') < 0.3 else 0
        st['balcony_p'] = 0.4; st['bay_w'] = 3.0 + r('b') * 0.7
        st['pitched'] = 1 if r('p') < 0.6 else 0
    st['shops'] = 1 if ('retail' in use or 'office' in use or (maxf >= 3 and r('sh') < 0.45)) else 0
    st['awning_p'] = 0.12 + 0.2 * r('aw')
    st['plants_p'] = 0.25 + 0.4 * r('pl')
    st['ac_p'] = 0.10 + 0.2 * r('ac') if year > 1955 else 0.05
    st['blind_color'] = int(r('bc') * 3)
    st['garage_p'] = 0.45 if year >= 1960 else 0.12
    st['shutters'] = 1 if (st['scheme'] in (1, 2) and st['wall_mat'] < 4 and r('sht') < 0.75) else 0
    st['year'] = year
    st['use'] = use
    st['ref'] = b['ref']
    st['ground_h'] = GROUND_H_SHOP if st['shops'] else GROUND_H_RES
    return st


styles = {bi: style_for(bi, b) for bi, b in sel.items()}


def part_height(floors, st):
    return 0 if floors <= 0 else st['ground_h'] + (floors - 1) * UPPER_H


# neighbour lookup: which part (other than self) contains a point
def lookup(pt, self_idx):
    best = None
    for j, q in enumerate(allparts):
        if j == self_idx:
            continue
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
    eaves = []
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
                'part': len(parts_out),
            })
        eaves.append(1 if exposed_len > 0.6 * L else 0)
    roof = 0
    if st['pitched'] and convex(poly) and n <= 8 and sum(eaves) >= 1 and abs(area(poly)) < 600:
        roof = 1
    parts_out.append({'poly': poly, 'height': H, 'floors': P['floors'], 'eave': eaves,
                      'roof': roof, 'bid': bid_map[P['b']]})

# sidewalk corner extensions: a street run end gets extended (square corner) only where it meets
# another street run at a convex building corner
SW_W = 2.28
street_runs = [g for g in segs_out if g['street'] and g['z0'] <= 0.01]
for g in segs_out:
    g['ext_s'] = 0.0; g['ext_e'] = 0.0
for g in street_runs:
    gx, gy = g['end'][0] - g['start'][0], g['end'][1] - g['start'][1]
    gl = math.hypot(gx, gy)
    for h in street_runs:
        if h is g:
            continue
        if math.dist(g['end'], h['start']) < 0.35:          # g -> h
            hx, hy = h['end'][0] - h['start'][0], h['end'][1] - h['start'][1]
            hl = math.hypot(hx, hy)
            cr = (gx * hy - gy * hx) / (gl * hl + 1e-9)
            if cr < -0.15:                                  # right turn = convex corner (interior on the right)
                g['ext_e'] = SW_W; h['ext_s'] = SW_W

bl_out = []
for bi in sorted(sel):
    st = dict(styles[bi]); st['bid'] = bid_map[bi]
    bl_out.append(st)

json.dump({'center_utm': [CX, CY], 'crs': 'EPSG:25830', 'parts': parts_out, 'segments': segs_out,
           'buildings': bl_out}, open(OUT, 'w'), indent=1)
print('buildings', len(bl_out), 'parts', len(parts_out), 'segments', len(segs_out),
      'pitched', sum(p['roof'] for p in parts_out),
      'window segs', sum(s['windows'] for s in segs_out))
