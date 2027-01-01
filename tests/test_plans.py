"""Everything before Blender: every style, and the small place on a slope (hill.py), from the layout or the map to the planned pieces."""

import json, math, os, subprocess, sys

import pytest
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

import hill

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STYLES = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json'))


def run(*a):
    r = subprocess.run(
        [sys.executable, *map(str, a)],
        check=False,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
    )
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-4000:]


def load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def plan(name, folder):
    b, s, i, site = (folder / f for f in ('buildings.json', 'streets.json', f'{name}.json', f'site_{name}.json'))
    if name == 'hill':
        import district, layout

        with open(hill.write(folder), encoding='utf-8') as f:
            q = json.load(f)
        district.convert(q, folder, layout.load_style(q['style']))
        run(
            'scripts/prep.py',
            b,
            q['radius'],
            i,
            '--osm',
            s,
            '--dem',
            folder / q['dem'],
            '--ring',
            q['ring'],
            '--style',
            q['style'],
        )
        run('scripts/prep_site.py', i, b, s, folder / q['dem'], site)
    else:
        run('scripts/layout.py', name, b, s)
        run('scripts/prep.py', b, 1e6, i, '--osm', s, '--ring', 0, '--style', name)
        run('scripts/prep_site.py', i, b, s, '-', site)
    return load(i), load(site)


@pytest.fixture(scope='module', params=STYLES + ['hill'])
def planned(request, tmp_path_factory):
    return request.param, *plan(request.param, tmp_path_factory.mktemp(request.param))


def numbers(v):
    if isinstance(v, dict):
        v = v.values()
    elif not isinstance(v, list):
        return [v] if isinstance(v, float) else []
    return [n for q in v for n in numbers(q)]


def test_all_numbers_are_finite(planned):
    _, town, site = planned
    assert all(map(math.isfinite, numbers(town))) and all(map(math.isfinite, numbers(site)))


def test_every_building_has_volume_and_walls(planned):
    _, town, _ = planned
    ids = {b['bid'] for b in town['buildings']}
    assert ids and len({b['ref'] for b in town['buildings']}) == len(ids)
    for what in ('parts', 'segments'):
        assert {r['bid'] for r in town[what]} == ids, f'buildings without {what}'
    assert {r['bid'] for r in town['openings']} <= ids  # (none at all where the walls are curtains of glass)
    assert all(p['height'] > 0 for p in town['parts'])


def test_footprints_are_valid_and_apart(planned):
    _, town, _ = planned
    shapes = [Polygon(p['poly']) for p in town['parts']]
    assert all(s.is_valid and s.exterior.is_ccw and s.area > 0.5 for s in shapes)
    for i, a in enumerate(shapes):
        for b in shapes[:i]:
            assert a.intersection(b).area < 0.5  # (medieval walls lean on each other)


def test_openings_lie_on_a_wall_of_their_building(planned):
    _, town, _ = planned
    walls = {}
    for s in town['segments']:
        walls.setdefault(s['bid'], []).append((*s['start'], *s['end']))

    def distance(x, y, x0, y0, x1, y1):
        dx, dy = x1 - x0, y1 - y0
        t = min(1, max(0, ((x - x0) * dx + (y - y0) * dy) / (dx * dx + dy * dy)))
        return math.hypot(x - x0 - t * dx, y - y0 - t * dy)

    for o in town['openings']:
        assert min(distance(o['p'][0], o['p'][1], *w) for w in walls[o['bid']]) < 0.05, o


def test_every_building_stands_on_the_ground(planned):
    name, town, site = planned
    assert set(site['bases']) == {str(b['bid']) for b in town['buildings']}
    if name == 'hill':
        base = {b['ref']: site['z0'] + site['bases'][str(b['bid'])] for b in town['buildings']}
        for p in hill.request()['buildings']:
            x = [q[0] - hill.CX for r in p['parts'] for g in r['polys'] for q in g['exterior']]
            assert 600 + hill.SLOPE * min(x) - 0.6 < base[p['ref']] < 600 + hill.SLOPE * max(x) + 0.6, p['ref']


