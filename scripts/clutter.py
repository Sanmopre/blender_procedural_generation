"""Everyday clutter of a street: bicycles, scooters, deliveries, scaffolding, roadworks, overhead wires, advertising columns.
Called by street_life.py. Nothing stands in a driving lane (wires cross them high above the traffic), in front of a door, or where less
than CLEAR metres of pavement would be left to walk on.

A style sets how much of each kind it has with street["clutter"]: 1 is an ordinary city street, 0 none (see DEFAULT). "graffiti" and
"bills" (posters) belong to the walls: scripts/facade.py.
"""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

import json, math, random
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

if TYPE_CHECKING:
    from shapely.prepared import PreparedGeometry
    from street_life import StreetLife


DEFAULT = {
    'bikes': 1,
    'mopeds': 1,
    'scooters': 1,
    'deliveries': 1,
    'works': 1,
    'scaffold': 1,
    'cables': 0,
    'poles': 0,
    'columns': 0,
    'graffiti': 1,
    'bills': 1,
}


def amount(street: dict, kind: str) -> float:
    """how much of a kind a style's "street" settings ask for"""
    v = street.get('clutter', {})
    return v.get(kind, DEFAULT[kind]) if isinstance(v, dict) else v


CLEAR = 1.2  # metres of pavement left free beside a thing
OVER_ROAD, OVER_PATH = 6.2, 4.6  # lowest point of a wire above lanes and above pavements
DOORS = (
    'door',
    'house_door',
    'plank_door',
    'church_door',
    'church_portal',
    'garage',
    'steel_door',
    'barn_door',
    'dock',
    'lobby',
    'porch',
)
DEEP = {
    'balcony': 0.8,
    'mirador': 0.75,
    'awning': 1.4,
    'shop_awning': 1.6,
    'shop_front': 0.3,
    'shop_sign': 0.3,
    'shop_blade': 0.9,
    'hanging_basket': 0.6,
    'fire_escape': 1.4,
    'terrace': 1.9,
    'canopy': 1.5,
    'porch': 1.7,
    'lantern': 0.6,
    'blade_sign': 0.9,
    'flag': 1.2,
    'reja': 0.4,
    'laundry': 0.6,
    'aircon': 0.45,
    'hood': 0.3,
    'dish': 0.6,
    'door_hood': 0.9,
    'timber_bay': 0.3,
    'box_flowers': 0.35,
    'wallpot': 0.3,
}  # how far pieces stick out of a wall


def box_at(x: float, y: float, yaw: float, L: float, W: float, o: float = 0.0) -> Polygon:
    """rectangle L along yaw, W across it; o: its middle lies that far to the left of (x, y)"""
    c, s = math.cos(yaw), math.sin(yaw)
    x, y = x - s * o, y + c * o
    return Polygon(
        [
            (x + c * u * L / 2 - s * v * W / 2, y + s * u * L / 2 + c * v * W / 2)
            for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]
    )


class Wall:
    """one run of facade, seen like the facade planner does: u along it, out of it, up from the ground floor"""

    def __init__(self, g: dict, base: float) -> None:
        (x0, y0), (x1, y1) = g['start'], g['end']
        self.g, self.x, self.y, self.base = g, x0, y0, base
        self.L = math.dist((x0, y0), (x1, y1))
        self.dx, self.dy = (x1 - x0) / self.L, (y1 - y0) / self.L
        self.yaw = math.atan2(self.dy, self.dx)
        self.holes, self.things = [], []
        self.line = LineString([(x0, y0), (x1, y1)])

    def at(self, u: float, out: float = 0.0) -> tuple[float, float]:
        return self.x + self.dx * u - self.dy * out, self.y + self.dy * u + self.dx * out

    def uv(self, x: Any, y: float) -> tuple[float, float]:
        return (x - self.x) * self.dx + (y - self.y) * self.dy, -(x - self.x) * self.dy + (y - self.y) * self.dx

    def plain(self, u: float, z0: float, z1: float, w: float = 0.3) -> bool:
        """whether the wall is bare there"""
        return (
            w < u < self.L - w
            and z1 < self.g['z1'] - 0.3
            and not any(a - w < u < b + w and p < z1 and q > z0 for a, b, p, q in self.holes)
            and not any(abs(u - a) < w + h and p < z1 and q > z0 for a, h, p, q, _ in self.things)
        )


