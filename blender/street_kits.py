"""Street elements built with meshkit (see scripts/furniture.py for where they go).
Origin at ground level, +Z up, +X along the street, +Y towards the street from a wall."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random
from facade_kits import scroll

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def _cloth(mk: Mesh, grid: list[list[tuple]], mat: bpy.types.Material, smooth: bool = True) -> None:
    """two-sided cloth from a grid of points"""
    nj, ni = len(grid), len(grid[0])
    vs = [p for r in grid for p in r]
    fs = [
        (j * ni + i, j * ni + i + 1, (j + 1) * ni + i + 1, (j + 1) * ni + i)
        for j in range(nj - 1)
        for i in range(ni - 1)
    ]
    mk.add(vs, fs + [tuple(reversed(f)) for f in fs], mat, smooth=smooth, closed=False)


@kit
def parasol(mk: Mesh, M: dict, r: float = 1.5, c: int = 0, h: float = 2.45) -> None:
    """square cafe parasol: cloth drawn tight over eight ribs, a flap on top, a valance, struts and a crank"""
    m = (M['sail'] + [M['cloth'][i] for i in (0, 2, 5, 1)] + [M['sail'][0]])[c]
    f = M['frame'][1]
    near = mk.lod == 0
    mk.lathe(
        [(0.024, 0.05), (0.024, h + 0.42), (0.032, h + 0.43), (0.030, h + 0.47), (0.014, h + 0.50), (0.003, h + 0.505)],
        0,
        0,
        f,
        10,
    )
    mk.pad(-0.27, 0.27, -0.27, 0.27, 0, 0.07, 0.03, M['granite'], 0.012)
    mk.lathe([(0.075, 0.07), (0.070, 0.085), (0.036, 0.095), (0.034, 0.30)], 0, 0, f, 12)
    n = 8 if near else 2
    V = (0.02, 0.30, 0.55, 0.80, 1.0) if near else (0.02, 1.0) if mk.lod == 2 else (0.02, 0.5, 1.0)

    def top(u, v, o=0.0):  # u -1 to 1 along the side, v from the middle to the edge
        return (
            r * v * u,
            r * v,
            h
            + 0.40 * (1 - v) ** 1.10
            - 0.045 * v * (1 - abs(u) if abs(u) > 0.5 else abs(u)) * 2 * (1 if near else 0.5)
            + o,
        )

    for s in range(4):
        a = s * math.pi / 2
        ca, sa = math.cos(a), math.sin(a)

        def rot(p):
            return (p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca, p[2])

        U = [2 * i / n - 1 for i in range(n + 1)]
        _cloth(mk, [[rot(top(u, v)) for u in U] for v in V], m, True)
        e = [top(u, 1.0) for u in U]
        _cloth(mk, [[rot(p) for p in e], [rot((p[0] * 1.004, p[1] + 0.012, p[2] - 0.16)) for p in e]], m, True)
        if near:
            _cloth(
                mk,
                [
                    [rot(top(u, v * 0.30, 0.045 - 0.10 * v * v)) for u in (-1, -0.5, 0, 0.5, 1)]
                    for v in (0.05, 0.55, 1.0)
                ],
                m,
                True,
            )  # vent flap
            for u in (-1, 0):
                mk.tube(
                    [rot(p) for p in (top(u, 0.03, -0.018), top(u, 0.5, -0.014), top(u, 0.99, -0.012))], 0.009, f, 5
                )
                q = top(u, 0.52, -0.02)
                mk.tube([(0, 0, h - 0.22), rot(q)], 0.007, f, 5)
    if mk.lod < 2:
        mk.lathe([(0.030, h - 0.27), (0.040, h - 0.25), (0.040, h - 0.19), (0.030, h - 0.17)], 0, 0, f, 10)
        mk.lathe([(0.026, h + 0.33), (0.045, h + 0.35), (0.045, h + 0.39), (0.026, h + 0.41)], 0, 0, f, 10)
    if near:
        mk.box(-0.03, 0.03, 0.02, 0.075, 1.12, 1.22, f, 0.008)
        mk.tube([(0, 0.07, 1.17), (0, 0.10, 1.17), (0.0, 0.10, 1.09), (0, 0.14, 1.09)], 0.006, f, 5)


@kit
def sail(mk: Mesh, M: dict, L: float = 8.0, w: float = 3.2, c: int = 0, seed: int = 0) -> None:
    """shade sail (vela) across the street, along X, z 0 = fixing height; hangs in the middle, hollow edges with a hem, ropes at the corners"""
    rnd = random.Random(seed)
    n, k = ((26, 10), (12, 4), (6, 2))[mk.lod]
    near = mk.lod == 0
    sag = L * 0.055
    ph = rnd.uniform(0, 6)
    tw = 0.22 * (1 if seed % 2 else -1)

    def at(u, v):  # u along 0..1, v across -1..1
        """a point of the cloth: u along, v across, both sagging"""
        e = math.sin(math.pi * u)
        f = 1 - 0.22 * e
        end = 0.16 * (1 - v * v)  # the ends are hollow as well
        fold = 0.018 * math.sin(v * 9 + ph) * (abs(2 * u - 1) ** 3)  # folds run from the corners
        return (
            -L / 2 + 0.5 + (L - 1) * u + end * (1 - 2 * u) * (abs(2 * u - 1) ** 4),
            (w / 2) * v * f,
            -sag * e
            + 0.05 * math.sin(3 * math.pi * u + ph)
            + tw * v * math.cos(math.pi * u)
            - 0.06 * (1 - v * v) * e
            + fold,
        )

    g = [[at(i / n, 2 * j / k - 1) for i in range(n + 1)] for j in range(k + 1)]
    _cloth(mk, g, M['sail'][c])
    if near:
        for run in (g[0], g[-1], [r[0] for r in g], [r[-1] for r in g]):
            mk.tube(run, 0.012, M['sail'][c], 6)  # hem with a rope in it
    for s, i in ((-1, 0), (1, n)):
        for j in (0, k):
            p = g[j][i]
            q = (s * L / 2, p[1] * 1.12, p[2] + 0.06)
            mk.tube([q, p], 0.006, M['steel'], 4)
            if near:
                d = [b - a for a, b in zip(p, q)]
                mk.tube([tuple(a + t * b for a, b in zip(p, d)) for t in (0.35, 0.65)], 0.014, M['steel'], 6)
                mk.box(
                    q[0] - 0.01 if s > 0 else q[0] - 0.002,
                    q[0] + 0.002 if s > 0 else q[0] + 0.01,
                    q[1] - 0.04,
                    q[1] + 0.04,
                    q[2] - 0.06,
                    q[2] + 0.06,
                    M['steel'],
                    0.002,
                )


@kit
def bulbs(mk: Mesh, M: dict, L: float = 8.0, seed: int = 0) -> None:
    """string of light bulbs across the street, along X, z 0 = fixing height"""
    n = 20 if mk.lod == 0 else 8
    sag = L * 0.06

    def f(u):
        return (-L / 2 + L * u, 0, -4 * sag * u * (1 - u))

    mk.tube([f(i / n) for i in range(n + 1)], 0.006, M['cable'], 4)
    k = round(L / 0.55)
    for i in range(1, k):
        p = f(i / k)
        mk.lathe([(0.012, -0.07), (0.012, 0)], p[0], p[1], M['cable'], 5, z=p[2])
        mk.lathe(
            [(0.008, -0.17), (0.032, -0.145), (0.036, -0.12), (0.022, -0.085), (0.013, -0.065)],
            p[0],
            p[1],
            M['bulb'],
            8,
            z=p[2],
        )


@kit
def garland(mk: Mesh, M: dict, L: float = 8.0, seed: int = 0) -> None:
    """paper bunting for the fair (fiestas)"""
    sag = L * 0.05

    def f(u):
        return (-L / 2 + L * u, 0, -4 * sag * u * (1 - u))

    mk.swing = lambda x, y, z: (max(0.0, -z), 0.0)  # below the straight line between the walls
    mk.tube([f(i / 14) for i in range(15)], 0.004, M['line_hung'], 3)
    k = round(L / 0.30)
    rnd = random.Random(seed)
    for i in range(k):
        a, b = f((i + 0.12) / k), f((i + 0.88) / k)
        y = rnd.uniform(-0.07, 0.07)
        t = [a, b, ((a[0] + b[0]) / 2, y, a[2] - 0.28)]
        mk.add(t, [(0, 1, 2), (2, 1, 0)], M['cloth_hung'][rnd.randrange(6)], closed=False)


@kit
def planter(mk: Mesh, M: dict, st: str = 'square', seed: int = 0) -> None:
    """stone or corten planter with a shaped shrub and flowers"""
    rnd = random.Random(seed)
    m = M['granite'] if st != 'steel' else M['frame'][3]
    if st == 'round':
        mk.lathe(
            [(0.36, 0), (0.40, 0.05), (0.38, 0.10), (0.52, 0.48), (0.58, 0.53), (0.58, 0.62), (0.50, 0.62)],
            0,
            0,
            M['concrete'],
            20,
        )
        mk.lathe([(0.50, 0.55), (0.50, 0.60)], 0, 0, M['soil'], 16)
        z, a, b = 0.6, 0.42, 0.42
    else:
        a, b = (0.55, 0.55) if st == 'square' else (0.95, 0.32)
        z = 0.58
        for x0, x1, y0, y1 in (
            (-a, a, -b, -b + 0.06),
            (-a, a, b - 0.06, b),
            (-a, -a + 0.06, -b, b),
            (a - 0.06, a, -b, b),
        ):
            mk.box(x0, x1, y0, y1, 0.04, 0.62, m, 0.012)
        mk.box(-a + 0.05, a - 0.05, -b + 0.05, b - 0.05, 0, z - 0.02, M['soil'])
        a -= 0.1
        b -= 0.1
    n = (190 if mk.lod == 0 else 40 if mk.lod == 1 else 12) * (1 if a < 0.7 else 2)
    H = rnd.uniform(0.55, 1.0) if st != 'long' else 0.5
    for _i in range(n):  # leafy cards in a dome that starts on the soil
        t = rnd.uniform(0, math.tau)
        u = rnd.random() ** 1.3
        q = math.sqrt(1 - u * u) * rnd.random() ** 0.4
        p = (a * 1.12 * q * math.cos(t), b * 1.12 * q * math.sin(t), z - 0.08 + H * 0.72 * u)
        flower = q > 0.55 and rnd.random() < 0.42
        c = rnd.randrange(4)
        u0, v0 = (c % 2) * 0.5, (c // 2) * 0.5
        s = rnd.uniform(0.20, 0.32) * (1 if mk.lod == 0 else 1.7 if mk.lod == 1 else 2.6)
        yaw = rnd.uniform(0, math.tau)
        til = rnd.uniform(-0.7, 0.7)
        dx, dy = math.cos(yaw) * s / 2, math.sin(yaw) * s / 2
        ux, uy, uz = -math.sin(yaw) * math.sin(til) * s, math.cos(yaw) * math.sin(til) * s, math.cos(til) * s
        mk.card(
            (p[0] - dx, p[1] - dy, p[2]),
            (p[0] + dx, p[1] + dy, p[2]),
            (p[0] + dx + ux, p[1] + dy + uy, p[2] + uz),
            (p[0] - dx + ux, p[1] - dy + uy, p[2] + uz),
            M['geranium'] if flower else M['foliage'][2],
            (u0, v0, u0 + 0.5, v0 + 0.5),
        )


@kit
def fountain_big(mk: Mesh, M: dict, r: float = 2.6) -> None:
    """octagonal stone basin, turned column, two bowls with falling water"""
    s = M['stone']
    g = M['granite']

    def ring(q):
        return [
            (q * math.cos(math.pi / 8 + k * math.pi / 4), q * math.sin(math.pi / 8 + k * math.pi / 4), 0)
            for k in range(8)
        ]

    mk.prism([(p[0], p[1]) for p in ring(r + 0.55)], 0, 0.14, g, 'xy')
    mk.sweep(
        ring(r),
        [
            (-0.16, 0.10),
            (0.16, 0.10),
            (0.16, 0.20),
            (0.10, 0.26),
            (0.10, 0.54),
            (0.18, 0.60),
            (0.20, 0.68),
            (0.14, 0.72),
            (-0.16, 0.72),
        ],
        s,
        normal=(0, 0, 1),
        ccw=True,
        closed=True,
    )
    mk.prism([(p[0], p[1]) for p in ring(r - 0.1)], 0.14, 0.56, M['water'], 'xy')
    mk.lathe(
        [
            (0.55, 0.1),
            (0.55, 0.75),
            (0.42, 0.82),
            (0.26, 0.95),
            (0.20, 1.25),
            (0.27, 1.42),
            (0.30, 1.50),
            (0.62, 1.60),
            (1.05, 1.78),
            (1.10, 1.86),
            (1.02, 1.86),
            (0.25, 1.74),
        ],
        0,
        0,
        s,
        24,
    )
    mk.lathe([(0.96, 1.78), (0.99, 1.83)], 0, 0, M['water'], 24)
    mk.lathe(
        [
            (0.18, 1.7),
            (0.13, 1.95),
            (0.16, 2.2),
            (0.12, 2.35),
            (0.34, 2.48),
            (0.52, 2.58),
            (0.52, 2.63),
            (0.10, 2.58),
            (0.08, 2.8),
            (0.13, 2.9),
            (0.10, 3.02),
            (0.02, 3.12),
        ],
        0,
        0,
        s,
        18,
    )
    rnd = random.Random(5)
    near = mk.lod == 0
    k = (16, 8, 0)[mk.lod]
    n = 12 if near else 5

    def thread(a, x0, dx, z0, dz, w):  # water that falls from the rim: a smooth bow that gets thinner, then drops
        """one thread of falling water, thinner towards its end"""
        c, q = math.cos(a), math.sin(a)

        def at(t):
            return (
                (x0 + dx * t) * c,
                (x0 + dx * t) * q,
                z0 + 0.012 * math.sin(math.pi * min(1, t * 3)) - dz * t * t,
            )

        end = rnd.uniform(0.72, 0.9) if near else 1
        T = [end * (j / n) for j in range(n + 1)]
        m = 5 if near else 3
        rings = []
        for t in T:
            x, y, z = at(t)
            r = w * (1.35 - 0.85 * t / end) * (1 + 0.18 * math.sin(t * 23 + a * 5) * near)
            rings.append(
                [
                    (
                        x + r * math.cos(o) * c - r * math.sin(o) * q * 1.6,
                        y + r * math.cos(o) * q + r * math.sin(o) * c * 1.6,
                        z,
                    )
                    for o in (e * math.tau / m for e in range(m))
                ]
            )
        mk.skin(rings, M['water_jet'], crease=2.0)
        for t in (end + (1 - end) * j / 4 for j in range(1, 4)) if near else ():
            x, y, z = at(t)
            mk.lathe(
                [(0.001, -w * 1.2), (w * 0.8, 0), (0.001, w * 2)],
                x + rnd.uniform(-0.008, 0.008),
                y + rnd.uniform(-0.008, 0.008),
                M['water_jet'],
                5,
                z=z,
            )

    for i in range(k):
        a = i * math.tau / k
        thread(a, 1.08, 0.34, 1.85, 1.28, 0.0075)
        if i % 2 == 0:
            thread(a + 0.1, 0.51, 0.22, 2.63, 0.80, 0.0055)


@kit
def kiosk(mk: Mesh, M: dict, c: int = 2, name: str = 'PRENSA') -> None:
    """hexagonal press / flower kiosk with a metal dome"""
    f = M['frame'][c]
    R0 = 1.35
    P = [(R0 * math.cos(k * math.pi / 3), R0 * math.sin(k * math.pi / 3)) for k in range(6)]
    mk.prism([(x * 1.08, y * 1.08) for x, y in P], 0, 0.12, M['granite'], 'xy')
    mk.prism([(x * 0.93, y * 0.93) for x, y in P], 0.1, 2.55, f, 'xy')
    for k in range(6):
        a, b = P[k], P[(k + 1) % 6]
        mk.tube([(a[0], a[1], 0.1), (a[0], a[1], 2.6)], 0.05, f, 8)
        q = 0.955
        A, B = (a[0] * q, a[1] * q), (b[0] * q, b[1] * q)
        mk.card(
            (A[0], A[1], 1.0),
            (B[0], B[1], 1.0),
            (B[0], B[1], 2.25),
            (A[0], A[1], 2.25),
            M['display'][(k * 5 + 5) % 6 if k % 2 else 5],
        )
        if mk.lod == 0:
            for z in (0.95, 2.3):
                mk.tube([(A[0] * 1.02, A[1] * 1.02, z), (B[0] * 1.02, B[1] * 1.02, z)], 0.022, f, 6)
            for j in range(1, 4):
                x, y = A[0] + (B[0] - A[0]) * j / 4, A[1] + (B[1] - A[1]) * j / 4
                mk.tube([(x * 1.02, y * 1.02, 0.2), (x * 1.02, y * 1.02, 0.85)], 0.015, f, 5)

    def hx(q, z):
        return [(q * math.cos(k * math.pi / 3), q * math.sin(k * math.pi / 3), z) for k in range(6)]

    rings = [
        hx(1.75, 2.52),
        hx(1.78, 2.72),
        hx(1.60, 2.80),
        hx(1.35, 3.05),
        hx(0.9, 3.32),
        hx(0.3, 3.48),
        hx(0.14, 3.52),
        hx(0.12, 3.75),
        hx(0.02, 4.0),
    ]
    vs = [p for r in rings for p in r]
    fs = [
        (j * 6 + i, j * 6 + (i + 1) % 6, (j + 1) * 6 + (i + 1) % 6, (j + 1) * 6 + i)
        for j in range(len(rings) - 1)
        for i in range(6)
    ] + [tuple(reversed(range(6))), tuple((len(rings) - 1) * 6 + i for i in range(6))]
    mk.add(vs, fs, f)
    if mk.lod == 0:
        t = type(mk)(0)
        t.text(name, 0.15, M['brass'], 0, 0, 0, 0.012, 1.4)
        for k in range(6):
            mk.merge(
                t,
                (1.545 * math.cos((k + 0.5) * math.pi / 3), 1.545 * math.sin((k + 0.5) * math.pi / 3), 2.62),
                (k + 0.5) * math.pi / 3 - math.pi / 2,
            )


@kit
def grate(mk: Mesh, M: dict, L: float = 1.0) -> None:
    """drain grating, module of the central channel; lies flush with the pavement"""
    if mk.lod == 2:
        return
    mk.box(-L / 2, L / 2, -0.11, 0.11, -0.02, 0.004, M['cont_hole'])
    for s in (-1, 1):
        mk.box(-L / 2, L / 2, s * 0.11, s * 0.135, -0.02, 0.012, M['iron_grate'])
    n = 26 if mk.lod == 0 else 10
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        mk.box(x - 0.011, x + 0.011, -0.11, 0.11, -0.01, 0.011, M['iron_grate'])


@kit
def cover(mk: Mesh, M: dict, st: int = 0) -> None:
    """utility covers: 0 square water, 1 round sewer, 2 telecom double"""
    if mk.lod == 2:
        return
    m = M['iron_grate']
    if st == 1:
        mk.lathe([(0.36, -0.02), (0.36, 0.008)], 0, 0, M['concrete'], 28, smooth=False)
        mk.lathe([(0.31, -0.02), (0.31, 0.012)], 0, 0, m, 28, smooth=False)
        if mk.lod == 0:
            for r in (0.08, 0.16, 0.24):
                mk.tube(
                    [(r * math.cos(i * math.tau / 20), r * math.sin(i * math.tau / 20), 0.012) for i in range(20)],
                    0.010,
                    M['bronze'],
                    4,
                    closed=True,
                )
        return
    a, b = (0.20, 0.20) if st == 0 else (0.62, 0.36)
    mk.box(-a - 0.04, a + 0.04, -b - 0.04, b + 0.04, -0.02, 0.007, M['concrete'])
    mk.box(-a, a, -b, b, -0.02, 0.011, m)
    if mk.lod == 0:
        n = 5 if st == 0 else 13
        for i in range(n):
            for j in range(5 if st == 0 else 7):
                x, y = -a + 2 * a * (i + 0.5) / n, -b + 2 * b * (j + 0.5) / (5 if st == 0 else 7)
                mk.box(x - 0.022, x + 0.022, y - 0.006, y + 0.006, 0.01, 0.015, M['bronze']) if (i + j) % 2 else mk.box(
                    x - 0.006, x + 0.006, y - 0.022, y + 0.022, 0.01, 0.015, M['bronze']
                )


@kit
def weed(mk: Mesh, M: dict, k: int = 0) -> None:
    """a tuft that grows out of a joint: grass, a flat rosette, or a taller herb"""
    if mk.lod:
        return
    rnd = random.Random(k)
    kind = k % 3
    m = M['weed']

    def blade(yaw, L, w, up, bend, mat, x=0.0, y=0.0, n=3, wide=0.0):
        """narrow leaf that starts at the ground and bends over; wide: where along it it is widest"""
        c, s = math.cos(yaw), math.sin(yaw)
        vs, r, z = [], 0.0, 0.0
        for i in range(n + 1):
            t = i / n
            q = w * ((1 - t) if not wide else 0.25 + 0.75 * math.sin(math.pi * min(1, (t + 0.08) * 0.92) ** 0.8)) / 2
            vs += [(x + c * r - s * q, y + s * r + c * q, z), (x + c * r + s * q, y + s * r - c * q, z + q * 0.3)]
            a = up - bend * t
            r += L / n * math.cos(a)
            z = max(0.002, z + L / n * math.sin(a))
        fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)]
        mk.add(vs, fs + [tuple(reversed(f)) for f in fs], mat, closed=False)

    if kind == 0:
        for i in range(17):
            blade(
                rnd.uniform(0, 6.28),
                rnd.uniform(0.07, 0.19),
                rnd.uniform(0.004, 0.008),
                rnd.uniform(0.9, 1.5),
                rnd.uniform(0.3, 1.3),
                m[1] if rnd.random() < 0.3 else m[0],
                rnd.gauss(0, 0.012),
                rnd.gauss(0, 0.012),
            )
    elif kind == 1:
        for i in range(11):
            blade(
                i * 2.4 + rnd.uniform(-0.2, 0.2),
                rnd.uniform(0.05, 0.11),
                rnd.uniform(0.016, 0.028),
                rnd.uniform(0.25, 0.75),
                rnd.uniform(0.2, 0.7),
                m[2] if i % 3 else m[0],
                wide=1,
            )
        if k > 4:
            for i in range(2):  # dandelions
                a = rnd.uniform(0, 6.28)
                p = (0.03 * math.cos(a), 0.03 * math.sin(a), rnd.uniform(0.08, 0.14))
                mk.tube([(0, 0, 0), (p[0] * 0.6, p[1] * 0.6, p[2] * 0.6), p], 0.0016, m[0], 4)
                mk.lathe([(0.002, -0.006), (0.014, 0.002), (0.008, 0.006), (0.001, 0.007)], p[0], p[1], m[3], 8, z=p[2])
    else:
        for i in range(3 + k % 2):
            a, h = rnd.uniform(0, 6.28), rnd.uniform(0.12, 0.30)
            tip = (h * 0.3 * math.cos(a), h * 0.3 * math.sin(a), h)
            mk.tube([(0, 0, 0), (tip[0] * 0.35, tip[1] * 0.35, h * 0.5), tip], 0.002, m[0], 4)
            for j in range(7):
                t = 0.15 + 0.8 * j / 7
                q = t**1.5
                n0 = len(mk.v)
                blade(
                    j * 2.4 + a,
                    rnd.uniform(0.035, 0.06) * (1.2 - 0.6 * t),
                    0.014,
                    0.6,
                    0.8,
                    m[2] if j % 2 else m[0],
                    tip[0] * q,
                    tip[1] * q,
                    2,
                    wide=1,
                )
                mk.v[n0:] = [(x, y, z + h * t) for x, y, z in mk.v[n0:]]


@kit
def bandstand(mk: Mesh, M: dict) -> None:
    """octagonal bandstand (templete) for the middle of a square"""
    R0 = 3.4
    st, ir = M['stone'], M['frame'][2]

    def O(q):
        return [
            (q * math.cos(math.pi / 8 + k * math.pi / 4), q * math.sin(math.pi / 8 + k * math.pi / 4)) for k in range(8)
        ]

    mk.prism(O(R0 + 0.1), 0, 0.9, st, 'xy')
    mk.prism(O(R0 + 0.25), 0.82, 0.95, M['cornice'], 'xy')
    mk.prism(O(R0 + 0.2), 0, 0.18, M['granite'], 'xy')
    for i in range(5):  # steps
        mk.box(R0 * 0.9, R0 + 0.25 + 0.30 * (5 - i), -1.0, 1.0, 0, 0.19 * (i + 1) - 0.02, M['granite'], 0.01)
    for k, (x, y) in enumerate(O(R0 - 0.1)):
        mk.lathe(
            [
                (0.13, 0.95),
                (0.13, 1.1),
                (0.08, 1.16),
                (0.055, 1.3),
                (0.05, 3.6),
                (0.09, 3.72),
                (0.13, 3.85),
                (0.13, 3.95),
            ],
            x,
            y,
            ir,
            12,
        )
        x1, y1 = O(R0 - 0.1)[(k + 1) % 8]
        if k != 7:
            n = 14 if mk.lod == 0 else 6
            for i in range(1, n):
                a, b = x + (x1 - x) * i / n, y + (y1 - y) * i / n
                mk.tube([(a, b, 0.95), (a, b, 1.85)], 0.010, ir, 5)
        for z in (1.02, 1.85, 3.9, 3.55):
            if z > 3 or k != 7:
                mk.tube([(x, y, z), (x1, y1, z)], 0.025 if z > 3 else 0.018, ir, 6)
        if mk.lod == 0:
            n = 9
            for i in range(n):
                q = (i + 0.5) / n
                a, b = x + (x1 - x) * q, y + (y1 - y) * q
                ux, uy = (x1 - x) / 2.5, (y1 - y) / 2.5
                scroll(mk, lambda s, z: (a + ux * s, b + uy * s, z), 0, 3.72, 0.11, ir, 1 if i % 2 else -1, 0.009)
    rings = [
        [(x, y, z) for x, y in O(q)]
        for q, z in (
            (3.75, 3.95),
            (3.8, 4.08),
            (3.2, 4.45),
            (2.3, 4.95),
            (1.4, 5.4),
            (0.5, 5.75),
            (0.2, 5.85),
            (0.2, 6.2),
            (0.02, 6.7),
        )
    ]
    vs = [p for r in rings for p in r]
    fs = [
        (j * 8 + i, j * 8 + (i + 1) % 8, (j + 1) * 8 + (i + 1) % 8, (j + 1) * 8 + i)
        for j in range(len(rings) - 1)
        for i in range(8)
    ] + [tuple(reversed(range(8))), tuple((len(rings) - 1) * 8 + i for i in range(8))]
    mk.add(vs, fs, M['roof_tile3'])


@kit
def advert(mk: Any, M: Any, k: Any = 0) -> None:
    """lit information panel / street map (mupi)"""
    f = M['frame'][3]
    mk.box(-0.66, 0.66, -0.11, 0.11, 0.28, 2.55, f, 0.03)
    mk.box(-0.45, 0.45, -0.08, 0.08, 0, 0.3, M['steel'])
    for s in (-1, 1):
        y = s * 0.114
        p = [(0.57, y, 0.45), (-0.57, y, 0.45), (-0.57, y, 2.38), (0.57, y, 2.38)]
        mk.card(*(p if s > 0 else [(-a, b, c) for a, b, c in p]), M['display'][(k + (s > 0)) % 6])
