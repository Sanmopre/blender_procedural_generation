"""Everyday clutter: bicycles, scooters, deliveries, building work, overhead wires, posters and graffiti. scripts/clutter.py and
scripts/facade.py say where it goes. Origin on the ground (wires: at the fixing height; paint and paper: on the wall, bottom centre).
Two-wheelers point to +X; what leans on a wall or faces the street looks to +Y."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, os, random, sys

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import clutter_atlas as atlas
from vehicle_kits import loft

KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def lean(mk: Any, start: Any, a: float) -> None:
    """tips what was added since vertex `start` over by angle a around the X axis (to -Y)"""
    c, s = math.cos(a), math.sin(a)
    mk.v[start:] = [(x, y * c - z * s, y * s + z * c) for x, y, z in mk.v[start:]]


def ring(r: float, x: float, z: float, n: int, y: float = 0.0) -> list[tuple[float, ...]]:
    return [(x + r * math.cos(k * math.tau / n), y, z + r * math.sin(k * math.tau / n)) for k in range(n)]


def picture(
    mk: Mesh, M: dict, name: str, x: float = 0.0, y: float = 0.0, z: float = 0.0, s: float = 1.0, tilt: float = 0.0
) -> None:
    """a cell of the atlas, bottom centre at (x, z), seen from +Y"""
    w, h = atlas.size(name)
    w, h = w * s / 2, h * s
    c, q = math.cos(tilt), math.sin(tilt)

    def P(u, v):
        return (x + u * c - v * q, y, z + u * q + v * c)

    mk.card(P(w, 0), P(-w, 0), P(-w, h), P(w, h), M[atlas.CELL[name][0]], atlas.uv(name))


# ======================================================================== two wheels
@kit
def bicycle(mk: Mesh, M: dict, st: str = 'city', c: int = 0, basket: int = 0, tip: float = 0.0) -> None:
    """st: city (low frame, mudguards), sport (straight bars, no mudguards). tip: how far it leans over to -Y (radians)"""
    f = M['bike'][c % len(M['bike'])]
    k, s, b = M['rubber'], M['steel'], M['plastic_dark']
    start = len(mk.v)
    R = 0.335
    A, F, B = (-0.52, R), (0.55, R), (-0.07, 0.285)
    seat, top, low = (-0.24, 0.74), (0.345, 0.87), (0.385, 0.73)

    def T(pts, r, m, n=8, y=0.0):
        return mk.tube([(x, y, z) for x, z in pts], r, m, n)

    n = (30, 16, 9)[mk.lod]
    for x, z in (A, F):
        mk.tube(ring(R - 0.018, x, z, n), 0.018 if st == 'city' else 0.022, k, 7, closed=True)
        if mk.lod < 2:
            mk.tube(ring(R - 0.045, x, z, n), 0.010, s, 5, closed=True)
            mk.lathe(
                [(0.016, -0.05), (0.024, -0.03), (0.012, -0.022), (0.012, 0.022), (0.024, 0.03), (0.016, 0.05)],
                x,
                0,
                s,
                10,
                z=z,
                axis='y',
            )
        for i in range((26, 9, 0)[mk.lod]):
            a = i * math.tau / (26 if mk.lod == 0 else 9)
            e = 0.022 if i % 2 else -0.022
            o = a + (0.35 if i % 4 < 2 else -0.35)
            mk.tube(
                [
                    (x + 0.02 * math.cos(o), e, z + 0.02 * math.sin(o)),
                    (x + (R - 0.048) * math.cos(a), 0, z + (R - 0.048) * math.sin(a)),
                ],
                0.0014,
                s,
                3,
            )
    # frame
    if st == 'city':
        T([(-0.20, 0.52), (0, 0.47), (0.2, 0.56), low], 0.017, f)
        T([B, (0.05, 0.34), (0.24, 0.52), (0.375, 0.69)], 0.019, f)
    else:
        T([(-0.225, 0.70), (0.35, 0.83)], 0.017, f)
        T([B, low], 0.021, f)
    T([B, seat], 0.017, f)
    T([low, top], 0.021, f, 10)
    T([(-0.24, 0.74), (-0.275, 0.90)], 0.013, s)
    for y in (-0.045, 0.045):
        mk.tube([(B[0], y * 0.6, B[1]), (A[0], y * 1.15, A[1])], 0.010, f, 6)
        mk.tube([(-0.212, y * 0.4, 0.64), (A[0], y * 1.15, A[1])], 0.009, f, 6)
        mk.tube([(low[0], y * 0.5, low[1] - 0.01), (0.43, y * 1.1, 0.60), (F[0], y * 1.2, F[1])], 0.011, f, 6)
    # saddle, bars
    loft(
        mk,
        [
            [(x, w * math.cos(q * math.tau / 8), 0.915 + h * math.sin(q * math.tau / 8)) for q in range(8)]
            for x, w, h in (
                (-0.41, 0.05, 0.016),
                (-0.38, 0.085, 0.028),
                (-0.31, 0.080, 0.030),
                (-0.22, 0.040, 0.026),
                (-0.13, 0.024, 0.020),
                (-0.10, 0.012, 0.012),
            )
        ],
        b,
    )
    if st == 'city':
        T([top, (0.325, 0.98)], 0.013, s)
        mk.tube(
            [
                (0.10, -0.27, 0.98),
                (0.22, -0.27, 1.0),
                (0.33, -0.18, 1.0),
                (0.34, 0, 0.985),
                (0.33, 0.18, 1.0),
                (0.22, 0.27, 1.0),
                (0.10, 0.27, 0.98),
            ],
            0.011,
            s,
            8,
        )
        for y in (-0.27, 0.27):
            mk.tube([(0.08, y, 0.977), (0.20, y, 0.997)], 0.016, b, 8)
    else:
        T([top, (0.33, 0.93), (0.40, 0.95)], 0.014, b)
        mk.tube([(0.37, -0.31, 0.955), (0.40, -0.10, 0.95), (0.40, 0.10, 0.95), (0.37, 0.31, 0.955)], 0.013, b, 8)
        for y in (-1, 1):
            mk.tube([(0.367, y * 0.20, 0.953), (0.37, y * 0.32, 0.957)], 0.017, b, 8)
    if mk.lod < 2:  # cranks, chain, mudguards, rack, lights
        mk.lathe([(0.088, -0.006), (0.092, 0), (0.088, 0.006)], B[0], -0.055, s, 18, z=B[1], axis='y')
        mk.lathe([(0.035, -0.006), (0.035, 0.006)], A[0], -0.055, s, 10, z=A[1], axis='y')
        for sg, a in ((-1, 0.6), (1, 0.6 + math.pi)):
            e = (B[0] + 0.165 * math.cos(a), B[1] + 0.165 * math.sin(a))
            mk.tube([(B[0], sg * 0.07, B[1]), (e[0], sg * 0.08, e[1])], 0.009, s, 5)
            mk.box(e[0] - 0.045, e[0] + 0.045, sg * 0.09, sg * 0.17, e[1] - 0.012, e[1] + 0.012, b)
        for q in (1, -1):
            mk.tube([(B[0], -0.055, B[1] + q * 0.088), (A[0], -0.055, A[1] + q * 0.035)], 0.004, M['alu_dark'], 3)
        if st == 'city':
            for (x, z), a0, a1 in ((A, 0.15, 2.9), (F, 0.75, 3.1)):
                P = [
                    (
                        x + (R + 0.02) * math.cos(a0 + (a1 - a0) * i / 9),
                        z + (R + 0.02) * math.sin(a0 + (a1 - a0) * i / 9),
                    )
                    for i in range(10)
                ]
                g = [(px, y, pz + dz) for px, pz in P for y, dz in ((-0.026, -0.008), (0, 0), (0.026, -0.008))]
                fs = [(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3) for i in range(9) for j in range(2)]
                mk.add(g, fs + [tuple(reversed(q)) for q in fs], f, closed=False)
            for y in (-0.055, 0.055):
                mk.tube([(-0.24, y * 0.3, 0.69), (-0.34, y, 0.72), (-0.70, y, 0.72)], 0.006, s, 5)
                mk.tube([(-0.62, y, 0.72), (A[0], y, A[1])], 0.005, s, 4)
            for x in (-0.42, -0.54, -0.68):
                mk.tube([(x, -0.055, 0.72), (x, 0.055, 0.72)], 0.005, s, 4)
            mk.tube([(-0.10, -0.03, 0.28), (-0.17, -0.17, 0.012)], 0.009, s, 5)
        mk.box(-0.725, -0.705, -0.03, 0.03, 0.64, 0.69, M['lamp_red']) if st == 'city' else mk.box(
            -0.285, -0.265, -0.02, 0.02, 0.80, 0.84, M['lamp_red']
        )
        mk.lathe([(0.012, 0), (0.030, 0.03), (0.030, 0.05)], 0.405, 0, M['lamp_white'], 10, z=0.80)
    if mk.lod == 0:
        for y in (-0.1, 0.1):
            mk.tube(
                [
                    (0.36, y, 0.99 if st == 'city' else 0.95),
                    (0.46, y * 0.8, 0.86),
                    (0.40, y * 0.3, 0.74),
                    (0.30, 0, 0.64),
                ],
                0.0028,
                M['cable'],
                4,
            )
        mk.tube(
            [
                (0.02, 0.035, 0.40),
                (-0.16, 0.06, 0.44),
                (-0.24, 0.05, 0.60),
                (-0.20, -0.05, 0.62),
                (-0.05, -0.05, 0.46),
                (0.02, 0.035, 0.40),
            ],
            0.009,
            M['cloth'][(c + 1) % 6],
            6,
        )  # the lock, coiled on the frame
    if basket:
        x0, x1, w, z0, z1 = 0.42, 0.68, 0.17, 0.78, 1.0
        m = M['rafter'] if basket == 1 else s
        for i in range((9, 4, 1)[mk.lod]):
            z = z0 + (z1 - z0) * i / 8 if mk.lod == 0 else z0 + (z1 - z0) * i / 3
            q = 0.84 + 0.16 * (z - z0) / (z1 - z0)
            xm = (x0 + x1) / 2
            hx = (x1 - x0) / 2
            mk.tube(
                [(xm - hx * q, -w * q, z), (xm + hx * q, -w * q, z), (xm + hx * q, w * q, z), (xm - hx * q, w * q, z)],
                0.008 if basket == 1 else 0.004,
                m,
                4,
                closed=True,
            )
        mk.box(x0 + 0.02, x1 - 0.02, -w * 0.84, w * 0.84, z0 - 0.01, z0 + 0.004, m)
        for i in range((14, 0, 0)[mk.lod]):
            u = -w + 2 * w * (i % 7) / 6
            x = (x0 + 0.02, x1 - 0.02)[i // 7]
            mk.tube([(x, u * 0.84, z0), (x + (0.02 if i > 6 else -0.02), u, z1)], 0.004, m, 4)
        if basket == 1 and mk.lod < 2:
            mk.box(x0 + 0.05, x1 - 0.06, -0.10, 0.08, z0 + 0.01, z1 + 0.05, M['cloth'][c % 6], 0.03)
    lean(mk, start, tip)


@kit
def kick_scooter(mk: Mesh, M: dict, c: int = 0) -> None:
    """electric scooter on its stand"""
    m = [M['cloth'][5], M['machine_yellow'], M['lamp_white'], M['cloth'][1]][c % 4]
    b, s = M['plastic_dark'], M['alu_dark']
    start = len(mk.v)
    for x in (-0.46, 0.48):
        mk.lathe(
            [(0.075, -0.028), (0.108, -0.018), (0.112, 0), (0.108, 0.018), (0.075, 0.028)],
            x,
            0,
            M['rubber'],
            18,
            z=0.112,
            axis='y',
        )
        mk.lathe([(0.05, -0.032), (0.05, 0.032)], x, 0, s, 12, z=0.112, axis='y')
    mk.box(-0.38, 0.24, -0.085, 0.085, 0.10, 0.155, b, 0.012)
    mk.box(-0.36, 0.22, -0.07, 0.07, 0.153, 0.160, M['rubber'], 0.003)
    mk.box(-0.30, 0.16, -0.088, 0.088, 0.115, 0.135, m, 0.003)
    mk.tube([(0.22, 0, 0.13), (0.36, 0, 0.17), (0.42, 0, 0.30)], 0.034, m, 10)
    mk.tube([(0.42, 0, 0.27), (0.33, 0, 1.12)], 0.024, m, 10)
    mk.tube([(0.425, 0, 0.24), (0.49, 0, 0.20), (0.48, 0, 0.112)], 0.02, b, 8)
    mk.tube([(0.33, -0.24, 1.12), (0.33, 0.24, 1.12)], 0.013, b, 8)
    mk.box(0.30, 0.37, -0.05, 0.05, 1.10, 1.145, b, 0.01)
    for y in (-1, 1):
        mk.tube([(0.33, y * 0.13, 1.12), (0.33, y * 0.245, 1.12)], 0.018, M['rubber'], 8)
    if mk.lod < 2:
        mk.box(-0.60, -0.40, -0.036, 0.036, 0.215, 0.228, b, 0.005)
        mk.box(-0.605, -0.59, -0.03, 0.03, 0.19, 0.222, M['lamp_red'])
        mk.lathe([(0.022, 0), (0.028, 0.02), (0.026, 0.035)], 0.375, 0, M['lamp_white'], 10, z=1.02)
        mk.tube([(-0.05, 0.06, 0.11), (-0.09, 0.17, 0.012)], 0.009, s, 5)
        mk.tube([(0.31, 0.16, 1.12), (0.40, 0.10, 1.0), (0.43, 0.03, 0.80)], 0.004, M['cable'], 4)
        mk.box(0.355, 0.362, -0.03, 0.03, 0.62, 0.82, M['letters'])
    lean(mk, start, -0.10)


@kit
def moped(mk: Mesh, M: dict, c: int = 0, case: int = 0, screen: float = 0) -> None:
    """step-through motor scooter on its stand, 1.8 m long"""
    p, b, s = M['paint_car'][c], M['plastic_dark'], M['steel']
    n = (14, 10, 6)[mk.lod]

    def oval(x, z, w, h, e=2.6):
        return [
            (
                x,
                w * math.copysign(abs(math.cos(a)) ** (2 / e), math.cos(a)),
                z + h * math.copysign(abs(math.sin(a)) ** (2 / e), math.sin(a)),
            )
            for a in ((k + 0.5) * math.tau / n for k in range(n))
        ]

    for x in (-0.60, 0.64):
        mk.lathe(
            [(0.13, -0.05), (0.215, -0.048), (0.236, -0.022), (0.236, 0.022), (0.215, 0.048), (0.13, 0.05)],
            x,
            0,
            M['rubber'],
            24,
            z=0.236,
            axis='y',
        )
        mk.lathe([(0.128, -0.052), (0.05, -0.060), (0.05, 0.060), (0.128, 0.052)], x, 0, s, 14, z=0.236, axis='y')
    # rear body, seat, floor
    loft(
        mk,
        [
            oval(x, z, w, h)
            for x, z, w, h in (
                (-0.93, 0.66, 0.05, 0.035),
                (-0.86, 0.64, 0.12, 0.075),
                (-0.70, 0.60, 0.165, 0.125),
                (-0.48, 0.55, 0.18, 0.19),
                (-0.28, 0.50, 0.165, 0.23),
                (-0.17, 0.46, 0.13, 0.20),
                (-0.13, 0.44, 0.09, 0.16),
            )
        ],
        p,
    )
    loft(
        mk,
        [
            oval(x, z, w, h, 2.2)
            for x, z, w, h in (
                (-0.90, 0.775, 0.06, 0.02),
                (-0.82, 0.785, 0.13, 0.045),
                (-0.60, 0.775, 0.155, 0.055),
                (-0.42, 0.745, 0.16, 0.055),
                (-0.24, 0.735, 0.13, 0.05),
                (-0.15, 0.715, 0.06, 0.03),
            )
        ],
        b,
    )
    mk.box(-0.22, 0.36, -0.17, 0.17, 0.235, 0.30, p, 0.025)
    mk.box(-0.16, 0.33, -0.145, 0.145, 0.298, 0.308, M['rubber'], 0.004)
    # leg shield: a bent plate, then the steering head
    H = [
        (0.34, 0.27, 0.17),
        (0.385, 0.40, 0.20),
        (0.40, 0.55, 0.215),
        (0.385, 0.70, 0.20),
        (0.35, 0.84, 0.15),
        (0.325, 0.90, 0.09),
    ]

    def sec(x, z, w):
        return [(x + 0.075 * (1 - (q / 5) ** 2), w * q / 5, z) for q in range(-5, 6)] + [
            (x + 0.03 - 0.045 * (q / 5) ** 2, w * 0.96 * q / 5, z) for q in range(5, -6, -1)
        ]

    loft(mk, [sec(*q) for q in H], p)
    mk.box(0.30, 0.345, -0.13, 0.13, 0.50, 0.74, b, 0.02)
    loft(
        mk,
        [
            oval(x, z, w, h)
            for x, z, w, h in (
                (0.26, 0.955, 0.05, 0.04),
                (0.31, 0.96, 0.11, 0.06),
                (0.39, 0.955, 0.10, 0.062),
                (0.44, 0.95, 0.07, 0.05),
            )
        ],
        p,
    )
    mk.tube([(0.60, 0, 0.30), (0.40, 0, 0.86)], 0.03, s, 8)
    for y in (-1, 1):
        mk.tube([(0.34, y * 0.08, 0.97), (0.31, y * 0.20, 0.985), (0.25, y * 0.32, 0.975)], 0.013, b, 7)
        mk.tube([(0.285, y * 0.24, 0.982), (0.235, y * 0.35, 0.972)], 0.019, M['rubber'], 8)
    loft(
        mk,
        [
            [
                (0.64 + r * math.cos(a), y, 0.236 + r * math.sin(a))
                for y, r in (
                    (-0.075, 0.20),
                    (-0.07, 0.265),
                    (0, 0.285),
                    (0.07, 0.265),
                    (0.075, 0.20),
                    (0.06, 0.20),
                    (0.055, 0.25),
                    (0, 0.268),
                    (-0.055, 0.25),
                    (-0.06, 0.20),
                )
            ]
            for a in (0.35 + 2.3 * i / 8 for i in range(9))
        ],
        p,
    )  # front mudguard
    mk.lathe(
        [(0.052, 0), (0.058, 0.012), (0.05, 0.02)], 0.445, -0.0, M['lamp_white'], 14, z=0.95
    ) if mk.lod == 2 else loft(
        mk,
        [
            [(0.43 + d, r * math.cos(a), 0.952 + r * 0.8 * math.sin(a)) for a in (k * math.tau / 14 for k in range(14))]
            for d, r in ((0, 0.058), (0.02, 0.056), (0.034, 0.036))
        ],
        M['lamp_white'],
    )
    if mk.lod < 2:
        mk.box(-0.955, -0.90, -0.075, 0.075, 0.645, 0.70, M['lamp_red'], 0.012)
        mk.box(-0.93, -0.915, -0.10, 0.10, 0.36, 0.52, M['letters'], 0.003)
        mk.tube([(-0.92, 0, 0.60), (-0.92, 0, 0.50)], 0.012, b, 5)
        for y in (-1, 1):
            mk.tube([(0.31, y * 0.15, 0.985), (0.30, y * 0.20, 1.12), (0.29, y * 0.25, 1.17)], 0.006, b, 5)
            mk.lathe(
                [(0.045, -0.008), (0.058, 0), (0.05, 0.010)], 0.28, y * 0.27, b, 12, z=1.20, axis='y'
            ) if mk.lod else mk.box(0.27, 0.29, y * 0.27 - 0.065, y * 0.27 + 0.065, 1.16, 1.25, b, 0.012)
            mk.box(0.40, 0.425, y * 0.19 - 0.03, y * 0.19 + 0.03, 0.74, 0.775, M['cont_lid'][0], 0.006)
            mk.box(-0.905, -0.875, y * 0.12 - 0.025, y * 0.12 + 0.025, 0.655, 0.69, M['cont_lid'][0], 0.006)
        mk.tube([(-0.20, -0.12, 0.24), (-0.40, -0.15, 0.23), (-0.52, -0.16, 0.26)], 0.02, s, 7)
        mk.tube([(-0.50, -0.165, 0.26), (-0.86, -0.165, 0.33)], 0.048, M['alu_dark'], 10)
        mk.box(-0.62, -0.24, 0.08, 0.15, 0.17, 0.33, M['alu_dark'], 0.02)
        mk.tube([(-0.82, 0.10, 0.56), (-0.63, 0.12, 0.26)], 0.022, s, 7)
        for y in (-1, 1):
            mk.tube(
                [(-0.22, y * 0.06, 0.24), (-0.28, y * 0.15, 0.012), (-0.36, y * 0.15, 0.012)], 0.012, M['alu_dark'], 5
            )
        mk.tube(
            [(-0.80, -0.10, 0.70), (-0.92, -0.10, 0.80), (-0.98, 0, 0.81), (-0.92, 0.10, 0.80), (-0.80, 0.10, 0.70)],
            0.011,
            s,
            6,
        )
    if case:
        mk.box(-1.08, -0.76, -0.20, 0.20, 0.822, 1.12, b if case == 1 else p, 0.05)
        mk.box(-1.085, -0.755, -0.205, 0.205, 0.99, 1.005, s)
    if screen and mk.lod < 2:
        g = [(0.36 - 0.16 * v, (0.20 - 0.05 * v) * u, 0.98 + 0.36 * v) for v in (0, 0.5, 1) for u in (-1, -0.5, 0.5, 1)]
        g = [(x + 0.05 * (1 - abs(y) * 4), y, z) for x, y, z in g]
        fs = [(j * 4 + i, j * 4 + i + 1, j * 4 + i + 5, j * 4 + i + 4) for j in range(2) for i in range(3)]
        mk.add(g, fs + [tuple(reversed(q)) for q in fs], M['rail_glass'], closed=False)


# ======================================================================== deliveries
def cardbox(mk: Mesh, M: dict, x: float, y: float, z: float, a: float, b: float, h: float, yaw: float = 0.0) -> None:
    """one cardboard box with its tape, standing at x, y, z"""
    t = type(mk)(mk.lod)
    t.box(-a / 2, a / 2, -b / 2, b / 2, 0, h, M['cardboard'], 0.006)
    if mk.lod < 2:
        for q in (
            (-a / 2 - 0.001, a / 2 + 0.001, -0.026, 0.026, h - 0.09, h + 0.001),
            (-a / 2 - 0.001, a / 2 + 0.001, -0.026, 0.026, -0.0, 0.06),
        ):
            t.box(*q, M['tape'])
        t.card(
            (a * 0.38, b / 2 + 0.002, h * 0.3),
            (a * 0.05, b / 2 + 0.002, h * 0.3),
            (a * 0.05, b / 2 + 0.002, h * 0.62),
            (a * 0.38, b / 2 + 0.002, h * 0.62),
            M['letters'],
            (0, 0, 0.1, 0.1),
        )
    mk.merge(t, (x, y, z), yaw)


@kit
def parcels(mk: Mesh, M: dict, seed: int = 0) -> None:
    """boxes just unloaded: a stack with a few beside it. Back at y 0, about 1.3 x 0.8 m"""
    rnd = random.Random(seed)
    z = 0.0
    for i in range(3 + seed % 2):
        a, b, h = rnd.uniform(0.42, 0.60) - 0.05 * i, rnd.uniform(0.36, 0.46) - 0.03 * i, rnd.uniform(0.24, 0.40)
        cardbox(
            mk,
            M,
            -0.30 + rnd.uniform(-0.02, 0.02),
            0.30 + rnd.uniform(-0.01, 0.02),
            z,
            a,
            b,
            h,
            rnd.uniform(-0.09, 0.09),
        )
        z += h + 0.001
    a, h = rnd.uniform(0.40, 0.50), rnd.uniform(0.26, 0.38)
    cardbox(mk, M, 0.34, 0.32, 0, a, 0.38, h, rnd.uniform(-0.25, 0.25))
    cardbox(mk, M, 0.33, 0.31, h + 0.001, 0.34, 0.28, 0.2, rnd.uniform(-0.5, 0.5))
    if seed % 3 == 0:
        cardbox(mk, M, 0.28, 0.72, 0, 0.36, 0.26, 0.16, rnd.uniform(-0.6, 0.6))


@kit
def bottle_crates(mk: Mesh, M: dict, seed: int = 0, c: int = 0) -> None:
    """stacked drinks crates, bottles in the top ones. Back at y 0"""
    rnd = random.Random(seed)
    m = [M['cloth'][2], M['machine_yellow'], M['cloth'][1], M['cloth'][5]][c % 4]
    g = M['bottle']
    a, b, h, t = 0.40, 0.30, 0.26, 0.014

    def crate(x, y, z, yaw, full):
        """one crate, with bottles in it when it is full"""
        k = type(mk)(mk.lod)
        if mk.lod == 2:
            k.box(-a / 2, a / 2, -b / 2, b / 2, 0, h, m)
        else:
            k.box(-a / 2, a / 2, -b / 2, b / 2, 0, 0.015, m)
            for s in (-1, 1):
                for z0, z1 in ((0, 0.10), (0.12, 0.165), (0.215, h)):
                    k.box(-a / 2, a / 2, s * b / 2, s * (b / 2 - t), z0, z1, m)
                    k.box(s * a / 2, s * (a / 2 - t), -b / 2, b / 2, z0, z1, m)
                for u in (-a / 2 + 0.03, 0, a / 2 - 0.03):
                    k.box(u - 0.03, u + 0.03, s * b / 2, s * (b / 2 - t), 0, h, m)
                for v in (-b / 2 + 0.03, b / 2 - 0.03):
                    k.box(s * a / 2, s * (a / 2 - t), v - 0.03, v + 0.03, 0, h, m)
            if full:
                for i in range(6):
                    for j in range(4):
                        if rnd.random() < 0.85 and (mk.lod == 0 or (i + j) % 2):
                            k.lathe(
                                [
                                    (0.028, 0.016),
                                    (0.029, 0.15),
                                    (0.022, 0.19),
                                    (0.012, 0.215),
                                    (0.012, 0.245),
                                    (0.015, 0.25),
                                ],
                                -a / 2 + 0.045 + i * 0.062,
                                -b / 2 + 0.05 + j * 0.066,
                                g,
                                8 if mk.lod == 0 else 4,
                            )
        mk.merge(k, (x, y, z), yaw)

    for i, n in enumerate((rnd.randint(3, 5), rnd.randint(1, 4), rnd.randint(0, 2))):
        for j in range(n):
            crate(
                -0.44 + i * 0.44 + rnd.uniform(-0.006, 0.006),
                0.17 + rnd.uniform(0, 0.012),
                j * (h + 0.002),
                rnd.uniform(-0.03, 0.03),
                j == n - 1,
            )


@kit
def kegs(mk: Mesh, M: dict, seed: int = 0) -> None:
    """beer kegs waiting for the lorry"""
    P = [
        (0.205, 0),
        (0.205, 0.05),
        (0.19, 0.07),
        (0.20, 0.10),
        (0.205, 0.26),
        (0.215, 0.275),
        (0.205, 0.29),
        (0.20, 0.45),
        (0.19, 0.48),
        (0.205, 0.50),
        (0.205, 0.56),
        (0.185, 0.56),
        (0.185, 0.49),
        (0.05, 0.49),
    ]
    at = [(-0.44, 0.22, 0), (0, 0.22, 0), (0.44, 0.24, 0), (-0.22, 0.22, 0.562), (0.22, 0.23, 0.562)][: 3 + seed % 3]
    for _i, (x, y, z) in enumerate(at):
        mk.lathe(P, x, y, M['keg'], 20, z=z)
        mk.lathe(
            [(0.206, 0.33), (0.2065, 0.335), (0.2065, 0.42), (0.206, 0.425)],
            x,
            y,
            [M['cloth'][2], M['cloth'][5]][seed % 2],
            20,
            z=z,
        )
        if mk.lod == 0:
            mk.lathe([(0.035, 0.49), (0.035, 0.52), (0.02, 0.53)], x, y, M['alu_dark'], 10, z=z)


@kit
def gas_bottles(mk: Mesh, M: dict, seed: int = 0) -> None:
    """orange butane bottles at a door"""
    for _i, (x, y) in enumerate(((-0.17, 0.17), (0.16, 0.18), (0.0, 0.47))[: 2 + seed % 2]):
        mk.lathe(
            [
                (0.12, 0),
                (0.14, 0.01),
                (0.14, 0.05),
                (0.152, 0.08),
                (0.155, 0.36),
                (0.13, 0.43),
                (0.06, 0.465),
                (0.05, 0.48),
            ],
            x,
            y,
            M['butane'],
            20,
        )
        for k in range(3):
            a = k * math.tau / 3 + seed
            mk.tube(
                [
                    (x + 0.10 * math.cos(a), y + 0.10 * math.sin(a), 0.44),
                    (x + 0.10 * math.cos(a), y + 0.10 * math.sin(a), 0.55),
                ],
                0.009,
                M['butane'],
                5,
            )
        mk.tube(
            [
                (x + 0.10 * math.cos(q * math.tau / 14), y + 0.10 * math.sin(q * math.tau / 14), 0.555)
                for q in range(14)
            ],
            0.010,
            M['butane'],
            6,
            closed=True,
        )
        mk.lathe([(0.025, 0.47), (0.025, 0.52), (0.012, 0.53)], x, y, M['brass'], 8)


# ======================================================================== work in the street
def heap(
    mk: Mesh,
    m: bpy.types.Material,
    r: float,
    h: float,
    seed: int,
    sx: float = 1.0,
    z: float = 0.0,
    x: float = 0.0,
    y: float = 0.0,
) -> None:
    """mound of loose material"""
    rnd = random.Random(seed)
    n, k = ((26, 9), (14, 5), (8, 3))[mk.lod]
    ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    vs = []
    for j in range(k + 1):
        t = j / k
        for i in range(n):
            a = i * math.tau / n
            q = r * t * (1 + 0.12 * math.sin(3 * a + ph[0]) + 0.07 * math.sin(5 * a + ph[1]))
            bump = 0.06 * h * math.sin(7 * a + ph[2] + 5 * t) * math.sin(3.1 * t * math.pi) + rnd.uniform(
                -0.025, 0.025
            ) * h * (0 < j < k)
            vs.append(
                (
                    x + q * math.cos(a) * sx,
                    y + q * math.sin(a),
                    z + h * (1 - t) ** 1.25 * (1 - 0.25 * (1 - t) ** 4) + bump if j < k else z - 0.02,
                )
            )
    mk.add(
        vs,
        [
            (j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n)
            for j in range(k)
            for i in range(n)
        ],
        m,
        smooth=True,
        closed=False,
    )


@kit
def sand_heap(mk: Mesh, M: dict, st: int = 0, r: float = 0.75, seed: int = 0) -> None:
    """a heap of sand, gravel or earth (st)"""
    m = [M['g_sand'], M['g_gravel'], M['dirt']][st]
    heap(mk, m, r, r * 0.62, seed)
    if mk.lod == 0 and st:
        rnd = random.Random(seed)
        for _ in range(26):
            a, d, s = rnd.uniform(0, 6.28), r * rnd.uniform(0.75, 1.12), rnd.uniform(0.015, 0.045)
            mk.box(
                d * math.cos(a) - s,
                d * math.cos(a) + s,
                d * math.sin(a) - s,
                d * math.sin(a) + s,
                0,
                s * 1.3,
                M['concrete'],
                s * 0.4,
            )


@kit
def works_fence(mk: Mesh, M: dict, L: float = 2.0, st: int = 0, lamp: float = 0) -> None:
    """barrier around roadworks: 0 yellow steel, 1 red and white plastic boards"""
    a = L / 2 - 0.03
    if st == 0:
        m = M['machine_yellow']
        mk.tube(
            [(-a, 0, 0.16), (-a, 0, 1.0), (-a + 0.06, 0, 1.06), (a - 0.06, 0, 1.06), (a, 0, 1.0), (a, 0, 0.16)],
            0.019,
            m,
            8,
        )
        mk.tube([(-a, 0, 0.20), (a, 0, 0.20)], 0.015, m, 6)
        n = round(L / (0.115 if mk.lod == 0 else 0.23))
        for i in range(1, n) if mk.lod < 2 else ():
            x = -a + 2 * a * i / n
            mk.tube([(x, 0, 0.20), (x, 0, 1.06)], 0.0065, m, 5)
        for x in (-a + 0.22, a - 0.22):
            mk.tube([(x, 0, 0.20), (x, -0.02, 0.06), (x, -0.24, 0.012)], 0.014, m, 5)
            mk.tube([(x, -0.02, 0.06), (x, 0.24, 0.012)], 0.014, m, 5)
        if mk.lod == 0:
            mk.box(-0.24, 0.24, -0.024, -0.018, 0.62, 0.86, M['letters'], 0.002)
    else:
        for x in (-a + 0.04, a - 0.04):
            mk.box(x - 0.02, x + 0.02, -0.02, 0.02, 0.06, 1.06, M['letters'])
            mk.box(x - 0.11, x + 0.11, -0.22, 0.22, 0, 0.09, M['rubber'], 0.02)
        for z in (0.80, 0.42):
            n = 8
            for i in range(n):
                mk.box(
                    -a + 2 * a * i / n,
                    -a + 2 * a * (i + 1) / n,
                    -0.034,
                    -0.021,
                    z,
                    z + 0.20,
                    M['works_red'] if i % 2 == 0 else M['letters'],
                )
            for i in range(n):
                mk.box(
                    -a + 2 * a * i / n,
                    -a + 2 * a * (i + 1) / n,
                    0.021,
                    0.034,
                    z,
                    z + 0.20,
                    M['works_red'] if i % 2 else M['letters'],
                )
    if lamp:
        x = -a + 0.06
        mk.box(x - 0.06, x + 0.06, -0.03, 0.03, 1.07, 1.17, M['machine_yellow'], 0.01)
        mk.lathe([(0.065, -0.035), (0.07, 0), (0.065, 0.035)], x, 0, M['signal'][1], 14, z=1.23, axis='y')


@kit
def cone(mk, M, tip=0):
    """traffic cone; tip: it lies on its side"""
    b = len(mk.v)
    mk.box(-0.19, 0.19, -0.19, 0.19, 0, 0.035, M['rubber'], 0.012)

    def r(z):
        return 0.13 - 0.105 * (z - 0.035) / 0.67

    for z0, z1, m in (
        (0.035, 0.28, 'works_red'),
        (0.28, 0.42, 'letters'),
        (0.42, 0.54, 'works_red'),
        (0.54, 0.62, 'letters'),
        (0.62, 0.705, 'works_red'),
    ):
        mk.lathe([(r(z0), z0), (r(z1), z1)], 0, 0, M[m], 18)
    if tip:  # knocked over
        mk.v[b:] = [(x, z + 0.02, 0.19 - y) for x, y, z in mk.v[b:]]


@kit
def works_sign(mk: Mesh, M: dict, n: str = 'works', h: float = 0.55) -> None:
    """sign on a folding stand, looking to +Y"""
    s = M['alu_dark']
    _w, q = atlas.size(n)
    for x in (-0.26, 0.26):
        mk.tube([(x, 0.30, 0.012), (x * 0.8, 0.02, h + q * 0.5), (x, -0.34, 0.012)], 0.013, s, 5)
    mk.tube([(-0.26, 0.30, 0.02), (0.26, 0.30, 0.02)], 0.010, s, 4)
    picture(mk, M, n, 0, 0.055, h - 0.12)
    b = type(mk)(mk.lod)
    picture(b, M, n, 0, 0, h - 0.12)
    mk.add(
        [(x, 0.050, z) for x, y, z in b.v],
        [(3, 2, 1, 0)],
        M['signs_back'],
        uvs=[(u, v) for u, v in b.uv[0]],
        closed=False,
    )
    mk.box(-0.25, 0.25, -0.27, -0.05, 0.012, 0.10, M['cloth'][3], 0.04) if mk.lod < 2 else None  # sandbag


@kit
def trench(mk: Mesh, M: dict, L: float = 2.4, w: float = 0.8, d: float = 0.75) -> None:
    """open pit in the pavement with a pipe at the bottom. prep_site.py cuts the hole in the ground"""
    a, b = L / 2, w / 2
    rnd = random.Random(int(L * 100))
    n = 14 if mk.lod == 0 else 5
    edge = (
        [(-a + 2 * a * i / n, -b) for i in range(n)]
        + [(a, -b + 2 * b * i / 5) for i in range(5)]
        + [(a - 2 * a * i / n, b) for i in range(n)]
        + [(-a, b - 2 * b * i / 5) for i in range(5)]
    )
    N = len(edge)
    wob = [[1 - (0.02 + 0.10 * k * rnd.uniform(0.4, 1)) * (k > 0) for _ in edge] for k in range(4)]
    for k, (z0, z1, m) in enumerate(
        ((0.0, -0.09, M['concrete']), (-0.09, -0.24, M['g_gravel']), (-0.24, -d, M['dirt']))
    ):

        def P(k, z):
            return [
                (x * (1 - (1 - wob[k][i]) * 0.35), y * wob[k][i], z + (rnd.uniform(-0.02, 0.02) if 0 < k < 3 else 0))
                for i, (x, y) in enumerate(edge)
            ]

        top = P(k, z0)
        bot = P(k + 1, z1)
        mk.add(top + bot, [(i, (i + 1) % N, N + (i + 1) % N, N + i) for i in range(N)], m, closed=False)
    f = [(x * 0.93, y * 0.74) for x, y in edge]
    mk.add(
        [(x, y, -d + 0.04) for x, y in f] + [(0, 0, -d)],
        [(i, (i + 1) % N, N) for i in range(N)],
        M['dirt'],
        closed=False,
    )
    mk.tube([(-a * 0.93, 0.05, -d + 0.20), (a * 0.93, 0.05, -d + 0.20)], 0.10, M['works_red'], 14)
    mk.tube([(-a * 0.93, -0.18, -d + 0.30), (0, -0.17, -d + 0.26), (a * 0.93, -0.19, -d + 0.32)], 0.03, M['cable'], 7)
    if mk.lod == 0:
        for x in (-0.5, 0.55):
            mk.tube([(x, 0.05, -d + 0.20), (x + 0.12, 0.05, -d + 0.20)], 0.118, M['works_red'], 14)


@kit
def pit_edge(mk: Mesh, M: dict, L: float = 2.4, w: float = 0.8, seed: int = 0) -> None:
    """what lies around a pit: boards along the rim, lifted paving stones, crumbs"""
    rnd = random.Random(seed)
    a, b = L / 2, w / 2
    for y in (-b - 0.10, b + 0.10):
        mk.box(-a - 0.12, a + 0.12, y - 0.10, y + 0.10, 0, 0.032, M['rafter'], 0.004)
    for x in (-a - 0.09, a + 0.09):
        mk.box(x - 0.09, x + 0.09, -b + 0.002, b - 0.002, 0, 0.03, M['rafter'], 0.004)
    if mk.lod == 0:
        for _ in range(22):
            x, y, s = (
                rnd.uniform(-a - 0.3, a + 0.3),
                rnd.choice((-1, 1)) * (b + rnd.uniform(0.22, 0.36)),
                rnd.uniform(0.008, 0.028),
            )
            mk.box(x - s, x + s, y - s, y + s, 0, s * 1.2, M['concrete'])


@kit
def stones(mk: Mesh, M: dict, seed: int = 0, m: str = 'g_plaza') -> None:
    """paving stones stacked on a pallet"""
    rnd = random.Random(seed)
    w = M['rafter']
    for y in (-0.36, -0.12, 0.12, 0.36):
        mk.box(-0.5, 0.5, y - 0.05, y + 0.05, 0.10, 0.12, w)
    for x in (-0.44, 0, 0.44):
        mk.box(x - 0.05, x + 0.05, -0.41, 0.41, 0, 0.10, w)
    n = 4 + seed % 3
    for k in range(n):
        for i in range(3):
            for j in range(2):
                if k == n - 1 and rnd.random() < 0.45:
                    continue
                e = rnd.uniform(-0.008, 0.008)
                mk.box(
                    -0.48 + i * 0.325 + e,
                    -0.17 + i * 0.325 + e,
                    -0.39 + j * 0.40 + e,
                    -0.01 + j * 0.40 + e,
                    0.121 + k * 0.083,
                    0.200 + k * 0.083,
                    M['concrete'],
                    0.008,
                )


@kit
def pipes(mk: Mesh, M: dict, L: float = 2.6, seed: int = 0) -> None:
    """plastic pipes held by battens"""
    m = [M['works_red'], M['frame'][3], M['pipe']][seed % 3]
    r = 0.08
    for j, n in enumerate((4, 3, 2)):
        for i in range(n):
            y, z = (i - (n - 1) / 2) * r * 2.04, 0.06 + r + j * r * 1.75
            k = (14, 8, 5)[mk.lod]
            for q, o in ((r, 1), (r * 0.88, -1)):
                vs = [
                    (x, y + q * math.cos(a * math.tau / k), z + q * math.sin(a * math.tau / k))
                    for x in (-L / 2, L / 2)
                    for a in range(k)
                ]
                mk.add(
                    vs, [(a, k + a, k + (a + 1) % k, (a + 1) % k)[::o] for a in range(k)], m, smooth=True, closed=False
                )
            for x, s in ((-L / 2, 1), (L / 2, -1)):
                vs = [
                    (x, y + q * math.cos(a * math.tau / k), z + q * math.sin(a * math.tau / k))
                    for q in (r, r * 0.88)
                    for a in range(k)
                ]
                mk.add(vs, [(a, (a + 1) % k, k + (a + 1) % k, k + a)[::s] for a in range(k)], m, closed=False)
    for x in (-L * 0.32, L * 0.32):
        mk.box(x - 0.04, x + 0.04, -0.42, 0.42, 0, 0.058, M['rafter'], 0.004)
        [mk.box(x - 0.03, x + 0.03, y - 0.02, y + 0.02, 0.058, 0.42, M['rafter']) for y in (-0.37, 0.37)]


@kit
def mixer(mk: Mesh, M: dict) -> None:
    """small concrete mixer"""
    m, s = M['works_red'], M['alu_dark']
    t = type(mk)(mk.lod)
    t.lathe(
        [
            (0.10, -0.36),
            (0.26, -0.32),
            (0.33, -0.12),
            (0.33, 0.08),
            (0.21, 0.36),
            (0.225, 0.37),
            (0.19, 0.36),
            (0.29, 0.08),
            (0.28, -0.10),
            (0.05, -0.2),
        ],
        0,
        0,
        m,
        22,
    )
    t.lathe([(0.335, -0.03), (0.35, -0.02), (0.35, 0.02), (0.335, 0.03)], 0, 0, s, 26)
    c, q = math.cos(0.75), math.sin(0.75)
    t.v = [(x * c + z * q, y, -x * q + z * c + 0.86) for x, y, z in t.v]
    mk.merge(t)
    for y in (-0.40, 0.40):
        mk.tube([(-0.40, y, 0.03), (-0.02, y * 0.95, 0.86), (0.42, y, 0.03)], 0.022, s, 6)
        mk.lathe([(0.05, -0.03), (0.05, 0.03)], -0.02, y * 0.95, s, 8, z=0.86, axis='y')
    mk.tube([(0.42, -0.40, 0.03), (0.42, 0.40, 0.03)], 0.02, s, 6)
    for y in (-0.44, 0.44):
        mk.lathe(
            [(0.05, -0.03), (0.16, -0.03), (0.17, 0), (0.16, 0.03), (0.05, 0.03)],
            -0.40,
            y,
            M['rubber'],
            16,
            z=0.17,
            axis='y',
        )
    mk.tube([(-0.40, -0.44, 0.17), (-0.40, 0.44, 0.17)], 0.014, s, 5)
    mk.box(-0.36, -0.12, -0.17, 0.17, 0.50, 0.80, M['machine_yellow'], 0.02)
    mk.tube([(-0.02, 0.42, 0.86), (0.12, 0.47, 1.05), (0.05, 0.47, 1.18)], 0.013, s, 5)


@kit
def skip(mk: Mesh, M: dict, c: int = 0, seed: int = 0) -> None:
    """builders' skip full of rubble, 3.4 x 1.7 m, for a parking space"""
    rnd = random.Random(seed)
    m = [M['machine_yellow'], M['container'][1], M['container'][2], M['container'][4]][c % 4]
    a, a0, h, b, t = 1.7, 1.08, 1.22, 0.84, 0.035
    for s in (-1, 1):
        mk.prism([(-a0, 0.08), (a0, 0.08), (a, h), (-a, h)], s * b, s * (b - t), m)
        mk.box(-a, a, s * (b + 0.035), s * (b - 0.045), h - 0.07, h, m, 0.01)
        P = [(s * a0, 0.08), (s * a, h), (s * (a - t), h), (s * (a0 - t), 0.08)]
        mk.prism(P, -b, b, m)
        mk.box(s * (a + 0.02), s * (a - 0.06), -b, b, h - 0.07, h, m, 0.01)
        for x in (-0.7, 0.0, 0.7) if mk.lod < 2 else ():
            mk.box(x - 0.035, x + 0.035, s * b, s * (b + 0.035), 0.10, h - 0.07, m)
        for x in (-0.95, 0.95):
            mk.lathe(
                [(0.05, -0.05), (0.05, 0.05), (0.075, 0.05), (0.075, 0.065)],
                x,
                s * (b + 0.06),
                M['steel'],
                10,
                z=0.85,
                axis='y',
            )
        mk.box(s * (a0 - 0.25), s * (a0 - 0.10), -b, b, 0, 0.08, m)
    mk.box(-a0, a0, -b, b, 0.07, 0.10, m)
    mk.box(-a + 0.10, a - 0.10, -b + t, b - t, h - 0.34, h - 0.26, M['concrete'])
    n = 14 if mk.lod == 0 else 7
    q = n // 2
    rnd.uniform(0, 6)  # (not used; the numbers after it stay the same)
    g = [
        (
            (a - 0.08) * (2 * i / n - 1),
            (b - t) * (2 * j / q - 1),
            h - 0.26 + 0.40 * (1 - (2 * i / n - 1) ** 2) * (1 - (2 * j / q - 1) ** 2) + rnd.uniform(-0.04, 0.06),
        )
        for j in range(q + 1)
        for i in range(n + 1)
    ]
    mk.add(
        g,
        [
            (j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i)
            for j in range(q)
            for i in range(n)
        ],
        M['g_gravel'],
        closed=False,
    )
    for _ in range((60, 16, 0)[mk.lod]):  # bricks, tiles, plaster
        x, y, s = rnd.uniform(-1.4, 1.4), rnd.uniform(-0.6, 0.6), rnd.uniform(0.05, 0.16)
        z = h - 0.28 + 0.40 * (1 - (x / 1.62) ** 2) * (1 - (y / 0.8) ** 2)
        k = type(mk)(mk.lod)
        k.box(
            -s,
            s,
            -s * 0.5,
            s * 0.5,
            -0.03,
            0.05,
            rnd.choice([M['wall'][4], M['wall'][10], M['concrete'], M['cornice'], M['roof_tile']]),
            0.008,
        )
        e = rnd.uniform(-0.5, 0.5)
        k.v = [(p[0] * math.cos(e) - p[2] * math.sin(e), p[1], p[0] * math.sin(e) + p[2] * math.cos(e)) for p in k.v]
        mk.merge(k, (x, y, z + 0.03), rnd.uniform(0, 6))
    for i in range(3 if mk.lod < 2 else 0):
        y = -0.35 + 0.3 * i
        mk.prism(
            [
                (-0.9 + 0.3 * i, h - 0.02),
                (0.6 + 0.3 * i, h + 0.42),
                (0.6 + 0.3 * i, h + 0.46),
                (-0.9 + 0.3 * i, h + 0.02),
            ],
            y,
            y + 0.11,
            M['fence_wood'][i % 3],
        )
    if mk.lod == 0:
        for s in (-1, 1):
            mk.box(-0.4, 0.4, s * (b + 0.036), s * (b + 0.042), 0.45, 0.80, M['letters'])


