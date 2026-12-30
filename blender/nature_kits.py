"""Shrubs, hedges, crops, tree pits (the trees themselves: tree_kits.py): leaves as textured cards whose normals point out of the crown, so that the
light falls on the whole crown and not on every card. Origin on the ground."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def cell(rnd: random.Random) -> tuple[float, ...]:
    c = rnd.randrange(4)
    return (c % 2) * 0.5 + 0.005, (c // 2) * 0.5 + 0.005, (c % 2) * 0.5 + 0.495, (c // 2) * 0.5 + 0.495


def leaf(
    mk: Any,
    p: tuple[float, ...],
    s: float,
    m: Any,
    rnd: random.Random,
    centre: tuple[float, ...],
    up: float = 0.35,
    uv: Any = None,
    flat: bool = False,
) -> None:
    """one square card at p, turned at random; centre: middle of the crown (for the normals)"""
    a, b = rnd.uniform(0, math.tau), rnd.uniform(-1.1, 1.1) if not flat else rnd.uniform(1.1, 1.5)
    x = (math.cos(a) * s / 2, math.sin(a) * s / 2, 0)
    y = (-math.sin(a) * math.sin(b) * s / 2, math.cos(a) * math.sin(b) * s / 2, math.cos(b) * s / 2)
    P = [tuple(p[i] + j * x[i] + k * y[i] for i in range(3)) for j, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if min(q[2] for q in P) < 0.01:
        d = 0.01 - min(q[2] for q in P)
        P = [(q[0], q[1], q[2] + d) for q in P]
    u = uv or cell(rnd)
    g = (x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0])
    if (
        g[0] * (p[0] - centre[0]) + g[1] * (p[1] - centre[1]) + g[2] * (p[2] - centre[2] + up * s) < 0
    ):  # its front looks out of the crown
        P = [P[1], P[0], P[3], P[2]]
        u = (u[2], u[1], u[0], u[3])
    N = []
    for q in P:
        n = (q[0] - centre[0], q[1] - centre[1], (q[2] - centre[2]) + up * s)
        l = math.sqrt(sum(v * v for v in n)) or 1
        N.append(tuple(v / l for v in n))
    mk.card(*P, m, u, n=N)


def puff(
    mk: Mesh,
    m: bpy.types.Material,
    c: tuple[float, ...],
    r: tuple[float, ...],
    n: int,
    s: float,
    rnd: random.Random,
    centre: tuple[float, float, float],
    shell: float = 0.55,
) -> None:
    """leaf cards in the outer part of an ellipsoid. r: radii"""
    for _ in range(n):
        z = rnd.uniform(-0.85, 1)
        t = rnd.uniform(0, math.tau)
        q = math.sqrt(1 - z * z)
        k = shell + (1 - shell) * rnd.random() ** 0.5
        leaf(
            mk,
            (c[0] + r[0] * q * math.cos(t) * k, c[1] + r[1] * q * math.sin(t) * k, c[2] + r[2] * z * k),
            s * rnd.uniform(0.75, 1.2),
            m,
            rnd,
            centre,
        )


def tuft(mk: Mesh, M: dict, x: float, y: float, z: float, s: float, rnd: random.Random, sp: str = 'hedge') -> None:
    for _ in range({0: 9, 1: 5, 2: 2}[mk.lod]):
        a = rnd.uniform(0, 6.28)
        leaf(
            mk,
            (x + 0.14 * s * math.cos(a), y + 0.14 * s * math.sin(a), z + s * rnd.uniform(0.3, 0.55)),
            s * rnd.uniform(0.6, 0.85),
            M['leaf'][sp],
            rnd,
            (x, y, z),
        )


@kit
def tree_pit(mk: Mesh, M: dict) -> None:
    """alcorque: a square of soil in the pavement with a granite edge and an iron grate round the stem"""
    mk.box(-0.62, 0.62, -0.62, 0.62, -0.06, 0.012, M['dirt'])
    for x0, x1, y0, y1 in (
        (-0.70, 0.70, -0.70, -0.62),
        (-0.70, 0.70, 0.62, 0.70),
        (-0.70, -0.62, -0.62, 0.62),
        (0.62, 0.70, -0.62, 0.62),
    ):
        mk.box(x0, x1, y0, y1, -0.08, 0.022, M['road_curb'], 0.008)
    if mk.lod == 0:  # bars from the frame to a ring that leaves the stem its room
        for sx in (-1, 1):
            for k in range(13):
                y = -0.56 + k * 0.0933
                e = 0.34 if abs(y) >= 0.34 else math.sqrt(max(0, 0.34**2 - y * y))
                a = 0 if abs(y) >= 0.34 else e
                mk.box(sx * a, sx * 0.61, y - 0.016, y + 0.016, 0.012, 0.026, M['iron_grate'])
        for x in (-0.46, 0.46):
            mk.box(x - 0.016, x + 0.016, -0.60, 0.60, 0.010, 0.024, M['iron_grate'])
        mk.sweep(
            [(0.335 * math.cos(t), 0.335 * math.sin(t), 0.012) for t in (q * math.tau / 24 for q in range(24))],
            [(0, 0), (0.03, 0), (0.03, 0.016), (0, 0.016)],
            M['iron_grate'],
            normal=(0, 0, 1),
            ccw=True,
            closed=True,
        )


@kit
def shrub(mk: Mesh, M: dict, seed: int = 0, flower: bool = False) -> None:
    """a round garden bush: a dark inside, a dense coat of small leaves, some shoots that stand out"""
    rnd = random.Random(seed + 7)
    near = mk.lod == 0
    n, s = ((230, 0.27), (92, 0.44), (26, 0.74))[mk.lod]
    sp = ['hedge', 'birch', 'hedge', 'olive'][seed % 4]
    r = (rnd.uniform(0.5, 0.7), rnd.uniform(0.5, 0.65), rnd.uniform(0.42, 0.6))
    z = r[2] * 0.92
    k, g = ((5, 12), (3, 7), (2, 5))[mk.lod]
    e = 0.66
    mk.skin(
        [
            [
                (e * r[0] * q * math.cos(a), e * r[1] * q * math.sin(a), max(0, z + e * r[2] * h))
                for a in (i * math.tau / g for i in range(g))
            ]
            for q, h in (
                (math.sin(t) + 0.02, -math.cos(t)) for t in (math.pi * (0.15 + 0.8 * j / k) for j in range(k + 1))
            )
        ],
        M['hedge_core'],
        crease=2.0,
    )
    puff(mk, M['leaf'][sp], (0, 0, z), (r[0], r[1], r[2] * 1.05), n, s, rnd, (0, 0, 0.1), 0.74)
    if near:
        puff(
            mk,
            M['leaf'][sp],
            (0, 0, z + 0.06),
            (r[0] * 1.1, r[1] * 1.1, r[2] * 1.15),
            26,
            s * 0.8,
            rnd,
            (0, 0, 0.1),
            0.95,
        )
    if flower and mk.lod < 2:
        m = M['petal'][seed % 5]
        for _ in range(64 if near else 18):
            q = rnd.uniform(0.05, 1)
            t = rnd.uniform(0, 6.28)
            w = math.sqrt(1 - q * q)
            p = (r[0] * w * math.cos(t) * 1.06, r[1] * w * math.sin(t) * 1.06, z + r[2] * q * 1.08)
            mk.lathe([(0.012, -0.02), (0.046, 0.0), (0.040, 0.016), (0.012, 0.026)], p[0], p[1], m, 6, z=p[2])


@kit
def hedge(mk: Mesh, M: dict, L: float = 1.5, h: float = 1.15) -> None:
    """clipped hedge, one module: two layers of leaves, the inner one darker, no bare block to be seen"""
    rnd = random.Random(5)
    w = 0.30
    q = 0.10 if mk.lod < 2 else 0.04
    mk.box(-L / 2, L / 2, -w + q, w - q, 0, h - q - 0.02, M['hedge_core'])
    n, s = ((620, 0.20), (150, 0.38), (30, 0.80))[mk.lod]
    A = 2 * L * h + 2 * w * L + 2 * (2 * w * h)
    for _i in range(n):
        f = rnd.random() * A
        e = rnd.uniform(-0.055, 0.02)
        if f < 2 * L * h:
            x = rnd.uniform(-L / 2, L / 2)
            y = rnd.choice([-1, 1])
            p = (x, y * (w + e), rnd.uniform(0.06, h))
            c = (x, 0, p[2] - 0.12)
        elif f < 2 * L * h + 2 * w * L:
            x, y = rnd.uniform(-L / 2, L / 2), rnd.uniform(-w, w)
            p = (x, y, h + e)
            c = (x, y, h * 0.4)
        else:
            x = rnd.choice([-1, 1])
            y = rnd.uniform(-w, w)
            p = (x * (L / 2 + e * 0.5), y, rnd.uniform(0.06, h))
            c = (0, y, p[2] - 0.12)
        leaf(mk, p, s * rnd.uniform(0.8, 1.2), M['leaf']['hedge'], rnd, c, 0.12)


@kit
def flower_bed(mk, M, seed=0):
    """cottage border, 1.3 m long and .7 deep: cushions of leaves close together, flowers of five petals on them, taller ones at the back"""
    rnd = random.Random(seed + 30)
    near = mk.lod == 0
    mk.pad(-0.66, 0.66, -0.35, 0.31, -0.1, 0.035, 0.10, M['soil'], 0.02)
    C = [
        (-0.50 + i * 0.25, y + rnd.uniform(-0.02, 0.02), h)
        for y, h in ((-0.19, 0.46), (0.02, 0.30), (0.19, 0.18))
        for i in range(5)
    ]
    for i, (x, y, h) in enumerate(C):
        r = rnd.uniform(0.13, 0.16)
        h *= rnd.uniform(0.85, 1.15)
        C[i] = (x, y, h, r)
        puff(
            mk,
            M['leaf'][('hedge', 'birch', 'fruit', 'hedge')[(i * 7 + seed) % 4]],
            (x, y, 0.04 + h * 0.5),
            (r, r, h * 0.52),
            (20 if h > 0.3 else 14, 5, 2)[mk.lod],
            (0.15, 0.25, 0.36)[mk.lod],
            rnd,
            (x, y, 0),
            0.55,
        )
    if mk.lod == 2:
        return
    for i in range(78 if near else 26):
        x, y, h, w = C[i % 15]
        q, a = w * math.sqrt(rnd.random()), rnd.uniform(0, math.tau)
        x += q * math.cos(a)
        y += q * math.sin(a)
        z = 0.05 + h * (1.02 - 0.55 * (q / w) ** 2) + rnd.uniform(0, 0.05)
        m = M['petal'][(seed + i % 15 * 3) % 5]
        r = rnd.uniform(0.036, 0.056)
        if not near:
            mk.lathe([(0.006, -0.015), (r * 1.3, 0.004), (0.006, 0.01)], x, y, m, 5, z=z)
            continue
        mk.tube([(x * 0.97, y * 0.97, z - 0.09), (x, y, z)], 0.003, M['stem'], 3)
        a0, t = rnd.uniform(0, 6.28), rnd.uniform(-0.4, 0.4)
        vs, fs = [(x, y, z)], []
        for k in range(5):  # petals: open to the sky, a little bowed
            a = a0 + k * math.tau / 5
            for d, u in ((-0.42, 0.72), (0, 1.05), (0.42, 0.72)):
                vs.append(
                    (
                        x + r * u * math.cos(a + d),
                        y + r * u * math.sin(a + d),
                        z + r * (0.32 if d else 0.22) + t * r * math.cos(a),
                    )
                )
            fs.append((0, 1 + k * 3, 2 + k * 3, 3 + k * 3))
        mk.add(vs, fs, m, closed=False, smooth=True)
        mk.lathe(
            [(0.001, 0.001), (r * 0.26, 0.003), (0.001, r * 0.22)],
            x,
            y,
            M['petal'][3 if m is not M['petal'][3] else 0],
            6,
            z=z,
        )


@kit
def crop_row(mk: Mesh, M: dict, seed: int = 0) -> None:
    """1.2 m of vegetables"""
    rnd = random.Random(seed)
    for i in range(4):
        x = -0.45 + i * 0.3
        if seed % 3 == 1:
            mk.tube([(x, 0, 0), (x, 0, 1.3)], 0.012, M['fence_wood'][0], 4)
            tuft(mk, M, x, 0, 0.25, 0.55, rnd, 'birch')
            tuft(mk, M, x, 0, 0.65, 0.45, rnd, 'birch')
        else:
            tuft(mk, M, x, 0, 0, 0.42, rnd, 'hedge' if seed % 3 else 'fruit')


@kit
def pot_plant(mk: Mesh, M: dict, v: int = 0) -> None:
    """a plant in a pot for balconies and roofs, about .4 m wide and .8 m tall: a few hundred triangles instead of a scan's 20,000"""
    rnd = random.Random(v + 50)
    r = (0.17, 0.15, 0.19, 0.14)[v % 4]
    h = (0.30, 0.26, 0.34, 0.30)[v % 4]
    g = 14 if mk.lod == 0 else 6
    pot = (M['clay'], M['clay'], M['concrete'], M['sign'][2])[(v // 2) % 4]
    if mk.lod == 2:
        mk.box(-r, r, -r, r, 0, h, pot)
        puff(mk, M['leaf']['hedge'], (0, 0, h + 0.2), (0.2, 0.2, 0.2), 3, 0.5, rnd, (0, 0, h), 0.2)
        return
    mk.lathe(
        [(r * 0.66, 0), (r * 0.92, h * 0.80), (r * 1.06, h * 0.80), (r * 1.08, h), (r * 0.94, h), (r * 0.92, h * 0.90)],
        0,
        0,
        pot,
        g,
    )
    mk.lathe([(r * 0.925, h * 0.88), (r * 0.925, h * 0.904), (0.01, h * 0.915)], 0, 0, M['soil'], g)
    near = mk.lod == 0
    c = (0, 0, h)
    if v % 4 == 0:  # geranium: a dome of leaves with umbels
        for i in range(26 if near else 9):
            a = i * 2.4
            q = 0.19 * math.sqrt((i + 0.5) / (26 if near else 9))
            leaf(
                mk,
                (q * math.cos(a), q * math.sin(a), h + 0.17 - q * 0.5),
                0.24 if near else 0.38,
                M['geranium'],
                rnd,
                c,
            )
    elif v % 4 == 1:  # clipped bush
        puff(
            mk,
            M['leaf']['hedge'],
            (0, 0, h + 0.23),
            (0.22, 0.22, 0.25),
            76 if near else 14,
            0.19 if near else 0.34,
            rnd,
            c,
            0.4,
        )
    elif v % 4 == 2:  # young olive or lemon tree
        mk.tube([(0, 0, h * 0.8), (0.02, 0.01, h + 0.3), (0, 0, h + 0.55)], 0.014, M['bark_world']['oak'], 6)
        puff(
            mk,
            M['leaf']['olive' if v < 4 else 'fruit'],
            (0, 0, h + 0.66),
            (0.27, 0.27, 0.26),
            52 if near else 15,
            0.24 if near else 0.42,
            rnd,
            (0, 0, h + 0.4),
            0.35,
        )
        if v >= 4 and near:
            for i in range(5):
                a = i * 1.9
                mk.lathe(
                    [(0.008, -0.03), (0.03, -0.01), (0.03, 0.012), (0.008, 0.03)],
                    0.22 * math.cos(a),
                    0.22 * math.sin(a),
                    M['petal'][3],
                    7,
                    z=h + 0.52 + 0.05 * (i % 3),
                )
    else:  # sword leaves
        n = 20 if near else 8
        for i in range(n):
            a = i * 2.39996
            e = 0.45 + 0.95 * (i / n)
            L = rnd.uniform(0.42, 0.62)
            w = 0.020 if near else 0.035
            cs, sn = math.cos(a), math.sin(a)
            P = []
            for t in (0, 0.5, 1):
                q = e - t * 0.55
                P.append((L * t * math.cos(q) + 0.015, h * 0.9 + L * t * math.sin(q)))
            row = [
                (cs * d - sn * o * w * k, sn * d + cs * o * w * k, z)
                for (d, z), k in zip(P, (0.8, 1, 0.05))
                for o in (-1, 1)
            ]
            N = [(-cs * 0.5, -sn * 0.5, 0.7)] * 6
            mk.add(row, [(0, 1, 3, 2), (2, 3, 5, 4)], M['stem'], closed=False, normals=N, smooth=True)
            mk.add(
                row,
                [(2, 3, 1, 0), (4, 5, 3, 2)],
                M['stem'],
                closed=False,
                normals=[(cs * 0.5, sn * 0.5, 0.7)] * 6,
                smooth=True,
            )
