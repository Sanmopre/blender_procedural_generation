"""Street furniture planner (2D, shapely). Called by prep_site.py.

Every prop is placed by explicit rules so streets look furnished but never cluttered:
  * sidewalk furniture only where a free walking path stays clear (CLEAR, cf. Orden VIV/561/2010 itinerario
    peatonal accesible: 1.8 m new / 1.5 m existing streets) between the item and the facades;
  * minimum distance between footprints of different props (GAP) and per kind (SAME), plus pair rules
    (tree <-> lamp crowns);
  * per-region caps for the "accent" items (benches, containers, bike racks, signs, meters, planters);
  * nothing inside zebra crossings, curb corners, junction mouths or building footprints;
  * one tree species per street (chosen by sidewalk width), lamps staggered by a random phase per curb;
  * narrow sidewalks / pedestrian streets get wall-mounted lanterns on the facades instead of posts.

A style can leave kinds out: "street": {"skip": [0, 7]}.

Output: list of {k, v, x, y, z, yaw, s} (kind, variant, position, heading, scale). yaw: the local +X axis of the
prop (curb items: along the curb; wall lanterns: pointing from the wall out into the street).
kinds: 0 street tree, 1 bench, 2 litter bin, 3 bollard, 4 fountain, 5 lamp post, 6 wall lantern,
       7 waste container, 8 bike rack, 9 traffic sign, 10 planter, 11 yard tree, 12 parking meter,
       13 road light (tall, its arm over the lanes; it also has h and arm, and prep_site.py makes a street piece of it)
"""

from __future__ import annotations

from typing import Any
from collections.abc import Callable
from collections.abc import Iterator
from typing import TYPE_CHECKING

import math, random
from shapely.geometry import Point, LineString
from shapely.ops import unary_union
from shapely.prepared import prep

import tree_table

if TYPE_CHECKING:
    from shapely.geometry.base import BaseGeometry


R = {
    0: 0.68,
    1: 1.0,
    2: 0.3,
    3: 0.1,
    4: 0.45,
    5: 0.22,
    6: 0.0,
    7: 0.85,
    8: 1.7,
    9: 0.1,
    10: 0.7,
    11: 1.4,
    12: 0.22,
    13: 0.2,
}
SAME = {
    0: 6.5,
    1: 28.0,
    2: 32.0,
    3: 1.2,
    4: 40.0,
    5: 16.0,
    6: 11.0,
    7: 0.0,
    8: 60.0,
    9: 10.0,
    10: 7.0,
    11: 8.5,
    12: 45.0,
    13: 14.0,
}
PAIR = {
    (0, 5): 3.6,
    (0, 6): 2.5,
    (0, 9): 2.0,
    (0, 11): 5.0,
    (5, 6): 6.0,
    (1, 2): 1.2,
    (0, 13): 4.0,
    (11, 13): 4.0,
    (5, 13): 9.0,
    (6, 13): 6.0,
}
GAP = 0.6
CLEAR = 1.5
CURB_W = 0.18
CAP = {1: 4, 8: 2, 9: 6, 10: 6, 12: 3, 'cgroups': 3}
LAMP_EVERY, TREE_EVERY = 22.0, 8.0
ROAD_LIGHT_EVERY, ROAD_LIGHT_FROM = (
    30.0,
    5.0,
)  # m along a curb; roads with at least this width of lanes and parking have them
# trees for the streets when the style names none ("street": {"trees": [...]}), and for squares and yards
STREET_TREES, OPEN_TREES, YARD_TREES = (
    ['plane', 'hackberry', 'sophora', 'lime'],
    ['plane', 'plane', 'sophora'],
    ['fruit', 'privet', 'hackberry', 'orange'],
)
MAIN = ('motorway', 'trunk', 'primary', 'secondary', 'tertiary')  # and these, however wide


