"""Site preparation: terrain (DEM) + street areas / markings / furniture points from OSM, for one region.

usage (venv python: numpy, scipy, tifffile, shapely):
  prep_site.py <input_region.json> <catastro_all.json> <osm.json> <dem.tif> <out_site.json> [margin] [--zones zones.geojson]

All output coordinates are local to the region's center_utm (same frame as input_region.json);
heights are relative to z0 (orthometric DEM height at the region centre, stored in the output).

Invented towns (scripts/layout.py) use it too: <osm.json> then also has surfaces, rows (things) and fences, <dem.tif> is "-"
(gentle relief or a beach, from the layout), and the "street" part of the style says what stands in the streets.

--zones: paving, street furniture, traffic and yards follow the styles drawn on a map (scripts/style_map.py, scripts/street_zones.py).

2D work only (polygon offsets/unions with shapely); every bit of 3D geometry is made in Blender GN
(blender/site_tree.py).
"""

import sys, os, json, math

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shapely.geometry import LineString, Polygon, MultiPolygon, Point, box, GeometryCollection
from shapely.ops import unary_union, substring
from shapely.geometry.polygon import orient

ZFILE = None
if '--zones' in sys.argv:
    _i = sys.argv.index('--zones')
    ZFILE = sys.argv[_i + 1]
    del sys.argv[_i : _i + 2]
INP, CAT, OSM, DEM, OUT = sys.argv[1:6]
MARGIN = float(sys.argv[6]) if len(sys.argv) > 6 else 25.0

inp = json.load(open(INP))
cat = json.load(open(CAT))
osm = json.load(open(OSM))
CX, CY = inp['center_utm']
OX, OY = osm['center_utm']
STYLE = osm.get('style') or {
    k: v for k, v in inp.get('style', {}).items() if k != 'seed'
}  # (a real place: the style given to prep.py)
ST = STYLE.get('street', {})  # see docs/make-a-style.md
sel_refs = {b['ref']: b['bid'] for b in inp['buildings']}

# ------------------------------------------------------------------ region box
xs = [p[0] for part in inp['parts'] for p in part['poly']]
ys = [p[1] for part in inp['parts'] for p in part['poly']]
X0, X1 = math.floor(min(xs) - MARGIN), math.ceil(max(xs) + MARGIN)
Y0, Y1 = math.floor(min(ys) - MARGIN), math.ceil(max(ys) + MARGIN)
if 'site_box' in inp:  # (the buildings of the outer ring stick out of it)
    X0, Y0, X1, Y1 = inp['site_box']
BOX = box(X0, Y0, X1, Y1)
BIG = box(X0 - 40, Y0 - 40, X1 + 40, Y1 + 40)  # work area (avoid boundary artefacts)
if inp.get('site_cells'):  # a large place: the blocks it is built in (scripts/blocks.py)
    BOX = unary_union([box(*c['box']) for c in inp['site_cells']])
    BIG = BOX.buffer(40, join_style='mitre')

# ------------------------------------------------------------------ DEM
import numpy as np
from scipy import ndimage
import ground as heightmap

RELIEF = osm.get('relief')  # invented places (scripts/layout.py) bring their own height grid
dem_at = heightmap.sampler(osm, DEM, (CX, CY), (X0, Y0, X1, Y1), BOX)
Z0 = round(dem_at(0.0, 0.0), 2)
STEP = 1.0
nx, ny = int((X1 - X0) / STEP) + 1, int((Y1 - Y0) / STEP) + 1
heights = [[round(dem_at(X0 + i * STEP, Y0 + j * STEP) - Z0, 3) for i in range(nx)] for j in range(ny)]


def terrain(lx, ly):
    return dem_at(lx, ly) - Z0


# ------------------------------------------------------------------ buildings (all catastro parts)
def loc(pts, ox=CX, oy=CY):
    return [(x - ox, y - oy) for x, y in pts]


bld_polys, context, bases = [], [], {}
sel_shapes = {}
for b in cat['buildings']:
    shapes = []
    for part in b.get('parts', []):
        if (part.get('floors_above') or 0) < 1:
            continue
        for poly in part['polys']:
            try:
                P = Polygon(
                    loc(poly['exterior']), [loc(h) for h in poly.get('holes', poly.get('interiors', []))]
                ).buffer(0)
            except Exception:
                continue
            if P.is_empty or not P.intersects(BIG):
                continue
            shapes.append((P, part['floors_above']))
    if not shapes:
        continue
    bld_polys += [s for s, _ in shapes]
    if b['ref'] in sel_refs:
        sel_shapes[sel_refs[b['ref']]] = [s for s, _ in shapes]
    elif any(s.intersects(BOX) for s, _ in shapes):
        for s, fl in shapes:
            s = s.intersection(BOX)
            for g in s.geoms if hasattr(s, 'geoms') else [s]:
                if g.geom_type == 'Polygon' and g.area > 2:
                    context.append(
                        {
                            'ref': b['ref'],
                            'poly': [
                                list(map(lambda v: round(v, 3), c))
                                for c in list(orient(g.simplify(0.05), 1).exterior.coords)[:-1]
                            ],
                            'floors': fl,
                            'year': int(b['year']) if str(b.get('year', '')).isdigit() else 1960,
                        }
                    )
BUILD = unary_union(bld_polys)
ZN = None  # streets and yards by zone
if ZFILE:
    import os

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import style_map, street_zones

    _m = style_map.StyleMap.load(ZFILE, inp.get('style', {}).get('name'))
    ZN = street_zones.by_street(
        style_map.Placed(_m, (CX, CY), inp.get('crs', 'EPSG:25830')),
        BIG,
        osm['ways'],
        lambda pts: [(x + OX - CX, y + OY - CY) for x, y in pts],
        {n: style_map.load_style(n) for n in _m.styles()},
    )
    _zone = {b['bid']: b.get('zone') for b in inp['buildings']}
    YZ = street_zones.by_building(
        [(g, _zone[bid]) for bid, shapes in sel_shapes.items() for g in shapes if g.geom_type == 'Polygon'],
        BIG,
        ZN.styles,
        _m.defaults['style'],
    )
    print('streets by zone:', {k: round(g.intersection(BOX).area) for k, g in ZN.area.items()}, 'm2')