@kit
def toilet(mk: Mesh, M: dict, c: int = 0) -> None:
    """site toilet, door to +Y"""
    m = [M['igloo'][1], M['igloo'][0], M['cloth'][4]][c % 3]
    w = M['letters']
    mk.box(-0.58, 0.58, -0.58, 0.58, 0, 0.10, M['plastic_dark'], 0.02)
    mk.box(-0.54, 0.54, -0.54, 0.54, 0.10, 2.12, m, 0.04)
    vs = [
        (-0.57, -0.57, 2.12),
        (0.57, -0.57, 2.12),
        (0.57, 0.57, 2.12),
        (-0.57, 0.57, 2.12),
        (-0.42, -0.42, 2.30),
        (0.42, -0.42, 2.30),
        (0.42, 0.42, 2.30),
        (-0.42, 0.42, 2.30),
    ]
    mk.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], w)
    if mk.lod < 2:
        mk.box(-0.40, 0.40, 0.54, 0.565, 0.16, 2.02, w, 0.012)
        mk.box(-0.33, 0.33, 0.565, 0.572, 0.24, 1.10, m, 0.003)
        mk.box(-0.33, 0.33, 0.565, 0.572, 1.22, 1.72, m, 0.003)
        mk.box(0.30, 0.36, 0.565, 0.60, 1.12, 1.18, M['works_red'], 0.004)
        mk.tube([(-0.40, -0.40, 2.2), (-0.40, -0.40, 2.62)], 0.05, M['plastic_dark'], 9)
        for x in (-0.545, 0.545):
            for i in range(6):
                mk.box(x - 0.006, x + 0.006, -0.35, 0.35, 1.75 + i * 0.05, 1.77 + i * 0.05, M['plastic_dark'])