class Planner:
    def __init__(self, c: dict) -> None:
        """c: dict with side, curb, ped, green, yard, carr, BUILD, BOX, curb_lines, crossings, roads,
        ped_lines, walls, junctions (points), osm_points, surface_z (fn), seed"""
        self.c = c
        self.rnd = random.Random(c.get('seed', 1))
        self.props = []
        self.count = {}
        st = c.get('style', {})
        self.skip = set(st.get('skip', []))  # kinds that this style does not have
        self.style_at = c.get('street_at')  # with zones: (x, y) -> "street" part of the style there
        self.taken = [
            (r['p'][0], r['p'][1], 1.0 if r['k'].startswith(('tree', 'park_bench', 'mailbox')) else 0.6)
            for r in c.get('given', [])
        ]
        self.walk = c['side'].union(c['curb'])
        self.walk_p = prep(self.walk.buffer(0.02))
        self.side_p = prep(c['side'].buffer(0.02))
        self.ped_p = prep(c['ped'].buffer(0.02))
        self.build_p = prep(c['BUILD'])
        self.box_p = prep(c['BOX'].buffer(-0.6))
        self.capf = max(1.0, c['BOX'].area / 40000.0)  # caps are per 200 x 200 m
        self.cross = [LineString([x['a'], x['b']]) for x in c['crossings']]
        self.cross_zone = (
            unary_union(
                [
                    l.buffer(x['w'] / 2 + 0.9, cap_style='flat').union(LineString(l.coords).buffer(0.6))
                    for l, x in zip(self.cross, c['crossings'])
                ]
            )
            if self.cross
            else None
        )
        self.cross_zone_p = prep(self.cross_zone) if self.cross_zone is not None else None
        self.junc = c['junctions']
        self.park_p = prep(c['park_zone']) if c.get('park_zone') is not None and not c['park_zone'].is_empty else None
        self.bedge = c['BUILD'].boundary
        self.near_facade_p = prep(c['BUILD'].buffer(0.35))
        l = [r['line'].buffer(r['lanes'] * r['lw'] / 2, cap_style='flat') for r in c['roads'] if r['line'].length > 0.1]
        self.lanes = unary_union(l) if l else None
        self._sample_curbs()

    # ------------------------------------------------------------------ helpers
    def free(self, x: float, y: float, k: int) -> bool:
        """is there room for a piece of kind k?"""
        for p in self.props:
            d = math.hypot(p['x'] - x, p['y'] - y)
            pk = p['k']
            if k == pk and d < SAME[k]:
                return False
            if k == pk and k in (3, 7):  # bollard rows / container groups stand close together
                if d < (1.0 if k == 3 else 1.6):
                    return False
                continue
            need = R[k] + R[pk] + GAP
            need = max(need, PAIR.get((min(k, pk), max(k, pk)), 0.0))
            if d < need:
                return False
        return True

    def add(
        self,
        k: int,
        x: float,
        y: float,
        yaw: float,
        v: int = 0,
        s: float = 1.0,
        z: float | None = None,
        check: bool = True,
        sp: str | None = None,
    ) -> bool:
        """places one piece of furniture when there is room -> whether it did"""
        if k in (self.skip if self.style_at is None else self.style_at(x, y).get('skip', [])):
            return False
        if check:
            if any(math.hypot(x - a, y - b) < R[k] + r + 0.25 for a, b, r in self.taken):
                return False
            if not self.box_p.contains(Point(x, y)) or self.build_p.contains(Point(x, y)):
                return False
            if not self.free(x, y, k):
                return False
            cap = CAP.get(k)
            if cap is not None and self.count.get(k, 0) >= int(cap * self.capf):
                return False
        if z is None:
            z = self.c['surface_z'](x, y)
        self.props.append(
            {
                'k': k,
                'v': v,
                'x': round(x, 3),
                'y': round(y, 3),
                'z': round(z, 3),
                'yaw': round(yaw, 4),
                's': round(s, 3),
                **({'sp': sp} if sp else {}),
            }
        )
        self.count[k] = self.count.get(k, 0) + 1
        return True

    def in_cross(self, x, y, pad=0.0):
        if self.cross_zone_p is None:
            return False
        if pad == 0:
            return self.cross_zone_p.contains(Point(x, y))
        return self.cross_zone.distance(Point(x, y)) < pad

    def near_junction(self, x: float, y: float, d: float) -> bool:
        return any(math.hypot(x - jx, y - jy) < d for jx, jy in self.junc)

    # ------------------------------------------------------------------ curb sampling (1 m)
    def _sample_curbs(self) -> None:
        """for every curb line (road on the LEFT): samples with position, tangent, right normal (sidewalk side),
        usable sidewalk width from the road edge, whether the sidewalk ends at a facade, corner flag, parking flag"""
        self.lines = []
        for li, pts in enumerate(self.c['curb_lines']):
            L = LineString(pts)
            if L.length < 3:
                continue
            S = []
            n = int(L.length)
            for i in range(n + 1):
                s = min(i + 0.5, L.length)
                p = L.interpolate(s)
                a, b = L.interpolate(max(s - 0.6, 0)), L.interpolate(min(s + 0.6, L.length))
                tx, ty = b.x - a.x, b.y - a.y
                ln = math.hypot(tx, ty) or 1.0
                tx, ty = tx / ln, ty / ln
                nx, ny = ty, -tx  # right of travel = sidewalk side
                # tangent change over +-3 m -> corner
                a2, b2 = L.interpolate(max(s - 3.0, 0)), L.interpolate(min(s + 3.0, L.length))
                t1 = (p.x - a2.x, p.y - a2.y)
                t2 = (b2.x - p.x, b2.y - p.y)
                l1, l2 = math.hypot(*t1) or 1, math.hypot(*t2) or 1
                corner = (t1[0] * t2[0] + t1[1] * t2[1]) / (l1 * l2) < 0.93
                # sidewalk width: march outward until we leave the walkable band (or hit a facade)
                W, facade = 0.0, False
                d = 0.1
                while d < 10.0:
                    q = Point(p.x + nx * d, p.y + ny * d)
                    if self.build_p.contains(q):
                        facade = True
                        break
                    if not self.walk_p.contains(q):
                        break
                    W = d
                    d += 0.15
                if not facade and W > 0.5:
                    facade = self.near_facade_p.contains(Point(p.x + nx * W, p.y + ny * W))
                park = False
                if self.park_p is not None:
                    park = self.park_p.contains(Point(p.x - nx * 1.1, p.y - ny * 1.1))
                S.append(
                    dict(
                        s=s,
                        x=p.x,
                        y=p.y,
                        tx=tx,
                        ty=ty,
                        nx=nx,
                        ny=ny,
                        W=W,
                        facade=facade,
                        corner=corner,
                        park=park,
                        yaw=math.atan2(ty, tx),
                    )
                )
            self.lines.append({'L': L, 'S': S, 'i': li, 'phase': self.rnd.uniform(0, LAMP_EVERY)})

    def sample_at(self, line: dict, s: float) -> dict[str, float]:
        S = line['S']
        i = int(min(max(s - 0.5, 0), len(S) - 1))
        return S[i]

    def sweep(self, line: dict, every: float, phase: float, ok: Callable, window: int = 3) -> Iterator[dict | None]:
        """yield samples every `every` metres (searching +-window m for one that passes `ok`)"""
        s = phase
        while s < line['L'].length:
            for off in [0] + [o * sg for o in range(1, window + 1) for sg in (1, -1)]:
                q = self.sample_at(line, s + off)
                if ok(q):
                    yield q
                    break
            s += every

    def at(self, q: Any, off: float) -> tuple[float, float]:
        """point at distance `off` from the road edge, into the sidewalk"""
        return q['x'] + q['nx'] * off, q['y'] + q['ny'] * off

    def street_ok(self, q: dict[str, float], need: tuple[float, float]) -> bool:
        x, y = self.at(q, need[0])
        return (
            (not q['corner'])
            and q['W'] >= need[1]
            and self.walk_p.contains(Point(x, y))
            and not self.in_cross(x, y, 0.8)
        )

    # ------------------------------------------------------------------ passes
    def measured_trees(self):
        """trees whose height and crown are known. What was seen is the middle of the crown: the trunk may stand up to 3 m away, where there
        is ground for it. The size is kept; only a crown that would reach into a facade becomes narrower, or low over a lane, smaller"""
        ring = [(0.0, 0.0)] + [
            (d * math.cos(a), d * math.sin(a))
            for d in (0.6, 1.2, 1.8, 2.4, 3.0)
            for a in (0, 0.785, 1.571, 2.356, 3.142, 3.927, 4.712, 5.498)
        ]
        green = prep(self.c['green'])
        left, stand = 0, []
        for p in sorted((p for p in self.c['osm_points'] if p['kind'] == 0 and p.get('h')), key=lambda p: -p['h']):
            x0, y0 = p['xy']
            l = self.trees_here(x0, y0)
            n = int(self.nearest_line(x0, y0)) % len(l)
            sp, v, across, up = tree_table.closest(
                [p['sp']]
                if p.get('sp')
                else l[n:] + l[:n] + [s for s in tree_table.STREET + ('oak', 'pine', 'cypress') if s not in l],
                p['h'],
                p['crown'],
            )
            _, _, r, base, _ = tree_table.form(sp, v)
            for dx, dy in ring:
                x, y = x0 + dx, y0 + dy
                q = Point(x, y)
                room = self.c['BUILD'].distance(q) - 0.5 if not self.c['BUILD'].is_empty else 99
                lane = self.lanes.distance(q) if self.lanes is not None else 99
                if (
                    room < 0.45
                    or lane < 0.5
                    or not self.box_p.contains(q)
                    or any(math.hypot(x - a, y - b) < 1.8 for a, b in stand)
                    or any(math.hypot(x - a, y - b) < 1.0 + r_ for a, b, r_ in self.taken)
                ):
                    continue
                s = min(across, room / r)
                if s * r > lane and up * base < tree_table.HEIGHT_CLEAR:
                    s = lane / r
                k = 11 if green.contains(q) else 0
                if s > 0.22 * up and self.add(k, x, y, self.rnd.uniform(0, 6.28), v=v, s=s, sp=sp, check=False):
                    stand.append((x, y))
                    self.props[-1]['up'] = up
                    if k == 0:
                        self.props[-1]['pit'] = round(self.nearest_yaw(x, y), 4)
                    break
            else:
                left += 1
        if left:
            print('measured trees without a place:', left)

    def osm_points(self) -> None:
        """the furniture that the map knows"""
        mp = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5}
        for p in self.c['osm_points']:
            k = mp.get(p['kind'])
            if k is None:
                continue
            x, y = p['xy']
            if any(
                r['line'].distance(Point(x, y)) < r['lanes'] * r['lw'] / 2 + 0.3 for r in self.c['roads']
            ):  # (the map and the width of a road do not always agree: the lanes stay empty)
                continue
            yaw = self.nearest_yaw(x, y)
            if k == 0 and p.get('h'):
                continue
            if k == 0:  # the map knows where it stands, sometimes also what it is
                told = [p['sp']] if p.get('sp') else []
                l = self.trees_here(x, y)
                n = int(self.nearest_line(x, y)) % len(l)
                self.plant(0, x, y, told + l[n:] + l[:n] + ['privet', 'orange'], lo=0.7)
                continue
            self.add(k, x, y, yaw)

    def nearest_yaw(self, x: float, y: float) -> float:
        best, by = 1e9, 0.0
        for line in self.lines:
            for q in line['S'][::2]:
                d = (q['x'] - x) ** 2 + (q['y'] - y) ** 2
                if d < best:
                    best, by = d, q['yaw']
        return by

    def nearest_line(self, x: float, y: float) -> int:
        best, n = 1e9, 0
        for line in self.lines:
            for q in line['S'][::2]:
                d = (q['x'] - x) ** 2 + (q['y'] - y) ** 2
                if d < best:
                    best, n = d, line['i']
        return n

    def trees_here(self, x: float, y: float, key: str = 'trees', default: list[str] | None = None) -> list[str]:
        return (self.style_at(x, y) if self.style_at else self.c.get('style', {})).get(key) or default or STREET_TREES

    def plant(
        self, k: int, x: float, y: float, species: list[str], lo: float = 0.78, hi: float = 1.06, wall: float = 0.7
    ) -> bool:
        """a tree of the first of these species that has room there: its crown stays `wall` metres off the facades (balconies) and
        out of the way of the traffic"""
        p = Point(x, y)
        room = self.c['BUILD'].distance(p) - wall if not self.c['BUILD'].is_empty else 99
        lane = self.lanes.distance(p) if self.lanes is not None else 99
        for sp in species:
            m = tree_table.fit(sp, room, lane, self.rnd, lo, hi)
            if m:
                ok = self.add(k, x, y, self.rnd.uniform(0, 6.28), v=m[0], s=m[1], sp=sp)
                if ok and k == 0:
                    self.props[-1]['pit'] = round(self.nearest_yaw(x, y), 4)
                return ok
        return False

    def crossings(self) -> None:
        """bollards (2 each side of every zebra end) + one S-13 sign per crossing"""
        for c, _cw in zip(self.c['crossings'], self.cross):
            half = c['w'] / 2
            signed = False
            for end in (c['a'], c['b']):
                for line in self.lines:
                    if line['L'].distance(Point(end)) > 1.2:
                        continue
                    s0 = line['L'].project(Point(end))
                    for sg in (1, -1):
                        for d in (half + 0.6, half + 2.0):
                            q = self.sample_at(line, s0 + sg * d)
                            if q['W'] < 1.4 or q['corner']:
                                continue
                            x, y = self.at(q, CURB_W + 0.28)
                            if self.walk_p.contains(Point(x, y)):
                                self.add(3, x, y, q['yaw'])
                    if not signed:
                        q = self.sample_at(line, s0 + half + 1.2)
                        if q['W'] >= 1.9:
                            x, y = self.at(q, CURB_W + 0.22)
                            signed = self.add(9, x, y, q['yaw'], v=0)

    def ped_entrances(self) -> None:
        """bollards across the mouth of pedestrian / living streets"""
        ped, road = self.c['ped'], self.c['carr'].union(self.c['curb'])
        if ped.is_empty:
            return
        mouth = ped.boundary.intersection(road.buffer(0.3))
        for g in getattr(mouth, 'geoms', None) or [mouth]:
            if g.geom_type != 'LineString' or not (1.8 < g.length < 14):
                continue
            n = max(1, int(g.length / 1.6))
            for i in range(n + 1):
                p = g.interpolate(0.4 + (g.length - 0.8) * i / max(n, 1))
                a, b = g.interpolate(max(g.project(p) - 0.3, 0)), g.interpolate(min(g.project(p) + 0.3, g.length))
                tx, ty = b.x - a.x, b.y - a.y
                ln = math.hypot(tx, ty) or 1
                for sg in (1, -1):
                    x, y = p.x - ty / ln * 0.55 * sg, p.y + tx / ln * 0.55 * sg
                    if self.ped_p.contains(Point(x, y)):
                        self.add(3, x, y, math.atan2(ty, tx))
                        break

    def road_lights(self) -> None:
        """tall lights on the pavement along the wider roads, staggered on both sides, the arm reaching 1 m over the lanes"""
        roads = [
            (
                r['line'],
                r['lanes'] * r['lw'],
                r['lanes'],
                r['hw'] != 'service'
                and (
                    r['lanes'] * r['lw'] + r['pl'] + r['pr'] >= ROAD_LIGHT_FROM or r['hw'].removesuffix('_link') in MAIN
                ),
            )
            for r in self.c['roads']
        ]
        if not any(r[3] for r in roads):
            return
        for line in self.lines:
            s = line['phase']
            while s < line['L'].length:
                for off in (0, 1, -1, 2, -2, 3, -3, 5, -5, 7, -7):
                    q = self.sample_at(line, s + off)
                    if q['corner'] or q['W'] < CURB_W + 0.32 + 0.15 + 0.9:  # (a thin post: past it 0.9 m are enough)
                        continue
                    x, y = self.at(q, CURB_W + 0.32)
                    P = Point(x, y)
                    L, w, lanes, wide = min(roads, key=lambda r: r[0].distance(P) - r[1] / 2)
                    d = L.distance(P) - w / 2  # to the edge of the lanes
                    arm = min(round(d * 2 + 2) / 2, 4.5)
                    lamp = Point(x - math.sin(q['yaw']) * arm, y + math.cos(q['yaw']) * arm)
                    if (
                        not wide
                        or not 0 < d < 6
                        or L.distance(lamp) > w / 2
                        or self.in_cross(x, y, 3.5)
                        or not self.add(13, x, y, q['yaw'])
                    ):  # (3.5: room for the signals)
                        continue
                    self.props[-1].update(h=10 if w > 9 else 9 if lanes > 1 else 8, arm=arm)
                    break
                s += ROAD_LIGHT_EVERY

    def lamps(self) -> None:
        """lamp posts every ~22 m (random phase per curb); wall lanterns where the sidewalk is too narrow"""
        for line in self.lines:
            s = line['phase']
            while s < line['L'].length:
                for off in (0, 1, -1, 2, -2, 3, -3):
                    q = self.sample_at(line, s + off)
                    if q['corner']:
                        continue
                    if q['W'] >= CURB_W + 0.45 + 0.2 + CLEAR:
                        x, y = self.at(q, CURB_W + 0.45)
                        if not self.in_cross(x, y, 0.5) and self.add(5, x, y, q['yaw']):
                            break
                    elif q['facade'] and q['W'] > 0.4:
                        x, y = self.at(q, q['W'] + 0.05)  # on the facade
                        if self.add(
                            6,
                            x,
                            y,
                            q['yaw'] + math.pi / 2,
                            z=self.c['surface_z'](*self.at(q, max(q['W'] - 0.3, 0.1))) + 3.6,
                        ):
                            break
                s += LAMP_EVERY

    def trees(self):
        """street trees in alcorques, one species per curb line, only on wide sidewalks"""
        for line in self.lines:
            Ws = sorted(q['W'] for q in line['S'] if not q['corner'])
            if len(Ws) < 8:
                continue
            Wm = Ws[len(Ws) // 2]
            if Wm < 3.0 or self.rnd.random() < 0.25:  # some streets simply have no trees
                continue
            m = line['S'][len(line['S']) // 2]
            l = self.trees_here(m['x'], m['y'])
            n = self.rnd.randrange(len(l))
            l = l[n:] + l[:n] + ['orange', 'privet'][:: self.rnd.choice((1, -1))]
            every = TREE_EVERY + (1.5 if Wm >= 5.2 else 0.0)
            need = (CURB_W + 0.72, CURB_W + 0.72 + 0.68 + CLEAR)
            for q in self.sweep(line, every, self.rnd.uniform(2, every), lambda q: self.street_ok(q, need)):
                for ds in (0, 1, -1, 2, -2, 3, -3):  # a lamp or a bench may be in the way: next to it
                    q2 = self.sample_at(line, q['s'] + ds)
                    x, y = self.at(q2, need[0])
                    if self.street_ok(q2, need) and not self.near_junction(x, y, 6.0) and self.plant(0, x, y, l):
                        break

    def bins(self):
        """papeleras: next to a crossing end first, then every ~45 m"""
        need = (CURB_W + 0.4, CURB_W + 0.4 + 0.35 + CLEAR)
        for c, _cw in zip(self.c['crossings'], self.cross):
            for line in self.lines:
                if line['L'].distance(Point(c['a'])) > 1.2 and line['L'].distance(Point(c['b'])) > 1.2:
                    continue
                end = c['a'] if line['L'].distance(Point(c['a'])) <= 1.2 else c['b']
                q = self.sample_at(line, line['L'].project(Point(end)) - c['w'] / 2 - 3.5)
                if self.street_ok(q, need):
                    x, y = self.at(q, need[0])
                    self.add(2, x, y, q['yaw'])
        for line in self.lines:
            for q in self.sweep(line, 45.0, self.rnd.uniform(5, 40), lambda q: self.street_ok(q, need)):
                x, y = self.at(q, need[0])
                self.add(2, x, y, q['yaw'])

    def benches(self):
        need = (CURB_W + 0.95, CURB_W + 0.95 + 0.5 + CLEAR + 0.3)
        for line in self.lines:
            for q in self.sweep(line, 50.0, self.rnd.uniform(8, 40), lambda q: self.street_ok(q, need)):
                x, y = self.at(q, need[0])
                if not self.near_junction(x, y, 10):
                    self.add(1, x, y, q['yaw'])  # backrest to the road

    def containers(self) -> None:
        """waste container groups in the parking lane (Madrid style), max CAP groups"""
        groups = 0
        for line in self.lines:
            if groups >= int(CAP['cgroups'] * self.capf):
                break
            s = self.rnd.uniform(10, 40)
            while s < line['L'].length - 6 and groups < int(CAP['cgroups'] * self.capf):
                qs = [self.sample_at(line, s + o) for o in range(-4, 5)]
                if all(q['park'] and not q['corner'] for q in qs):
                    q = qs[4]
                    if not self.in_cross(q['x'], q['y'], 8.0) and not self.near_junction(q['x'], q['y'], 12.0):
                        n = self.rnd.choice((3, 4, 5))
                        kinds = [2, 4] + self.rnd.sample([0, 1, 3], n - 2)
                        self.rnd.shuffle(kinds)
                        ok = 0
                        for i, v in enumerate(kinds):
                            o = (i - (n - 1) / 2) * 1.75
                            qq = self.sample_at(line, s + o)
                            x, y = qq['x'] - qq['nx'] * 1.0, qq['y'] - qq['ny'] * 1.0  # into the parking lane
                            ok += self.add(7, x, y, qq['yaw'], v=v, z=self.c['surface_z'](x, y))
                        if ok:
                            groups += 1
                            s += 110
                            continue
                s += 6

    def meters(self):
        need = (CURB_W + 0.4, CURB_W + 0.4 + 0.3 + CLEAR)
        for line in self.lines:
            for q in self.sweep(line, 70.0, self.rnd.uniform(10, 50), lambda q: q['park'] and self.street_ok(q, need)):
                x, y = self.at(q, need[0])
                self.add(12, x, y, q['yaw'])

    def bike_racks(self):
        need = (CURB_W + 0.75, CURB_W + 0.75 + 0.45 + CLEAR + 0.2)
        for line in self.lines:
            for q in self.sweep(line, 30.0, 6.0, lambda q: self.street_ok(q, need)):
                x, y = self.at(q, need[0])
                if any(cw.distance(Point(x, y)) < 25 for cw in self.cross) and self.add(8, x, y, q['yaw']):
                    break

    def no_parking(self):
        need = (CURB_W + 0.22, CURB_W + 0.22 + 0.1 + CLEAR)
        for line in self.lines:
            if line['L'].length < 40 or any(q['park'] for q in line['S']):
                continue
            for q in self.sweep(line, 60.0, line['L'].length * 0.45, lambda q: self.street_ok(q, need), window=6):
                x, y = self.at(q, need[0])
                self.add(9, x, y, q['yaw'], v=1)

    def ped_streets(self):
        """pedestrian / living streets: wall lanterns alternating on both facades, litter bins, planters / benches where wide"""
        for _li, L in enumerate(self.c['ped_lines']):
            L = L.intersection(self.c['BOX'].buffer(-1))
            for g in getattr(L, 'geoms', None) or [L]:
                if g.geom_type != 'LineString' or g.length < 6:
                    continue
                side = 1
                s = self.rnd.uniform(3, 9)
                while s < g.length:
                    p = g.interpolate(s)
                    a, b = g.interpolate(max(s - 0.5, 0)), g.interpolate(min(s + 0.5, g.length))
                    tx, ty = b.x - a.x, b.y - a.y
                    ln = math.hypot(tx, ty) or 1
                    tx, ty = tx / ln, ty / ln
                    hits = []
                    for sg in (1, -1):
                        nx, ny = -ty * sg, tx * sg
                        ray = LineString([(p.x, p.y), (p.x + nx * 9, p.y + ny * 9)])
                        h = ray.intersection(self.bedge)
                        d = p.distance(h) if not h.is_empty else None
                        hits.append((d, nx, ny))
                    d, nx, ny = hits[0 if side > 0 else 1]
                    if d is not None and self.ped_p.contains(Point(p.x + nx * (d - 0.5), p.y + ny * (d - 0.5))):
                        x, y = p.x + nx * (d - 0.03), p.y + ny * (d - 0.03)
                        z = self.c['surface_z'](p.x + nx * (d - 0.4), p.y + ny * (d - 0.4)) + 3.6
                        self.add(6, x, y, math.atan2(-ny, -nx), z=z)
                        # litter bin against the same facade, 3 m further on (bins keep 32 m apart)
                        q = g.interpolate(min(s + 3.0, g.length))
                        bx, by = q.x + nx * (d - 0.45), q.y + ny * (d - 0.45)
                        if d >= 2.2 and self.ped_p.contains(Point(bx, by)):
                            self.add(2, bx, by, math.atan2(-ny, -nx))
                    width = sum(h[0] for h in hits if h[0] is not None)
                    if all(h[0] is not None for h in hits) and width >= 7.5 and self.rnd.random() < 0.5:
                        d2, nx2, ny2 = hits[1 if side > 0 else 0]
                        x, y = p.x + nx2 * (d2 - 0.75), p.y + ny2 * (d2 - 0.75)
                        if self.ped_p.contains(Point(x, y)):
                            if width >= 9.0 and self.rnd.random() < 0.5:
                                bx, by = p.x + nx2 * (d2 - 0.9), p.y + ny2 * (d2 - 0.9)
                                # backrest to the wall: local +Y (backrest side) points to the wall
                                self.add(1, bx, by, math.atan2(ny2, nx2) - math.pi / 2)
                            else:
                                self.add(10, x, y, math.atan2(ty, tx))
                    side = -side
                    s += 14.0

    def _scatter(
        self,
        area: BaseGeometry,
        step: float,
        keep: float,
        k: int,
        spacing_build: float,
        spacing_wall: float,
        scale: tuple[float, float],
        species: list[str] = YARD_TREES,
    ) -> None:
        """trees over an area, about `step` metres apart"""
        if area.is_empty:
            return
        ap = prep(area)
        near_b = prep(self.c['BUILD'].buffer(spacing_build))
        walls = unary_union([LineString(w) for w in self.c['walls']]) if self.c['walls'] else None
        near_w = prep(walls.buffer(spacing_wall)) if walls is not None else None
        minx, miny, maxx, maxy = area.bounds
        cand = []
        y = miny
        while y < maxy:
            x = minx
            while x < maxx:
                cand.append((x + self.rnd.uniform(-0.45, 0.45) * step, y + self.rnd.uniform(-0.45, 0.45) * step))
                x += step
            y += step
        self.rnd.shuffle(cand)
        for x, y in cand:
            P = Point(x, y)
            if not ap.contains(P) or near_b.contains(P) or (near_w is not None and near_w.contains(P)):
                continue
            if self.rnd.random() > keep:
                continue
            l = list(species)
            self.rnd.shuffle(l)
            self.plant(k, x, y, l + ['fruit', 'orange'], *scale)

    def yard_trees(self) -> None:
        """a few trees in private yards (patios de manzana), away from facades and walls; none in small
        light wells (patios de luces)"""
        y = self.c['yard']
        big = unary_union([g for g in (y.geoms if hasattr(y, 'geoms') else [y]) if g.area >= 150])
        self._scatter(big, 4.0, 0.28, 11, 3.2, 2.0, (0.6, 0.95))

    def plaza_trees(self):
        """paved squares tagged as parks (Plaza de las Monjas...): trees in tree pits on a loose grid, benches"""
        for pz in self.c.get('tree_plazas', []):
            area = pz.intersection(self.c['ped']).intersection(self.c['BOX'])
            n0 = len(self.props)
            self._scatter(
                area,
                7.0,
                0.8,
                0,
                3.5,
                1.5,
                (0.9, 1.15),
                species=self.trees_here(*area.representative_point().coords[0], 'square_trees', OPEN_TREES)
                if not area.is_empty
                else OPEN_TREES,
            )
            trees = self.props[n0:]
            for t in trees[::3]:  # a bench next to every third tree, facing away from it
                a = t['yaw']
                self.add(1, t['x'] + math.cos(a) * 1.9, t['y'] + math.sin(a) * 1.9, a + math.pi / 2)

    def park_trees(self) -> None:
        self._scatter(
            self.c['green'].intersection(self.c['BOX']), 4.0, 0.55, 11, 3.0, 1.5, (0.85, 1.1), species=OPEN_TREES
        )

    def run(self) -> list[dict]:
        """plans all furniture -> [piece]"""
        known = self.c.get('surveyed')  # every tree of the place is given
        if known:
            self.measured_trees()
        self.road_lights()
        self.osm_points()
        if not known:
            self.plaza_trees()
        self.crossings()
        self.ped_entrances()
        self.lamps()
        self.ped_streets()
        if not known:
            self.trees()
        self.containers()
        self.bins()
        self.benches()
        self.meters()
        self.bike_racks()
        self.no_parking()
        if not known:
            self.park_trees()
            self.yard_trees()
        return self.props
