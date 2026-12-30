"""Pieces of landmarks (scripts/landmarks.py) and of tiled roofs (scripts/roofs.py), built with meshkit.
Wall pieces: origin on the wall plane, +X along the wall, +Y outwards, +Z up. Roof pieces: +Y points down the slope."""

from __future__ import annotations

from typing import TYPE_CHECKING

from collections.abc import Callable
import math
from facade_kits import P3, outline

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def frusta(
    mk: Mesh,
    prof: list[tuple[float, float]],
    mat: bpy.types.Material,
    n: int = 4,
    turn: float | None = None,
    x: float = 0.0,
    y: float = 0.0,
    smooth: bool = False,
) -> None:
    """stacked rings of n sides, prof = [(half width, height)] from bottom to top"""
    turn = math.pi / n if turn is None else turn
    k = 1 / math.cos(math.pi / n)
    vs = [
        (x + a * k * math.cos(turn + i * math.tau / n), y + a * k * math.sin(turn + i * math.tau / n), h)
        for a, h in prof
        for i in range(n)
    ]
    fs = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(len(prof) - 1)
        for i in range(n)
    ]
    mk.add(vs, fs + [tuple(reversed(range(n))), tuple((len(prof) - 1) * n + i for i in range(n))], mat, smooth=smooth)


def cross(mk: Mesh, M: dict, z: float, s: float = 1.0, x: float = 0.0, y: float = 0.0) -> None:
    """ball, vane and cross on top of a spire"""
    mk.lathe(
        [
            (0.05 * s, 0),
            (0.05 * s, 0.25 * s),
            (0.20 * s, 0.34 * s),
            (0.27 * s, 0.52 * s),
            (0.20 * s, 0.70 * s),
            (0.04 * s, 0.78 * s),
        ],
        x,
        y,
        M['bronze'],
        14,
        z=z,
    )
    if mk.lod < 2:
        m = M['iron']
        t = 0.022 * s
        mk.box(x - t, x + t, y - t, y + t, z + 0.75 * s, z + 2.1 * s, m)
        mk.box(x - 0.36 * s, x + 0.36 * s, y - t, y + t, z + 1.58 * s, z + 1.64 * s, m)
        if mk.lod == 0:
            for a, b in ((-0.36, 1.61), (0.36, 1.61), (0, 2.1)):
                mk.lathe([(0.01, -0.06 * s), (0.055 * s, 0), (0.01, 0.06 * s)], x + a * s, y, m, 8, z=z + b * s)


# ======================================================================== on tiled roofs
@kit
def dormer(mk: Mesh, M: dict, p: float = 0.445, fr: int = 0, slate: int = 0, w: float = 1.3) -> None:
    """gabled dormer; z 0 = roof surface at its front, p = slope of the roof"""
    a, h, r = w / 2, 1.42, 0.42
    wall, tile, f = M['cornice'], M['tile'][2 if slate else 0], M['frame'][fr]

    def back(z):
        return -z / p  # where the roof reaches the height z

    for s in (-1, 1):  # cheeks
        mk.prism([(0, -0.25), (0, h), (back(h), h), (-0.02, -0.25)], s * a - 0.06, s * a + 0.06, wall, 'yz')
    if mk.lod == 2:
        mk.box(-a, a, -0.3, 0.0, -0.2, h, wall)
        if mk.mid:
            mk.box(-a + 0.16, a - 0.16, 0, 0.03, 0.12, h - 0.16, M['glass'])
    else:
        mk.box(-a, a, -0.14, 0, -0.25, 0.12, wall)
        mk.box(-a, a, -0.14, 0, h - 0.16, h, wall)
        for s in (-1, 1):
            mk.box(s * a, s * (a - 0.16), -0.14, 0.02, 0.12, h - 0.16, wall)
        mk.box(-a - 0.06, a + 0.06, -0.05, 0.07, 0.08, 0.14, M['stone'], 0.01)
        g = a - 0.16
        mk.box(-g, g, -0.115, -0.105, 0.12, h - 0.16, M['glass'])
        for x0, x1 in ((-g, -g + 0.06), (-0.035, 0.035), (g - 0.06, g)):
            mk.box(x0, x1, -0.105, -0.05, 0.12, h - 0.16, f)
        for z in (0.12, h - 0.22) + ((0.62,) if mk.lod == 0 else ()):
            mk.box(-g, g, -0.105, -0.055, z, z + (0.06 if z != 0.62 else 0.03), f)
    mk.prism([(-a - 0.06, h), (a + 0.06, h), (0, h + r)], -0.12, -0.02, wall)  # gable
    o = 0.16
    q = r / (a + 0.06)
    for s in (-1, 1):  # roof: two slopes that run back into the big one
        e = a + 0.06 + o
        ze, zr = h - o * q, h + r
        vs = [(s * e, 0.16, ze), (0, 0.16, zr), (0, back(zr), zr), (s * e, back(ze), ze)]
        up = [(x, y, z + 0.09) for x, y, z in vs]
        mk.add(vs + up, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], tile)
    if mk.lod == 0:
        mk.tube([(0, 0.17, h + r + 0.09), (0, back(h + r), h + r + 0.09)], 0.07, tile, 8)


