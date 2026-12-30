"""The buildings of an airport, each one on its real outline: terminals with their halls behind glass, hangars, cargo sheds, offices, fire
station, control tower, car park decks, canopies and tanks. house(spec, M, lod) returns the mesh of one building, or of one stretch of a
long one, in the coordinates of its spec (scripts/airport_plan.py writes them); lod 0 to 3.

A wall is drawn in its own frame: X along it from its end back to its start, +Y outwards, Z up (as in blender/facade_kits.py)."""

from __future__ import annotations

from typing import Any
from collections.abc import Iterator
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random
import mathutils, shapely
from shapely.geometry import LineString, Point, Polygon, box
from meshkit import Mesh
import airport_kits as AK, people_kits, world_kits

if TYPE_CHECKING:
    import bpy


KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def polys(g: Polygon) -> list[Polygon]:
    return [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 0.01]


def triangles(p: Polygon) -> Iterator[list[tuple]]:
    """triangles that cover a polygon with holes, counter-clockwise. GEOS gives up on some that touch themselves: Blender's own way takes those"""
    try:
        found = [list(t.exterior.coords)[:3] for t in shapely.constrained_delaunay_triangles(p).geoms]
    except shapely.errors.GEOSException:
        rings = [[(*c[:2], 0.0) for c in r.coords[:-1]] for r in (p.exterior, *p.interiors)]
        flat = [c[:2] for r in rings for c in r]
        found = [[flat[i] for i in t] for t in mathutils.geometry.tessellate_polygon(rings)]
    for c in found:
        if (c[1][0] - c[0][0]) * (c[2][1] - c[0][1]) - (c[1][1] - c[0][1]) * (c[2][0] - c[0][0]) < 0:
            c.reverse()
        yield c


def sheet(mk: Mesh, p: Polygon, z: Any, mat: bpy.types.Material, up: bool = True) -> None:
    """level or bent surface over a polygon; z a number or f(x, y)"""
    f = z if callable(z) else lambda x, y: z
    ix, vs, fs = {}, [], []
    for q in polys(p):
        for t in triangles(q):
            k = []
            for x, y in t:
                a = (round(x, 4), round(y, 4))
                if a not in ix:
                    ix[a] = len(vs)
                    vs.append((x, y, f(x, y)))
                k.append(ix[a])
            fs.append(tuple(k) if up else tuple(k[::-1]))
    if fs:
        mk.add(vs, fs, mat, closed=False)


def rim(mk: Any, ring: Any, z0: Callable | float, z1: Callable | float, mat: Any, out: Any = True) -> None:
    """upright band along a ring (counter-clockwise: looks outwards); z0, z1: numbers or f(x, y)"""
    a = z0 if callable(z0) else lambda x, y: z0
    b = z1 if callable(z1) else lambda x, y: z1
    c = list(ring)
    n = len(c) - 1
    vs = [(x, y, a(x, y)) for x, y in c[:-1]] + [(x, y, b(x, y)) for x, y in c[:-1]]
    fs = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    mk.add(vs, fs if out else [f[::-1] for f in fs], mat, closed=False)


def slab(
    mk: Mesh, p: Polygon, z0: float, z1: float, top: bpy.types.Material, side: bpy.types.Material, under: Any = None
) -> None:
    p = shapely.geometry.polygon.orient(p) if p.geom_type == 'Polygon' else p
    for q in polys(p):
        q = shapely.geometry.polygon.orient(q)
        sheet(mk, q, z1, top)
        sheet(mk, q, z0, under or side, False)
        for r in (q.exterior, *q.interiors):
            rim(mk, r.coords, z0, z1, side)


class Roof:
    """height of the roof over the ground plan: it changes along one direction only. style: flat, arch, wave, shed, gable"""

    def __init__(
        self, style: str, d: list[float], o: list[float], span: float, eave: float, rise: float, waves: float = 1
    ) -> None:
        self.style, self.d, self.o, self.span, self.eave, self.rise, self.waves = (
            style,
            d,
            o,
            max(span, 1),
            eave,
            rise,
            waves,
        )

    def t(self, x: float, y: float) -> float:
        return ((x - self.o[0]) * self.d[0] + (y - self.o[1]) * self.d[1]) / self.span

    def at(self, t: float) -> float:
        if self.style == 'flat':
            return self.eave
        if self.style == 'shed':
            return self.eave + self.rise * t
        t = min(max(t, -0.2), 1.2)
        if self.style == 'gable':
            return self.eave + self.rise * (1 - abs(2 * t - 1))
        if self.style == 'arch':
            return self.eave + self.rise * (1 - (2 * t - 1) ** 2)
        return self.eave + self.rise * (0.5 - 0.5 * math.cos(math.tau * self.waves * t))

    def z(self, x: float, y: float) -> float:
        return self.at(self.t(x, y))

    def cuts(self, n: int) -> list[float]:
        if self.style in ('flat', 'shed'):
            return []
        if self.style == 'gable':
            return [0.5]
        return [i / n for i in range(-n // 8, n + n // 8 + 1)]

    def split(self, p: Polygon, n: int) -> list[Polygon]:
        """the polygon with corners wherever the roof bends: strips"""
        c = self.cuts(n)
        if not c:
            return polys(p)
        big = 4000
        dx, dy = self.d
        out = []

        def at(t, s):
            return (self.o[0] + dx * self.span * t - dy * s, self.o[1] + dy * self.span * t + dx * s)

        for a, b in zip([-50] + c, c + [50]):
            out += polys(p.intersection(Polygon([at(a, -big), at(b, -big), at(b, big), at(a, big)])))
        return out

    def line(
        self, a: list[float] | tuple[float, float], b: list[float] | tuple[float, float], n: int
    ) -> list[tuple[float, float]]:
        """points of a wall where the roof above it bends, from a to b"""
        ta, tb = self.t(*a), self.t(*b)
        ts = {0.0, 1.0}
        if abs(tb - ta) > 1e-6:
            ts |= {(c - ta) / (tb - ta) for c in self.cuts(n) if 1e-3 < (c - ta) / (tb - ta) < 0.999}
        return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t) for t in sorted(ts)]

    def cover(
        self,
        mk: Mesh,
        p: Polygon,
        thick: float,
        top: bpy.types.Material,
        side: bpy.types.Material,
        under: bpy.types.Material,
        n: int,
    ) -> None:
        """roof plate over polygon p"""
        S = self.split(p, n)
        for q in S:
            sheet(mk, q, self.z, top)
            sheet(mk, q, lambda x, y: self.z(x, y) - thick, under, False)
        for q in polys(p):
            q = shapely.geometry.polygon.orient(q)
            for r in (q.exterior, *q.interiors):
                c = list(r.coords)
                e = [x for a, b in zip(c, c[1:]) for x in self.line(a, b, n)[:-1]]
                rim(mk, e + e[:1], lambda x, y: self.z(x, y) - thick, self.z, side)


# ------------------------------------------------------------ walls: f(q, M, L, z0, z1, rnd, ...)
def split(L: float, bay: float) -> list[tuple[float, float]]:
    n = max(1, round(L / bay))
    return [(L * i / n, L * (i + 1) / n) for i in range(n)]


def curtain(
    q: Mesh,
    M: dict,
    L: float,
    z0: float,
    z1: float,
    rnd: random.Random,
    frame: str = 'silver',
    fins: float = 0.35,
    bay: float = 3.0,
    storey: float = 5.0,
) -> None:
    """glass wall of a hall: real panes near, a picture of the hall behind them from afar"""
    F = M['panel'][frame]
    H = z1 - z0
    if H < 0.5 or L < 0.3:
        q.box(0, L, -0.12, 0, z0, z1, F)
        return
    if q.lod > 1:
        for a, b in split(L, 6.0 if q.lod == 2 else 60.0):
            q.card(
                (b, -0.05, z0),
                (a, -0.05, z0),
                (a, -0.05, z1),
                (b, -0.05, z1),
                M['hall_far'][rnd.randrange(3)],
                (0, 0, max(1, round((b - a) / 6)), max(1, round(H / storey))),
            )
        for a, b in split(L, 6.0) if q.lod == 2 else ():
            q.box(a - 0.05, a + 0.05, -0.05, fins or 0.05, z0, z1, F)
        q.box(0, L, -0.05, 0.06, z0 - 0.05, z0 + 0.12, F)
        return
    rows = max(1, round(H / 2.4))
    for a, b in split(L, bay):
        m = (a + b) / 2
        for i in range(rows):
            u, v = z0 + H * i / rows, z0 + H * (i + 1) / rows
            q.card((b, -0.06, u), (a, -0.06, u), (a, -0.06, v), (b, -0.06, v), M['pane_clear'])
        q.box(a - 0.035, a + 0.035, -0.16, 0.03, z0, z1, F)
        if fins:
            q.box(a - 0.02, a + 0.02, 0.03, fins, z0, z1, M['panel']['white'])
        if q.lod == 0 and b - a > 2.2:
            q.box(m - 0.025, m + 0.025, -0.12, 0.01, z0, z1, F)
        if rnd.random() < 0.12 and q.lod == 0:
            q.box(a + 0.1, m - 0.06, -0.30, -0.27, z0 + 0.12, z0 + 2.2, M['blind'][1])  # a blind let down
    q.box(L - 0.035, L + 0.035, -0.16, 0.03, z0, z1, F)
    for i in range(rows + 1):
        u = z0 + H * i / rows
        q.box(0, L, -0.14, 0.02, max(z0, u - 0.035), min(z1, u + 0.035), F)
    if fins and q.lod == 0:
        for i in range(1, rows):
            u = z0 + H * i / rows
            q.box(0, L, fins * 0.5, fins * 0.62, u - 0.02, u + 0.02, M['panel']['white'])