@kit
def scaffold(
    mk: Mesh, M: dict, n: int = 3, bay: float = 2.4, k: int = 4, net: int = 1, firm: float = 0, seed: int = 0
) -> None:
    """facade scaffolding: n bays, k lifts of 2 m over a passage of 2.35 m. The inner posts stand at y 0, the outer ones at y 0.75"""
    rnd = random.Random(seed)
    L = n * bay
    D = 0.75
    z0, H = 2.35, 2.0
    X = [-L / 2 + bay * i for i in range(n + 1)]
    Z = [z0 + H * i for i in range(k)]
    top = Z[-1] + 1.05
    s = M['steel']
    r = 8 if mk.lod == 0 else 6

    def T(a, b, q=0.024, m=s):
        return mk.tube([a, b], q, m, r)

    for x in X:
        for y in (0, D):
            T((x, y, 0.06), (x, y, top if y else Z[-1] + 0.05))
            mk.box(x - 0.075, x + 0.075, y - 0.075, y + 0.075, 0, 0.012, s) if mk.lod < 2 else None
            if mk.lod < 2:
                mk.box(x - 0.12, x + 0.12, y - 0.12, y + 0.12, -0.0, 0.035, M['rafter'], 0.004)
                mk.tube([(x, y, 0.10), (x, y, 0.20)], 0.034, s, 6)
                [
                    mk.lathe(
                        [(0.040, 0.35 + 0.34 * i), (0.040, 0.52 + 0.34 * i)],
                        x,
                        y,
                        M['machine_yellow'] if i % 2 == 0 else M['rubber'],
                        10,
                    )
                    for i in range(5)
                ] if y else None
        for z in Z:
            T((x, 0, z - 0.04), (x, D, z - 0.04))
            T((x, 0, z + 1.0), (x, D, z + 1.0)) if x in (X[0], X[-1]) else None
    for i, z in enumerate(Z):
        for y in (0, D):
            T((X[0], y, z - 0.06), (X[-1], y, z - 0.06))
        for q in (0.50, 1.0):
            T((X[0], D, z + q), (X[-1], D, z + q), 0.020)
        for j in range(n):
            a, b = X[j] + 0.03, X[j + 1] - 0.03
            for p in range(3 if mk.lod < 2 else 1):
                y0 = 0.04 + p * 0.225
                mk.box(
                    a,
                    b,
                    y0,
                    y0 + (0.21 if mk.lod < 2 else 0.67),
                    z - 0.035,
                    z + 0.005,
                    M['deck_steel'] if (seed + i) % 3 else M['rafter'],
                    0.003,
                )
            mk.box(a, b, D - 0.035, D - 0.015, z, z + 0.15, M['rafter'])
            if (i + j) % 2 == 0:
                T((X[j], D + 0.03, z), (X[j + 1], D + 0.03, z + H), 0.018) if i < k - 1 else None
        if mk.lod < 2 and i < k - 1:  # ladder through the decks, at alternating ends
            e = 1 if i % 2 else -1
            x = X[0] + bay * 0.5
            q = [(x + e * (0.75 - 1.5 * t), z + 2.05 * t) for t in (0, 1)]
            for y in (0.16, 0.50):
                mk.tube([(q[0][0], y, q[0][1]), (q[1][0], y, q[1][1])], 0.016, M['alu_dark'], 5)
            for u in range(7):
                t = (u + 0.5) / 7
                x_, z_ = q[0][0] + (q[1][0] - q[0][0]) * t, q[0][1] + (q[1][1] - q[0][1]) * t
                mk.tube([(x_, 0.16, z_), (x_, 0.50, z_)], 0.012, M['alu_dark'], 4)
    T((X[0], D + 0.03, 0.1), (X[1], D + 0.03, z0), 0.018)
    T((X[-1], D + 0.03, 0.1), (X[-2], D + 0.03, z0), 0.018)
    if net:  # debris netting over part of the front, a little slack
        lo = 0 if net == 1 else max(0, k - 2)
        for j in range(n):
            if net == 2 and j == n - 1 and n > 2:
                continue
            g, u = (8 if mk.lod == 0 else 3), []
            f = 6 * (k - lo) if mk.lod == 0 else k - lo
            za, zb = Z[lo] - 0.1, top - 0.02
            ph = rnd.uniform(0, 6)
            vs = [
                (
                    X[j] + bay * p / g,
                    D + 0.055 + 0.045 * math.sin(math.pi * p / g) * (1 + 0.7 * math.sin(3.3 * q + ph)),
                    za + (zb - za) * q / f,
                )
                for q in range(f + 1)
                for p in range(g + 1)
            ]
            uv = [(bay * p / g / 0.6, (zb - za) * q / f / 0.6) for q in range(f + 1) for p in range(g + 1)]
            fs = [
                (q * (g + 1) + p, q * (g + 1) + p + 1, (q + 1) * (g + 1) + p + 1, (q + 1) * (g + 1) + p)
                for q in range(f)
                for p in range(g)
            ]
            mk.add(vs, fs + [tuple(reversed(q)) for q in fs], M['net'], uvs=uv, smooth=True, closed=False)
    if firm >= 0:
        picture(mk, M, f'firm_{firm}', X[0] + bay * 0.5, D + 0.13, z0 + 0.28, 1.1)
    if mk.lod == 0:  # work going on
        for _ in range(2):
            x, z = rnd.uniform(X[0] + 0.4, X[-1] - 0.4), rnd.choice(Z[1:] or Z)
            mk.lathe(
                [(0.11, 0.005), (0.14, 0.26), (0.145, 0.265), (0.12, 0.25), (0.10, 0.02)], x, 0.24, M['rubber'], 12, z=z
            )