@kit
def velux(mk: Mesh, M: dict, p: float = 0.445, w: float = 0.94, l: float = 1.4) -> None:
    """roof window lying in the slope; z 0 = roof surface at its middle"""
    if mk.lod == 2 and not mk.mid:
        return
    k = math.sqrt(1 + p * p)

    def bar(x0, x1, a0, a1, d0, d1, m):  # a: down the slope, d: off the surface
        vs = [(x, a / k + d * p / k, -a * p / k + d / k) for d in (d0, d1) for a in (a0, a1) for x in (x0, x1)]
        mk.add(vs, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], m)

    a, b = w / 2, l / 2
    bar(-a - 0.10, a + 0.10, -b - 0.10, b + 0.16, -0.05, 0.05, M['alu_dark'])
    bar(-a + 0.07, a - 0.07, -b + 0.07, b - 0.07, 0.05, 0.075, M['glass'])
    if mk.lod == 0:
        for x0, x1, y0, y1 in (
            (-a, -a + 0.07, -b, b),
            (a - 0.07, a, -b, b),
            (-a, a, -b, -b + 0.07),
            (-a, a, b - 0.07, b),
        ):
            bar(x0, x1, y0, y1, 0.05, 0.10, M['frame'][3])


@kit
def roof_stack(mk: Mesh, M: dict, w: int = 0, n: int = 2) -> None:
    """chimney with n flues; z 0 = roof surface"""
    m = [M['cornice'], M['wall'][10], M['wall'][1]][w]
    a = 0.22 + 0.19 * n
    h = 1.35
    mk.box(-a, a, -0.27, 0.27, -0.7, h, m, 0.01)
    mk.box(-a - 0.06, a + 0.06, -0.33, 0.33, h, h + 0.09, M['stone'] if w != 1 else m, 0.015)
    if mk.lod == 2:
        return
    if mk.lod == 0:
        mk.box(-a - 0.03, a + 0.03, -0.30, 0.30, h - 0.22, h - 0.16, m, 0.01)
    for i in range(n):
        x = (i - (n - 1) / 2) * 0.38
        mk.lathe(
            [(0.12, 0), (0.105, 0.32), (0.135, 0.34), (0.135, 0.39), (0.10, 0.40)], x, 0, M['clay'], 12, z=h + 0.09
        )