def doors(q, M, x, w, z0, h, open_=False):
    """automatic glass doors with their lintel"""
    F = M['panel']['dark']
    q.box(x - w / 2 - 0.1, x + w / 2 + 0.1, -0.2, 0.16, z0 + h, z0 + h + 0.35, F, 0.01)
    for s in (-1, 1):
        q.box(x + s * w / 2 - 0.06, x + s * w / 2 + 0.06, -0.2, 0.12, z0, z0 + h, F)
    if q.lod < 2:
        g = w / 4 if open_ else 0
        for s in (-1, 1):
            a, b = sorted((x + s * (0.02 + g), x + s * (w / 2 - 0.06)))
            q.card((b, 0.04, z0 + 0.05), (a, 0.04, z0 + 0.05), (a, 0.04, z0 + h), (b, 0.04, z0 + h), M['pane_clear'])
            q.box(a, a + 0.05, 0.02, 0.06, z0, z0 + h, F)
            q.box(b - 0.05, b, 0.02, 0.06, z0, z0 + h, F)


def panels(
    q: Mesh,
    M: dict,
    L: float,
    z0: float,
    z1: float,
    rnd: random.Random,
    mat: bpy.types.Material,
    bay: float = 1.5,
    row: float = 1.2,
    y: float = 0.0,
) -> None:
    """flat metal panels with open joints"""
    q.box(0, L, y - 0.2, y, z0, z1, mat)
    if q.lod == 0:
        for a, _b in split(L, bay)[1:]:
            q.box(a - 0.008, a + 0.008, y, y + 0.003, z0, z1, M['panel']['dark'])
        n = max(1, round((z1 - z0) / row))
        for i in range(1, n):
            u = z0 + (z1 - z0) * i / n
            q.box(0, L, y, y + 0.003, u - 0.008, u + 0.008, M['panel']['dark'])


def lamp(q: Mesh, M: dict, x: float, z: float) -> None:
    q.box(x - 0.16, x + 0.16, 0, 0.22, z, z + 0.10, M['alu_dark'])
    q.box(x - 0.13, x + 0.13, 0.05, 0.20, z - 0.012, z, M['ceiling_light'])


def back_of_house(
    q: Mesh, M: dict, L: float, z0: float, z1: float, rnd: random.Random, mat: bpy.types.Material, sort: bool = True
) -> None:
    """ground floor towards the apron: roller shutters of the baggage hall, doors, grilles, lamps, guard rails"""
    panels(q, M, L, z0, z1, rnd, mat, 1.5, 1.4)
    q.box(0, L, 0, 0.05, z0, z0 + 0.45, M['cast'])
    if q.lod > 2:
        return
    for a, b in split(L, 6.0):
        if b - a < 3.4:
            continue
        m = (a + b) / 2
        k = rnd.random()
        top = min(z1 - 0.5, z0 + 3.5)
        if k < 0.38 and sort:
            q.box(m - 1.95, m + 1.95, 0, 0.06, z0, top + 0.28, M['panel']['grey'])
            open_ = rnd.random() < 0.3
            s = z0 + (1.9 if open_ else 0)
            if open_:
                q.card(
                    (m + 1.75, 0.064, z0),
                    (m - 1.75, 0.064, z0),
                    (m - 1.75, 0.064, top),
                    (m + 1.75, 0.064, top),
                    M['cont_hole'],
                )
            q.card(
                (m + 1.75, 0.07, s),
                (m - 1.75, 0.07, s),
                (m - 1.75, 0.07, top),
                (m + 1.75, 0.07, top),
                M['shutter'],
                (0, 0, 3.5, top - s),
            )
            if q.lod < 2:
                for e in (-1, 1):
                    q.tube([(m + e * 2.05, 0.35, z0), (m + e * 2.05, 0.35, z0 + 1.0)], 0.07, M['gse']['yellow'], 8)
                q.box(m - 2.1, m + 2.1, 0, 0.32, top + 0.28, top + 0.36, M['steel'])
                lamp(q, M, m, top + 0.62)
        elif k < 0.62:
            q.box(m - 0.6, m + 0.6, 0, 0.05, z0, z0 + 2.25, M['panel']['grey'])
            q.box(
                m - 0.5,
                m + 0.5,
                0.05,
                0.075,
                z0 + 0.03,
                z0 + 2.15,
                M['door_col'][1] if k < 0.5 else M['panel']['silver'],
            )
            q.box(m + 0.36, m + 0.42, 0.075, 0.13, z0 + 1.0, z0 + 1.06, M['steel']) if q.lod == 0 else None
            if q.lod < 2:
                lamp(q, M, m, z0 + 2.55)
                q.box(m - 0.28, m + 0.28, 0.0, 0.03, z0 + 2.8, z0 + 3.0, M['nav_green'])
                q.box(m + 1.1, m + 1.6, 0, 0.24, z0 + 0.9, z0 + 1.7, M['gse']['red'] if k < 0.55 else M['jbox'])
        elif k < 0.85:
            q.box(m - 1.5, m + 1.5, 0, 0.05, z0 + 2.0, top, M['alu_dark'])
            for i in range(10 if q.lod == 0 else 0):
                z = z0 + 2.06 + (top - z0 - 2.1) * i / 10
                q.prism(
                    [(0.05, z + 0.10), (0.05, z + 0.12), (0.10, z + 0.02), (0.10, z)],
                    m - 1.45,
                    m + 1.45,
                    M['ac_dark'],
                    'yz',
                )
        if q.lod == 0 and rnd.random() < 0.5:
            q.tube([(a + 0.25, 0.10, z0), (a + 0.25, 0.10, z1)], 0.055, M['pipe'], 8)


def cladding(
    q: Mesh,
    M: dict,
    L: float,
    z0: float,
    z1: float,
    rnd: random.Random,
    mat: bpy.types.Material,
    plinth: float = 1.1,
    strip: bool = False,
    service: bool = False,
) -> None:
    """profiled sheets on a concrete plinth, with gutter pipes, a strip of windows, doors"""
    q.box(0, L, -0.2, 0, z0, z1, mat)
    q.box(0, L, 0, 0.07, z0, z0 + plinth, M['cast'])
    if q.lod > 2:
        return
    H = z1 - z0
    if strip and H > 4:
        a = z0 + min(H * 0.62, H - 2.2)
        q.box(0.6, L - 0.6, 0, 0.06, a - 0.06, a + 1.36, M['panel']['white'])
        for u, v in split(L - 1.4, 1.5 if q.lod < 2 else 8.0):
            q.card(
                (v + 0.67, 0.065, a),
                (u + 0.73, 0.065, a),
                (u + 0.73, 0.065, a + 1.3),
                (v + 0.67, 0.065, a + 1.3),
                M['shop_glass'],
            )
    if q.lod < 2:
        for a, b in split(L, 12.0):
            q.tube([(a + 0.5, 0.10, z0 + 0.1), (a + 0.5, 0.10, z1)], 0.06, M['pipe'], 8)
            if service and b - a > 5 and rnd.random() < 0.6:
                m = (a + b) / 2 + rnd.uniform(-1, 1)
                q.box(m - 0.58, m + 0.58, 0.0, 0.10, z0, z0 + 2.2, M['panel']['grey'])
                q.box(m - 0.48, m + 0.48, 0.10, 0.12, z0 + 0.03, z0 + 2.1, M['door_col'][rnd.choice((1, 4))])
                lamp(q, M, m, z0 + 2.5)
                if rnd.random() < 0.6:
                    q.box(m + 1.2, m + 1.9, 0.07, 0.35, z0 + 1.2, z0 + 1.9, M['ac'], 0.02)
        if q.lod == 0:
            for a, b in split(L, 6.0)[1:]:
                q.box(a - 0.05, a + 0.05, 0, 0.045, z0 + plinth, z1, mat)


def ribbon(
    q: Mesh,
    M: dict,
    L: float,
    z0: float,
    z1: float,
    rnd: random.Random,
    mat: bpy.types.Material,
    floor: float = 3.6,
    frame: str = 'silver',
    ground: bool = True,
) -> None:
    """offices: bands of windows between bands of panels, sunblinds outside"""
    n = max(1, round((z1 - z0) / floor))
    f = (z1 - z0) / n
    panels(q, M, L, z0, z1, rnd, mat, 1.5, f, 0)
    for i in range(n):
        a, b = z0 + f * i + 0.95, z0 + f * (i + 1) - 0.55
        if L < 1.8:
            continue
        for u, v in split(L - 0.8, 3.0 if q.lod < 3 else 60):
            u, v = u + 0.4, v + 0.4
            k = rnd.randrange(6)
            door = i == 0 and ground and rnd.random() < 0.12
            q.card(
                (v, 0.012, a),
                (u, 0.012, a),
                (u, 0.012, b),
                (v, 0.012, b),
                M['office'][k],
                (0, 0, max(1, round((v - u) / 3)), 1),
            )
            if q.lod < 2:
                q.box(u - 0.04, u + 0.04, 0, 0.07, a, b, M['panel'][frame])
                w = (u + v) / 2
                q.box(w - 0.025, w + 0.025, 0, 0.05, a, b, M['panel'][frame])
                if door:
                    q.box(w - 0.7, w + 0.7, 0, 0.10, z0, z0 + 2.4, M['panel'][frame])
                    q.box(w - 0.6, w + 0.6, 0.10, 0.12, z0 + 0.05, z0 + 2.3, M['shop_glass'])
                    q.box(w - 1.2, w + 1.2, 0, 1.2, z0 + 2.6, z0 + 2.72, M['panel']['white'], 0.01)
                elif rnd.random() < 0.3 and q.lod == 0:
                    q.box(u + 0.06, v - 0.06, 0.07, 0.10, b - rnd.uniform(0.3, 1.2), b, M['blind'][1])
        q.box(0.36, L - 0.36, 0, 0.09, a - 0.07, a, M['panel'][frame])
        q.box(0.36, L - 0.36, 0, 0.07, b, b + 0.06, M['panel'][frame])