def ring_min_terrain(geom, step=0.8):
    zs = []
    for g in geom.geoms if hasattr(geom, 'geoms') else [geom]:
        r = g.exterior
        n = max(int(r.length / step), 4)
        zs += [terrain(*r.interpolate(i / n, normalized=True).coords[0]) for i in range(n)]
    return min(zs)


def sw_h(g):
    """height of the pavement in front of a building"""
    st = ZN.street(g.centroid.x, g.centroid.y) if ZN else ST
    return 0.15 if st.get('sidewalk', 5) else 0.04


planned = {
    b['bid']: b['base'] for b in inp['buildings'] if 'base' in b
}  # (prep.py --dem: the doors stand on the street)
for bid, shapes in sel_shapes.items():
    bases[bid] = (
        planned[bid] if bid in planned else round(min(ring_min_terrain(s) for s in shapes) + sw_h(shapes[0]), 3)
    )
for c in context:
    c['base'] = round(ring_min_terrain(Polygon(c['poly'])) + sw_h(Polygon(c['poly'])), 3)

# ------------------------------------------------------------------ OSM ways (local frame of this region)
DX, DY = OX - CX, OY - CY


def oloc(pts):
    return [(x + DX, y + DY) for x, y in pts]


CAR = {
    'motorway': 3.5,
    'trunk': 3.5,
    'primary': 3.4,
    'secondary': 3.3,
    'tertiary': 3.2,
    'unclassified': 3.0,
    'residential': 3.0,
    'service': 2.9,
    'motorway_link': 3.4,
    'trunk_link': 3.3,
    'primary_link': 3.3,
    'secondary_link': 3.2,
    'tertiary_link': 3.1,
}
PED = {'living_street', 'pedestrian'}


def parking_extent(tags, side):
    v = tags.get(f'parking:{side}') or tags.get('parking:both')
    if v in (None, 'no', 'separate', 'none'):
        return 0.0
    ori = tags.get(f'parking:{side}:orientation') or tags.get('parking:both:orientation') or 'parallel'
    return {'parallel': 2.2, 'diagonal': 4.4, 'perpendicular': 4.8}.get(ori, 2.2)


import works as structures  # stairs, bridges, retaining walls (real places only)

W = structures.Works()
bridges = (
    []
    if RELIEF
    else [
        b
        for b in structures.find_bridges([(i, oloc(w['pts']), w['tags']) for i, w in enumerate(osm['ways'])], terrain)
        if b['deck'].intersects(BOX)
    ]
)
on_bridge = {i for b in bridges for i in b['ways']}

CUR = osm.get(
    'roads'
)  # the curated streets of the request (district.py): then the lines of the map are not used for the roadway
roads, ped_lines, crossing_ways, ped_areas, green_areas, tree_plazas, ped_half = [], [], [], [], [], [], []
node_use = {}
for wi, w in enumerate(osm['ways']):
    t = w['tags']
    hw = t.get('highway')
    pts = oloc(w['pts'])
    if len(pts) < 2 or wi in on_bridge:
        continue
    if hw in CAR and CUR:
        continue
    if (
        hw in CAR
        and t.get('area') != 'yes'
        and t.get('tunnel') not in ('yes',)
        and t.get('layer', '0') in ('0', '', None)
    ):
        oneway = t.get('oneway') in ('yes', '1', 'true', '-1')
        lanes = t.get('lanes')
        try:
            lanes = max(1, int(float(lanes.split(';')[0])))
        except Exception:
            lanes = 1 if (oneway or hw == 'service') else 2
        lw = CAR[hw]
        if 'width' in t:
            try:
                lw = max(2.5, float(t['width'].replace('m', '')) / lanes)
            except Exception:
                pass
        pl, pr = parking_extent(t, 'left'), parking_extent(t, 'right')
        L = LineString(pts)
        roads.append(
            {
                'line': L,
                'hw': hw,
                'lanes': lanes,
                'lw': lw,
                'oneway': oneway,
                'pl': pl,
                'pr': pr,
                'told': any(k.startswith('parking') for k in t),
                'mark': t.get('lane_markings', 'yes') != 'no' and hw != 'service',
                'nodes': w['nodes'],
            }
        )
        for nid in (w['nodes'][0], w['nodes'][-1]):
            node_use[nid] = node_use.get(nid, 0) + 1
        for nid in w['nodes'][1:-1]:
            node_use[nid] = node_use.get(nid, 0) + 2
    elif hw in PED:
        if t.get('area') == 'yes' and pts[0] == pts[-1]:
            ped_areas.append(Polygon(pts).buffer(0))
        else:
            ped_lines.append(LineString(pts))
            ped_half.append(float(t['width']) / 2 if 'width' in t else 8.0)
    elif hw == 'footway' and t.get('footway') == 'crossing':
        crossing_ways.append(LineString(pts))
    elif t.get('leisure') in ('park', 'garden') or t.get('landuse') in ('grass', 'village_green'):
        if pts[0] == pts[-1] and len(pts) >= 4:
            # Spanish "plazas" tagged as parks are paved squares with tree beds, not lawns
            if t.get('name', '').lower().startswith(('plaza', 'plazuela', 'placeta')) and t.get('leisure') == 'park':
                ped_areas.append(Polygon(pts).buffer(0))
                tree_plazas.append(Polygon(pts).buffer(0))
            else:
                green_areas.append(Polygon(pts).buffer(0))
    elif t.get('area:highway') in ('pedestrian', 'footway') or (t.get('place') == 'square' and pts[0] == pts[-1]):
        if pts[0] == pts[-1] and len(pts) >= 4:
            ped_areas.append(Polygon(pts).buffer(0))