@kit
def roof_aerial(mk: Mesh, M: dict) -> None:
    if mk.lod == 2:
        return
    m = M['steel']
    mk.tube([(0, 0, -0.3), (0, 0, 2.6)], 0.02, m, 6)
    for z, l, n in ((2.5, 1.1, 11), (2.0, 0.8, 7)):
        mk.tube([(0, -l * 0.3, z), (0, l * 0.7, z)], 0.010, m, 5)
        k = n if mk.lod == 0 else 4
        for i in range(k):
            y = -l * 0.3 + l * i / (k - 1)
            r = 0.22 - 0.10 * i / k
            mk.tube([(-r, y, z), (r, y, z)], 0.005, m, 4)


# ======================================================================== churches
@kit
def dome(
    mk: Mesh, M: dict, r: float = 4.0, drum: float = 3.0, st: int = 0, wall: str = 'cornice', deep: float = 1.2
) -> None:
    """drum with windows, ribbed dome and lantern; z 0 = a metre below its square base ends, which goes down into the roof by `deep`. st: 0 slate, 1 tiles"""
    k, _, i = wall.partition(':')
    w = M[k][int(i)] if i else M[k]
    s, t = M['stone'], M['tile'][2 if st == 0 else 0]
    b = r + 0.35
    mk.box(-b, b, -b, b, -deep, 1.1, w)
    mk.box(-b - 0.15, b + 0.15, -b - 0.15, b + 0.15, 1.1, 1.3, s, 0.03)
    z0, z1 = 1.3, 1.3 + drum
    frusta(mk, [(r * 0.96, z0), (r * 0.96, z1)], w, 8)
    frusta(
        mk,
        [
            (r * 0.99, z1 - 0.1),
            (r * 1.03, z1 + 0.12),
            (r * 1.10, z1 + 0.22),
            (r * 1.10, z1 + 0.38),
            (r * 0.98, z1 + 0.40),
        ],
        s,
        8,
    )
    n = 14 if mk.lod == 0 else 7 if mk.lod == 1 else 4
    H = r * 1.12
    prof = [
        (r * math.cos(q * math.pi / 2 / n * 0.93), z1 + 0.38 + H * math.sin(q * math.pi / 2 / n * 0.93))
        for q in range(n + 1)
    ]
    frusta(mk, prof, t, 8)
    top = prof[-1][1]
    if mk.lod < 2:
        for q in range(8):
            a = math.pi / 8 + q * math.tau / 8
            c = 1 / math.cos(math.pi / 8)
            mk.tube([(p * c * math.cos(a), p * c * math.sin(a), z + 0.02) for p, z in prof], 0.09, M['pipe'], 6)
            a = q * math.tau / 8
            ca, sa = math.cos(a), math.sin(a)
            f = r * 0.96
            hw = r * 0.16
            hz = drum * 0.68

            def on(x, y, z):  # the window's own frame, turned to the side of the drum
                return (ca * (f + y) - sa * x, sa * (f + y) + ca * x, z)

            o = outline(hw * 2, hz, z0 + drum * 0.16, 'round', seg=10 if mk.lod == 0 else 6)
            mk.add([on(x, 0.02, z) for x, z in o], [tuple(range(len(o)))], M['glass'], closed=False)
            path = [on(x, 0.03, z) for x, z in o]
            mk.tube(path, 0.07, s, 6, closed=True)
            for x in (-r * 0.33, r * 0.33):  # pilasters of the drum
                vs = [on(x + dx, y, z) for z in (z0, z1) for y in (-0.05, 0.12) for dx in (-0.14, 0.14)]
                mk.add(vs, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], s)
    l = max(0.55, r * 0.20)  # lantern
    frusta(
        mk,
        [
            (l * 1.35, top - 0.25),
            (l * 1.35, top + 0.12),
            (l, top + 0.14),
            (l, top + 1.6 * l + 0.8),
            (l * 1.25, top + 1.6 * l + 0.85),
            (l * 1.25, top + 1.6 * l + 1.0),
        ],
        s,
        8,
    )
    e = top + 1.6 * l + 1.0
    if mk.lod < 2:
        for q in range(8):
            a = q * math.tau / 8
            ca, sa = math.cos(a), math.sin(a)
            y = l + 0.012
            pts = [
                (-l * 0.22, top + 0.35),
                (l * 0.22, top + 0.35),
                (l * 0.22, top + 1.4 * l + 0.6),
                (-l * 0.22, top + 1.4 * l + 0.6),
            ]
            mk.add([(ca * y - sa * x, sa * y + ca * x, z) for x, z in pts], [(0, 1, 2, 3)], M['glass'], closed=False)
    frusta(mk, [(l * 1.15, e), (l * 0.95, e + l * 0.7), (l * 0.5, e + l * 1.25), (l * 0.12, e + l * 1.7)], t, 8)
    cross(mk, M, e + l * 1.65, max(0.7, r * 0.22))