def bay_doors(q, M, L, z0, z1, rnd, mat, colour='red', w=4.4, h=4.6):
    """fire station: a row of tall sectional doors"""
    panels(q, M, L, z0, z1, rnd, mat, 1.5, 1.2)
    h = min(h, z1 - z0 - 0.8)
    if q.lod > 2 and L < 12:
        return
    for a, b in split(L, w + 1.0):
        if b - a < w * 0.8:
            continue
        m = (a + b) / 2
        k = min(w, b - a - 0.7) / 2
        q.box(m - k - 0.12, m + k + 0.12, 0, 0.05, z0, z0 + h + 0.12, M['panel']['dark'])
        n = 5
        for i in range(n if q.lod < 2 else 1):
            g = n if q.lod < 2 else 1
            u, v = z0 + h * i / g + 0.01, z0 + h * (i + 1) / g - 0.01
            q.box(m - k, m + k, 0.05, 0.08, u, v, M['gse'][colour], 0.01)
            if i in (2, 3) and q.lod < 2:
                [
                    q.box(
                        m + s * k * 0.5 - k * 0.4,
                        m + s * k * 0.5 + k * 0.4,
                        0.08,
                        0.085,
                        u + 0.15,
                        v - 0.15,
                        M['shop_glass'],
                    )
                    for s in (-1, 1)
                ]


def hangar_front(q, M, L, z0, z1, rnd, mat, open_=0.0):
    """sliding leaves on rails, some pushed aside so that one looks into the hall; returns the gaps [(x0, x1)]. Long fronts have several doors"""
    if L > 95:
        m = round(L / 62)
        w = L / m
        opens = [rnd.choice((0, open_, open_, 0.6)) for _ in range(m)] if open_ else [0] * m
        out = []
        for i in range(m):
            sub = Mesh(q.lod)
            out += [(a + w * i, b + w * i) for a, b in hangar_front(sub, M, w, z0, z1, rnd, mat, opens[i])]
            q.merge(sub, (w * i, 0, 0))
        return out
    hb = min(1.6, (z1 - z0) * 0.18)
    top = z1 - hb
    e = min(1.2, L * 0.06)
    q.box(0, L, -0.25, 0.25, top, z1, mat)
    q.box(0, e, -0.25, 0.2, z0, top, mat)
    q.box(L - e, L, -0.25, 0.2, z0, top, mat)
    n = max(2, round((L - 2 * e) / 7.0))
    w = (L - 2 * e) / n
    g = min(int(round(n * open_)), n - 1)
    at = rnd.choice((0, n - g)) if g else 0
    gap = (e + w * at, e + w * (at + g)) if g else None
    for i in range(n):
        if g and at <= i < at + g:
            continue
        y = -0.08 if i % 2 else 0.10
        a, b = e + w * i - 0.06, e + w * (i + 1) + 0.06
        q.box(a, b, y - 0.08, y + 0.05, z0 + 0.05, top - 0.02, M['ribbed']['white'])
        if q.lod < 3:
            q.box(a + 0.4, b - 0.4, y + 0.05, y + 0.06, z0 + (top - z0) * 0.58, z0 + (top - z0) * 0.74, M['shop_glass'])
            q.box(a, a + 0.12, y + 0.05, y + 0.09, z0 + 0.05, top - 0.02, M['panel']['silver'])
            q.box(b - 0.12, b, y + 0.05, y + 0.09, z0 + 0.05, top - 0.02, M['panel']['silver'])
            if i == n // 2:
                q.box((a + b) / 2 - 0.5, (a + b) / 2 + 0.5, y + 0.05, y + 0.08, z0 + 0.1, z0 + 2.2, M['gse']['blue'])
    if g and q.lod > 1:
        q.box(gap[0], gap[1], -1.5, -1.4, z0, top, M['panel']['dark'])  # from afar only the dark of the hall
    if g:  # the leaves pushed aside, one behind the other
        s = e + w * (at + g) if at == 0 else e + w * (at - 1)
        for i in range(min(g, 3)):
            q.box(s, s + w, -0.40 - i * 0.2, -0.30 - i * 0.2, z0 + 0.05, top - 0.02, M['ribbed']['white'])
    q.box(0, L, 0.25, 0.55, top - 0.06, top + 0.04, M['steel'])
    for y in (-0.08, 0.10):
        q.box(e, L - e, y - 0.03, y + 0.03, z0, z0 + 0.02, M['steel'])
    if q.lod < 2:
        for i in range(max(1, round(L / 12))):
            x = L * (i + 0.5) / max(1, round(L / 12))
            q.box(x - 0.3, x + 0.3, 0.25, 0.85, top + 0.5, top + 0.7, M['alu_dark'])
            q.box(x - 0.25, x + 0.25, 0.45, 0.8, top + 0.485, top + 0.5, M['ceiling_light'])
    return [gap] if gap else []


# ------------------------------------------------------------ inside
@kit
def seats(mk: Mesh, M: dict, n: int = 5, both: float = 1, c: float = 0) -> None:
    """row of joined seats in a hall, along X, looking to +Y (and to -Y behind)"""
    S, A = M['panel']['dark'] if c else M['gse']['blue'], M['alu_light']
    w = 0.58 * n
    for x in (-w / 2 + 0.3, w / 2 - 0.3):
        mk.box(x - 0.03, x + 0.03, -0.05, 0.05, 0, 0.40, A)
        mk.box(x - 0.03, x + 0.03, -0.45 if both else -0.15, 0.45, 0, 0.03, A)
    mk.box(-w / 2, w / 2, -0.04, 0.04, 0.36, 0.41, A)
    for s in (1, -1) if both else (1,):
        for i in range(n):
            x = -w / 2 + 0.58 * (i + 0.5)
            mk.box(x - 0.24, x + 0.24, s * 0.06, s * 0.54, 0.41, 0.47, S, 0.02)
            mk.prism(
                [
                    (s * 0.04, 0.50),
                    (s * 0.10, 0.50),
                    (s * 0.02, 0.92),
                    (-s * 0.04 * (0 if both else 1) + s * 0.005, 0.92),
                ],
                x - 0.24,
                x + 0.24,
                S,
                'yz',
            )


@kit
def gate_desk(mk: Mesh, M: dict, s: str = 'A 12', c: int = 0) -> None:
    """counter and board of a gate, looking to +Y"""
    W, D = M['panel']['white'], M['panel']['dark']
    mk.box(-1.1, 1.1, -0.35, 0.25, 0, 1.08, W, 0.02)
    mk.box(-1.2, 1.2, -0.40, 0.32, 1.08, 1.13, D, 0.01)
    mk.box(-1.1, 1.1, 0.25, 0.262, 0.2, 0.9, M['aero_' + ('teal', 'orange', 'navy', 'wine')[c % 4]])
    for x in (-1.6, 1.6):
        mk.box(x - 0.04, x + 0.04, -1.3, -1.22, 0, 3.4, D)
    mk.box(-1.7, 1.7, -1.32, -1.18, 2.3, 3.4, D, 0.02)
    mk.card((-0.05, -1.17, 2.4), (-1.6, -1.17, 2.4), (-1.6, -1.17, 3.3), (-0.05, -1.17, 3.3), M['fids'][c % 2])
    mk.box(0.05, 1.6, -1.18, -1.165, 2.4, 3.3, M['way_yellow'])
    if mk.lod == 0:
        t = Mesh(0)
        t.text(s, 0.55, D, 0, 0, 0, 0.006, 1.3)
        mk.merge(t, (0.82, -1.165, 2.85))
        mk.box(-0.7, -0.3, -0.2, -0.15, 1.13, 1.45, D)
        mk.box(0.3, 0.7, -0.2, -0.15, 1.13, 1.45, D)