# ======================================================================== overhead
def curve(
    L: float, sag: float, dz: float = 0.0, n: int = 14, y: float = 0.0, z: float = 0.0
) -> list[tuple[float, ...]]:
    return [(-L / 2 + L * i / n, y, z + dz * i / n - 4 * sag * (i / n) * (1 - i / n)) for i in range(n + 1)]


@kit
def cable_span(mk: Mesh, M: dict, L: float = 8.0, n: int = 2, dz: float = 0.0, seed: int = 0) -> None:
    """wires from front to front along X, z 0 = where they are fixed on the wall at -L/2, dz higher on the other one"""
    rnd = random.Random(seed)
    c, s = M['cable'], M['steel']
    k = (16, 8, 4)[mk.lod]
    for e, z in ((-1, 0), (1, dz)):  # bracket with an insulator and a junction box
        x = e * L / 2
        mk.box(x - e * 0.0, x - e * 0.012, -0.05, 0.05, z - 0.16, z + 0.06, s)
        mk.tube([(x, 0, z), (x - e * 0.10, 0, z)], 0.009, s, 5)
        if mk.lod < 2:
            mk.lathe(
                [(0.018, -0.03), (0.03, -0.015), (0.018, 0), (0.03, 0.015), (0.018, 0.03)],
                x - e * 0.12,
                0,
                M['roof_tile3'],
                8,
                z=z,
            )
            mk.tube(
                [
                    (x - e * 0.16, 0, z),
                    (x - e * 0.10, 0.03, z - 0.12),
                    (x - e * 0.02, 0.05, z - 0.22),
                    (x - e * 0.02, 0.05, z - 0.5),
                ],
                0.008,
                c,
                4,
            )
    a = L - 0.28
    for i in range(n):
        g = a * rnd.uniform(0.018, 0.045)
        mk.swing = lambda x, y, z, g=g: (4 * g * max(0.0, (x / a + 0.5) * (0.5 - x / a)), 0.0)
        w = rnd.uniform(-0.03, 0.03)
        if i == 0:  # two strands wound around each other
            P = curve(a, g, dz, (48, 12, 4)[mk.lod])
            for q in range(2 if mk.lod == 0 else 1):
                mk.tube(
                    [
                        (x, y + 0.010 * math.cos(j * 1.3 + q * math.pi), z + 0.010 * math.sin(j * 1.3 + q * math.pi))
                        for j, (x, y, z) in enumerate(P)
                    ],
                    0.010 if mk.lod == 0 else 0.016,
                    M['cable_hung'],
                    5,
                )
        else:
            mk.tube(curve(a, g, dz, k, w, -0.02 * i), 0.0065, M['cable_hung'], 4)


