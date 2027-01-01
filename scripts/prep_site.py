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

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

import argparse, json, math, os, re, sys
from collections import Counter

import numpy as np
from scipy import ndimage
from shapely.errors import GEOSException
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, substring, unary_union
from shapely.prepared import prep

if TYPE_CHECKING:
    from shapely.geometry.base import BaseGeometry


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import furniture, ground as heightmap, layout, plans, street_life, street_zones, style_map, tree_table, wear, works as structures
from files import read_json, write_json

STEP = 1.0  # metres between the heights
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
SW_MIN = 1.5  # minimum sidewalk width kept between curb and facades
CURB_W, GUT_W = 0.18, 0.32
FINE = 2  # the height model has one every metre, what the years added one every half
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


def number(text: str | None) -> float | None:
    """the first number of a tag, such as '7', '3,5 m' or '2;3', at least 1. None when there is none"""
    m = re.match(r'\s*(\d+(?:[.,]\d+)?)\s*(?:m|$|;)', str(text or ''))
    return max(1.0, float(m[1].replace(',', '.'))) if m else None


def parking_extent(tags: dict[str, str], side: str) -> float:
    """how far parked cars reach into the street on one side, metres"""
    v = tags.get(f'parking:{side}') or tags.get('parking:both')
    if v in (None, 'no', 'separate', 'none'):
        return 0.0
    ori = tags.get(f'parking:{side}:orientation') or tags.get('parking:both:orientation') or 'parallel'
    return {'parallel': 2.2, 'diagonal': 4.4, 'perpendicular': 4.8}.get(ori, 2.2)


def flat_lines(g: LineString) -> list[LineString]:
    if g.is_empty:
        return []
    if g.geom_type == 'LineString':
        return [g]
    if hasattr(g, 'geoms'):
        return [x for h in g.geoms for x in flat_lines(h)]
    return []


