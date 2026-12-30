"""What stands around the aircraft: passenger bridges, tractors, trolleys, belt loaders, stairs, catering and fuel lorries, buses, fire
engines, cones, floodlight masts, signs, lights and aerials. Machines: origin on the ground in the middle, front towards +Y (SIZE has the
ground each one takes, for the plan). mk.lod 0 to 2, the big ones 0 to 3."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math
from vehicle_kits import loft, wheel
from meshkit import Mesh, round_poly

if TYPE_CHECKING:
    import bpy


KITS: dict[str, Callable] = {}
SIZE = {  # width and length on the ground
    'pushback': (2.7, 6.0),
    'bag_tug': (1.4, 2.9),
    'bag_train': (1.6, 14.4),
    'uld_train': (2.6, 13.0),
    'belt_loader': (2.1, 8.2),
    'gpu': (1.7, 4.2),
    'stair_truck': (2.5, 8.6),
    'catering': (2.6, 8.6),
    'fuel_truck': (2.6, 10.6),
    'hydrant': (2.3, 6.4),
    'service_truck': (2.1, 6.0),
    'apron_bus': (3.0, 13.8),
    'fire_engine': (3.1, 11.6),
    'high_loader': (3.4, 8.8),
    'air_start': (2.0, 4.6),
    'follow_me': (1.9, 4.6),
    'cone': (0.4, 0.4),
    'chock': (0.5, 0.5),
    'extinguisher': (0.7, 0.9),
}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def rails(
    mk: Mesh,
    m: bpy.types.Material,
    runs: list[list[tuple]],
    h: float = 1.05,
    r: float = 0.022,
    mid: bool = True,
    step: float = 1.5,
) -> None:
    """handrails along paths of floor points"""
    if mk.lod > 1:
        return
    for p in runs:

        def up(q, z):
            return [(x, y, w + z) for x, y, w in q]

        mk.tube(up(p, h), r, m, 6)
        if mid and mk.lod == 0:
            mk.tube(up(p, h * 0.55), r * 0.8, m, 5)
        for a, b in zip(p, p[1:]):
            n = max(1, round(math.dist(a, b) / step))
            for i in range(n + 1):
                q = [a[k] + (b[k] - a[k]) * i / n for k in range(3)]
                mk.tube([tuple(q), (q[0], q[1], q[2] + h)], r, m, 5)


def steps(
    mk: Mesh,
    m: bpy.types.Material,
    x0: float,
    x1: float,
    a: tuple[float, float],
    b: tuple[float, float],
    tread: float = 0.27,
) -> None:
    """open stairs from a = (y, z) up to b"""
    n = max(2, round(abs(b[1] - a[1]) / 0.19))
    for i in range(n if mk.lod < 2 else 0):
        y = a[0] + (b[0] - a[0]) * (i + 0.5) / n
        z = a[1] + (b[1] - a[1]) * (i + 1) / n
        mk.box(x0, x1, y - tread / 2, y + tread / 2, z - 0.04, z, m)
    if mk.lod > 1:
        mk.prism([(a[0], a[1]), (b[0], b[1] - 0.1), (b[0], b[1]), (a[0], a[1] + 0.1)], x0, x1, m, 'yz')
    for x in (x0, x1):
        mk.prism(
            [(a[0], a[1]), (b[0], b[1] - 0.22), (b[0], b[1] + 0.03), (a[0], a[1] + 0.22)], x - 0.03, x + 0.03, m, 'yz'
        )


def cabin(
    mk: Mesh,
    M: dict,
    y0: float,
    y1: float,
    w: float,
    z0: float,
    z1: float,
    paint: bpy.types.Material,
    rake: float = 0.35,
    glass_from: float | None = None,
    back: bool = False,
) -> None:
    """driver's cab of a tractor or fire engine between y0 (back) and y1 (front): round edges, wrapped windscreen, doors, mirrors"""
    from meshkit import rounded

    near = mk.lod == 0
    g = glass_from or z0 + (z1 - z0) * 0.46
    k = w / 2
    t = 0.07
    G, D = M['car_glass'], M['plastic_dark']
    n = (5, 2, 1)[min(mk.lod, 2)]
    r = min(0.16, w * 0.08)

    def lean(z):
        return k - t * max(0, (z - g) / (z1 - g))

    def q(z):
        return y1 - rake * max(0, (z - g) / (z1 - g))

    def ring(z, i=0.0, o=0.0):
        a, b = lean(z) - i + o, (q(z) - y0) / 2 - i + o
        return rounded(a, b, r + o, z, n, 0, (q(z) + y0) / 2)

    e = 0.07 if mk.lod < 2 else 0
    mk.skin(
        [ring(z0, 0.03), ring(z0 + 0.05), ring(g), ring(z1 - e)]
        + ([ring(z1 - 0.02, 0.03), ring(z1, 0.09)] if e else []),
        paint,
        crease=0.75,
    )
    a, b = g + 0.03, z1 - 0.15
    A, B = ring(a, o=0.006), ring(b, o=0.006)
    idx = list(range((n + 1) // 2, n + 1 + n // 2 + 1))
    mk.add(
        [A[i] for i in idx] + [B[i] for i in idx],
        [(i, i + 1, len(idx) + i + 1, len(idx) + i)[::-1] for i in range(len(idx) - 1)],
        G,
        closed=False,
        crease=1.0,
    )  # windscreen, round the corners

    def ry(z):
        return min(q(z) - r * 1.25, q(a) - 0.2)

    for s in (-1, 1):

        def X(z):
            return s * (lean(z) + 0.005)

        P = [(ry(a), a), (y0 + 0.20, a), (y0 + 0.20, b), (ry(b), b)]
        mk.add(
            [(X(z), y, z) for y, z in round_poly(P, 0.05, 3 if near else 0)],
            [tuple(range(len(round_poly(P, 0.05, 3 if near else 0))))[::-s]],
            G,
            closed=False,
        )
        if mk.lod < 2:
            mk.tube(
                [
                    (s * (k - 0.02), q(a) - 0.08, g + 0.50),
                    (s * (k + 0.14), q(a) + 0.02, g + 0.48),
                    (s * (k + 0.14), q(a) + 0.02, g + 0.10),
                ],
                0.014,
                D,
                6,
            )
            mk.pad(
                s * (k + 0.14) - 0.10,
                s * (k + 0.14) + 0.10,
                q(a) - 0.02,
                q(a) + 0.06,
                g + 0.10,
                g + 0.44,
                0.03,
                D,
                0.01,
                3,
            )
            mk.box(s * k, s * (k + 0.02), y0 + 0.28, y0 + 0.42, g - 0.16, g - 0.125, D, 0.004)
            c = k * 0.72
            mk.pad(s * c - 0.15, s * c + 0.15, y1 - 0.05, y1 + 0.022, z0 + 0.20, z0 + 0.37, 0.03, D, 0.0, 2)
            [
                mk.lathe(
                    [(0.055, 0), (0.06, 0.015), (0.045, 0.022)],
                    s * c + u,
                    y1 + 0.018,
                    M['lamp_white'],
                    12,
                    z=z0 + 0.285,
                    axis='y',
                )
                for u in (-0.07, 0.07)
            ]
            mk.box(s * (k - 0.055), s * (k - 0.015), y1 - 0.10, y1 - 0.02, z0 + 0.24, z0 + 0.33, M['beacon'])
        if near:
            for y in (y0 + 0.14, ry(a) + 0.06):
                mk.box(s * (k - 0.001), s * (k + 0.002), y - 0.004, y + 0.004, z0 + 0.10, g, D)  # door
            mk.box(s * (k - 0.001), s * (k + 0.002), y0 + 0.14, ry(a) + 0.06, z0 + 0.10, z0 + 0.108, D)
            mk.tube(
                [(s * 0.35, q(a) + 0.012, a + 0.01), (s * 0.02, q(b * 0.7 + a * 0.3) + 0.02, b * 0.7 + a * 0.3)],
                0.007,
                D,
                4,
            )
    if back:
        mk.add(
            [
                (x, y0 - 0.006, z)
                for x, z in round_poly(
                    [(-k + 0.2, a), (k - 0.2, a), (k - 0.25, b), (-k + 0.25, b)], 0.05, 3 if near else 0
                )
            ],
            [
                tuple(
                    range(
                        len(
                            round_poly(
                                [(-k + 0.2, a), (k - 0.2, a), (k - 0.25, b), (-k + 0.25, b)], 0.05, 3 if near else 0
                            )
                        )
                    )
                )
            ],
            G,
            closed=False,
        )
    mk.pad(-k + 0.02, k - 0.02, y1 - 0.20, y1 + 0.08, z0 - 0.10, z0 + 0.14, 0.08, D, 0.02, 4)
    if mk.lod < 2:
        for i in range(4):
            z = z0 + 0.20 + i * (g - 0.10 - z0 - 0.20) / 4
            mk.box(-k * 0.42, k * 0.42, y1 - 0.01, y1 + 0.014, z, z + (g - 0.10 - z0 - 0.20) / 4 * 0.62, D, 0.004)
        lamp(mk, M, 0, (y0 + y1) / 2, z1)


def cab(mk: Mesh, M: dict, y1: float, w: float, z0: float, z1: float, paint: bpy.types.Material) -> None:
    """the cab of a light lorry (assets/vehicles), front at y1, w wide, from z0 to its roof at z1"""
    from vehicle_kits import vehicle

    k, h = w / 1.72, (z1 - z0) / 1.62
    vehicle(mk, M, 'titan_cab', paint, int(w * 10), at=(0, y1 - 2.5 * k, z0 - 0.39 * h), scale=(k, k, h))
    lamp(mk, M, 0, y1 - 1.0 * k, z1 - 0.01)


def lamp(mk: Mesh, M: dict, x: float, y: float, z: float) -> None:
    """turning amber light"""
    mk.lathe([(0.09, 0), (0.09, 0.03), (0.07, 0.035), (0.075, 0.13), (0.05, 0.17)], x, y, M['beacon'], 10, z=z)


def chassis(
    mk: Mesh,
    M: dict,
    w: float,
    y0: float,
    y1: float,
    axles: tuple[float, ...],
    r: float = 0.42,
    tw: float = 0.30,
    z: float = 0.62,
) -> None:
    """frame, axles, wheels, mudguards"""
    D = M['plastic_dark']
    mk.box(-w * 0.30, w * 0.30, y0, y1, z - 0.22, z + 0.02, D)
    for y in axles:
        if mk.lod < 2:
            mk.tube([(-w / 2 + 0.2, y, r), (w / 2 - 0.2, y, r)], 0.07, D, 6)
        for s in (-1, 1):
            if mk.lod < 3:
                wheel(mk, M, s * (w / 2 - tw / 2 - 0.02), y, r, tw, s)
    for s in (-1, 1):
        mk.box(s * w * 0.28, s * w * 0.40, y0 - 0.04, y0 + 0.02, z - 0.16, z - 0.04, M['lamp_red'])


def hazard(mk: Mesh, M: dict, x0: float, x1: float, y: float, z0: float, z1: float, s: float = 1) -> None:
    """yellow and black slanted stripes on a face looking to s * Y"""
    mk.box(x0, x1, y, y + s * 0.012, z0, z1, M['gse']['yellow'])
    if mk.lod:
        return
    h = z1 - z0
    n = int((x1 - x0) / h / 1.3)
    d = (x1 - x0) / max(n, 1)
    for i in range(n):
        a = x0 + d * i + 0.1 * h
        mk.prism(
            [(a, z0), (a + h * 0.5, z0), (min(a + h, x1), z1), (min(a + h, x1) - h * 0.5, z1)],
            y + s * 0.012,
            y + s * 0.016,
            M['plastic_dark'],
        )


@kit
def pushback(mk: Mesh, M: dict, c: int = 0) -> None:
    """tractor that takes the nose wheel between its arms: low and heavy"""
    P, D = M['gse'][('white', 'yellow', 'orange')[c % 3]], M['plastic_dark']
    near = mk.lod == 0
    for s in (-1, 1):
        mk.slab(
            [(-2.9, 0.30), (2.75, 0.30), (2.93, 0.48), (2.95, 0.90), (0.95, 1.02), (-2.75, 0.92), (-2.92, 0.75)],
            s * 0.62,
            s * 1.32,
            P,
            0.09,
            0.06,
        )
        mk.box(s * 0.58, s * 1.33, -2.97, -2.88, 0.35, 0.8, D, 0.02)
    mk.box(-0.64, 0.64, 0.30, 2.9, 0.30, 0.97, P, 0.04)
    mk.box(-0.62, 0.62, -0.35, 0.30, 0.28, 0.62, D, 0.03)
    mk.box(-0.62, 0.62, -2.2, -1.9, 0.16, 0.34, D, 0.02)
    for s in (-1, 1):
        mk.slab([(-1.9, 0.18), (-1.2, 0.14), (-1.1, 0.34), (-1.75, 0.52)], s * 0.50, s * 0.60, D, 0.03, 0.01)
        mk.tube([(s * 0.54, -0.4, 0.50), (s * 0.54, -1.3, 0.30)], 0.05, M['steel'], 10)  # cradle for the wheel
    cabin(mk, M, 1.15, 2.75, 2.3, 0.98, 1.98, P, 0.25, 1.18, back=True)
    for y in (2.05, -1.75):
        for s in (-1, 1):
            wheel(mk, M, s * 1.16, y, 0.42, 0.34, s)
            if mk.lod < 2:
                mk.sweep(
                    [
                        (s * 1.325, y + 0.50 * math.cos(a), 0.42 + 0.50 * math.sin(a))
                        for a in (i * math.pi / 8 for i in range(9))
                    ][:: 1 if near else 2],
                    [(-0.03, -0.012), (0.03, -0.012), (0.03, 0.02), (-0.03, 0.02)],
                    D,
                    normal=(1, 0, 0),
                )
    for s in (-1, 1):
        mk.box(s * 0.75, s * 1.1, 2.93, 2.965, 0.62, 0.76, M['lamp_white'], 0.01)
        mk.box(s * 0.8, s * 1.1, -2.98, -2.92, 0.62, 0.72, M['lamp_red'], 0.01)
    if near:
        for s in (-1, 1):
            for i in range(6):
                mk.box(s * 1.318, s * 1.326, -0.75 + i * 0.16, -0.65 + i * 0.16, 0.60, 0.84, D)
            mk.box(s * 0.70, s * 1.24, -0.9, 0.6, 0.972, 0.985, D)
    hazard(mk, M, -1.25, 1.25, 2.955, 0.36, 0.54)
    rails(mk, D, [[(-1.1, 1.0, 1.02), (-1.1, -0.6, 1.0)], [(1.1, 1.0, 1.02), (1.1, -0.6, 1.0)]], 0.35, 0.018, False)


@kit
def bag_tug(mk: Mesh, M: dict, c: int = 0) -> None:
    """electric tractor for the bag trolleys"""
    P, D = M['gse'][('white', 'blue', 'yellow', 'red')[c % 4]], M['plastic_dark']
    near = mk.lod == 0
    mk.slab(
        [
            (-1.40, 0.28),
            (1.30, 0.28),
            (1.40, 0.42),
            (1.38, 0.84),
            (0.48, 1.02),
            (0.36, 0.52),
            (-0.62, 0.52),
            (-0.68, 0.95),
            (-1.38, 0.92),
        ],
        -0.62,
        0.62,
        P,
        0.09,
        0.055,
    )
    for s in (-1, 1):
        x = s * 0.30
        mk.slab(
            [(-0.60, 0.55), (-0.12, 0.57), (-0.09, 0.68), (-0.14, 0.73), (-0.60, 0.70)],
            x - 0.20,
            x + 0.20,
            D,
            0.03,
            0.03,
        )
        mk.slab(
            [(-0.68, 0.70), (-0.58, 0.70), (-0.62, 1.18), (-0.68, 1.26), (-0.76, 1.22)],
            x - 0.20,
            x + 0.20,
            D,
            0.03,
            0.03,
        )
        mk.lathe(
            [(0.06, 0), (0.065, 0.02), (0.05, 0.03)], s * 0.44, 1.37, M['lamp_white'], 14, z=0.68, axis='y'
        ) if mk.lod < 2 else mk.box(s * 0.4, s * 0.5, 1.36, 1.39, 0.62, 0.74, M['lamp_white'])
        mk.box(s * 0.42, s * 0.56, -1.42, -1.38, 0.66, 0.76, M['lamp_red'], 0.008)
    for s in (-1, 1):
        mk.tube(
            [
                (s * 0.56, 0.50, 0.98),
                (s * 0.55, 0.34, 1.78),
                (s * 0.55, 0.26, 1.86),
                (s * 0.55, -0.98, 1.86),
                (s * 0.55, -1.07, 1.78),
                (s * 0.56, -1.07, 0.92),
            ],
            0.026,
            D,
            8,
        )
    mk.pad(-0.62, 0.62, -1.14, 0.36, 1.865, 1.915, 0.12, P, 0.02, 5)
    mk.card((0.52, 0.515, 1.02), (-0.52, 0.515, 1.02), (-0.52, 0.36, 1.82), (0.52, 0.36, 1.82), M['car_glass'])
    lamp(mk, M, 0, -0.3, 1.915)
    if mk.lod < 2:
        mk.tube([(-0.30, 0.40, 0.92), (-0.30, 0.16, 1.10)], 0.022, D, 8)
        mk.tube(
            [
                (-0.30 + 0.16 * math.cos(a), 0.15 + 0.16 * math.sin(a) * 0.85, 1.11 + 0.16 * math.sin(a) * 0.5)
                for a in (i * math.tau / 18 for i in range(18))
            ],
            0.012,
            D,
            6,
            closed=True,
        )
        mk.tube([(0, -1.4, 0.42), (0, -1.55, 0.42)], 0.04, M['steel'], 8)
    if near:
        mk.pad(-0.50, 0.50, 0.52, 1.26, 0.96, 0.97, 0.08, D, 0, 3) if 0 else None
        mk.box(-0.625, 0.625, -1.30, -0.74, 0.60, 0.64, D)
        mk.box(0.05, 0.48, 0.36, 0.44, 0.86, 1.0, D, 0.02)
        for i in range(5):
            mk.box(-0.26, 0.26, 1.385, 1.398, 0.46 + i * 0.045, 0.485 + i * 0.045, D)
    for y in (0.88, -0.95):
        for s in (-1, 1):
            wheel(mk, M, s * 0.56, y, 0.29, 0.20, s)


def pile_of_bags(mk: Mesh, M: dict, x0: float, x1: float, y0: float, y1: float, z: float, rows: Any, seed: Any) -> None:
    """cases in rows, never one in another"""
    n = seed
    for r in range(rows):
        y = y0
        while y < y1 - 0.3:
            n = (n * 1103515245 + 12345) & 0x7FFFFFFF
            w = 0.30 + (n >> 8) % 5 * 0.05
            h = 0.26 + (n >> 12) % 4 * 0.03
            x = x0
            w = min(w, y1 - y)
            while x < x1 - 0.42:
                n = (n * 1103515245 + 12345) & 0x7FFFFFFF
                l = min(0.48 + (n >> 9) % 5 * 0.06, x1 - x)
                if (n >> 5) % 9 or r == 0:
                    m = M['bag'][(n >> 14) % 7]
                    mk.box(x + 0.012, x + l - 0.012, y + 0.012, y + w - 0.012, z + r * 0.36, z + r * 0.36 + h, m, 0.035)
                    if mk.lod == 0:
                        mk.box(
                            x + l / 2 - 0.09,
                            x + l / 2 + 0.09,
                            y + 0.002,
                            y + 0.014,
                            z + r * 0.36 + h * 0.45,
                            z + r * 0.36 + h * 0.55,
                            M['plastic_dark'],
                        )
                x += l
            y += w


@kit
def bag_train(mk: Mesh, M: dict, n: int = 4, c: int = 0, load: float = 1) -> None:
    """baggage trolleys with roofs, coupled; the drawbar of the first is at the front"""
    P, _D, S = M['gse'][('blue', 'grey', 'green')[c % 3]], M['plastic_dark'], M['steel']
    L = 3.6
    y = L * n / 2
    for i in range(n):
        a, b = y - L * i - 0.55, y - L * (i + 1) + 0.10  # front and back of the bed
        mk.box(-0.75, 0.75, b, a, 0.42, 0.52, P, 0.01)
        mk.tube([(0, a, 0.40), (0, a + 0.52, 0.34)], 0.035, S, 6)
        for s in (-1, 1):
            for e in (a - 0.03, b + 0.03):
                mk.tube([(s * 0.72, e, 0.5), (s * 0.72, e, 1.86)], 0.025, P, 5)
            for e in (a - 0.55, b + 0.55):
                wheel(mk, M, s * 0.62, e, 0.20, 0.12, s)
            if mk.lod == 0:
                for z in (0.85, 1.2):
                    mk.tube([(s * 0.72, a - 0.03, z), (s * 0.72, b + 0.03, z)], 0.014, P, 4)
        mk.box(-0.78, 0.78, b - 0.02, a + 0.02, 1.86, 1.90, P, 0.01)
        for e in (a - 0.03, b + 0.03):
            mk.box(-0.72, 0.72, e - 0.012, e + 0.012, 0.52, 1.2, S)
        k = (load + i * 2 + c) % 4 if load else 0
        if k and mk.lod < 2:
            pile_of_bags(mk, M, -0.68, 0.68, b + 0.08, a - 0.08, 0.52, k, 17 + i * 31 + c * 7 + load)
        elif k:
            mk.box(-0.62, 0.62, b + 0.1, a - 0.1, 0.52, 0.52 + k * 0.33, M['bag'][(i + c) % 7])


@kit
def uld_train(mk: Mesh, M: dict, n: int = 3, c: int = 0) -> None:
    """containers of the lower hold on roller dollies"""
    P, S = M['gse'][('yellow', 'grey')[c % 2]], M['steel']
    L = 4.3
    y = L * n / 2
    O = [(-0.78, 0), (0.78, 0), (1.22, 0.47), (1.22, 1.60), (-0.78, 1.60)]
    for i in range(n):
        m = y - L * i - 2.35
        mk.box(-1.25, 1.25, m - 1.65, m + 1.65, 0.38, 0.50, P, 0.01)
        mk.tube([(0, m + 1.65, 0.40), (0, m + 2.25, 0.34)], 0.04, S, 6)
        for s in (-1, 1):
            for e in (m - 1.1, m + 1.1):
                wheel(mk, M, s * 1.02, e, 0.20, 0.14, s)
        if mk.lod == 0:
            for k in range(9):
                mk.tube([(-1.1, m - 1.5 + k * 0.375, 0.52), (1.1, m - 1.5 + k * 0.375, 0.52)], 0.025, S, 5)
        if (i * 5 + c) % 4 == 3:
            continue
        U = M['uld']
        mk.prism([(a, b + 0.56) for a, b in O], m - 0.76, m + 0.76, U)
        if mk.lod < 2:
            for a in (-0.78, -0.02, 0.74):
                mk.box(a, a + 0.04, m + 0.76, m + 0.775, 0.60, 2.10, S)
                mk.box(a, a + 0.04, m - 0.775, m - 0.76, 0.60, 2.10, S)
            mk.box(
                -0.6,
                0.1,
                m + 0.778,
                m + 0.782,
                1.25,
                1.75,
                M['aero_' + ('navy', 'orange', 'wine', 'teal')[(i + c) % 4]],
            )
            mk.box(0.2, 0.7, m + 0.778, m + 0.782, 1.45, 1.70, M['frame'][0])
            mk.box(-0.79, 1.23, m - 0.77, m + 0.77, 0.54, 0.58, S)


@kit
def belt_loader(mk: Mesh, M: dict, h: float = 2.4, c: int = 0) -> None:
    """conveyor on wheels, raised at the front to height h of the hold's sill"""
    P, D = M['gse'][('yellow', 'white', 'orange')[c % 3]], M['plastic_dark']
    mk.box(-0.98, 0.98, -2.6, 2.4, 0.38, 0.78, P, 0.05)
    for y in (1.55, -1.75):
        for s in (-1, 1):
            wheel(mk, M, s * 0.86, y, 0.34, 0.24, s)
    a, b = (-4.0, 0.92), (4.0, h)
    d = (b[1] - a[1]) / 8

    def Z(y):
        return a[1] + (y + 4.0) * d

    mk.prism([(-4.0, a[1] - 0.22), (4.0, h - 0.22), (4.0, h - 0.06), (-4.0, a[1] - 0.06)], -0.02, 0.72, P, 'yz')
    mk.prism([(-4.02, a[1] - 0.10), (4.02, h - 0.10), (4.02, h), (-4.02, a[1])], 0.06, 0.64, M['rubber'], 'yz')
    for y in (-2.0, 1.5):
        mk.tube([(0.35, y, 0.7), (0.35, y + 0.5, Z(y + 0.5) - 0.2)], 0.05, M['steel'], 6)
    mk.box(-0.9, -0.35, -0.35, 0.15, 0.78, 1.0, D, 0.04)
    mk.box(-0.9, -0.35, -0.45, -0.33, 0.95, 1.55, D, 0.04)
    if mk.lod == 0:
        mk.tube([(-0.62, 0.75, 0.78), (-0.62, 0.55, 1.25)], 0.025, D, 5)
        mk.lathe([(0.18, 0), (0.2, 0.015), (0.18, 0.03)], -0.62, 0.53, D, 14, z=1.24)
        for i in range(12):
            y = -3.8 + i * 0.66
            mk.prism(
                [(y, Z(y)), (y + 0.05, Z(y) + 0.006), (y + 0.05, Z(y) + 0.02), (y, Z(y) + 0.02)], 0.08, 0.62, D, 'yz'
            )
    rails(mk, D, [[(0.74, -3.6, Z(-3.6)), (0.74, 3.4, Z(3.4))]], 0.75, 0.02, False, 2.3)
    lamp(mk, M, -0.8, -2.3, 0.78)
    mk.box(0.02, 0.68, 4.0, 4.10, h - 0.2, h - 0.02, M['rubber'], 0.03)


@kit
def gpu(mk: Mesh, M: dict, c: int = 0) -> None:
    """ground power unit on a trailer"""
    P, D = M['gse'][('yellow', 'white', 'blue')[c % 3]], M['plastic_dark']
    near = mk.lod == 0
    mk.slab(
        [(-1.75, 0.46), (1.25, 0.46), (1.25, 1.40), (1.05, 1.65), (-1.62, 1.65), (-1.75, 1.52)],
        -0.80,
        0.80,
        P,
        0.07,
        0.05,
    )
    mk.box(-0.7, 0.7, -1.7, 1.2, 0.34, 0.46, D)
    for x in (-0.45, 0.45):
        mk.tube([(x, 1.2, 0.40), (0, 1.85, 0.36)], 0.032, M['steel'], 8)
    mk.tube([(0, 1.80, 0.36), (0, 2.02, 0.34)], 0.035, M['steel'], 8)
    for y in (0.75, -1.2):
        for s in (-1, 1):
            wheel(mk, M, s * 0.70, y, 0.27, 0.18, s)
    if mk.lod < 2:
        for s in (-1, 1):
            mk.box(s * 0.797, s * 0.806, -1.55, -0.45, 0.70, 1.48, D)
            for i in range(9 if near else 5):
                z = 0.74 + i * (0.082 if near else 0.148)
                mk.prism(
                    [(s * 0.806, z), (s * 0.822, z - 0.012), (s * 0.822, z + 0.004), (s * 0.806, z + 0.045)],
                    -1.50,
                    -0.50,
                    P,
                    'xz',
                )
            for a, b in ((-0.35, 0.35), (0.42, 1.12)) if near else ():
                [
                    mk.box(s * 0.798, s * 0.803, y0, y1, z0, z1, D)
                    for y0, y1, z0, z1 in (
                        (a, b, 0.60, 0.606),
                        (a, b, 1.52, 1.526),
                        (a, a + 0.006, 0.60, 1.526),
                        (b - 0.006, b, 0.60, 1.526),
                    )
                ]
                mk.box(s * 0.80, s * 0.815, b - 0.14, b - 0.06, 1.02, 1.10, D, 0.004)
        mk.box(-0.5, 0.5, 1.245, 1.258, 0.86, 1.36, D)
        mk.tube(
            [(0.5, -1.2, 1.64), (0.5, -1.2, 1.88), (0.5, -1.24, 1.97), (0.5, -1.34, 2.0)], 0.045, M['engine_metal'], 10
        )
        lamp(mk, M, 0, 0.85, 1.65)
        if near:
            for i in range(3):
                mk.lathe(
                    [(0.05, 0), (0.052, 0.008), (0.044, 0.010)],
                    -0.30 + i * 0.16,
                    1.256,
                    M['frame'][0],
                    14,
                    z=1.22,
                    axis='y',
                )
                mk.box(
                    -0.34 + i * 0.16,
                    -0.30 + i * 0.16,
                    1.256,
                    1.27,
                    1.02,
                    1.06,
                    M['gse'][('green', 'red', 'orange')[i]],
                    0.004,
                )
            for i in range(4):
                mk.tube(
                    [
                        (
                            0.10 + (0.17 + i * 0.004) * math.cos(a) + 0.12,
                            1.275 + 0.02 * i,
                            0.98 + (0.10 + i * 0.004) * math.sin(a),
                        )
                        for a in (j * math.tau / 16 for j in range(16))
                    ],
                    0.014,
                    M['rubber'],
                    6,
                    closed=True,
                )  # its cable, rolled up


@kit
def air_start(mk: Mesh, M: dict, c: int = 0) -> None:
    """air conditioner for the parked aircraft, on a trailer"""
    P, D = M['gse'][('white', 'yellow')[c % 2]], M['plastic_dark']
    near = mk.lod == 0
    mk.slab(
        [(-2.2, 0.56), (1.7, 0.56), (1.7, 1.74), (1.45, 2.0), (-2.05, 2.0), (-2.2, 1.85)], -0.95, 0.95, P, 0.09, 0.06
    )
    mk.box(-0.85, 0.85, -2.1, 1.6, 0.38, 0.56, D)
    for y in (1.0, -1.4):
        for s in (-1, 1):
            wheel(mk, M, s * 0.80, y, 0.32, 0.22, s)
    for y in (-1.45, -0.35):
        mk.lathe([(0.44, 0), (0.44, 0.09), (0.40, 0.10), (0.40, 0.03), (0.002, 0.028)], 0, y, D, 24, z=1.995)
        [
            mk.tube([(-0.41, y + o, 2.09), (0.41, y + o, 2.09)], 0.006, M['steel'], 4) for o in (-0.2, 0, 0.2)
        ] if near else None
    for x in (-0.5, 0.5):
        mk.tube([(x, 1.65, 0.44), (0, 2.12, 0.37)], 0.032, M['steel'], 8)
    mk.tube([(0, 2.08, 0.37), (0, 2.25, 0.34)], 0.035, M['steel'], 8)
    if mk.lod < 2:
        mk.lathe(
            [(0.21, 0), (0.21, 0.05), (0.17, 0.06), (0.17, 0.20), (0.15, 0.20), (0.14, 0.02), (0.002, 0.02)],
            0.4,
            1.69,
            M['steel'],
            18,
            z=1.05,
            axis='y',
        )
        for s in (-1, 1):
            mk.box(s * 0.947, s * 0.955, -1.75, -0.15, 0.85, 1.75, D)
            for i in range(10 if near else 5):
                z = 0.89 + i * (0.086 if near else 0.172)
                mk.prism(
                    [(s * 0.955, z), (s * 0.972, z - 0.012), (s * 0.972, z + 0.004), (s * 0.955, z + 0.05)],
                    -1.70,
                    -0.20,
                    P,
                    'xz',
                )
            if near:
                [
                    mk.box(s * 0.948, s * 0.953, y0, y1, z0, z1, D)
                    for y0, y1, z0, z1 in (
                        (0.15, 1.35, 0.72, 0.727),
                        (0.15, 1.35, 1.72, 1.727),
                        (0.15, 0.157, 0.72, 1.727),
                        (1.343, 1.35, 0.72, 1.727),
                        (0.745, 0.752, 0.72, 1.727),
                    )
                ]
                mk.box(s * 0.95, s * 0.966, 0.62, 0.70, 1.20, 1.30, D, 0.004)
        lamp(mk, M, 0.7, 1.2, 1.995)


@kit
def stair_truck(mk: Mesh, M: Any, h: float = 3.4, c: Any = 0, canopy: float = 1) -> None:
    """passenger stairs on a lorry; the top platform is at the front, at height h"""
    P = M['gse'][('white', 'grey')[c % 2]]
    S = M['alu_light']
    chassis(mk, M, 2.3, -4.1, 3.0, (2.0, -2.3), 0.38, 0.26, 0.60)
    mk.box(-1.1, 1.1, -3.9, 1.3, 0.60, 0.72, P)
    cab(mk, M, 3.05, 2.1, 0.50, 1.95, P)
    x = 0.85
    top = 2.6
    steps(mk, S, -x, x, (-4.0, 0.45), (top, h))
    mk.box(-x - 0.1, x + 0.1, top, 4.15, h - 0.12, h, S, 0.01)
    mk.box(-x - 0.05, x + 0.05, 4.15, 4.28, h - 0.16, h - 0.02, M['rubber'], 0.03)
    for s in (-1, 1):
        mk.tube([(s * 0.8, 1.2, 0.7), (s * 0.8, 2.2, h - 0.45)], 0.06, M['steel'], 8)
        mk.tube([(s * 0.8, -1.6, 0.7), (s * 0.8, -1.0, 1.65)], 0.06, M['steel'], 8)
        a, b = (-3.9, 0.47), (top, h)
        X = s * (x + 0.05)
        mk.prism(
            [
                (a[0], a[1] + 0.05),
                (b[0], b[1] + 0.03),
                (4.1, h + 0.03),
                (4.1, h + 1.05),
                (b[0], h + 1.05),
                (a[0], a[1] + 1.05),
            ],
            X - 0.015,
            X + 0.015,
            M['panel']['white'],
            'yz',
        )
        mk.tube([(X, a[0], a[1] + 1.08), (X, b[0], h + 1.08), (X, 4.1, h + 1.08)], 0.028, S, 6)
        mk.box(
            X - 0.02, X + 0.02, 0.0, 1.8, 1.75, 1.95, M['aero_' + ('orange', 'navy')[c % 2]]
        ) if mk.lod == 0 else None
    if canopy:
        for s in (-1, 1):
            mk.tube([(s * 0.9, top, h + 1.0), (s * 0.9, top, h + 2.15)], 0.03, S, 6)
            mk.tube([(s * 0.9, 4.05, h + 1.0), (s * 0.9, 4.05, h + 2.15)], 0.03, S, 6)
        mk.prism(
            [(-1.0, h + 2.12), (1.0, h + 2.12), (0.7, h + 2.38), (-0.7, h + 2.38)], top - 0.1, 4.12, M['panel']['white']
        )
    for s in (-1, 1):
        mk.tube([(s * 1.0, -3.2, 0.5), (s * 1.0, -3.2, 0.05)], 0.05, M['steel'], 6)
        mk.box(s * 1.0 - 0.13, s * 1.0 + 0.13, -3.33, -3.07, 0, 0.05, M['steel'])


@kit
def catering(mk: Mesh, M: dict, h: float = 3.4, c: int = 0) -> None:
    """high lift lorry: the box raised on scissors to height h, a platform at its front"""
    P = M['gse']['white']
    A = M['aero_' + ('teal', 'orange', 'wine')[c % 3]]
    D = M['plastic_dark']
    chassis(mk, M, 2.4, -4.1, 3.7, (2.75, -2.4), 0.46, 0.28, 0.78)
    cab(mk, M, 3.85, 2.3, 0.62, 2.35, P)
    b = h - 0.15
    mk.box(-1.24, 1.24, -4.2, 1.95, b, b + 2.35, P, 0.03)
    mk.box(-1.15, 1.15, -4.1, 1.8, 0.78, 0.92, D)
    for s in (-1, 1):
        for q in ((-3.7, 1.4), (1.4, -3.7)):
            mk.prism(
                [(q[0] - 0.1, 0.92), (q[0] + 0.1, 0.92), (q[1] + 0.1, b), (q[1] - 0.1, b)],
                s * 0.95 - 0.04 - (0.09 if q[0] > 0 else 0),
                s * 0.95 + 0.04 - (0.09 if q[0] > 0 else 0),
                M['steel'],
                'yz',
            )
        mk.box(s * 1.24, s * 1.25, -4.0, 1.7, b + 0.55, b + 1.05, A)
        mk.box(s * 1.24, s * 1.252, -4.0, 1.7, b + 0.40, b + 0.47, A)
        mk.tube([(s * 1.05, 1.55, 0.8), (s * 1.05, 1.55, 0.05)], 0.06, M['steel'], 6)
        mk.box(s * 1.05 - 0.16, s * 1.05 + 0.16, 1.4, 1.7, 0, 0.05, D)
    mk.box(-0.9, 0.9, 1.95, 3.75, h - 0.12, h, M['steel'])
    mk.card(
        (0.85, 1.96, h + 0.02), (-0.85, 1.96, h + 0.02), (-0.85, 1.96, b + 2.2), (0.85, 1.96, b + 2.2), M['shutter']
    )
    rails(mk, D, [[(-0.88, 1.98, h), (-0.88, 3.7, h)], [(0.88, 1.98, h), (0.88, 3.7, h)]], 1.05)
    mk.card((-1.1, -4.21, b + 0.1), (1.1, -4.21, b + 0.1), (1.1, -4.21, b + 2.2), (-1.1, -4.21, b + 2.2), M['shutter'])


@kit
def fuel_truck(mk: Mesh, M: dict, c: int = 0) -> None:
    """tank lorry for aircraft"""
    P = M['gse'][('white', 'yellow')[c % 2]]
    D = M['plastic_dark']
    chassis(mk, M, 2.5, -5.2, 4.9, (3.7, -2.6, -3.95), 0.50, 0.30, 0.88)
    cab(mk, M, 5.1, 2.45, 0.60, 2.75, P)

    def el(y, q):
        return [
            (
                1.18 * q * math.copysign(abs(math.cos(a)) ** 0.75, math.cos(a)),
                y,
                1.95 + 0.92 * q * math.copysign(abs(math.sin(a)) ** 0.75, math.sin(a)),
            )
            for a in (k * math.tau / 24 for k in range(24))
        ]

    loft(mk, [el(-5.15, 0.86), el(-5.05, 0.98), el(-4.95, 1), el(2.65, 1), el(2.75, 0.98), el(2.85, 0.86)], P)
    A = M['aero_' + ('orange', 'teal')[c % 2]]
    loft(mk, [el(-2.0, 1.006), el(-1.2, 1.006)], A, caps=False)
    loft(mk, [el(0.6, 1.006), el(1.0, 1.006)], A, caps=False)
    mk.box(-1.2, 1.2, -5.0, 2.8, 0.88, 1.05, D)
    for s in (-1, 1):
        mk.box(s * 0.85, s * 1.24, -1.6, 2.2, 0.42, 1.12, P, 0.03)
        mk.box(s * 1.24, s * 1.25, -1.4, 0.2, 0.5, 1.05, M['shutter'])
        mk.box(s * 1.24, s * 1.25, 0.4, 2.0, 0.5, 1.05, M['alu_dark'])
    mk.box(-0.35, 0.35, -4.6, 2.4, 2.86, 2.90, M['steel'])
    rails(mk, M['steel'], [[(-0.45, -4.6, 2.84), (-0.45, 2.4, 2.84)]], 0.5, 0.02, False, 2.3)
    for y in (-3.6, -1.1, 1.5):
        mk.lathe([(0.28, 0), (0.28, 0.08), (0.2, 0.13)], 0, y, M['steel'], 14, z=2.88)


@kit
def hydrant(mk: Mesh, M: dict, c: int = 0) -> None:
    """dispenser that fuels from the pits in the ground"""
    P = M['gse'][('white', 'yellow')[c % 2]]
    D = M['plastic_dark']
    chassis(mk, M, 2.1, -3.0, 2.9, (2.0, -1.9), 0.38, 0.24, 0.62)
    cab(mk, M, 3.05, 2.05, 0.46, 2.05, P)
    mk.box(-1.05, 1.05, -3.0, 1.2, 0.62, 0.74, P)
    mk.box(-0.95, 0.95, -0.6, 0.9, 0.74, 1.65, P, 0.03)
    mk.lathe([(0.34, 0), (0.34, 1.0), (0.26, 1.16)], -0.5, -1.4, M['alu_light'], 16, z=0.74)
    mk.lathe([(0.34, 0), (0.34, 1.0), (0.26, 1.16)], 0.4, -1.4, M['alu_light'], 16, z=0.74)
    if mk.lod < 2:
        for i in range(4):
            mk.lathe([(0.42 - i * 0.05, 0), (0.42 - i * 0.05, 0.06)], 0, -2.8 + i * 0.08, D, 16, z=1.3, axis='y')
        for z in (0.95, 1.25):
            mk.box(0.95, 0.965, -0.4, 0.7, z, z + 0.2, M['shop_glass'])
        rails(mk, D, [[(-1.0, -2.9, 0.74), (-1.0, -0.7, 0.74)], [(1.0, -2.9, 0.74), (1.0, -0.7, 0.74)]], 0.9)


@kit
def service_truck(mk: Mesh, M: dict, c: int = 0) -> None:
    """water (blue band) or toilet (green band) lorry"""
    P = M['gse']['white']
    D = M['plastic_dark']
    chassis(mk, M, 2.0, -2.9, 2.7, (1.85, -1.75), 0.36, 0.24, 0.60)
    cab(mk, M, 2.85, 1.95, 0.44, 1.98, P)
    mk.box(-0.98, 0.98, -2.6, 1.0, 0.60, 0.70, D)
    mk.box(-0.92, 0.92, -1.7, 0.9, 0.70, 1.75, P, 0.08)
    mk.box(-0.93, 0.93, -1.68, 0.88, 1.05, 1.25, M['gse'][('blue', 'green')[c % 2]])
    mk.box(-0.7, 0.7, -2.75, -2.0, 1.0, 1.06, M['steel'])
    rails(mk, D, [[(-0.7, -2.0, 1.06), (-0.7, -2.75, 1.06), (0.7, -2.75, 1.06), (0.7, -2.0, 1.06)]], 0.95)


@kit
def apron_bus(mk: Mesh, M: dict, c: int = 0) -> None:
    """the town's bus in the colours of the airport"""
    from vehicle_kits import vehicle

    A = M['aero_' + ('teal', 'navy', 'orange')[c % 3]]
    vehicle(
        mk,
        M,
        'bus',
        A,
        swap={
            'white': M['gse']['white'],
            'seat': M['plastic_dark'],
            'amber': M['gse']['yellow'],
            'steel': M['gse']['grey'],
        },
    )
    lamp(mk, M, 0, 5.0, 3.0)


@kit
def fire_engine(mk: Mesh, M: dict, c: int = 0) -> None:
    """airport fire engine with a roof monitor, three axles"""
    P = M['gse'][('red', 'hivis')[c % 2]]
    D, S, Y = M['plastic_dark'], M['shutter'], M['gse']['yellow']
    near = mk.lod == 0
    chassis(mk, M, 3.0, -5.5, 5.2, (3.6, -2.2, -3.9), 0.68, 0.42, 1.05)
    cabin(mk, M, 3.0, 5.6, 2.95, 0.85, 3.15, P, 0.55, 1.55)
    mk.slab([(-5.6, 1.05), (2.9, 1.05), (2.9, 3.20), (-5.2, 3.20), (-5.6, 2.85)], -1.48, 1.48, P, 0.12, 0.07)
    for s in (-1, 1):
        for a, b, z0 in ((-5.1, -4.95, 0), (-3.05, -3.0, 0)):
            pass
        for a, b, z0 in (
            (-5.25, -3.15, 1.62),
            (-3.0, -1.35, 1.62),
            (-1.15, 0.05, 1.28),
            (0.20, 1.40, 1.28),
            (1.55, 2.70, 1.28),
        ):  # lockers with roller shutters
            mk.box(s * 1.475, s * 1.484, a, b, z0, 2.66, S)
            if near:
                for y0, y1, z, z1 in (
                    (a - 0.03, a, z0 - 0.03, 2.70),
                    (b, b + 0.03, z0 - 0.03, 2.70),
                    (a, b, 2.66, 2.70),
                    (a, b, z0 - 0.03, z0),
                ):
                    mk.box(s * 1.475, s * 1.496, y0, y1, z, z1, M['alu_light'], 0.003)
                for i in range(int((2.62 - z0) / 0.09)):
                    mk.box(s * 1.482, s * 1.487, a, b, z0 + 0.05 + i * 0.09, z0 + 0.058 + i * 0.09, D)
                mk.tube([(s * 1.50, a + 0.2, z0 + 0.05), (s * 1.50, b - 0.2, z0 + 0.05)], 0.012, D, 5)
        mk.box(s * 1.478, s * 1.486, -5.3, 2.8, 2.82, 2.98, M['frame'][0])
        mk.box(s * 1.478, s * 1.488, -1.3, 2.8, 1.10, 1.22, Y)
        for y in (-2.2, -3.9, 3.6):
            mk.sweep(
                [
                    (s * 1.40, y + 0.84 * math.cos(a), 0.72 + 0.84 * math.sin(a))
                    for a in (i * math.pi / 10 for i in range(11))
                ][:: 1 if near else 2],
                [(-0.12, -0.02), (0.12, -0.02), (0.12, 0.025), (-0.12, 0.025)],
                D,
                normal=(1, 0, 0),
                smooth=near,
            ) if mk.lod < 2 else None
    mk.lathe([(0.24, 0), (0.24, 0.04), (0.16, 0.06), (0.15, 0.26), (0.10, 0.30)], 0, 4.0, M['steel'], 18, z=3.14)
    mk.tube([(0, 3.8, 3.5), (0, 5.0, 3.60)], 0.085, Y, 12)
    mk.tube([(0, 5.0, 3.60), (0, 5.3, 3.625)], 0.115, D, 12)
    for s in (-1, 1):
        mk.pad(s * 1.0 - 0.28, s * 1.0 + 0.28, 3.45, 3.72, 3.14, 3.30, 0.08, M['sign'][2], 0.03, 4)
    if mk.lod < 2:
        mk.box(-0.62, 0.62, -4.8, 2.4, 3.2, 3.23, M['steel'])
        L = M['alu_light']  # walkway, ladder, suction hoses
        for x in (-1.12, -0.80):
            mk.box(x - 0.025, x + 0.025, -4.4, 1.2, 3.28, 3.35, L)
        for i in range(19 if near else 6):
            y = -4.25 + i * (0.29 if near else 1.0)
            mk.tube([(-1.12, y, 3.315), (-0.80, y, 3.315)], 0.014, L, 5)
        for x in (0.80, 1.04):
            mk.tube([(x, -4.6, 3.32), (x, 1.8, 3.32)], 0.085, D, 12)
            [mk.tube([(x, y, 3.32), (x, y + 0.12, 3.32)], 0.10, M['brass'], 12) for y in (-4.72, 1.8)]
        rails(
            mk,
            L,
            [[(-1.36, 2.6, 3.2), (-1.36, -5.0, 3.2)], [(1.36, 2.6, 3.2), (1.36, -5.0, 3.2)]],
            0.32,
            0.018,
            False,
            2.0,
        )
        for s in (-1, 1):
            mk.box(s * 1.05, s * 1.35, -5.63, -5.58, 1.55, 1.90, M['lamp_red'], 0.01)
            mk.box(s * 1.05, s * 1.35, -5.63, -5.58, 1.93, 2.05, M['beacon'], 0.01)
        if near:
            for i in range(9):
                mk.box(0.55, 0.95, -5.70, -5.60, 1.3 + i * 0.22, 1.33 + i * 0.22, L, 0.004)
            for x in (0.55, 0.95):
                mk.tube([(x, -5.62, 1.2), (x, -5.70, 1.25), (x, -5.70, 3.2), (x, -5.45, 3.32)], 0.018, L, 6)
    mk.tube([(0, 5.6, 0.95), (0, 5.85, 0.85)], 0.08, Y, 10)
    hazard(mk, M, -1.4, 1.4, -5.6, 1.1, 1.5, -1)


@kit
def high_loader(mk: Mesh, M: dict, h: float = 2.4, c: int = 0) -> None:
    """lifts containers to the hold"""
    P, D, S = M['gse'][('yellow', 'white')[c % 2]], M['plastic_dark'], M['steel']
    mk.box(-1.55, 1.55, -4.2, 4.1, 0.35, 0.62, P, 0.03)
    for z, a, b in ((0.95, -4.3, 1.2), (h, 1.5, 4.3)):
        mk.box(-1.45, 1.45, a, b, z - 0.16, z - 0.04, P, 0.01)
        for i in range(int((b - a) / (0.3 if mk.lod == 0 else 1.4))):
            y = a + 0.15 + i * (0.3 if mk.lod == 0 else 1.4)
            mk.tube([(-1.2, y, z - 0.02), (1.2, y, z - 0.02)], 0.045, S, 6)
        for s in (-1, 1):
            mk.box(s * 1.32, s * 1.45, a, b, z - 0.04, z + 0.10, P)
    for s in (-1, 1):
        for q in ((1.7, 4.0), (4.0, 1.7)):
            mk.prism(
                [(q[0] - 0.09, 0.62), (q[0] + 0.09, 0.62), (q[1] + 0.09, h - 0.16), (q[1] - 0.09, h - 0.16)],
                s * 1.2 - 0.04 - (0.09 if q[0] > 2 else 0),
                s * 1.2 + 0.04 - (0.09 if q[0] > 2 else 0),
                S,
                'yz',
            )
        for y in (-3.0, -2.1, 2.9):
            wheel(mk, M, s * 1.38, y, 0.34, 0.24, s)
    mk.box(-1.68, -1.5, 1.6, 3.2, h - 0.1, h - 0.02, S)
    rails(mk, D, [[(-1.68, 1.6, h - 0.02), (-1.68, 3.2, h - 0.02)]], 1.0)
    mk.box(-1.68, -1.52, 2.9, 3.2, h - 0.02, h + 0.9, D, 0.02)


@kit
def follow_me(mk: Mesh, M: dict) -> None:
    """marshaller's car, yellow, with its board"""
    from vehicle_kits import car

    m = dict(M)
    m['paint_car'] = [M['gse']['yellow']] * len(M['paint_car'])
    car(mk, m, 'suv', 0)
    mk.box(-0.62, 0.62, -0.30, -0.18, 1.70, 2.12, M['plastic_dark'], 0.02)
    lamp(mk, M, 0, 0.1, 1.68)
    if mk.lod < 2:
        t = Mesh(mk.lod)
        t.text('FOLLOW ME', 0.20, M['gse']['yellow'], 0, 0, 0, 0.01, 1.1)
        mk.merge(t, (0, -0.305, 1.91), math.pi)
        mk.merge(t, (0, -0.175, 1.91), 0)


# ------------------------------------------------------------ small things on the ground
@kit
def cone(mk: Mesh, M: dict) -> None:
    mk.box(-0.18, 0.18, -0.18, 0.18, 0, 0.035, M['rubber'], 0.01)
    O, W = M['gse']['orange'], M['frame'][0]

    def r(z):
        return 0.135 - z * 0.15

    for a, b, m in ((0.035, 0.25, O), (0.25, 0.37, W), (0.37, 0.48, O), (0.48, 0.58, W), (0.58, 0.72, O)):
        mk.lathe([(r(a), a), (r(b), b)], 0, 0, m, 14 if mk.lod == 0 else 10)


@kit
def chock(mk: Mesh, M: dict) -> None:
    """pair of wheel chocks with the rope, either side of the wheel at the origin (radius .4, along Y)"""
    for s in (-1, 1):
        mk.prism(
            [(s * 0.42, 0), (s * 0.66, 0), (s * 0.58, 0.16), (s * 0.52, 0.17)], -0.32, 0.32, M['gse']['yellow'], 'yz'
        )
    mk.tube([(0.36, -0.55, 0.03), (0.42, 0, 0.02), (0.36, 0.55, 0.03)], 0.012, M['net'], 5)


@kit
def extinguisher(mk: Mesh, M: dict) -> None:
    R = M['gse']['red']
    mk.lathe([(0.05, 0), (0.17, 0.06), (0.17, 0.85), (0.10, 1.0), (0.04, 1.05)], 0, 0.05, R, 14, z=0.18)
    mk.box(-0.27, 0.27, -0.28, -0.22, 0.18, 0.24, M['plastic_dark'])
    mk.tube([(-0.2, -0.25, 0.2), (-0.2, -0.38, 1.1), (0.2, -0.38, 1.1), (0.2, -0.25, 0.2)], 0.018, M['plastic_dark'], 5)
    for s in (-1, 1):
        wheel(mk, M, s * 0.27, -0.12, 0.17, 0.07, s)
    mk.tube([(0, 0.05, 1.2), (0.18, 0.1, 1.05), (0.22, 0.1, 0.5)], 0.018, M['rubber'], 5)


@kit
def pit(mk: Mesh, M: dict) -> None:
    """fuel hydrant or power pit: lid flush with the slabs"""
    mk.lathe([(0.36, 0), (0.36, 0.012), (0.30, 0.016)], 0, 0, M['iron_grate'], 18, smooth=False)
    mk.lathe([(0.44, 0), (0.44, 0.008), (0.36, 0.010)], 0, 0, M['gse']['red'], 18, smooth=False)


@kit
def jet_barrier(mk: Mesh, M: dict, w: float = 6.0) -> None:
    """blast fence: curved slats on frames, 3 m high, turning the air up; the aircraft side is +Y"""
    S = M['steel']
    n = max(2, round(w / 2))
    P = [(1.0, 0.25), (0.62, 0.75), (0.32, 1.35), (0.12, 2.0), (0.0, 2.75)]
    for i in range(n + 1):
        x = -w / 2 + w * i / n
        mk.tube([(x, y - 0.06, z) for y, z in P], 0.045, S, 5)
        mk.tube([(x, -1.3, 0.02), (x, 0.28, 1.4)], 0.045, S, 5)
        mk.box(x - 0.15, x + 0.15, -1.5, 1.2, 0, 0.06, M['cast'])
    for a, b in zip(P, P[1:]):
        mk.prism(
            [(a[0], a[1]), (b[0], b[1] - 0.10), (b[0] - 0.03, b[1] - 0.10), (a[0] - 0.03, a[1])], -w / 2, w / 2, S, 'yz'
        )


@kit
def luggage_carts(mk: Mesh, M: dict, n: int = 9) -> None:
    """row of baggage trolleys pushed into each other, along X"""
    S, A = M['steel'], M['gse']['blue']
    n = n if mk.lod < 2 else 3
    for i in range(n):
        x = -1.6 + 3.2 * i / (n - 1) if n > 1 else 0
        for s in (-1, 1):
            mk.tube([(x + 0.35, s * 0.28, 0.16), (x - 0.40, s * 0.28, 0.22), (x - 0.46, s * 0.26, 1.0)], 0.016, S, 5)
            mk.lathe([(0.05, 0), (0.05, 0.04)], x + 0.3, s * 0.28, M['rubber'], 8, z=0.06, axis='z')
        mk.tube([(x - 0.46, -0.27, 1.0), (x - 0.46, 0.27, 1.0)], 0.025, A, 6)
        mk.box(x - 0.40, x + 0.34, -0.24, 0.24, 0.20, 0.22, S)
        if mk.lod == 0:
            mk.box(x - 0.45, x - 0.43, -0.2, 0.2, 0.62, 0.86, M['aero_teal'])


# ------------------------------------------------------------ signs, lights, masts
@kit
def high_mast(mk, M, h=25.0, heads=6, two=0):
    """apron floodlights: the lamps look to +Y, and to -Y as well if two"""
    S = M['steel']
    mk.lathe([(0.42, 0), (0.42, 0.06), (0.30, 0.08), (0.26, 1.5), (0.13, h)], 0, 0, S, 14)
    mk.box(-0.7, 0.7, -0.7, 0.7, -0.3, 0.06, M['cast'], 0.02)
    k = heads // 2
    w = k * 0.62
    mk.box(-w, w, -0.08, 0.08, h - 0.35, h - 0.22, S)
    mk.box(-w, w, -0.08, 0.08, h + 0.55, h + 0.68, S)
    for r, z in ((k, h - 0.1), (heads - k, h + 0.8)):
        for i in range(r):
            x = (i - (r - 1) / 2) * (2 * w / r)
            for s in (1, -1) if two else (1,):
                mk.prism(
                    [(s * 0.10, z - 0.42), (s * 0.46, z - 0.08), (s * 0.34, z + 0.06), (s * 0.02, z - 0.28)],
                    x - 0.27,
                    x + 0.27,
                    M['alu_dark'],
                    'yz',
                )  # the lens looks down and outwards
                p = [
                    (x + 0.25, s * 0.125, z - 0.41),
                    (x - 0.25, s * 0.125, z - 0.41),
                    (x - 0.25, s * 0.45, z - 0.103),
                    (x + 0.25, s * 0.45, z - 0.103),
                ]
                mk.card(*(p if s > 0 else p[::-1]), M['flood_lens'])
    mk.lathe([(0.10, h + 1.0), (0.10, h + 1.22)], 0.3, 0, M['obstruction'], 8)
    mk.tube([(0.3, 0, h + 0.6), (0.3, 0, h + 1.0)], 0.03, S, 5)
    if mk.lod < 2:
        rails(mk, S, [[(-w, -0.55, h - 0.3), (w, -0.55, h - 0.3)]], 0.9, 0.02, False)
        mk.box(-w, w, -0.58, -0.08, h - 0.36, h - 0.32, M['iron_grate'])
        mk.tube([(0, 0, h + 0.7), (0, 0, h + 1.9)], 0.015, S, 4)
        mk.box(0.24, 0.52, -0.18, 0.18, 0.5, 1.5, M['ac'], 0.01)


def letters(
    mk: Mesh, m: bpy.types.Material, s: str, size: float, t: tuple[float, ...], yaw: float, maxw: float | None = None
) -> None:
    q = Mesh(min(mk.lod, 1))
    q.text(s, size, m, 0, 0, 0, 0.006, maxw)
    mk.merge(q, t, yaw)


@kit
def stand_board(mk: Mesh, M: dict, s: str = '12', h: float = 6.5) -> None:
    """lit number of a stand on a post, readable from +Y (the taxiing aircraft)"""
    S = M['steel']
    mk.lathe([(0.11, 0), (0.09, h)], 0, 0, S, 10)
    mk.box(-0.25, 0.25, -0.25, 0.25, 0, 0.05, S)
    mk.box(-0.95, 0.95, -0.10, 0.12, h - 0.2, h + 1.5, M['alu_dark'], 0.03)
    mk.box(-0.88, 0.88, 0.12, 0.135, h - 0.13, h + 1.43, M['way_yellow'])
    if mk.lod < 2:
        letters(mk, M['plastic_dark'], s, 1.15, (0, 0.137, h + 0.65), 0, 1.6)


@kit
def vdgs(mk: Mesh, M: dict) -> None:
    """docking guidance display at the end of a stand's line, on the wall at the origin"""
    mk.box(-0.55, 0.55, 0, 0.28, -0.9, 0.9, M['plastic_dark'], 0.04)
    mk.box(-0.45, 0.45, 0.28, 0.29, 0.1, 0.75, M['car_glass'])
    mk.box(-0.06, 0.06, 0.29, 0.30, -0.7, 0, M['beacon'])
    mk.box(-0.4, -0.12, 0.29, 0.30, -0.35, -0.27, M['beacon'])
    mk.box(0.12, 0.4, 0.29, 0.30, -0.35, -0.27, M['nav_green'])


@kit
def taxi_sign(mk: Mesh, M: dict, rows: tuple[tuple[str, str], tuple[str, str]] = (('L', 'A'), ('D', 'B>'))) -> None:
    """lit board beside a taxiway, readable from +Y. rows of (kind, text): L where one is (yellow on black), D direction (black on yellow),
    M mandatory (white on red), R distance (white on black)"""
    W = [
        max(0.9, 0.52 * len(t.replace('<', '').replace('>', '')) + (0.62 if '<' in t or '>' in t else 0) + 0.36)
        for _, t in rows
    ]
    w = sum(W)
    x = w / 2
    D = M['plastic_dark']
    mk.box(-w / 2 - 0.04, w / 2 + 0.04, -0.13, 0.13, 0.28, 1.36, D, 0.02)
    for i in range(max(2, round(w / 1.2)) if mk.lod < 2 else 0):
        p = -w / 2 + 0.3 + (w - 0.6) * i / (max(2, round(w / 1.2)) - 1)
        mk.tube([(p, 0, 0), (p, 0, 0.3)], 0.04, M['gse']['yellow'], 6)
        mk.box(p - 0.12, p + 0.12, -0.12, 0.12, 0, 0.03, D)
    for (k, t), b in zip(rows, W):
        face, ink = {
            'L': ('way_black', 'way_yellow'),
            'D': ('way_yellow', 'plastic_dark'),
            'M': ('way_red', 'way_white'),
            'R': ('way_black', 'way_white'),
        }[k]
        m = x - b / 2
        mk.box(m - b / 2 + 0.012, m + b / 2 - 0.012, 0.13, 0.142, 0.33, 1.31, M[face])
        if mk.lod < 2:
            s = t.replace('<', '').replace('>', '')
            o = 0.31 if '<' in t else -0.31 if '>' in t else 0
            letters(mk, M[ink], s, 0.72, (m - o, 0.144, 0.82), 0, b - 0.3)
            if o:
                a = m + (b / 2 - 0.42) * (1 if o > 0 else -1)
                q = 1 if o > 0 else -1
                mk.prism(
                    [
                        (a + q * 0.24, 0.82),
                        (a + 0.0, 0.60),
                        (a + 0.0, 0.74),
                        (a - q * 0.22, 0.74),
                        (a - q * 0.22, 0.90),
                        (a + 0.0, 0.90),
                        (a + 0.0, 1.04),
                    ],
                    0.142,
                    0.148,
                    M[ink],
                )
        x -= b


@kit
def edge_light(mk: Mesh, M: dict, c: str = 'blue') -> None:
    mk.lathe(
        [(0.09, 0), (0.09, 0.02), (0.035, 0.03), (0.035, 0.26), (0.06, 0.28), (0.06, 0.30)],
        0,
        0,
        M['gse']['yellow'],
        10,
    )
    mk.lathe([(0.055, 0.30), (0.055, 0.36), (0.035, 0.40)], 0, 0, M['nav_' + c], 10)


@kit
def windsock(mk: Mesh, M: dict) -> None:
    """orange and white windsock on its pole"""
    S = M['frame'][0]
    mk.lathe([(0.09, 0), (0.05, 6.0)], 0, 0, S, 10)
    mk.box(-0.3, 0.3, -0.3, 0.3, -0.1, 0.06, M['cast'])
    n = 5
    for i in range(n):
        a, b = i / n, (i + 1) / n

        def R(t):
            return 0.42 - 0.24 * t

        def y(t):
            return 0.1 + 3.0 * t

        def z(t):
            return 5.75 - 0.75 * t * t

        def ring(t):
            return [
                (R(t) * math.cos(k * math.tau / 14), y(t), z(t) + R(t) * math.sin(k * math.tau / 14)) for k in range(14)
            ]

        p, q = ring(a), ring(b)
        m = M['gse']['orange'] if i % 2 == 0 else M['cloth'][0]
        vs = p + q
        f = [(k, (k + 1) % 14, 14 + (k + 1) % 14, 14 + k) for k in range(14)]
        mk.add(vs, f + [g[::-1] for g in f], m, closed=False, smooth=True)
    mk.tube(
        [(0.42 * math.cos(k * math.tau / 14), 0.1, 5.75 + 0.42 * math.sin(k * math.tau / 14)) for k in range(14)],
        0.02,
        S,
        5,
        closed=True,
    )


@kit
def radar(mk: Mesh, M: dict, h: float = 18.0) -> None:
    """surveillance radar: lattice tower, platform, turning reflector"""
    S = M['steel']
    a = 2.2
    for i in range(4):
        q = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        p, r = q[i], q[(i + 1) % 4]
        mk.tube([(p[0] * a, p[1] * a, 0), (p[0] * a * 0.7, p[1] * a * 0.7, h)], 0.11, S, 6)
        n = 5
        for k in range(n):
            f, g = 1 - 0.3 * k / n, 1 - 0.3 * (k + 1) / n
            z, y = h * k / n, h * (k + 1) / n
            mk.tube([(p[0] * a * g, p[1] * a * g, y), (r[0] * a * g, r[1] * a * g, y)], 0.05, S, 5)
            if mk.lod < 2:
                mk.tube([(p[0] * a * f, p[1] * a * f, z), (r[0] * a * g, r[1] * a * g, y)], 0.04, S, 5)
                mk.tube([(r[0] * a * f, r[1] * a * f, z), (p[0] * a * g, p[1] * a * g, y)], 0.04, S, 5)
    mk.box(-2.4, 2.4, -2.4, 2.4, h, h + 0.15, S)
    rails(
        mk,
        S,
        [
            [
                (-2.35, -2.35, h + 0.15),
                (2.35, -2.35, h + 0.15),
                (2.35, 2.35, h + 0.15),
                (-2.35, 2.35, h + 0.15),
                (-2.35, -2.35, h + 0.15),
            ]
        ],
    )
    mk.lathe([(0.7, 0), (0.7, 1.0), (0.35, 1.2), (0.35, 1.9)], 0, 0, M['frame'][0], 14, z=h + 0.15)
    n = 12
    R = M['frame'][0]
    for i in range(5):
        z = h + 2.1 + i * 0.55
        mk.tube(
            [(-3.2 + 6.4 * k / n, 0.5 * ((k / n - 0.5) * 2) ** 2 + 0.12 * abs(i - 2) ** 1.5, z) for k in range(n + 1)],
            0.05,
            R,
            5,
        )
    for k in range(0, n + 1, 1 if mk.lod == 0 else 3):
        mk.tube(
            [
                (-3.2 + 6.4 * k / n, 0.5 * ((k / n - 0.5) * 2) ** 2 + 0.12 * abs(i - 2) ** 1.5, h + 2.1 + i * 0.55)
                for i in range(5)
            ],
            0.025,
            R,
            4,
        )
    mk.tube([(0, 0, h + 2.0), (0, 1.6, h + 2.3)], 0.06, S, 6)
    mk.box(-0.25, 0.25, 1.5, 1.7, h + 2.2, h + 3.2, M['frame'][0])


@kit
def carport(mk: Mesh, M: dict, n: int = 8, solar: int = 1, cars: tuple = (), p: float = 2.5, d: float = 5.2) -> None:
    """row of n parking places (along X) under a roof with solar cells; the cars come in from +Y. cars: [[place, model, colour]]"""
    S = M['frame'][3]
    w = n * p
    h0, h1 = 2.5, 3.0
    for i in range(0, n + 1, 2) if mk.lod < 2 else range(0, n + 1, max(2, n // 3 * 2 or 2)):
        x = min(max(-w / 2 + i * p, -w / 2 + 0.15), w / 2 - 0.15)
        mk.box(x - 0.08, x + 0.08, 0.22, 0.42, 0, h0 - 0.05, S)
        mk.prism([(0, h0 - 0.20), (d, h1 - 0.16), (d, h1 - 0.06), (0, h0 - 0.02)], x - 0.06, x + 0.06, S, 'yz')
        if mk.lod == 0:
            mk.tube([(x, 0.4, 1.5), (x, 2.2, h0 + 0.02)], 0.045, S, 5)
    m = M['solar'] if solar else M['roof_ribbed']

    def Z(y, o=0):
        return h0 + (h1 - h0) * y / d + o

    mk.prism([(0, Z(0)), (d, Z(d)), (d, Z(d, 0.05)), (0, Z(0, 0.05))], -w / 2, w / 2, S, 'yz')
    k = max(1, round(w / 1.05)) if mk.lod < 2 else 1
    r = 3 if mk.lod < 2 else 1
    for i in range(k):
        for j in range(r):
            a, b = -w / 2 + w * i / k + 0.012, -w / 2 + w * (i + 1) / k - 0.012
            y, t = d * j / r + 0.012, d * (j + 1) / r - 0.012
            q = 6 if mk.lod else 1
            mk.card(
                (a, y, Z(y, 0.056)),
                (b, y, Z(y, 0.056)),
                (b, t, Z(t, 0.056)),
                (a, t, Z(t, 0.056)),
                m,
                (0, 0, (b - a), (t - y)),
            )
    from vehicle_kits import car

    for i, st, c in cars:
        q = Mesh(mk.lod)
        car(q, M, st, c)
        mk.merge(q, (-w / 2 + (i + 0.5) * p, d / 2 + 0.15, 0), 0 if (i * 7 + c) % 3 else math.pi)


# ------------------------------------------------------------ passenger bridge
def tunnel(
    mk: Any,
    M: Any,
    y0: float,
    y1: float,
    w: float,
    z: float,
    h: float,
    livery: bpy.types.Material,
    posts: float = 2.4,
    back: bool = False,
) -> None:
    """a stretch of tunnel along Y from y0 to y1, floor at 0: a floor beam, ribbed skirts, a long band of real glass, a roof"""
    P, S, _D = M['panel']['white'], M['panel']['silver'], M['panel']['dark']
    k = w / 2
    t = 0.06
    mk.box(-k, k, y0, y1, z - 0.32, z - 0.02, S, 0.02)
    mk.box(-k - 0.05, k + 0.05, y0, y1, z + h, z + h + 0.14, P, 0.03)
    if mk.lod > 1:
        mk.box(-k, k, y0, y1, z, z + h, S)
        for s in (-1, 1):
            mk.box(s * k, s * (k + 0.01), y0 + 0.15, y1 - 0.15, z + 0.95, z + 2.05, M['shop_glass'])
        return
    mk.box(-k + 0.02, k - 0.02, y0, y1, z - 0.02, z, M['rubber'])
    for s in (-1, 1):
        a, b = (s * (k - t), s * k)
        mk.box(a, b, y0, y1, z, z + 0.90, P)
        mk.box(a, b, y0, y1, z + 2.10, z + h, P)
        mk.box(s * k, s * (k + 0.012), y0 + 0.03, y1 - 0.03, z + 0.30, z + 0.62, livery)
        n = max(1, round((y1 - y0) / posts))
        X = s * (k - t / 2)
        for i in range(n):
            u, v = y0 + (y1 - y0) * i / n + 0.05, y0 + (y1 - y0) * (i + 1) / n - 0.05
            p = [(X, v, z + 0.90), (X, u, z + 0.90), (X, u, z + 2.10), (X, v, z + 2.10)]
            mk.card(*(p if s < 0 else p[::-1]), M['pane_clear'])
        for i in range(n + 1):
            u = y0 + (y1 - y0) * i / n
            mk.box(a, s * (k + 0.02), max(y0, u - 0.05), min(y1, u + 0.05), z - 0.02, z + h, S)
        if mk.lod == 0:
            mk.tube(
                [(s * (k - 0.14), y0 + 0.1, z + 0.95), (s * (k - 0.14), y1 - 0.1, z + 0.95)], 0.02, M['alu_light'], 6
            )
    for i in range(max(1, round((y1 - y0) / 2.4))):
        u = y0 + 1.2 + i * 2.4
        mk.box(-0.12, 0.12, u - 0.55, min(y1 - 0.05, u + 0.55), z + h - 0.05, z + h - 0.01, M['ceiling_light'])


@kit
def jetbridge(
    mk: Mesh,
    M: dict,
    L: float = 18.0,
    z0: float = 4.2,
    z1: float = 3.4,
    cab: float = 70.0,
    walk: Any = (),
    s: str = '12',
    c: int = 0,
) -> None:
    """Passenger bridge. Origin on the ground under the turning column by the building; the telescopic tunnel runs towards +Y to the axis of the
    cab at distance L; floor z0 at the column, z1 at the cab, whose mouth is turned by `cab` degrees (positive to the left, seen along +Y).
    walk: [length, direction in degrees] of the fixed part from the column to the building, whose end is at height z0."""
    P, S, D, G = M['panel']['white'], M['panel']['silver'], M['panel']['dark'], M['steel']
    A = M['aero_' + ('teal', 'navy', 'orange', 'wine')[c % 4]]
    slope = (z1 - z0) / L
    h = 2.45
    # ---- column and turning room
    mk.lathe([(1.0, 0), (1.0, 0.10), (0.52, 0.12), (0.52, z0 - 0.75), (1.0, z0 - 0.45)], 0, 0, S, 20)
    seg = 20 if mk.lod < 2 else 12
    R = 1.85
    mk.lathe([(R + 0.08, z0 - 0.45), (R + 0.08, z0 - 0.02)], 0, 0, S, 28, smooth=False)
    mk.lathe(
        [(R + 0.12, z0 + h + 0.02), (R + 0.12, z0 + h + 0.28), (R - 0.5, z0 + h + 0.42)], 0, 0, P, 28, smooth=False
    )
    wa = math.radians(walk[1]) if walk else math.pi

    def gap(a):
        return min(
            abs((a - b + math.pi) % math.tau - math.pi) for b in ((0.0, wa) if walk else (0.0,))
        )  # angles measured from +Y to the left

    for i in range(seg * 2 if mk.lod == 0 else seg):
        n = seg * 2 if mk.lod == 0 else seg
        a = (i + 0.5) * math.tau / n
        if gap(a) < 0.80:
            continue

        def p(q, r):
            return (-r * math.sin(q), r * math.cos(q))

        d = math.pi / n * 0.92
        q = [p(a - d, R), p(a + d, R), p(a + d, R - 0.05), p(a - d, R - 0.05)]
        mk.prism(q, z0 - 0.02, z0 + h + 0.02, S if i % 2 else P, 'xy')
    # ---- fixed walkway
    if walk:
        q = Mesh(mk.lod)
        l = walk[0]
        tunnel(q, M, R - 0.55, l, 2.9, z0, h, A)
        if l > 9:
            [q.box(x - 0.16, x + 0.16, l * 0.6 - 0.16, l * 0.6 + 0.16, 0, z0 - 0.3, S) for x in (-1.0, 1.0)]
        mk.merge(q, (0, 0, 0), wa)
    # ---- telescopic tunnel, each part wider than the one before
    q = Mesh(mk.lod)
    parts = 3 if L > 17 else 2
    a, b = R - 0.5, L - 1.6
    l = b - a
    W = (2.35, 2.65, 2.95)[3 - parts :]
    for i in range(parts):
        u = a + l * i / parts - (0.6 if i else 0)
        v = a + l * (i + 1) / parts
        tunnel(q, M, u, v, W[i], -0.05 * i, h + 0.10 * i, A)
        if i:
            q.box(
                -W[i] / 2 - 0.06,
                W[i] / 2 + 0.06,
                u - 0.12,
                u + 0.05,
                -0.30,
                h + 0.14 + 0.10 * i,
                P if mk.lod > 1 else S,
            )
            q.box(-W[i] / 2 - 0.02, W[i] / 2 + 0.02, u - 0.02, u + 0.3, h + 0.24 + 0.1 * i, h + 0.30 + 0.1 * i, D)
    if mk.lod < 2:  # cable tray and energy chain under the tunnel
        q.box(-0.55, -0.25, a + 0.5, b - 0.4, -0.52, -0.34, D)
        q.box(-0.2, 0.2, b - 3.6, b - 2.4, h + 0.30, h + 0.85, M['ac'], 0.03)
    q.v = [(x, y, z + z0 + slope * y) for x, y, z in q.v]
    mk.merge(q)
    # ---- lift columns and wheels
    y = a + l * 0.80
    zb = z0 + slope * y - 0.45
    O = 1.85
    for x in (-O, O):
        mk.box(x - 0.19, x + 0.19, y - 0.19, y + 0.19, 0.62, zb + 1.9, S, 0.02)
        mk.box(x - 0.13, x + 0.13, y - 0.13, y + 0.13, zb + 1.9, zb + 2.7, G)
    mk.box(-O - 0.2, O + 0.2, y - 0.24, y + 0.24, zb - 0.25, zb, S, 0.02)
    mk.box(-O, O, y - 0.16, y + 0.16, 0.5, 0.82, S, 0.02)
    mk.box(-O - 0.25, O + 0.25, y - 0.55, y - 0.30, 0.55, 0.72, M['gse']['yellow'])
    hazard(mk, M, -O - 0.25, O + 0.25, y + 0.20, 0.55, 0.80)
    if mk.lod < 3:
        for x in (-1.15, 1.15):
            for e in (-1, 1):
                wheel(mk, M, x + e * 0.34, y, 0.48, 0.36, e)
            mk.box(x - 0.10, x + 0.10, y - 0.2, y + 0.2, 0.4, 0.75, D)
    # ---- cab: a drum that turns, with a mouth and a folding canopy
    zc = z1 - 0.10
    r = 1.75
    q = Mesh(mk.lod)
    q.lathe([(r + 0.05, -0.40), (r + 0.05, 0)], 0, 0, S, 24, smooth=False)
    q.lathe([(r + 0.1, h + 0.22), (r + 0.1, h + 0.42), (r - 0.4, h + 0.55)], 0, 0, P, 24, smooth=False)
    n = 28 if mk.lod == 0 else 14
    back = math.pi - math.radians(cab)  # the tunnel comes from there, in the frame of the cab
    for i in range(n):
        t = (i + 0.5) * math.tau / n
        g = min(abs((t - k + math.pi) % math.tau - math.pi) for k in (0.0, back))
        if g < 0.82:
            continue
        d = math.pi / n * 1.0

        def p(w, o):
            return (-o * math.sin(w), o * math.cos(w))

        q.prism([p(t - d, r), p(t + d, r), p(t + d, r - 0.06), p(t - d, r - 0.06)], 0, h + 0.22, P, 'xy')
    q.box(-1.55, 1.55, 0.9, 2.45, -0.30, 0, S, 0.02)
    q.box(-1.45, 1.45, 2.40, 2.62, -0.22, 0.02, M['rubber'], 0.04)
    q.box(-1.55, 1.55, 0.9, 2.2, h + 0.25, h + 0.40, P, 0.02)
    for e in (-1, 1):
        q.box(e * 1.47, e * 1.55, 0.9, 2.2, 0, h + 0.25, P)
        q.box(e * 1.55, e * 1.56, 1.2, 1.95, 1.0, 1.9, M['car_glass'])
    f = 5 if mk.lod < 2 else 1  # bellows
    for i in range(f):
        o = 2.2 + 0.42 * i / f
        m = 0.42 / f
        e = 0.06 * (i % 2)
        for x in (-1, 1):
            q.box(x * (1.30 + e), x * (1.62 + e), o, o + m, 0.0, h + 0.42 + e, M['tarp'][4] if i % 2 else D)
        q.box(-1.62 - e, 1.62 + e, o, o + m, h + 0.12, h + 0.46 + e, M['tarp'][4] if i % 2 else D)
    q.box(-0.5, 0.5, 1.3, 1.6, h + 0.20, h + 0.245, M['ceiling_light'])
    q.box(-1.4, -0.9, 0.95, 1.25, 0, 1.05, D, 0.02)
    mk.merge(q, (0, L, zc), math.radians(cab))
    # ---- service stairs at the right, number boards
    zt = z0 + slope * (L - 3.0) - 0.05
    x = 1.55 + 0.15
    g = 1.0
    q = Mesh(mk.lod)
    q.box(-0.55, 0.55, -0.55, 0.65, zt - 0.08, zt, G)
    run = (zt) * 1.05
    steps(q, G, -0.42, 0.42, (-0.55 - run, 0), (-0.55, zt))
    rails(
        q,
        G,
        [
            [(0.45, -0.55 - run, 0.1), (0.45, -0.55, zt), (0.45, 0.62, zt), (-0.3, 0.62, zt)],
            [(-0.45, -0.55 - run, 0.1), (-0.45, -0.6, zt)],
        ],
    )
    if zt - zb > -9:
        mk.merge(q, (x + 0.55, L - 3.0, 0), 0.0)
    zn = z0 + slope * (L - 5) + h + 0.35
    for e, yaw in ((1, -math.pi / 2), (-1, math.pi / 2)):
        t = Mesh(mk.lod)
        t.box(-0.8, 0.8, -0.06, 0.06, 0, 1.2, M['way_yellow'], 0.02)
        if mk.lod < 2:
            t.text(s, 0.95, M['plastic_dark'], 0, 0.062, 0.6, 0.006, 1.4)
        mk.merge(t, (e * 1.25, L - 5.2, zn), yaw)
