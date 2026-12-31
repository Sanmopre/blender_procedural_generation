"""Things that stand around in the styles: streets, gardens, villages, yards, beach. Origin on the ground, +Y = front."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random
from street_kits import _cloth
from vehicle_kits import loft

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def legs(mk, x, y, h, t, m):
    for a in (-x, x):
        for b in (-y, y):
            mk.box(a - t, a + t, b - t, b + t, 0, h, m)


# ======================================================================== street
@kit
def traffic_light(mk: Mesh, M: dict, arm: float = 0) -> None:
    """signal post; the drivers' lamps look to +Y, the pedestrians' ones to -X. arm: metres of the mast arm over the road (+X)"""
    p = M['metal_trim']
    mk.lathe([(0.16, 0), (0.16, 0.05), (0.09, 0.10), (0.075, 3.4 if not arm else 5.7)], 0, 0, p, 12)

    def head(x, y, z, ax, n=3):
        """the lights of the drivers, or the two of those on foot"""
        t = type(mk)(mk.lod)
        h = 0.30 * n
        t.box(-0.15, 0.15, -0.10, 0.08, 0, h + 0.04, M['plastic_dark'], 0.02)
        for i in range(n):
            q = 0.17 + 0.30 * (n - 1 - i)
            t.lathe(
                [(0.10, 0.08), (0.105, 0.095)],
                0,
                0,
                M['signal_lamp'][i if n == 3 else 3 + i],
                14,
                z=q,
                axis='y',
                smooth=False,
            )
            if mk.lod == 0:
                t.tube(
                    [
                        (0.115 * math.cos(a * math.pi / 8), 0.16, q + 0.115 * math.sin(a * math.pi / 8))
                        for a in range(9)
                    ],
                    0.012,
                    M['plastic_dark'],
                    4,
                )
        mk.merge(t, (x, y, z), ax)

    head(0, 0.20, 2.45, 0)
    head(-0.20, 0, 2.1, math.pi / 2, 2)
    if arm:
        mk.tube([(0, 0, 5.4), (arm, 0, 5.75)], 0.055, p, 8)
        head(arm - 0.2, 0.16, 4.85, 0)
    mk.box(-0.06, 0.06, 0.075, 0.13, 1.0, 1.2, M['machine_yellow'], 0.01)


@kit
def street_light(mk: Mesh, M: dict, h: float = 9, arm: float = 1.5, c: int = 0) -> None:
    """tall road light: a tapered steel post, the arm (metres) towards +Y over the lanes, a flat lamp that shines down"""
    f = M['steel'] if c == 0 else M['alu_dark']
    n = (16, 10, 6)[mk.lod]
    mk.lathe([(0.105, 0.02), (0.105, 1.25), (0.095, 1.3), (0.05, h - 0.7)], 0, 0, f, n)
    bend = [(0, 0.7 * (1 - math.cos(a * math.pi / 8)), h - 0.7 + 0.7 * math.sin(a * math.pi / 8)) for a in range(4)]
    mk.tube(bend + [(0, max(arm - 0.5, 0.6), h + 0.06 * arm)], 0.04, f, (10, 7, 4)[mk.lod])
    z = h + 0.06 * arm
    mk.box(-0.15, 0.15, arm - 0.55, arm + 0.2, z - 0.01, z + 0.07, M['alu_dark'], 0.025)
    mk.box(-0.12, 0.12, arm - 0.32, arm + 0.17, z - 0.025, z - 0.008, M['bulb'])
    if mk.lod < 2:  # base plate with its bolts, service door, cooling ribs
        mk.box(-0.19, 0.19, -0.19, 0.19, 0, 0.025, f, 0.004)
        mk.box(-0.045, 0.045, -0.112, -0.098, 0.55, 0.95, M['alu_dark'], 0.004)
        for u in (-0.14, 0.14):
            for v in (-0.14, 0.14):
                mk.lathe([(0.018, 0.025), (0.018, 0.06), (0.01, 0.065)], u, v, M['steel'], 6)
        for i in range(5):
            mk.box(-0.12, 0.12, arm - 0.28 + i * 0.09, arm - 0.26 + i * 0.09, z + 0.07, z + 0.095, M['alu_dark'])


@kit
def bus_shelter(mk: Any, M: Any, k: Any = 0) -> None:
    """steel frame with a thin round-edged roof, glass at the back and one end, a lit poster at the other, a slatted bench"""
    f, G, S = M['metal_trim'], M['rail_glass'], M['steel']
    w = 1.9
    near = mk.lod == 0
    for x, y in ((-w, -0.61), (w, -0.61), (0, -0.61), (w, 0.61)):
        mk.pad(x - 0.035, x + 0.035, y - 0.035, y + 0.035, 0, 2.45, 0.012, f, res=2)
        mk.box(x - 0.08, x + 0.08, y - 0.08, y + 0.08, 0, 0.012, S) if near else None
    mk.pad(-w - 0.17, w + 0.17, -0.80, 0.90, 2.45, 2.56, 0.16, f, 0.03, 6)
    mk.pad(-w - 0.10, w + 0.10, -0.73, 0.83, 2.425, 2.452, 0.10, M['ac'], res=5)
    if near:
        [mk.pad(x - 0.55, x + 0.55, -0.02, 0.10, 2.412, 2.427, 0.02, M['lamp_white'], res=2) for x in (-0.9, 0.9)]
    mk.box(-w + 0.05, w - 0.05, -0.80, -0.72, 2.20, 2.43, M['sign'][2]) if 0 else None
    for a, b in ((-w + 0.05, -0.05), (0.05, w - 0.05)):  # panes, held by clamps; dots so that nobody walks into them
        mk.box(a, b, -0.616, -0.604, 0.22, 2.32, G)
        if near:
            for x in (a - 0.01, b + 0.01):
                for z in (0.45, 1.25, 2.1):
                    mk.box(x - 0.035, x + 0.035, -0.628, -0.592, z - 0.03, z + 0.03, S, 0.005)
            mk.box(a + 0.04, b - 0.04, -0.603, -0.602, 1.28, 1.31, M['ac'])
    mk.box(w - 0.006, w + 0.006, -0.56, 0.56, 0.22, 2.32, G)
    mk.turned = True
    for i in range(4):
        y = -0.47 + i * 0.098
        mk.box(-w + 0.35, 0.85, y, y + 0.085, 0.43, 0.458, M['bench_wood'], 0.006)
    mk.turned = False
    for x in (-w + 0.55, 0.65):
        mk.sweep(
            [(x, -0.60, 0.30), (x, -0.45, 0.37), (x, -0.10, 0.41)],
            [(-0.012, -0.025), (0.012, -0.025), (0.012, 0.025), (-0.012, 0.025)],
            f,
            normal=(1, 0, 0),
        )
        mk.box(x - 0.02, x + 0.02, -0.46, -0.10, 0.41, 0.43, f)
    mk.pad(-w - 0.12, -w + 0.12, -0.60, 0.62, 0.22, 2.30, 0.05, f, 0.02, 3)
    mk.pad(-w - 0.06, -w + 0.06, -0.40, 0.42, 0, 0.24, 0.02, f, res=2)
    for s in (-1, 1):
        x = -w + s * 0.123
        P = [
            (x, s * 0.50 + 0.01, 0.34),
            (x, -s * 0.50 + 0.01, 0.34),
            (x, -s * 0.50 + 0.01, 2.18),
            (x, s * 0.50 + 0.01, 2.18),
        ]
        mk.card(*P, M['display'][(k + (s > 0)) % 6])
    if mk.lod < 2:
        mk.box(0.95, 1.45, -0.60, -0.585, 1.0, 1.75, M['frame'][0], 0.004)
        mk.box(0.99, 1.41, -0.585, -0.583, 1.60, 1.71, M['sign'][2])  # the timetable
    if near:
        [
            mk.box(
                1.0 + 0.21 * (i % 2),
                1.18 + 0.21 * (i % 2),
                -0.585,
                -0.5835,
                1.50 - 0.06 * (i // 2),
                1.525 - 0.06 * (i // 2),
                M['metal_trim'],
            )
            for i in range(14)
        ]


@kit
def park_bench(mk: Mesh, M: dict) -> None:
    """the bench of the streets, turned to look towards +Y"""
    from props_kits import bench

    t = type(mk)(mk.lod)
    bench(t, M)
    mk.merge(t, (0, 0, 0), math.pi)


@kit
def kerb_seat(mk: Mesh, M: dict, L: float = 2.0) -> None:
    """low granite wall to sit on around a lawn"""
    mk.box(-L / 2, L / 2, -0.22, 0.22, -0.1, 0.42, M['dado'][5], 0.02)
    mk.box(-L / 2 + 0.15, L / 2 - 0.15, -0.24, 0.24, 0.42, 0.47, M['deck'], 0.008)


@kit
def sculpture(mk: Mesh, M: dict, h: float = 5.2) -> None:
    """polished steel ribbon on a granite disc"""
    mk.lathe([(2.4, -0.1), (2.4, 0.28), (2.3, 0.34)], 0, 0, M['dado'][5], 40, smooth=False)
    n = 46 if mk.lod == 0 else 22
    S = []
    for i in range(n + 1):
        t = i / n
        a = t * math.tau * 1.25
        r = 1.35 * math.sin(math.pi * (0.12 + 0.80 * t))
        z = 0.3 + h * t
        c, s = math.cos(a), math.sin(a)
        w = 0.42 * (1 - 0.75 * t) + 0.05
        q = 0.07
        S.append(
            [
                (c * (r - w) + s * q, s * (r - w) - c * q, z),
                (c * (r + w) + s * q, s * (r + w) - c * q, z + 0.15),
                (c * (r + w) - s * q, s * (r + w) + c * q, z + 0.15),
                (c * (r - w) - s * q, s * (r - w) + c * q, z),
            ]
        )
    loft(mk, S, M['chrome'], smooth=False)


@kit
def food_truck(mk: Mesh, M: dict, name: str = 'TACOS') -> None:
    """an old van with a serving hatch on its right side (+X)"""
    from vehicle_kits import vehicle

    c = M['door_col'][5]
    W = M['frame'][0]
    D = M['plastic_dark']
    S = M['steel']
    q = 0.92
    vehicle(mk, M, 'daily82', c, len(name), scale=(q, q, q))
    x = 0.97 * q
    a, b, z0, z1 = -1.85, 0.35, 1.22, 2.02  # the hatch
    mk.box(x - 0.06, x + 0.035, a - 0.06, b + 0.06, z0 - 0.06, z1 + 0.06, W, 0.01)
    mk.card((x + 0.037, a, z0), (x + 0.037, b, z0), (x + 0.037, b, z1), (x + 0.037, a, z1), M['display'][3])
    mk.box(x, x + 0.42, a - 0.02, b + 0.02, z0 - 0.05, z0 - 0.015, S, 0.008)
    mk.prism(
        [(x + 0.02, z1 + 0.06), (x + 1.02, z1 + 0.30), (x + 1.02, z1 + 0.335), (x + 0.02, z1 + 0.095)],
        a - 0.04,
        b + 0.04,
        M['cloth'][3],
        'xz',
    )
    for y in (a + 0.06, b - 0.06):
        mk.tube([(x + 0.03, y, z0 + 0.25), (x + 0.92, y, z1 + 0.27)], 0.012, S, 6)
        mk.prism([(x, z0 - 0.05), (x + 0.36, z0 - 0.05), (x, z0 - 0.34)], y - 0.012, y + 0.012, S, 'xz')
    if mk.lod < 2:
        t = type(mk)(mk.lod)
        t.text(name, 0.26, W, 0, 0, 0, 0.015, 1.7)
        mk.merge(t, (x + 0.052, (a + b) / 2, z0 - 0.42), -math.pi / 2)
        mk.box(x + 0.035, x + 0.05, a - 0.5, b + 0.5, z0 - 0.64, z0 - 0.60, W)
        mk.box(-0.30, 0.30, -1.6, -1.0, 2.50 * q, 2.50 * q + 0.16, S, 0.02)
        mk.lathe([(0.11, 0), (0.11, 0.22), (0.17, 0.24), (0.15, 0.32), (0.02, 0.36)], 0.25, -0.3, S, 12, z=2.49 * q)
    if mk.lod == 0:
        for i, h in enumerate((0.17, 0.20, 0.15, 0.18)):
            mk.lathe(
                [(0.032, 0), (0.034, h * 0.7), (0.014, h * 0.85), (0.014, h)],
                x + 0.16,
                a + 0.25 + i * 0.09,
                (M['lamp_red'], M['machine_yellow'], W, M['door_col'][2])[i],
                10,
                z=z0 - 0.015,
            )
        mk.box(x + 0.10, x + 0.28, b - 0.45, b - 0.20, z0 - 0.015, z0 + 0.10, D, 0.01)


# ======================================================================== gardens
@kit
def garden_table(mk: Mesh, M: dict, c: int = 0) -> None:
    """table for four with folding chairs under a parasol"""
    from world_kits import garden_chair
    from street_kits import parasol

    w = M['deck']
    near = mk.lod == 0
    mk.turned = True
    n = 7 if near else 1
    for i in range(n):
        y = -0.42 + 0.84 * i / n
        mk.box(-0.78, 0.78, y + (0.004 if near else 0), y + 0.84 / n - (0.004 if near else 0), 0.715, 0.74, w, 0.004)
    for s in (-1, 1):
        mk.box(-0.62, 0.62, s * 0.33 - 0.012, s * 0.33 + 0.012, 0.64, 0.715, w)
        mk.turned = False
        mk.box(s * 0.62 - 0.012, s * 0.62 + 0.012, -0.33, 0.33, 0.64, 0.715, w)
        [mk.box(s * 0.64 - 0.032, s * 0.64 + 0.032, y - 0.032, y + 0.032, 0, 0.715, w, 0.006) for y in (-0.35, 0.35)]
        mk.turned = True
    mk.turned = False
    for i, (x, s) in enumerate(((-0.38, -1), (0.40, -1), (-0.42, 1), (0.36, 1))):
        if mk.lod == 2:
            mk.box(x - 0.2, x + 0.2, s * 0.52, s * 0.92, 0.40, 0.45, w)
            mk.box(x - 0.2, x + 0.2, s * 0.90, s * 0.94, 0.45, 0.88, w)
            continue
        t = type(mk)(mk.lod)
        garden_chair(t, M, M['frame'][3], M['cloth'][c % 5] if i % 2 else None, w)
        mk.merge(t, (x, s * 0.74, 0), (0 if s > 0 else math.pi) + (0.12, -0.1, 0.06, -0.15)[i])
    t = type(mk)(mk.lod)
    parasol(t, M, r=1.35, c=c % 5, h=2.25)
    mk.merge(t)


@kit
def bbq(mk: Mesh, M: dict) -> None:
    """kettle barbecue on three legs with an ash pan, wheels and a side board"""
    D = M['plastic_dark']
    S = M['chrome']
    near = mk.lod == 0

    def arc(a, b, n, z, k):
        return [
            (0.285 * math.cos(a + (b - a) * i / n), z + k * 0.285 * math.sin(a + (b - a) * i / n)) for i in range(n + 1)
        ]

    mk.lathe([(0.06, 0.565)] + arc(-1.36, 0, 7, 0.83, 0.93), 0, 0, D, 28)
    mk.lathe([(0.292, 0.828), (0.295, 0.838), (0.292, 0.846)], 0, 0, S, 28)
    mk.lathe(arc(0, 1.5, 7, 0.846, 0.84) + [(0.003, 1.086)], 0, 0, D, 28)
    mk.lathe([(0.002, 1.115), (0.014, 1.12), (0.014, 1.084)][::-1], 0, 0, S, 8)
    for q in (
        [(-0.055, 0, 1.075), (-0.05, 0, 1.13), (0.05, 0, 1.13), (0.055, 0, 1.075)],
        [(0.0, 0.28, 0.80), (0, 0.345, 0.795), (0.0, 0.345, 0.775)],
    ):
        mk.tube(q, 0.010, D, 6)
    for i, a in enumerate((0.5, 2.6, 4.7)):
        c, s = math.cos(a), math.sin(a)
        mk.tube([(0.17 * c, 0.17 * s, 0.62), (0.33 * c, 0.33 * s, 0.035 if i else 0.012)], 0.012, S, 7)
        if i:
            t = type(mk)(mk.lod)
            t.tube([(-0.016, 0, 0.075), (0.016, 0, 0.075)], 0.075, M['rubber'], 16)
            t.tube([(-0.018, 0, 0.075), (0.018, 0, 0.075)], 0.035, M['steel'], 8)
            mk.merge(t, (0.355 * c, 0.355 * s, 0), a)
    mk.lathe([(0.13, 0.50), (0.15, 0.515), (0.152, 0.53), (0.02, 0.505)], 0, 0, S, 18)
    if mk.lod < 2:
        mk.tube(
            [(0.33 * math.cos(2.6), 0.33 * math.sin(2.6), 0.075), (0.33 * math.cos(4.7), 0.33 * math.sin(4.7), 0.075)],
            0.007,
            S,
            5,
        )
    mk.turned = True
    [
        mk.box(0.30, 0.70, -0.18 + i * 0.09, -0.10 + i * 0.09, 0.80, 0.818, M['deck'], 0.004)
        for i in range(4 if near else 1)
    ] if mk.lod == 0 else mk.box(0.30, 0.70, -0.18, 0.17, 0.80, 0.818, M['deck'])
    mk.turned = False
    for y in (-0.13, 0.12):
        mk.tube([(0.24, y, 0.74), (0.32, y, 0.79), (0.68, y, 0.79)], 0.008, S, 5)


@kit
def pool(mk: Mesh, M: dict, w: float = 6.4, d: float = 3.3) -> None:
    """sunk look without a hole: water a hand below a raised stone edge"""
    a, b = w / 2, d / 2
    e = 0.38
    mk.box(-a - 0.9, a + 0.9, -b - 0.9, b + 0.9, -0.1, 0.05, M['g_drive'])
    for q in ((-a - e, a + e, -b - e, -b), (-a - e, a + e, b, b + e), (-a - e, -a, -b, b), (a, a + e, -b, b)):
        mk.box(*q, 0, 0.26, M['stone'], 0.02)
    mk.box(-a, a, -b, b, 0.02, 0.16, M['pool_water'])
    for y in (-0.25, 0.25):
        mk.tube(
            [(a - 0.35, y, 0.1), (a - 0.35, y, 0.85), (a - 0.05, y, 1.0), (a + 0.3, y, 0.85), (a + 0.3, y, 0.26)],
            0.02,
            M['chrome'],
            6,
        )
    lounger(mk, M, -a + 0.6, b + 1.0 + 0.35, 1, math.pi, 0.05)
    mk.tube(
        [(0.6 + 0.32 * math.cos(k * math.tau / 14), 0.3 + 0.32 * math.sin(k * math.tau / 14), 0.20) for k in range(14)],
        0.09,
        M['petal'][1],
        7,
        closed=True,
    )


def cushion(
    mk: Mesh,
    path: list[tuple[float, float]],
    w: float,
    t: float,
    mat: bpy.types.Material,
    seams: tuple[float, ...] = (),
) -> None:
    """soft pad, w wide and t thick, along a path [(y, z)] of its underside; seams: where along it (0..1) it is stitched down"""
    from meshkit import rounded

    near = mk.lod == 0
    L = [0.0]
    for a, b in zip(path, path[1:]):
        L.append(L[-1] + math.dist(a, b))
    U = sorted(
        {u / L[-1] for u in L} | ({0.02, 0.98} | {q + d for q in seams for d in (-0.03, 0, 0.03)} if near else set())
    )
    R = []
    for u in U:
        d = u * L[-1]
        i = min(max(sum(q <= d for q in L) - 1, 0), len(path) - 2)
        f = (d - L[i]) / (L[i + 1] - L[i])
        a, b = path[i], path[i + 1]
        v = [0.0, 0.0]  # at a bend: the mean of both directions
        for j in {i - 1, i} if f < 1e-6 and i else {i, i + 1} if f > 1 - 1e-6 and i + 2 < len(path) else {i}:
            l = math.dist(path[j], path[j + 1])
            v[0] += (path[j + 1][0] - path[j][0]) / l
            v[1] += (path[j + 1][1] - path[j][1]) / l
        l = math.hypot(*v)
        c, s = v[0] / l, v[1] / l
        h = t * (0.62 if near and (u in (0, 1) or min((abs(u - q) for q in seams), default=1) < 1e-6) else 1)
        e = 0.012 if near and u in (0, 1) else 0
        y, z = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        R.append(
            [
                (x, y - s * (q + h / 2), z + c * (q + h / 2))
                for x, q, _ in rounded(w / 2 - e, h / 2, h * 0.45, 0, 3 if near else 1)
            ]
        )
    mk.skin(R, mat, crease=1.1)


def lounger(mk: Mesh, M: dict, x: float, y: float, seed: Any = 0, yaw: float = 0.0, z: float = 0.0) -> None:
    """sun lounger with a raised back and a stitched pad"""
    t = type(mk)(mk.lod)
    f = M['frame'][0] if seed % 2 else M['deck']
    c = M['cloth'][[1, 4, 3, 0, 2][seed % 5]]
    near = mk.lod == 0
    if seed % 2:  # white tube
        for a in (-0.29, 0.29):
            t.tube([(a, -0.96, 0.24), (a, -0.90, 0.285), (a, 0.94, 0.285)], 0.018, f, 8)
        t.tube([(-0.29, -0.96, 0.24), (0.29, -0.96, 0.24)], 0.018, f, 8)
        for b in (-0.72, 0.62):
            t.tube(
                [
                    (-0.29, b, 0.285),
                    (-0.30, b, 0.03),
                    (-0.27, b, 0.012),
                    (0.27, b, 0.012),
                    (0.30, b, 0.03),
                    (0.29, b, 0.285),
                ],
                0.016,
                f,
                8,
            )
    else:  # wood, wheels at the head
        for a in (-0.305, 0.275):
            t.box(a, a + 0.03, -0.96, 0.95, 0.235, 0.305, f, 0.005)
        for b in (-0.82, 0.60):
            [t.box(a - 0.018, a + 0.018, b - 0.03, b + 0.03, 0, 0.24, f, 0.004) for a in (-0.27, 0.27)]
        for i in range(12 if near else 0):
            t.box(-0.275, 0.275, -0.93 + i * 0.11, -0.93 + i * 0.11 + 0.075, 0.285, 0.303, f, 0.003)
    e = [(0.36, 0.325), (0.93, 0.70)]
    for a in (-0.24, 0.24):
        t.tube([(a, *e[0]), (a, *e[1])], 0.013, f, 6)
        t.tube([(a, 0.80, 0.60), (a, 0.68, 0.30)], 0.010, f, 5)
    t.tube([(-0.24, *e[1]), (0.24, *e[1])], 0.013, f, 6)
    cushion(t, [(-0.95, 0.31), (0.30, 0.31), (0.38, 0.345), (0.93, 0.72)], 0.54, 0.062, c, (0.16, 0.32, 0.48, 0.80))
    if near:
        cushion(
            t, [(0.735, 0.655), (0.905, 0.772)], 0.40, 0.06, M['cloth'][0] if c is not M['cloth'][0] else M['cloth'][1]
        )  # head rest
    mk.merge(t, (x, y, z), yaw)


@kit
def trampoline(mk: Mesh, M: dict) -> None:
    """garden trampoline"""
    n = 24 if mk.lod == 0 else 12

    def ring(r, z):
        return [(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n), z) for k in range(n)]

    mk.lathe([(1.55, 0.70), (1.55, 0.72)], 0, 0, M['plastic_dark'], n, smooth=False)
    mk.lathe([(1.55, 0.69), (1.86, 0.69), (1.86, 0.76), (1.55, 0.76)], 0, 0, M['cloth'][1], n, smooth=False)
    for k in range(6):
        a = k * math.tau / 6
        c, s = math.cos(a), math.sin(a)
        mk.tube([(1.84 * c, 1.84 * s, 0), (1.84 * c, 1.84 * s, 2.45)], 0.025, M['steel'], 6)
        mk.tube([(1.84 * c, 1.84 * s, 0.75), (1.84 * c, 1.84 * s, 2.45)], 0.045, M['cloth'][5], 6)
    mk.tube(ring(1.84, 2.45), 0.012, M['plastic_dark'], 4, closed=True)
    if mk.lod == 0:
        for z in (1.1, 1.45, 1.8, 2.15):
            mk.tube(ring(1.84, z), 0.004, M['plastic_dark'], 3, closed=True)


@kit
def swing(mk: Mesh, M: dict) -> None:
    """wooden swing with two seats"""
    w = M['timber']
    for x in (-1.5, 1.5):
        for y in (-0.9, 0.9):
            mk.tube([(x + (0.1 if x > 0 else -0.1), y, 0), (x, 0, 2.2)], 0.05, w, 6)
    mk.tube([(-1.65, 0, 2.2), (1.65, 0, 2.2)], 0.055, w, 7)
    for x, c in ((-0.7, 0), (0.6, 1)):
        for a in (-0.22, 0.22):
            mk.tube([(x + a, 0, 2.18), (x + a, 0.12 * (1 if c else -1), 0.5)], 0.008, M['steel'], 4)
        mk.box(
            x - 0.26,
            x + 0.26,
            0.12 * (1 if c else -1) - 0.1,
            0.12 * (1 if c else -1) + 0.1,
            0.47,
            0.50,
            M['door_col'][c],
            0.008,
        )


@kit
def garden_shed(mk: Mesh, M: dict, c: int = 0) -> None:
    """small wooden shed"""
    w = M['fence_wood'][c]
    a, b = 1.35, 1.05
    mk.box(-a, a, -b, b, 0.08, 2.0, w)
    mk.box(-a - 0.05, a + 0.05, -b - 0.05, b + 0.05, 0, 0.1, M['concrete'])
    for y in (-b, b - 0.04):
        mk.prism([(-a, 2.0), (a, 2.0), (0, 2.75)], y, y + 0.04, w)
    for s in (-1, 1):
        mk.prism(
            [(s * (a + 0.18), 1.90), (0, 2.76), (0, 2.84), (s * (a + 0.18), 1.98)], -b - 0.15, b + 0.18, M['top'][3]
        )
    mk.box(-0.45, 0.35, b, b + 0.035, 0.12, 1.88, M['fence_wood'][(c + 1) % 3], 0.008)
    for z in (0.3, 1.6):
        mk.box(-0.43, 0.15, b + 0.035, b + 0.045, z, z + 0.05, M['iron'])
    mk.box(0.62, 1.12, b, b + 0.03, 1.05, 1.6, M['frame'][0])
    mk.card(
        (1.08, b + 0.034, 1.09), (0.66, b + 0.034, 1.09), (0.66, b + 0.034, 1.56), (1.08, b + 0.034, 1.56), M['pane'][4]
    )


@kit
def board_fence(mk: Mesh, M: dict, L: float = 2.0, c: int = 0) -> None:
    w = M['fence_wood'][c]
    mk.box(-L / 2 - 0.05, -L / 2 + 0.05, -0.05, 0.05, -0.4, 1.88, w, 0.008)
    n = round(L / 0.145) if mk.lod < 2 else 1
    g = 0.006 if n > 1 else 0
    for i in range(n):
        x = -L / 2 + L * i / n
        o = 0.035 if i % 2 else 0.015
        mk.box(x + g, x + L / n - g, o - 0.02, o, 0.06, 1.78, w)
    for z in (0.35, 1.45):
        mk.box(-L / 2, L / 2, -0.045, -0.005, z, z + 0.09, w)
    mk.box(-L / 2, L / 2, -0.06, 0.06, 1.78, 1.82, w)


@kit
def picket(mk: Mesh, M: dict, L: float = 2.0) -> None:
    w = M['frame'][0]
    mk.box(-L / 2 - 0.05, -L / 2 + 0.05, -0.05, 0.05, -0.3, 1.05, w, 0.008)
    mk.box(-L / 2 - 0.065, -L / 2 + 0.065, -0.065, 0.065, 1.05, 1.09, w)
    for z in (0.25, 0.72):
        mk.box(-L / 2, L / 2, -0.03, 0.01, z, z + 0.07, w)
    n = round(L / 0.135) if mk.lod < 2 else 7
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        mk.prism(
            [(x - 0.038, 0.08), (x + 0.038, 0.08), (x + 0.038, 0.86), (x, 0.94), (x - 0.038, 0.86)], 0.01, 0.032, w
        )


@kit
def mailbox(mk: Mesh, M: dict, num: int = 1) -> None:
    """rural mailbox with a round top, its door and its flag, on a braced post"""
    m = M['door_col'][num % 6]
    W = M['frame'][0]
    n = (10, 5, 3)[mk.lod]
    near = mk.lod == 0
    mk.box(-0.045, 0.045, -0.045, 0.045, -0.2, 1.02, W, 0.008)
    mk.box(-0.035, 0.035, -0.24, 0.24, 0.985, 1.03, W, 0.006)
    mk.prism([(0.045, 0.70), (0.045, 0.77), (0.19, 0.985), (0.25, 0.985)], -0.02, 0.02, W, 'yz')

    def O(k, y):
        return [
            (a * k, y, 1.03 + 0.09 + (b - 0.09) * k)
            for a, b in [(-0.095, 0), (0.095, 0)]
            + [(0.095 * math.cos(i * math.pi / n), 0.125 + 0.095 * math.sin(i * math.pi / n)) for i in range(n + 1)]
        ]

    mk.skin([O(1, -0.25), O(1, 0.24)], m, crease=0.6)
    mk.skin([O(1.03, 0.235), O(1.04, 0.24), O(1.04, 0.252), O(0.99, 0.26)], m, crease=0.6)
    mk.box(0.095, 0.108, 0.04, 0.056, 1.14, 1.33, M['sign'][0], 0.002)
    mk.box(0.095, 0.108, 0.056, 0.13, 1.27, 1.33, M['sign'][0], 0.002)
    mk.tube([(0.09, 0.048, 1.15), (0.115, 0.048, 1.15)], 0.012, M['steel'], 8)
    if near:
        mk.tube(
            [(-0.018, 0.258, 1.19), (-0.018, 0.282, 1.20), (0.018, 0.282, 1.20), (0.018, 0.258, 1.19)],
            0.005,
            M['steel'],
            5,
        )
        for s in (-1, 1):
            t = type(mk)(0)
            t.text(str(num * 7 + 2), 0.085, M['letters'], 0, 0, 0, 0.002)
            mk.merge(t, (s * 0.0955, -0.12, 1.13), -s * math.pi / 2)


@kit
def wheelie(mk: Mesh, M: Any, c: Any = 0) -> None:
    """240 l bin on two wheels, its handle at the back (-Y)"""
    from meshkit import rounded

    m = [M['cont_body'], M['igloo'][1], M['cont_lid'][1]][c]
    l = M['cont_lid'][[2, 0, 1][c]]
    n = (4, 2, 1)[mk.lod]
    near = mk.lod == 0

    def R(a, b, z, y=0.0, r=0.05):
        return rounded(a, b, r, z, n, 0, y)

    mk.skin(
        [
            R(0.205, 0.215, 0.03, 0.03),
            R(0.215, 0.23, 0.06, 0.025),
            R(0.255, 0.30, 0.93, 0),
            R(0.258, 0.303, 0.94, 0),
            R(0.285, 0.33, 0.945, 0),
            R(0.285, 0.33, 0.975, 0),
        ],
        m,
        crease=0.7,
    )
    mk.skin(
        [
            R(0.292, 0.335, 0.972, 0.005),
            R(0.292, 0.335, 0.992, 0.005),
            R(0.270, 0.31, 1.03, 0),
            R(0.21, 0.24, 1.052, -0.01),
            R(0.10, 0.12, 1.060, -0.02),
        ]
        if near
        else [R(0.29, 0.335, 0.972, 0.005), R(0.29, 0.335, 0.992, 0.005), R(0.21, 0.24, 1.052, -0.01)],
        l,
        crease=1.0,
    )
    if mk.lod == 2:
        return
    mk.tube([(-0.23, -0.30, 0.955), (-0.23, -0.385, 0.985), (0.23, -0.385, 0.985), (0.23, -0.30, 0.955)], 0.017, m, 8)
    [mk.box(x - 0.035, x + 0.035, -0.37, -0.30, 0.965, 1.02, l, 0.008) for x in (-0.13, 0.13)]
    mk.box(-0.12, 0.12, 0.325, 0.36, 0.985, 1.005, l, 0.006)
    mk.tube([(-0.26, -0.235, 0.10), (0.26, -0.235, 0.10)], 0.012, M['steel'], 6)
    for x in (-0.245, 0.245):
        mk.tube([(x - 0.024, -0.235, 0.10), (x + 0.024, -0.235, 0.10)], 0.10, M['rubber'], 18)
        mk.tube([(x - 0.027, -0.235, 0.10), (x + 0.027, -0.235, 0.10)], 0.055, M['plastic_dark'], 10)
    if near:
        for s in (-1, 1):
            mk.prism(
                [(s * 0.222 + s * 0.0, 0.10), (s * 0.247, 0.72), (s * 0.262, 0.72), (s * 0.240, 0.10)], -0.10, -0.06, m
            )
            mk.prism([(s * 0.222, 0.10), (s * 0.247, 0.72), (s * 0.262, 0.72), (s * 0.240, 0.10)], 0.10, 0.14, m)
        mk.card((0.10, 0.288, 0.76), (-0.10, 0.288, 0.76), (-0.10, 0.296, 0.86), (0.10, 0.296, 0.86), M['frame'][0])


# ======================================================================== village
@kit
def drystone(mk: Mesh, M: dict, L: float = 1.0, st: int = 0) -> None:
    """rubble wall, one metre"""
    rnd = random.Random(st * 7 + 3)
    w = M['wall'][20 if st == 0 else 19]
    h = 0.95 if st == 0 else 1.15
    mk.prism([(-0.24, -0.3), (0.24, -0.3), (0.17, h), (-0.17, h)], -L / 2, L / 2, w, 'yz')
    n = 6 if mk.lod == 0 else 3
    for i in range(n if mk.lod < 2 else 0):
        x = -L / 2 + L * i / n
        q = rnd.uniform(0.12, 0.22)
        mk.box(x + 0.008, x + L / n - 0.008, -0.20, 0.20, h - 0.01, h + q, w, 0.03)


@kit
def post_rail(mk: Mesh, M: dict, L: float = 2.0) -> None:
    w = M['fence_wood'][1]
    mk.box(-L / 2 - 0.06, -L / 2 + 0.06, -0.05, 0.05, -0.4, 1.15, w, 0.01)
    for z in (0.35, 0.68, 1.0):
        mk.box(-L / 2, L / 2, 0.03, 0.07, z - 0.05, z + 0.05, w)


@kit
def well(mk: Mesh, M: dict) -> None:
    """stone well with a roof and its bucket"""
    s = M['wall'][20]
    n = 20
    mk.lathe(
        [(1.0, -0.2), (1.0, 0.72), (1.06, 0.74), (1.06, 0.86), (0.70, 0.86), (0.70, 0.15)], 0, 0, s, n, smooth=False
    )
    mk.lathe([(0.70, 0.15), (0.70, 0.2)], 0, 0, M['water'], n, smooth=False)
    t = M['timber']
    for x in (-0.95, 0.95):
        mk.box(x - 0.07, x + 0.07, -0.07, 0.07, 0.8, 2.35, t, 0.01)
        mk.tube([(x, 0, 1.75), (x, 0.55, 2.25)], 0.035, t, 5)
        mk.tube([(x, 0, 1.75), (x, -0.55, 2.25)], 0.035, t, 5)
    for q in (-1, 1):
        mk.prism([(q * 0.95, 2.10), (0, 2.85), (0, 2.95), (q * 0.95, 2.20)], -1.25, 1.25, M['tile'][3], 'yz')
    mk.tube([(-1.1, 0, 1.45), (1.15, 0, 1.45)], 0.06, t, 8)
    mk.tube([(1.15, 0, 1.45), (1.18, 0.22, 1.45), (1.38, 0.22, 1.45)], 0.016, M['iron'], 5)
    mk.tube([(0, 0, 1.42), (0, 0, 0.98)], 0.01, M['rafter'], 4)
    mk.lathe([(0.11, 0.72), (0.14, 0.98), (0.12, 0.98), (0.10, 0.76)], 0, 0, M['steel'], 12)
    [
        mk.tube(
            [
                (x - 0.0, 0.068 * math.cos(k), 1.45 + 0.068 * math.sin(k))
                for x, k in ((-0.2 + 0.4 * i / 40, i * 1.05) for i in range(41))
            ],
            0.010,
            M['rafter'],
            4,
        )
    ] if mk.lod == 0 else None


@kit
def hand_cart(mk: Mesh, M: dict) -> None:
    """wooden cart with two wheels"""
    w = M['fence_wood'][0]
    mk.box(-0.6, 0.6, -1.0, 1.0, 0.62, 0.68, w)
    for x in (-0.6, 0.57):
        mk.box(x, x + 0.03, -1.0, 1.0, 0.68, 1.0, w)
    for y in (-1.0, 0.97):
        mk.box(-0.6, 0.6, y, y + 0.03, 0.68, 1.0, w)
    for x in (-0.45, 0.45):
        mk.tube([(x, -1.0, 0.64), (x, -2.1, 0.72)], 0.028, w, 5)
    for s in (-1, 1):
        x = s * 0.72
        n = 20
        mk.tube(
            [(x, 0.48 * math.cos(k * math.tau / n), 0.50 + 0.48 * math.sin(k * math.tau / n)) for k in range(n)],
            0.035,
            M['timber'],
            6,
            closed=True,
        )
        for k in range(8):
            a = k * math.pi / 4
            mk.tube([(x, 0, 0.5), (x, 0.47 * math.cos(a), 0.5 + 0.47 * math.sin(a))], 0.018, M['timber'], 4)
    mk.tube([(-0.78, 0, 0.5), (0.78, 0, 0.5)], 0.035, M['iron'], 6)
    mk.tube([(0, 0.9, 0), (0, 0.85, 0.62)], 0.025, w, 5)
    from nature_kits import tuft

    rnd = random.Random(1)
    for i in range(5):
        tuft(mk, M, rnd.uniform(-0.35, 0.35), -0.7 + i * 0.35, 0.68, 0.6, rnd, 'birch')
    for i in range(26 if mk.lod == 0 else 8):
        mk.lathe(
            [(0.015, 0), (0.055, 0.03), (0.03, 0.05)],
            rnd.uniform(-0.5, 0.5),
            rnd.uniform(-0.9, 0.9),
            M['petal'][i % 5],
            7,
            z=rnd.uniform(1.0, 1.22),
        )


@kit
def trough(mk: Mesh, M: dict) -> None:
    s = M['wall'][20]
    [
        mk.box(*q, 0, 0.55, s, 0.02)
        for q in (
            (-0.9, 0.9, -0.32, -0.22),
            (-0.9, 0.9, 0.22, 0.32),
            (-0.9, -0.78, -0.22, 0.22),
            (0.78, 0.9, -0.22, 0.22),
        )
    ]
    mk.box(-0.78, 0.78, -0.22, 0.22, 0, 0.46, M['water'])


@kit
def gravestone(mk: Mesh, M: dict, st: int = 0) -> None:
    """headstone, cross or slab (st)"""
    m = M['wall'][[19, 29, 20][st]]
    if st == 2:
        mk.box(-0.09, 0.09, -0.07, 0.07, 0, 1.25, m, 0.015)
        mk.box(-0.36, 0.36, -0.07, 0.07, 0.78, 0.96, m, 0.015)
        mk.box(-0.28, 0.28, -0.2, 0.2, -0.1, 0.14, m, 0.02)
        return
    n = 10
    P = [(-0.30, -0.1), (0.30, -0.1)] + (
        [(0.30 * math.cos(k * math.pi / n), 0.72 + 0.30 * math.sin(k * math.pi / n)) for k in range(n + 1)]
        if st == 0
        else [(0.30, 0.80), (0, 0.98), (-0.30, 0.80)]
    )
    mk.prism(P, -0.06, 0.06, m)
    mk.box(-0.38, 0.38, -0.14, 0.14, -0.1, 0.08, m, 0.015)


@kit
def wood_pile(mk: Mesh, M: dict) -> None:
    """split logs against a wall (y 0), under a little roof"""
    rnd = random.Random(4)
    w = M['fence_wood'][1]
    for x in (-0.9, 0.9):
        mk.box(x - 0.04, x + 0.04, 0.04, 0.12, 0, 1.45, w)
        mk.box(x - 0.04, x + 0.04, 0.44, 0.52, 0, 1.3, w)
    mk.prism([(0.0, 1.5), (0.68, 1.25), (0.68, 1.30), (0.0, 1.55)], -1.05, 1.05, M['top'][3], 'yz')
    if mk.lod == 2:
        mk.box(-0.85, 0.85, 0.06, 0.50, 0.05, 1.1, M['bark_world']['oak'])
        return
    z = 0.12
    for j in range(9):
        for i in range(14):
            x = -0.78 + i * 0.12 + (0.06 if j % 2 else 0)
            r = rnd.uniform(0.05, 0.062)
            y1 = 0.48 + rnd.uniform(0, 0.05)
            n = 7 if mk.lod == 0 else 4
            loft(
                mk,
                [
                    [(x + r * math.cos(k * math.tau / n), y, z + r * math.sin(k * math.tau / n)) for k in range(n)]
                    for y in (0.08, y1)
                ],
                M['bark_world']['oak'],
                caps=False,
            )
            mk.add(
                [(x + r * math.cos(k * math.tau / n), y1, z + r * math.sin(k * math.tau / n)) for k in range(n)],
                [tuple(reversed(range(n)))],
                M['rafter'],
                closed=False,
            )
        z += 0.108


@kit
def hay_bale(mk, M, st=0):
    """st 0: round bale on its side, 1: small square one with its strings"""
    rnd = random.Random(st + 3)
    S = M['straw']
    near = mk.lod == 0

    def wisps(n, on):
        """loose stalks that stand out of the bale"""
        for _ in range(n if near else 0):
            p, d = on()
            a = [rnd.uniform(-1, 1) for _ in range(3)]
            l = rnd.uniform(0.05, 0.13)
            e = tuple(p[i] + d[i] * l * 0.45 + a[i] * l * 0.7 for i in range(3))
            w = 0.004
            if e[2] > 0.005:
                mk.add(
                    [(p[0] - w, p[1], p[2]), (p[0] + w, p[1] + w, p[2]), e],
                    [(0, 1, 2)],
                    S,
                    closed=False,
                    normals=[d] * 3,
                    smooth=True,
                )

    if st:
        n = (5, 2, 1)[mk.lod]
        from meshkit import rounded

        J = [-0.65, -0.60, -0.42, -0.27, -0.25, -0.23, -0.08, 0.08, 0.23, 0.25, 0.27, 0.42, 0.60, 0.65]
        J = J if near else [-0.65, -0.6, 0.6, 0.65]

        def ring(x):
            g = 0.045 if abs(x) > 0.64 else 0.012 if abs(x) in (0.25,) else 0.0
            q = 0.012 * math.sin(x * 9)
            return [
                (x, y + rnd.uniform(-0.006, 0.006) * near, 0.30 + z + rnd.uniform(-0.006, 0.006) * near)
                for y, z, _ in rounded(0.345 - g + q, 0.30 - g, 0.07, 0, n)
            ]

        mk.skin([ring(x) for x in J], S, crease=1.1)
        for x in (-0.25, 0.25) if mk.lod < 2 else ():
            mk.tube(
                [(x, y, 0.30 + z) for y, z, _ in rounded(0.338, 0.293, 0.06, 0, 3)], 0.004, M['clay'], 4, closed=True
            )

        def on():
            x = rnd.uniform(-0.62, 0.62)
            k = rnd.randrange(3)
            return (
                ((x, rnd.uniform(-0.33, 0.33), 0.60), (0, 0, 1))
                if k == 0
                else ((x, (k * 2 - 3) * 0.345, rnd.uniform(0.05, 0.55)), (0, k * 2 - 3, 0))
            )

        wisps(170, on)
        return
    r = 0.72
    n = (32, 14, 8)[mk.lod]
    wob = [1 + rnd.uniform(-0.012, 0.012) * near for _ in range(n)]

    def O(x, q):
        return [
            (x, q * wob[i] * math.cos(i * math.tau / n), r * 0.985 + q * wob[i] * math.sin(i * math.tau / n))
            for i in range(n)
        ]

    mk.skin(
        [
            O(-0.58, 0.10),
            O(-0.60, 0.40),
            O(-0.61, 0.62),
            O(-0.58, 0.70),
            O(-0.52, r),
            O(0, r * 1.004),
            O(0.52, r),
            O(0.58, 0.70),
            O(0.61, 0.62),
            O(0.60, 0.40),
            O(0.58, 0.10),
        ]
        if mk.lod < 2
        else [O(-0.6, r), O(0.6, r)],
        S,
        crease=1.0,
    )
    if near:  # rolled up: a spiral on both ends, net around it
        for s in (-1, 1):
            mk.tube(
                [
                    (s * (0.604 + 0.010 * (q < 0.6)), q * math.cos(a), r * 0.985 + q * math.sin(a))
                    for a, q in ((i * 0.42, 0.06 + 0.60 * i / 75) for i in range(76))
                ],
                0.010,
                S,
                4,
            )

    def on():
        a = rnd.uniform(0, math.tau)
        if rnd.random() < 0.5:
            return (rnd.uniform(-0.5, 0.5), r * math.cos(a), r * 0.985 + r * math.sin(a)), (0, math.cos(a), math.sin(a))
        q = rnd.uniform(0.05, 0.66)
        s = rnd.choice([-1, 1])
        return (s * 0.605, q * math.cos(a), r * 0.985 + q * math.sin(a)), (s, 0, 0)

    wisps(260, on)


@kit
def sheep(mk: Any, M: Any, seed: int = 0) -> None:
    """a sheep that grazes or looks up"""
    rnd = random.Random(seed)
    g = seed % 2
    f, W = M['hide'], M['wool']
    near = mk.lod == 0
    n = (22, 10, 6)[mk.lod]
    B = [
        (-0.52, 0.60, 0.05, 0.06),
        (-0.49, 0.61, 0.13, 0.15),
        (-0.42, 0.62, 0.19, 0.22),
        (-0.28, 0.625, 0.235, 0.255),
        (-0.08, 0.61, 0.25, 0.27),
        (0.12, 0.60, 0.245, 0.265),
        (0.28, 0.62, 0.215, 0.24),
        (0.38, 0.66, 0.165, 0.20),
        (0.46, 0.72, 0.12, 0.145),
        (0.50, 0.75, 0.07, 0.08),
    ]  # y, z, half width, half height
    B = B if near else B[::3] + B[-1:] if mk.lod == 1 else [B[0], B[3], B[6], B[9]]
    k = 0.055 if near else 0

    def ring(j, y, z, a, b):
        return [
            (
                (a + k * bump(j, i) * min(1, a * 6)) * math.cos(t) * (1 + 0.06 * math.cos(2 * t)),
                y + k * 0.4 * bump(j + 9, i),
                z + (b + k * bump(j, i) * min(1, a * 6)) * math.sin(t),
            )
            for i in range(n)
            for t in [i * math.tau / n]
        ]

    H = {}

    def bump(j, i):
        return H.setdefault((j, i % n), rnd.uniform(-0.55, 0.55))

    if near:
        B = [tuple(p + (q - p) * t for p, q in zip(a, b)) for a, b in zip(B, B[1:]) for t in (0, 0.5)] + [B[-1]]
    mk.skin([ring(j, *b) for j, b in enumerate(B)], W, crease=2.0)
    A = (0, 0.44, 0.74)
    E = (0, 0.66, 0.25) if g else (0, 0.70, 0.93)
    d = [e - a for a, e in zip(A, E)]
    m = (12, 8, 5)[mk.lod]  # neck and head
    mk.tube([A, tuple(a + 0.55 * q for a, q in zip(A, d))], 0.105 if near else 0.10, W, 12)
    pitch = -1.05 if g else -0.42
    c, s = math.cos(pitch), math.sin(pitch)

    def hd(u, v, x):
        return (x, E[1] + u * c - v * s, E[2] + u * s + v * c)  # along the nose, up, across

    HEAD = [
        (-0.13, 0.0, 0.055, 0.060),
        (-0.09, 0.005, 0.073, 0.082),
        (-0.02, 0.0, 0.074, 0.085),
        (0.05, -0.012, 0.058, 0.066),
        (0.12, -0.022, 0.043, 0.050),
        (0.165, -0.026, 0.038, 0.040),
        (0.180, -0.028, 0.020, 0.022),
    ]
    HEAD = HEAD if near else HEAD[::2]
    mk.skin(
        [
            [hd(u, v + b * math.sin(i * math.tau / m), a * math.cos(i * math.tau / m)) for i in range(m)]
            for u, v, a, b in HEAD
        ],
        f,
        crease=1.6,
    )
    if mk.lod < 2:
        for q in (-1, 1):
            mk.skin(
                [
                    [
                        hd(-0.075 + e * w, 0.045 + o * 0.35 - o * o * 0.9, q * (0.06 + o))
                        for e, w in ((-1, 0.016), (0, 0.026), (1, 0.016), (0, -0.010))
                    ]
                    for o in (0, 0.05, 0.10)
                ]
                + [[hd(-0.075, 0.045, q * 0.185)] * 4],
                f,
                crease=1.2,
            )  # ears
        if near:
            mk.lathe(
                [(0.002, -0.02), (0.055, -0.005), (0.045, 0.03), (0.002, 0.05)],
                hd(-0.09, 0.09, 0)[0],
                hd(-0.09, 0.09, 0)[1],
                W,
                10,
                z=hd(-0.09, 0.09, 0)[2],
            )
            for q in (-1, 1):
                e = hd(-0.005, 0.028, q * 0.069)
                mk.lathe([(0.002, -0.009), (0.010, 0), (0.002, 0.009)], *e[:2], M['petal'][3], 6, z=e[2])
    for _i, (x, y) in enumerate(((-0.115, -0.30), (0.115, -0.27), (-0.11, 0.25), (0.11, 0.29))):
        b = -0.03 if y < 0 else 0.0
        P = [(x, y, 0.47), (x, y + b, 0.27), (x, y + b * 0.4, 0.07), (x, y + 0.01, 0.035)]
        r = (0.052, 0.027, 0.022, 0.030)
        if mk.lod == 2:
            mk.box(x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0, 0.45, f)
            continue
        q = 8 if near else 5
        mk.skin(
            [
                [(p[0] + e * math.cos(t), p[1] + e * math.sin(t), p[2]) for t in (o * math.tau / q for o in range(q))]
                for p, e in zip(P + [(x, y + 0.015, 0)], r + (0.034,))
            ],
            f,
            crease=1.0,
        )
        if near:
            mk.lathe([(0.05, 0.34), (0.085, 0.40), (0.095, 0.50), (0.07, 0.58)], x * 0.95, y, W, 10)


# ======================================================================== industry
@kit
def container(mk: Mesh, M: dict, c: int = 0, seed: int = 0) -> None:
    """20-foot container, 6.06 x 2.44 x 2.59, length along X"""
    m = M['container'][c]
    a, b, h = 3.03, 1.22, 2.59
    t = 0.09
    for x in (-a, a - t):
        for y in (-b, b - t):
            mk.box(x, x + t, y, y + t, 0, h, m)
    for z in (0, h - t):
        for y in (-b, b - t):
            mk.box(-a, a, y, y + t, z, z + t, m)
        for x in (-a, a - t):
            mk.box(x, x + t, -b, b, z, z + t, m)
    n = 22 if mk.lod == 0 else 1
    for s in (-1, 1):
        if n == 1:
            mk.box(-a + t, a - t, s * (b - 0.05), s * (b - 0.02), t, h - t, m)
            continue
        P = []
        for i in range(n):  # corrugated sides
            x, q = -a + t + (2 * a - 2 * t) * i / n, (2 * a - 2 * t) / n
            P += [(x, b - 0.015), (x + q * 0.35, b - 0.015), (x + q * 0.5, b - 0.055), (x + q * 0.85, b - 0.055)]
        P.append((a - t, b - 0.015))
        vs = [(x, s * y, z) for z in (t, h - t) for x, y in P]
        k = len(P)
        mk.add(
            vs,
            [(i, i + 1, k + i + 1, k + i) if s < 0 else (k + i, k + i + 1, i + 1, i) for i in range(k - 1)],
            m,
            closed=False,
        )
    mk.box(-a + t, a - t, -b + t, b - t, h - 0.06, h - 0.03, m)
    mk.box(-a + 0.02, -a + 0.05, -b + t, b - t, t, h - t, m)
    mk.box(a - 0.06, a - 0.02, -b + t, b - t, t, h - t, m)
    for y in (-0.85, -0.35, 0.35, 0.85):
        mk.tube([(a + 0.015, y, 0.1), (a + 0.015, y, h - 0.1)], 0.02, M['steel'], 5)
        mk.box(a, a + 0.05, y - 0.12, y + 0.02, 1.0, 1.05, M['steel'])
    mk.box(a - 0.02, a + 0.0, -0.008, 0.008, t, h - t, M['plastic_dark'])


@kit
def chimney_stack(mk: Mesh, M: dict, h: float = 24.0) -> None:
    """brick chimney of a factory"""
    n = 28 if mk.lod == 0 else 14
    b = M['wall'][26]
    mk.lathe(
        [
            (1.75, -0.2),
            (1.75, 1.6),
            (1.55, 1.9),
            (0.95, h - 1.4),
            (1.08, h - 1.0),
            (1.12, h - 0.4),
            (1.0, h),
            (0.75, h),
        ],
        0,
        0,
        b,
        n,
    )
    mk.lathe([(0.72, h + 0.01), (0, h + 0.012)], 0, 0, M['flue'], 8)
    for z in (h * 0.3, h * 0.5, h * 0.7, h * 0.88):
        r = 1.55 + (0.95 - 1.55) * (z - 1.9) / (h - 3.3) + 0.015
        mk.lathe([(r + 0.015, z), (r + 0.02, z + 0.10)], 0, 0, M['iron'], n)
    if mk.lod < 2:
        for i in range(int((h - 4) / 0.5)):
            z = 2.6 + i * 0.5
            r = 1.55 - 0.6 * (z - 1.9) / (h - 3.3)
            mk.box(-0.18, 0.18, r, r + 0.16, z, z + 0.03, M['iron'])


@kit
def silo(mk: Mesh, M: dict, r: float = 2.4, h: float = 10.0, st: int = 0) -> None:
    """round silo on legs, of steel or painted"""
    m = M['tank'] if st == 0 else M['frame'][0]
    n = 30 if mk.lod == 0 else 14
    f = M['steel']
    for k in range(6):
        a = k * math.tau / 6
        mk.tube(
            [(r * 0.9 * math.cos(a), r * 0.9 * math.sin(a), 0), (r * 0.9 * math.cos(a), r * 0.9 * math.sin(a), 2.6)],
            0.10,
            f,
            8,
        )
    mk.lathe(
        [(0.35, 1.1), (r, 2.7), (r, h), (r * 0.55, h + r * 0.42), (0.3, h + r * 0.52), (0.3, h + r * 0.62)], 0, 0, m, n
    )
    for i in range(1, 5 if mk.lod < 2 else 0):
        z = 2.7 + (h - 2.7) * i / 5
        mk.lathe([(r + 0.012, z - 0.03), (r + 0.03, z), (r + 0.012, z + 0.03)], 0, 0, m, n)
    mk.lathe([(0.18, 0), (0.18, 1.15)], 0, 0, f, 10)
    y = r + 0.22
    if mk.lod < 2:
        for x in (-0.22, 0.22):
            mk.tube([(x, y, 0.3), (x, y, h + 0.9)], 0.022, M['machine_yellow'], 5)
        for i in range(int(h / 0.33)):
            mk.box(-0.22, 0.22, y - 0.012, y + 0.012, 0.4 + i * 0.33, 0.425 + i * 0.33, M['machine_yellow'])
        mk.tube(
            [
                (r * 0.8 * math.cos(k * math.tau / 16), r * 0.8 * math.sin(k * math.tau / 16), h + 0.95)
                for k in range(16)
            ],
            0.022,
            M['machine_yellow'],
            5,
            closed=True,
        )
        [
            mk.tube(
                [
                    (r * 0.8 * math.cos(a), r * 0.8 * math.sin(a), h + r * 0.1),
                    (r * 0.8 * math.cos(a), r * 0.8 * math.sin(a), h + 0.95),
                ],
                0.018,
                M['machine_yellow'],
                4,
            )
            for a in (k * math.tau / 8 for k in range(8))
        ]


@kit
def pallets(mk: Mesh, M: dict, seed: int = 0) -> None:
    """stack of pallets, or a pallet with wrapped boxes"""
    w = M['fence_wood'][0]

    def pal(z):
        for i in range(5 if mk.lod < 2 else 1):
            y = -0.4 + i * 0.2 if mk.lod < 2 else 0
            q = 0.05 if mk.lod < 2 else 0.4
            mk.box(-0.6, 0.6, y - q, y + q, z + 0.12, z + 0.142, w)
        for x in (-0.52, 0, 0.52):
            mk.box(x - 0.05, x + 0.05, -0.4, 0.4, z, z + 0.12, w)

    if seed % 2:
        [pal(i * 0.145) for i in range(3 + seed * 2)]
    else:
        pal(0)
        for i in range(2):
            for j in range(2):
                for k in range(3):
                    mk.box(
                        -0.57 + i * 0.58,
                        -0.02 + i * 0.58,
                        -0.38 + j * 0.39,
                        -0.01 + j * 0.39,
                        0.145 + k * 0.38,
                        0.515 + k * 0.38,
                        M['rafter'],
                        0.008,
                    )


@kit
def drums(mk: Mesh, M: dict, seed: int = 0) -> None:
    """200 l steel drums"""
    m = [
        M['door_col'][1],
        M['door_col'][0],
        M['container_steel'] if 'container_steel' in M else M['machine_yellow'],
        M['frame'][3],
    ]
    for i, (x, y) in enumerate(((-0.32, -0.3), (0.32, -0.28), (-0.3, 0.32), (0.33, 0.34))):
        c = m[(seed + i) % 4]
        mk.lathe(
            [
                (0.278, 0),
                (0.292, 0.004),
                (0.292, 0.016),
                (0.283, 0.026),
                (0.283, 0.28),
                (0.294, 0.295),
                (0.294, 0.305),
                (0.283, 0.32),
                (0.283, 0.56),
                (0.294, 0.575),
                (0.294, 0.585),
                (0.283, 0.60),
                (0.283, 0.852),
                (0.292, 0.862),
                (0.292, 0.874),
                (0.280, 0.876),
                (0.274, 0.862),
                (0.004, 0.860),
            ],
            x,
            y,
            c,
            28,
        )
        if mk.lod == 0:
            a = seed + i * 1.7
            for q, r in ((a, 0.030), (a + math.pi, 0.018)):
                mk.lathe(
                    [(r * 1.3, 0.861), (r * 1.3, 0.866), (r, 0.868), (r, 0.878), (r * 0.3, 0.879)],
                    x + 0.20 * math.cos(q),
                    y + 0.20 * math.sin(q),
                    M['steel'],
                    10,
                )


@kit
def ibc(mk: Mesh, M: dict, seed: int = 0) -> None:
    """1000 l tank in its cage on a pallet"""
    f = M['steel']
    w = M['frame'][0]
    near = mk.lod == 0
    D = M['plastic_dark']
    mk.pad(-0.575, 0.575, -0.475, 0.475, 0.17, 1.10, 0.10, w, 0.05)
    for x0, x1 in ((-0.60, -0.45), (-0.075, 0.075), (0.45, 0.60)):
        mk.box(x0, x1, -0.5, 0.5, 0, 0.11, D)
    mk.box(-0.6, 0.6, -0.5, 0.5, 0.11, 0.15, D, 0.01)
    r = 0.010
    if mk.lod == 2:
        return
    from meshkit import rounded

    for z in (0.19, 0.42, 0.65, 0.88, 1.13):
        mk.tube(rounded(0.597, 0.497, 0.06, z, 3 if near else 1), r if z != 1.13 else 0.014, f, 6, closed=True)
    for i in range(8 if near else 4):
        x = -0.50 + i * (1.0 / 7 if near else 1.0 / 3)
        [mk.tube([(x, s * 0.497, 0.15), (x, s * 0.497, 1.13)], r, f, 6) for s in (-1, 1)]
    for i in range(6 if near else 3):
        y = -0.38 + i * (0.76 / 5 if near else 0.38)
        [mk.tube([(s * 0.597, y, 0.15), (s * 0.597, y, 1.13)], r, f, 6) for s in (-1, 1)]
    for y in (-0.2, 0.2):
        mk.tube([(-0.59, y, 1.135), (0.59, y, 1.135)], 0.010, f, 6)
    mk.lathe([(0.115, 1.09), (0.115, 1.12), (0.105, 1.145), (0.02, 1.15)], 0, 0, D, 18)
    mk.tube([(0, 0.46, 0.235), (0, 0.56, 0.235)], 0.040, D, 12)
    mk.tube([(0, 0.56, 0.235), (0, 0.60, 0.235)], 0.052, M['sign'][0] if 'sign' in M else D, 12)
    if near:
        mk.box(-0.26, 0.26, 0.494, 0.506, 0.56, 0.86, M['frame'][0], 0.003)
        mk.box(0.0, 0.012, 0.515, 0.55, 0.25, 0.33, M['door_col'][0], 0.002)


@kit
def chainlink(mk: Mesh, M: dict, L: float = 2.5) -> None:
    """one piece of chain-link fence with barbed wire"""
    f = M['steel']
    mk.tube([(-L / 2, 0, -0.2), (-L / 2, 0, 2.05), (-L / 2, 0.28, 2.35)], 0.03, f, 6)
    for z in (0.08, 2.0):
        mk.tube([(-L / 2, 0, z), (L / 2, 0, z)], 0.014, f, 4)
    for q in (0.10, 0.19, 0.28):
        mk.tube([(-L / 2, q, 2.05 + q), (L / 2, q, 2.05 + q)], 0.006, f, 3)
    if mk.lod == 2:
        return
    n = 16 if mk.lod == 0 else 7
    h = 1.92  # diagonal wires
    for s in (-1, 1):
        for i in range(-int(n * h / L), n):
            a = i * L / n
            b = a + h
            z0, z1 = 0.0, h
            if a < 0:
                z0 = -a
                a = 0
            if b > L:
                z1 = h - (b - L)
                b = L
            if z1 - z0 > 0.05:

                def x(u):
                    return s * (u - L / 2)

                mk.tube([(x(a), 0, 0.08 + z0), (x(b), 0, 0.08 + z1)], 0.004, f, 3)


@kit
def gate_post(mk: Mesh, M: dict) -> None:
    mk.box(-0.12, 0.12, -0.12, 0.12, -0.2, 2.3, M['steel'], 0.01)
    mk.box(-0.13, 0.13, -0.13, 0.13, 1.7, 1.95, M['machine_yellow'])


@kit
def flood_mast(mk: Mesh, M: dict, h: float = 9.0) -> None:
    """mast with three floodlights"""
    f = M['steel']
    mk.lathe([(0.16, 0), (0.15, 0.2), (0.07, h)], 0, 0, f, 10)
    mk.box(-0.8, 0.8, -0.05, 0.05, h - 0.05, h + 0.05, f)
    for x in (-0.6, 0, 0.6):
        mk.prism(
            [(0.05, h + 0.05), (0.35, h - 0.1), (0.4, h + 0.1), (0.08, h + 0.28)], x - 0.2, x + 0.2, M['alu_dark'], 'yz'
        )
        mk.card(
            (x + 0.17, 0.362, h - 0.07),
            (x - 0.17, 0.362, h - 0.07),
            (x - 0.17, 0.405, h + 0.09),
            (x + 0.17, 0.405, h + 0.09),
            M['bulb'],
        )


@kit
def pipe_rack(mk: Mesh, M: dict, L: float = 10.0) -> None:
    """frames that carry pipes across a yard"""
    f = M['steel']
    n = max(2, round(L / 3.5))
    for i in range(n + 1):
        x = -L / 2 + L * i / n
        for y in (-0.7, 0.7):
            mk.box(x - 0.08, x + 0.08, y - 0.08, y + 0.08, 0, 4.0, f)
        for z in (3.2, 3.95):
            mk.box(x - 0.07, x + 0.07, -0.8, 0.8, z, z + 0.12, f)
    for y, z, r, m in (
        (-0.5, 3.47, 0.15, 'tank'),
        (-0.1, 3.43, 0.11, 'machine_yellow'),
        (0.25, 3.42, 0.10, 'pipe'),
        (0.55, 3.45, 0.13, 'tank'),
        (-0.4, 4.24, 0.17, 'pipe'),
        (0.2, 4.2, 0.13, 'tank'),
    ):
        mk.tube([(-L / 2 - 0.3, y, z), (L / 2 + 0.3, y, z)], r, M[m], 12)


# ======================================================================== seaside
@kit
def sea(mk: Mesh, M: dict, w: float = 60.0, d: float = 20.0, z: float = 0) -> None:
    """gently swelling water with a line of foam at the +Y edge"""
    nx, ny = (60, 26) if mk.lod == 0 else (24, 10)

    def H(x, y):
        return 0.06 * math.sin(x * 0.7 + y * 0.9) + 0.05 * math.sin(y * 1.7 - x * 0.25) + 0.025 * math.sin(x * 2.3)

    vs = [
        (
            -w / 2 + w * i / nx,
            -d / 2 + d * j / ny,
            z + H(-w / 2 + w * i / nx, -d / 2 + d * j / ny) * min(1, (ny - j) / 4 + 0.2),
        )
        for j in range(ny + 1)
        for i in range(nx + 1)
    ]
    q = nx + 1
    mk.add(
        vs,
        [(j * q + i, j * q + i + 1, (j + 1) * q + i + 1, (j + 1) * q + i) for j in range(ny) for i in range(nx)],
        M['sea'],
        smooth=True,
        closed=False,
    )


@kit
def surf(mk: Mesh, M: dict, w: float = 60.0, amp: float = 1.2, seed: int = 0, z: float = 0.0) -> None:
    """ragged band of foam"""
    rnd = random.Random(seed)
    n = 150 if mk.lod == 0 else 50

    def f(x):
        return amp * (math.sin(x * 0.21 + seed) + 0.4 * math.sin(x * 0.77 + 2 * seed))

    a, b = [], []
    for i in range(n + 1):
        x = -w / 2 + w * i / n
        y = f(x)
        a.append((x, y - rnd.uniform(0.05, 0.26), z))
        b.append((x, y + rnd.uniform(0.05, 0.22), z + 0.015))
    mk.add(a + b, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], M['foam'], smooth=True, closed=False)


@kit
def sea_wall(mk: Mesh, M: dict, L: float = 2.0) -> None:
    s = M['stone']
    mk.box(-L / 2, L / 2, -0.22, 0.22, -1.6, 0.46, M['wall'][31])
    mk.box(-L / 2, L / 2, -0.27, 0.27, 0.46, 0.56, s, 0.012)
    w = M['frame'][0]
    for x in (-L / 2, 0):
        mk.lathe([(0.05, 0.56), (0.03, 0.62), (0.03, 1.05), (0.045, 1.1), (0.02, 1.15)], x, 0, w, 8)
    for z in (0.80, 1.05):
        mk.tube([(-L / 2, 0, z), (L / 2, 0, z)], 0.018, w, 5)


@kit
def beach_steps(mk: Mesh, M: dict, w: float = 3.0, n: int = 7) -> None:
    for i in range(n):
        mk.box(-w / 2, w / 2, 0.32 * i, 0.32 * (i + 1), -1.8, -0.15 * (i + 1), M['stone'], 0.01)
    for x in (-w / 2 - 0.12, w / 2 + 0.12):
        mk.box(x - 0.12, x + 0.12, 0, 0.32 * n, -1.8, 0.1, M['wall'][31])


@kit
def promenade_lamp(mk: Mesh, M: dict) -> None:
    """white lamp post with two round lamps"""
    f = M['frame'][0]
    mk.lathe([(0.16, 0), (0.16, 0.3), (0.08, 0.45), (0.05, 3.8), (0.07, 3.9)], 0, 0, f, 12)
    for s in (-1, 1):
        mk.tube([(0, 0, 3.7), (s * 0.3, 0, 4.0), (s * 0.55, 0, 3.95)], 0.025, f, 6)
        mk.lathe(
            [(0.05, -0.28), (0.17, -0.12), (0.17, 0.02), (0.05, 0.12), (0.02, 0.2)],
            s * 0.55,
            0,
            M['lamp_glass'],
            14,
            z=3.9,
        )


@kit
def beach_set(mk: Mesh, M: dict, c: int = 0) -> None:
    """thatched or cloth parasol with two sun loungers"""
    near = mk.lod == 0
    if c % 3 == 0:
        rnd = random.Random(c)
        n = (28, 14, 8)[mk.lod]
        S = M['straw']
        mk.tube([(0, 0, -0.3), (0, 0, 2.6)], 0.045, M['fence_wood'][0], 10)

        def ring(r, z, w=0.0):
            return [
                (
                    r * (1 + w * rnd.uniform(-0.5, 0.5)) * math.cos(i * math.tau / n),
                    r * (1 + w * rnd.uniform(-0.5, 0.5)) * math.sin(i * math.tau / n),
                    z + w * rnd.uniform(-0.4, 0.4),
                )
                for i in range(n)
            ]

        w = 0.06 if near else 0  # three coats of thatch, each hangs over the one below
        coats = (
            ((1.46, 1.86, 0.84, 2.36), (0.98, 2.16, 0.44, 2.66), (0.56, 2.48, 0.06, 2.92))
            if mk.lod < 2
            else ((1.46, 1.86, 0.06, 2.92),)
        )
        for r0, z0, r1, z1 in coats:
            mk.skin(
                [
                    ring(r0 - 0.10, z0 + 0.02),
                    ring(r0, z0, w),
                    ring(r0 + 0.01, z0 + 0.08, w * 0.5),
                    ring((r0 + r1) / 2, (z0 + z1) / 2 + 0.07, w * 0.3),
                    ring(r1, z1),
                ],
                S,
                caps='last',
                crease=1.2,
                closed=False,
            )
        if near:
            for k in range(8):
                a = k * math.tau / 8
                mk.tube(
                    [(0.05 * math.cos(a), 0.05 * math.sin(a), 2.62), (1.36 * math.cos(a), 1.36 * math.sin(a), 1.90)],
                    0.014,
                    M['fence_wood'][0],
                    5,
                )
            for k in range(150):  # loose ends along the rim
                a = k * math.tau / 150 + rnd.uniform(-0.02, 0.02)
                q, l = 1.45 + rnd.uniform(-0.03, 0.02), rnd.uniform(0.06, 0.20)
                C, D = math.cos(a), math.sin(a)
                e = 0.016
                mk.add(
                    [
                        (q * C - e * D, q * D + e * C, 1.90),
                        (q * C + e * D, q * D - e * C, 1.90),
                        ((q + 0.02) * C, (q + 0.02) * D, 1.90 - l),
                    ],
                    [(0, 1, 2)],
                    S,
                    closed=False,
                )
    else:
        mk.tube([(0, 0, -0.3), (0, 0, 2.42)], 0.020, M['frame'][0], 8)
        mk.lathe([(0.03, 2.40), (0.022, 2.44), (0.002, 2.48)], 0, 0, M['frame'][0], 8)
        n = 8
        q = 3 if near else 1
        V = (0, 0.25, 0.5, 0.75, 1) if near else (0, 0.5, 1)

        def P(u, a, d):
            return (
                1.25 * u * math.cos(a) * d,
                1.25 * u * math.sin(a) * d,
                2.42 - 0.46 * u**1.6 - (1 - d) * 0.55 * u,
            )

        for k in range(n):  # one gore after the other, drawn in between the ribs
            m = M['cloth'][[0, 2, 1][c % 3] if k % 2 else 0]
            A = [(k + j / q) * math.tau / n for j in range(q + 1)]
            d = [1 - 0.055 * math.sin(math.pi * j / q) for j in range(q + 1)]
            row = [P(u, a, e) for u in V for a, e in zip(A, d)]
            g = q + 1
            fs = [
                (j * g + i, j * g + i + 1, (j + 1) * g + i + 1, (j + 1) * g + i)[::-1]
                for j in range(len(V) - 1)
                for i in range(q)
            ]
            mk.add(row, fs, m, closed=False, crease=0.9)
            if mk.lod < 2:
                rim = row[-g:]
                mk.add(
                    rim + [(x, y, z - 0.11) for x, y, z in rim],
                    [(i, i + 1, g + i + 1, g + i)[::-1] for i in range(q)],
                    m,
                    closed=False,
                )  # valance
            if near:
                a = k * math.tau / n
                mk.tube([P(u, a, 1)[:2] + (P(u, a, 1)[2] - 0.008,) for u in V], 0.006, M['frame'][0], 4)
                mk.tube([(0, 0, 1.98), P(0.55, a, 1)], 0.005, M['frame'][0], 4)
    for s in (-1, 1):
        lounger(mk, M, s * 0.75, 0.2, 1 + 2 * c)


@kit
def towel_spot(mk: Mesh, M: dict, c: int = 0, seed: int = 0) -> None:
    """a towel on the sand with a cool box or a ball"""
    from street_kits import _cloth

    near = mk.lod == 0
    nx = (10, 2, 1)[mk.lod]
    rnd = random.Random(seed + c * 7)
    ph = [rnd.uniform(0, 6.28) for _ in range(4)]

    def h(x, y):
        return (
            0.016
            + 0.010 * math.sin(3.1 * x + 2.2 * y + ph[0])
            + 0.008 * math.sin(7 * y - 2 * x + ph[1])
            + (0.012 * math.sin(11 * x + ph[2]) if near else 0) * abs(y)
        )

    V = (
        [j / 20 for j in range(21)]
        if near
        else [0, 0.05, 0.1, 0.15, 0.2, 0.45, 0.55, 0.8, 0.85, 0.9, 0.95, 1]
        if mk.lod == 1
        else [0, 0.5, 1]
    )
    ny = len(V) - 1
    Y = [-0.9 + 1.8 * v for v in V]
    g = [
        [
            (-0.45 + 0.9 * i / nx + 0.012 * math.sin(4 * y + ph[3]), y, max(0.006, h(-0.45 + 0.9 * i / nx, y)))
            for i in range(nx + 1)
        ]
        for y in Y
    ]
    a, b = M['cloth'][c % 6], M['cloth'][0] if c % 6 else M['cloth'][1]
    for j in range(ny):
        t = (V[j] + V[j + 1]) / 2
        _cloth(mk, g[j : j + 2], b if mk.lod < 2 and int(t * 20) in (1, 3, 9, 10, 16, 18) else a)
    if seed % 2:
        m = M['cloth'][(c + 2) % 6]
        mk.pad(0.65, 1.05, 0.30, 0.60, 0, 0.27, 0.05, m, 0.0, 4, top=(-0.015, -0.015))
        mk.pad(0.625, 1.075, 0.275, 0.625, 0.272, 0.33, 0.06, M['frame'][0], 0.02, 4)
        mk.tube(
            [
                (0.655, 0.45, 0.24),
                (0.625, 0.45, 0.36),
                (0.66, 0.45, 0.42),
                (1.04, 0.45, 0.42),
                (1.075, 0.45, 0.36),
                (1.045, 0.45, 0.24),
            ],
            0.012,
            M['frame'][0],
            6,
        )
    else:  # beach ball of six gores
        r, n, k = 0.17, (18, 12, 6)[mk.lod], (10, 6, 4)[mk.lod]
        for q in range(6):
            A = [(q + i / (n // 6)) * math.tau / 6 for i in range(n // 6 + 1)]
            w = len(A)
            vs = [
                (0.75 + r * math.sin(t) * math.cos(a), -0.4 + r * math.sin(t) * math.sin(a), r - r * math.cos(t))
                for t in (math.pi * j / k for j in range(k + 1))
                for a in A
            ]
            N = [((x - 0.75) / r, (y + 0.4) / r, (z - r) / r) for x, y, z in vs]
            mk.add(
                vs,
                [
                    (j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i)
                    for j in range(k)
                    for i in range(w - 1)
                ],
                [M['cloth'][2], M['frame'][0], M['cloth'][1], M['frame'][0], M['cloth'][5], M['frame'][0]][q],
                closed=False,
                normals=N,
                smooth=True,
            )


@kit
def lifeguard(mk: Mesh, M: dict) -> None:
    """wooden tower of the lifeguards"""
    w = M['frame'][0]
    r = M['sign'][0]
    for x in (-0.8, 0.8):
        for y in (-0.7, 0.7):
            mk.tube([(x * 1.25, y * 1.25, -0.2), (x, y, 2.2)], 0.055, w, 6)
    mk.box(-1.0, 1.0, -0.9, 0.9, 2.2, 2.3, M['deck'])
    [mk.box(x - 0.04, x + 0.04, y - 0.04, y + 0.04, 2.3, 4.1, w) for x in (-0.9, 0.9) for y in (-0.8, 0.8)]
    for z in (2.75, 3.15):
        mk.tube([(-0.9, 0.8, z), (-0.9, -0.8, z), (0.9, -0.8, z), (0.9, 0.8, z)], 0.022, w, 5)
    for s in (-1, 1):
        mk.prism([(s * 1.2, 4.0), (0, 4.6), (0, 4.68), (s * 1.2, 4.08)], -1.1, 1.1, r)
    for x in (-0.3, 0.3):
        mk.tube([(x, 1.75, 0), (x, 0.9, 2.3)], 0.03, w, 5)
    for i in range(6):
        t = (i + 0.5) / 6
        mk.box(-0.3, 0.3, 1.75 - 0.85 * t - 0.03, 1.75 - 0.85 * t + 0.03, 2.3 * t - 0.015, 2.3 * t + 0.015, w)
    mk.box(-0.3, 0.3, -0.5, -0.05, 2.72, 2.78, r)
    mk.box(-0.3, 0.3, -0.55, -0.5, 2.78, 3.4, r)
    mk.tube([(0.9, -0.8, 4.1), (0.9, -0.8, 5.7)], 0.02, w, 5)
    g = [[(0.92 + 0.8 * i / 4, -0.8 + 0.06 * math.sin(i), z) for i in range(5)] for z in (5.1, 5.65)]
    _cloth(mk, g, M['cloth'][5])
    n = 16
    mk.tube(
        [(-0.55 + 0.26 * math.cos(k * math.tau / n), 0.86, 2.95 + 0.26 * math.sin(k * math.tau / n)) for k in range(n)],
        0.055,
        r,
        6,
        closed=True,
    )


@kit
def beach_bar(mk: Mesh, M: dict, name: str = 'LA OLA') -> None:
    """wooden bar on the beach with its thatched roof and name"""
    w = M['deck']
    t = M['fence_wood'][0]
    mk.box(-3.4, 3.4, -2.6, 2.6, -0.4, 0.16, w)
    a, b = 2.3, 1.5
    for x in (-a, a):
        for y in (-b, b):
            mk.tube([(x, y, 0.1), (x, y, 2.75)], 0.07, t, 8)
    for q in ((-a, a, b - 0.1, b + 0.05), (-a, -a + 0.1, -b, b), (a - 0.1, a, -b, b)):
        mk.box(*q, 0.16, 1.15, w)
    mk.box(-a - 0.12, a + 0.12, b - 0.2, b + 0.25, 1.15, 1.21, t, 0.01)
    mk.box(-a, a, -b - 0.05, -b + 0.05, 0.16, 2.6, w)
    mk.card(
        (a - 0.3, -b + 0.06, 1.2),
        (-a + 0.3, -b + 0.06, 1.2),
        (-a + 0.3, -b + 0.06, 2.2),
        (a - 0.3, -b + 0.06, 2.2),
        M['display'][4],
    )

    def R(k, z):
        return [(-(a + k), -(b + k), z), (a + k, -(b + k), z), (a + k, b + k, z), (-(a + k), b + k, z)]

    loft(mk, [R(0.75, 2.35), R(0.78, 2.62), R(-0.4, 3.6), R(-1.2, 3.95)], M['straw'], smooth=False)
    mk.box(-1.3, 1.3, b + 0.62, b + 0.68, 2.45, 2.95, t, 0.01)
    mk.text(name, 0.36, M['letters'], 0, b + 0.68, 2.7, 0.03, 2.3)
    for x in (-1.6, -0.55, 0.55, 1.6):
        mk.lathe([(0.19, 0.84), (0.20, 0.88), (0.17, 0.90)], x, b + 0.7, t, 12)
        mk.tube([(x, b + 0.7, 0.16), (x, b + 0.7, 0.85)], 0.028, M['steel'], 6)
        mk.lathe([(0.18, 0.16), (0.17, 0.185)], x, b + 0.7, M['steel'], 12)


@kit
def barrel(mk: Mesh, M: dict) -> None:
    """oak barrel with bowed staves, hoops and a bung"""
    w = M['fence_wood'][0]
    n = (24, 12, 8)[mk.lod]

    def R(z):
        return 0.245 + 0.080 * (1 - ((z - 0.45) / 0.45) ** 2)

    near = mk.lod == 0
    Z = (0, 0.06, 0.16, 0.30, 0.45, 0.60, 0.74, 0.84, 0.90) if near else (0, 0.2, 0.45, 0.7, 0.90)

    def ring(q, z):
        return [(q * math.cos(i * math.tau / n), q * math.sin(i * math.tau / n), z) for i in range(n)]

    mk.skin([ring(R(z), z) for z in Z] + [ring(0.225, 0.90), ring(0.222, 0.865)], w, crease=0.5)
    for z in (0.045, 0.16, 0.29, 0.61, 0.74, 0.855):
        h = 0.020 if abs(z - 0.45) < 0.3 else 0.024
        mk.skin(
            [
                ring(R(z - h) - 0.004, z - h),
                ring(R(z - h) + 0.005, z - h),
                ring(R(z + h) + 0.005, z + h),
                ring(R(z + h) - 0.004, z + h),
            ],
            M['iron'],
            caps=False,
            closed=False,
        )
    if near:
        mk.tube([(0, 0.315, 0.45), (0, 0.337, 0.45)], 0.025, M['bark_world']['oak'], 10)


@kit
def road_barrier(mk: Mesh, M: dict) -> None:
    """concrete barrier, 2 m, with its joints, lifting slots and a reflector"""
    c = M['wall'][29]
    near = mk.lod == 0
    e = 0.025 if near else 0

    def P(i):
        """cross-section of the concrete barrier, i smaller"""
        return [
            (-0.30 + i, 0.0),
            (0.30 - i, 0),
            (0.30 - i, 0.075),
            (0.285 - i, 0.09),
            (0.145 - i, 0.31),
            (0.13 - i, 0.35),
            (0.095 - i, 0.80 - i),
            (0.08 - i, 0.82 - i),
            (-0.08 + i, 0.82 - i),
            (-0.095 + i, 0.80 - i),
            (-0.13 + i, 0.35),
            (-0.145 + i, 0.31),
            (-0.285 + i, 0.09),
            (-0.30 + i, 0.075),
        ]

    X = [(-1.0, e), (-1.0 + e, 0), (1.0 - e, 0), (1.0, e)] if near else [(-1.0, 0), (1.0, 0)]
    mk.skin([[(x, y, z) for y, z in P(i)] for x, i in X], c, crease=0.3)
    if mk.lod < 2:
        for x in (-0.55, 0.55):
            mk.box(x - 0.13, x + 0.13, -0.302, 0.302, 0.0, 0.055, M['cont_hole'])
        for s in (-1, 1):
            mk.box(-0.04, 0.04, s * 0.10, s * 0.125, 0.66, 0.72, M['lamp_amber'], 0.006)
        for x in (-1.0, 1.0):
            mk.box(x - 0.004, x + 0.004, -0.02, 0.02, 0.12, 0.70, M['steel'])
