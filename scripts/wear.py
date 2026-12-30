"""What years of use do to the ground: it is no longer flat (Relief), and it is dirty and mended (Wear). Called by prep_site.py;
blender/ground_wear.py makes the surfaces.

Relief    centimetres added to the terrain. The road falls to its gutters and is worn hollow under the wheels, the paving has sunk in
          places, falls to the drain of a pedestrian street and comes down to the road at crossings. Lanes stay within LANE metres of the
          terrain, so whatever drives on them needs no change.
Wear.rows flat pictures laid on the ground: {m: material key of M['ground_wear'] (blender/materials.py), on: r road, w paving, a both,
          z: millimetres above it (what is laid over what), q: [x, y, u, v] of the four corners}
Wear.kerbs one row per kerb stone: {p: middle, a, b: its two ends [x, y, outward x, outward y, height of the paving], c: number for its chips}

Style keys (street): wear 0..1.5, how much of it all (default 1); 0 leaves the ground as new.
"""

from __future__ import annotations

from typing import Any
from collections.abc import Callable
from collections.abc import Iterator
from typing import TYPE_CHECKING

import math, random
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import substring, unary_union
from shapely.prepared import prep

if TYPE_CHECKING:
    from shapely.geometry import GeometryCollection
    from shapely.geometry import MultiPolygon
    from shapely.geometry.base import BaseGeometry
    from shapely.prepared import PreparedGeometry
    from street_life import StreetLife


LANE = 0.045  # the most a driving lane may differ from the terrain
KERB = 0.18  # width of a kerb stone
Z = dict(patch=4, seal=7, paint=10, track=13, dirt=16, crack=19, spot=22, leaf=26)  # the opaque ones lie lowest


def smooth(t: float | np.ndarray) -> float | np.ndarray:
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def lattice(x: Any, y: Any, cell: float, seed: int) -> float | np.ndarray:
    """soft noise -1..1 of the place itself, the same whatever is around it"""

    def corner(i, j):
        h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((h ^ (h >> 16)) & 0xFFFF) / 32767.5 - 1

    u, v = np.asarray(x) / cell, np.asarray(y) / cell
    i, j = np.floor(u), np.floor(v)
    a, b = smooth(u - i), smooth(v - j)
    return (corner(i, j) * (1 - a) + corner(i + 1, j) * a) * (1 - b) + (
        corner(i, j + 1) * (1 - a) + corner(i + 1, j + 1) * a
    ) * b


def parts(g: BaseGeometry, kind: str) -> list[BaseGeometry]:
    return [
        h
        for q in getattr(g, 'geoms', [g])
        for h in (parts(q, kind) if hasattr(q, 'geoms') else [q])
        if h.geom_type == kind and not h.is_empty
    ]


