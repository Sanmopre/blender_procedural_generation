"""Roofs over any outline (scripts/roofs.py) and what stands on slopes: stairs, bridges, retaining walls (scripts/works.py)."""
import math
import os
import sys

import pytest
from shapely.geometry import GeometryCollection, LineString, Polygon, box
from shapely.ops import unary_union

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import roofs
import works

SHAPES = {
    'rectangle': [[(0, 0), (12, 0), (12, 8), (0, 8)]],
    'L': [[(0, 0), (14, 0), (14, 6), (6, 6), (6, 15), (0, 15)]],
    'U': [[(0, 0), (20, 0), (20, 14), (14, 14), (14, 6), (6, 6), (6, 14), (0, 14)]],
    'courtyard': [[(0, 0), (24, 0), (24, 20), (0, 20)], [(8, 7), (8, 13), (16, 13), (16, 7)]],
    'slanted': [[(0, 0), (17, 2), (21, 11), (9, 16), (7, 9), (-2, 8)]],
    'spike': [[(0, 0), (12, 0), (12, 4), (17, 4.02), (12, 4.04), (12, 9), (0, 9)]],
}


def covered(r):
    return unary_union([Polygon([v[:2] for v in f['poly']]) for f in r['faces']])


@pytest.mark.parametrize('shape', ['hipped', 'mansard'])
@pytest.mark.parametrize('name', SHAPES)
def test_a_roof_covers_its_outline_once(name, shape):
    rings = SHAPES[name]
    r = roofs.roof(rings, [[1] * len(q) for q in rings], 26, .4, 4.5, shape)
    P = Polygon(rings[0], rings[1:]).buffer(-.35)
    faces = [Polygon([v[:2] for v in f['poly']]) for f in r['faces']]
    assert P.difference(covered(r).buffer(.01)).area < .05
    assert abs(sum(f.area for f in faces) - covered(r).area) < .05
    assert all(f.exterior.is_ccw for f in faces)                        # seen from above: Blender turns them upwards


def test_the_ends_of_a_gabled_roof_are_upright():
    ring = SHAPES['rectangle'][0]
    ev = roofs.gable_edges(ring, [1] * 4, 'gabled')
    assert ev == [1, 0, 1, 0]
    r = roofs.roof([ring], [ev], 30, .4, 9, 'gabled')
    assert len(r['faces']) == 2 and r['top'] == pytest.approx(4 * math.tan(math.radians(30)), abs=.01)


def test_courtyards_are_split_without_losing_ground():
    P = Polygon(SHAPES['courtyard'][0], SHAPES['courtyard'][1:])
    bits = roofs.split_holes(P)
    assert len(bits) > 1 and all(not b.interiors for b in bits)
    assert sum(b.area for b in bits) == pytest.approx(P.area, abs=.01)


@pytest.mark.parametrize('slope', [.12, .3, .48])
def test_steps_follow_the_ground(slope):
    L = 14.0
    t = works.treads(lambda s: slope * min(max(s, 0), L), L)
    assert t[0][0] == 0 and t[-1][1] == pytest.approx(L)
    assert all(a[1] == pytest.approx(b[0]) for a, b in zip(t, t[1:]))
    assert all(0 <= b[2] - a[2] < .2 for a, b in zip(t, t[1:]))         # no step that nobody can climb
    assert all(-.01 < z - slope * s1 < .7 for _, s1, z in t[:-1])       # never under the ground, never far above


VALLEY = lambda x, y: -12 * math.exp(-(x / 22) ** 2)


def test_a_bridge_crosses_the_valley_and_leaves_the_road_free():
    ways = [(1, [(-60, 0), (60, 0)], {'highway': 'secondary', 'bridge': 'yes', 'lanes': '2'}),
            (2, [(-60, 5.2), (60, 5.2)], {'highway': 'footway', 'layer': '1'}),
            (3, [(0, -60), (0, 60)], {'highway': 'residential'})]
    b, = works.find_bridges(ways, VALLEY)
    assert b['ways'] == {1, 2}
    W = works.Works(); road = LineString(ways[2][1]).buffer(4)
    works.bridge(W, b, VALLEY, road, box(-70, -70, 70, 70))
    tops = [max(v[2] for v in r['v']) for r in W.rows if r['m'] == 'road_asphalt']
    assert tops and min(tops) > -.8                                     # level with both sides
    for r in W.rows:                                                    # nothing in the way of the cars below
        if min(v[2] for v in r['v']) < -8:
            assert Polygon([v[:2] for v in r['v']]).convex_hull.intersection(road).area < .1, r['m']


def test_no_bridge_where_the_ground_is_level():
    assert works.find_bridges([(1, [(-30, 0), (30, 0)], {'highway': 'secondary', 'bridge': 'yes'})], lambda x, y: 0.0) == []


def test_a_wall_holds_the_higher_garden():
    street, yard = box(-30, -4, 30, 0), box(-30, 0, 30, 20)
    ground = lambda x, y: min(max(y, 0), 6) * .5
    grid = {'x0': -30, 'y0': -10, 'step': 1.0, 'h': [[ground(x, y) for x in range(-30, 31)] for y in range(-10, 21)]}
    W = works.Works()
    yard = GeometryCollection([yard, LineString([(-30, 25), (-20, 25)])])   # as a difference of areas may leave it
    lines = works.retaining(W, yard, street, box(100, 100, 101, 101), Polygon(), box(-30, -10, 30, 20), ground, grid, Polygon())
    assert sum(l.length for l in lines) > 50
    assert grid['h'][12][30] > ground(0, 2) + .3 and grid['h'][10][30] == ground(0, 0)     # a terrace behind, the street as it was