@kit
def chapitel(mk: Mesh, M: dict, w: float = 5.0, h: float = 8.0, st: int = 0) -> None:
    """slate spire of the towers of Castile: ogee roof, small dormers, open lantern and needle. st 1: plain tiled pyramid"""
    a = w / 2
    s = M['stone']
    t = M['tile'][2 if st == 0 else 0]
    frusta(mk, [(a + 0.05, -0.3), (a + 0.10, 0), (a + 0.38, 0.16), (a + 0.38, 0.32), (a + 0.20, 0.36)], s, 4)
    if st:
        frusta(mk, [(a + 0.36, 0.30), (0.12, 0.32 + a * 0.95)], t, 4)
        cross(mk, M, 0.25 + a * 0.95, 0.9)
        return
    prof = [
        (a + 0.34, 0.34),
        (a * 0.93, 0.62),
        (a * 0.80, h * 0.16),
        (a * 0.66, h * 0.27),
        (a * 0.47, h * 0.36),
        (a * 0.36, h * 0.41),
    ]
    frusta(mk, prof, t, 4)
    z = h * 0.41
    frusta(mk, [(a * 0.42, z), (a * 0.42, z + 0.14)], M['pipe'], 4)
    frusta(mk, [(a * 0.30, z + 0.1), (a * 0.30, z + h * 0.16)], t, 4)  # lantern
    if mk.lod < 2:
        for q in range(4):
            c, d = math.cos(q * math.pi / 2), math.sin(q * math.pi / 2)
            o = outline(a * 0.30, h * 0.12, z + 0.2, 'round', seg=8)
            y = a * 0.30 + 0.012
            mk.add(
                [(c * y - d * x, d * y + c * x, zz) for x, zz in o],
                [tuple(range(len(o)))],
                M['plastic_dark'],
                closed=False,
            )
            y0, zz = a * 0.80, h * 0.15  # dormers of the big slope
            b, g = a * 0.17, a * 0.42
            vs = [
                (-b, y0 - 0.5, zz),
                (b, y0 - 0.5, zz),
                (b, y0 - 0.5, zz + g),
                (0, y0 - 0.5, zz + g * 1.45),
                (-b, y0 - 0.5, zz + g),
                (-b, y0 + 0.14, zz),
                (b, y0 + 0.14, zz),
                (b, y0 + 0.14, zz + g),
                (0, y0 + 0.14, zz + g * 1.45),
                (-b, y0 + 0.14, zz + g),
            ]
            mk.add(
                [(c * v - d * u, d * v + c * u, k) for u, v, k in vs],
                [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)],
                t,
            )
            mk.add(
                [
                    (c * (y0 + 0.155) - d * u, d * (y0 + 0.155) + c * u, k)
                    for u, k in (
                        (-b * 0.6, zz + 0.1),
                        (b * 0.6, zz + 0.1),
                        (b * 0.6, zz + g * 0.95),
                        (-b * 0.6, zz + g * 0.95),
                    )
                ],
                [(0, 1, 2, 3)],
                M['plastic_dark'],
                closed=False,
            )
    z += h * 0.16
    frusta(
        mk, [(a * 0.42, z), (a * 0.40, z + 0.12), (a * 0.24, z + h * 0.06), (a * 0.10, z + h * 0.16), (0.05, h)], t, 4
    )
    cross(mk, M, h - 0.1, max(0.8, a * 0.32))