class Relief:
    CELL = 0.25

    def __init__(
        self,
        box: Polygon,
        carr: Polygon,
        solid: MultiPolygon,
        lanes: list[LineString],
        crossings: list[dict],
        drains: list[LineString],
        k: float = 1.0,
        seed: int = 0,
        works: GeometryCollection | None = None,
    ) -> None:
        """solid, works: what the ground has to meet as it is (buildings; stairs and bridges, on the road too); lanes: [middle line of a lane]"""
        self.k, self.seed, self.box = k, seed, box
        x0, y0, x1, y1 = box.bounds
        self.x0, self.y0 = x0 - 2, y0 - 2
        self.n = int((x1 - x0 + 4) / self.CELL) + 1, int((y1 - y0 + 4) / self.CELL) + 1
        self.inside = self.distance(carr)  # metres to the kerb, on the road
        self.wall = self.distance(solid, True)
        self.edge = self.distance(box if works is None else box.difference(works))
        self.drain = self.distance(unary_union([d.buffer(0.13) for d in drains]), True) if drains else None
        ruts = (
            unary_union([l.offset_curve(s * 0.78).buffer(0.13) for l in lanes for s in (-1, 1)]) if lanes else Polygon()
        )
        self.rut = self.distance(ruts, True)
        self.ends = [(p, LineString([c['a'], c['b']])) for c in crossings for p in (c['a'], c['b'])]

    def distance(self, geom: BaseGeometry, outside: bool = False) -> np.ndarray:
        """metres to the edge of a shape, on the grid"""
        im = Image.new('L', self.n, 0)
        d = ImageDraw.Draw(im)

        def px(r):
            return [((x - self.x0) / self.CELL, (y - self.y0) / self.CELL) for x, y, *_ in r.coords]

        for g in parts(geom, 'Polygon'):
            if len(g.interiors):  # (holes: drawn apart, another polygon may lie in one)
                one = Image.new('L', self.n, 0)
                e = ImageDraw.Draw(one)
                e.polygon(px(g.exterior), fill=1)
                for h in g.interiors:
                    e.polygon(px(h), fill=0)
                im.paste(1, mask=one.point(lambda v: v * 255))
            else:
                d.polygon(px(g.exterior), fill=1)
        a = np.asarray(im) > 0
        a = ~a if outside else a
        return (
            (ndimage.distance_transform_edt(a) * self.CELL).astype(np.float32)
            if not a.all()
            else np.full(a.shape, 99, np.float32)
        )

    def at(self, field: np.ndarray, x: Any, y: Any) -> float | np.ndarray:
        j, i = (
            np.clip((np.asarray(v, float) - o) / self.CELL, 0, n - 1.001)
            for v, o, n in ((y, self.y0, self.n[1]), (x, self.x0, self.n[0]))
        )
        j0, i0 = j.astype(int), i.astype(int)
        a, b = i - i0, j - j0
        return (field[j0, i0] * (1 - a) + field[j0, i0 + 1] * a) * (1 - b) + (
            field[j0 + 1, i0] * (1 - a) + field[j0 + 1, i0 + 1] * a
        ) * b

    def road(self, x: Any, y: Any) -> float | np.ndarray:
        d = self.at(self.inside, x, y)
        fall = -0.032 + 0.046 * (1 - (1 - np.clip(d / 3.2, 0, 1)) ** 2)
        sag = 0.006 * lattice(x, y, 3.7, self.seed + 1) + 0.003 * lattice(x, y, 1.4, self.seed + 2)
        rut = -0.007 * np.exp(-((self.at(self.rut, x, y) / 0.33) ** 2))
        return self.k * (fall + (sag + rut) * smooth(d / 0.8)) * smooth(self.at(self.edge, x, y) / 2.5)

    def walk(self, x: float | np.ndarray, y: float | np.ndarray) -> float | np.ndarray:
        """how much the pavement rises or sinks at these points"""
        x, y = np.asarray(x, float), np.asarray(y, float)
        z = 0.008 * lattice(x, y, 3.1, self.seed + 3) + 0.005 * lattice(x, y, 1.3, self.seed + 4)
        z = z - 0.024 * smooth((lattice(x, y, 2.3, self.seed + 5) - 0.45) / 0.4)  # sunken places
        if self.drain is not None:
            z = z - 0.022 * (1 - smooth(self.at(self.drain, x, y) / 1.7))
        z = z * self.k
        for (px, py), l in self.ends:  # down to the road at the end of a crossing
            near = (np.abs(x - px) < 5) & (np.abs(y - py) < 5)
            if near.any():
                (ax, ay), (bx, by) = l.coords
                n = l.length or 1
                tx, ty = (bx - ax) / n, (by - ay) / n
                along, across = (x - px) * tx + (y - py) * ty, np.abs((y - py) * tx - (x - px) * ty)
                q = np.hypot(np.maximum(np.abs(along) - 0.45, 0) / 1.5, np.maximum(across - 1.7, 0) / 1.1)
                z = np.where(near, np.minimum(z, z * smooth(q) - 0.115 * (1 - smooth(q))), z)
        return z * smooth(self.at(self.wall, x, y) / 0.9) * smooth(self.at(self.edge, x, y) / 2.5)


def strip(
    pts: list[list] | LineString,
    width: float,
    tile: float,
    u0: float = 0.0,
    step: float = 1.2,
    flip: bool = False,
    whole: bool = True,
) -> Iterator[list[list]]:
    """quads along a line, u along it (one unit every `tile` metres), v 1 on its left side (flip: on its right). whole: the picture spans the
    width; else it keeps its proportions"""
    l = pts if isinstance(pts, LineString) else LineString(pts)
    if l.length < 0.05:
        return
    s = sorted({0.0, l.length, *(l.project(Point(p)) for p in l.coords[1:-1])})
    s = [
        a + (b - a) * i / n for a, b in zip(s, s[1:]) for n in [max(1, math.ceil((b - a) / step))] for i in range(n)
    ] + [l.length]
    s = [a for i, a in enumerate(s) if i == 0 or a - s[i - 1] > 0.02 or i == len(s) - 1]
    P = np.array([l.interpolate(a).coords[0][:2] for a in s])
    D = np.diff(P, axis=0)
    D /= np.maximum(np.hypot(*D.T), 1e-9)[:, None]
    T = np.vstack([D[:1], D[:-1] + D[1:], D[-1:]])
    T /= np.maximum(np.hypot(*T.T), 0.3)[:, None]
    N = np.stack([-T[:, 1], T[:, 0]], 1)
    N /= np.maximum(
        0.5, np.abs((N * np.stack([-np.vstack([D, D[-1:]])[:, 1], np.vstack([D, D[-1:]])[:, 0]], 1)).sum(1))
    )[:, None]
    A, B = P + N * width / 2, P - N * width / 2
    va, vb = (0, 1) if flip else (1, 0) if whole else (u0 * 7 % 1 + width / tile, u0 * 7 % 1)
    for q in (A, B):  # (the inside of a tight bend waits in place instead of going back)
        for i in range(len(s) - 1):
            if (q[i + 1] - q[i]) @ D[i] < 0.002:
                q[i + 1] = q[i]
    for i in range(len(s) - 1):
        u, w = u0 + s[i] / tile, u0 + s[i + 1] / tile
        yield [[*B[i], u, vb], [*B[i + 1], w, vb], [*A[i + 1], w, va], [*A[i], u, va]]