@kit
def checkin(mk: Mesh, M: dict, n: int = 6, c: int = 0) -> None:
    """row of check-in desks along X with the belt behind them, screens above, looking to +Y"""
    w = n * 1.9
    W, D = M['panel']['white'], M['panel']['dark']
    mk.box(-w / 2, w / 2, -1.5, -0.9, 0, 0.55, M['alu_dark'], 0.01)
    mk.box(-w / 2, w / 2, -1.45, -0.95, 0.55, 0.57, M['rubber'])
    mk.box(-w / 2, w / 2, -1.75, -1.62, 0, 3.1, W)
    mk.box(-w / 2, w / 2, -1.76, -0.4, 3.0, 3.75, D, 0.02)
    for i in range(n):
        x = -w / 2 + 1.9 * (i + 0.5)
        mk.box(x - 0.85, x + 0.05, -0.35, 0.30, 0, 1.08, W, 0.02)
        mk.box(x - 0.88, x + 0.08, -0.38, 0.36, 1.08, 1.12, D)
        mk.box(x - 0.80, x, 0.30, 0.31, 0.15, 0.95, M['aero_' + ('teal', 'orange', 'navy', 'wine')[(c + i // 3) % 4]])
        mk.box(x + 0.15, x + 0.8, -0.9, 0.25, 0.12, 0.32, M['rubber'], 0.01)
        mk.card(
            (x + 0.80, -0.39, 3.06),
            (x - 0.80, -0.39, 3.06),
            (x - 0.80, -0.39, 3.68),
            (x + 0.80, -0.39, 3.68),
            M['fids'][i % 2],
        )
    if mk.lod == 0:
        for i in range(n + 1):
            x = -w / 2 + w * i / n
            [mk.tube([(x, y, 0), (x, y, 0.95)], 0.025, D, 6) for y in (1.4, 2.8)]
            mk.box(x - 0.01, x + 0.01, 1.4, 2.8, 0.86, 0.91, M['aero_teal'])


@kit
def shop(mk, M, w=7.0, d=5.0, c=0):
    """shop or café in a hall: a box open to all sides, with its name band"""
    A = M['aero_' + ('wine', 'teal', 'orange', 'navy')[c % 4]]
    mk.box(-w / 2, w / 2, -d / 2, d / 2, 3.0, 3.6, A if c % 2 else M['panel']['white'], 0.02)
    mk.box(-w / 2 + 0.1, w / 2 - 0.1, -d / 2 + 0.1, d / 2 - 0.1, 0, 0.04, M['deck'])
    for s in (-1, 1):
        for e in (-1, 1):
            mk.box(
                s * (w / 2 - 0.1) - 0.1,
                s * (w / 2 - 0.1) + 0.1,
                e * (d / 2 - 0.1) - 0.1,
                e * (d / 2 - 0.1) + 0.1,
                0,
                3.0,
                M['panel']['dark'],
            )
        n = max(1, round(w / 3.2))
        for i in range(n):
            a, b = -w / 2 + 0.3 + (w - 0.6) * i / n, -w / 2 + 0.3 + (w - 0.6) * (i + 1) / n
            y = s * (d / 2 - 0.45)
            p = [(b - 0.1, y, 0.1), (a + 0.1, y, 0.1), (a + 0.1, y, 2.9), (b - 0.1, y, 2.9)]
            mk.card(*(p if s > 0 else [p[1], p[0], p[3], p[2]]), M['display'][(c + i + (s > 0) * 2) % 6])
        x = s * (w / 2 - 0.4)
        p = [(x, -d / 2 + 0.5, 0.1), (x, d / 2 - 0.5, 0.1), (x, d / 2 - 0.5, 2.9), (x, -d / 2 + 0.5, 2.9)]
        mk.card(*(p if s > 0 else [p[1], p[0], p[3], p[2]]), M['display'][(c + 4 + (s > 0)) % 6])
        if mk.lod == 0:
            t = Mesh(0)
            t.text(
                ('CAFÉ', 'PRENSA', 'DUTY FREE', 'TAPAS', 'REGALOS', 'FARMACIA')[c % 6],
                0.42,
                M['way_white'] if c % 2 else A,
                0,
                0,
                0,
                0.02,
                w - 1,
            )
            mk.merge(t, (0, s * d / 2, 3.3), 0 if s > 0 else math.pi)


@kit
def hang_sign(mk: Any, M: Any, k: Any = 0) -> None:
    """yellow direction board hung from the ceiling, both faces; its middle at the origin"""
    mk.box(-1.6, 1.6, -0.06, 0.06, -0.30, 0.30, M['plastic_dark'], 0.01)
    for s in (1, -1):
        p = [(1.58, s * 0.065, -0.28), (-1.58, s * 0.065, -0.28), (-1.58, s * 0.065, 0.28), (1.58, s * 0.065, 0.28)]
        mk.card(*(p if s > 0 else [p[1], p[0], p[3], p[2]]), M['way'][(k + (s < 0) * 3) % 8])
    for x in (-1.3, 1.3):
        mk.tube([(x, 0, 0.3), (x, 0, 1.6)], 0.012, M['steel'], 4)


@kit
def screens(mk: Any, M: Any, c: Any = 0) -> None:
    """stand with departure screens"""
    D = M['panel']['dark']
    mk.box(-1.7, 1.7, -0.18, 0.18, 0, 0.10, D)
    mk.box(-1.7, 1.7, -0.10, 0.10, 0.10, 2.7, D, 0.01)
    for s in (1, -1):
        for i in (0, 1):
            a, b = -1.6 + i * 1.62, -0.04 + i * 1.62
            p = [(b, s * 0.105, 1.1), (a, s * 0.105, 1.1), (a, s * 0.105, 2.6), (b, s * 0.105, 2.6)]
            mk.card(*(p if s > 0 else [p[1], p[0], p[3], p[2]]), M['fids'][(i + c) % 2])


def furnish(
    mk: Mesh,
    M: dict,
    room: Polygon,
    z: float,
    h: float,
    axis: float,
    rnd: random.Random,
    kind: str,
    s: Roof | None = None,
) -> None:
    """halls between floor z and ceiling z + h: things on a grid along the axis, well apart, all inside `room`"""
    ux, uy = math.cos(axis), math.sin(axis)

    def at(a, b):
        return (a * ux - b * uy, a * uy + b * ux)

    R = shapely.affinity.rotate(room, -math.degrees(axis), origin=(0, 0))
    inn = R.buffer(-1.3)
    taken = []
    if inn.is_empty:
        return
    x0, y0, x1, y1 = R.bounds
    P = 9.0
    for i in range(int((x1 - x0) / P) + 1):  # columns
        for j in range(int((y1 - y0) / P) + 1):
            a, b = x0 + P * (i + 0.5), y0 + P * (j + 0.5)
            if inn.contains(Point(a, b)):
                X, Y = at(a, b)
                mk.lathe([(0.32, z), (0.32, z + h)], X, Y, M['panel']['white'], 16)
                taken.append(Point(a, b).buffer(0.5))
                (mk.lathe([(0.36, z), (0.36, z + 0.25)], X, Y, M['panel']['dark'], 16) if mk.lod == 0 else None)

    def out(f, *k, **q):
        return (lambda t: (KITS[f] if f in KITS else people_kits.KITS[f])(t, M, *k, **q) or t)(Mesh(mk.lod))

    def put(f, a, b, w, d, yaw=0.0, dz=0.0, **q):
        c, e = abs(math.cos(yaw)), abs(math.sin(yaw))
        g = box(a - (w * c + d * e) / 2, b - (w * e + d * c) / 2, a + (w * c + d * e) / 2, b + (w * e + d * c) / 2)
        if not inn.contains(g) or any(g.intersects(t) for t in taken):
            return False
        taken.append(g)
        X, Y = at(a, b)
        t = Mesh(mk.lod if g.distance(R.exterior) < 7 and f != 'person' else mk.lod + 1)
        (KITS[f] if f in KITS else people_kits.KITS[f])(t, M, **q)
        mk.merge(t, (X, Y, z + dz), axis + yaw)
        return True  # (what stands deep inside is seen from farther away)

    Lx, Ly = x1 - x0, y1 - y0
    n = 0
    if kind == 'gates':
        for a in range(int(Lx / 21) + 1):
            put('shop', x0 + 10.5 + a * 21, (y0 + y1) / 2 + rnd.uniform(-2, 2), 7.4, 5.4, c=rnd.randrange(12))
        for a in range(int(Lx / 14) + 1):
            for b, yaw in ((y0 + 3.6, math.pi), (y1 - 3.6, 0.0)):
                put(
                    'gate_desk',
                    x0 + 5 + a * 14,
                    b,
                    3.8,
                    3.4,
                    yaw,
                    s=f'{rnd.choice("ABC")} {rnd.randrange(1, 40)}',
                    c=rnd.randrange(4),
                )
                n += 1
    else:
        for a in range(int(Lx / 17) + 1):
            for b in range(int(Ly / 12) + 1):
                put(
                    'checkin' if (a + b) % 3 else 'shop',
                    x0 + 8 + a * 17,
                    y0 + 5 + b * 12,
                    11.8 if (a + b) % 3 else 7.4,
                    5.6,
                    0.0 if b % 2 else math.pi,
                    **({'n': 6, 'c': rnd.randrange(4)} if (a + b) % 3 else {'c': rnd.randrange(12)}),
                )
    for a in range(int(Lx / 4.4) + 1):
        for b in range(int(Ly / 2.9) + 1):
            if rnd.random() < (0.72 if kind == 'gates' else 0.22):
                put('seats', x0 + 2.4 + a * 4.4, y0 + 1.9 + b * 2.9, 3.2, 1.4, 0.0, n=5, c=int(kind != 'gates'))
    for _ in range(max(1, int(Lx * Ly / 220))):
        put(
            'screens',
            rnd.uniform(x0, x1),
            rnd.uniform(y0, y1),
            3.6,
            0.8,
            rnd.choice((0, math.pi / 2)),
            c=rnd.randrange(2),
        )
    for _ in range(max(2, int(R.area / (55 if mk.lod == 0 else 130)))):
        put(
            'person', rnd.uniform(x0, x1), rnd.uniform(y0, y1), 0.7, 0.7, 0.0, v=rnd.choice(PEOPLE), c=rnd.randrange(8)
        ) if mk.lod < 2 else None
    for a in range(int(Lx / 15) + 1):
        for b in range(int(Ly / 13) + 1):
            p = (x0 + 7 + a * 15, y0 + 6 + b * 13)
            if (
                inn.contains(Point(p).buffer(1.8))
                and h > 4.2
                and not any(Point(p).buffer(1.8).intersects(t) for t in taken if t.area > 25)
            ):
                X, Y = at(*p)
                mk.merge(
                    out('hang_sign', k=rnd.randrange(8)),
                    (X, Y, z + 4.0 if h > 5.4 else z + h - 0.4),
                    axis + rnd.choice((0, math.pi / 2)),
                )
    q = 4.5  # lights in lines below the ceiling
    for b in range(int(Ly / q) + 1):
        for a in range(int(Lx / 6) + 1):
            g = box(x0 + a * 6 + 0.5, y0 + q * (b + 0.5) - 0.1, x0 + a * 6 + 5.5, y0 + q * (b + 0.5) + 0.1)
            if R.contains(g):
                t = Mesh(mk.lod)
                t.box(-2.5, 2.5, -0.09, 0.09, 0, 0.06, M['ceiling_light'])
                X, Y = at(x0 + a * 6 + 3, y0 + q * (b + 0.5))
                e = (s.z(X, Y) - s.eave) if s else 0
                mk.merge(t, (X, Y, z + h - 0.12 + max(e, 0)), axis)


PEOPLE = ['man_walk']


def on_roof(mk, M, p, z, rnd, axis, skylights=True, dense=1.0):
    """plant, ducts and skylights on a flat roof inside polygon p"""
    if mk.lod > 2:
        return
    R = shapely.affinity.rotate(p, -math.degrees(axis), origin=(0, 0))
    inn = R.buffer(-1.8)
    taken = []
    ux, uy = math.cos(axis), math.sin(axis)

    def at(a, b):
        return (a * ux - b * uy, a * uy + b * ux)

    if inn.is_empty:
        return
    x0, y0, x1, y1 = R.bounds

    def put(a, b, w, d, f):
        g = box(a - w / 2, b - d / 2, a + w / 2, b + d / 2)
        if inn.contains(g) and not any(g.distance(t) < 0.5 for t in taken):
            taken.append(g)
            t = Mesh(mk.lod)
            f(t)
            X, Y = at(a, b)
            mk.merge(t, (X, Y, z), axis)

    def sky(t):
        t.box(-1.6, 1.6, -4, 4, 0, 0.45, M['panel']['white'])
        t.prism([(-1.55, 0.45), (1.55, 0.45), (0, 1.15)], -3.95, 3.95, M['shop_glass'])
        for i in range(9 if t.lod == 0 else 0):
            y = -3.95 + i * 0.98
            t.prism(
                [(-1.6, 0.45), (-1.55, 0.5), (0, 1.2), (1.55, 0.5), (1.6, 0.45), (0, 1.13)],
                y - 0.03,
                y + 0.03,
                M['panel']['silver'],
            )

    def ahu(t):
        w = 2.6
        t.box(-w, w, -1.1, 1.1, 0.35, 2.3, M['ac'], 0.03)
        [t.box(x - 0.08, x + 0.08, -1.0, 1.0, 0, 0.35, M['steel']) for x in (-2, 0, 2)]
        t.box(-w - 0.02, -w + 0.02, -0.8, 0.8, 0.7, 2.0, M['ac_dark'])
        for x in (-1.3, 0.2):
            t.box(x, x + 1.1, 1.1, 1.13, 0.55, 2.1, M['panel']['silver'])
        t.box(w, w + 1.6, -0.4, 0.4, 0.6, 1.4, M['pipe'])
        t.box(w + 0.8, w + 1.6, -0.4, 0.4, 0, 0.6, M['pipe'])

    if skylights:
        for i in range(int((x1 - x0) / 13) + 1):
            put(x0 + 7 + i * 13, (y0 + y1) / 2, 3.3, 8.2, sky)
    for _ in range(int(R.area / 190 * dense) + 1):
        put(rnd.uniform(x0, x1), rnd.uniform(y0, y1), 7.4, 2.6, ahu)
    for _ in range(int(R.area / 260 * dense) + 1):
        put(rnd.uniform(x0, x1), rnd.uniform(y0, y1), 3.6, 2.6, lambda t: world_kits.KITS['hvac'](t, M))
    for _ in range(int(R.area / 160 * dense)):
        put(
            rnd.uniform(x0, x1),
            rnd.uniform(y0, y1),
            0.7,
            0.7,
            lambda t: t.lathe([(0.16, 0), (0.16, 0.7), (0.26, 0.72), (0.26, 0.95), (0.05, 1.05)], 0, 0, M['steel'], 10),
        )


# ------------------------------------------------------------ whole buildings
def inside(p, r):
    """lines and columns of a ring's walls -> the room between them"""
    return p.buffer(-r, join_style=2)


def house(spec: dict, M: dict, lod: int) -> Mesh:
    """spec: kind, poly (counter-clockwise ring), holes, h, sides (one per edge: air, land, plain, door, cut), seed, look, whole (how the roof lies: o, d,
    span), over (polygon of the roof with its overhang), axis"""
    rnd = random.Random(spec['seed'])
    mk = Mesh(lod)
    k = spec['kind']
    f = globals().get('_' + k, _shed)
    p = Polygon(spec['poly'], spec.get('holes') or [])
    f(mk, M, spec, p, rnd)
    return mk


def walls(mk: Mesh, spec: dict, fn: Callable) -> None:
    """fn(q, L, side, i, p0, p1) for every wall that is not a cut, in its own frame"""
    for ring, sides in [(spec['poly'], spec['sides'])] + [(h, ['plain'] * len(h)) for h in spec.get('holes') or []]:
        n = len(ring)
        for i in range(n):
            a, b = ring[i], ring[(i + 1) % n]
            L = math.dist(a, b)
            if sides[i] == 'cut' or L < 0.05:
                continue
            q = Mesh(mk.lod)
            fn(q, L, sides[i], i, a, b)
            q.v = [
                (0.004 if -1e-6 < x < 1e-6 else L - 0.004 if -1e-6 < x - L < 1e-6 else x, y, z) for x, y, z in q.v
            ]  # the end of a wall never lies in the face of the next one
            mk.merge(q, (b[0], b[1], 0), math.atan2(a[1] - b[1], a[0] - b[0]))


def above(mk: Mesh, spec: dict, roof: Roof, z: float, mat: bpy.types.Material, n: int, low: float = 0.0) -> None:
    """closes the walls between height z and the underside of a bent roof"""
    for ring, sides in [(spec['poly'], spec['sides'])] + [(h, ['plain'] * len(h)) for h in spec.get('holes') or []]:
        for i in range(len(ring)):
            a, b = ring[i], ring[(i + 1) % len(ring)]
            if sides[i] == 'cut' or math.dist(a, b) < 0.05:
                continue
            c = roof.line(a, b, n)
            top = [roof.z(*p) - low for p in c]
            if max(top) - z < 0.02:
                continue
            for p, r, u, v in zip(c, c[1:], top, top[1:]):
                f = [(p[0], p[1], z), (r[0], r[1], z), (r[0], r[1], max(v, z)), (p[0], p[1], max(u, z))]
                mk.add(f, [(0, 1, 2, 3)], mat, closed=False)
                if mk.lod < 2:  # and its inner face, a little behind
                    L = math.dist(p, r) or 1
                    nx, ny = -(r[1] - p[1]) / L * 0.12, (r[0] - p[0]) / L * 0.12
                    mk.add([(x + nx, y + ny, h) for x, y, h in f], [(3, 2, 1, 0)], mat, closed=False)


def roof_of(spec: dict, eave: float, rise: float, style: str) -> Roof:
    w = spec['whole']
    return Roof(style, w['d'], w['o'], w['span'], eave, rise, w.get('waves', 1))


def _terminal(mk, M, spec, p, rnd):
    """passenger building: glass towards the city, the working floor with its doors below the gates, a wide roof"""
    look = spec.get('look', {})
    h = spec['h']
    style = look.get('roof', 'wave')
    base = M['panel'][look.get('base', 'white')]
    rise = 0 if style == 'flat' else min(h * 0.22, 4.0) if style != 'shed' else min(h * 0.15, 2.5)
    th = 0.55
    eave = h - rise
    f1 = spec['f1'] if h > 7.6 else 0
    roof = roof_of(spec, eave, rise, style)
    n = 24 * (spec['whole'].get('waves', 1) if style == 'wave' else 1) // (1 if mk.lod < 2 else 2)
    frame = look.get('frame', 'silver')
    zt = eave - th
    over = Polygon(spec['over'], spec.get('over_holes') or []) if spec.get('over') else p

    def wall(q, L, side, i, a, b):
        """one side of it, a to b on the outline"""
        if f1:
            if side == 'air':
                back_of_house(q, M, L, 0, f1 - 0.5, rnd, M['panel'][look.get('air', 'silver')])
                q.box(0, L, -0.2, 0.12, f1 - 0.5, f1 + 0.25, base)
            elif side == 'land':
                curtain(q, M, L, 0, f1 - 0.5, rnd, frame, 0, 3.0, f1)
                q.box(0, L, -0.2, 0.10, f1 - 0.5, f1 + 0.25, base)
                if q.lod < 3:
                    [doors(q, M, (u + v) / 2, 3.0, 0, 2.7, rnd.random() < 0.5) for u, v in split(L, 16) if v - u > 7]
            else:
                ribbon(q, M, L, 0, f1 + 0.25, rnd, base, f1 + 0.25, frame) if side == 'plain' and L > 6 else panels(
                    q, M, L, 0, f1 + 0.25, rnd, base
                )
            curtain(q, M, L, f1 + 0.25, zt, rnd, frame, 0.35 if side != 'plain' else 0)
        else:
            q.box(0, L, -0.2, 0.05, 0, 0.3, M['cast'])
            curtain(q, M, L, 0.3 if side == 'plain' else 0.06, zt, rnd, frame, 0.25)
            if q.lod < 3 and side != 'plain':
                [doors(q, M, (u + v) / 2, 2.6, 0, 2.5, rnd.random() < 0.5) for u, v in split(L, 20) if v - u > 8]
        q.box(0, L, -0.24, 0.04, zt - 0.30, zt, M['panel'][frame])
        if (spec.get('name') or [-1])[0] == i and mk.lod < 3:  # on a rail in front of the upper glass
            f = 0.35 + 0.28
            t = Mesh(min(mk.lod, 1))
            t.text(spec['name'][1], 2.0, M['way_white'], L / 2, f, zt - 1.75, 0.12 if mk.lod == 0 else 0, L - 4)
            q.merge(t)
            w = [v[0] for v in t.v]
            if w:
                q.box(min(w) - 0.2, max(w) + 0.2, f - 0.16, f - 0.08, zt - 2.72, zt - 2.62, M['panel'][frame])
                [
                    q.box(x - 0.04, x + 0.04, -0.1, f - 0.08, zt - 2.72, zt - 2.62, M['panel'][frame])
                    for x in (min(w), (min(w) + max(w)) / 2, max(w))
                ]

    walls(mk, spec, wall)
    above(mk, spec, roof, zt, M['shop_glass'] if style in ('wave', 'arch') else base, n, th)
    top = M['roof_white'] if style == 'flat' else M['roof_ribbed']
    roof.cover(
        mk, over, th, top, M['panel']['white'], M['soffit_slat'] if look.get('soffit') else M['panel']['white'], n
    )
    if style == 'flat':
        for q in polys(over):
            q = shapely.geometry.polygon.orient(q)
            [
                slab(mk, g, eave, eave + 0.45, M['panel']['white'], M['panel']['white'])
                for g in polys(q.difference(q.buffer(-0.4, join_style=2)))
            ]
        on_roof(mk, M, p, eave, rnd, spec['axis'])
    elif mk.lod < 3 and style != 'shed':  # rooflights along the crests
        a = spec['axis']
        w = roof.waves if style == 'wave' else 1
        inn = shapely.prepared.prep(p.buffer(-1.5))
        s = [x * math.cos(a) + y * math.sin(a) for x, y in p.exterior.coords]
        d = roof.d
        first = math.floor(min(s) / 11)
        for k in range(w):
            c = (k + 0.5) / w * roof.span
            for i in range(first, math.ceil(max(s) / 11) + 1):
                x, y = roof.o[0] + d[0] * c, roof.o[1] + d[1] * c
                r = x * math.cos(a) + y * math.sin(a)
                u = i * 11 + 5.5 - r
                x, y = x + math.cos(a) * u, y + math.sin(a) * u
                if not inn.contains(Point(x, y).buffer(4.2)):
                    continue
                q = Mesh(mk.lod)
                q.box(-4, 4, -1.3, 1.3, -0.4, 0.22, M['panel']['white'])
                q.prism([(-1.25, 0.22), (1.25, 0.22), (0, 0.62)], -3.95, 3.95, M['shop_glass'], 'yz')
                for j in range(9 if mk.lod == 0 else 0):
                    e = -3.95 + j * 0.985
                    q.prism(
                        [(-1.28, 0.22), (-1.22, 0.27), (0, 0.67), (1.22, 0.27), (1.28, 0.22), (0, 0.62)],
                        e - 0.025,
                        e + 0.025,
                        M['panel']['silver'],
                        'yz',
                    )
                mk.merge(q, (x, y, roof.z(x, y)), a)
    if mk.lod > 1:
        return
    room = inside(p, 0.35) if 'cut' not in spec['sides'] else p.buffer(-0.02)
    sheet(mk, p.buffer(-0.15, join_style=2), 0.02, M['hall_floor'])
    if f1:
        slab(mk, p.buffer(-0.18, join_style=2), f1 - 0.45, f1, M['hall_floor'], M['panel']['white'])
        furnish(mk, M, room, f1, zt - f1, spec['axis'], rnd, 'gates', roof)
        furnish(mk, M, room, 0.02, f1 - 0.5, spec['axis'], rnd, 'checkin')
    else:
        furnish(mk, M, room, 0.02, zt, spec['axis'], rnd, spec.get('room', 'gates'), roof)


def _hangar(mk: Mesh, M: dict, spec: dict, p: Polygon, rnd: random.Random) -> None:
    """a wide hall with sliding doors towards the apron"""
    look = spec.get('look', {})
    h = spec['h']
    mat = M['ribbed'][look.get('clad', 'white')]
    style = look.get('roof', 'arch')
    rise = 0 if style == 'flat' else h * 0.22
    eave = h - rise
    roof = roof_of(spec, eave, rise, style)
    n = 16 if mk.lod < 2 else 8
    gaps = []

    def wall(q, L, side, i, a, b):
        if side == 'door':
            g = hangar_front(q, M, L, 0, eave - 0.1, rnd, mat, look.get('open', 0))
            gaps.extend((a, b, u, v) for u, v in g)
        else:
            cladding(q, M, L, 0, eave, rnd, mat, 1.1, side != 'cut' and L > 14, True)

    walls(mk, spec, wall)
    above(mk, spec, roof, eave - 0.1, mat, n)
    roof.cover(
        mk,
        p.buffer(0.35, join_style=2),
        0.25,
        M['roof_ribbed'] if style != 'flat' else M['roof_white'],
        M['panel'][look.get('trim', 'blue')],
        M['ribbed']['white'],
        n,
    )
    if style == 'flat':
        on_roof(mk, M, p, eave, rnd, spec['axis'], True, 0.3)
    if mk.lod > 1:
        return
    sheet(mk, p.buffer(-0.02), 0.03, M['shed_floor'])
    if any(gaps):  # trusses, lamps, benches
        R = shapely.affinity.rotate(p, -math.degrees(spec['axis']), origin=(0, 0))
        x0, y0, x1, y1 = R.bounds
        ux, uy = math.cos(spec['axis']), math.sin(spec['axis'])

        def at(a, b):
            return (a * ux - b * uy, a * uy + b * ux)

        S = M['panel']['white']
        for i in range(1, max(2, round((x1 - x0) / 6))):
            a = x0 + (x1 - x0) * i / max(2, round((x1 - x0) / 6))
            c = LineString([(a, y0 + 0.5), (a, y1 - 0.5)]).intersection(R.buffer(-0.4))
            if c.is_empty or c.geom_type != 'LineString':
                continue
            b0, b1 = c.bounds[1], c.bounds[3]
            m = max(4, round((b1 - b0) / 3))
            lo = eave - 1.3
            for j in range(m):
                u, v = b0 + (b1 - b0) * j / m, b0 + (b1 - b0) * (j + 1) / m
                P, Q = at(a, u), at(a, v)
                zu, zv = eave - 0.3, eave - 0.3
                mk.tube([(*P, lo), (*Q, lo)], 0.06, S, 5)
                mk.tube([(*P, zu), (*Q, zv)], 0.06, S, 5)
                mk.tube([(*P, lo), (*Q, zv)] if j % 2 else [(*P, zu), (*Q, lo)], 0.04, S, 4)
            for b in (b0 + (b1 - b0) * 0.25, b0 + (b1 - b0) * 0.75):
                X, Y = at(a, b)
                mk.lathe([(0.30, lo - 0.35), (0.10, lo - 0.05), (0.05, lo)], X, Y, M['alu_dark'], 12)
                mk.lathe([(0.27, lo - 0.36), (0.27, lo - 0.345)], X, Y, M['ceiling_light'], 12)
        sheet(mk, p.buffer(-0.02), eave - 0.12, M['ribbed']['white'], False)
        _in_hangar(mk, M, spec, p, gaps, eave - 0.1 - min(1.6, eave * 0.18), rnd)


def _in_hangar(
    mk: Mesh,
    M: dict,
    spec: dict,
    p: Polygon,
    gaps: list[tuple[list, list, float, float]],
    clear: float,
    rnd: random.Random,
) -> None:
    """behind each open door an aircraft in for maintenance (none where the airport is empty), and what is used on it; every piece inside and apart"""
    from aircraft_kits import KITS as AIR, SIZE

    def put(k, x, y, yaw, **a):
        t = Mesh(mk.lod)
        (AIR.get(k) or AK.KITS[k])(t, M, **a)
        mk.merge(t, (x, y, 0.035), yaw)

    room = p.buffer(-1.2)
    used = []

    def fits(g):
        return room.contains(g) and all(g.distance(u) > 0.6 for u in used)

    for a, b, u, v in gaps:
        L = math.dist(a, b)
        ux, uy = (a[0] - b[0]) / L, (a[1] - b[1]) / L
        nx, ny = -uy, ux
        yaw = math.atan2(uy, ux)

        def at(x, y):
            return (b[0] + ux * x + nx * y, b[1] + uy * x + ny * y)

        def rect(x0, x1, y0, y1):
            return Polygon([at(x0, y0), at(x1, y0), at(x1, y1), at(x0, y1)])

        c = (u + v) / 2
        if spec.get('look', {}).get('aircraft', 1):
            for k, high in (('airliner', 12.4), ('turboprop', 8.6), ('bizjet', 6.3), ('light_plane', 3.0)):
                W, D, N = SIZE[k]
                y = -(N + rnd.uniform(3.5, 6))
                if clear < high or (v - u < W * 0.5 and k != 'light_plane') or (k == 'light_plane' and v - u < 9):
                    continue
                best = next(
                    (
                        x
                        for x in (c, c - 4, c + 4, c - 9, c + 9, c - 15, c + 15)
                        if fits(rect(x - W / 2, x + W / 2, y + N - D, y + N))
                    ),
                    None,
                )
                if best is None:
                    continue
                X, Y = at(best, y)
                put(k, X, Y, yaw, c=rnd.randrange({'airliner': 4, 'turboprop': 2, 'bizjet': 2, 'light_plane': 4}[k]))
                used.append(rect(best - W / 2, best + W / 2, y + N - D, y + N))
                break
        for _i in range(rnd.randint(4, 8)):  # along the sides and in the depth
            k = rnd.choice(
                (
                    'gpu',
                    'stair_truck',
                    'service_truck',
                    'extinguisher',
                    'cone',
                    'bag_tug',
                    'extinguisher',
                    'air_start',
                    'belt_loader',
                )
            )
            W, D = AK.SIZE[k]
            W += 0.5
            D += 0.5
            for _ in range(12):
                x, y, t = rnd.uniform(u - 14, v + 14), -rnd.uniform(3, 48), rnd.choice((0, math.pi / 2))
                w, d = (W, D) if t == 0 else (D, W)
                g = rect(x - w / 2, x + w / 2, y - d / 2, y + d / 2)
                if fits(g):
                    used.append(g)
                    X, Y = at(x, y)
                    put(k, X, Y, yaw + t)
                    break


def _cargo(mk, M, spec, p, rnd):
    """freight hall with docks for lorries"""
    look = spec.get('look', {})
    h = spec['h']
    mat = M['ribbed'][look.get('clad', 'silver')]
    trim = M['panel'][look.get('trim', 'blue')]
    e = h

    def wall(q, L, side, i, a, b):
        """sheet metal with a coloured band; towards the roads a dock every few metres"""
        cladding(q, M, L, 0, e, rnd, mat, 1.0, False, side == 'plain')
        q.box(0, L, 0, 0.03, e - 1.1, e - 0.5, trim)
        if side in ('land', 'air', 'door') and L > 8 and q.lod < 3:
            for u, v in split(L, 5.2):
                m = (u + v) / 2
                if v - u < 4:
                    continue
                if side == 'land':
                    if rnd.random() < 0.85:
                        d = Mesh(q.lod)
                        world_kits.KITS['dock'](d, M, 2.6, min(2.8, h - 2.5), 1, int(rnd.random() < 0.25))
                        q.merge(d, (m, 0.07, 0))
                elif rnd.random() < 0.7:
                    t = min(4.2, h - 1.8)
                    q.box(m - 2.1, m + 2.1, 0, 0.09, 0, t + 0.3, M['panel']['grey'])
                    q.card(
                        (m + 1.9, 0.1, 0),
                        (m - 1.9, 0.1, 0),
                        (m - 1.9, 0.1, t),
                        (m + 1.9, 0.1, t),
                        M['shutter'],
                        (0, 0, 3.8, t),
                    )
            if h > 6:
                q.prism(
                    [
                        (0.0, min(5.3, h - 1.3)),
                        (2.6, min(5.3, h - 1.3) - 0.25),
                        (2.6, min(5.3, h - 1.3) - 0.10),
                        (0, min(5.3, h - 1.3) + 0.2),
                    ],
                    0.3,
                    L - 0.3,
                    M['panel']['white'],
                    'yz',
                )

    walls(mk, spec, wall)
    _flat_top(mk, M, spec, p, h, rnd, M['panel']['white'], True, 0.7)


def _flat_top(mk, M, spec, p, h, rnd, edge, sky=False, dense=1.0, top=None):
    """gravel or membrane between low parapets"""
    sheet(mk, p, h - 0.5, top or M['roof_white'])
    for g in polys(p.buffer(0.05, join_style=2).difference(p.buffer(-0.3, join_style=2))):
        slab(mk, g, h - 0.5, h + 0.05, edge, edge)
    on_roof(mk, M, p, h - 0.5, rnd, spec['axis'], sky, dense)


def _office(mk, M, spec, p, rnd):
    look = spec.get('look', {})
    h = spec['h']
    mat = M['panel'][look.get('base', 'white')]
    walls(mk, spec, lambda q, L, side, i, a, b: ribbon(q, M, L, 0, h, rnd, mat, 3.6, look.get('frame', 'dark')))
    _flat_top(mk, M, spec, p, h, rnd, mat, False, 1.2, M['top'][4])


def _shed(mk, M, spec, p, rnd):
    """small building of the airport: masonry when it is low, sheet metal otherwise"""
    look = spec.get('look', {})
    h = spec['h']
    m = look.get('clad', 'silver')
    mat = M['ribbed'][m]
    if h < 4.6 or p.area < 90:
        wallm = M['wall'][look.get('wall', 0) % 4]

        def small(q, L, side, i, a, b):
            """a wall of masonry with doors and windows"""
            q.box(0, L, -0.2, 0, 0, h, wallm)
            q.box(0, L, 0, 0.03, 0, 0.4, M['cast'])
            for u, v in split(L, 3.4) if q.lod < 3 else ():
                c = (u + v) / 2
                r = rnd.random()
                if v - u < 2.2:
                    continue
                if r < 0.3:
                    q.box(c - 0.5, c + 0.5, 0, 0.05, 0, 2.15, M['door_col'][(1, 2, 4)[rnd.randrange(3)]])
                elif r < 0.75:
                    q.box(c - 0.75, c + 0.75, 0, 0.05, 1.0, 2.2, M['panel']['white'])
                    q.card(
                        (c + 0.68, 0.055, 1.07),
                        (c - 0.68, 0.055, 1.07),
                        (c - 0.68, 0.055, 2.13),
                        (c + 0.68, 0.055, 2.13),
                        M['pane'][rnd.randrange(8)],
                    )

        walls(mk, spec, small)
        _flat_top(mk, M, spec, p, h, rnd, M['panel']['white'], False, 0.5, M['top'][4])
        return
    walls(
        mk,
        spec,
        lambda q, L, side, i, a, b: (
            cladding(q, M, L, 0, h, rnd, mat, 1.0, L > 10, True),
            back_shutter(q, M, L, h, rnd) if side in ('air', 'land') and L > 9 else None,
        ),
    )
    _flat_top(mk, M, spec, p, h, rnd, M['panel'][look.get('trim', 'grey')], True, 0.4)


def back_shutter(q, M, L, h, rnd):
    t = min(4.2, h - 1.4)
    for u, v in split(L, 7.5) if q.lod < 3 else ():
        m = (u + v) / 2
        if v - u > 5 and rnd.random() < 0.5:
            q.box(m - 2.1, m + 2.1, 0, 0.09, 0, t + 0.3, M['panel']['grey'])
            q.card(
                (m + 1.9, 0.1, 0), (m - 1.9, 0.1, 0), (m - 1.9, 0.1, t), (m + 1.9, 0.1, t), M['shutter'], (0, 0, 3.8, t)
            )


def _firestation(mk, M, spec, p, rnd):
    """fire station: bays with large doors on its longest side towards the apron"""
    h = max(spec['h'], 6.4)
    big = max(
        range(len(spec['poly'])),
        key=lambda i: (
            spec['sides'][i] == 'air',
            math.dist(spec['poly'][i], spec['poly'][(i + 1) % len(spec['poly'])]),
        ),
    )
    walls(
        mk,
        spec,
        lambda q, L, side, i, a, b: (
            bay_doors(q, M, L, 0, h, rnd, M['panel']['white'])
            if i == big
            else ribbon(q, M, L, 0, h, rnd, M['panel']['white'], 3.2, 'dark')
        ),
    )
    _flat_top(mk, M, spec, p, h, rnd, M['panel']['red'], False, 0.8, M['top'][4])


def _garage(mk, M, spec, p, rnd):
    """decks of a multi-storey car park, open at the sides, with cars behind the slats"""
    from vehicle_kits import car

    h = spec['h']
    n = max(1, round(h / 3.0))
    f = h / n
    C = M['cast']
    look = spec.get('look', {})
    for i in range(1, n + 1):
        slab(mk, p, f * i - 0.35, f * i, M['tarmac'] if i == n else C, C)

    def wall(q, L, side, i, a, b):
        """the open decks of a car park, with columns"""
        for j in range(n + 1):
            z = f * j
            q.box(0, L, -0.15, 0.02, z - (0.35 if j else 0), z + (1.0 if j else 0.5), M['panel']['white'])
        if q.lod > 2:
            q.box(0, L, -0.6, -0.5, 0, h, M['cont_hole'])
            return
        for u, _v in split(L, 7.5)[1:]:
            q.box(u - 0.25, u + 0.25, -0.6, -0.15, 0, h, C)
        k = 0.28 if q.lod == 0 else 1.1
        for m in range(int(L / k)):
            x = (m + 0.5) * k
            g = math.sin(x * 0.33) * 0.5 + math.sin(x * 0.11 + 1) * 0.5
            if g > -0.35 or q.lod:
                q.box(
                    x - 0.035 * (1 if q.lod == 0 else 2.6),
                    x + 0.035 * (1 if q.lod == 0 else 2.6),
                    0.05,
                    0.20 + 0.14 * g,
                    0.6,
                    h + 0.7,
                    M['panel'][look.get('fin', ('silver', 'sand', 'white')[spec['seed'] % 3])],
                )

    walls(mk, spec, wall)
    if mk.lod > 1:
        sheet(mk, p.buffer(-1), h - 0.5, M['cont_hole'])
    R = shapely.affinity.rotate(p, -math.degrees(spec['axis']), origin=(0, 0))
    inn = R.buffer(-1.2)
    x0, y0, x1, y1 = R.bounds
    ux, uy = math.cos(spec['axis']), math.sin(spec['axis'])

    def at(a, b):
        return (a * ux - b * uy, a * uy + b * ux)

    sheet(mk, p.buffer(-0.1), 0.03, M['tarmac'])
    if mk.lod > 2:
        return
    for i in range(n + 1):
        if i not in (0, n) and mk.lod:
            continue
        b = y0 + 4.2
        row = 0
        while b < y1 - 2.6:
            for a in range(int((x1 - x0) / 2.5)):
                g = (x0 + 2.5 * (a + 0.5), b)
                edge = min(g[1] - y0, y1 - g[1]) < 9
                if not inn.contains(box(g[0] - 1.25, g[1] - 2.5, g[0] + 1.25, g[1] + 2.5)) or (i < n and not edge):
                    continue
                X, Y = at(*g)
                if i == n and mk.lod < 2:
                    t = Mesh(mk.lod)
                    t.box(-1.29, -1.21, -2.4, 2.4, 0, 0.012, M['mark']['white'])
                    mk.merge(t, (X, Y, f * i), spec['axis'])
                if rnd.random() < (0.7 if i < n else 0.42) and mk.lod < 2:
                    t = Mesh(mk.lod + 1)
                    car(t, M, rnd.choice(('hatch', 'sedan', 'suv', 'estate')), rnd.randrange(10))
                    mk.merge(t, (X, Y, f * i + (0.03 if not i else 0)), spec['axis'] + (0 if row % 2 else math.pi))
            b += 5.0 if row % 2 else 11.2
            row += 1
    c = inn.buffer(-6).representative_point() if not inn.buffer(-6).is_empty else inn.representative_point()
    X, Y = at(c.x, c.y)
    t = Mesh(mk.lod)
    t.box(-2.6, 2.6, -2.4, 2.4, h, h + 3.0, M['panel']['white'])
    t.box(-2.8, 2.8, -2.6, 2.6, h + 3.0, h + 3.2, M['panel']['silver'])
    t.box(-0.9, 0.9, 2.4, 2.45, h, h + 2.3, M['shop_glass'])
    mk.merge(t, (X, Y, 0), spec['axis'])


def _canopy(mk, M, spec, p, rnd):
    """roof on columns; solar: cells on it, over a car park"""
    h = max(spec['h'], 3.4)
    slab(
        mk,
        p,
        h - 0.4,
        h,
        M['roof_white'],
        M['panel']['white'],
        M['soffit_slat'] if not spec.get('solar') else M['panel']['silver'],
    )
    for x, y in spec.get('cols') or []:
        mk.lathe([(0.16, -0.3), (0.16, h - 0.4)], x, y, M['panel']['white'], 12)
    if spec.get('solar') and mk.lod < 3:
        a = spec['axis']
        R = shapely.affinity.rotate(p, -math.degrees(a), origin=(0, 0))
        inn = shapely.prepared.prep(R.buffer(-0.5))
        x0, y0, x1, y1 = R.bounds
        ux, uy = math.cos(a), math.sin(a)

        def at(u, v, z):
            return (u * ux - v * uy, u * uy + v * ux, z)

        w, d = (2.1, 1.1) if mk.lod < 2 else (8.4, 4.4)
        for i in range(int((x1 - x0) / w)):
            for j in range(int((y1 - y0) / d)):
                u, v = x0 + i * w, y0 + j * d
                if inn.contains(box(u, v, u + w, v + d)):
                    mk.card(
                        at(u + 0.02, v + 0.02, h + 0.05),
                        at(u + w - 0.02, v + 0.02, h + 0.05),
                        at(u + w - 0.02, v + d - 0.02, h + 0.16 if mk.lod < 2 else h + 0.05),
                        at(u + 0.02, v + d - 0.02, h + 0.16 if mk.lod < 2 else h + 0.05),
                        M['solar'],
                        (0, 0, w, d),
                    )


def _tank(mk, M, spec, p, rnd):
    c = p.centroid
    tank(_at(mk, c.x, c.y), M, math.sqrt(p.area / math.pi), spec['h'])


class _at:
    """a mesh that draws somewhere else"""

    def __init__(self, mk, x, y):
        self.mk, self.x, self.y, self.lod = mk, x, y, mk.lod

    def __getattr__(self, n):
        def f(*a, **k):
            q = Mesh(self.lod)
            getattr(q, n)(*a, **k)
            self.mk.merge(q, (self.x, self.y, 0))

        return f


def tank(mk, M, r, h):
    """upright fuel tank with stairs around it and a railing"""
    W = M['panel']['white']
    mk.lathe(
        [(r + 0.15, 0), (r + 0.15, 0.15), (r, 0.15), (r, h), (r * 0.5, h + r * 0.10), (0.1, h + r * 0.16)], 0, 0, W, 40
    )
    for i in range(1, max(2, round(h / 2.2))):
        z = h * i / max(2, round(h / 2.2))
        mk.lathe([(r + 0.02, z - 0.03), (r + 0.02, z + 0.03)], 0, 0, M['panel']['silver'], 40, smooth=False)
    mk.lathe([(r + 0.012, h * 0.66), (r + 0.012, h * 0.8)], 0, 0, M['gse']['blue'], 40)
    if mk.lod > 1:
        return
    n = round(h / 0.22)

    def a(i):
        return i * 0.28 / r

    def ring(i, q):
        return (q * math.cos(a(i)), q * math.sin(a(i)), 0.15 + h * (i + 1) / n - 0.05)

    for i in range(n if mk.lod == 0 else 0):
        p, q = ring(i, r + 0.05), ring(i, r + 0.85)
        mk.tube([p, q], 0.05, M['steel'], 4)
    mk.tube([ring(i, r + 0.85) for i in range(n)], 0.04, M['steel'], 5)
    mk.tube([(x, y, z + 1.0) for x, y, z in (ring(i, r + 0.85) for i in range(n))], 0.025, M['steel'], 5)
    AK.rails(
        mk,
        M['steel'],
        [[((r - 0.1) * math.cos(k * math.tau / 20), (r - 0.1) * math.sin(k * math.tau / 20), h) for k in range(21)]],
        1.0,
    )


@kit
def control_tower(mk, M, h=34.0, r=3.1, c=0):
    """control tower: a shaft with ribs and slit windows, two technical floors that widen, a cab with leaning panes all around"""
    W, S, D = M['panel']['white'], M['panel']['silver'], M['panel']['dark']
    n = 12
    C = M['cast']
    cab = h - 4.6
    R = 5.0

    def ring(q, z, o=0.0):
        return [
            (q * math.cos((k + 0.5 + o) * math.tau / n), q * math.sin((k + 0.5 + o) * math.tau / n), z)
            for k in range(n)
        ]

    from vehicle_kits import loft

    loft(mk, [ring(r * 1.18, 0), ring(r * 1.06, 2.0), ring(r, 6.0), ring(r * 0.96, cab - 7.5)], C, smooth=False)
    for k in range(0, n, 3 if mk.lod > 1 else 1):
        a = (k + 0.5) * math.tau / n
        if k % 3 == 0:
            mk.prism(
                [(r * 0.9, 0), (r * 1.38, 0), (r * 1.10, 8.0), (r * 1.10, cab - 7.5), (r * 0.85, cab - 7.5)],
                -0.16,
                0.16,
                W,
                'xz',
            ) if 0 else mk.merge(_rib(mk.lod, W, r, cab - 7.5), (0, 0, 0), a)
    if mk.lod < 3:
        for i in range(int((cab - 10) / 3.4)):
            z = 5 + i * 3.4
            a = (i % 4) * math.pi / 2 + math.pi / 4 + 0.26
            q = Mesh(mk.lod)
            q.box(r * 0.92, r + 0.02, -0.28, 0.28, z, z + 1.9, D)
            q.box(r + 0.02, r + 0.03, -0.2, 0.2, z + 0.1, z + 1.8, M['shop_glass'])
            mk.merge(q, (0, 0, 0), a)
    loft(mk, [ring(r * 0.96, cab - 7.5), ring(R - 0.7, cab - 5.4), ring(R - 0.7, cab - 1.3)], W, smooth=False)
    loft(mk, [ring(R - 0.67, cab - 4.4), ring(R - 0.67, cab - 3.0)], M['shop_glass'], smooth=False, caps=False)
    loft(mk, [ring(R + 0.9, cab - 1.3), ring(R + 0.9, cab - 1.0)], S, smooth=False)
    AK.rails(mk, M['steel'], [ring(R + 0.85, cab - 1.0) + ring(R + 0.85, cab - 1.0)[:1]], 1.1, 0.025)
    loft(mk, [ring(R - 0.6, cab - 1.0), ring(R - 0.55, cab + 0.15)], W, smooth=False)
    a, b = ring(R - 0.55, cab + 0.15), ring(R + 0.25, cab + 3.1)
    for k in range(n):
        j = (k + 1) % n
        mk.card(a[k], a[j], b[j], b[k], M['pane_cab'] if mk.lod < 2 else M['shop_glass'])
        if mk.lod < 3:
            mk.tube([a[k], b[k]], 0.055, D, 6)
    loft(
        mk,
        [ring(R + 0.75, cab + 3.05), ring(R + 0.95, cab + 3.25), ring(R + 0.75, cab + 3.6), ring(R - 0.8, cab + 3.8)],
        W,
        smooth=False,
    )
    z = cab + 3.8
    if mk.lod < 2:  # desks, screens, blinds inside
        loft(mk, [ring(R - 0.75, cab + 0.1), ring(R - 0.75, cab + 0.12)], M['rubber'], smooth=False)
        for k in range(n):
            if k in (2, 3):
                continue
            q = Mesh(mk.lod)
            q.box(3.1, 3.9, -0.9, 0.9, cab + 0.75, cab + 0.82, D)
            q.box(3.7, 3.85, -0.9, 0.9, cab + 0.12, cab + 0.75, S)
            for y in (-0.5, 0.35):
                q.box(3.62, 3.67, y - 0.3, y + 0.3, cab + 0.95, cab + 1.35, D)
                q.card(
                    (3.615, y + 0.27, cab + 0.98),
                    (3.615, y - 0.27, cab + 0.98),
                    (3.615, y - 0.27, cab + 1.32),
                    (3.615, y + 0.27, cab + 1.32),
                    M['fids'][0],
                )
            mk.merge(q, (0, 0, 0), (k + 1) * math.tau / n)
        for k in (0, 4, 8):
            q = Mesh(1)
            people_kits.KITS['person'](q, M, 'woman_phone', k)
            mk.merge(q, (2.3 * math.cos(k), 2.3 * math.sin(k), cab + 0.12), k - math.pi / 2)
    mk.box(-1.4, 1.4, -1.4, 1.4, z, z + 0.8, S)
    mk.lathe(
        [(0.95, z + 0.8), (1.05, z + 1.4), (0.85, z + 2.1), (0.35, z + 2.6), (0.02, z + 2.7)], 0, 0, M['frame'][0], 18
    )
    for x, y, l in ((2.4, 1, 4.6), (-2.6, 0.6, 3.8), (0.6, -2.8, 3.2), (-1, 2.8, 2.6)):
        mk.tube([(x, y, z), (x, y, z + l)], 0.035, M['steel'], 5)
        mk.box(x - 0.05, x + 0.05, y - 0.05, y + 0.05, z + l * 0.7, z + l, M['frame'][0])
    mk.lathe([(0.09, z + 4.6), (0.09, z + 4.8)], 2.4, 1, M['obstruction'], 8)
    mk.box(-1.2, 1.2, r * 1.1, r * 1.28 + 0.5, 0, 2.7, W)
    mk.box(-0.9, 0.9, r * 1.28 + 0.5, r * 1.28 + 0.53, 0.05, 2.4, M['shop_glass'])


def _rib(lod, m, r, top):
    q = Mesh(lod)
    q.prism([(r * 0.9, 0), (r * 1.42, 0), (r * 1.12, 7.0), (r * 1.08, top), (r * 0.85, top)], -0.16, 0.16, m, 'xz')
    return q


def _tower(mk, M, spec, p, rnd):
    """the mapped outline as a low building, the tower standing in it"""
    c = p.representative_point() if not p.contains(p.centroid) else p.centroid
    h = max(spec['h'], 24.0)
    r = min(3.3, max(2.2, p.boundary.distance(c) * 0.62))
    if p.area > 130:
        s = dict(spec, h=min(7.4, h / 3))
        _office(mk, M, s, p, rnd)
    q = Mesh(mk.lod)
    control_tower(q, M, h, r)
    mk.merge(q, (c.x, c.y, 0), spec['axis'])


@kit
def demo(mk, M, spec=None, **k):
    """for trying out: a building from its spec"""
    mk.merge(house(spec, M, mk.lod))