def column(mk: Mesh, M: dict, x: float, y: float, r: float, z0: float, z1: float, m: bpy.types.Material) -> None:
    """a column with base and capital"""
    h = z1 - z0
    if mk.lod == 2:
        mk.box(x - r, x + r, y - r, y + r, z0, z1, m)
        return
    mk.box(x - r * 1.35, x + r * 1.35, y - r * 1.35, y + r * 1.35, z0, z0 + r * 0.5, m)
    mk.lathe(
        [
            (r * 1.25, 0),
            (r * 1.28, r * 0.2),
            (r * 1.05, r * 0.4),
            (r, r * 0.5),
            (r, h * 0.35),
            (r * 0.85, h - r * 2.0),
            (r * 0.95, h - r * 1.9),
            (r * 0.88, h - r * 1.8),
            (r * 1.2, h - r * 1.25),
            (r * 1.2, h - r * 1.1),
        ],
        x,
        y,
        m,
        20,
        z=z0 + r * 0.5,
    )
    mk.box(x - r * 1.35, x + r * 1.35, y - r * 1.35, y + r * 1.35, z1 - r * 0.62, z1, m)


@kit
def church_portal(mk: Mesh, M: dict, w: float = 2.0, h: float = 3.6, H: float = 8.0, st: float = 0) -> None:
    """stone portal round a door: columns, entablature, pediment and a niche with its saint (H: total height)"""
    s = M['stone']
    a = w / 2 + 0.30
    r = 0.19
    d = 0.42
    b = a + 0.85
    for q in (-1, 1):
        mk.box(q * (a - 0.16), q * b, -0.05, 0.22, -1.0, 0.75, s, 0.02)
        mk.box(q * (a - 0.12), q * (b - 0.02), -0.05, 0.10, 0.75, h + 0.55, s)
        mk.box(q * (a - 0.12), q * (b + 0.02), -0.05, d + 0.18, -1.0, 0.78, s, 0.02)
        column(mk, M, q * (a + 0.34), d - 0.06, r, 0.78, h + 0.55, s)
        mk.box(q * (w / 2 + 0.01), q * (a - 0.1), -0.05, 0.08, 0, h + 0.3, s)
    z = h + 0.55
    mk.box(-a, a, -0.05, 0.07, h + 0.02, z, s)
    for y, u, v in ((d + 0.12, 0, 0.22), (d + 0.04, 0.22, 0.50), (d + 0.22, 0.50, 0.60), (d + 0.34, 0.60, 0.72)):
        mk.box(-b - (y - d), b + (y - d), -0.05, y, z + u, z + v, s, 0.01)
    z += 0.72
    if H - z < 1.6:
        return
    g = min(1.35, (H - z) * 0.45)  # split pediment
    for q in (-1, 1):
        mk.prism(
            [
                (q * (b + 0.30), z),
                (q * 0.75, z + g),
                (q * 0.75, z + g + 0.22),
                (q * (b + 0.42), z + 0.20),
                (q * (b + 0.42), z),
            ],
            -0.05,
            d + 0.20,
            s,
        )
        mk.prism([(q * (b + 0.1), z), (q * 0.75, z), (q * 0.75, z + g)], -0.05, 0.10, s)
    n0, n1 = z + 0.15, min(H - 0.75, z + 2.6)  # niche
    if n1 - n0 > 1.2:
        o = outline(0.86, n1 - n0, n0, 'round', seg=10)
        mk.box(-0.70, -0.43, -0.05, 0.26, n0 - 0.15, n1 - 0.1, s, 0.015)
        mk.box(0.43, 0.70, -0.05, 0.26, n0 - 0.15, n1 - 0.1, s, 0.015)
        mk.add(P3(o, 0.015), [tuple(reversed(range(len(o))))], M['granite'], closed=False)
        mk.box(-0.80, 0.80, -0.05, 0.34, n1 - 0.1, n1 + 0.12, s, 0.015)
        mk.prism([(-0.86, n1 + 0.12), (0.86, n1 + 0.12), (0, n1 + 0.55)], -0.05, 0.30, s)
        k = (n1 - n0 - 0.35) / 1.6  # the figure
        mk.box(-0.24, 0.24, 0.0, 0.24, n0 - 0.02, n0 + 0.10, s)
        mk.lathe(
            [
                (0.19 * k, 0),
                (0.21 * k, 0.10),
                (0.16 * k, 0.7 * k),
                (0.20 * k, 1.05 * k),
                (0.20 * k, 1.18 * k),
                (0.07 * k, 1.28 * k),
                (0.10 * k, 1.36 * k),
                (0.10 * k, 1.46 * k),
                (0.03, 1.56 * k),
            ],
            0,
            0.13,
            s,
            12,
            z=n0 + 0.10,
        )


