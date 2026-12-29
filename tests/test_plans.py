"""Everything before Blender: every style, and the small place on a slope (hill.py), from the layout or the map to the planned pieces."""
import json, math, os, subprocess, sys

import pytest
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

import hill

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STYLES = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json'))


def run(*a):
    r = subprocess.run([sys.executable, *map(str, a)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace')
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
        run('scripts/prep.py', b, q['radius'], i, '--osm', s, '--dem', folder / q['dem'], '--ring', q['ring'], '--style', q['style'])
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
    assert {r['bid'] for r in town['openings']} <= ids                   # (none at all where the walls are curtains of glass)
    assert all(p['height'] > 0 for p in town['parts'])


def test_footprints_are_valid_and_apart(planned):
    _, town, _ = planned
    shapes = [Polygon(p['poly']) for p in town['parts']]
    assert all(s.is_valid and s.exterior.is_ccw and s.area > .5 for s in shapes)
    for i, a in enumerate(shapes):
        for b in shapes[:i]:
            assert a.intersection(b).area < .5                              # (medieval walls lean on each other)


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
        assert min(distance(o['p'][0], o['p'][1], *w) for w in walls[o['bid']]) < .05, o


def test_every_building_stands_on_the_ground(planned):
    name, town, site = planned
    assert set(site['bases']) == {str(b['bid']) for b in town['buildings']}
    if name == 'hill':
        base = {b['ref']: site['z0'] + site['bases'][str(b['bid'])] for b in town['buildings']}
        for p in hill.request()['buildings']:
            x = [q[0] - hill.CX for r in p['parts'] for g in r['polys'] for q in g['exterior']]
            assert 600 + hill.SLOPE * min(x) - .6 < base[p['ref']] < 600 + hill.SLOPE * max(x) + .6, p['ref']


def test_the_same_input_gives_the_same_plan(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    a.mkdir(); b.mkdir()
    assert plan('andalusian', a) == plan('andalusian', b)


def test_driving_lanes_are_empty(planned):
    """the traffic belongs to whoever uses the town: vehicles stand beside the lanes, and so does everything on the ground"""
    from street_life import CAR
    _, _, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - .02) for r in site['lanes']]
    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit in ('spot', 'bulbs', 'grate', 'cover'):              # flat on the ground, or high above it
            continue
        x, y = r['p'][:2]
        shape = Point(x, y)
        if kit == 'car':
            l, w = CAR[json.loads(args).get('st', 'hatch')]
            c, s = math.cos(r['yaw']), math.sin(r['yaw'])
            shape = Polygon([(x + c * u * w / 2 - s * v * l / 2, y + s * u * w / 2 + c * v * l / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        assert not any(shape.intersects(a) for a in lanes), r
    assert not any(a.contains(Point(p['x'], p['y'])) for p in site['props'] for a in lanes)


# ======================================================================== trees
def test_every_tree_is_complete():
    """each species has its picture and its bark, and those of the street a form for narrow pavements"""
    import tree_table as T
    files = [open(os.path.join(ROOT, *p), encoding='utf-8').read() for p in (('scripts', 'foliage.py'), ('blender', 'world_materials.py'))]
    for sp, S in T.SPECIES.items():
        assert all(f"'{S['leaf']}'" in f or f"{S['leaf']}=" in f for f in files), sp
        for kind, h, r, base, trunk in S['forms']:
            assert 0 < base < h and 0 < trunk < r, sp
    for sp in T.STREET:
        forms = T.SPECIES[sp]['forms']
        assert len(forms) == 4 and all(b[2] < a[2] for a in forms[:2] for b in forms[2:]), sp


@pytest.mark.parametrize('room,lane', [(1.2, .8), (2.2, .8), (3.0, 1.2), (5.0, 9.0), (.5, .5)])
def test_a_street_tree_fits_its_place(room, lane):
    import random
    import tree_table as T
    for sp in T.SPECIES:
        for seed in range(20):
            m = T.fit(sp, room, lane, random.Random(seed))
            if m:
                _, h, r, base, _ = T.form(sp, m[0])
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
        a = json.loads(args); s = r['s'][0]; p = Point(r['p'][:2]); _, h, radius, base, trunk = T.form(a['sp'], a['v'])
        if s <= .45:                                                 # as small as they get; collisions.py leaves it out if it still touches
            continue
        assert walls.distance(p) >= radius * s - .05, r
        assert lanes.is_empty or lanes.distance(p) >= radius * s * .9 or base * s >= T.HEIGHT_CLEAR - .05, r


def test_a_tree_grows_the_same_way_and_simpler_with_distance(tmp_path, monkeypatch):
    import numpy as np
    import make_trees, tree_table as T
    sizes = []
    for run_ in (0, 1):
        monkeypatch.setattr(make_trees, 'OUT', str(tmp_path))
        make_trees.one(('orange', 3))
        d = np.load(tmp_path / 'orange_3.npz')
        sizes.append([len(d[f'q_{i}']) for i in range(3)] + [float(d['v_0'].sum())])
        _, h, r, base, _ = T.form('orange', 3)
        v = d['v_0']
        assert v[:, 2].min() > -.6 and v[:, 2].max() < h * 1.12 and np.percentile(np.hypot(v[:, 0], v[:, 1]), 95) < r * 1.1
    assert sizes[0] == sizes[1] and sizes[0][0] > 3 * sizes[0][1] > 6 * sizes[0][2]


def test_a_corner_with_two_points_stays_a_corner():
    """the tower of a palace became a triangle: both points at its corner went, each because of the other"""
    import roofs
    assert len(roofs.clean([(0, 0), (6, 0), (6, 6), (6, 6.05), (0, 6)])) == 4
    assert len(roofs.clean([(0, 0), (6, 0), (6.05, 0), (6, 6), (0, 6)])) == 4
    assert len(roofs.clean([(6.05, 0), (6, 6), (0, 6), (0, 0), (6, 0)])) == 4