@kit
def pole_wires(mk: Mesh, M: dict, L: float = 28.0, n: int = 3, tel: float = 1, dz: float = 0.0) -> None:
    """conductors between two utility poles, z 0 = the insulators"""
    k = (20, 10, 5)[mk.lod]
    mk.swing = lambda x, y, z: (L * 0.064 * max(0.0, (x / L + 0.5) * (0.5 - x / L)), 0.0)
    for i in range(n):
        mk.tube(
            curve(L, L * 0.014, dz, k, (i - (n - 1) / 2) * 0.62, 0.0),
            0.007 if mk.lod < 2 else 0.012,
            M['cable_hung'],
            5,
        )
    if tel:
        for y, z, r in ((0.0, -1.25, 0.017), (0.05, -1.42, 0.010)):
            mk.tube(curve(L, L * 0.018, dz, k, y + 0.14, z), r, M['cable_hung'], 5)


@kit
def utility_pole(mk: Mesh, M: dict, h: float = 8.4, st: int = 0, tr: float = 0, n: int = 3) -> None:
    """wooden or concrete pole, the wires along X at height h"""
    m = M['pole_wood'] if st == 0 else M['concrete']
    s = M['alu_dark']
    g = M['roof_tile3']
    if st == 0:
        mk.lathe([(0.155, -0.1), (0.15, 0.4), (0.105, h + 0.25), (0.09, h + 0.30)], 0, 0, m, 14)
    else:
        mk.prism([(-0.17, -0.1), (0.17, -0.1), (0.09, h + 0.25), (-0.09, h + 0.25)], -0.11, 0.11, m)
    a = (n - 1) * 0.31 + 0.18
    mk.box(-0.05, 0.05, -a, a, h - 0.22, h - 0.10, M['timber'] if st == 0 else s, 0.01)
    for i in range(n):
        y = (i - (n - 1) / 2) * 0.62
        y += 0.0 if abs(y) > 0.1 else 0
        mk.lathe(
            [(0.012, -0.10), (0.045, -0.09), (0.03, -0.06), (0.05, -0.05), (0.03, -0.02), (0.02, 0.0)],
            0,
            y,
            g,
            10,
            z=h - 0.012,
        ) if abs(y) > 0.1 or n % 2 == 0 else mk.lathe(
            [(0.012, 0.25), (0.045, 0.26), (0.03, 0.29), (0.02, 0.30)], 0, y, g, 10, z=h
        )
    if mk.lod < 2:
        for y in (-1, 1):
            mk.tube([(0.05, y * a * 0.75, h - 0.2), (0.05, 0, h - 0.75)], 0.014, s, 5)
        mk.box(-0.03, 0.03, 0.10, 0.16, h - 1.5, h - 1.2, s)
        mk.box(-0.10, 0.10, 0.11, 0.20, 1.45, 1.85, M['jbox'], 0.01)
        mk.tube([(0, 0.13, 1.85), (0, 0.13, 2.6), (0, 0.115, h - 1.5)], 0.016, s, 6)
        for i in range(8):
            e = 1 if i % 2 else -1
            mk.tube([(0, 0, 2.7 + i * 0.42), (e * 0.27, 0, 2.7 + i * 0.42)], 0.009, s, 4)
    if tr:  # transformer
        z = h - 2.35
        mk.lathe([(0.24, 0), (0.27, 0.03), (0.27, 0.72), (0.24, 0.78), (0.10, 0.82)], 0, -0.45, M['jbox'], 18, z=z)
        mk.box(-0.05, 0.05, -0.22, -0.09, z + 0.15, z + 0.60, s)
        for x in (-0.12, 0.12):
            mk.lathe([(0.03, 0), (0.045, 0.04), (0.025, 0.07), (0.04, 0.11), (0.02, 0.16)], x, -0.45, g, 8, z=z + 0.80)
            mk.tube(
                [(x, -0.45, z + 0.96), (x * 0.5, -0.40, h - 0.5), (0, -0.5 if x < 0 else 0.5, h - 0.10)],
                0.006,
                M['cable'],
                4,
            )