@kit
def oculus(mk: Mesh, M: dict, r: float = 1.0) -> None:
    """round window"""
    mk.lathe(
        [(r + 0.28, -0.02), (r + 0.28, 0.10), (r + 0.14, 0.16), (r, 0.08), (r, 0.02)],
        0,
        0,
        M['stone'],
        32,
        axis='y',
        smooth=False,
    )
    n = 24
    mk.add(
        [(r * math.cos(i * math.tau / n), 0.03, r * math.sin(i * math.tau / n)) for i in range(n)],
        [tuple(reversed(range(n)))],
        M['stained'][1],
        uvs=[(0.5 + 0.5 * math.cos(i * math.tau / n), 0.5 + 0.5 * math.sin(i * math.tau / n)) for i in range(n)],
        closed=False,
    )
    if mk.lod == 0:
        for i in range(8):
            a = i * math.tau / 8
            mk.tube(
                [(r * 0.25 * math.cos(a), 0.06, r * 0.25 * math.sin(a)), (r * math.cos(a), 0.06, r * math.sin(a))],
                0.035,
                M['stone'],
                5,
            )
        mk.tube(
            [(r * 0.25 * math.cos(q * math.tau / 14), 0.06, r * 0.25 * math.sin(q * math.tau / 14)) for q in range(14)],
            0.04,
            M['stone'],
            5,
            closed=True,
        )


@kit
def bell(mk: Mesh, M: dict, r: float = 0.42) -> None:
    mk.lathe(
        [(r, 0), (r * 0.92, r * 0.18), (r * 0.66, r * 0.8), (r * 0.55, r * 1.35), (r * 0.3, r * 1.6), (0.03, r * 1.66)],
        0,
        0,
        M['bronze'],
        18,
    )
    if mk.lod < 2:
        mk.box(-r * 1.3, r * 1.3, -0.09, 0.09, r * 1.62, r * 2.1, M['rafter'], 0.02)
        mk.lathe([(0.05, -r * 0.2), (0.09, -r * 0.1), (0.03, r * 0.3)], 0, 0, M['iron'], 8)


