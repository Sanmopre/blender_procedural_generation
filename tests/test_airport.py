"""The plan of an airport: invented runway, apron, terminal with gates, hangar and car park, no Blender needed."""
import math

import numpy as np
import pytest
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import airport_plan

X, Y = 500000.0, 4100000.0                                               # anywhere


def poly(x0, y0, x1, y1): return {'exterior': [[X + x, Y + y] for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0))], 'holes': []}


def line(i, kind, width, *pts, ref=''): return {'id': i, 'kind': kind, 'ref': ref, 'width': width, 'pts': [[X + x, Y + y] for x, y in pts]}


def house(ref, building, p, name='', **k): return {'ref': ref, 'osm_ids': [ref], 'building': building, 'name': name, 'height': None, 'levels': None, 'polys': [p], **k}


def request(**more):
    return {'contract': 1, 'name': 'nowhere', 'crs': 'EPSG:25830', 'dem': '', 'part': None, 'lettering': 'Nowhere', 'code': 'XXX', 'aircraft': 1.0, 'look': {}, 'field': [poly(-900, -500, 900, 400)],
            'aprons': [{'id': 'a', 'ref': '', 'surface': '', **poly(-260, 0, 260, 150)}],
            'lines': [line('r', 'runway', 45, (-900, -300), (900, -300), ref='09/27'), line('t', 'taxiway', 23, (-600, -60), (600, -60), ref='A'), line('u', 'taxiway', 23, (0, -60), (0, 40), ref='B')],
            'points': [{'id': f'g{i}', 'kind': 'gate', 'ref': str(i + 1), 'xy': [X - 100 + 50 * i, Y + 150]} for i in range(5)],
            'buildings': [house('t1', 'terminal', poly(-140, 150, 140, 200), 'Terminal'), house('h1', 'hangar', poly(170, 151, 250, 215)), house('s1', 'service', poly(-200, 160, -192, 166))],
            'ways': [], 'areas': [{'tag': 'parking', 'name': '', 'polys': [poly(-130, 230, 90, 300)]}], 'nodes': [], **more}


@pytest.fixture(scope='module')
def plan(): return airport_plan.Plan(request(), lambda x, y: 50 + .004 * (np.asarray(x) - X))


def test_kinds_follow_from_type_and_name(plan):
    assert sorted(h['kind'] for h in plan.houses) == ['hangar', 'shed', 'terminal']


def test_aircraft_stand_at_the_gates_and_apart(plan):
    used = [s for s in plan.stands if s['used']]
    assert len(used) >= 4 and len([s for s in plan.stands if s['how'] == 'contact']) >= 3
    spots = []
    for s in used:
        W, L, N = airport_plan.NEED[s['k']]; c, d = math.cos(s['f'].yaw), math.sin(s['f'].yaw)
        body = Polygon([(s['f'].x + a * c - b * d, s['f'].y + a * d + b * c) for a, b in ((-W / 2, N - L), (W / 2, N - L), (W / 2, N), (-W / 2, N))])
        assert not any(body.intersects(o) for o in spots) and not any(body.intersects(h['p']) for h in plan.houses)
        spots.append(body)


def test_nothing_stands_on_the_taxiways(plan):
    lanes = unary_union([LineString([(-600, -60), (600, -60)]), LineString([(0, -60), (0, 0)])]).buffer(11, cap_style='flat')        # (B leads into a stand)
    dx, dy = X - plan.cx, Y - plan.cy
    for t in plan.things: assert lanes.distance(Point(t['x'] - dx, t['y'] - dy)) > 0, t


def test_things_keep_out_of_the_houses(plan):
    solid = unary_union([h['p'].buffer(-.3) for h in plan.houses if h['kind'] not in ('canopy', 'terminal', 'garage', 'hangar')])
    assert not [t for t in plan.things if solid.contains(Point(t['x'], t['y']))]


def test_blocks_hold_everything_once(plan):
    cs = plan.blocks(130)
    ids = [h['id'] for c in cs for h in c['houses']]
    assert len(ids) == len(set(ids)) and {h['ref'] for c in cs for h in c['houses']} == {'t1', 'h1', 's1'}
    assert sum(len(c['things']) for c in cs) == len(plan.things)
    assert [h['name'][1] for c in cs for h in c['houses'] if 'name' in h] == ['Nowhere']


def test_no_aircraft_when_asked():
    p = airport_plan.Plan(request(aircraft=0), lambda x, y: 0 * np.asarray(x))
    assert p.stands and not any(s['used'] for s in p.stands)
    assert not any(b.get('kit') in airport_plan.NEED for b in p.bridges)
