"""Everything before Blender: every style, and the small place on a slope (hill.py), from the layout or the map to the planned pieces."""
import json, math, os, subprocess, sys

import pytest
from shapely.geometry import LineString, Point, Polygon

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


# everyday clutter: its outline in its own axes (from x, to x, from y, to y); a function where the size is in its arguments
OUTLINE = {
    'bicycle': (-.88, .88, -.30, .30), 'moped': (-.95, .92, -.36, .36), 'kick_scooter': (-.60, .58, -.24, .24), 'parcels': (-.62, .62, .02, .85), 'bottle_crates': (-.62, .62, .02, .5),
    'kegs': (-.62, .62, .02, .5), 'gas_bottles': (-.33, .33, .02, .6), 'cone': (-.16, .16, -.16, .16), 'works_sign': (-.32, .32, -.3, .3), 'skip': (-1.72, 1.72, -.9, .9), 'toilet': (-.58, .58, -.58, .58),
    'poster_column': (-.7, .7, -.7, .7), 'utility_pole': (-.17, .17, -.17, .17), 'stones': (-.45, .45, -.35, .35), 'sand_heap': lambda a: (-a['r'], a['r'], -a['r'], a['r']),
    'trench': lambda a: (-a['L'] / 2, a['L'] / 2, -a['w'] / 2, a['w'] / 2), 'works_fence': lambda a: (-a['L'] / 2, a['L'] / 2, -.03, .03), 'scaffold': lambda a: (-a['n'] * a['bay'] / 2, a['n'] * a['bay'] / 2, .05, .75)}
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
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - .02) for r in site['lanes']]
    houses = [Polygon(p['poly']).buffer(-.02) for p in town['parts'] if p.get('z0', 0) < 2]
    things = [(r, outline(r)) for r in site['street']]
    things = [(r, a) for r, a in things if a is not None]
    for i, (r, a) in enumerate(things):
        assert not any(a.intersects(q) for q in lanes), r
        assert not any(a.intersects(q) for q in houses), r
        for q, b in things[:i]:
            assert not a.intersects(b), (r, q)
    others = [(r, Point(r['p'][:2])) for r in site['street'] if r['k'].partition('|')[0] in ('car', 'person', 'tree', 'planter', 'park_bench', 'parasol', 'traffic_light', 'street_light', 'food_truck')]
    assert not [(r, q) for r, a in things for q, b in others if a.intersects(b)]


def test_wires_hang_high_above_the_traffic(planned):
    _, _, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2) for r in site['lanes']]
    t = site['terrain']
    ground = lambda x, y: t['h'][round((y - t['y0']) / t['step'])][round((x - t['x0']) / t['step'])] if t else 0.0
    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit in OVERHEAD:
            a = json.loads(args); L = a['L'] * r['s'][0] / 2; c, s = math.cos(r['yaw']) * L, math.sin(r['yaw']) * L; (x, y, z) = r['p']
            wire = LineString([(x - c, y - s), (x + c, y + s)])
            if any(wire.intersects(q) for q in lanes):
                assert z + min(a.get('dz', 0), 0) - 2 * L * .06 > ground(x, y) + 5.5, r          # (lorries are up to 4.5 m high)


def test_every_pit_has_its_hole_in_the_pavement(planned):
    _, _, site = planned
    paved = [Polygon(g[0], g[1:]) for a in site['areas'].values() for g in a['polys'] if len(g[0]) > 3]
    for r in site['street']:
        if r['k'].startswith('trench'):
            assert not any(q.intersection(outline(r)).area > .02 for q in paved), r


def test_driving_lanes_are_empty(planned):
    """the traffic belongs to whoever uses the town: vehicles stand beside the lanes, and so does everything on the ground"""
    from street_life import CAR
    _, _, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - .02) for r in site['lanes']]
    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit in ('spot', 'bulbs', 'grate', 'cover', *OVERHEAD):              # flat on the ground, or high above it
            continue
        x, y = r['p'][:2]
        shape = Point(x, y)
        if kit == 'car':
            l, w = CAR[json.loads(args).get('st', 'hatch')]
            c, s = math.cos(r['yaw']), math.sin(r['yaw'])
            shape = Polygon([(x + c * u * w / 2 - s * v * l / 2, y + s * u * w / 2 + c * v * l / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        assert not any(shape.intersects(a) for a in lanes), r
    assert not any(a.contains(Point(p['x'], p['y'])) for p in site['props'] for a in lanes)
