"""Cars, trucks, boats and yard machines. Origin on the ground (boats: waterline), length along Y, front towards +Y."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math
from pathlib import Path
import numpy as np

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}
DIR = Path(__file__).resolve().parent.parent / 'assets' / 'vehicles'


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def loft(
    mk: Mesh, secs: list[list], mat: bpy.types.Material | Callable, smooth: bool = True, caps: bool = True
) -> None:
    """skin through closed cross-sections with the same number of points; mat: one material or f(section, side)"""
    k = len(secs[0])
    vs = [p for s in secs for p in s]
    by = {}
    for i in range(len(secs) - 1):
        for a in range(k):
            m = mat(i, a) if callable(mat) else mat
            by.setdefault(m.name, (m, []))[1].append(
                (i * k + a, i * k + (a + 1) % k, (i + 1) * k + (a + 1) % k, (i + 1) * k + a)
            )
    if caps:
        m = mat(0, 0) if callable(mat) else mat
        by.setdefault(m.name, (m, []))[1].extend(
            [tuple(reversed(range(k))), tuple((len(secs) - 1) * k + a for a in range(k))]
        )
    c = [sum(p[i] for p in vs) / len(vs) for i in range(3)]
    allf = [f for _, fs in by.values() for f in fs]  # outside out for the whole skin at once
    vol = 0.0
    for f in allf:
        a = [vs[f[0]][i] - c[i] for i in range(3)]
        for j in range(1, len(f) - 1):
            b, d = [vs[f[j]][i] - c[i] for i in range(3)], [vs[f[j + 1]][i] - c[i] for i in range(3)]
            vol += (
                a[0] * (b[1] * d[2] - b[2] * d[1])
                + a[1] * (b[2] * d[0] - b[0] * d[2])
                + a[2] * (b[0] * d[1] - b[1] * d[0])
            )
    for m, fs in by.values():
        mk.add(vs, [tuple(reversed(f)) for f in fs] if vol < 0 else fs, m, closed=False, crease=0.7 if smooth else 0)


def curve(pts: list[tuple[float, float]]) -> Callable:
    """smooth, without overshoot (monotone cubic)"""
    n = len(pts)
    X, Y = [p[0] for p in pts], [p[1] for p in pts]
    d = [(Y[i + 1] - Y[i]) / (X[i + 1] - X[i]) for i in range(n - 1)]
    m = (
        [d[0]]
        + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)]
        + [d[-1]]
    )

    def f(x):
        x = min(max(x, X[0]), X[-1])
        i = min(max(sum(q <= x for q in X) - 1, 0), n - 2)
        h = X[i + 1] - X[i]
        t = (x - X[i]) / h
        return (
            Y[i] * (1 + 2 * t) * (1 - t) ** 2
            + h * m[i] * t * (1 - t) ** 2
            + Y[i + 1] * t * t * (3 - 2 * t)
            + h * m[i + 1] * t * t * (t - 1)
        )

    return f


def wheel(mk: Mesh, M: dict, x: float, y: float, r: float = 0.33, w: float = 0.22, s: float = 1) -> None:
    """wheel of a machine: tyre, steel disc with its bolts. s: side the rim looks at"""
    sg = (30, 14, 8)[min(mk.lod, 2)]

    def ring(q, o):
        return [
            (x + s * o, y + q * math.cos(k * math.tau / sg), r + q * math.sin(k * math.tau / sg)) for k in range(sg)
        ]

    if mk.lod >= 2:
        loft(mk, [ring(r, -w / 2), ring(r, w / 2)], M['rubber'])
        d = ring(r * 0.62, w / 2 + 0.004)
        mk.add(d, [tuple(range(sg))], M['steel'], closed=False)
        return
    loft(
        mk,
        [
            ring(r * 0.70, -w / 2 + 0.01),
            ring(r * 0.90, -w / 2),
            ring(r * 0.975, -w * 0.42),
            ring(r, -w * 0.28),
            ring(r, w * 0.28),
            ring(r * 0.975, w * 0.42),
            ring(r * 0.90, w / 2),
            ring(r * 0.72, w / 2 - 0.004),
            ring(r * 0.69, w / 2 - 0.02),
        ],
        M['rubber'],
        caps=False,
    )
    loft(
        mk,
        [
            ring(r * 0.70, w / 2 - 0.012),
            ring(r * 0.665, w / 2 - 0.014),
            ring(r * 0.64, w / 2 - 0.045),
            ring(r * 0.56, w / 2 - 0.075),
            ring(r * 0.40, w / 2 - 0.05),
            ring(r * 0.27, w / 2 - 0.045),
            ring(r * 0.25, w / 2 - 0.02),
            ring(r * 0.12, w / 2 - 0.008),
            ring(0.002, w / 2 - 0.008),
        ]
        if mk.lod == 0
        else [ring(r * 0.70, w / 2 - 0.012), ring(r * 0.60, w / 2 - 0.06), ring(0.002, w / 2 - 0.02)],
        M['steel'],
        caps=False,
    )
    if mk.lod == 0:
        if r > 0.22:
            for k in range(28):  # tread: blocks on both shoulders
                a = k * math.tau / 28
                c, q = math.cos(a), math.sin(a)
                t = 0.30 * math.pi * r / 28
                for o in (-1, 1):
                    X = sorted((x + o * w * 0.10, x + o * w * 0.40))
                    mk.add(
                        [
                            (u, y + c * h - q * t * g, r + q * h + c * t * g)
                            for u in X
                            for h, g in ((r * 0.985, -1), (r * 0.985, 1), (r + 0.008, 0.8), (r + 0.008, -0.8))
                        ],
                        [(3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2), (0, 1, 2, 3), (4, 7, 6, 5)],
                        M['rubber'],
                        closed=False,
                    )
        for k in range(8 if r > 0.3 else 5):
            a = k * math.tau / (8 if r > 0.3 else 5)
            mk.lathe(
                [(0.011 + r * 0.01, 0), (0.011 + r * 0.01, 0.02), (0.003, 0.022)]
                if s > 0
                else [(0.003, -0.022), (0.011 + r * 0.01, -0.02), (0.011 + r * 0.01, 0)],
                0,
                0,
                M['steel'],
                6,
            ) if 0 else None
            c, q = math.cos(a) * r * 0.335, math.sin(a) * r * 0.335
            e = 0.010 + r * 0.012
            mk.add(
                [
                    (x + s * o, y + c + e * math.cos(b), r + q + e * math.sin(b))
                    for o in (w / 2 - 0.055, w / 2 - 0.028)
                    for b in (i * math.tau / 6 for i in range(6))
                ],
                [tuple(range(6, 12))] + [(i, (i + 1) % 6, 6 + (i + 1) % 6, 6 + i) for i in range(6)],
                M['plastic_dark'],
                closed=False,
            )
        for k in range(8 if r > 0.3 else 0):  # holes in the disc
            a = (k + 0.5) * math.tau / 8
            c, q = math.cos(a) * r * 0.485, math.sin(a) * r * 0.485
            e = r * 0.055
            mk.add(
                [
                    (x + s * (w / 2 - 0.055), y + c + e * math.cos(b), r + q + e * math.sin(b))
                    for b in (i * math.tau / 8 for i in range(8))
                ],
                [tuple(range(8))],
                M['plastic_dark'],
                closed=False,
            )


# the cars that a kind of car stands for, and the ones that are never painted in one of the brighter colours
CAR = {
    'hatch': ['golf', 'countryman', 'hatch', 'compact'],
    'sedan': ['corolla', 'sedan99', 'model3', 'sedan94'],
    'suv': ['duster', 'tucson', 'x4'],
    'estate': ['v60'],
    'van': ['ducato', 'titan'],
}
PARTS = [
    'paint',
    'glass',
    'dark',
    'chrome',
    'steel',
    'rubber',
    'white',
    'red',
    'amber',
    'inside',
    'light',
    'seat',
]  # scripts/make_vehicles.py
_file: dict = {}


def vehicle(
    mk: Any,
    M: dict,
    name: str,
    paint: bpy.types.Material,
    plate: int = 0,
    at: tuple[float, ...] = (0, 0, 0),
    swap: dict[str, bpy.types.Material] | None = None,
    scale: tuple[float, ...] = (1, 1, 1),
) -> None:
    """one of the models of assets/vehicles. plate: which number plate; swap: other materials for some of its parts"""
    if name not in _file:
        with np.load(DIR / f'{name}.npz') as z:
            _file[name] = {k: z[k] for k in z.files}
    Z = _file[name]
    l = min(mk.lod, 2)
    P = Z[f'p_{l}'] / 32767.0 * Z[f'b_{l}'] * scale + at
    N = Z[f'n_{l}'] / 127.0
    F = Z[f'f_{l}'].astype(int)
    C = Z[f'c_{l}']
    mats = {
        'paint': paint,
        'glass': M['car_window'] if l == 0 else M['car_glass'],
        'dark': M['plastic_dark'],
        'chrome': M['chrome'],
        'steel': M['wheel_rim'],
        'rubber': M['rubber'],
        'white': M['lamp_white'],
        'red': M['lamp_red'],
        'amber': M['lamp_amber'],
        'inside': M['plastic_dark'],
        'light': M['wear']['grey'],
        'seat': M['wear']['anthracite'],
        **(swap or {}),
    }
    b = len(mk.v)
    mk.v += [tuple(p) for p in P.tolist()]
    n = [tuple(q) for q in N.tolist()]
    for k, p in enumerate(PARTS):
        for f in F[C[k] : C[k + 1]].tolist():
            mk.f.append(tuple(b + i for i in f))
            mk.m.append(mats[p])
            mk.s.append(True)
            mk.uv.append(None)
            mk.n.append([n[i] for i in f])
    for m, s, u in Z['plates'].astype(float) if l < 2 else ():
        m, s, u = m * scale + at, s * scale, u * scale
        t = np.cross(s, u)
        m = m + t / np.linalg.norm(t) * 0.003
        v = 1 - plate % 8 / 8
        mk.card(
            *(tuple(m + s * i + u * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))),
            M['number_plate'],
            uv=(0, v - 0.125, 1, v),
        )


@kit
def car(mk: Mesh, M: dict, st: str = 'hatch', c: int = 0) -> None:
    """a parked car, c: 0-9 its colour (and which one of its kind)"""
    kinds = CAR[st]
    vehicle(mk, M, kinds[c % len(kinds)], M['paint_car'][c], plate=c * 3 + len(st))


@kit
def truck(mk: Mesh, M: dict, c: int = 0, L: float = 13.0) -> None:
    """tractor and box trailer, front towards +Y"""
    P, D, S = M['paint_car'][[0, 4, 3, 6, 5][c]], M['plastic_dark'], M['steel']
    w = 1.25
    f = L / 2
    T = M['tarp'][c]
    vehicle(mk, M, 'shacman', P, c, at=(0, f - 2.88, 0))
    y1 = f - 2.75
    y0 = -f + 0.06
    z0, z1 = 1.22, 3.92  # (the back of the cab is 2.4 m behind its front)
    mk.box(-w, w, y0, y1, z0, z1, T, 0.03)
    mk.box(-0.52, -0.40, y0 + 0.2, y1 - 0.3, 0.98, z0, D)
    mk.box(0.40, 0.52, y0 + 0.2, y1 - 0.3, 0.98, z0, D)
    for z in (z0 - 0.04, z1 - 0.06):  # frame of the box, top and bottom
        for s in (-1, 1):
            mk.box(s * (w - 0.02), s * (w + 0.012), y0, y1, z, z + 0.10, S)
    n = 9 if mk.lod == 0 else 0
    for i in range(n + 1 if n else 0):  # posts under the cover
        y = y0 + (y1 - y0) * i / n
        for s in (-1, 1):
            mk.box(s * w, s * (w + 0.010), max(y - 0.03, y0), min(y + 0.03, y1), z0 + 0.06, z1 - 0.06, T, 0.004)
    mk.box(-w, w, y0 - 0.05, y0, z0 - 0.04, z1 + 0.02, S, 0.01)
    if mk.lod < 2:
        for s in (-1, 1):
            mk.box(
                s * 0.02, s * (w - 0.06), y0 - 0.07, y0 - 0.05, z0 + 0.04, z1 - 0.06, T, 0.008
            )  # doors with their locking bars
            for x in (0.32, 0.82):
                mk.tube([(s * x, y0 - 0.095, z0 - 0.02), (s * x, y0 - 0.095, z1 - 0.02)], 0.017, S, 6)
                if mk.lod == 0:
                    [
                        mk.box(s * x - 0.035, s * x + 0.035, y0 - 0.12, y0 - 0.07, z, z + 0.05, S, 0.006)
                        for z in (z0 + 0.12, z0 + 1.0, z1 - 0.3)
                    ]
                    mk.tube([(s * x, y0 - 0.115, z0 + 0.75), (s * (x + 0.28), y0 - 0.115, z0 + 0.72)], 0.012, S, 5)
            mk.tube([(s * 0.95, y1 - 2.1, 0.98), (s * 0.95, y1 - 2.1, 0.22)], 0.055, S, 8)
            mk.box(s * 0.95 - 0.12, s * 0.95 + 0.12, y1 - 2.24, y1 - 1.96, 0.16, 0.22, S)  # legs
            for z in (0.55, 0.85):
                mk.box(
                    s * (w - 0.06),
                    s * (w - 0.02),
                    y0 + 4.5,
                    y1 - 2.7,
                    z,
                    z + 0.12,
                    M.get('alu_light', S),
                    0.01,
                )  # guard along the side
            for y in (y0 + 4.6, y1 - 2.8):
                mk.box(s * (w - 0.10), s * (w - 0.06), y - 0.03, y + 0.03, 0.5, z0, D)
            mk.box(s * 0.74, s * 1.16, y0 - 0.10, y0 - 0.03, 0.78, 0.92, M['lamp_red'], 0.01)
            mk.box(s * 0.62, s * 0.73, y0 - 0.10, y0 - 0.03, 0.78, 0.92, M['lamp_amber'], 0.01)
        mk.box(-1.2, 1.2, y0 - 0.06, y0 + 0.02, 0.50, 0.62, D, 0.01)
        mk.card(
            (0.26, y0 - 0.101, 0.79),
            (-0.26, y0 - 0.101, 0.79),
            (-0.26, y0 - 0.101, 0.90),
            (0.26, y0 - 0.101, 0.90),
            M['number_plate'],
            uv=(0, 0.5, 1, 0.625),
        )
        mk.box(-1.18, 1.18, y0 - 0.02, y0 + 0.06, 0.76, 0.94, D)
    for y in (y0 + 1.3, y0 + 2.55, y0 + 3.8):
        if mk.lod < 2:
            mk.tube([(-0.9, y, 0.50), (0.9, y, 0.50)], 0.07, D, 6)
        for q in (-1, 1):
            wheel(mk, M, q * (w - 0.19), y, 0.50, 0.36, q)
        if mk.lod == 0:
            for q in (-1, 1):
                mk.tube(
                    [
                        (q * (w - 0.19), y + 0.58 * math.cos(a), 0.50 + 0.58 * math.sin(a))
                        for a in (0.35, 0.8, 1.3, 1.85, 2.35, 2.8)
                    ],
                    0.012,
                    D,
                    4,
                )


@kit
def forklift(mk: Mesh, M: dict) -> None:
    """counterbalance truck: rounded counterweight, seat, roof guard, mast with chains, fork"""
    Y, D, S = M['machine_yellow'], M['plastic_dark'], M['steel']
    near = mk.lod == 0
    mk.slab(
        [
            (-1.02, 0.30),
            (0.52, 0.30),
            (0.55, 0.42),
            (0.55, 0.86),
            (0.46, 0.98),
            (0.30, 1.00),
            (0.26, 0.62),
            (-0.08, 0.58),
            (-0.12, 0.98),
            (-1.02, 1.02),
        ],
        -0.50,
        0.50,
        Y,
        0.06,
        0.035,
    )
    mk.slab(
        [(-1.16, 0.34), (-0.74, 0.30), (-0.74, 1.06), (-1.00, 1.08), (-1.13, 0.98), (-1.18, 0.70)],
        -0.53,
        0.53,
        D,
        0.10,
        0.07,
    )  # counterweight
    mk.slab([(-0.62, 0.98), (-0.14, 0.98), (-0.12, 1.06), (-0.16, 1.12), (-0.62, 1.10)], -0.25, 0.25, D, 0.03, 0.03)
    mk.slab([(-0.72, 1.10), (-0.60, 1.08), (-0.62, 1.50), (-0.68, 1.58), (-0.76, 1.55)], -0.24, 0.24, D, 0.03, 0.03)
    for x in (-0.46, 0.46):
        mk.tube(
            [(x, -0.98, 1.04), (x, -0.86, 1.98), (x, -0.76, 2.10), (x, 0.14, 2.12), (x, 0.26, 2.06), (x, 0.48, 0.96)],
            0.026,
            D,
            8,
        )
    for i in range(7 if mk.lod < 2 else 0):
        mk.box(-0.46, 0.46, -0.66 + i * 0.13, -0.635 + i * 0.13, 2.095, 2.135, D)
    if mk.lod == 2:
        mk.box(-0.46, 0.46, -0.76, 0.14, 2.10, 2.13, D)
    for x in (-0.30, 0.30):
        mk.box(x - 0.055, x + 0.055, 0.62, 0.74, 0.08, 2.22, D, 0.006)
        mk.box(
            x - 0.035 * (1 if x > 0 else -1) - 0.02,
            x - 0.035 * (1 if x > 0 else -1) + 0.02,
            0.64,
            0.765,
            0.12,
            2.18,
            S,
            0.004,
        )
        mk.prism(
            [(0.78, 0.08), (1.84, 0.09), (1.84, 0.105), (0.83, 0.135), (0.83, 0.78), (0.78, 0.78)],
            x - 0.055,
            x + 0.055,
            S,
            'yz',
        )
        if mk.lod < 2:
            mk.tube([(x * 0.55, 0.68, 0.12), (x * 0.55, 0.68, 1.45)], 0.032, D, 10)
            mk.tube([(x * 0.55, 0.68, 1.45), (x * 0.55, 0.68, 2.12)], 0.02, S, 8)
        if near:
            mk.tube([(x * 0.22, 0.735, 0.4), (x * 0.22, 0.735, 2.12)], 0.010, D, 4)
    for z in (0.32, 0.70):
        mk.box(-0.46, 0.46, 0.735, 0.78, z, z + 0.09, D, 0.006)
    mk.box(-0.36, 0.36, 0.63, 0.73, 2.14, 2.20, D, 0.006)
    mk.box(-0.36, 0.36, 0.63, 0.73, 1.10, 1.16, D, 0.006)
    if mk.lod < 2:  # load guard, wheel, levers, lamps, light on the roof
        for x in (-0.44, -0.22, 0, 0.22, 0.44):
            mk.box(x - 0.012, x + 0.012, 0.745, 0.770, 0.78, 1.22, D)
        mk.box(-0.452, 0.452, 0.745, 0.770, 1.20, 1.235, D)
        mk.tube([(0, 0.34, 0.98), (0, 0.20, 1.22)], 0.022, D, 8)
        c, q = math.cos(0.9), math.sin(0.9)
        mk.tube(
            [
                (0.15 * math.cos(a), 0.19 + 0.15 * math.sin(a) * c, 1.24 + 0.15 * math.sin(a) * q)
                for a in (i * math.tau / 18 for i in range(18))
            ],
            0.012,
            D,
            6,
            closed=True,
        )
        for x in (-0.40, 0.40):
            mk.lathe([(0.05, 0), (0.055, 0.05), (0.045, 0.055)], x, 0.46, M['lamp_white'], 12, z=1.86, axis='y')
            mk.box(x - 0.05, x + 0.05, -1.02, -0.98, 1.10, 1.17, M['lamp_red'], 0.006)
        mk.lathe(
            [(0.05, 0), (0.05, 0.02), (0.042, 0.025), (0.045, 0.09), (0.03, 0.11)],
            0.30,
            -0.62,
            M['lamp_amber'],
            12,
            z=2.13,
        )
    if near:
        for i in range(3):
            mk.tube([(0.22 + i * 0.05, 0.36, 0.98), (0.23 + i * 0.05, 0.30, 1.14)], 0.007, D, 5)
            mk.lathe([(0.004, -0.02), (0.016, 0), (0.004, 0.02)], 0.23 + i * 0.05, 0.30, D, 8, z=1.15)
        mk.box(-0.502, 0.502, -0.60, -0.10, 0.66, 0.74, D, 0.002)
        mk.box(-0.36, -0.16, -0.10, 0.24, 0.580, 0.592, D)
    for q in (-1, 1):
        wheel(mk, M, q * 0.45, 0.32, 0.30, 0.2, q)
        wheel(mk, M, q * 0.43, -0.80, 0.24, 0.18, q)


@kit
def boat(mk: Mesh, M: dict, c: int = 0, sand: float = 0, z: float = 0) -> None:
    """wooden fishing boat, 4.6 m, clinker built; sand: drawn up on the beach"""
    col = [M['cloth'][1], M['door_col'][5], M['cloth'][3], M['door_col'][0]][c % 4]
    W, D = M['frame'][0], M['deck']
    up = z + (0.02 if sand else -0.22)
    near = mk.lod == 0
    B, K, H = (
        curve(p)
        for p in (
            [(-2.2, 0.60), (-1.5, 0.82), (-0.2, 0.93), (1.0, 0.80), (1.75, 0.47), (2.15, 0.20), (2.36, 0.02)],
            [(-2.2, 0.06), (-1.4, 0.01), (0, 0), (1.2, 0.02), (1.8, 0.10), (2.2, 0.30), (2.36, 0.62)],
            [(-2.2, 0.74), (-1.0, 0.665), (0.2, 0.68), (1.4, 0.79), (2.36, 1.05)],
        )
    )
    n = (18, 9, 5)[mk.lod]
    Y = [-2.2 + 4.56 * (1 - (1 - i / n) ** 1.25) for i in range(n + 1)]
    ns = (6, 3, 2)[mk.lod]

    def F(t):
        return math.sin(math.pi / 2 * min(1, t * 1.02)) ** 0.62 if t < 1 else 1.0  # half width over the height

    T = (
        [0]
        + ([v for i in range(1, ns) for v in (i / ns - 0.001, i / ns)] if near else [i / ns for i in range(1, ns)])
        + [1]
    )

    def ring(y, inner):
        """one cross-section of the hull, outside or inside"""
        b, k, h = B(y), K(y), H(y)
        w = 0.032 if inner else 0
        R = []
        for i, t in enumerate(T):
            q = F(t)
            lip = (
                (0.013 if near and i % 2 == 0 and 0 < i < len(T) - 1 else 0) if not inner else 0
            )  # every plank stands on the one below
            R.append(
                (
                    max(0.004, b * q - w * (1 if t else 0) + lip - 0.012 * near),
                    k + (h - k) * t**1.35 + (w if inner and t < 1 else 0),
                )
            )
        return [(-x, y, up + zz) for x, zz in reversed(R)] + [(x, y, up + zz) for x, zz in R[1:] if True]

    m = 2 * len(T) - 1
    O = [ring(y, False) for y in Y]
    I = [ring(min(y, 2.30), True) for y in Y]
    I[0] = [(x, -2.165, q) for x, _, q in I[0]]
    for part, mat in ((lambda t: t < 0.58, W), (lambda t: t >= 0.58, col)):
        fs = [
            (i * m + a, i * m + a + 1, (i + 1) * m + a + 1, (i + 1) * m + a)
            for i in range(n)
            for a in range(m - 1)
            if part(abs(a + 0.5 - (m - 1) / 2) / ((m - 1) / 2))
        ]
        mk.add([p for r in O for p in r], fs, mat, closed=False, crease=0.5)
    mk.add(
        [p for r in I for p in r],
        [(i * m + a, i * m + a + 1, (i + 1) * m + a + 1, (i + 1) * m + a) for i in range(n) for a in range(m - 1)],
        D,
        closed=False,
        crease=0.8,
    )
    mk.add(O[0], [tuple(range(m))], col, closed=False)
    mk.add(I[0], [tuple(range(m))], D, closed=False)
    prof = [(-0.022, -0.03), (0.022, -0.03), (0.022, 0.012), (-0.022, 0.012)]  # gunwale, stem and keel
    for s in (-1, 1):
        mk.sweep(
            [(s * (B(y) - 0.014), y, up + H(y)) for y in Y], [(a, b) for a, b in prof], D, normal=(0, 0, 1), caps=True
        )
    mk.sweep(
        [(0, y, up + K(y) - 0.01) for y in Y] + [(0, 2.37, up + 1.09)],
        [(-0.035, -0.022), (0.03, -0.022), (0.03, 0.022), (-0.035, 0.022)],
        D,
        normal=(1, 0, 0),
    )
    mk.box(-B(-2.2), B(-2.2), -2.225, -2.165, up + H(-2.2) - 0.04, up + H(-2.2) + 0.014, D, 0.006)
    seat = up + 0.47
    for y, w in ((-1.55, 0.30), (-0.15, 0.24), (1.15, 0.24)):
        h = 0.47
        t = max(0.05, min(1, (h - K(y)) / (H(y) - K(y)))) ** (1 / 1.35)
        b = B(y) * F(t) - 0.045
        mk.turned = True
        mk.box(-b, b, y - w / 2, y + w / 2, seat - 0.03, seat, D, 0.006)
        mk.turned = False
    y = 0.1
    t = (0.17 / H(y)) ** (1 / 1.35)
    mk.box(-B(y) * F(t) * 0.72, B(y) * F(t) * 0.72, -1.85, 1.35, up + 0.15, up + 0.17, D)  # boards on the bottom
    if mk.lod < 2:
        for s in (-1, 1):  # oars laid on the thwarts, blades forward
            mk.tube([(s * 0.34, -1.75, seat + 0.03), (s * 0.28, 1.05, seat + 0.03)], 0.020, D, 8)
            mk.slab(
                [
                    (s * 0.28 - 0.02, 1.0),
                    (s * 0.28 + 0.02, 1.0),
                    (s * 0.28 + 0.06, 1.3),
                    (s * 0.28 + 0.055, 1.62),
                    (s * 0.28 - 0.055, 1.62),
                    (s * 0.28 - 0.06, 1.3),
                ],
                seat + 0.02,
                seat + 0.038,
                D,
                0.02,
                0.004,
                'xy',
            )
            for y in (-0.75, 0.45):
                mk.lathe(
                    [(0.012, 0), (0.012, 0.05), (0.022, 0.055), (0.022, 0.075), (0.012, 0.08)],
                    s * (B(y) - 0.012),
                    y,
                    M['steel'],
                    8,
                    z=up + H(y),
                )
    if near:
        for y in [-1.8 + i * 0.38 for i in range(10)]:  # ribs
            P = [(x * 0.985, y, q + 0.008) for x, _, q in ring(y, True)]
            mk.sweep(
                P, [(-0.012, -0.016), (0.012, -0.016), (0.012, 0.016), (-0.012, 0.016)], D, normal=(0, 1, 0), caps=False
            )
        mk.lathe(
            [(0.05, 0), (0.12, 0.01), (0.13, 0.03), (0.09, 0.05), (0.10, 0.07), (0.03, 0.075)],
            0.02,
            1.62,
            M['rope'] if 'rope' in M else M['straw'],
            14,
            z=up + 0.36,
        )
        mk.tube(
            [
                (0, 2.30, up + 0.82),
                (0, 2.42, up + 0.80),
                (0, 2.47, up + 0.70),
                (0, 2.42, up + 0.62),
                (0, 2.34, up + 0.64),
            ],
            0.010,
            M['steel'],
            6,
        )