# ======================================================================== paint and paper on walls
@kit
def graffito(mk: Mesh, M: dict, n: str = 'tag_0', s: float = 1.0) -> None:
    if mk.lod < 2 or getattr(mk, 'mid', False):
        picture(mk, M, n, 0, 0.02 if getattr(mk, 'mid', False) else 0, 0, s)


@kit
def bills(mk: Mesh, M: dict, seed: int = 0, cols: int = 3, rows: int = 1) -> None:
    """posters pasted next to and over each other; the top layer is the newest"""
    if mk.lod == 2 and not getattr(mk, 'mid', False):
        return
    rnd = random.Random(seed)
    y0 = 0.02 if mk.lod == 2 else 0
    k = 0
    good, torn = atlas.POSTERS[:10], atlas.POSTERS[10:]
    w, h = atlas.size('poster_0')
    run = rnd.choice(good)
    for r in range(rows):
        for c in range(cols):
            x, z = (c - (cols - 1) / 2) * (w - 0.01), r * (h - 0.02)
            for name in ([rnd.choice(torn)] if rnd.random() < 0.6 else []) + (
                [run if rnd.random() < 0.5 else rnd.choice(good)] if rnd.random() < 0.86 else []
            ):
                picture(
                    mk,
                    M,
                    name,
                    x + rnd.uniform(-0.03, 0.03),
                    y0 + 0.0012 * k,
                    z + rnd.uniform(-0.03, 0.03),
                    1,
                    rnd.uniform(-0.035, 0.035),
                )
                k += 1