if CUR:
    decks = unary_union([b['deck'].buffer(0.5) for b in bridges])
    for q in CUR['streets']:  # (its line is the middle between the kerbs; here it is the middle of the driving lanes)
        L = LineString(q['pts'])
        if (
            q['highway'] not in CAR
            or q.get('bridge')
            or q.get('tunnel')
            or not L.intersects(BIG)
            or decks.contains(L.centroid)
        ):
            continue
        pl, pr = q.get('park') or (0, 0)
        if abs(pl - pr) > 0.01:
            L = L.offset_curve(-(pl - pr) / 2)
        if L.geom_type == 'LineString' and L.length > 0.3:
            roads.append(
                {
                    'line': L,
                    'hw': q['highway'],
                    'lanes': q['lanes'],
                    'lw': q['lane_width'],
                    'oneway': q['oneway'],
                    'pl': pl,
                    'pr': pr,
                    'told': bool(pl or pr),
                    'margin': max((q['width'] - pl - pr - q['lanes'] * q['lane_width']) / 2, 0),
                    'mark': q['highway'] != 'service',
                    'nodes': [],
                }
            )
    paved = [
        Polygon(j['rings'][0], j['rings'][1:]).buffer(0)
        for j in CUR['junctions']
        if j['highway'] in CAR and not j.get('bridge')
    ]
    islands = unary_union(
        [
            Polygon(j['rings'][0], j['rings'][1:]).buffer(-1.1 if j.get('kind') == 'median' else -0.2)
            for j in CUR['islands']
        ]
    ).intersection(BIG)
    green_areas.append(islands)
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
# ------------------------------------------------------------------ areas
FREE = BIG.difference(BUILD)
BEDGE = BUILD.boundary
SW_MIN = 1.5  # minimum sidewalk width kept between curb and facades


def side_clearance(p, n, reach=25.0):
    """distance from p along direction n to the first facade (reach if none)"""
    ray = LineString([p, (p[0] + n[0] * reach, p[1] + n[1] * reach)])
    hit = ray.intersection(BEDGE)
    if hit.is_empty:
        return reach
    return Point(p).distance(hit)


def room_to_park(r):
    """the map rarely says where cars park: in a style with cars they do along streets that are wide enough, on one side or both"""
    m = r['line'].interpolate(0.5, normalized=True)
    if (
        r['told']
        or r['hw'].endswith('_link')
        or r['line'].length < 14
        or not (ZN.street(m.x, m.y) if ZN else ST).get('cars')
    ):
        return
    n = max(int(r['line'].length / 2), 4)
    d = [[], []]
    for i in range(1, n):
        a, b = (r['line'].interpolate((i + e) / n, normalized=True) for e in (-0.2, 0.2))
        l = a.distance(b) or 1
        t = ((b.x - a.x) / l, (b.y - a.y) / l)
        d[0].append(side_clearance(((a.x + b.x) / 2, (a.y + b.y) / 2), (-t[1], t[0])))
        d[1].append(side_clearance(((a.x + b.x) / 2, (a.y + b.y) / 2), (t[1], -t[0])))
    for k, q in zip(('pr', 'pl'), (sorted(d[1]), sorted(d[0]))):
        if q[int(len(q) * 0.2)] > r['lanes'] * r['lw'] / 2 + 2.1 + SW_MIN:
            r[k] = 2.1


bufs = []
for r in roads:
    room_to_park(r)
    half = r['lanes'] * r['lw'] / 2
    want_l, want_r = half + r['pl'], half + r['pr']
    if CUR:  # as wide as the network says (it fits between the houses), and bays where there is room for them
        L, m = r['line'], r['margin']
        bufs.append(L.buffer(half + m, cap_style='flat', join_style='round'))
        if L.length < 36:
            r['pl'] = r['pr'] = 0.0
        for sgn, w in ((1, r['pl']), (-1, r['pr'])):
            if w > 0:  # the pavement comes forward at the ends of a row of parked cars
                bufs.append(
                    substring(L, 7, L.length - 7).buffer(
                        sgn * (half + max(m, w)), single_sided=True, cap_style='flat', join_style='round'
                    )
                )
        continue
    cs = list(r['line'].coords)
    for (ax, ay), (bx, by) in zip(cs[:-1], cs[1:]):
        L = math.hypot(bx - ax, by - ay)
        if L < 0.05:
            continue
        tx_, ty_ = (bx - ax) / L, (by - ay) / L
        nl = (-ty_, tx_)
        k = max(int(L / 1.5), 1)
        dl, dr = [], []
        for i in range(k + 1):
            p = (ax + tx_ * L * i / k, ay + ty_ * L * i / k)
            dl.append(side_clearance(p, nl))
            dr.append(side_clearance(p, (-nl[0], -nl[1])))
        dl.sort()
        dr.sort()
        q = lambda d: d[int(len(d) * 0.2)]  # 20th percentile: ignore small facade jogs
        el = max(min(want_l, q(dl) - SW_MIN), 1.3)
        er = max(min(want_r, q(dr) - SW_MIN), 1.3)
        seg = Polygon(
            [
                (ax + nl[0] * el, ay + nl[1] * el),
                (bx + nl[0] * el, by + nl[1] * el),
                (bx - nl[0] * er, by - nl[1] * er),
                (ax - nl[0] * er, ay - nl[1] * er),
            ]
        )
        bufs.append(seg)
        bufs.append(Point(ax, ay).buffer(min(el, er)))
        bufs.append(Point(bx, by).buffer(min(el, er)))
if CUR:  # (the corners are round already; small islands between the lanes stay)
    carr = (
        unary_union(bufs + paved)
        .buffer(0.6, join_style='round')
        .buffer(-0.6, join_style='round')
        .difference(islands.buffer(0.2))
    )
else:
    carr = unary_union(bufs)
    carr = carr.buffer(3.5, join_style='round').buffer(-3.5, join_style='round')  # curb fillets at junctions
carr = carr.intersection(FREE.buffer(-0.9))  # safety: never touch facades
carr = carr.buffer(-0.5).buffer(0.5).simplify(0.06)

CURB_W, GUT_W = 0.18, 0.32
curb = carr.buffer(CURB_W, join_style='mitre').difference(carr).intersection(FREE)
gutter = carr.difference(carr.buffer(-GUT_W, join_style='mitre'))
asphalt = carr.difference(gutter)
road_all = carr.union(curb)

side = (
    (
        ZN.join(lambda st, g: road_all.buffer(st.get('sidewalk', 5.0)).intersection(g))
        if ZN
        else road_all.buffer(ST.get('sidewalk', 5.0))
    )
    .intersection(FREE)
    .difference(road_all)
)
if CUR:
    side = side.difference(islands)  # planted, not paved