@kit
def espadana(mk: Mesh, M: dict, w: float = 4.0, h: float = 4.6, wall: str = 'cornice') -> None:
    """bell gable on top of a facade: two arches, a third one above, pediment and cross"""
    k, _, i = wall.partition(':')
    m = M[k][int(i)] if i else M[k]
    s = M['stone']
    a = w / 2
    y0, y1 = -0.75, -0.05
    z1 = h * 0.56
    mk.box(-a, a, y0, y1, -0.3, 0.5, m)
    q = a * 0.30
    c = a * 0.47  # arches: half width and centre
    for x0, x1 in ((-a, -c - q), (-c + q, c - q), (c + q, a)):
        mk.box(x0, x1, y0, y1, 0.5, z1, m)
    seg = 10 if mk.lod == 0 else 5
    for cx in (-c, c):
        t = z1 - q - 0.25
        pts = [(cx + q * math.cos(math.pi * j / seg), t + q * math.sin(math.pi * j / seg)) for j in range(seg + 1)]
        for (xa, za), (xb, zb) in zip(pts, pts[1:]):
            mk.prism([(xa, za), (xb, zb), (xb, z1), (xa, z1)], y0, y1, m)
        if mk.lod < 2:
            sub = type(mk)(mk.lod)
            bell(sub, M, q * 0.72)
            mk.merge(sub, (cx, (y0 + y1) / 2, t - q * 1.0))
    mk.box(-a - 0.12, a + 0.12, y0 - 0.12, y1 + 0.12, z1, z1 + 0.20, s, 0.02)
    b = a * 0.52
    z2 = h * 0.86
    for x0, x1 in ((-b, -q), (q, b)):
        mk.box(x0, x1, y0, y1, z1 + 0.2, z2, m)
    t = z2 - q - 0.15
    pts = [(q * math.cos(math.pi * j / seg), t + q * math.sin(math.pi * j / seg)) for j in range(seg + 1)]
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        mk.prism([(xa, za), (xb, zb), (xb, z2), (xa, z2)], y0, y1, m)
    if mk.lod < 2:
        sub = type(mk)(mk.lod)
        bell(sub, M, q * 0.6)
        mk.merge(sub, (0, (y0 + y1) / 2, t - q * 0.85))
        for x in (-a + 0.2, a - 0.2):
            mk.lathe(
                [(0.16, 0), (0.10, 0.10), (0.20, 0.35), (0.14, 0.55), (0.02, 0.75)], x, (y0 + y1) / 2, s, 12, z=z1 + 0.2
            )
    mk.prism([(-b - 0.15, z2), (b + 0.15, z2), (0, h)], y0 - 0.08, y1 + 0.08, s)
    cross(mk, M, h - 0.15, 0.62, 0, (y0 + y1) / 2)


# ======================================================================== public buildings
@kit
def fronton(mk: Mesh, M: dict, w: float = 7.0, h: float = 1.9, st: float = 0) -> None:
    """pediment over the cornice in the middle of a facade. st: 0 coat of arms, 1 clock"""
    a = w / 2
    m = M['cornice']
    s = M['stone']
    mk.box(-a, a, -0.55, 0.02, 0, 0.55, m)
    mk.box(-a - 0.12, a + 0.12, -0.6, 0.22, 0.55, 0.70, m, 0.02)
    mk.prism([(-a, 0.70), (a, 0.70), (0, 0.70 + h)], -0.5, 0.0, m)
    for q in (-1, 1):
        mk.prism([(q * (a + 0.22), 0.70), (0, 0.70 + h), (0, 0.95 + h), (q * (a + 0.22), 0.93)], -0.56, 0.24, m)
    if mk.lod == 2:
        return
    c = 0.70 + h * 0.40
    r = h * 0.27
    if st:
        import world_kits

        sub = type(mk)(mk.lod)
        world_kits.clock(sub, M, r)
        mk.merge(sub, (0, 0, c))
    else:
        mk.prism(
            [(-r * 0.75, c + r), (r * 0.75, c + r), (r * 0.75, c - r * 0.2), (0, c - r), (-r * 0.75, c - r * 0.2)],
            0,
            0.10,
            s,
        )
        mk.box(-0.03, 0.03, 0.10, 0.13, c - r * 0.7, c + r * 0.9, s)
        mk.box(-r * 0.65, r * 0.65, 0.10, 0.13, c + r * 0.2, c + r * 0.3, s)
        for k in range(5):
            mk.lathe([(0.05, 0), (0.03, 0.16), (0.055, 0.2), (0.01, 0.27)], (k - 2) * r * 0.34, 0.05, s, 8, z=c + r)