def test_the_same_input_gives_the_same_plan(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir()
    b.mkdir()
    assert plan('andalusian', a) == plan('andalusian', b)


def test_roofs_seen_from_above_keep_their_cover_and_colour(tmp_path):
    import district, layout, prep

    with open(hill.write(tmp_path), encoding='utf-8') as f:
        q = json.load(f)
    seen = [('clay_tile', '#a0654a'), ('slate', '#505458'), ('clay_tile', '#a2674c'), ('gravel', '#b0aca4')]
    for i, b in enumerate(q['buildings']):
        for p in b['parts']:
            p['roof_cover'], p['roof_rgb'] = seen[i % len(seen)]
    district.convert(q, tmp_path, layout.load_style(q['style']))
    out = tmp_path / 'plan.json'
    run('scripts/prep.py', tmp_path / 'buildings.json', q['radius'], out, '--osm', tmp_path / 'streets.json')
    town = load(out)
    paints = town['roof_paint']
    assert sorted(p[0] for p in paints) == ['clay_tile', 'gravel', 'slate']  # (two close reds are one paint)
    assert all(0 <= p['top'] - prep.PAINTED < len(paints) for p in town['parts'])
    assert town['roofs'] and all(r['mat'] >= prep.PAINTED for r in town['roofs'])
    cover = {b['ref']: b['parts'][0]['roof_cover'] for b in q['buildings']}
    ref = {b['bid']: b['ref'] for b in town['buildings']}
    assert all(paints[p['top'] - prep.PAINTED][0] == cover[ref[p['bid']]] for p in town['parts'])


# everyday clutter: its outline in its own axes (from x, to x, from y, to y); a function where the size is in its arguments
OUTLINE = {
    'bicycle': (-0.88, 0.88, -0.30, 0.30),
    'moped': (-0.95, 0.92, -0.36, 0.36),
    'kick_scooter': (-0.60, 0.58, -0.24, 0.24),
    'parcels': (-0.62, 0.62, 0.02, 0.85),
    'bottle_crates': (-0.62, 0.62, 0.02, 0.5),
    'kegs': (-0.62, 0.62, 0.02, 0.5),
    'gas_bottles': (-0.33, 0.33, 0.02, 0.6),
    'cone': (-0.16, 0.16, -0.16, 0.16),
    'works_sign': (-0.32, 0.32, -0.3, 0.3),
    'skip': (-1.72, 1.72, -0.9, 0.9),
    'toilet': (-0.58, 0.58, -0.58, 0.58),
    'poster_column': (-0.7, 0.7, -0.7, 0.7),
    'utility_pole': (-0.17, 0.17, -0.17, 0.17),
    'stones': (-0.45, 0.45, -0.35, 0.35),
    'sand_heap': lambda a: (-a['r'], a['r'], -a['r'], a['r']),
    'trench': lambda a: (-a['L'] / 2, a['L'] / 2, -a['w'] / 2, a['w'] / 2),
    'works_fence': lambda a: (-a['L'] / 2, a['L'] / 2, -0.03, 0.03),
    'scaffold': lambda a: (-a['n'] * a['bay'] / 2, a['n'] * a['bay'] / 2, 0.05, 0.75),
}
OVERHEAD = ('cable_span', 'pole_wires')


def outline(r):
    kit, _, args = r['k'].partition('|')
    b = OUTLINE.get(kit)
    if b is None:
        return None
    x0, x1, y0, y1 = b(json.loads(args)) if callable(b) else b
    (x, y), c, s = r['p'][:2], math.cos(r['yaw']), math.sin(r['yaw'])
    return Polygon([(x + c * u - s * v, y + s * u + c * v) for u, v in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])


def test_clutter_stands_apart_and_off_the_lanes(planned):
    _, town, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - 0.02) for r in site['lanes']]
    houses = [Polygon(p['poly']).buffer(-0.02) for p in town['parts'] if p.get('z0', 0) < 2]
    things = [(r, outline(r)) for r in site['street']]
    things = [(r, a) for r, a in things if a is not None]
    for i, (r, a) in enumerate(things):
        assert not any(a.intersects(q) for q in lanes), r
        assert not any(a.intersects(q) for q in houses), r
        for q, b in things[:i]:
            assert not a.intersects(b), (r, q)
    others = [
        (r, Point(r['p'][:2]))
        for r in site['street']
        if r['k'].partition('|')[0]
        in ('car', 'person', 'tree', 'planter', 'park_bench', 'parasol', 'traffic_light', 'street_light', 'food_truck')
    ]
    assert not [(r, q) for r, a in things for q, b in others if a.intersects(b)]