# swallow narrow leftovers between the sidewalk band and facades
rest = FREE.difference(road_all).difference(side)
slivers = rest.buffer(-1.3).buffer(1.3)
thin = rest.difference(slivers)
touch = side.buffer(0.1)
thin = unary_union([g for g in (thin.geoms if hasattr(thin, 'geoms') else [thin]) if g.intersects(touch)])
side = side.union(thin).buffer(0.02).buffer(-0.02)

# living streets / pedestrian streets: whole street paved with setts (plataforma unica);
# the raised sidewalk band of a car road keeps priority close to that road
ped = unary_union([l.buffer(h) for l, h in zip(ped_lines, ped_half)] + ped_areas)
ped = ped.intersection(FREE).difference(road_all)
if CUR:
    ped = ped.difference(islands)
ped = ped.difference(side.intersection(road_all.buffer(3.0)))
ped = ped.buffer(-0.05).buffer(0.05)
# the pavement runs up to the facades: strips narrower than ~2.6 m and corners left between the paved band and the
# buildings are street too, not private yards (they used to get a yard wall in front of finished facades)
rest = FREE.difference(road_all).difference(side).difference(ped)
fat = rest.buffer(-1.3).buffer(1.3)
ped_touch = ped.buffer(0.1)
near = [
    g for g in (lambda q: q.geoms if hasattr(q, 'geoms') else [q])(rest.difference(fat)) if g.intersects(ped_touch)
] + [g for g in (lambda q: q.geoms if hasattr(q, 'geoms') else [q])(rest) if g.area < 120 and g.intersects(ped_touch)]
ped = unary_union([ped] + near).buffer(0.02).buffer(-0.02).difference(side)
side = side.difference(ped)
own = {}  # surfaces drawn by the layout: they win over everything but the road
for q in osm.get('surfaces', []):
    g = Polygon(q['ring'], q['holes']).buffer(0).intersection(FREE).difference(road_all.buffer(0.02))
    g = g.difference(unary_union(list(own.values()))) if own else g
    own[q['cls']] = own[q['cls']].union(g) if q['cls'] in own else g
OWN = unary_union(list(own.values())).buffer(0.01) if own else Polygon()
side, ped = side.difference(OWN), ped.difference(OWN)
green = (
    unary_union(green_areas).intersection(FREE).difference(road_all).difference(side).difference(ped)
    if green_areas
    else Polygon()
)
public = unary_union([asphalt, gutter, curb, side, ped, green, OWN])
# small leftovers touching the sidewalk become sidewalk
left_over = FREE.difference(public)
side_touch = side.buffer(0.1)  # (once: buffering inside the loop cost ~150 s on big regions)
small = [
    g
    for g in (left_over.geoms if hasattr(left_over, 'geoms') else [left_over])
    if g.area < 25 and g.intersects(side_touch)
]
if small:
    side = unary_union([side] + small)
    public = unary_union([asphalt, gutter, curb, side, ped, green, OWN])
# open squares: large leftovers that are mostly open to pedestrian space (not private yards enclosed by
# buildings) are paved plazas, e.g. Plaza de las Monjas in Huelva (an OSM relation, not a way)
left_over = FREE.difference(public)
ped_touch = ped.buffer(0.6)
plazas = []
for g in left_over.geoms if hasattr(left_over, 'geoms') else [left_over]:
    if osm.get('ground') or g.geom_type != 'Polygon' or g.area < 150 or g.exterior.length == 0:
        continue
    if g.exterior.intersection(ped_touch).length / g.exterior.length >= 0.3:
        plazas.append(g)
if plazas:
    print('plazas', len(plazas), round(sum(g.area for g in plazas)), 'm2')
    ped = unary_union([ped] + plazas).buffer(0.02).buffer(-0.02)
    public = unary_union([asphalt, gutter, curb, side, ped, green, OWN])
ground = BIG.difference(public)
gardens = ([], [])
if ZN:  # yards of the styles that describe them
    _y = FREE.difference(public)
    gardens = YZ.garden(_y.intersection(BOX), public, BUILD, 'yard')
    for k, g in YZ.yards(_y).items():
        own[k] = unary_union([own.get(k, Polygon()), g])
        public = public.union(g.buffer(0.01))
    ground = BIG.difference(public)
    walled = unary_union([asphalt, gutter, curb, side, ped, green, OWN])
if osm.get('ground'):  # the layout says what lies between the streets and the houses
    k = osm['ground']
    own[k] = unary_union([own.get(k, Polygon()), FREE.difference(public)])
    ground = BUILD

# yard walls (tapias): where a private yard meets public space, 15 cm inside the yard
yard = Polygon() if RELIEF else FREE.difference(public).buffer(-0.01)
walls = []
wl = (
    yard.buffer(-0.15, join_style='mitre')
    .boundary.intersection((walled if ZN else public).buffer(0.4))
    .difference(BUILD.buffer(0.35))
)
wl = wl.intersection(BOX.buffer(-0.3))
from shapely.ops import linemerge


def flat_lines(g):
    if g.is_empty:
        return []
    if g.geom_type == 'LineString':
        return [g]
    if hasattr(g, 'geoms'):
        return [x for h in g.geoms for x in flat_lines(h)]
    return []


merged = linemerge(flat_lines(wl)) if flat_lines(wl) else wl
for g in flat_lines(merged):
    if g.length > 1.5:
        walls.append([[round(x, 3), round(y, 3)] for x, y in g.simplify(0.05).coords])