@kit
def giant_order(mk: Mesh, M: dict, h: float = 8.0, r: float = 0.30, mat: str = 'stone') -> None:
    """engaged column with its pedestal, over several storeys"""
    m = M[mat]
    mk.box(-r * 1.7, r * 1.7, -0.05, r * 1.75, 0, 0.5, m, 0.02)
    column(mk, M, 0, r * 0.30, r, 0.5, h, m)


@kit
def entablature(mk: Mesh, M: dict, w: float = 6.0) -> None:
    m = M['stone']
    for y, z0, z1 in ((0.50, 0, 0.28), (0.44, 0.28, 0.62), (0.62, 0.62, 0.74), (0.80, 0.74, 0.92)):
        mk.box(-w / 2 - (y - 0.5), w / 2 + (y - 0.5), -0.05, y, z0, z1, m, 0.012)


@kit
def hall_window(mk: Mesh, M: dict, w: float = 3.0, h: float = 5.0, z: float = 0.9, rec: float = 0.28) -> None:
    """big arched window of a market hall or station, small iron panes"""
    y = -rec + 0.05 if mk.lod < 2 else 0.012
    o = outline(w, h, z, 'round', seg=20 if mk.lod == 0 else 8)
    mk.add(P3(o, y), [tuple(reversed(range(len(o))))], M['glass'], closed=False)
    if mk.lod == 2:
        return
    m = M['frame'][2]
    sp = z + h - w / 2
    a = w / 2
    n = max(3, round(w / 0.55))
    for i in range(1, n):
        x = -a + w * i / n
        top = sp + math.sqrt(max(a * a - x * x, 0)) - 0.02
        t = 0.045 if i % 2 == 0 else 0.025
        mk.box(x - t / 2, x + t / 2, y, y + 0.05, z, top, m)
    k = max(2, round((sp - z) / 0.62))
    for i in range(k + 1):
        zz = z + (sp - z) * i / k
        mk.box(-a, a, y, y + (0.08 if i in (0, k) else 0.045), zz - 0.02, zz + 0.02 + (0.05 if i == k else 0), m)
    for q in (0.55, 1.0):
        mk.tube(
            [
                (a * q * math.cos(j * math.pi / 14), y + 0.03, sp + a * q * math.sin(j * math.pi / 14))
                for j in range(15)
            ],
            0.03,
            m,
            5,
        )


@kit
def monitor(mk: Mesh, M: dict, L: float = 12.0, w: float = 3.2, h: float = 1.7, deep: float = 1.6) -> None:
    """glazed lantern along the ridge of a hall"""
    a, b = L / 2, w / 2
    f, t = M['frame'][2], M['tile'][2]
    mk.box(-a, a, -b, b, -deep, 0.25, M['cornice'])
    mk.box(-a + 0.05, a - 0.05, -b + 0.05, b - 0.05, 0.25, h, M['glass'])
    n = max(2, round(L / 1.1))
    if mk.lod < 2:
        for y in (-b, b):
            for i in range(n + 1):
                x = -a + L * i / n
                mk.box(x - 0.04, x + 0.04, y - 0.05, y + 0.05, 0.25, h, f)
            mk.box(-a, a, y - 0.05, y + 0.05, h * 0.6, h * 0.6 + 0.05, f)
        for x in (-a, a):
            for i in range(4):
                y = -b + w * i / 3
                mk.box(x - 0.05, x + 0.05, y - 0.04, y + 0.04, 0.25, h, f)
    mk.box(-a - 0.1, a + 0.1, -b - 0.1, b + 0.1, h, h + 0.14, f)
    mk.prism([(-b - 0.3, h + 0.14), (b + 0.3, h + 0.14), (0, h + 0.14 + b * 0.55)], -a - 0.3, a + 0.3, t, 'yz')


@kit
def lettering(mk: Mesh, M: dict, text: str = '', w: float = 8.0, h: float = 0.42) -> None:
    """name of a building in metal letters on its frieze"""
    if mk.lod < 2:
        mk.text(text, h * 1.35, M['letters'], y=0.02, depth=0.04, maxw=w)
