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


def test_driving_lanes_are_empty(planned):
    """the traffic belongs to whoever uses the town: vehicles stand beside the lanes, and so does everything on the ground"""
    from street_life import CAR
    _, _, site = planned
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - .02) for r in site['lanes']]
    for r in site['street']:
        kit, _, args = r['k'].partition('|')
        if kit in ('bulbs', 'grate', 'cover'):              # flat on the ground, or high above it
            continue
        x, y = r['p'][:2]
        shape = Point(x, y)
        if kit == 'car':
            l, w = CAR[json.loads(args).get('st', 'hatch')]
            c, s = math.cos(r['yaw']), math.sin(r['yaw'])
            shape = Polygon([(x + c * u * w / 2 - s * v * l / 2, y + s * u * w / 2 + c * v * l / 2) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        assert not any(shape.intersects(a) for a in lanes), r
    assert not any(a.contains(Point(p['x'], p['y'])) for p in site['props'] for a in lanes)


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
    import wear
    name, _, site = planned
    g = site['terrain']; k = g['step']
    if name != 'hill':                                                  # (the terrain of the invented towns is level)
        for r in site['lanes']:
            l = LineString(r['pts']); was = None
            for i in range(int(l.length / .5)):
                x, y = l.interpolate(i * .5).coords[0][:2]
                u, v = int(round((x - g['x0']) / k)), int(round((y - g['y0']) / k))
                if 0 <= u < g['nx'] and 0 <= v < g['ny']:
                    z = g['road'][v][u]
                    assert was is None or abs(z - was) < .04, (r, x, y)
                    was = z
    lanes = [LineString(r['pts']).buffer(r['w'] / 2 - .05) for r in site['lanes']]
    assert not any(a.contains(Point(s['p'][:2])) for s in site['kerbs'] for a in lanes)


def test_no_wear_leaves_the_ground_as_new(tmp_path):
    import numpy as np
    import wear
    from shapely.geometry import box
    road = box(0, 0, 60, 8)
    args = (box(0, -10, 60, 20), road, box(0, 14, 60, 20), [LineString([(0, 4), (60, 4)])], [], [])
    x, y = np.meshgrid(np.arange(3, 57, .5), np.arange(.5, 7.6, .5))
    new, old = wear.Relief(*args, k=0.0), wear.Relief(*args, k=1.0)
    assert abs(new.road(x, y)).max() == 0 and abs(new.walk(x, y)).max() == 0
    z = old.road(x, y)
    assert .02 < z.max() - z.min() and abs(z).max() <= wear.LANE