# ------------------------------------------------------------------ stairs, bridges, retaining walls (scripts/works.py)
stair_area, deck_area, bridge_lamps, retained = Polygon(), Polygon(), [], []
if not RELIEF:
    for b in bridges:
        bridge_lamps += structures.bridge(W, b, terrain, road_all, BOX)
    deck_area = unary_union([b['deck'] for b in bridges]) if bridges else deck_area
    stair_area = structures.stairs(
        W,
        [
            (oloc(w['pts']), w['tags'])
            for w in osm['ways']
            if w['tags'].get('highway') == 'steps' and w['tags'].get('tunnel') != 'yes' and len(w['pts']) > 1
        ],
        terrain,
        BUILD,
        road_all.buffer(0.05),
        BOX,
    )
    retained = structures.retaining(
        W,
        BIG.difference(BUILD).difference(unary_union([road_all, side, ped, OWN])),
        unary_union([road_all, side, ped]),
        BUILD,
        unary_union([stair_area.buffer(1.0), deck_area.buffer(1.5)]),
        BOX,
        terrain,
        {'x0': X0, 'y0': Y0, 'step': STEP, 'h': heights},
        green,
    )
    if retained:
        _r = unary_union(retained).buffer(1.2)
        walls = [
            [[round(x, 3), round(y, 3)] for x, y in g.coords]
            for w in walls
            for g in flat_lines(LineString(w).difference(_r))
            if g.length > 1.5
        ]
        _dem = terrain

        def terrain(lx, ly):
            """the ground with its terraces"""
            if not (X0 <= lx <= X1 and Y0 <= ly <= Y1):
                return _dem(lx, ly)
            i, j = min(int((lx - X0) / STEP), nx - 2), min(int((ly - Y0) / STEP), ny - 2)
            a, b = (lx - X0) / STEP - i, (ly - Y0) / STEP - j
            return (heights[j][i] * (1 - a) + heights[j][i + 1] * a) * (1 - b) + (
                heights[j + 1][i] * (1 - a) + heights[j + 1][i + 1] * a
            ) * b

    if W.rows:
        print(
            'works',
            len(W.rows),
            'pieces: stairs',
            round(stair_area.area),
            'm2, bridges',
            [(round(b['path'].L), round(b['l'] - b['r'], 1)) for b in bridges],
            'm, retaining walls',
            round(sum(w.length for w in retained)),
            'm',
        )
clear_of = unary_union(
    [stair_area.buffer(0.3), deck_area.buffer(1.0), *[w.buffer(0.9) for w in retained]]
)  # nothing stands there


def rings(geom, clip=BOX):
    geom = geom.intersection(clip)
    out = []
    for g in geom.geoms if hasattr(geom, 'geoms') else [geom]:
        if g.geom_type != 'Polygon' or g.area < 0.05:
            continue
        g = orient(g.simplify(0.03), 1.0)
        if g.is_empty or g.geom_type != 'Polygon':
            continue
        out.append(
            [[[round(x, 3), round(y, 3)] for x, y in list(g.exterior.coords)[:-1]]]
            + [[[round(x, 3), round(y, 3)] for x, y in list(h.coords)[:-1]] for h in g.interiors]
        )
    return out


import street_life

ANG = street_life.main_angle(BUILD)
pave, plaza_list, drain_lines = street_life.pavement(ped, BUILD, ped_lines, BOX, ANG)
AREAS = {  # cls: (geometry, dz above terrain)
    'asphalt': (asphalt, 0.0),
    'gutter': (gutter, 0.005),
    'curb': (curb, 0.16),
    'sidewalk': (side, 0.15),
    'setts': (ped, 0.02),
    'slabs': (pave['slabs'], 0.03),
    'mosaic': (pave['mosaic'], 0.03),
    'brickpave': (pave['brickpave'], 0.03),
    'grass': (green, 0.04),
    'ground': (ground, 0.0),
}
DZ = {
    'lawn': 0.06,
    'gravel': 0.035,
    'path': 0.05,
    'drive': 0.04,
    'concrete': 0.03,
    'plaza': 0.04,
    'crop': 0.05,
    'sand': 0.0,
    'wetsand': 0.0,
    'deck': 0.05,
}  # = CLASSES in blender/site_tree.py
AREAS.update({k: (g, DZ[k]) for k, g in own.items()})
if ZN:  # "class@material" where a zone is paved with something else
    for k, (g, dz) in list(AREAS.items()):
        if k != 'ground' and k not in own:
            split = ZN.by_material(g, k, STYLE.get('look', {}).get(k))
            AREAS[k] = (split.pop(None, Polygon()), dz)
            AREAS.update({f'{k}@{m}': (h, dz) for m, h in split.items() if h.area > 0.05})
areas_out = {k: {'dz': dz, 'polys': rings(g)} for k, (g, dz) in AREAS.items()}

# ------------------------------------------------------------------ curb lines (road boundary, road on the LEFT)
curb_lines = []
for g in carr.geoms if hasattr(carr, 'geoms') else [carr]:
    if g.geom_type != 'Polygon':
        continue
    g = orient(g, 1.0)  # exterior CCW (interior on the left); holes CW (interior on the left too)
    for r in [g.exterior] + list(g.interiors):
        ls = LineString(r.coords).intersection(BOX.buffer(-0.5))
        for s in ls.geoms if hasattr(ls, 'geoms') else [ls]:
            if s.geom_type == 'LineString' and s.length > 1.0:
                curb_lines.append([[round(x, 3), round(y, 3)] for x, y in s.coords])

# ------------------------------------------------------------------ crossings (zebras)
crossings = []
if CUR:  # drawn where the network has them
    crossing_ways = [LineString(m['pts']) for m in CUR['marks'] if m['kind'] == 'zebra']
for cw in crossing_ways:
    s = cw.intersection(carr).intersection(BOX.buffer(-0.5))
    for g in s.geoms if hasattr(s, 'geoms') else [s]:
        if g.geom_type == 'LineString' and g.length > 2.0 and g.intersects(BOX.buffer(-1)):
            c = list(g.coords)
            crossings.append({'a': [round(v, 3) for v in c[0]], 'b': [round(v, 3) for v in c[-1]], 'w': 4.0})