class SitePlanner:
    """the plan of a town (prep.py) and its map -> everything between the houses. run() takes the steps in order; each leaves its result in the planner"""

    def __init__(
        self, plan_in: dict, source: dict, osm: dict, dem: str, margin: float = 25.0, zones: Any = None
    ) -> None:
        """plan_in: what prep.py planned; source: all buildings; osm: the streets; dem: height model, or "-"; zones: a StyleMap"""
        self.plan_in, self.source, self.osm, self.zones = plan_in, source, osm, zones
        self.cx, self.cy = plan_in['center_utm']
        self.ox, self.oy = osm['center_utm']
        self.dx, self.dy = self.ox - self.cx, self.oy - self.cy
        # (a real place: the style given to prep.py)
        self.style = osm.get('style') or {k: v for k, v in plan_in.get('style', {}).items() if k != 'seed'}
        self.street_style = self.style.get('street', {})  # see docs/make-a-style.md
        self.refs = {b['ref']: b['bid'] for b in plan_in['buildings']}
        self.set_box(margin)
        self.invented = bool(osm.get('relief'))  # scripts/layout.py brings its own height grid
        self.height = heightmap.sampler(osm, dem, (self.cx, self.cy), (self.x0, self.y0, self.x1, self.y1), self.site)
        self.z0 = round(self.height(0.0, 0.0), 2)
        self.nx, self.ny = int((self.x1 - self.x0) / STEP) + 1, int((self.y1 - self.y0) / STEP) + 1
        self.heights = [
            [round(self.height(self.x0 + i * STEP, self.y0 + j * STEP) - self.z0, 3) for i in range(self.nx)]
            for j in range(self.ny)
        ]
        self.terraced = False  # retaining walls have changed the heights
        # buildings
        self.shapes, self.context, self.bases = {}, [], {}
        self.zoned, self.yard_zones = None, None  # styles of the streets and of the yards, with zones
        # the map
        self.works = structures.Works()
        self.network = osm.get('roads')  # the curated streets of the request (district.py)
        self.roads, self.ped_lines, self.ped_half, self.ped_areas = [], [], [], []
        self.crossing_ways, self.green_areas, self.tree_plazas = [], [], []
        self.paved, self.islands, self.node_use = [], Polygon(), {}
        # surfaces drawn by the layout: they win over everything but the road
        self.own = {}
        self.gardens = ([], [])
        self.walls, self.retained, self.bridge_lamps = [], [], []
        self.stair_area, self.deck_area = Polygon(), Polygon()
        # lines and points
        self.curb_lines, self.crossings, self.node_xy = [], [], {}
        self.lines = []  # kind: 0 dashed centre / lane, 1 solid edge, 2 parking edge (with bay ticks)
        self.stops, self.axes, self.points = [], [], []
        self.lanes = []  # the middle of every lane in the direction of travel
        self.given = []

    def set_box(self, margin: float) -> None:
        """the ground of the place, and the area around it that is worked with"""
        xs = [p[0] for part in self.plan_in['parts'] for p in part['poly']]
        ys = [p[1] for part in self.plan_in['parts'] for p in part['poly']]
        self.x0, self.x1 = math.floor(min(xs) - margin), math.ceil(max(xs) + margin)
        self.y0, self.y1 = math.floor(min(ys) - margin), math.ceil(max(ys) + margin)
        if 'site_box' in self.plan_in:  # (the buildings of the outer ring stick out of it)
            self.x0, self.y0, self.x1, self.y1 = self.plan_in['site_box']
        self.site = box(self.x0, self.y0, self.x1, self.y1)
        # (work area: avoids artefacts at the edge)
        self.around = box(self.x0 - 40, self.y0 - 40, self.x1 + 40, self.y1 + 40)
        if self.plan_in.get('site_cells'):  # a large place: the blocks it is built in (scripts/blocks.py)
            self.site = unary_union([box(*c['box']) for c in self.plan_in['site_cells']])
            self.around = self.site.buffer(40, join_style='mitre')

    def run(self) -> dict:
        """all the steps; -> the plan of the site"""
        self.read_buildings()
        self.stand_buildings()
        self.read_streets()
        self.read_network()
        self.lay_roads()
        self.lay_pavements()
        self.fill_gaps()
        self.wall_yards()
        self.build_works()
        self.pave()
        self.trace_kerbs()
        self.find_crossings()
        self.paint_lines()
        self.find_stops()
        self.wear_ground()
        self.read_points()
        self.describe_place()
        self.place_given()
        self.furnish()
        return self.result()

    def loc(self, pts: list[list[float]]) -> list[tuple[float, float]]:
        return [(x - self.cx, y - self.cy) for x, y in pts]

    def oloc(self, pts: list[list]) -> list[tuple[float, float]]:
        return [(x + self.dx, y + self.dy) for x, y in pts]

    def terrain(self, lx: float, ly: float) -> float:
        """height of the ground over the middle of the place, with its terraces once they are built"""
        if not self.terraced or not (self.x0 <= lx <= self.x1 and self.y0 <= ly <= self.y1):
            return self.height(lx, ly) - self.z0
        i, j = min(int((lx - self.x0) / STEP), self.nx - 2), min(int((ly - self.y0) / STEP), self.ny - 2)
        a, b = (lx - self.x0) / STEP - i, (ly - self.y0) / STEP - j
        low, high = self.heights[j], self.heights[j + 1]
        return (low[i] * (1 - a) + low[i + 1] * a) * (1 - b) + (high[i] * (1 - a) + high[i + 1] * a) * b

    def read_buildings(self):
        """the outlines of all buildings around, and the simple volumes of those that are not built in detail"""
        bld_polys = []
        for b in self.source['buildings']:
            shapes = []
            for part in b.get('parts', []):
                if (part.get('floors_above') or 0) < 1:
                    continue
                for poly in part['polys']:
                    try:
                        P = Polygon(
                            self.loc(poly['exterior']),
                            [self.loc(h) for h in poly.get('holes', poly.get('interiors', []))],
                        ).buffer(0)
                    except (ValueError, GEOSException) as e:  # (fewer than three points)
                        print(f'building {b["ref"]}: an outline that is none is left out ({e})')
                        continue
                    if P.is_empty or not P.intersects(self.around):
                        continue
                    shapes.append((P, part['floors_above']))
            if not shapes:
                continue
            bld_polys += [s for s, _ in shapes]
            if b['ref'] in self.refs:
                self.shapes[self.refs[b['ref']]] = [s for s, _ in shapes]
            elif any(s.intersects(self.site) for s, _ in shapes):
                for s, fl in shapes:
                    s = s.intersection(self.site)
                    for g in s.geoms if hasattr(s, 'geoms') else [s]:
                        if g.geom_type == 'Polygon' and g.area > 2:
                            self.context.append(
                                {
                                    'ref': b['ref'],
                                    'poly': [
                                        [round(v, 3) for v in c]
                                        for c in list(orient(g.simplify(0.05), 1).exterior.coords)[:-1]
                                    ],
                                    'floors': fl,
                                    'year': int(b['year']) if str(b.get('year', '')).isdigit() else 1960,
                                }
                            )
        for outer, *holes in self.osm.get(
            'landmarks', []
        ):  # models of somebody else: built ground, but nothing to draw
            P = Polygon(self.oloc(outer), [self.oloc(h) for h in holes]).buffer(0)
            if P.intersects(self.around):
                bld_polys.append(P)
        self.built = unary_union(bld_polys)
        self.zoned = None  # streets and yards by zone
        if self.zones:
            self.zoned = street_zones.by_street(
                style_map.Placed(self.zones, (self.cx, self.cy), self.plan_in.get('crs', 'EPSG:25830')),
                self.around,
                self.osm['ways'],
                lambda pts: [(x + self.ox - self.cx, y + self.oy - self.cy) for x, y in pts],
                {n: layout.load_style(n) for n in self.zones.styles()},
            )
            _zone = {b['bid']: b.get('zone') for b in self.plan_in['buildings']}
            self.yard_zones = street_zones.by_building(
                [(g, _zone[bid]) for bid, shapes in self.shapes.items() for g in shapes if g.geom_type == 'Polygon'],
                self.around,
                self.zoned.styles,
                self.zones.defaults['style'],
            )
            print(
                'streets by zone:', {k: round(g.intersection(self.site).area) for k, g in self.zoned.area.items()}, 'm2'
            )

    def ring_min_terrain(self, geom: Polygon, step: float = 0.8) -> float:
        zs = []
        for g in geom.geoms if hasattr(geom, 'geoms') else [geom]:
            r = g.exterior
            n = max(int(r.length / step), 4)
            zs += [self.terrain(*r.interpolate(i / n, normalized=True).coords[0]) for i in range(n)]
        return min(zs)

    def sw_h(self, g: Polygon) -> float:
        """height of the pavement in front of a building"""
        st = self.zoned.street(g.centroid.x, g.centroid.y) if self.zoned else self.street_style
        return 0.15 if st.get('sidewalk', 5) else 0.04

    def stand_buildings(self) -> None:
        """the height of the pavement at every building"""
        planned = {
            b['bid']: b['base'] for b in self.plan_in['buildings'] if 'base' in b
        }  # (prep.py --dem: the doors stand on the street)
        for bid, shapes in self.shapes.items():
            self.bases[bid] = (
                planned[bid]
                if bid in planned
                else round(min(self.ring_min_terrain(s) for s in shapes) + self.sw_h(shapes[0]), 3)
            )
        for c in self.context:
            c['base'] = round(self.ring_min_terrain(Polygon(c['poly'])) + self.sw_h(Polygon(c['poly'])), 3)

    def read_streets(self) -> None:
        """the ways of the map: roads, pedestrian streets, parks, crossings, bridges"""
        self.bridges = (
            []
            if self.invented
            else [
                b
                for b in structures.find_bridges(
                    [(i, self.oloc(w['pts']), w['tags']) for i, w in enumerate(self.osm['ways'])], self.terrain
                )
                if b['deck'].intersects(self.site)
            ]
        )
        self.on_bridge = {i for b in self.bridges for i in b['ways']}
        for wi, w in enumerate(self.osm['ways']):
            t = w['tags']
            hw = t.get('highway')
            pts = self.oloc(w['pts'])
            if len(pts) < 2 or wi in self.on_bridge:
                continue
            if hw in CAR and self.network:
                continue
            if (
                hw in CAR
                and t.get('area') != 'yes'
                and t.get('tunnel') not in ('yes',)
                and t.get('layer', '0') in ('0', '', None)
            ):
                oneway = t.get('oneway') in ('yes', '1', 'true', '-1')
                lanes = int(number(t.get('lanes')) or (1 if oneway or hw == 'service' else 2))
                width = number(t.get('width'))
                lw = max(2.5, width / lanes) if width else CAR[hw]
                pl, pr = parking_extent(t, 'left'), parking_extent(t, 'right')
                L = LineString(pts)
                self.roads.append(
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
                    self.node_use[nid] = self.node_use.get(nid, 0) + 1
                for nid in w['nodes'][1:-1]:
                    self.node_use[nid] = self.node_use.get(nid, 0) + 2
            elif hw in PED:
                if t.get('area') == 'yes' and pts[0] == pts[-1]:
                    self.ped_areas.append(Polygon(pts).buffer(0))
                else:
                    self.ped_lines.append(LineString(pts))
                    self.ped_half.append((number(t.get('width')) or 16.0) / 2)
            elif hw == 'footway' and t.get('footway') == 'crossing':
                self.crossing_ways.append(LineString(pts))
            elif t.get('leisure') in ('park', 'garden') or t.get('landuse') in ('grass', 'village_green'):
                if pts[0] == pts[-1] and len(pts) >= 4:
                    # Spanish "plazas" tagged as parks are paved squares with tree beds, not lawns
                    if (
                        t.get('name', '').lower().startswith(('plaza', 'plazuela', 'placeta'))
                        and t.get('leisure') == 'park'
                    ):
                        self.ped_areas.append(Polygon(pts).buffer(0))
                        self.tree_plazas.append(Polygon(pts).buffer(0))
                    else:
                        self.green_areas.append(Polygon(pts).buffer(0))
            elif t.get('area:highway') in ('pedestrian', 'footway') or (
                t.get('place') == 'square' and pts[0] == pts[-1]
            ):
                if pts[0] == pts[-1] and len(pts) >= 4:
                    self.ped_areas.append(Polygon(pts).buffer(0))

    def read_network(self) -> None:
        """the curated streets of the request, instead of those of the map"""
        if self.network:
            decks = unary_union([b['deck'].buffer(0.5) for b in self.bridges])
            for q in self.network[
                'streets'
            ]:  # (its line is the middle between the kerbs; here it is the middle of the driving lanes)
                L = LineString(q['pts'])
                if (
                    q['highway'] not in CAR
                    or q.get('bridge')
                    or q.get('tunnel')
                    or not L.intersects(self.around)
                    or decks.contains(L.centroid)
                ):
                    continue
                pl, pr = q.get('park') or (0, 0)
                if abs(pl - pr) > 0.01:
                    L = L.offset_curve(-(pl - pr) / 2)
                if L.geom_type == 'LineString' and L.length > 0.3:
                    self.roads.append(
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
            self.paved = [
                Polygon(j['rings'][0], j['rings'][1:]).buffer(0)
                for j in self.network['junctions']
                if j['highway'] in CAR and not j.get('bridge')
            ]
            self.islands = unary_union(
                [
                    Polygon(j['rings'][0], j['rings'][1:]).buffer(-1.1 if j.get('kind') == 'median' else -0.2)
                    for j in self.network['islands']
                ]
            ).intersection(self.around)
            self.green_areas.append(self.islands)

    def side_clearance(self, p: tuple[float, float], n: tuple[float, float], reach: float = 25.0) -> float:
        """distance from p along direction n to the first facade (reach if none)"""
        ray = LineString([p, (p[0] + n[0] * reach, p[1] + n[1] * reach)])
        hit = ray.intersection(self.fronts)
        if hit.is_empty:
            return reach
        return Point(p).distance(hit)

    def room_to_park(self, r: dict) -> None:
        """the map rarely says where cars park: in a style with cars they do along streets that are wide enough, on one side or both"""
        m = r['line'].interpolate(0.5, normalized=True)
        if (
            r['told']
            or r['hw'].endswith('_link')
            or r['line'].length < 14
            or not (self.zoned.street(m.x, m.y) if self.zoned else self.street_style).get('cars')
        ):
            return
        n = max(int(r['line'].length / 2), 4)
        d = [[], []]
        for i in range(1, n):
            a, b = (r['line'].interpolate((i + e) / n, normalized=True) for e in (-0.2, 0.2))
            l = a.distance(b) or 1
            t = ((b.x - a.x) / l, (b.y - a.y) / l)
            d[0].append(self.side_clearance(((a.x + b.x) / 2, (a.y + b.y) / 2), (-t[1], t[0])))
            d[1].append(self.side_clearance(((a.x + b.x) / 2, (a.y + b.y) / 2), (t[1], -t[0])))
        for k, q in zip(('pr', 'pl'), (sorted(d[1]), sorted(d[0]))):
            if q[int(len(q) * 0.2)] > r['lanes'] * r['lw'] / 2 + 2.1 + SW_MIN:
                r[k] = 2.1

    def lay_roads(self) -> None:
        """the roadway between the kerbs, as wide as the houses let it be"""
        self.free = self.around.difference(self.built)
        self.fronts = self.built.boundary
        bufs = []
        for r in self.roads:
            self.room_to_park(r)
            half = r['lanes'] * r['lw'] / 2
            want_l, want_r = half + r['pl'], half + r['pr']
            if (
                self.network
            ):  # as wide as the network says (it fits between the houses), and bays where there is room for them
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
                    dl.append(self.side_clearance(p, nl))
                    dr.append(self.side_clearance(p, (-nl[0], -nl[1])))
                dl.sort()
                dr.sort()

                def q(d):
                    return d[int(len(d) * 0.2)]  # 20th percentile: ignore small facade jogs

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
        if self.network:  # (the corners are round already; small islands between the lanes stay)
            self.carr = (
                unary_union(bufs + self.paved)
                .buffer(0.6, join_style='round')
                .buffer(-0.6, join_style='round')
                .difference(self.islands.buffer(0.2))
            )
        else:
            self.carr = unary_union(bufs)
            self.carr = self.carr.buffer(3.5, join_style='round').buffer(
                -3.5, join_style='round'
            )  # curb fillets at junctions
        self.carr = self.carr.intersection(self.free.buffer(-0.9))  # safety: never touch facades
        self.carr = self.carr.buffer(-0.5).buffer(0.5).simplify(0.06)
        self.curb = self.carr.buffer(CURB_W, join_style='mitre').difference(self.carr).intersection(self.free)
        self.gutter = self.carr.difference(self.carr.buffer(-GUT_W, join_style='mitre'))
        self.asphalt = self.carr.difference(self.gutter)
        self.road_all = self.carr.union(self.curb)

    def lay_pavements(self) -> None:
        """pavements, pedestrian streets, what the layout drew, parks"""
        self.side = (
            (
                self.zoned.join(lambda st, g: self.road_all.buffer(st.get('sidewalk', 5.0)).intersection(g))
                if self.zoned
                else self.road_all.buffer(self.street_style.get('sidewalk', 5.0))
            )
            .intersection(self.free)
            .difference(self.road_all)
        )
        if self.network:
            self.side = self.side.difference(self.islands)  # planted, not paved
        # swallow narrow leftovers between the sidewalk band and facades
        rest = self.free.difference(self.road_all).difference(self.side)
        slivers = rest.buffer(-1.3).buffer(1.3)
        thin = rest.difference(slivers)
        touch = self.side.buffer(0.1)
        thin = unary_union([g for g in (thin.geoms if hasattr(thin, 'geoms') else [thin]) if g.intersects(touch)])
        self.side = self.side.union(thin).buffer(0.02).buffer(-0.02)

        # living streets / pedestrian streets: whole street paved with setts (plataforma unica);
        # the raised sidewalk band of a car road keeps priority close to that road
        self.ped = unary_union([l.buffer(h) for l, h in zip(self.ped_lines, self.ped_half)] + self.ped_areas)
        self.ped = self.ped.intersection(self.free).difference(self.road_all)
        if self.network:
            self.ped = self.ped.difference(self.islands)
        self.ped = self.ped.difference(self.side.intersection(self.road_all.buffer(3.0)))
        self.ped = self.ped.buffer(-0.05).buffer(0.05)
        # the pavement runs up to the facades: strips narrower than ~2.6 m and corners left between the paved band and the
        # buildings are street too, not private yards (they used to get a yard wall in front of finished facades)
        rest = self.free.difference(self.road_all).difference(self.side).difference(self.ped)
        fat = rest.buffer(-1.3).buffer(1.3)
        ped_touch = self.ped.buffer(0.1)
        near = [
            g
            for g in (lambda q: q.geoms if hasattr(q, 'geoms') else [q])(rest.difference(fat))
            if g.intersects(ped_touch)
        ] + [
            g
            for g in (lambda q: q.geoms if hasattr(q, 'geoms') else [q])(rest)
            if g.area < 120 and g.intersects(ped_touch)
        ]
        self.ped = unary_union([self.ped] + near).buffer(0.02).buffer(-0.02).difference(self.side)
        self.side = self.side.difference(self.ped)
        self.own = {}  # surfaces drawn by the layout: they win over everything but the road
        for q in self.osm.get('surfaces', []):
            g = Polygon(q['ring'], q['holes']).buffer(0).intersection(self.free).difference(self.road_all.buffer(0.02))
            g = g.difference(unary_union(list(self.own.values()))) if self.own else g
            self.own[q['cls']] = self.own[q['cls']].union(g) if q['cls'] in self.own else g
        self.drawn = unary_union(list(self.own.values())).buffer(0.01) if self.own else Polygon()
        self.side, self.ped = self.side.difference(self.drawn), self.ped.difference(self.drawn)
        self.green = (
            unary_union(self.green_areas)
            .intersection(self.free)
            .difference(self.road_all)
            .difference(self.side)
            .difference(self.ped)
            if self.green_areas
            else Polygon()
        )
        self.public = unary_union([self.asphalt, self.gutter, self.curb, self.side, self.ped, self.green, self.drawn])

    def fill_gaps(self) -> None:
        """what is left over becomes pavement, squares, yards or plain ground"""
        left_over = self.free.difference(self.public)
        side_touch = self.side.buffer(0.1)  # (once: buffering inside the loop cost ~150 s on big regions)
        small = [
            g
            for g in (left_over.geoms if hasattr(left_over, 'geoms') else [left_over])
            if g.area < 25 and g.intersects(side_touch)
        ]
        if small:
            self.side = unary_union([self.side] + small)
            self.public = unary_union(
                [self.asphalt, self.gutter, self.curb, self.side, self.ped, self.green, self.drawn]
            )
        # open squares: large leftovers that are mostly open to pedestrian space (not private yards enclosed by
        # buildings) are paved plazas, e.g. Plaza de las Monjas in Huelva (an OSM relation, not a way)
        left_over = self.free.difference(self.public)
        ped_touch = self.ped.buffer(0.6)
        plazas = []
        for g in left_over.geoms if hasattr(left_over, 'geoms') else [left_over]:
            if self.osm.get('ground') or g.geom_type != 'Polygon' or g.area < 150 or g.exterior.length == 0:
                continue
            if g.exterior.intersection(ped_touch).length / g.exterior.length >= 0.3:
                plazas.append(g)
        if plazas:
            print('plazas', len(plazas), round(sum(g.area for g in plazas)), 'm2')
            self.ped = unary_union([self.ped] + plazas).buffer(0.02).buffer(-0.02)
            self.public = unary_union(
                [self.asphalt, self.gutter, self.curb, self.side, self.ped, self.green, self.drawn]
            )
        self.ground = self.around.difference(self.public)
        self.gardens = ([], [])
        if self.zoned:  # yards of the styles that describe them
            _y = self.free.difference(self.public)
            self.gardens = self.yard_zones.garden(_y.intersection(self.site), self.public, self.built, 'yard')
            for k, g in self.yard_zones.yards(_y).items():
                self.own[k] = unary_union([self.own.get(k, Polygon()), g])
                self.public = self.public.union(g.buffer(0.01))
            self.ground = self.around.difference(self.public)
            self.walled = unary_union(
                [self.asphalt, self.gutter, self.curb, self.side, self.ped, self.green, self.drawn]
            )
        if self.osm.get('ground'):  # the layout says what lies between the streets and the houses
            k = self.osm['ground']
            self.own[k] = unary_union([self.own.get(k, Polygon()), self.free.difference(self.public)])
            self.ground = self.built

        # yard walls (tapias): where a private yard meets public space, 15 cm inside the yard
        self.yard = Polygon() if self.invented else self.free.difference(self.public).buffer(-0.01)

    def wall_yards(self) -> None:
        """yard walls (tapias): where a private yard meets public space, 15 cm inside the yard"""
        wl = (
            self.yard.buffer(-0.15, join_style='mitre')
            .boundary.intersection((self.walled if self.zoned else self.public).buffer(0.4))
            .difference(self.built.buffer(0.35))
        )
        wl = wl.intersection(self.site.buffer(-0.3))
        merged = linemerge(flat_lines(wl)) if flat_lines(wl) else wl
        for g in flat_lines(merged):
            if g.length > 1.5:
                self.walls.append([[round(x, 3), round(y, 3)] for x, y in g.simplify(0.05).coords])

    def build_works(self) -> None:
        """stairs, bridges, retaining walls (scripts/works.py)"""
        if not self.invented:
            for b in self.bridges:
                self.bridge_lamps += structures.bridge(self.works, b, self.terrain, self.road_all, self.site)
            self.deck_area = unary_union([b['deck'] for b in self.bridges]) if self.bridges else self.deck_area
            self.stair_area = structures.stairs(
                self.works,
                [
                    (self.oloc(w['pts']), w['tags'])
                    for w in self.osm['ways']
                    if w['tags'].get('highway') == 'steps' and w['tags'].get('tunnel') != 'yes' and len(w['pts']) > 1
                ],
                self.terrain,
                self.built,
                self.road_all.buffer(0.05),
                self.site,
            )
            self.retained = structures.retaining(
                self.works,
                self.around.difference(self.built).difference(
                    unary_union([self.road_all, self.side, self.ped, self.drawn])
                ),
                unary_union([self.road_all, self.side, self.ped]),
                self.built,
                unary_union([self.stair_area.buffer(1.0), self.deck_area.buffer(1.5)]),
                self.site,
                self.terrain,
                {'x0': self.x0, 'y0': self.y0, 'step': STEP, 'h': self.heights},
                self.green,
            )
            if self.retained:
                _r = unary_union(self.retained).buffer(1.2)
                self.walls = [
                    [[round(x, 3), round(y, 3)] for x, y in g.coords]
                    for w in self.walls
                    for g in flat_lines(LineString(w).difference(_r))
                    if g.length > 1.5
                ]
                self.terraced = True

            if self.works.rows:
                print(
                    'works',
                    len(self.works.rows),
                    'pieces: stairs',
                    round(self.stair_area.area),
                    'm2, bridges',
                    [(round(b['path'].L), round(b['l'] - b['r'], 1)) for b in self.bridges],
                    'm, retaining walls',
                    round(sum(w.length for w in self.retained)),
                    'm',
                )
        self.clear_of = unary_union(
            [self.stair_area.buffer(0.3), self.deck_area.buffer(1.0), *[w.buffer(0.9) for w in self.retained]]
        )  # nothing stands there

    def rings(self, geom: BaseGeometry) -> list[list[list]]:
        """a shape as rings of points, cut at the edge of the place"""
        geom = geom.intersection(self.site)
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

    def pave(self) -> None:
        """what every surface is made of"""
        self.angle = street_life.main_angle(self.built)
        pave, self.plazas, self.drains = street_life.pavement(
            self.ped, self.built, self.ped_lines, self.site, self.angle
        )
        self.areas = {  # cls: (geometry, dz above terrain)
            'asphalt': (self.asphalt, 0.0),
            'gutter': (self.gutter, 0.005),
            'curb': (self.curb, 0.16),
            'sidewalk': (self.side, 0.15),
            'setts': (self.ped, 0.02),
            'slabs': (pave['slabs'], 0.03),
            'mosaic': (pave['mosaic'], 0.03),
            'brickpave': (pave['brickpave'], 0.03),
            'grass': (self.green, 0.04),
            'ground': (self.ground, 0.0),
        }
        self.areas.update({k: (g, DZ[k]) for k, g in self.own.items()})
        if self.zoned:  # "class@material" where a zone is paved with something else
            for k, (g, dz) in list(self.areas.items()):
                if k != 'ground' and k not in self.own:
                    split = self.zoned.by_material(g, k, self.style.get('look', {}).get(k))
                    self.areas[k] = (split.pop(None, Polygon()), dz)
                    self.areas.update({f'{k}@{m}': (h, dz) for m, h in split.items() if h.area > 0.05})
        self.areas_out = {k: {'dz': dz, 'polys': self.rings(g)} for k, (g, dz) in self.areas.items()}

    def trace_kerbs(self) -> None:
        """the lines between road and pavement, the road on the left"""
        for g in self.carr.geoms if hasattr(self.carr, 'geoms') else [self.carr]:
            if g.geom_type != 'Polygon':
                continue
            g = orient(g, 1.0)  # exterior CCW (interior on the left); holes CW (interior on the left too)
            for r in [g.exterior] + list(g.interiors):
                ls = LineString(r.coords).intersection(self.site.buffer(-0.5))
                for s in ls.geoms if hasattr(ls, 'geoms') else [ls]:
                    if s.geom_type == 'LineString' and s.length > 1.0:
                        self.curb_lines.append([[round(x, 3), round(y, 3)] for x, y in s.coords])

    def find_crossings(self) -> None:
        """zebra crossings"""
        if self.network:  # drawn where the network has them
            self.crossing_ways = [LineString(m['pts']) for m in self.network['marks'] if m['kind'] == 'zebra']
        for cw in self.crossing_ways:
            s = cw.intersection(self.carr).intersection(self.site.buffer(-0.5))
            for g in s.geoms if hasattr(s, 'geoms') else [s]:
                if g.geom_type == 'LineString' and g.length > 2.0 and g.intersects(self.site.buffer(-1)):
                    c = list(g.coords)
                    self.crossings.append(
                        {'a': [round(v, 3) for v in c[0]], 'b': [round(v, 3) for v in c[-1]], 'w': 4.0}
                    )
        # crossing nodes without a mapped crossing way: build one perpendicular to the road
        cnodes = [n for n in self.osm['nodes'] if n['tags'].get('highway') == 'crossing'] if not self.network else []
        for n in cnodes:
            p = Point(n['xy'][0] + self.dx, n['xy'][1] + self.dy)
            if not self.site.contains(p) or not self.carr.contains(p):
                continue
            if any(LineString([c['a'], c['b']]).distance(p) < 3.0 for c in self.crossings):
                continue
            best = min(self.roads, key=lambda r: r['line'].distance(p), default=None)
            if best is None or best['line'].distance(p) > 3:
                continue
            d = best['line'].project(p)
            a, b = best['line'].interpolate(max(d - 0.5, 0)), best['line'].interpolate(d + 0.5)
            tx_, ty_ = b.x - a.x, b.y - a.y
            ln = math.hypot(tx_, ty_) or 1
            nx_, ny_ = -ty_ / ln, tx_ / ln
            seg = LineString([(p.x - nx_ * 20, p.y - ny_ * 20), (p.x + nx_ * 20, p.y + ny_ * 20)]).intersection(
                self.carr
            )
            for g in seg.geoms if hasattr(seg, 'geoms') else [seg]:
                if g.geom_type == 'LineString' and g.distance(p) < 0.5 and g.length > 2:
                    c = list(g.coords)
                    self.crossings.append(
                        {'a': [round(v, 3) for v in c[0]], 'b': [round(v, 3) for v in c[-1]], 'w': 4.0}
                    )
        self.cross_zone = (
            unary_union(
                [LineString([c['a'], c['b']]).buffer(c['w'] / 2 + 1.2, cap_style='flat') for c in self.crossings]
            )
            if self.crossings
            else Polygon()
        )

    def add_line(self, L: LineString, kind: int, width: float, side: float = 0) -> None:
        s = L.intersection(self.mark_area)
        for g in s.geoms if hasattr(s, 'geoms') else [s]:
            if g.geom_type == 'LineString' and g.length > 2.5:
                g = g.simplify(0.05)
                self.lines.append(
                    {'pts': [[round(x, 3), round(y, 3)] for x, y in g.coords], 'kind': kind, 'w': width, 'side': side}
                )

    def paint_lines(self) -> None:
        """lanes, edges, parking bays, stop lines"""
        self.junction_nodes = {nid for nid, k in self.node_use.items() if k >= 3}
        self.node_xy = {}
        for r in self.roads:
            for nid, xy in zip(r['nodes'], r['line'].coords):
                self.node_xy[nid] = xy
        junction_zone = (
            unary_union([Point(self.node_xy[n]).buffer(7.0) for n in self.junction_nodes if n in self.node_xy])
            if self.junction_nodes
            else Polygon()
        )
        self.mark_area = (
            self.asphalt.buffer(-0.35)
            .difference(self.cross_zone)
            .difference(junction_zone)
            .intersection(self.site.buffer(-0.5))
        )
        if self.network:
            for m in self.network['marks']:
                if m['kind'] in ('lane', 'centre', 'edge'):
                    self.add_line(LineString(m['pts']), 0 if m['dash'] else 1, m['width'])
                elif m['kind'] in (
                    'stop',
                    'yield',
                ):  # across the lanes: unbroken, or 1 m of paint and half a metre without
                    L = LineString(m['pts'])
                    n = 1 if m['kind'] == 'stop' else max(1, int((L.length + 0.5) / 1.5))
                    for i in range(n):
                        a = 0 if n == 1 else (L.length - (n * 1.5 - 0.5)) / 2 + i * 1.5
                        g = substring(L, a, L.length if n == 1 else a + 1)
                        if g.length > 0.4 and self.carr.buffer(0.1).contains(g) and self.site.buffer(-0.5).contains(g):
                            self.lines.append(
                                {
                                    'pts': [[round(x, 3), round(y, 3)] for x, y in g.coords],
                                    'kind': 1,
                                    'w': 0.4,
                                    'side': 0,
                                }
                            )
        for r in self.roads:
            if self.network:
                for sgn, park in ((1, r['pl']), (-1, r['pr'])):
                    if park > 0 and r['mark']:
                        self.add_line(r['line'].offset_curve(sgn * r['lanes'] * r['lw'] / 2), 2, 0.10, sgn)
                continue
            if not r['mark']:
                continue
            L, n, lw = r['line'], r['lanes'], r['lw']
            if not r['oneway'] and n >= 2:
                self.add_line(L, 0, 0.10)
            elif n >= 2:
                for k in range(1, n):
                    off = -n * lw / 2 + k * lw
                    self.add_line(L.offset_curve(off), 0, 0.10)
            half = n * lw / 2
            for sgn, park in ((1, r['pl']), (-1, r['pr'])):
                if park > 0:
                    self.add_line(L.offset_curve(sgn * half), 2, 0.10, sgn)
                elif r['hw'] in ('secondary', 'tertiary', 'primary'):
                    self.add_line(L.offset_curve(sgn * (half - 0.25)), 1, 0.12)

    def find_stops(self) -> None:
        """give-way and stop signs, and the middle of the roads for the manholes"""
        for n in self.osm['nodes']:
            if n['tags'].get('highway') in ('give_way', 'stop'):
                p = Point(n['xy'][0] + self.dx, n['xy'][1] + self.dy)
                if self.site.contains(p) and self.carr.contains(p):
                    self.stops.append({'xy': [round(p.x, 3), round(p.y, 3)], 'kind': n['tags']['highway']})

        # road axes (manholes) - clipped to the carriageway
        self.axes, near_axes = [], []
        for r in self.roads:
            s = (
                (r['line'].difference(unary_union(near_axes)) if near_axes else r['line'])
                .intersection(self.asphalt.buffer(-0.5))
                .intersection(self.site.buffer(-1.0))
            )
            near_axes.append(r['line'].buffer(2.8))  # where streets meet, the covers of one stay clear of the other's
            for g in s.geoms if hasattr(s, 'geoms') else [s]:
                if g.geom_type == 'LineString' and g.length > 4:
                    self.axes.append([[round(x, 3), round(y, 3)] for x, y in g.coords])

    def wear_ground(self) -> None:
        """the ground after years of use (scripts/wear.py)"""
        for r in self.roads:
            for k in range(r['lanes']):
                l = r['line'].offset_curve(-r['lanes'] * r['lw'] / 2 + (k + 0.5) * r['lw'])
                self.lanes += [
                    (l if r['oneway'] or k < r['lanes'] / 2 else l.reverse(), r['lw'])
                    for l in wear.parts(l, 'LineString')
                ]
        USED = max(
            [
                st.get('wear', 1.0)
                for st in (
                    [self.zoned.style(n).get('street', {}) for n in self.zoned.area]
                    if self.zoned
                    else [self.street_style]
                )
            ],
            default=1.0,
        )
        self.worn = wear.Relief(
            self.site,
            self.carr,
            self.built,
            [l for l, _ in self.lanes],
            self.crossings,
            self.drains,
            min(USED, 1.0),
            int(abs(self.cx * 7 + self.cy * 3)) % 100000,
            self.clear_of,
        )
        self.fx, self.fy = (self.nx - 1) * FINE + 1, (self.ny - 1) * FINE + 1
        self.fine = ndimage.map_coordinates(
            np.array(self.heights),
            np.meshgrid(np.arange(self.fy) / FINE, np.arange(self.fx) / FINE, indexing='ij'),
            order=1,
        )
        _at = np.meshgrid(self.x0 + np.arange(self.fx) * STEP / FINE, self.y0 + np.arange(self.fy) * STEP / FINE)
        self.h_walk, self.h_road = (np.round(self.fine + f(*_at), 4).tolist() for f in (self.worn.walk, self.worn.road))

    def read_points(self) -> None:
        """trees, benches, bins, bollards, fountains and lamps of the map"""
        for n in self.osm['nodes']:
            t = n['tags']
            p = (n['xy'][0] + self.dx, n['xy'][1] + self.dy)
            if not self.site.contains(Point(p)):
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
                not self.built.contains(Point(p)) or (k == 0 and t.get('diameter_crown'))
            ):  # (the middle of a crown may hang over a wall: the planner finds its trunk a place)
                self.points.append({'xy': [round(p[0], 3), round(p[1], 3)], 'kind': k})
                name = str(t.get('species') or t.get('genus') or '').lower().split() if k == 0 else []
                sp = GENUS.get(' '.join(name[:2])) or GENUS.get(name[0]) if name else None
                if sp:
                    self.points[-1]['sp'] = sp
                if k == 0 and t.get('diameter_crown') and t.get('height'):  # measured, for example by lidar
                    self.points[-1].update(h=float(t['height']), crown=float(t['diameter_crown']))

    def surface_z(self, x: float, y: float) -> float:
        pt = Point(x, y)
        if self.on_road.contains(pt):
            return self.terrain(x, y) + float(self.worn.road(x, y))
        return (
            self.terrain(x, y)
            + float(self.worn.walk(x, y))
            + next((dz for g, dz in self.raised if g.contains(pt)), 0.0)
        )

    def describe_place(self) -> None:
        """the place in the words of the planners of furniture, street life and wear"""
        self.raised = [
            (prep(self.curb.buffer(0.01)), 0.16),
            (prep(self.side.buffer(0.01)), 0.15),
            (prep(self.green), 0.04),
            (prep(self.ped), 0.03),
        ] + [(prep(g), DZ[k]) for k, g in self.own.items()]

        self.on_road = prep(self.carr)
        park_zone = []
        for r in self.roads:
            half = r['lanes'] * r['lw'] / 2
            for sgn, park in ((1, r['pl']), (-1, r['pr'])):
                if park > 0:
                    bay = r['line'].offset_curve(sgn * (half + park / 2))
                    park_zone.append(bay.buffer(park / 2, cap_style='flat'))
        park_zone = unary_union(park_zone).intersection(self.asphalt) if park_zone else Polygon()
        self.clear_of = unary_union(
            [self.clear_of] + [r['line'].buffer(r['lanes'] * r['lw'] / 2) for r in self.roads]
        )  # LANES stay empty where they run over a paved square, too
        self.plan = {
            'side': self.side.difference(self.clear_of),
            'curb': self.curb,
            'ped': self.ped.difference(self.clear_of),
            'green': self.green.difference(self.clear_of),
            'tree_plazas': [g.difference(self.clear_of) for g in self.tree_plazas],
            'yard': self.yard.intersection(self.site).difference(self.clear_of),
            'carr': self.carr,
            'BUILD': self.built,
            'BOX': self.site,
            'curb_lines': self.curb_lines,
            'crossings': self.crossings,
            'roads': self.roads,
            'ped_lines': self.ped_lines,
            'walls': self.walls,
            'angle': self.angle,
            'ground': self.terrain,
            'drains': self.drains,
            'concrete': self.own.get('concrete', Polygon()),
            'osm_points': self.points,
            'surface_z': self.surface_z,
            'park_zone': park_zone,
            'junctions': [j['xy'] for j in self.network['junctions'] if j['kind'] not in ('joint', 'dead_end')]
            if self.network
            else [self.node_xy[n] for n in self.junction_nodes if n in self.node_xy],
            'surveyed': self.osm.get('trees') == 'surveyed',
            'style': self.street_style,
            'seed': self.style['seed']
            if 'seed' in self.style
            else self.osm.get('street_seed', int(abs(self.cx * 7 + self.cy * 3)) % 100000),
        }
        if self.zoned:
            self.plan['street_at'], self.plan['styles_here'] = (
                self.zoned.street,
                [self.zoned.style(n).get('street', {}) for n in self.zoned.area],
            )

    def place_given(self) -> None:
        """what the layout and the gardens placed themselves"""
        for r in self.osm.get('rows', []) + self.gardens[1]:
            z = json.loads(r['k'].partition('|')[2]).get('z')
            self.given.append(
                {
                    'k': r['k'],
                    'p': [
                        r['x'],
                        r['y'],
                        round((0.0 if z is not None else self.surface_z(r['x'], r['y'])) + r['up'], 4),
                    ],
                    'yaw': r['yaw'],
                    's': [r['s']] * 3,
                    'given': 1,
                }
            )
        for f in self.osm.get('fences', []) + self.gardens[0]:
            for a, b in zip(f['pts'], f['pts'][1:]):
                L_ = math.dist(a, b)
                n = max(1, round(L_ / f['L']))
                yaw = math.atan2(b[1] - a[1], b[0] - a[0])
                for i in range(n):
                    x, y = a[0] + (b[0] - a[0]) * (i + 0.5) / n, a[1] + (b[1] - a[1]) * (i + 0.5) / n
                    self.given.append(
                        {
                            'k': f['k'],
                            'p': [round(x, 3), round(y, 3), round(self.surface_z(x, y), 4)],
                            'yaw': round(yaw, 4),
                            's': [round(L_ / n / f['L'], 4), 1, 1],
                            'given': 1,
                        }
                    )
        _lanes = (
            unary_union([r['line'].buffer(r['lanes'] * r['lw'] / 2) for r in self.roads]) if self.roads else Polygon()
        )
        for g in self.given:
            if g['k'].startswith('tree|'):
                a = json.loads(g['k'].partition('|')[2])
                pt = Point(g['p'][:2])
                f = tree_table.form(a.get('sp', 'oak'), a.get('v', 0))
                sc = min(g['s'][0], (self.built.distance(pt) - 0.3) / f[2] if not self.built.is_empty else 9)
                if not _lanes.is_empty and f[2] * sc > _lanes.distance(pt) and f[3] * sc < tree_table.HEIGHT_CLEAR:
                    sc = _lanes.distance(pt) / f[2]
                g['s'] = [round(max(sc, 0.45), 3)] * 3
        self.plan['given'] = self.given

    def furnish(self) -> None:
        """street furniture, street life, wear (scripts/furniture.py, street_life.py, wear.py)"""
        planner = furniture.Planner(self.plan)
        self.props = planner.run() + [
            {'k': 5, 'v': 0, 'x': round(x, 3), 'y': round(y, 3), 'z': round(z, 3), 'yaw': round(a, 4), 's': 1.0}
            for x, y, z, a in self.bridge_lamps
        ]
        self.plan.update(
            curbs=planner.lines,
            ped_half=self.ped_half,
            bases=self.bases,
            **{k: self.plan_in.get(k, []) for k in ('segments', 'openings', 'decor', 'buildings')},
        )  # the fronts, for what leans on them or hangs from them
        life = street_life.StreetLife(
            self.plan, self.props, self.plan_in.get('shops', []), self.plazas, self.drains, self.angle
        )
        life.run()
        self.wear = wear.Wear(self.plan, self.worn, self.lanes, self.lines)
        self.wear.run(life)
        self.street = self.given + life.rows
        if life.holes:  # open pits of roadworks (scripts/clutter.py)
            pits = unary_union(life.holes)
            self.areas_out.update(
                {
                    k: {'dz': dz, 'polys': self.rings(g.difference(pits))}
                    for k, (g, dz) in self.areas.items()
                    if g.intersects(pits)
                }
            )
        self.street += [
            {
                'k': 'street_light|' + json.dumps({'arm': p_['arm'], 'c': self.plan['seed'] % 2, 'h': p_['h']}),
                'p': [p_['x'], p_['y'], p_['z']],
                'yaw': p_['yaw'],
                's': [1, 1, 1],
            }
            for p_ in self.props
            if p_['k'] == 13
        ]
        for p_ in (
            self.props
        ):  # trees are street pieces too, so that their crowns are kept out of the balconies (blender/collisions.py)
            if p_['k'] in (0, 11):
                at_ = {'p': [p_['x'], p_['y'], p_['z']], 'yaw': p_['yaw']}
                self.street.append(
                    {
                        'k': ('street_tree|' if p_['k'] == 0 else 'tree|')
                        + json.dumps({'sp': p_['sp'], 'v': p_['v']}, sort_keys=True),
                        **at_,
                        's': [p_['s'], p_['s'], p_.get('up', p_['s'])],
                    }
                )
                if p_['k'] == 0:
                    self.street.append({'k': 'tree_pit|{}', 'p': at_['p'], 'yaw': p_['pit'], 's': [1, 1, 1]})
        self.props = [p_ for p_ in self.props if p_['k'] not in (0, 11, 13)]

    def result(self) -> dict:
        """the plan, as blender/site_build.py reads it"""
        return {
            'center_utm': [self.cx, self.cy],
            'z0': self.z0,
            'box': [self.x0, self.y0, self.x1, self.y1],
            'terrain': {
                'x0': self.x0,
                'y0': self.y0,
                'step': STEP / FINE,
                'nx': self.fx,
                'ny': self.fy,
                'h': self.h_walk,
                'road': self.h_road,
            },  # the paving, the road (both: the terrain where nothing is worn)
            'wear': self.wear.rows,
            'kerbs': self.wear.kerbs,
            'bases': {str(k): v for k, v in self.bases.items()},
            'context': self.context,
            'areas': self.areas_out,
            'curb_lines': self.curb_lines,
            'crossings': self.crossings,
            'stops': self.stops,
            'axes': self.axes,
            'points': self.points,
            'walls': self.walls,
            'works': self.works.rows,
            'props': self.props,
            'street': self.street,
            'angle': self.angle,
            'refs': sorted(self.refs),
            'look': self.style.get('look', {}),
            'lanes': [
                {'pts': [[round(x, 3), round(y, 3)] for x, y in r['line'].coords], 'w': round(r['lanes'] * r['lw'], 3)}
                for r in self.roads
            ],
        }  # stay empty (tests)

    def summary(self):
        """what was planned, for the log"""
        kinds = lambda rows, key, sep: dict(Counter(r[key].partition(sep)[0] for r in rows))
        low, high = self.fine.min(), self.fine.max()
        yield f'z0 {self.z0}  box {self.x1 - self.x0}x{self.y1 - self.y0} m  terrain {self.fx}x{self.fy}  relief {low:.2f}..{high:.2f}'
        for name in ('roads', 'ped_lines', 'crossings', 'lines', 'curb_lines', 'walls', 'stops', 'points', 'context'):
            yield f'{name.replace("_", " ")} {len(getattr(self, name))}'
        yield f'props {len(self.props)}, by kind {dict(sorted(Counter(p["k"] for p in self.props).items()))}'
        yield f'street pieces {len(self.street)} {kinds(self.street, "k", "|")}'
        yield f'wear {len(self.wear.rows)} {kinds(self.wear.rows, "m", "_")}, kerb stones {len(self.wear.kerbs)}'
        yield f'bases {self.bases}'
        square = {k: round(g.intersection(self.site).area) for k, (g, _) in self.areas.items()}
        yield f'polygons and m2: { {k: (len(v["polys"]), square[k]) for k, v in self.areas_out.items()} }'


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('plan', 'buildings', 'osm', 'dem', 'out'):
        p.add_argument(name)
    p.add_argument('margin', type=float, nargs='?', default=25.0)
    p.add_argument('--zones')
    a = p.parse_args()
    plan = plans.check(read_json(a.plan), plans.TownPlan, a.plan)
    zones = style_map.StyleMap.load(a.zones, plan.get('style', {}).get('name')) if a.zones else None
    planner = SitePlanner(plan, read_json(a.buildings), read_json(a.osm), a.dem, a.margin, zones)
    write_json(a.out, plans.check(planner.run(), plans.SitePlan, 'the plan of the streets'))
    print(*planner.summary(), sep='\n')


if __name__ == '__main__':
    main()