def test_poles_stand_beside_the_asphalt(planned):
    """at a junction the line along one street comes to the other one"""
    _, _, site = planned
    road = [Polygon(g[0], g[1:]) for k in ('asphalt', 'gutter') for g in site['areas'][k]['polys'] if len(g[0]) > 3]
    for r in site['street']:
        if r['k'].startswith('utility_pole'):
            assert not any(q.contains(Point(r['p'][:2])) for q in road), r


def test_dirt_of_a_drain_lies_along_a_drain(planned):
    _, town, site = planned
    walls = [Polygon(p['poly']) for p in town['parts']]
    grates = [Point(r['p'][:2]) for r in site['street'] if r['k'].startswith('grate')]
    for r in site['wear']:
        if r['m'] == 'foot':
            p = Point(sum(q[0] for q in r['q']) / 4, sum(q[1] for q in r['q']) / 4)
            assert min(w.distance(p) for w in walls) < 1 or min((g.distance(p) for g in grates), default=9) < 1.2, r


def test_wires_hang_high_above_the_traffic(planned):
    _, _, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2) for r in site['lanes']]
    t = site['terrain']

    def ground(x, y):
        return t['h'][round((y - t['y0']) / t['step'])][round((x - t['x0']) / t['step'])] if t else 0.0

    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit in OVERHEAD:
            a = json.loads(args)
            L = a['L'] * r['s'][0] / 2
            c, s = math.cos(r['yaw']) * L, math.sin(r['yaw']) * L
            (x, y, z) = r['p']
            wire = LineString([(x - c, y - s), (x + c, y + s)])
            if any(wire.intersects(q) for q in lanes):
                assert z + min(a.get('dz', 0), 0) - 2 * L * 0.06 > ground(x, y) + 5.5, (
                    r
                )  # (lorries are up to 4.5 m high)


def test_every_pit_has_its_hole_in_the_pavement(planned):
    _, _, site = planned
    paved = [Polygon(g[0], g[1:]) for a in site['areas'].values() for g in a['polys'] if len(g[0]) > 3]
    for r in site['street']:
        if r['k'].startswith('trench'):
            assert not any(q.intersection(outline(r)).area > 0.02 for q in paved), r