# crossing nodes without a mapped crossing way: build one perpendicular to the road
cnodes = [n for n in osm['nodes'] if n['tags'].get('highway') == 'crossing'] if not CUR else []
for n in cnodes:
    p = Point(n['xy'][0] + DX, n['xy'][1] + DY)
    if not BOX.contains(p) or not carr.contains(p):
        continue
    if any(LineString([c['a'], c['b']]).distance(p) < 3.0 for c in crossings):
        continue
    best = min(roads, key=lambda r: r['line'].distance(p), default=None)
    if best is None or best['line'].distance(p) > 3:
        continue
    d = best['line'].project(p)
    a, b = best['line'].interpolate(max(d - 0.5, 0)), best['line'].interpolate(d + 0.5)
    tx_, ty_ = b.x - a.x, b.y - a.y
    ln = math.hypot(tx_, ty_) or 1
    nx_, ny_ = -ty_ / ln, tx_ / ln
    seg = LineString([(p.x - nx_ * 20, p.y - ny_ * 20), (p.x + nx_ * 20, p.y + ny_ * 20)]).intersection(carr)
    for g in seg.geoms if hasattr(seg, 'geoms') else [seg]:
        if g.geom_type == 'LineString' and g.distance(p) < 0.5 and g.length > 2:
            c = list(g.coords)
            crossings.append({'a': [round(v, 3) for v in c[0]], 'b': [round(v, 3) for v in c[-1]], 'w': 4.0})
cross_zone = (
    unary_union([LineString([c['a'], c['b']]).buffer(c['w'] / 2 + 1.2, cap_style='flat') for c in crossings])
    if crossings
    else Polygon()
)

# ------------------------------------------------------------------ markings
junction_nodes = {nid for nid, k in node_use.items() if k >= 3}
node_xy = {}
for r in roads:
    for nid, xy in zip(r['nodes'], r['line'].coords):
        node_xy[nid] = xy
junction_zone = (
    unary_union([Point(node_xy[n]).buffer(7.0) for n in junction_nodes if n in node_xy])
    if junction_nodes
    else Polygon()
)
mark_area = asphalt.buffer(-0.35).difference(cross_zone).difference(junction_zone).intersection(BOX.buffer(-0.5))

lines = []  # kind: 0 dashed centre / lane, 1 solid edge, 2 parking edge (with bay ticks)


def add_line(L, kind, width, side=0):
    s = L.intersection(mark_area)
    for g in s.geoms if hasattr(s, 'geoms') else [s]:
        if g.geom_type == 'LineString' and g.length > 2.5:
            g = g.simplify(0.05)
            lines.append(
                {'pts': [[round(x, 3), round(y, 3)] for x, y in g.coords], 'kind': kind, 'w': width, 'side': side}
            )


if CUR:
    for m in CUR['marks']:
        if m['kind'] in ('lane', 'centre', 'edge'):
            add_line(LineString(m['pts']), 0 if m['dash'] else 1, m['width'])
        elif m['kind'] in ('stop', 'yield'):  # across the lanes: unbroken, or 1 m of paint and half a metre without
            L = LineString(m['pts'])
            n = 1 if m['kind'] == 'stop' else max(1, int((L.length + 0.5) / 1.5))
            for i in range(n):
                a = 0 if n == 1 else (L.length - (n * 1.5 - 0.5)) / 2 + i * 1.5
                g = substring(L, a, L.length if n == 1 else a + 1)
                if g.length > 0.4 and carr.buffer(0.1).contains(g) and BOX.buffer(-0.5).contains(g):
                    lines.append(
                        {'pts': [[round(x, 3), round(y, 3)] for x, y in g.coords], 'kind': 1, 'w': 0.4, 'side': 0}
                    )
for r in roads:
    if CUR:
        for sgn, park in ((1, r['pl']), (-1, r['pr'])):
            if park > 0 and r['mark']:
                add_line(r['line'].offset_curve(sgn * r['lanes'] * r['lw'] / 2), 2, 0.10, sgn)
        continue
    if not r['mark']:
        continue
    L, n, lw = r['line'], r['lanes'], r['lw']
    if not r['oneway'] and n >= 2:
        add_line(L, 0, 0.10)
    elif n >= 2:
        for k in range(1, n):
            off = -n * lw / 2 + k * lw
            add_line(L.offset_curve(off), 0, 0.10)
    half = n * lw / 2
    for sgn, park in ((1, r['pl']), (-1, r['pr'])):
        if park > 0:
            add_line(L.offset_curve(sgn * half), 2, 0.10, sgn)
        elif r['hw'] in ('secondary', 'tertiary', 'primary'):
            add_line(L.offset_curve(sgn * (half - 0.25)), 1, 0.12)

# give-way / stop lines at junction approaches of minor roads
stops = []
for n in osm['nodes']:
    if n['tags'].get('highway') in ('give_way', 'stop'):
        p = Point(n['xy'][0] + DX, n['xy'][1] + DY)
        if BOX.contains(p) and carr.contains(p):
            stops.append({'xy': [round(p.x, 3), round(p.y, 3)], 'kind': n['tags']['highway']})

# road axes (manholes) - clipped to the carriageway
axes, near_axes = [], []
for r in roads:
    s = (
        (r['line'].difference(unary_union(near_axes)) if near_axes else r['line'])
        .intersection(asphalt.buffer(-0.5))
        .intersection(BOX.buffer(-1.0))
    )
    near_axes.append(r['line'].buffer(2.8))  # where streets meet, the covers of one stay clear of the other's
    for g in s.geoms if hasattr(s, 'geoms') else [s]:
        if g.geom_type == 'LineString' and g.length > 4:
            axes.append([[round(x, 3), round(y, 3)] for x, y in g.coords])

# ------------------------------------------------------------------ the ground after years of use (scripts/wear.py)
import wear

lanes = []  # the middle of every lane in the direction of travel
for r in roads:
    for k in range(r['lanes']):
        l = r['line'].offset_curve(-r['lanes'] * r['lw'] / 2 + (k + 0.5) * r['lw'])
        lanes += [
            (l if r['oneway'] or k < r['lanes'] / 2 else l.reverse(), r['lw']) for l in wear.parts(l, 'LineString')
        ]
