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


def test_curated_streets_are_drawn_as_given(tmp_path):
    """the roadway, its kerbs and its paint come from "roads" of the request (district.py): the lanes of the traffic simulation"""
    import district, layout
    at = lambda *pts: [[hill.CX + x, hill.CY + y] for x, y in pts]
    ring = lambda r, n=32: at(*[(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n)) for k in range(n)])
    with open(hill.write(tmp_path), encoding='utf-8') as f:
        q = json.load(f)
    q['buildings'] = [b for b in q['buildings'] if b['ref'] in ('terrace0', 'large')]
    street = {'highway': 'tertiary', 'oneway': False, 'lanes': 2, 'lane_width': 3.0, 'width': 6.4, 'park': [0, 0], 'bridge': False, 'tunnel': False}
    q['roads'] = {'streets': [{'id': 'w1', 'pts': at((-60, 0), (-14, 0)), **street}, {'id': 'w2', 'pts': at((14, 0), (60, 0)), **street},
                              {'id': 'w3', 'pts': at((0, 40), (0, 80)), **street, 'bridge': True}],
                  'junctions': [{'id': 'j1', 'kind': 'roundabout', 'highway': 'tertiary', 'xy': at((0, 0))[0], 'rings': [ring(14.2), ring(8)], 'bridge': False}],
                  'marks': [{'kind': 'centre', 'pts': at((-50, 0), (-18, 0)), 'width': .1, 'dash': 2}, {'kind': 'zebra', 'pts': at((25, -3), (25, 3)), 'width': 6, 'dash': 0},
                            {'kind': 'yield', 'pts': at((-15, -3), (-15, 0)), 'width': 3, 'dash': 0}],
                  'islands': [{'id': 'rb1', 'rings': [ring(8)]}]}
    district.convert(q, tmp_path, layout.load_style(q['style']))
    b, s, i, site = (tmp_path / f for f in ('buildings.json', 'streets.json', 'p.json', 'site.json'))
    run('scripts/prep.py', b, q['radius'], i, '--osm', s, '--dem', tmp_path / q['dem'], '--ring', q['ring'], '--style', q['style'])
    run('scripts/prep_site.py', i, b, s, tmp_path / q['dem'], site)
    site = load(site)
    paved = {k: [Polygon(p[0], p[1:]) for p in v['polys']] for k, v in site['areas'].items()}
    on = lambda k, x, y: any(g.contains(Point(x, y)) for g in paved.get(k, []))
    assert on('asphalt', 11, 0) and on('asphalt', 0, -11) and on('asphalt', -20, 2.5) and not on('asphalt', -20, 4)
    assert on('grass', 0, 0) and not on('sidewalk', 0, 0)
    assert not on('asphalt', 1, 25)                                             # neither the street of the map nor the bridge
    assert len(site['crossings']) == 1 and abs(site['crossings'][0]['a'][0] - 25) < .01
    assert {l['kind'] for l in site['lines']} == {0, 1}
    assert len(site['lanes']) == 2


def test_public_buildings_fly_the_flags_of_their_place():
    import facade, layout
    civic = lambda preset: facade.choose_style('town hall', 1900, '', 3, [], preset, {'family': 'civic'}, None)['flags']
    assert civic(layout.load_style('andalusian')['buildings']) == ['spain', 'andalusia', 'eu']
    assert civic({'lang': 'es'}) == ['spain', 'eu']                     # anywhere else in Spain
    assert civic({'lang': 'de'}) == ['eu']


@pytest.fixture(scope='module')
def named(tmp_path_factory):
    """public buildings with a name: every kind that shows one, two to five floors, narrow and wide, several looks (they follow from ref)"""
    import layout, district
    folder = tmp_path_factory.mktemp('named')
    with open(hill.write(folder), encoding='utf-8') as f:
        q = json.load(f)
    q['buildings'] = [{**hill.building(f'{kind}{i}', (hill.rect(-150 + 45 * i, -120 + 50 * k, 12 + 6 * i, 14 + 2 * i), 2 + (i + k) % 4), use='4_3_publicServices', year=1890),
                       'kind': kind, 'name': 'Palacio de los Vargas'} for k, kind in enumerate(('palace', 'museum', 'market', 'school', 'theatre')) for i in range(6)]
    q['ways'] = [{'id': f'w{k}', 'pts': [[hill.CX - 170, hill.CY - 126 + 50 * k], [hill.CX + 170, hill.CY - 126 + 50 * k]], 'nodes': [2 * k, 2 * k + 1], 'tags': {'highway': 'residential'}} for k in range(5)]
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
        h = a['h']; w = min(a['w'], len(a['text']) * h * .92)                   # (capitals: .95 of h high, at most .92 of it wide)
        c, s = math.cos(r['yaw']), math.sin(r['yaw'])
        for k, b, q, yaw in walls[r['bid']]:
            u, n = (q[0] - p[0]) * c + (q[1] - p[1]) * s, (q[1] - p[1]) * c - (q[0] - p[0]) * s
            b = json.loads(b)
            if abs(n) > .5 or abs(math.sin(yaw - r['yaw'])) > .1:
                continue
            if k in ('pane', 'surround', 'hall_window', 'door'):
                side = {'quoin': (.30, .36), 'mould': (.17, .17)}.get(b.get('st'), (.13, .13)) if k == 'surround' else (0, 0)
                half, low, high = b['w'] / 2 + side[0], q[2] + b.get('z', 0), q[2] + b.get('z', 0) + b['h'] + side[1]
            elif k == 'pilaster':
                half, low, high = .29, q[2], q[2] + b['h']
            elif k == 'model':
                half, low, high = .3, q[2] - .3, q[2] + .3
            else:
                continue
            assert abs(u) > w / 2 + half or high < p[2] - h / 2 or low > p[2] + h / 2, (r, k, b, q)
    assert shown > 20