def sheet(x: float, y: float, a: Any, b: float, yaw: float, uv: float | None = None) -> list[list[float]]:
    """one rectangle, a by b half sizes. uv: metres per unit (a picture that repeats); without, the picture fills it once"""
    c, s = math.cos(yaw), math.sin(yaw)

    def at(u, v):
        return (x + c * u - s * v, y + s * u + c * v)

    r = random.Random(round(x * 97 + y * 31, 1))
    o = (r.random(), r.random())
    return [
        [*at(i * a, j * b), *((o[0] + i * a / uv, o[1] + j * b / uv) if uv else (0.5 + i / 2, 0.5 + j / 2))]
        for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))
    ]


class Wear:
    def __init__(self, c: dict, relief: Relief, lanes: list[tuple[LineString, float]], lines: list[dict]) -> None:
        """c: the plan of the furniture (prep_site.py); lanes: [(middle line in the direction of travel, width)]; lines: markings"""
        self.c, self.f, self.lanes, self.lines = c, relief, lanes, lines
        self.rnd = random.Random(c['seed'] + 311)
        self.rows, self.kerbs = [], []
        self.st = c.get('street_at') or (lambda x, y: c.get('style', {}))
        self.box = c['BOX']
        self.inner = prep(self.box.buffer(-0.4))
        self.walk = unary_union([c['side'], c['ped']]).intersection(self.box)
        self.junctions = c['junctions']

    def much(self, x: float, y: float) -> float:
        return self.st(x, y).get('wear', 1.0)

    def yes(self, p: float, x: float, y: float) -> bool:
        return self.rnd.random() < p * self.much(x, y)

    def put(self, m: str, on: str, z: str, quads: Iterator[list] | list[list]) -> None:
        for q in quads:
            self.rows.append({'m': m, 'on': on, 'z': Z[z], 'q': [[round(float(v), 4) for v in p] for p in q]})

    def along(self, geom: BaseGeometry, least: float = 0.4) -> list[LineString]:
        """the pieces of a line that lie in the site"""
        return [l for l in parts(geom.intersection(self.box), 'LineString') if l.length > least]

    # ------------------------------------------------------------ road
    def paint(self) -> None:
        """centre and edge lines, parking bays, zebras. The same rhythm everywhere: 3 m of dash, 4.5 m of gap"""
        for l in self.lines:
            L, w = LineString(l['pts']), l['w']
            pieces = [L] if l['kind'] else [substring(L, s, min(s + 3, L.length)) for s in np.arange(0, L.length, 7.5)]
            for p in pieces:
                if p.length > 0.2:
                    self.put(
                        'paint_old' if self.rnd.random() < 0.3 else 'paint',
                        'r',
                        'paint',
                        strip(p, w, 4.0, self.rnd.random(), whole=False),
                    )
            if l['kind'] == 2:
                for s in np.arange(0, L.length, 5.0):
                    a, b = L.interpolate(s), L.interpolate(min(s + 0.1, L.length))
                    t = math.atan2(b.y - a.y, b.x - a.x)
                    if b.distance(a) > 0.05:
                        self.put(
                            'paint',
                            'r',
                            'paint',
                            [
                                sheet(
                                    a.x - math.sin(t) * l['side'],
                                    a.y + math.cos(t) * l['side'],
                                    1.0,
                                    0.05,
                                    t + math.pi / 2,
                                    4.0,
                                )
                            ],
                        )
        for c in self.c['crossings']:
            L = LineString([c['a'], c['b']])
            t = math.atan2(c['b'][1] - c['a'][1], c['b'][0] - c['a'][0])
            for s in np.arange(1.0, L.length - 0.45, 1.0):
                p = L.interpolate(s)
                hit = any(abs(l.distance(p) - 0.78) < 0.42 for l, _ in self.lanes)  # (in the path of the wheels)
                self.put(
                    'paint_old' if hit and self.much(p.x, p.y) else 'paint',
                    'r',
                    'paint',
                    [sheet(p.x, p.y, 0.25, c['w'] / 2, t, 4.0)],
                )

    def wheels(self) -> None:
        """the two tracks that tyres darken in each lane"""
        rnd = self.rnd
        for L, _w in self.lanes:
            for l in self.along(L):
                m = l.interpolate(0.5, normalized=True)
                if not self.much(m.x, m.y):
                    continue
                for s in (-0.78, 0.78):
                    self.put('track', 'r', 'track', strip(l.offset_curve(s), 0.78, 8.0, rnd.random()))
                self.put('drip', 'r', 'track', strip(l, 0.85, 8.0, rnd.random()))
                for _ in range(max(1, round(l.length / 45))):  # somebody braked
                    p = l.interpolate(rnd.uniform(0, l.length))
                    self.brake(l, l.project(p), 0.2)
            for c in self.c['crossings']:  # and everybody does before a zebra
                q = L.intersection(LineString([c['a'], c['b']]))
                if q.geom_type == 'Point':
                    self.brake(L, L.project(q) - c['w'] / 2 - rnd.uniform(0.3, 2), 0.45)
        for x, y in self.junctions:  # turning wheels
            P = Point(x, y)
            ends = []
            for L, _w in self.lanes:
                if L.distance(P) < 3:
                    s = L.project(P)
                    ends += [L.interpolate(s + d).coords[0] for d in (-8.5, 8.5) if 0 < s + d < L.length]
            for i, a in enumerate(ends):
                for b in ends[:i]:
                    bend = abs(math.sin(math.atan2(a[1] - y, a[0] - x) - math.atan2(b[1] - y, b[0] - x)))
                    if bend > 0.5 and self.yes(0.22, x, y):
                        for o in (-0.75, 0.75):
                            curve = LineString(
                                [
                                    [a[k] * (1 - t) ** 2 + (x, y)[k] * 2 * t * (1 - t) + b[k] * t * t for k in (0, 1)]
                                    for t in np.linspace(0.12, 0.88, 9)
                                ]
                            )
                            self.put('track', 'r', 'track', strip(curve.offset_curve(o), 0.6, 8.0, rnd.random()))

    def brake(self, L: LineString, end: float, p: float) -> None:
        rnd = self.rnd
        n = rnd.uniform(2.5, 7.5)
        q = L.interpolate(max(end, 0))
        if end - n < 0 or not self.yes(p, q.x, q.y):
            return
        l = substring(L, end - n, end)
        for s in (-0.76, 0.76):
            if rnd.random() < 0.85:
                self.put('skid', 'r', 'track', strip(l.offset_curve(s + rnd.uniform(-0.04, 0.04)), 0.21, l.length))

    def mended(self) -> None:
        """patches, trenches of pipes with their bitumen joints, cracks"""
        rnd = self.rnd
        road = prep(self.c['carr'].buffer(-0.36))
        for L, w in self.lanes:
            for l in self.along(L, 4):
                for s in np.arange(rnd.uniform(1, 9), l.length - 1, 1.0):
                    a, b = l.interpolate(s), l.interpolate(min(s + 0.5, l.length))
                    t = math.atan2(b.y - a.y, b.x - a.x)
                    if b.distance(a) < 0.2:
                        continue
                    if self.yes(0.055, a.x, a.y):  # a mended hole
                        o = rnd.uniform(-0.9, 0.9)
                        self.patch(
                            a.x - math.sin(t) * o,
                            a.y + math.cos(t) * o,
                            rnd.uniform(0.45, 1.6),
                            rnd.uniform(0.35, 0.85),
                            t + rnd.uniform(-0.05, 0.05),
                            road,
                        )
                    if self.yes(0.010, a.x, a.y):  # a trench across, to a house
                        self.trench(a, t + math.pi / 2 + rnd.uniform(-0.12, 0.12), rnd.uniform(0.25, 0.4))
                    if self.yes(0.05, a.x, a.y):
                        o = rnd.choice([-1, 1]) * rnd.uniform(0.4, 1.2)
                        r = rnd.uniform(0.6, 1.5)
                        self.put(
                            f'net_{rnd.randrange(3)}',
                            'r',
                            'crack',
                            [sheet(a.x - math.sin(t) * o, a.y + math.cos(t) * o, r * 1.25, r * 0.8, t)],
                        )
                    if self.yes(0.045, a.x, a.y):  # across, open or already filled
                        self.crack(a, t + math.pi / 2 + rnd.uniform(-0.35, 0.35), rnd.uniform(1.6, w * 1.1))
                    if self.yes(0.03, a.x, a.y):
                        self.crack(
                            Point(a.x - math.sin(t) * w * 0.46, a.y + math.cos(t) * w * 0.46),
                            t + rnd.uniform(-0.04, 0.04),
                            rnd.uniform(3, 11),
                        )

    def crack(self, p: Point, t: float, n: float) -> None:
        d = (math.cos(t) * n / 2, math.sin(t) * n / 2)
        l = LineString([(p.x - d[0], p.y - d[1]), (p.x + d[0], p.y + d[1])])
        filled = self.rnd.random() < 0.45
        self.put(
            'seal' if filled else 'split', 'r', 'seal' if filled else 'crack', strip(l, 0.25, 4.0, self.rnd.random())
        )

    def patch(self, x: float, y: float, a: float, b: float, t: float, road: PreparedGeometry) -> None:
        c, s = math.cos(t), math.sin(t)
        P = [(x + c * u * a - s * v * b, y + s * u * a + c * v * b) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        if not road.contains(Polygon(P)):
            return
        self.put(f'patch_{self.rnd.randrange(3)}', 'r', 'patch', [sheet(x, y, a, b, t, 3.0)])
        if self.rnd.random() < 0.75:
            for p, q in zip(P, P[1:] + P[:1]):
                self.put('seal', 'r', 'seal', strip([p, q], 0.16, 4.0, self.rnd.random()))

    def trench(self, p: Point, t: float, half: float) -> None:
        d = (math.cos(t) * 25, math.sin(t) * 25)
        l = LineString([(p.x - d[0], p.y - d[1]), (p.x + d[0], p.y + d[1])]).intersection(self.c['carr'].buffer(-0.1))
        l = next((g for g in parts(l, 'LineString') if g.distance(p) < 0.1), None)
        if l is None or l.length > 16:
            return
        self.put(
            f'patch_{self.rnd.randrange(3)}', 'r', 'patch', strip(l, half * 2, 3.0, self.rnd.random(), whole=False)
        )
        for o in (-half, half):
            self.put('seal', 'r', 'seal', strip(l.offset_curve(o), 0.16, 4.0, self.rnd.random()))

    def parked(self) -> None:
        """what drips from an engine while the car stands"""
        rnd = self.rnd
        for g in parts(self.c['park_zone'].intersection(self.box), 'Polygon'):
            for _ in range(int(g.area / 7)):
                x, y = rnd.uniform(g.bounds[0], g.bounds[2]), rnd.uniform(g.bounds[1], g.bounds[3])
                if g.contains(Point(x, y)) and self.yes(0.9, x, y):
                    r = rnd.uniform(0.35, 0.85)
                    self.put(f'oil_{rnd.randrange(3)}', 'r', 'spot', [sheet(x, y, r, r, rnd.uniform(0, 6.28))])

    # ------------------------------------------------------------ gutter and kerb
    def gutter(self, trees: list) -> None:
        """dirt, moss and leaves along the kerb"""
        rnd = self.rnd
        T = unary_union([Point(p).buffer(6) for p in trees]) if trees else Polygon()
        T = prep(T)
        for pts in self.c['curb_lines']:
            L = LineString(pts)
            s = 0.0
            while s < L.length - 0.5:  # (the road is on the left of the line)
                n = rnd.uniform(5, 14)
                l = substring(L, s, min(s + n, L.length))
                m = l.interpolate(0.5, normalized=True)
                s += n
                if l.length < 0.4:
                    continue
                if self.yes(0.9, m.x, m.y):
                    self.put('gutter', 'r', 'dirt', strip(l.offset_curve(0.29), 0.60, 4.0, rnd.random(), flip=True))
                if self.yes(0.85 if T.contains(m) else 0.10, m.x, m.y):
                    a = rnd.uniform(0, max(0, l.length - 4))
                    self.put(
                        'drift',
                        'r',
                        'leaf',
                        strip(
                            substring(l, a, min(a + rnd.uniform(2.5, 8), l.length)).offset_curve(0.27),
                            0.56,
                            4.0,
                            rnd.random(),
                            flip=True,
                        ),
                    )
                if self.yes(0.35, m.x, m.y):
                    a = rnd.uniform(0, l.length * 0.6)
                    self.put(
                        'moss',
                        'r',
                        'dirt',
                        strip(
                            substring(l, a, min(a + rnd.uniform(1.5, 5), l.length)).offset_curve(0.03),
                            0.10,
                            4.0,
                            rnd.random(),
                        ),
                    )

    def channel(self) -> None:
        """dirt, moss and leaves along the drain of a pedestrian street"""
        rnd = self.rnd
        for L in self.c.get('drains', []):
            for l in self.along(L, 5):
                m = l.interpolate(0.5, normalized=True)
                van = self.yes(0.55, m.x, m.y)  # one that delivers, a tractor
                if 'ground' not in self.st(m.x, m.y).get(
                    'life', ('ground',)
                ):  # no grating there (street_life.py): nothing gathers along it
                    for side in (1, -1) if van else ():
                        self.put('track', 'w', 'track', strip(l.offset_curve(side * 0.80), 0.62, 8.0, rnd.random()))
                    continue
                for side in (1, -1):
                    if self.yes(0.5, m.x, m.y):
                        a = rnd.uniform(0, l.length * 0.4)
                        self.put(
                            'foot',
                            'w',
                            'dirt',
                            strip(
                                substring(l, a, a + rnd.uniform(3, 12)).offset_curve(side * 0.30),
                                0.34,
                                4.0,
                                rnd.random(),
                                flip=side > 0,
                            ),
                        )
                    if van:
                        self.put('track', 'w', 'track', strip(l.offset_curve(side * 0.80), 0.62, 8.0, rnd.random()))
                    if self.yes(0.4, m.x, m.y):
                        a = rnd.uniform(0, l.length * 0.6)
                        self.put(
                            'moss',
                            'w',
                            'crack',
                            strip(
                                substring(l, a, a + rnd.uniform(0.8, 2.5)).offset_curve(side * 0.16),
                                0.11,
                                4.0,
                                rnd.random(),
                            ),
                        )
                    if self.yes(0.12, m.x, m.y):
                        a = rnd.uniform(0, l.length * 0.5)
                        self.put(
                            'drift',
                            'w',
                            'leaf',
                            strip(
                                substring(l, a, a + rnd.uniform(1.5, 4)).offset_curve(side * 0.36),
                                0.5,
                                4.0,
                                rnd.random(),
                                flip=side > 0,
                            ),
                        )

    def border(self) -> None:
        """where paving ends in grass or earth: moss creeps in, tufts grow over the edge"""
        rnd = self.rnd
        self.edge = []
        hard = unary_union([self.c['BUILD'], self.c['carr'], self.c['curb']]).buffer(0.3)
        for l in self.along(self.c['ped'].buffer(0.02).buffer(-0.02).simplify(0.05).boundary.difference(hard), 1.0):
            s = 0.0
            while s < l.length - 0.8:
                g = substring(l, s, min(s + rnd.uniform(1.2, 5), l.length))
                s += g.length + rnd.uniform(0, 2)
                m = g.interpolate(0.5, normalized=True)
                if self.yes(0.75, m.x, m.y):
                    self.put('moss', 'w', 'crack', strip(g, rnd.uniform(0.25, 0.55), 4.0, rnd.random()))
                    self.edge += [
                        g.interpolate(rnd.random(), normalized=True).coords[0][:2] for _ in range(round(g.length / 0.7))
                    ]

    def stones(self):
        """cuts the kerb into stones, some of them chipped or sunk"""
        rnd = self.rnd
        for pts in self.c['curb_lines']:
            L = LineString(pts)
            cuts, s = [0.0], 0.0
            while s < L.length:
                a, b, c = (L.interpolate(min(s + e, L.length)) for e in (0, 0.5, 1.0))
                t = (
                    abs(math.remainder(math.atan2(c.y - b.y, c.x - b.x) - math.atan2(b.y - a.y, b.x - a.x), math.tau))
                    if s + 1 < L.length
                    else 0
                )
                s += rnd.uniform(0.90, 1.02) if t < 0.03 else 0.5 if t < 0.25 else 0.3
                cuts.append(min(s, L.length))
            if len(cuts) > 2 and cuts[-1] - cuts[-2] < 0.25:
                del cuts[-2]
            P = [L.interpolate(s).coords[0][:2] for s in cuts]
            ends = []
            for i, p in enumerate(P):
                a, b = P[max(i - 1, 0)], P[min(i + 1, len(P) - 1)]
                d = [(q[0] - r[0], q[1] - r[1]) for q, r in ((p, a), (b, p)) if q != r]
                n = [(v / math.hypot(u, v), -u / math.hypot(u, v)) for u, v in d]
                x, y = sum(v[0] for v in n), sum(v[1] for v in n)
                k = math.hypot(x, y) or 1
                x, y = x / k, y / k
                k = max(0.6, x * n[0][0] + y * n[0][1])
                ends.append((x / k, y / k))
            X, Y = (np.array([p[i] + e[i] * KERB / 2 for p, e in zip(P, ends)]) for i in (0, 1))
            H = [self.c['ground'](x, y) for x, y in zip(X, Y)] + self.f.walk(X, Y)
            for i in range(len(P) - 1):
                if math.dist(P[i], P[i + 1]) > 0.12:
                    m = [(P[i][k] + P[i + 1][k]) / 2 for k in (0, 1)]
                    a, b = ([round(float(v), 4) for v in (*P[j], *ends[j], H[j])] for j in (i, i + 1))
                    self.kerbs.append(
                        {
                            'p': [round(v, 3) for v in m],
                            'a': a,
                            'b': b,
                            'c': rnd.randrange(1 << 20) if self.yes(0.8, *m) else 0,
                        }
                    )

    # ------------------------------------------------------------ paving
    def paving(self, spots: list[dict], busy: list) -> None:
        """spots: stains {k, x, y, r, yaw} the street planner strewed; busy: places where people stand (doors of shops, benches)"""
        rnd = self.rnd
        for r in spots:
            if self.yes(1, r['x'], r['y']):
                self.put(
                    f'stain_{r["k"]}' if r['k'] < 3 else 'leaves',
                    'a',
                    'spot' if r['k'] < 3 else 'leaf',
                    [sheet(r['x'], r['y'], r['r'], r['r'], r['yaw'])],
                )
        wp = prep(self.walk.buffer(0.05))
        foot = []
        for l in self.along(
            self.c['BUILD'].simplify(0.05).boundary.intersection(self.walk.buffer(0.12)), 0.6
        ):  # foot of the walls
            for a, b in zip(l.coords, l.coords[1:]):
                n = math.dist(a, b)
                if n < 0.5:
                    continue
                for s in (-1, 1):
                    o = (-(b[1] - a[1]) / n * s, (b[0] - a[0]) / n * s)
                    m = ((a[0] + b[0]) / 2 + o[0] * 0.25, (a[1] + b[1]) / 2 + o[1] * 0.25)
                    if wp.contains(Point(m)):
                        foot.append((a, b, o))
                        g = LineString(
                            [(a[0] + o[0] * 0.27, a[1] + o[1] * 0.27), (b[0] + o[0] * 0.27, b[1] + o[1] * 0.27)]
                        )
                        if self.yes(0.85, *m):
                            self.put('foot', 'w', 'dirt', strip(g, 0.56, 4.0, rnd.random(), flip=s > 0))
                        if n > 1.2 and self.yes(0.3, *m):
                            g = LineString(
                                [(a[0] + o[0] * 0.03, a[1] + o[1] * 0.03), (b[0] + o[0] * 0.03, b[1] + o[1] * 0.03)]
                            )
                            k = rnd.uniform(0, n * 0.6)
                            self.put(
                                'moss',
                                'w',
                                'crack',
                                strip(substring(g, k, min(n, k + rnd.uniform(0.8, 3.5))), 0.11, 4.0, rnd.random()),
                            )
                        break
        self.foot = foot
        W = self.walk.buffer(-0.4)
        x0, y0, x1, y1 = self.walk.bounds if not self.walk.is_empty else (0, 0, 0, 0)
        inside = prep(W)
        for x, y in busy:
            if self.yes(0.8, x, y):
                self.put(
                    'gum',
                    'w',
                    'spot',
                    [sheet(x + rnd.uniform(-1, 1), y + rnd.uniform(-1, 1), 1.0, 1.0, rnd.uniform(0, 6.28))],
                )
        side = prep(self.c['side'].buffer(-0.2))
        ang = self.c['angle']
        for _ in range(int((x1 - x0) * (y1 - y0) / 9)):
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            p = Point(x, y)
            if not inside.contains(p):
                continue
            r = rnd.random()
            if r < 0.30 and self.yes(0.8, x, y):
                self.put('gum', 'w', 'spot', [sheet(x, y, 1.0, 1.0, rnd.uniform(0, 6.28))])
            elif r < 0.42 and self.yes(0.7, x, y):
                q = rnd.uniform(0.45, 1.0)
                self.put(f'chip_{rnd.randrange(3)}', 'w', 'crack', [sheet(x, y, q, q, rnd.uniform(0, 6.28))])
            elif 0.47 < r < 0.72 and self.yes(0.6, x, y):  # something was spilt
                q = rnd.uniform(0.45, 1.3)
                self.put(f'stain_{rnd.randrange(3)}', 'w', 'spot', [sheet(x, y, q, q, rnd.uniform(0, 6.28))])
            elif r < 0.47 and self.yes(0.7, x, y):  # opened for a pipe and closed with whatever was there
                k = 'curb_lines'
                near = min((LineString(l) for l in self.c[k]), key=lambda l: l.distance(p), default=None)
                t = ang
                if near is not None and near.distance(p) < 6:
                    s = near.project(p)
                    a, b = near.interpolate(max(s - 0.3, 0)), near.interpolate(s + 0.3)
                    t = math.atan2(b.y - a.y, b.x - a.x)
                a, b = rnd.choice([(rnd.uniform(0.3, 0.6), rnd.uniform(0.3, 0.5)), (rnd.uniform(0.9, 2.6), 0.25)])
                g = sheet(x, y, a, b, t, 3.0)
                if side.contains(Polygon([q[:2] for q in g])):
                    self.put('patch_3', 'w', 'patch', [g])
                    for q, w in zip(g, g[1:] + g[:1]):
                        self.put('split', 'w', 'crack', strip([q[:2], w[:2]], 0.10, 4.0, rnd.random()))

    def yards(self) -> None:
        """concrete yards: what drips from trucks, cracks, places mended"""
        rnd = self.rnd
        for g in parts(self.c.get('concrete', Polygon()).intersection(self.box).buffer(-0.9), 'Polygon'):
            inside = prep(g)
            for _ in range(int(g.envelope.area / 14)):
                x, y = rnd.uniform(g.bounds[0], g.bounds[2]), rnd.uniform(g.bounds[1], g.bounds[3])
                if inside.contains(Point(x, y)) and self.yes(0.6, x, y):
                    k = rnd.random()
                    a = rnd.uniform(0, 6.28)
                    if k < 0.5 and not self.c['carr'].is_empty:
                        r = rnd.uniform(0.3, 0.85)
                        self.put(f'oil_{rnd.randrange(3)}', 'a', 'spot', [sheet(x, y, r, r, a)])
                    elif k < 0.75:
                        r = rnd.uniform(0.5, 0.85)
                        self.put(f'chip_{rnd.randrange(3)}', 'a', 'crack', [sheet(x, y, r, r, a)])
                    elif k < 0.85:
                        self.put(
                            'patch_3',
                            'a',
                            'patch',
                            [sheet(x, y, rnd.uniform(0.4, 0.9), rnd.uniform(0.3, 0.7), self.c['angle'], 3.0)],
                        )

    def weeds(self, put: Callable) -> None:
        """tufts in the joints: at the foot of walls and behind the kerb. put: StreetLife.put"""
        rnd = self.rnd
        spots = [
            (a[0] + (b[0] - a[0]) * t + o[0] * 0.05, a[1] + (b[1] - a[1]) * t + o[1] * 0.05)
            for a, b, o in self.foot
            for _ in range(max(1, round(math.dist(a, b) / 2.6)))
            for t in [rnd.random()]
        ]
        spots += [(x + rnd.uniform(-0.12, 0.12), y + rnd.uniform(-0.12, 0.12)) for x, y in self.edge]
        for k in self.kerbs:
            if rnd.random() < 0.16:
                e = k['a']
                spots.append((e[0] + e[2] * (KERB + 0.015), e[1] + e[3] * (KERB + 0.015)))
        for x, y in spots:
            if self.inner.contains(Point(x, y)) and self.yes(0.34, x, y):
                for _ in range(rnd.choice([1, 1, 2, 3])):
                    put(
                        'weed',
                        x + rnd.uniform(-0.03, 0.03),
                        y + rnd.uniform(-0.03, 0.03),
                        yaw=rnd.uniform(0, 6.28),
                        s=rnd.uniform(0.5, 1.25),
                        k=rnd.randrange(9),
                    )

    def run(self, life: StreetLife) -> None:
        """life: the StreetLife of this place, after its run; the weeds go to its pieces"""
        trees = [(p['x'], p['y']) for p in life.props if p['k'] in (0, 11)] + [
            r['p'][:2] for r in life.c.get('given', []) if r['k'].startswith('tree|')
        ]
        busy = (
            [(s['x'], s['y']) for s in life.shops if 'x' in s]
            + [(p['x'], p['y']) for p in life.props if p['k'] == 1]
            + [e for c in self.c['crossings'] for e in (c['a'], c['b'])]
        )
        self.paint()
        self.wheels()
        self.mended()
        self.parked()
        self.gutter(trees)
        self.channel()
        self.border()
        self.stones()
        self.paving(life.spots, busy)
        self.yards()
        life.doing = None
        self.weeds(life.put)