USED = max(
    [st.get('wear', 1.0) for st in ([ZN.style(n).get('street', {}) for n in ZN.area] if ZN else [ST])], default=1.0
)
relief = wear.Relief(
    BOX,
    carr,
    BUILD,
    [l for l, _ in lanes],
    crossings,
    drain_lines,
    min(USED, 1.0),
    int(abs(CX * 7 + CY * 3)) % 100000,
    clear_of,
)
FINE = 2  # the height model has one every metre, what the years added one every half
fx, fy = (nx - 1) * FINE + 1, (ny - 1) * FINE + 1
fine = ndimage.map_coordinates(
    np.array(heights), np.meshgrid(np.arange(fy) / FINE, np.arange(fx) / FINE, indexing='ij'), order=1
)
_at = np.meshgrid(X0 + np.arange(fx) * STEP / FINE, Y0 + np.arange(fy) * STEP / FINE)
h_walk, h_road = (np.round(fine + f(*_at), 4).tolist() for f in (relief.walk, relief.road))

# ------------------------------------------------------------------ point features
pts = []
GENUS = {
    'platanus': 'plane',
    'tilia': 'lime',
    'celtis': 'hackberry',
    'ulmus': 'hackberry',
    'acer': 'plane',
    'sophora': 'sophora',
    'styphnolobium': 'sophora',
    'robinia': 'sophora',
    'gleditsia': 'sophora',
    'melia': 'sophora',
    'jacaranda': 'jacaranda',
    'citrus': 'orange',
    'ligustrum': 'privet',
    'magnolia': 'privet',
    'quercus': 'oak',
    'quercus ilex': 'holm',
    'quercus suber': 'holm',
    'betula': 'birch',
    'populus': 'birch',
    'prunus': 'fruit',
    'pyrus': 'fruit',
    'olea': 'olive',
    'pinus': 'pine',
    'cedrus': 'fir',
    'abies': 'fir',
    'picea': 'fir',
    'cupressus': 'cypress',
    'phoenix': 'palm',
    'washingtonia': 'palm',
    'trachycarpus': 'palm',
}  # of a mapped tree -> scripts/tree_table.py
for n in osm['nodes']:
    t = n['tags']
    p = (n['xy'][0] + DX, n['xy'][1] + DY)
    if not BOX.contains(Point(p)):
        continue
    k = None
    if t.get('natural') == 'tree':
        k = 0
    elif t.get('amenity') == 'bench':
        k = 1
    elif t.get('amenity') in ('waste_basket', 'recycling'):
        k = 2
    elif t.get('barrier') == 'bollard':
        k = 3
    elif t.get('amenity') == 'drinking_water' or t.get('man_made') == 'water_tap':
        k = 4
    elif t.get('highway') == 'street_lamp':
        k = 5
    if k is not None and (
        not BUILD.contains(Point(p)) or k == 0 and t.get('diameter_crown')
    ):  # (the middle of a crown may hang over a wall: the planner finds its trunk a place)
        pts.append({'xy': [round(p[0], 3), round(p[1], 3)], 'kind': k})
        name = str(t.get('species') or t.get('genus') or '').lower().split() if k == 0 else []
        sp = GENUS.get(' '.join(name[:2])) or GENUS.get(name[0]) if name else None
        if sp:
            pts[-1]['sp'] = sp
        if k == 0 and t.get('diameter_crown') and t.get('height'):  # measured, for example by lidar
            pts[-1].update(h=float(t['height']), crown=float(t['diameter_crown']))

# ------------------------------------------------------------------ street furniture plan (scripts/furniture.py)
from furniture import Planner
from shapely.prepared import prep as _prep

_cls = [
    (_prep(curb.buffer(0.01)), 0.16),
    (_prep(side.buffer(0.01)), 0.15),
    (_prep(green), 0.04),
    (_prep(ped), 0.03),
] + [(_prep(g), DZ[k]) for k, g in own.items()]


_carr = _prep(carr)


def surface_z(x, y):
    pt = Point(x, y)
    if _carr.contains(pt):
        return terrain(x, y) + float(relief.road(x, y))
    return terrain(x, y) + float(relief.walk(x, y)) + next((dz for g, dz in _cls if g.contains(pt)), 0.0)


park_zone = []
for r in roads:
    half = r['lanes'] * r['lw'] / 2
    for sgn, park in ((1, r['pl']), (-1, r['pr'])):
        if park > 0:
            try:
                park_zone.append(r['line'].offset_curve(sgn * (half + park / 2)).buffer(park / 2, cap_style='flat'))
            except Exception:
                pass
park_zone = unary_union(park_zone).intersection(asphalt) if park_zone else Polygon()
clear_of = unary_union(
    [clear_of] + [r['line'].buffer(r['lanes'] * r['lw'] / 2) for r in roads]
)  # lanes stay empty where they run over a paved square, too
plan = {
    'side': side.difference(clear_of),
    'curb': curb,
    'ped': ped.difference(clear_of),
    'green': green.difference(clear_of),
    'tree_plazas': [g.difference(clear_of) for g in tree_plazas],
    'yard': yard.intersection(BOX).difference(clear_of),
    'carr': carr,
    'BUILD': BUILD,
    'BOX': BOX,
    'curb_lines': curb_lines,
    'crossings': crossings,
    'roads': roads,
    'ped_lines': ped_lines,
    'walls': walls,
    'angle': ANG,
    'ground': terrain,
    'drains': drain_lines,
    'concrete': own.get('concrete', Polygon()),
    'osm_points': pts,
    'surface_z': surface_z,
    'park_zone': park_zone,
    'junctions': [j['xy'] for j in CUR['junctions'] if j['kind'] not in ('joint', 'dead_end')]
    if CUR
    else [node_xy[n] for n in junction_nodes if n in node_xy],
    'surveyed': osm.get('trees') == 'surveyed',
    'style': ST,
    'seed': STYLE['seed'] if 'seed' in STYLE else osm.get('street_seed', int(abs(CX * 7 + CY * 3)) % 100000),
}
if ZN:
    plan['street_at'], plan['styles_here'] = ZN.street, [ZN.style(n).get('street', {}) for n in ZN.area]
given = []  # what the layout placed itself
for r in osm.get('rows', []) + gardens[1]:
    z = json.loads(r['k'].partition('|')[2]).get('z')
    given.append(
        {
            'k': r['k'],
            'p': [r['x'], r['y'], round((0.0 if z is not None else surface_z(r['x'], r['y'])) + r['up'], 4)],
            'yaw': r['yaw'],
            's': [r['s']] * 3,
            'given': 1,
        }
    )