@kit
def notice(mk: Mesh, M: dict, n: str = 'sale_es') -> None:
    if mk.lod < 2:
        picture(mk, M, n)


@kit
def poster_column(mk: Mesh, M: dict, seed: int = 0) -> None:
    """advertising column with posters all around"""
    rnd = random.Random(seed)
    R = 0.60
    f = M['frame'][2]
    n = 32
    mk.lathe(
        [
            (0.70, 0),
            (0.70, 0.10),
            (0.64, 0.16),
            (R, 0.22),
            (R, 2.72),
            (0.66, 2.78),
            (0.74, 2.84),
            (0.74, 2.92),
            (0.66, 2.98),
            (0.50, 3.16),
            (0.24, 3.32),
            (0.09, 3.38),
            (0.05, 3.50),
            (0.075, 3.56),
            (0.05, 3.62),
            (0.01, 3.72),
        ],
        0,
        0,
        f,
        n,
    )
    mk.lathe([(R + 0.004, 0.30), (R + 0.004, 2.64)], 0, 0, M['cornice'], n)
    w, h = atlas.size('poster_0')
    per = 7
    q = (w * 1.03) / R
    names = atlas.POSTERS[:10]
    for r in range(3):
        for i in range(per):
            a0 = i * math.tau / per + r * 0.4 + rnd.uniform(-0.02, 0.02)
            z = 0.34 + r * (h + 0.04) + rnd.uniform(-0.01, 0.02)
            name = rnd.choice(names)
            u0, v0, u1, v1 = atlas.uv(name)
            g = 4 if mk.lod == 0 else 2
            vs = [
                ((R + 0.012) * math.cos(a0 + q * j / g), (R + 0.012) * math.sin(a0 + q * j / g), z + e * h)
                for e in (0, 1)
                for j in range(g + 1)
            ]
            mk.add(
                vs,
                [(j, j + 1, g + 2 + j, g + 1 + j) for j in range(g)],
                M['posters'],
                uvs=[(u0 + (u1 - u0) * j / g, (v0, v1)[e]) for e in (0, 1) for j in range(g + 1)],
                smooth=True,
                closed=False,
            )