def test_driving_lanes_are_empty(planned):
    """the traffic belongs to whoever uses the town: vehicles stand beside the lanes, and so does everything on the ground"""
    from street_life import CAR

    _, _, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - 0.02) for r in site['lanes']]
    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit in ('bulbs', 'grate', 'cover', *OVERHEAD):  # flat on the ground, or high above it
            continue
        x, y = r['p'][:2]
        shape = Point(x, y)
        if kit == 'car':
            l, w = CAR[json.loads(args).get('st', 'hatch')]
            c, s = math.cos(r['yaw']), math.sin(r['yaw'])
            shape = Polygon(
                [
                    (x + c * u * w / 2 - s * v * l / 2, y + s * u * w / 2 + c * v * l / 2)
                    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
            )
        assert not any(shape.intersects(a) for a in lanes), r
    assert not any(a.contains(Point(p['x'], p['y'])) for p in site['props'] for a in lanes)


# ======================================================================== trees
def test_every_tree_is_complete():
    """each species has its picture and its bark, and those of the street a form for narrow pavements"""
    import tree_table as T

    with open(os.path.join(ROOT, 'scripts', 'foliage.py'), encoding='utf-8') as f:
        drawn = f.read()
    for sp, S in T.SPECIES.items():
        assert (
            S['leaf'] in T.LEAF and S['bark'] in T.BARK and (f"'{S['leaf']}'" in drawn or f'{S["leaf"]}=' in drawn)
        ), sp
        for _kind, h, r, base, trunk in S['forms']:
            assert 0 < base < h and 0 < trunk < r, sp
    for sp in T.STREET:
        forms = T.SPECIES[sp]['forms']
        assert len(forms) == 4 and all(b[2] < a[2] for a in forms[:2] for b in forms[2:]), sp


@pytest.mark.parametrize('room,lane', [(1.2, 0.8), (2.2, 0.8), (3.0, 1.2), (5.0, 9.0), (0.5, 0.5)])
def test_a_street_tree_fits_its_place(room, lane):
    import random
    import tree_table as T

    for sp in T.SPECIES:
        for seed in range(20):
            m = T.fit(sp, room, lane, random.Random(seed))
            if m:
                _, _h, r, base, _ = T.form(sp, m[0])
                assert r * m[1] <= room + 1e-3
                assert r * m[1] <= lane + 1e-3 or base * m[1] >= T.HEIGHT_CLEAR - 3e-3


def test_trees_stay_off_walls_and_traffic(planned):
    """no crown in a facade; over the lanes only one that a lorry can pass under"""
    import tree_table as T

    _, town, site = planned
    walls = unary_union([Polygon(p['poly']) for p in town['parts'] if p['height'] > 3])
    lanes = unary_union([LineString(r['pts']).buffer(r['w'] / 2) for r in site['lanes']])
    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit not in ('tree', 'street_tree'):
            continue
        a = json.loads(args)
        s = r['s'][0]
        p = Point(r['p'][:2])
        _, _h, radius, base, _trunk = T.form(a['sp'], a['v'])
        if s <= 0.45:  # as small as they get; collisions.py leaves it out if it still touches
            continue
        assert walls.distance(p) >= radius * s - 0.05, r
        assert lanes.is_empty or lanes.distance(p) >= radius * s * 0.9 or base * s >= T.HEIGHT_CLEAR - 0.05, r


def test_a_tree_grows_the_same_way_and_simpler_with_distance(tmp_path, monkeypatch):
    import numpy as np
    import make_trees, tree_table as T

    sizes = []
    for run_ in (0, 1):
        monkeypatch.setattr(make_trees, 'OUT', str(tmp_path))
        make_trees.one(('orange', 3))
        d = np.load(tmp_path / 'orange_3.npz')
        sizes.append([len(d[f'q_{i}']) for i in range(2)] + [float(d['v_0'].sum())])
        _, h, r, _base, _ = T.form('orange', 3)
        v = d['v_0']
        assert (
            v[:, 2].min() > -0.6
            and v[:, 2].max() < h * 1.12
            and np.percentile(np.hypot(v[:, 0], v[:, 1]), 95) < r * 1.1
        )
    assert sizes[0] == sizes[1] and sizes[0][0] > 3 * sizes[0][1]


def test_trees_far_away_are_pictures_on_cards():
    """every tree has its own three places in the picture, and its cards are as large as the tree"""
    import numpy as np
    import tree_pictures as P

    used = np.zeros((P.SIZE[1], P.SIZE[0]), int)
    for i in range(len(P.ORDER)):
        for view in range(3):
            x, y, w, h = P.cell(i, view)
            assert x + w <= P.SIZE[0] and y + h <= P.SIZE[1]
            used[y : y + h, x : x + w] += 1
    assert used.max() == 1
    # a trunk and one spray of leaves, 5 m tall
    V = np.array(
        [[-0.1, 0, -0.2], [0.1, 0, -0.2], [0.1, 0, 3], [-0.1, 0, 3], [-2, -1, 3], [2, -1, 3], [2, 1, 5], [-2, 1, 5]],
        np.float32,
    )
    D = dict(
        v_0=V,
        q_0=np.array([[0, 1, 2, 3], [4, 5, 6, 7]]),
        mat_0=np.array([0, 1]),
        uv_0=np.array([[[0, 0], [1, 0], [1, 1], [0, 1]]] * 2, np.float32),
        no_0=np.tile(np.float32([0, 0, 1]), (2, 4, 1)),
    )
    v, q, _uv = P.cards(0, D)
    assert (
        len(q) == 5 and len(np.unique(q)) == 20 and v.min(0).tolist() == [-2, -1, 0] and v.max(0).tolist() == [2, 1, 5]
    )
    n = np.cross(v[q[:, 1]] - v[q[:, 0]], v[q[:, 2]] - v[q[:, 0]])
    assert (np.sign(n).round() == [[0, -1, 0], [0, 1, 0], [1, 0, 0], [-1, 0, 0], [0, 0, 1]]).all()  # both sides, and up
    leaf = np.ones((8, 8, 4), np.float32)
    leaf[:, 4:, 3] = 0  # the right half of the spray is empty
    _colour, cover, normals = P.take(D, [np.ones((2, 2, 4), np.float32), leaf], 0)
    h, w = cover.shape
    assert cover[: h // 4, : w // 2 - 2].min() > 0.7 and cover[: h // 4, w // 2 + 2 :].max() == 0
    assert np.allclose(normals[h // 8, w // 4], [0, 1, 0])  # up in the world is up in the picture


def test_trees_far_away_are_seen_from_all_sides():
    """a pole with a red leaf to the east and a blue one to the south: each picture has them where its eye sees them"""
    import numpy as np
    import tree_views as W

    def leaf(x, y, z):  # both sides of an upright and of a flat square, 0.8 m wide (x east, y north, z up)
        flat = np.array([[-0.4, -0.4, 0], [0.4, -0.4, 0], [0.4, 0.4, 0], [-0.4, 0.4, 0]])
        turned = [flat, flat[:, [0, 2, 1]], flat[:, [2, 0, 1]]]
        return [q[::s] + [x, y, z] for q in turned for s in (1, -1)]

    quads = np.array([*leaf(2, 0, 3), *leaf(0, -2, 3), *leaf(0, 0, 6)], np.float32)
    n = np.cross(quads[:, 1] - quads[:, 0], quads[:, 2] - quads[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True)
    D = dict(
        v=quads.reshape(-1, 3),
        q=np.arange(len(quads) * 4).reshape(-1, 4),
        mat=np.repeat([0, 1, 2], 6),
        uv=np.tile(np.float32([[0, 0], [1, 0], [1, 1], [0, 1]]), (len(quads), 1, 1)),
        no=np.repeat(n[:, None], 4, 1).astype(np.float32),
    )
    paint = [np.float32([[[*c, 1]]]) for c in ((0.8, 0, 0), (0, 0, 0.8), (0, 0.8, 0))]
    a = W.atlases(D, paint, grid=5, px=32)
    c, r = a['centre'], a['radius']
    places = np.array([[2, 3, 0], [0, 3, 2]]) - c  # y up, z south
    for i, j in ((0, 0), (4, 4), (4, 1), (2, 2), (1, 3)):
        d = W.direction(i, j, 5)
        right, up, eye = W.axes(d)
        assert np.allclose(np.cross(right, up), eye) and abs(np.linalg.norm(d) - 1) < 1e-9 and d[1] >= 0
        cell = np.s_[j * 32 : j * 32 + 32, i * 32 : i * 32 + 32]
        seen, nor = a['colour'][cell], a['normal'][cell]
        for p, channel in zip(places, (0, 2), strict=True):
            x, y = (p @ right / r + 1) * 16, (1 - p @ up / r) * 16
            on = (seen[..., 3] > 200) & (seen[..., channel] > 100)
            if min(abs(p @ right - q @ right) + abs(p @ up - q @ up) for q in places if q is not p) < 1.5:
                continue  # one before the other
            v, u = np.nonzero(on)
            assert abs(u.mean() + 0.5 - x) < 1.2 and abs(v.mean() + 0.5 - y) < 1.2
            high = nor[on][:, 3] / 255 * 2 - 1
            assert abs(high.mean() - p @ eye / r) < 0.1  # how far it stands out towards the eye
            assert ((nor[on][:, :3] / 255 * 2 - 1) @ eye).min() > -0.1  # what is seen faces the eye


def test_what_blender_reads_needs_only_numpy():
    """the Python inside Blender has neither PIL nor scipy, unlike the bpy module"""
    code = "import sys; sys.path.insert(0, 'scripts'); sys.modules.update(PIL=None, scipy=None); import tree_pictures, tree_table"
    subprocess.run([sys.executable, '-c', code], cwd=ROOT, check=True)


def test_a_corner_with_two_points_stays_a_corner():
    """the tower of a palace became a triangle: both points at its corner went, each because of the other"""
    import roofs

    assert len(roofs.clean([(0, 0), (6, 0), (6, 6), (6, 6.05), (0, 6)])) == 4
    assert len(roofs.clean([(0, 0), (6, 0), (6.05, 0), (6, 6), (0, 6)])) == 4
    assert len(roofs.clean([(6.05, 0), (6, 6), (0, 6), (0, 0), (6, 0)])) == 4


def test_curated_streets_are_drawn_as_given(tmp_path):
    """the roadway, its kerbs and its paint come from "roads" of the request (district.py): the lanes of the traffic simulation"""
    import district, layout

    def at(*pts):
        return [[hill.CX + x, hill.CY + y] for x, y in pts]

    def ring(r, n=32):
        return at(*[(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n)) for k in range(n)])

    with open(hill.write(tmp_path), encoding='utf-8') as f:
        q = json.load(f)
    q['buildings'] = [b for b in q['buildings'] if b['ref'] in ('terrace0', 'large')]
    street = {
        'highway': 'tertiary',
        'oneway': False,
        'lanes': 2,
        'lane_width': 3.0,
        'width': 6.4,
        'park': [0, 0],
        'bridge': False,
        'tunnel': False,
    }
    q['roads'] = {
        'streets': [
            {'id': 'w1', 'pts': at((-60, 0), (-14, 0)), **street},
            {'id': 'w2', 'pts': at((14, 0), (60, 0)), **street},
            {'id': 'w3', 'pts': at((0, 40), (0, 80)), **street, 'bridge': True},
        ],
        'junctions': [
            {
                'id': 'j1',
                'kind': 'roundabout',
                'highway': 'tertiary',
                'xy': at((0, 0))[0],
                'rings': [ring(14.2), ring(8)],
                'bridge': False,
            }
        ],
        'marks': [
            {'kind': 'centre', 'pts': at((-50, 0), (-18, 0)), 'width': 0.1, 'dash': 2},
            {'kind': 'zebra', 'pts': at((25, -3), (25, 3)), 'width': 6, 'dash': 0},
            {'kind': 'yield', 'pts': at((-15, -3), (-15, 0)), 'width': 3, 'dash': 0},
        ],
        'islands': [{'id': 'rb1', 'rings': [ring(8)]}],
    }
    district.convert(q, tmp_path, layout.load_style(q['style']))
    b, s, i, site = (tmp_path / f for f in ('buildings.json', 'streets.json', 'p.json', 'site.json'))
    run(
        'scripts/prep.py',
        b,
        q['radius'],
        i,
        '--osm',
        s,
        '--dem',
        tmp_path / q['dem'],
        '--ring',
        q['ring'],
        '--style',
        q['style'],
    )
    run('scripts/prep_site.py', i, b, s, tmp_path / q['dem'], site)
    site = load(site)
    paved = {k: [Polygon(p[0], p[1:]) for p in v['polys']] for k, v in site['areas'].items()}

    def on(k, x, y):
        return any(g.contains(Point(x, y)) for g in paved.get(k, []))

    assert on('asphalt', 11, 0) and on('asphalt', 0, -11) and on('asphalt', -20, 2.5) and not on('asphalt', -20, 4)
    assert on('grass', 0, 0) and not on('sidewalk', 0, 0)
    assert not on('asphalt', 1, 25)  # neither the street of the map nor the bridge
    assert len(site['crossings']) == 1 and abs(site['crossings'][0]['a'][0] - 25) < 0.01
    paint = [Polygon([c[:2] for c in r['q']]).centroid for r in site['wear'] if r['m'].startswith('paint')]
    assert any(-50 < p.x < -18 and abs(p.y) < 0.1 for p in paint) and any(
        abs(p.x + 15) < 0.3 and -3 < p.y < 0 for p in paint
    )  # the centre line, the give-way line
    assert not any(-17 < p.x < -16 and abs(p.y) < 0.1 for p in paint)
    assert len(site['lanes']) == 2


def test_public_buildings_fly_the_flags_of_their_place():
    import facade, layout

    def civic(preset):
        return facade.choose_style('town hall', 1900, '', 3, [], preset, {'family': 'civic'}, None)['flags']

    assert civic(layout.load_style('andalusian')['buildings']) == ['spain', 'andalusia', 'eu']
    assert civic({'lang': 'es'}) == ['spain', 'eu']  # anywhere else in Spain
    assert civic({'lang': 'de'}) == ['eu']


@pytest.fixture(scope='module')
def named(tmp_path_factory):
    """public buildings with a name: every kind that shows one, two to five floors, narrow and wide, several looks (they follow from ref)"""
    import layout, district

    folder = tmp_path_factory.mktemp('named')
    with open(hill.write(folder), encoding='utf-8') as f:
        q = json.load(f)
    q['buildings'] = [
        {
            **hill.building(
                f'{kind}{i}',
                (hill.rect(-150 + 45 * i, -120 + 50 * k, 12 + 6 * i, 14 + 2 * i), 2 + (i + k) % 4),
                use='4_3_publicServices',
                year=1890,
            ),
            'kind': kind,
            'name': 'Palacio de los Vargas',
        }
        for k, kind in enumerate(('palace', 'museum', 'market', 'school', 'theatre'))
        for i in range(6)
    ]
    q['ways'] = [
        {
            'id': f'w{k}',
            'pts': [[hill.CX - 170, hill.CY - 126 + 50 * k], [hill.CX + 170, hill.CY - 126 + 50 * k]],
            'nodes': [2 * k, 2 * k + 1],
            'tags': {'highway': 'residential'},
        }
        for k in range(5)
    ]
    b, s, out = (folder / f for f in ('buildings.json', 'streets.json', 'named.json'))
    district.convert(q, folder, layout.load_style('andalusian'))
    run('scripts/prep.py', b, 1e6, out, '--osm', s, '--ring', 0, '--style', 'andalusian')
    return load(out)


def test_names_are_clear_of_windows_and_pilasters(named):
    walls, shown = {}, 0
    for r in named['decor']:
        walls.setdefault(r['bid'], []).append((*r['k'].split('|', 1), r['p'], r['yaw']))
    for r in named['decor']:
        kit, args = r['k'].split('|', 1)
        if kit not in ('lettering', 'wall_sign'):
            continue
        shown += 1
        a, p = json.loads(args), r['p']
        h = a['h']
        w = min(a['w'], len(a['text']) * h * 0.92)  # (capitals: .95 of h high, at most .92 of it wide)
        c, s = math.cos(r['yaw']), math.sin(r['yaw'])
        for k, b, q, yaw in walls[r['bid']]:
            u, n = (q[0] - p[0]) * c + (q[1] - p[1]) * s, (q[1] - p[1]) * c - (q[0] - p[0]) * s
            b = json.loads(b)
            if abs(n) > 0.5 or abs(math.sin(yaw - r['yaw'])) > 0.1:
                continue
            if k in ('pane', 'surround', 'hall_window', 'door'):
                side = (
                    {'quoin': (0.30, 0.36), 'mould': (0.17, 0.17)}.get(b.get('st'), (0.13, 0.13))
                    if k == 'surround'
                    else (0, 0)
                )
                half, low, high = b['w'] / 2 + side[0], q[2] + b.get('z', 0), q[2] + b.get('z', 0) + b['h'] + side[1]
            elif k == 'pilaster':
                half, low, high = 0.29, q[2], q[2] + b['h']
            elif k == 'model':
                half, low, high = 0.3, q[2] - 0.3, q[2] + 0.3
            else:
                continue
            assert abs(u) > w / 2 + half or high < p[2] - h / 2 or low > p[2] + h / 2, (r, k, b, q)
    assert shown > 20


def test_wear_lies_on_the_ground_and_has_a_picture(planned):
    _, _, site = planned
    with open(os.path.join(ROOT, 'blender/materials.py'), encoding='utf-8') as f:
        source = f.read()
    assert site['wear'] and all(r['on'] in 'rwa' and 0 < r['z'] < 40 and len(r['q']) == 4 for r in site['wear'])
    assert all(r['m'].partition('_')[0] in source for r in site['wear'])
    for r in site['wear']:
        assert Polygon([q[:2] for q in r['q']]).is_valid, r


def test_worn_lanes_can_still_be_driven(planned):
    """the ground is uneven, but a lane stays within wear.LANE of the smooth terrain, without steps, and no kerb stands in it"""

    name, _, site = planned
    g = site['terrain']
    k = g['step']
    if name != 'hill':  # (the terrain of the invented towns is level)
        for r in site['lanes']:
            l = LineString(r['pts'])
            was = None
            for i in range(int(l.length / 0.5)):
                x, y = l.interpolate(i * 0.5).coords[0][:2]
                u, v = int(round((x - g['x0']) / k)), int(round((y - g['y0']) / k))
                if 0 <= u < g['nx'] and 0 <= v < g['ny']:
                    z = g['road'][v][u]
                    assert was is None or abs(z - was) < 0.04, (r, x, y)
                    was = z
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - 0.05) for r in site['lanes']]
    assert not any(a.contains(Point(s['p'][:2])) for s in site['kerbs'] for a in lanes)


def test_no_wear_leaves_the_ground_as_new(tmp_path):
    import numpy as np
    import wear
    from shapely.geometry import box

    road = box(0, 0, 60, 8)
    args = (box(0, -10, 60, 20), road, box(0, 14, 60, 20), [LineString([(0, 4), (60, 4)])], [], [])
    x, y = np.meshgrid(np.arange(3, 57, 0.5), np.arange(0.5, 7.6, 0.5))
    new, old = wear.Relief(*args, k=0.0), wear.Relief(*args, k=1.0)
    assert abs(new.road(x, y)).max() == 0 and abs(new.walk(x, y)).max() == 0
    z = old.road(x, y)
    assert z.max() - z.min() > 0.02 and abs(z).max() <= wear.LANE


def test_one_more_draw_in_one_place_leaves_the_rest_of_the_town(tmp_path, monkeypatch):
    """random choices hang on a key (kind and place), not on what was drawn before: a feature that draws more often, as
    after a change to it, leaves all the others as they were"""
    import prep_site, street_life

    name = 'andalusian'
    b, s, i = (tmp_path / f for f in ('buildings.json', 'streets.json', 'town.json'))
    run('scripts/layout.py', name, b, s)
    run('scripts/prep.py', b, 1e6, i, '--osm', s, '--ring', 0, '--style', name)

    def street(out):
        monkeypatch.setattr(sys, 'argv', ['prep_site.py', str(i), str(b), str(s), '-', str(tmp_path / out)])
        prep_site.main()
        return sorted(json.dumps(p, sort_keys=True) for p in load(tmp_path / out)['street'])

    def kinds(rows):
        return {json.loads(p)['k'].split('|')[0] for p in rows}

    was = street('a.json')
    assert len(was) > 150
    wall_side = street_life.StreetLife.wall_side

    def more(self):
        for _ in range(7):  # (what a new kind of thing along the walls would draw first)
            self.rnd.random()
        wall_side(self)

    monkeypatch.setattr(street_life.StreetLife, 'wall_side', more)
    assert street('b.json') == was

    def other(self):  # everything along the walls is drawn anew ...
        seed, self.seed0 = self.seed0, f'{self.seed0} other'
        wall_side(self)
        self.seed0 = seed

    monkeypatch.setattr(street_life.StreetLife, 'wall_side', other)
    new = street('c.json')
    gone, come = set(was) - set(new), set(new) - set(was)
    assert gone and come
    # ... and nothing else moves but what steps aside for it: no terrace, sail or parked car
    assert not kinds(gone | come) & {'terrace_set', 'sail', 'car', 'awning', 'garland'}, kinds(gone | come)
    assert len(gone) < 0.3 * len(was), (len(gone), len(was), kinds(gone | come))