for f in osm.get('fences', []) + gardens[0]:
    line = LineString(f['pts'])
    for a, b in zip(f['pts'], f['pts'][1:]):
        L_ = math.dist(a, b)
        n = max(1, round(L_ / f['L']))
        yaw = math.atan2(b[1] - a[1], b[0] - a[0])
        for i in range(n):
            x, y = a[0] + (b[0] - a[0]) * (i + 0.5) / n, a[1] + (b[1] - a[1]) * (i + 0.5) / n
            given.append(
                {
                    'k': f['k'],
                    'p': [round(x, 3), round(y, 3), round(surface_z(x, y), 4)],
                    'yaw': round(yaw, 4),
                    's': [round(L_ / n / f['L'], 4), 1, 1],
                    'given': 1,
                }
            )
import tree_table  # trees of the layout and of the gardens: not into the walls, not over the lanes

_lanes = unary_union([r['line'].buffer(r['lanes'] * r['lw'] / 2) for r in roads]) if roads else Polygon()
for g in given:
    if g['k'].startswith('tree|'):
        a = json.loads(g['k'].partition('|')[2])
        pt = Point(g['p'][:2])
        f = tree_table.form(a.get('sp', 'oak'), a.get('v', 0))
        sc = min(g['s'][0], (BUILD.distance(pt) - 0.3) / f[2] if not BUILD.is_empty else 9)
        if not _lanes.is_empty and f[2] * sc > _lanes.distance(pt) and f[3] * sc < tree_table.HEIGHT_CLEAR:
            sc = _lanes.distance(pt) / f[2]
        g['s'] = [round(max(sc, 0.45), 3)] * 3
plan['given'] = given
planner = Planner(plan)
props = planner.run() + [
    {'k': 5, 'v': 0, 'x': round(x, 3), 'y': round(y, 3), 'z': round(z, 3), 'yaw': round(a, 4), 's': 1.0}
    for x, y, z, a in bridge_lamps
]
plan.update(
    curbs=planner.lines,
    ped_half=ped_half,
    bases=bases,
    **{k: inp.get(k, []) for k in ('segments', 'openings', 'decor', 'buildings')},
)  # the fronts, for what leans on them or hangs from them
life = street_life.StreetLife(plan, props, inp.get('shops', []), plaza_list, drain_lines, ANG)
life.run()
used = wear.Wear(plan, relief, lanes, lines)
used.run(life)
street = given + life.rows
if life.holes:  # open pits of roadworks (scripts/clutter.py)
    pits = unary_union(life.holes)
    areas_out.update(
        {k: {'dz': dz, 'polys': rings(g.difference(pits))} for k, (g, dz) in AREAS.items() if g.intersects(pits)}
    )
street += [
    {
        'k': 'street_light|' + json.dumps({'arm': p_['arm'], 'c': plan['seed'] % 2, 'h': p_['h']}),
        'p': [p_['x'], p_['y'], p_['z']],
        'yaw': p_['yaw'],
        's': [1, 1, 1],
    }
    for p_ in props
    if p_['k'] == 13
]
for (
    p_
) in props:  # trees are street pieces too, so that their crowns are kept out of the balconies (blender/collisions.py)
    if p_['k'] in (0, 11):
        at_ = {'p': [p_['x'], p_['y'], p_['z']], 'yaw': p_['yaw']}
        street.append(
            {
                'k': ('street_tree|' if p_['k'] == 0 else 'tree|')
                + json.dumps({'sp': p_['sp'], 'v': p_['v']}, sort_keys=True),
                **at_,
                's': [p_['s'], p_['s'], p_.get('up', p_['s'])],
            }
        )
        if p_['k'] == 0:
            street.append({'k': 'tree_pit|{}', 'p': at_['p'], 'yaw': p_['pit'], 's': [1, 1, 1]})
props = [p_ for p_ in props if p_['k'] not in (0, 11, 13)]
_kc = {}
for p_ in props:
    _kc[p_['k']] = _kc.get(p_['k'], 0) + 1

out = {
    'center_utm': [CX, CY],
    'z0': Z0,
    'box': [X0, Y0, X1, Y1],
    'terrain': {
        'x0': X0,
        'y0': Y0,
        'step': STEP / FINE,
        'nx': fx,
        'ny': fy,
        'h': h_walk,
        'road': h_road,
    },  # the paving, the road (both: the terrain where nothing is worn)
    'wear': used.rows,
    'kerbs': used.kerbs,
    'bases': {str(k): v for k, v in bases.items()},
    'context': context,
    'areas': areas_out,
    'curb_lines': curb_lines,
    'crossings': crossings,
    'stops': stops,
    'axes': axes,
    'points': pts,
    'walls': walls,
    'works': W.rows,
    'props': props,
    'street': street,
    'angle': ANG,
    'refs': sorted(sel_refs),
    'look': STYLE.get('look', {}),
    'lanes': [
        {'pts': [[round(x, 3), round(y, 3)] for x, y in r['line'].coords], 'w': round(r['lanes'] * r['lw'], 3)}
        for r in roads
    ],
}  # stay empty (tests)
json.dump(out, open(OUT, 'w'))
print(f'z0 {Z0}  box {X1 - X0}x{Y1 - Y0} m  terrain {fx}x{fy}  relief {fine.min():.2f}..{fine.max():.2f}')
print(
    'roads',
    len(roads),
    'ped lines',
    len(ped_lines),
    'crossings',
    len(crossings),
    'lines',
    len(lines),
    'curb lines',
    len(curb_lines),
    'walls',
    len(walls),
    'stops',
    len(stops),
    'points',
    len(pts),
    'context',
    len(context),
)
print('props', len(props), 'by kind', dict(sorted(_kc.items())))
print('street pieces', len(street), dict(__import__('collections').Counter(r['k'].partition('|')[0] for r in street)))
print(
    'wear',
    len(used.rows),
    dict(__import__('collections').Counter(r['m'].partition('_')[0] for r in used.rows)),
    'kerb stones',
    len(used.kerbs),
)
print('bases', bases)
print({k: (len(v['polys']), round(AREAS[k][0].intersection(BOX).area)) for k, v in areas_out.items()})