class Clutter:
    def __init__(self, life: StreetLife) -> None:
        """life: the streets as street_life.py planned them, with all that stands there already"""
        c = self.c = life.c
        self.life, self.rnd = life, random.Random(c['seed'] + 4242)
        self.seed0 = c['seed']
        self.shapes, self.holes = [], []  # footprints of what is placed here; pits in the pavement
        self.bases = c.get('bases', {})
        self.walls = []
        self.doors = []
        self.lang = {b['bid']: b.get('lang') for b in c.get('buildings', [])}
        self._walls()
        self.lines = c.get('curbs', [])
        self.house = prep(c['BUILD'])
        self.soft = prep(unary_union([life.walk, c['green'], c['yard']]))
        self.box = c['BOX'].buffer(-1.5)
        self.box_p = prep(self.box)
        self.cross = (
            unary_union(
                [LineString([x['a'], x['b']]).buffer(x['w'] / 2 + 1.0, cap_style='flat') for x in c['crossings']]
            )
            if c['crossings']
            else Point(1e6, 0).buffer(1)
        )

    def how(self, kind: str, x: float, y: float) -> float:
        return amount(self.life.st_at(x, y), kind)

    def most(self, kind: str) -> float:
        """the highest amount in any style that is used here"""
        return max((amount(s, kind) for s in self.c.get('styles_here') or [self.life.st]), default=0)

    # ------------------------------------------------------------ the fronts
    def _walls(self) -> None:
        """the fronts at street level with the stretches that doors and windows take"""
        by = {}
        for g in self.c.get('segments', []):
            if math.dist(g['start'], g['end']) > 1.0:
                w = Wall(g, self.bases.get(g['bid'], 0.0))
                self.walls.append(w)
                by.setdefault(g['bid'], []).append(w)

        def owner(r):
            best = None
            for w in by.get(r['bid'], ()):
                u, o = w.uv(*r['p'][:2])
                if -0.3 < u < w.L + 0.3 and -0.2 < o < 1.8 and (best is None or abs(o) < abs(best[2])):
                    best = (w, u, o)
            return best

        for r in self.c.get('openings', []):
            q = owner(r)
            if q:
                k = json.loads(r['c'])
                z = r['p'][2] + k.get('z', 0)
                q[0].holes.append((q[1] - k['w'] / 2, q[1] + k['w'] / 2, z, z + k['h']))
        for r in self.c.get('decor', []):
            kit, _, js = r['k'].partition('|')
            if kit in ('weather', 'grime', 'pane', 'shop_room', 'graffito', 'bills'):
                continue
            q = owner(r)
            if q:
                kw = json.loads(js)
                z = r['p'][2]
                if kit in DOORS and z < 1.0:
                    self.doors.append((*q[0].at(q[1]), q[0].yaw, kw.get('w', 1.0)))
                h = kw.get('h', 1.0)
                q[0].things.append(
                    (
                        q[1],
                        (kw.get('w') or 0.5) / 2,
                        z + (kw.get('z') or 0) - 0.35,
                        z + (kw.get('z') or 0) + (h if isinstance(h, (int, float)) else 1.0) + 0.2,
                        max(q[2], 0) + (kw.get('d') or DEEP.get(kit, 0.15)) + 0.22 * (kit == 'balcony'),
                    )
                )  # (flower boxes on the rail)
        self.keep = unary_union(
            [box_at(x, y, a, w + 0.5, 1.5, 0.75) for x, y, a, w in self.doors]
            + [box_at(s['x'], s['y'], s['yaw'], s['w'], 1.3, 0.65) for s in self.life.shops]
            + [Point(1e6, 0).buffer(1)]
        )
        self.keep_p = prep(self.keep)

    # ------------------------------------------------------------ placing
    def ok(
        self,
        shape: Polygon,
        area: PreparedGeometry | None = None,
        gap: float = 0.12,
        doors: bool = True,
        solid: bool = True,
    ) -> bool:
        """whether something with this footprint can stand here"""
        if (
            not self.box.contains(shape)
            or self.life.road_p.intersects(shape)
            or not (area or self.life.walk_p).contains(shape)
            or self.house.intersects(shape)
            or shape.intersects(self.cross)
        ):
            return False
        if doors and self.keep_p.intersects(shape):
            return False
        x, y = shape.centroid.coords[0]
        far = max(math.dist((x, y), p) for p in shape.exterior.coords)
        if any(math.hypot(x - a, y - b) < far + r + gap and shape.distance(q) < gap for q, a, b, r in self.shapes):
            return False
        return not solid or not any(
            math.hypot(x - a, y - b) < far + r + gap and shape.distance(Point(a, b)) < r + gap
            for a, b, r in self.life.solid
        )

    def keep_off(self, shape: Polygon) -> None:
        x, y = shape.centroid.coords[0]
        self.shapes.append((shape, x, y, max(math.dist((x, y), p) for p in shape.exterior.coords)))

    def claim(self, shape: Polygon) -> None:
        self.keep_off(shape)
        m = list(shape.minimum_rotated_rectangle.exterior.coords)
        a, b = sorted(zip(m[:2], m[1:3]), key=lambda e: math.dist(*e), reverse=True)
        L, W = math.dist(*a), math.dist(*b)
        n = max(1, round(L / max(W, 0.3)))
        cx, cy = shape.centroid.coords[0]
        ux, uy = (a[1][0] - a[0][0]) / L, (a[1][1] - a[0][1]) / L
        r = math.hypot(W, L / n) / 2
        for i in range(n):
            t = L * ((i + 0.5) / n - 0.5)
            self.life.take(cx + ux * t, cy + uy * t, r)

    def put(
        self,
        kit: str,
        x: float,
        y: float,
        /,
        yaw: float = 0.0,
        z: float | None = None,
        up: float = 0.0,
        sx: float = 1.0,
        **kw,
    ) -> None:
        self.life.put(kit, x, y, yaw=yaw, z=z, up=up, **kw)
        if sx != 1.0:
            self.life.rows[-1]['s'] = [round(sx, 4), 1, 1]

    def at_kerb(self, x: float, y: float, along: float) -> bool:
        """whether a place in the parking lane has a straight kerb beside it (at a junction the lane opens up)"""
        c, s = math.cos(along), math.sin(along)
        ends = [Point(x + c * u, y + s * u) for u in (-2.2, 0, 2.2)]
        d = [self.c['curb'].distance(p) for p in ends]
        return max(d) < 1.9 and max(d) - min(d) < 0.5 and all(math.dist((x, y), j) > 11 for j in self.c['junctions'])

    def curb_points(self, step: float = 1.0, inside: float = 2.5) -> list[dict]:
        """samples along the kerbs, in random order: straight, away from corners and junctions"""
        q = [
            s
            for l in self.lines
            for s in l['S'][:: max(1, int(step))]
            if not s['corner'] and all(math.dist((s['x'], s['y']), j) > 9 for j in self.c['junctions'])
        ]
        self.rnd.shuffle(q)
        return q

    def room(self, q, off):
        """width that is left between something that ends `off` metres from the road edge and the houses"""
        return q['W'] - off

    def fronts(self) -> list[Wall]:
        w = [w for w in self.walls if w.g['street'] and w.g['z0'] <= 0.01 and w.L > 2.0]
        self.rnd.shuffle(w)
        return w

    def street_width(self, w: Wall, u: float, reach: float = 14.0) -> float:
        """open ground in front of a wall, up to the next house or the road"""
        a, b = w.at(u, 0.1), w.at(u, reach)
        r = LineString([a, b])
        d = reach
        for g in (self.c['BUILD'].boundary, self.c['carr']):
            h = r.intersection(g)
            if not h.is_empty:
                d = min(d, Point(a).distance(h) + 0.1)
        return d

    # ------------------------------------------------------------ first the big things (before the parked cars and the terraces)
    def scaffolds(self) -> None:
        """one front in about thirty is being repaired"""
        done = []
        if not self.most('scaffold'):
            return
        want = sum(self.how('scaffold', *w.at(w.L / 2)) for w in self.fronts()) / 80
        want = max(int(want + self.rnd.random()), 1)
        for w in self.fronts():
            if len(done) >= want:
                break
            g, d = w.g, self.how('scaffold', *w.at(w.L / 2))
            if (
                not d
                or not g['windows']
                or g['floors'] < 2
                or w.L < 5.2
                or g['z1'] < 5.5
                or any(math.dist(w.at(0), p) < 60 for p in done)
            ):
                continue
            bay = 2.4 if w.L > 7.6 else 2.0
            n = min(4, int((w.L - 0.3) / bay))
            k = max(2, min(5, int((g['z1'] - 2.4) / 2.0) + 1))
            near = [t for t in w.things if t[3] > 1.2]
            deep = max([t[4] for t in near] + [0.12]) + 0.14
            for u in sorted((w.L * i / 12 for i in range(13)), key=lambda u: abs(u - w.L / 2)):
                if not n * bay / 2 + 0.1 < u < w.L - n * bay / 2 - 0.1:
                    continue
                x, y = w.at(u, deep)
                shape = box_at(x, y, w.yaw, n * bay + 0.3, 1.0, 0.375)
                if min(
                    self.street_width(w, u + e * n * bay / 2) for e in (-0.9, 0, 0.9)
                ) < deep + 0.9 + CLEAR * 0.8 or not self.ok(shape, doors=False):
                    continue
                z = [self.c['surface_z'](*w.at(u + e * n * bay / 2, deep + 0.4)) for e in (-1, 0, 1)]
                if max(z) - min(z) > 0.16:
                    continue
                self.put(
                    'scaffold',
                    x,
                    y,
                    yaw=w.yaw,
                    z=min(z),
                    n=n,
                    bay=bay,
                    k=k,
                    net=self.rnd.choice([1, 2, 2]),
                    firm=self.rnd.randrange(2) if self.lang.get(g['bid']) == 'es' else -1,
                    seed=self.rnd.randrange(6),
                )
                self.claim(shape)
                done.append(w.at(0))
                break
        self.sites = done

    def skips(self) -> None:
        """builders' skips and site toilets take a parking space, close to the scaffolding when there is some"""
        pk = self.c['park_zone']
        if pk.is_empty or not self.most('works'):
            return
        area = prep(pk.buffer(0.35))
        slots = []
        for r in self.c['roads']:
            L, half = r['line'], r['lanes'] * r['lw'] / 2
            for sg, w in ((1, r['pl']), (-1, r['pr'])):
                s = 6.0
                while w and s < L.length - 6:
                    a, b = L.interpolate(s - 0.5), L.interpolate(s + 0.5)
                    t = math.atan2(b.y - a.y, b.x - a.x)
                    o = sg * (half + w / 2 + 0.05)
                    slots.append(((a.x + b.x) / 2 - math.sin(t) * o, (a.y + b.y) / 2 + math.cos(t) * o, t))
                    s += 1.5
        slots = [q for q in slots if self.box_p.contains(Point(q[:2]))]
        self.rnd.shuffle(slots)
        slots.sort(key=lambda q: round(min([math.dist(q[:2], p) for p in self.sites] + [80]) / 12))
        n, want = 0, max(1, round(sum(self.how('works', *q[:2]) for q in slots) * 1.5 / 500))
        for x, y, t in slots:
            if n >= want:
                break
            if not self.how('works', x, y) or not self.at_kerb(x, y, t):
                continue
            a = box_at(x, y, t, 3.55, 1.86)
            m = (x + math.cos(t) * 3.0, y + math.sin(t) * 3.0)
            if self.ok(a, area):
                self.put('skip', x, y, yaw=t, c=self.rnd.randrange(4), seed=self.rnd.randrange(5))
                self.claim(a)
                n += 1
                b = box_at(*m, t, 1.3, 1.3)
                if self.ok(b, area, 0.3):
                    self.put(
                        'toilet',
                        *m,
                        yaw=t
                        + (
                            math.pi / 2
                            if self.c['side'].distance(Point(m[0] - math.sin(t) * 1.5, m[1] + math.cos(t) * 1.5))
                            < self.c['side'].distance(Point(m[0] + math.sin(t) * 1.5, m[1] - math.cos(t) * 1.5))
                            else -math.pi / 2
                        )
                        - math.pi / 2,
                        c=self.rnd.randrange(3),
                    )
                    self.claim(b)

    def works(self):
        """an open pit in the pavement: fences, signs, a heap of sand, stacked paving"""
        if not self.most('works'):
            return
        _W, cand = 1.75, []
        for q in self.curb_points(2):
            if q['W'] > 0.22 + 2.35 + CLEAR:
                o = 0.22 + 1.19
                cand.append((q['x'] + q['nx'] * o, q['y'] + q['ny'] * o, q['yaw']))
        for l in self.c['ped_lines']:  # pedestrian streets: beside the middle
            n = int(l.length / 3)
            for i in range(n):
                p, r = l.interpolate((i + 0.5) * 3), l.interpolate((i + 0.5) * 3 + 0.4)
                t = math.atan2(r.y - p.y, r.x - p.x)
                for s in (-1, 1):
                    cand.append((p.x - math.sin(t) * s * 1.9, p.y + math.cos(t) * s * 1.9, t))
        cand = [q for q in cand if self.box_p.contains(Point(q[:2]))]
        self.rnd.shuffle(cand)
        done = []
        want = max(1, round(sum(self.how('works', c[0], c[1]) for c in cand) / 230))
        for x, y, t in cand:
            if len(done) >= want:
                break
            if not self.how('works', x, y) or any(math.dist((x, y), p) < 55 for p in done):
                continue
            for m in (3, 2):
                half = m * 1.03
                whole = box_at(x, y, t, 2 * half + 1.3, 2.4)
                near = whole.buffer(CLEAR)
                left = [box_at(x, y, t, 2 * half, CLEAR, s * (1.2 + CLEAR / 2)) for s in (-1, 1)]
                if (
                    not self.ok(whole)
                    or self.keep.intersects(near)
                    or not any(self.life.walk.buffer(0.05).contains(p) and not self.house.intersects(p) for p in left)
                ):
                    continue
                c, s = math.cos(t), math.sin(t)

                def P(u, v):
                    return (x + c * u - s * v, y + s * u + c * v)

                z = [self.c['surface_z'](*P(u, v)) for u in (-half, 0, half) for v in (-0.9, 0.9)]
                if max(z) - min(z) > 0.10:
                    continue
                st = self.rnd.randrange(2)
                L = 2.4 if m == 3 else 2.0
                u0 = -half + 0.35 + L / 2
                r = self.rnd
                zp = min(self.c['surface_z'](*P(u0 + e * L / 2, f * 0.4)) for e in (-1, 0, 1) for f in (-1, 1))
                self.put('trench', *P(u0, 0), yaw=t, z=zp, L=L, w=0.8)
                self.put(
                    'pit_edge',
                    *P(u0, 0),
                    yaw=t,
                    z=max(z) if max(z) - min(z) < 0.03 else None,
                    L=L,
                    w=0.8,
                    seed=r.randrange(4),
                )
                self.holes.append(box_at(*P(u0, 0), t, L, 0.8))
                for v in (-1, 1):
                    for i in range(m):
                        self.put(
                            'works_fence',
                            *P(-half + 1.03 + i * 2.06, v * 0.93),
                            yaw=t + (math.pi if v < 0 else 0),
                            L=2.0,
                            st=st,
                            lamp=int(i in (0, m - 1)),
                        )
                    self.put('works_fence', *P(v * (half + 0.30), 0), yaw=t + math.pi / 2, L=1.4, st=st)
                self.put(
                    'sand_heap',
                    *P(u0 + L / 2 + 0.95, 0.0),
                    yaw=r.uniform(0, 6),
                    st=r.randrange(2),
                    r=0.5,
                    seed=r.randrange(4),
                )
                if m == 3 and r.random() < 0.35:
                    self.life.model(
                        'portable_generator', *P(half - 0.75, -0.05), yaw=t + r.uniform(-0.2, 0.2), ratio=0.5
                    )
                elif m == 3:
                    self.put('stones', *P(half - 0.75, -0.05), yaw=t + r.uniform(-0.1, 0.1), seed=r.randrange(4))
                self.claim(whole)
                done.append((x, y))
                for e, n in (
                    (-1, 'works'),
                    (1, 'walk_left' if left and self.life.walk.contains(left[0]) else 'walk_right'),
                ):
                    q = P(e * (half + 1.7), 0)
                    a = box_at(*q, t, 0.75, 0.85)
                    if self.ok(a):
                        self.put('works_sign', *q, yaw=t + (math.pi / 2 if e < 0 else -math.pi / 2), n=n)
                        self.claim(a)
                    for v in (-0.75, 0.75):
                        k = P(e * (half + 1.0), v)
                        a = Point(k).buffer(0.22)
                        if self.ok(a, gap=0.02):
                            self.put('cone', *k, yaw=r.uniform(0, 6), tip=int(r.random() < 0.12))
                            self.claim(a)
                break

    def parked_mopeds(self) -> None:
        """rows of scooters across the parking lane"""
        pk = self.c['park_zone']
        if pk.is_empty or not self.most('mopeds'):
            return
        area = prep(pk.buffer(0.35))
        r = self.rnd
        for road in self.c['roads']:
            L, half = road['line'], road['lanes'] * road['lw'] / 2
            for sg, w in ((1, road['pl']), (-1, road['pr'])):
                s = r.uniform(8, 26)
                while w and s < L.length - 8:
                    a, b = L.interpolate(s - 0.5), L.interpolate(s + 0.5)
                    t = math.atan2(b.y - a.y, b.x - a.x)
                    o = sg * (half + 1.17)
                    x, y = (a.x + b.x) / 2, (a.y + b.y) / 2
                    n = 0
                    if r.random() < 0.8 * self.how('mopeds', x, y):
                        for i in range(r.randint(2, 5)):
                            u = i * 0.98
                            px, py = x + math.cos(t) * u - math.sin(t) * o, y + math.sin(t) * u + math.cos(t) * o
                            q = t + sg * math.pi / 2 + (math.pi if r.random() < 0.3 else 0)
                            shape = box_at(px, py, q, 1.98, 0.74, 0)
                            if self.at_kerb(px, py, t) and self.ok(shape, area, 0.1):
                                self.moped(px, py, q + r.uniform(-0.05, 0.05))
                                self.claim(shape)
                                n += 1
                    s += r.uniform(24, 46) if n else 8

    def moped(self, x: float, y: float, yaw: float) -> None:
        r = self.rnd
        self.put(
            'moped',
            x,
            y,
            yaw=yaw,
            c=r.choice([0, 2, 3, 5, 6, 7, 8, 9]),
            case=r.choice([0, 0, 1, 1, 2]),
            screen=int(r.random() < 0.35),
        )

    # ------------------------------------------------------------ then the small ones
    def bike(self, x: float, y: float, yaw: float, tip: float = 0.0) -> None:
        """one parked bicycle, locked or lying"""
        r = self.rnd
        st = r.choice(['city', 'city', 'sport'])
        self.put(
            'bicycle',
            x,
            y,
            yaw=yaw,
            st=st,
            c=r.randrange(6),
            basket=r.choice([0, 1, 2]) if st == 'city' else 0,
            tip=tip,
        )

    def bikes(self) -> None:
        """bicycles at racks, posts and walls"""
        r = self.rnd
        for p in self.life.props:
            d = self.how('bikes', p['x'], p['y'])
            if p['k'] == 8 and d:  # at the hoops of a rack
                c, s = math.cos(p['yaw']), math.sin(p['yaw'])
                for x in (-1.35, -0.45, 0.45, 1.35):
                    if r.random() < 0.72 * d:
                        u = x + 0.235
                        q = (p['x'] + c * u, p['y'] + s * u)
                        a = p['yaw'] + math.pi / 2
                        shape = box_at(*q, a, 1.76, 0.4)
                        if (
                            self.life.walk.union(self.c['curb']).contains(shape)
                            and not self.life.road_p.intersects(shape)
                            and all(shape.distance(z[0]) > 0.1 for z in self.shapes)
                        ):
                            self.bike(*q, a, 0.04)
                            self.keep_off(shape)
            elif p['k'] in (5, 9, 13) and r.random() < 0.30 * d:  # locked to a post
                c, s = math.cos(p['yaw']), math.sin(p['yaw'])
                for v in (-1, 1):
                    o = {5: 0.58, 13: 0.58}.get(p['k'], 0.36)
                    q = (p['x'] - s * v * o + c * 0.2, p['y'] + c * v * o + s * 0.2)
                    a = p['yaw'] + (0 if v > 0 else math.pi)
                    shape = box_at(*q, a, 1.8, 0.60)
                    if self.free_beside(shape, p):
                        self.bike(*q, a, 0.05)
                        self.claim(shape)
                        break
        for w in self.fronts():  # leaning on a wall
            if w.L < 2.6 or r.random() > min(0.8, 0.034 * w.L) * self.how('bikes', *w.at(w.L / 2)):
                continue
            for _ in range(8):
                u = r.uniform(1.1, max(1.1, w.L - 1.1))
                x, y = w.at(u, 0.46)
                shape = box_at(*w.at(u, 0.02), w.yaw, 1.82, 0.68, 0.38)
                if (
                    self.street_width(w, u) > 0.75 + CLEAR
                    and not any(abs(u - a) < h + 0.8 and p < 1.1 and q > 0.1 and o > 0.12 for a, h, p, q, o in w.things)
                    and self.ok(shape, self.soft)
                ):
                    flip = r.random() < 0.5
                    self.bike(x, y, w.yaw + (math.pi if flip else 0), -0.16 if flip else 0.16)
                    self.claim(shape)
                    break

    def free_beside(self, shape: Polygon, post: dict[str, float]) -> bool:
        """like ok(), but the post itself may be there"""
        keep = self.life.solid
        self.life.solid = [q for q in keep if math.hypot(q[0] - post['x'], q[1] - post['y']) > 0.05]
        good = self.ok(shape)
        self.life.solid = keep
        return (
            good
            and self.life.walk.contains(
                shape.buffer(CLEAR * 0.8)
                .intersection(self.c['BOX'])
                .difference(self.c['curb'])
                .difference(self.c['carr'])
            )
        ) or (good and not self.house.intersects(shape.buffer(CLEAR)))

    def scooters(self) -> None:
        """shared electric scooters near the kerb, a few mopeds along the walls of streets without parking"""
        r = self.rnd
        last = []
        for q in self.curb_points(3):
            if (
                q['W'] < 0.3 + 1.3 + CLEAR
                or any(math.dist((q['x'], q['y']), p) < 24 for p in last)
                or r.random() > 0.5 * self.how('scooters', q['x'], q['y'])
            ):
                continue
            n, k, col = r.choice([1, 2, 3, 3, 4]), 0, r.randrange(4)
            for i in range(n):
                x, y = q['x'] + q['nx'] * 0.92 + q['tx'] * i * 0.62, q['y'] + q['ny'] * 0.92 + q['ty'] * i * 0.62
                a = q['yaw'] - math.pi / 2 + r.uniform(-0.14, 0.14)
                shape = box_at(x, y, a, 1.26, 0.52, 0.05)
                if self.ok(shape, gap=0.03):
                    self.put('kick_scooter', x, y, yaw=a, c=col if r.random() < 0.75 else r.randrange(4))
                    self.claim(shape)
                    k += 1
            if k:
                last.append((q['x'], q['y']))
        for w in (
            self.fronts()
        ):  # wide streets without kerbs: a row standing out from the fronts, with room to pass behind it
            x, y = w.at(w.L / 2, 2.5)
            most = {k: self.how(k, x, y) for k in ('scooters', 'mopeds', 'bikes')}
            if (
                w.L < 3.5
                or not sum(most.values())
                or self.c['curb'].distance(Point(x, y)) < 9
                or any(math.dist((x, y), p) < 20 for p in last)
                or r.random() > 0.15 * sum(most.values())
            ):
                continue
            kind = r.choices(list(most), list(most.values()))[0]
            long, step = {'scooters': (1.3, 0.62), 'mopeds': (2.0, 0.98), 'bikes': (1.8, 0.72)}[kind]
            n = r.randint(2, 4)
            o = CLEAR + 0.3 + long / 2
            col = r.randrange(4)
            for u in r.sample([w.L * i / 8 for i in range(1, 8)], 7):
                if self.street_width(w, u) < o + long / 2 + CLEAR + 1.2:
                    continue
                spots = [w.at(u + (i - (n - 1) / 2) * step, o) for i in range(n)]
                shapes = [box_at(*q, w.yaw + math.pi / 2, long, step - 0.06) for q in spots]
                if not all(self.ok(q) for q in shapes):
                    continue
                for q, sh in zip(spots, shapes):
                    a = w.yaw + math.pi / 2 + r.uniform(-0.06, 0.06)
                    if kind == 'scooters':
                        self.put('kick_scooter', *q, yaw=a, c=col)
                    elif kind == 'mopeds':
                        self.moped(*q, a + (math.pi if r.random() < 0.5 else 0))
                    else:
                        self.bike(*q, a, 0.10)
                    self.claim(sh)
                last.append((x, y))
                break
        for w in self.fronts():
            u = r.uniform(1.2, max(1.2, w.L - 1.2))
            if (
                w.L < 3.5
                or r.random() > 0.16 * self.how('mopeds', *w.at(u))
                or self.street_width(w, u) < 1.0 + CLEAR + 0.8
            ):
                continue
            x, y = w.at(u, 0.62)
            shape = box_at(x, y, w.yaw, 2.1, 0.78)
            if not any(
                abs(u - a) < h + 1.0 and p < 1.3 and q > 0.1 and o > 0.2 for a, h, p, q, o in w.things
            ) and self.ok(shape):
                self.moped(x, y, w.yaw + (math.pi if r.random() < 0.5 else 0))
                self.claim(shape)

    def deliveries(self):
        """parcels, crates and hand trucks in front of open shops"""
        r = self.rnd
        for s in self.life.shops:
            if not s['open'] or r.random() > 0.38 * self.how('deliveries', s['x'], s['y']):
                continue
            c, q = math.cos(s['yaw']), math.sin(s['yaw'])

            def at(u, o):
                return (s['x'] + c * u - q * o, s['y'] + q * u + c * o)

            bar = s['trade'] in ('bar', 'pub', 'wine', 'cafe', 'gelato', 'restaurant', 'deli', 'grocery', 'minimarket')
            kit = r.choice(['bottle_crates', 'bottle_crates', 'kegs']) if bar else 'parcels'
            for sg, o in [
                (-1, 0.10),
                (1, 0.10),
                (-0.35, 1.5),
                (0.35, 1.5),
                (-0.7, 1.6),
                (0.7, 1.6),
            ]:  # beside the shop front, or just dropped before it
                u = sg * (s['w'] / 2 + 0.95)
                deep = 0.95 if kit == 'parcels' else 0.55
                shape = box_at(*at(u, o), s['yaw'], 1.36, deep, 0.48 if kit == 'parcels' else 0.28)
                if not self.ok(shape) or (
                    o > 1 and not self.life.walk_p.contains(box_at(*at(u, o + deep), s['yaw'], 1.3, CLEAR, CLEAR / 2))
                ):
                    continue
                self.put(
                    kit,
                    *at(u, o),
                    yaw=s['yaw'],
                    seed=r.randrange(6),
                    **({'c': r.randrange(4)} if kit == 'bottle_crates' else {}),
                )
                self.claim(shape)
                p = at(u + math.copysign(1.15, sg), o + 0.45)
                t = Point(p).buffer(0.42)
                if kit != 'kegs' and r.random() < 0.5 and self.ok(t):
                    self.life.model('hand_truck', *p, yaw=s['yaw'] + r.uniform(-0.6, 0.6), ratio=0.5)
                    self.claim(t)
                break
        for x, y, a, wd in self.doors:  # butane bottles waiting to be changed
            if r.random() > 0.10 * self.how('deliveries', x, y):
                continue
            u = r.choice((-1, 1)) * (wd / 2 + 0.72)
            c, s = math.cos(a), math.sin(a)
            p = (x + c * u - s * 0.12, y + s * u + c * 0.12)
            shape = box_at(*p, a, 0.72, 0.68, 0.32)
            if self.ok(shape):
                self.put('gas_bottles', *p, yaw=a, seed=r.randrange(4))
                self.claim(shape)

    def columns(self) -> None:
        """advertising columns on wide pavements"""
        if not self.most('columns'):
            return
        r, done = self.rnd, []
        cand = [
            (q['x'] + q['nx'] * 1.15, q['y'] + q['ny'] * 1.15)
            for q in self.curb_points(3)
            if q['W'] > 2.1 + CLEAR + 0.6
        ]
        for g in self.life.plazas:
            e = g.buffer(-3.0)
            e = max(getattr(e, 'geoms', [e]), key=lambda h: h.area)
            if e.area > 30:
                cand = [e.exterior.interpolate(r.random(), normalized=True).coords[0] for _ in range(24)] + cand
        for x, y in cand:
            if (
                self.how('columns', x, y)
                and all(math.dist((x, y), p) > 60 / self.how('columns', x, y) for p in done)
                and self.ok(Point(x, y).buffer(0.8), gap=0.5)
            ):
                self.put('poster_column', x, y, yaw=r.uniform(0, 6), seed=r.randrange(5))
                self.claim(Point(x, y).buffer(0.76))
                done.append((x, y))

    # ------------------------------------------------------------ overhead
    def ground_under(self, a: tuple[float, float], b: tuple[float, float]) -> tuple[float, bool]:
        """(highest ground below a wire, whether it crosses a road)"""
        l = LineString([a, b])
        return max(
            self.c['surface_z'](*l.interpolate(i / 8, normalized=True).coords[0]) for i in range(9)
        ), self.life.road_p.intersects(l)

    def cables(self):
        """old streets: wires from front to front"""
        if not self.most('cables'):
            return
        r, done = self.rnd, []
        walls = [w for w in self.walls if w.g['z1'] > 5.6]
        tree = STRtree([w.line for w in walls]) if walls else None
        trees = unary_union(
            [Point(p['x'], p['y']).buffer(2.6 * p['s']) for p in self.life.props if p['k'] in (0, 11)]
            + [Point(1e6, 0).buffer(1)]
        )
        for w in self.fronts():
            some = r.random() < 0.9 * self.how('cables', *w.at(w.L / 2))
            for _ in range(int(w.L * 2) if some else 0):
                u = r.uniform(0.4, max(0.4, w.L - 0.4))
                a = w.at(u)
                if any(math.dist(a, p) < 7 for p in done):
                    continue
                t = r.uniform(-0.38, 0.38)
                n = (-w.dy * math.cos(t) + w.dx * math.sin(t), w.dx * math.cos(t) + w.dy * math.sin(t))
                ray = LineString([(a[0] + n[0] * 0.05, a[1] + n[1] * 0.05), (a[0] + n[0] * 22, a[1] + n[1] * 22)])
                hit = None
                for i in tree.query(ray):
                    o = walls[i]
                    p = ray.intersection(o.line)
                    if (
                        not p.is_empty
                        and p.geom_type == 'Point'
                        and (hit is None or Point(a).distance(p) < Point(a).distance(hit[1]))
                    ):
                        hit = (o, p)
                h = ray.intersection(self.c['BUILD'].boundary)
                if hit is None or h.is_empty or Point(a).distance(h) < Point(a).distance(hit[1]) - 0.25:
                    continue
                o, p = hit
                b = (p.x, p.y)
                L = math.dist(a, b)
                v = o.uv(*b)[0]
                if (
                    not 3.2 < L < 20
                    or not self.box_p.contains(LineString([a, b]))
                    or trees.intersects(LineString([a, b]))
                ):
                    continue
                g, road = self.ground_under(a, b)
                low = g + (OVER_ROAD if road else OVER_PATH) + L * 0.06
                zs = [low + 0.25 * i for i in range(20)]
                r.shuffle(zs)
                zs = sorted(zs[:10])
                za = next((z for z in zs if w.plain(u, z - w.base - 0.65, z - w.base + 0.2)), None)
                zb = next(
                    (
                        z
                        for z in sorted(zs, key=lambda z: abs(z - (za or 0)))
                        if za and o.plain(v, z - o.base - 0.65, z - o.base + 0.2)
                    ),
                    None,
                )
                if za is None or zb is None:
                    continue
                Lk, dz = max(3, round(L)), round((zb - za) * 2) / 2
                if not o.plain(v, za + dz - o.base - 0.65, za + dz - o.base + 0.2) or za + min(dz, 0) < low - 0.3:
                    continue
                self.put(
                    'cable_span',
                    (a[0] + b[0]) / 2,
                    (a[1] + b[1]) / 2,
                    yaw=math.atan2(b[1] - a[1], b[0] - a[0]),
                    z=za,
                    sx=L / Lk,
                    L=Lk,
                    n=r.choice([1, 2, 3, 4]),
                    dz=dz,
                    seed=r.randrange(4),
                )
                done.append(a)

    def poles(self) -> None:
        """villages, suburbs, yards: a line of poles beside the road, with a wire to the houses"""
        if not self.most('poles'):
            return
        r = self.rnd
        trees = [Point(p['x'], p['y']).buffer(3.0 * p['s']) for p in self.life.props if p['k'] in (0, 11)] + [
            Point(*g['p'][:2]).buffer(3.4 * g['s'][0]) for g in self.c.get('given', []) if g['k'].startswith('tree')
        ]
        crowns = unary_union(trees + [Point(1e6, 0).buffer(1)])
        placed = []

        def clear(a, b):
            return not self.house.intersects(LineString([a, b]).buffer(0.8))

        carr = prep(self.c['carr'])  # (at a junction, asphalt of the other street)
        lanes = self.c['roads'] or [
            {'line': l, 'lanes': 0, 'lw': 0, 'pl': h, 'pr': h}
            for l, h in zip(self.c['ped_lines'], self.c.get('ped_half', []))
        ]  # (a village has only paths)
        for road in sorted(lanes, key=lambda q: -q['line'].length):
            L = road['line'].intersection(self.box)
            L = max(getattr(L, 'geoms', [L]), key=lambda g: g.length)
            if L.geom_type != 'LineString' or L.length < 24:
                continue
            best = None
            for sg in (1, -1):
                o = sg * (road['lanes'] * road['lw'] / 2 + (road['pl'] if sg > 0 else road['pr']) + 0.62)
                for start in (2, 5, 8, 11):
                    run, s = [], start
                    while s < L.length - 1:
                        for e in (0, 1, -1, 2, -2, 3, -3, 4):
                            if not 0.6 < s + e < L.length - 0.6:
                                continue
                            a, b = L.interpolate(s + e - 0.5), L.interpolate(s + e + 0.5)
                            t = math.atan2(b.y - a.y, b.x - a.x)
                            x, y = (a.x + b.x) / 2 - math.sin(t) * o, (a.y + b.y) / 2 + math.cos(t) * o
                            d = Point(x, y)
                            if (
                                self.how('poles', x, y)
                                and self.box_p.contains(d)
                                and not self.life.road_p.intersects(d.buffer(0.26))
                                and not carr.intersects(d.buffer(0.26))
                                and self.c['BUILD'].distance(d) > 1.2
                                and not self.keep_p.intersects(d.buffer(0.3))
                                and self.life.free(x, y, 0.22, self.box_p)
                                and not d.buffer(0.3).intersects(self.cross)
                                and all(math.dist((x, y), p[:2]) > 14 for p in placed)
                            ):
                                if not run or clear(run[-1][:2], (x, y)):
                                    run.append((x, y, t))
                                break
                        s += 27
                    cost = sum(LineString([a[:2], b[:2]]).intersection(crowns).length for a, b in zip(run, run[1:]))
                    n = len(run) - cost / 6
                    if len(run) > 1 and (best is None or n > best[0]):
                        best = (n, run)
            if not best or best[0] < 1.2:
                continue
            run = best[1]
            n, st, h = r.choice([2, 3, 3]), int(r.random() < 0.2), 8.4
            zs = [self.c['surface_z'](x, y) for x, y, _ in run]
            k = r.randrange(len(run))
            for i, ((x, y, t), z) in enumerate(zip(run, zs)):
                j, q = max(i - 1, 0), min(i + 1, len(run) - 1)
                a = math.atan2(run[q][1] - run[j][1], run[q][0] - run[j][0])
                self.put('utility_pole', x, y, yaw=a, st=st, tr=int(i == k), n=n, h=h)
                self.life.take(x, y, 0.25)
                self.keep_off(Point(x, y).buffer(0.2))
                placed.append((x, y))
                self.drop(x, y, z + h - 1.3)
            for (x0, y0, _), (x1, y1, _), z0, z1 in zip(run, run[1:], zs, zs[1:]):
                D = math.dist((x0, y0), (x1, y1))
                Lk = round(D)
                dz = round((z1 - z0) * 5) / 5
                a = math.atan2(y1 - y0, x1 - x0)
                self.put('pole_wires', (x0 + x1) / 2, (y0 + y1) / 2, yaw=a, z=z0 + h, sx=D / Lk, L=Lk, n=n, dz=dz)

    def drop(self, x: float, y: float, z: float) -> None:
        """the wire from a pole to the closest house"""
        best = None
        for w in self.walls:
            if w.g['z1'] < 3.0 or w.g['z0'] > 0.01:
                continue
            for u in (w.L * i / 6 for i in range(1, 6)):
                b = w.at(u, 0.02)
                L = math.dist((x, y), b)
                top = min(w.g['z1'] - 0.75, 5.4)
                if not 3.0 < L < 19 or (best and best[0] < L) or (x - b[0]) * -w.dy + (y - b[1]) * w.dx < L * 0.35:
                    continue
                dz = round((w.base + top - z) * 2) / 2
                q = z + dz - w.base
                if (
                    not w.plain(u, q - 0.65, q + 0.2)
                    or self.house.intersects(LineString([(x, y), w.at(u, 0.1)]))
                    or self.life.road_p.intersects(LineString([(x, y), b]))
                ):
                    continue
                best = (L, b, dz)
        if best and best[1]:
            L, b, dz = best
            Lk = max(3, round(L))
            self.put(
                'cable_span',
                (x + b[0]) / 2,
                (y + b[1]) / 2,
                yaw=math.atan2(b[1] - y, b[0] - x),
                z=z,
                sx=L / Lk,
                L=Lk,
                n=1,
                dz=dz,
                seed=0,
            )

    # ------------------------------------------------------------
    def key(self, *parts) -> None:
        """the random choices that follow depend on this key alone (kind and place, with the seed), not on how many were drawn
        before: one more bench in one square leaves every other square, street and feature as it was"""
        self.rnd.seed(' '.join(f'{p:.1f}' if isinstance(p, float) else str(p) for p in (self.seed0, *parts)))

    def early(self) -> None:
        self.sites = []
        self.key('works')
        self.works()
        self.key('scaffolds')
        self.scaffolds()
        self.key('skips')
        self.skips()
        self.key('parked_mopeds')
        self.parked_mopeds()

    def late(self) -> None:
        self.key('columns')
        self.columns()
        self.key('bikes')
        self.bikes()
        self.key('scooters')
        self.scooters()
        self.key('deliveries')
        self.deliveries()
        self.key('poles')
        self.poles()
        self.key('cables')
        self.cables()
