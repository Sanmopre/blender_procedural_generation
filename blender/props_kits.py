"""The street furniture that scripts/furniture.py plans: benches, bins, bollards, fountains, waste containers, bicycle racks, traffic
signs, parking meters, planters. Each in up to 3 levels of detail (LOD0 close, LOD1 mid, LOD2 far), instanced by blender/props_tree.py.

Origin at ground level, +Z up, +X along the curb (direction of the curb line), +Y towards the road. They must stay inside
collisions.PROP_BOX.
"""

from __future__ import annotations


import math
import bpy
import materials
from meshkit import Mesh, rounded


def arc(cx: float, cy: float, r: float, a0: float, a1: float, n: int) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)
    ]


def bollard(mk: Mesh, M: dict, v: int = 0) -> None:
    """cast-iron Madrid bollard: foot, tapered shaft with rings, domed head"""
    mk.lathe(
        [
            (0.088, -0.05),
            (0.088, 0.035),
            (0.080, 0.055),
            (0.078, 0.10),
            (0.070, 0.12),
            (0.060, 0.60),
            (0.059, 0.625),
            (0.070, 0.635),
            (0.072, 0.650),
            (0.070, 0.665),
            (0.060, 0.675),
            (0.058, 0.72),
            (0.071, 0.735),
            (0.074, 0.75),
            (0.071, 0.765),
            (0.066, 0.775),
            (0.063, 0.795),
            (0.052, 0.818),
            (0.032, 0.834),
            (0.004, 0.840),
        ],
        0,
        0,
        M['bollard'],
        20,
    )


def bench(mk: Mesh, M: dict, v: int = 0) -> None:
    """wooden slats on two cast-iron frames that curl up at the arms; the sitter faces -Y (away from the road)"""
    w, ir = M['bench_wood'], M['bollard']
    near = mk.lod == 0
    seat = [(-0.225, 0.425), (-0.13, 0.440), (-0.035, 0.437), (0.06, 0.430), (0.155, 0.427)]
    back = [(0.225, 0.505), (0.258, 0.615), (0.288, 0.725), (0.315, 0.835)]  # middle of every slat (y, z)
    slats = [(y, z, a) for (y, z), a in zip(seat, (0.28, 0.06, -0.05, -0.04, 0.03))] + [(y, z, 1.31) for y, z in back]

    def board(y, z, a, b, t=0.032):
        """one board of the bench, turned by a"""
        c, s = math.cos(a), math.sin(a)
        e = 0.007 if near else 0
        P = (
            [
                (u, q)
                for u, q in (
                    (-b + e, -t / 2),
                    (b - e, -t / 2),
                    (b, -t / 2 + e),
                    (b, t / 2 - e),
                    (b - e, t / 2),
                    (-b + e, t / 2),
                    (-b, t / 2 - e),
                    (-b, -t / 2 + e),
                )
            ]
            if near
            else [(-b, -t / 2), (b, -t / 2), (b, t / 2), (-b, t / 2)]
        )
        mk.prism([(y + u * c - q * s, z + u * s + q * c) for u, q in P], -0.90, 0.90, w, 'yz')

    mk.turned = True
    [board(y, z, a, 0.042) for y, z, a in slats]
    mk.turned = False
    bar = [(-0.007, -0.020), (0.007, -0.020), (0.007, 0.020), (-0.007, 0.020)]
    if mk.lod == 0:
        bar = [
            (-0.006, -0.022),
            (0.006, -0.022),
            (0.010, -0.014),
            (0.010, 0.014),
            (0.006, 0.022),
            (-0.006, 0.022),
            (-0.010, 0.014),
            (-0.010, -0.014),
        ]
    legs = [
        [
            (-0.27, 0.0),
            (-0.255, 0.06),
            (-0.215, 0.20),
            (-0.225, 0.33),
            (-0.25, 0.405),
            (-0.13, 0.418),
            (0.06, 0.408),
            (0.17, 0.405),
            (0.215, 0.46),
            (0.245, 0.56),
            (0.30, 0.74),
            (0.335, 0.875),
        ],  # front foot, under the seat, up the back
        [(0.32, 0), (0.30, 0.07), (0.235, 0.22), (0.19, 0.33), (0.17, 0.405)],
        [(-0.225, 0.33)]
        + [
            (-0.245, 0.45),
            (-0.262, 0.55),
            (-0.25, 0.625),
            (-0.20, 0.655),
            (-0.08, 0.655),
            (0.06, 0.645),
            (0.18, 0.640),
            (0.268, 0.640),
        ],
    ]
    for x in (-0.70, 0, 0.70) if near else (-0.70, 0.70):
        for _i, p in enumerate(legs if x else legs[:2]):
            mk.sweep(
                [(x, y, z) for y, z in (p if near else p[::2] + [p[-1]] if len(p) % 2 == 0 else p[::2])],
                bar,
                ir,
                normal=(1, 0, 0),
            )
        if near:
            mk.tube(
                [
                    (x, -0.09 + 0.055 * math.cos(q), 0.335 + 0.055 * math.sin(q))
                    for q in (j * math.tau / 14 for j in range(14))
                ],
                0.010,
                ir,
                6,
                closed=True,
            )
            mk.box(x - 0.02, x + 0.02, -0.31, -0.23, 0, 0.018, ir, 0.005)
            mk.box(x - 0.02, x + 0.02, 0.28, 0.36, 0, 0.018, ir, 0.005)
            mk.sweep(
                [(x, -0.215, 0.20), (x, -0.05, 0.27), (x, 0.10, 0.275), (x, 0.235, 0.22)], bar, ir, normal=(1, 0, 0)
            )
            for y, z, a in slats:
                s, c = math.sin(a), math.cos(a)
                mk.tube(
                    [(x, y - s * 0.0155, z + c * 0.0155), (x, y - s * 0.0195, z + c * 0.0195)], 0.008, M['steel'], 6
                )


def bin_(mk: Mesh, M: dict, v: int = 0) -> None:
    """papelera: a round bin with vertical ribs, a hood and an ash tray, hanging from a post"""
    m, d = M['bin'], M['bollard']
    y = 0.15
    mk.lathe(
        [(0.055, -0.02), (0.055, 0.012), (0.030, 0.025), (0.028, 1.09), (0.020, 1.11), (0.003, 1.115)], 0, -0.055, d, 14
    )
    mk.lathe(
        [
            (0.120, 0.375),
            (0.150, 0.385),
            (0.160, 0.40),
            (0.172, 0.80),
            (0.180, 0.806),
            (0.180, 0.826),
            (0.172, 0.832),
            (0.160, 0.832),
            (0.158, 0.66),
            (0.004, 0.655),
        ],
        0,
        y,
        m,
        28,
    )
    if mk.lod == 0:
        for i in range(20):
            a = i * math.tau / 20
            c, s = math.cos(a), math.sin(a)
            mk.tube([(0.163 * c, y + 0.163 * s, 0.43), (0.1725 * c, y + 0.1725 * s, 0.775)], 0.0055, m, 5)
        for z in (0.50, 0.74):
            mk.box(-0.035, 0.035, -0.052, y - 0.15, z, z + 0.03, d, 0.004)
    for x in (-0.155, 0.155):
        mk.box(x - 0.008, x + 0.008, y - 0.035, y + 0.035, 0.80, 0.955, m, 0.003)
    n = (24, 10, 6)[mk.lod]  # the hood

    def ring(q, z):
        return [(q * math.cos(i * math.tau / n), y + q * math.sin(i * math.tau / n), z) for i in range(n)]

    mk.skin([ring(0.182, 0.945), ring(0.184, 0.960), ring(0.165, 0.992), ring(0.115, 1.018), ring(0.055, 1.028)], m)
    if mk.lod == 0:
        mk.lathe(
            [(0.05, 0), (0.052, 0.018), (0.044, 0.018), (0.042, 0.006), (0.002, 0.005)], 0, y, M['steel'], 16, z=1.026
        )
        mk.pad(-0.055, 0.055, y + 0.168, y + 0.1765, 0.55, 0.66, 0.012, M['frame'][0])


def fountain(mk: Mesh, M: dict, v: int = 0) -> None:
    """fuente de agua: fluted cast-iron column with a grated basin and a brass push tap towards the road"""
    m = M['fountain']
    n = 16
    mk.lathe([(0.21, -0.05), (0.21, 0.03), (0.195, 0.05), (0.17, 0.06), (0.165, 0.11), (0.145, 0.13)], 0, 0, m, 28)
    if mk.lod == 0:  # the shaft with its flutes

        def ring(q, z):
            return [
                (
                    (q - (0.010 if k % 2 else 0)) * math.cos(k * math.pi / n),
                    (q - (0.010 if k % 2 else 0)) * math.sin(k * math.pi / n),
                    z,
                )
                for k in range(2 * n)
            ]

        mk.skin([ring(0.128, 0.12), ring(0.122, 0.16), ring(0.105, 0.80), ring(0.108, 0.82)], m, crease=0.5)
    else:
        mk.lathe([(0.128, 0.12), (0.105, 0.82)], 0, 0, m, 14)
    mk.lathe(
        [
            (0.108, 0.81),
            (0.135, 0.825),
            (0.142, 0.845),
            (0.135, 0.865),
            (0.118, 0.875),
            (0.118, 0.95),
            (0.140, 0.965),
            (0.145, 0.98),
            (0.125, 1.0),
            (0.105, 1.03),
            (0.060, 1.075),
            (0.030, 1.09),
            (0.036, 1.11),
            (0.030, 1.135),
            (0.006, 1.145),
        ],
        0,
        0,
        m,
        28,
    )
    mk.lathe(
        [
            (0.05, 0.36),
            (0.10, 0.42),
            (0.165, 0.475),
            (0.172, 0.50),
            (0.165, 0.51),
            (0.150, 0.505),
            (0.145, 0.485),
            (0.02, 0.47),
        ],
        0,
        0.20,
        m,
        24,
    )  # basin
    if mk.lod == 0:
        for i in range(7):
            x = -0.12 + i * 0.04
            q = math.sqrt(0.147**2 - x * x)
            mk.box(x - 0.006, x + 0.006, 0.20 - q, 0.20 + q, 0.488, 0.498, M['bollard'])
    if mk.lod < 2:
        mk.tube([(0, 0.09, 0.905), (0, 0.165, 0.905), (0, 0.19, 0.893), (0, 0.198, 0.865)], 0.013, M['brass'], 8)
        mk.lathe(
            [(0.024, 0.112), (0.024, 0.122), (0.012, 0.126), (0.012, 0.15), (0.016, 0.152), (0.014, 0.158)],
            0,
            0,
            M['brass'],
            12,
            z=0.935,
            axis='y',
        )


def container(mk, M, v=0):
    """v: 0 glass igloo (green), 1 paper igloo (blue), 2 packaging (yellow lid), 3 organic (brown lid), 4 rest (grey-green lid). Long side along X"""
    near = mk.lod == 0
    if v <= 1:  # a bell with round corners, in two halves bolted together
        m = M['igloo'][v]
        n = (7, 3, 2)[mk.lod]

        def R(q, z, r=0.3):
            return rounded(0.75 * q, 0.68 * q, r * q, z, n)

        mk.skin([R(0.93, 0.0), R(0.93, 0.10)], M['cont_base'])
        prof = [
            (1.0, 0.10),
            (1.0, 0.16),
            (0.985, 0.60),
            (0.965, 1.02),
            (0.94, 1.12),
            (0.88, 1.24),
            (0.76, 1.36),
            (0.58, 1.45),
            (0.36, 1.505),
            (0.20, 1.52),
        ]
        mk.skin([R(q, z, 0.30 + 0.3 * max(0, z - 1.0)) for q, z in (prof if mk.lod < 2 else prof[::3])], m, crease=1.2)
        if mk.lod == 2:
            return

        def s(z):
            return next(
                a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) for a, b in zip(prof, prof[1:]) if a[1] <= z <= b[1]
            )

        for sx in (-1, 1):  # openings under a small roof, on both sides
            x = sx * 0.75 * s(1.02)
            r = 0.105 if v == 0 else 0.0
            if v == 0:
                mk.tube(
                    [
                        (x + sx * 0.012, r * math.cos(a), 1.06 + r * math.sin(a))
                        for a in (k * math.tau / 16 for k in range(16))
                    ],
                    0.020,
                    M['rubber'],
                    6,
                    closed=True,
                )
                mk.prism(
                    [(r * math.cos(k * math.tau / 16), 1.06 + r * math.sin(k * math.tau / 16)) for k in range(16)],
                    x - sx * 0.02,
                    x + sx * 0.008,
                    M['cont_hole'],
                    'yz',
                )
            else:
                mk.box(x - sx * 0.02, x + sx * 0.008, -0.24, 0.24, 1.00, 1.09, M['cont_hole'])
                mk.prism(
                    [(x - sx * 0.06, 1.10), (x + sx * 0.075, 1.085), (x + sx * 0.075, 1.10), (x - sx * 0.06, 1.15)],
                    -0.29,
                    0.29,
                    m,
                    'xz',
                )
        if near:
            for y in (-1, 1):
                for x in (-0.36, 0.36):  # ribs that keep the walls straight
                    mk.prism(
                        [(y * 0.68 * s(z) * 0.995, z) for z in (0.18, 0.6, 0.98)]
                        + [(y * (0.68 * s(z) + 0.014), z) for z in (0.96, 0.6, 0.20)],
                        x - 0.022,
                        x + 0.022,
                        m,
                        'yz',
                    )
                mk.card(
                    *[
                        (a * -y, y * (0.68 * s(z) + 0.003), z)
                        for a, z in ((-0.24, 0.42), (0.24, 0.42), (0.24, 0.80), (-0.24, 0.80))
                    ],
                    M['frame'][0],
                )
                t = Mesh(0)
                t.text('VIDRIO' if v == 0 else 'PAPEL', 0.125, m, 0, 0, 0, 0.004, 0.42)
                mk.merge(t, (0, y * (0.68 * s(0.61) + 0.005), 0.61), 0 if y > 0 else math.pi)
            mk.tube([(0.755 * s(z), 0, z) for z in (0.12, 0.5, 0.80)], 0.010, m, 5)
            mk.tube([(-0.755 * s(z), 0, z) for z in (0.12, 0.5, 0.80)], 0.010, m, 5)
        mk.lathe([(0.085, 1.50), (0.085, 1.535), (0.030, 1.55), (0.022, 1.60)], 0, 0, M['steel'], 12)
        mk.tube(
            [(0.055 * math.cos(a), 0, 1.645 + 0.050 * math.sin(a)) for a in (k * math.tau / 12 for k in range(12))],
            0.012,
            M['steel'],
            6,
            closed=True,
        )
        return
    lid, body = M['cont_lid'][v - 2], M['cont_body']
    n = (4, 2, 1)[mk.lod]

    def q(z):
        return (0.585 + 0.075 * (z - 0.20) / 0.92, 0.43 + 0.085 * (z - 0.20) / 0.92)

    def R(z, o=0.0, r=0.07):
        return rounded(q(z)[0] + o, q(z)[1] + o, r, z, n)

    mk.skin(
        [R(0.16, -0.05), R(0.20), R(1.06), R(1.07, 0.035), R(1.12, 0.035)], body, caps='first' if mk.lod < 2 else True
    )
    L = [
        (1.115, 0.045, 0),
        (1.135, 0.050, 0),
        (1.17, 0.045, 0),
        (1.215, -0.02, 0),
        (1.255, -0.14, 0),
        (1.275, -0.28, 0),
    ]  # domed lid
    mk.skin(
        [rounded(q(1.1)[0] + o, q(1.1)[1] + o, 0.08, z, n) for z, o, _ in (L if near else L[::2] + L[-1:])],
        lid,
        crease=1.0,
    )
    if mk.lod == 2:
        return
    for s in (-1, 1):
        mk.tube(
            [(s * q(0.98)[0], 0, 0.98), (s * (q(0.98)[0] + 0.075), 0, 0.98)], 0.025, M['steel'], 10
        )  # pins for the lorry
        mk.box(s * 0.30 - 0.10, s * 0.30 + 0.10, 0.57, 0.60, 1.13, 1.155, lid, 0.006)
        mk.tube([(s * 0.30 - 0.10, 0.60, 1.142), (s * 0.30 + 0.10, 0.60, 1.142)], 0.010, lid, 6)  # grips of the lid
    mk.tube([(-0.60, -0.575, 1.12), (0.60, -0.575, 1.12)], 0.018, body, 8)
    [mk.box(x - 0.03, x + 0.03, -0.60, -0.53, 1.07, 1.145, body, 0.006) for x in (-0.55, -0.18, 0.18, 0.55)]  # hinge
    for x in (-0.47, 0.47):
        for y in (-0.33, 0.33):  # castors
            mk.tube([(x - 0.022, y + 0.03, 0.085), (x + 0.022, y + 0.03, 0.085)], 0.085, M['rubber'], 14)
            mk.tube([(x - 0.026, y + 0.03, 0.085), (x + 0.026, y + 0.03, 0.085)], 0.045, M['steel'], 8)
            if near:
                for u in (-0.032, 0.032):
                    mk.prism(
                        [(y + 0.02, 0.07), (y + 0.05, 0.07), (y + 0.045, 0.17), (y - 0.045, 0.17)],
                        x + u - 0.004,
                        x + u + 0.004,
                        M['steel'],
                        'yz',
                    )
                mk.box(x - 0.055, x + 0.055, y - 0.055, y + 0.055, 0.162, 0.176, M['steel'])
    if near:
        for x in (-0.38, -0.13, 0.13, 0.38):  # ribs pressed into the walls
            for s in (-1, 1):
                mk.prism(
                    [(s * (q(z)[1] - 0.004), z) for z in (0.24, 0.72)]
                    + [(s * (q(z)[1] + 0.014), z) for z in (0.70, 0.26)],
                    x - 0.028,
                    x + 0.028,
                    body,
                    'yz',
                )
        for s in (-1, 1):
            mk.prism(
                [(s * (q(z)[0] - 0.004), z) for z in (0.24, 0.80)] + [(s * (q(z)[0] + 0.014), z) for z in (0.78, 0.26)],
                -0.03,
                0.03,
                body,
                'xz',
            )
        o = 0.003
        mk.card(
            *[(a, q(z)[1] + o, z) for a, z in ((0.22, 0.80), (-0.22, 0.80), (-0.22, 1.0), (0.22, 1.0))],
            M['cont_label'][v - 2],
        )
        for s in (-1, 1):
            mk.card(
                *[
                    (s * 0.52 + a, q(z)[1] + o, z)
                    for a, z in ((0.045, 0.80), (-0.045, 0.80), (-0.045, 1.0), (0.045, 1.0))
                ],
                M['frame'][0],
            )
        mk.tube(
            [(-0.24, 0.44, 0.20), (-0.24, 0.56, 0.13), (0.24, 0.56, 0.13), (0.24, 0.44, 0.20)], 0.011, M['steel'], 6
        )  # pedal


def bike_rack(mk: Mesh, M: dict, v: int = 0) -> None:
    """aparcabicis: four galvanised hoops in a row along X, across the curb"""
    n = (9, 5, 3)[mk.lod]
    for x in (-1.35, -0.45, 0.45, 1.35):
        P = (
            [(x, -0.36, -0.03)]
            + [(x, a, b) for a, b in arc(-0.20, 0.62, 0.16, math.pi, math.pi / 2, n)]
            + [(x, a, b) for a, b in arc(0.20, 0.62, 0.16, math.pi / 2, 0, n)]
            + [(x, 0.36, -0.03)]
        )
        mk.tube(P, 0.024, M['steel'], 12)
        if mk.lod < 2:
            mk.tube([(x, -0.36, 0.40), (x, 0.36, 0.40)], 0.012, M['steel'], 6)
        if mk.lod == 0:
            for y in (-0.36, 0.36):
                mk.lathe([(0.062, 0), (0.062, 0.008), (0.030, 0.010), (0.028, 0.022)], x, y, M['steel'], 14)


def sign(mk: Mesh, M: dict, v: int = 0) -> None:
    """traffic sign on a galvanised pole; the face looks along -X (towards traffic moving in +X).
    v: 0 S-13 paso de peatones (square), 1 R-308 estacionamiento prohibido (round)"""
    S, B = M['steel'], M['sign_back']
    z = 2.45
    x = -0.050
    mk.lathe([(0.032, -0.05), (0.032, 2.84), (0.026, 2.855), (0.003, 2.86)], 0, 0, S, 16)
    if mk.lod == 0:
        mk.lathe([(0.075, 0), (0.075, 0.006), (0.042, 0.010), (0.036, 0.05)], 0, 0, S, 14)
    n = 32 if mk.lod == 0 else 14
    P = (
        [(0.30 * math.cos(k * math.tau / n), z + 0.30 * math.sin(k * math.tau / n)) for k in range(n)]
        if v == 1
        else [(a, z + b) for a, b, _ in rounded(0.30, 0.30, 0.035, 0, 4 if mk.lod == 0 else 1)]
    )
    mk.add(
        [(x, a, b) for a, b in P],
        [tuple(range(len(P)))[::-1]],
        M['sign_face'][v],
        uvs=[(0.5 - a / 0.6, 0.5 + (b - z) / 0.6) for a, b in P],
        closed=False,
    )
    mk.add([(x + 0.003, a, b) for a, b in P], [tuple(range(len(P)))], B, closed=False)
    if mk.lod == 0:  # turned edge, two rails with clamps
        k = len(P)
        Q = [(x + 0.022, a, b) for a, b in P]
        mk.add(
            [(x, a, b) for a, b in P] + Q,
            [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)],
            B,
            closed=False,
            crease=0.6,
        )
        for h in (z - 0.15, z + 0.15):
            w = 0.22 if v else 0.26
            mk.box(x + 0.003, x + 0.018, -w, w, h - 0.018, h + 0.018, S, 0.003)
            mk.tube(
                [(0.037 * math.cos(a), 0.037 * math.sin(a), h) for a in (i * math.tau / 14 for i in range(14))],
                0.007,
                S,
                5,
                closed=True,
            )
            for y in (-0.045, 0.045):
                mk.tube([(x + 0.012, y, h), (0.004, y, h)], 0.006, S, 6)


def meter(mk: Mesh, M: dict, v: int = 0) -> None:
    """parquimetro (SER regulated parking): ticket machine with a sloping panel, a solar roof and its blue P"""
    b, t, S = M['meter'], M['meter_top'], M['steel']
    near = mk.lod == 0
    mk.pad(-0.15, 0.15, -0.13, 0.13, 0, 0.04, 0.03, M['cont_base'], 0.01)
    n = (4, 2, 1)[mk.lod]
    mk.skin(
        [
            rounded(0.115, 0.095, 0.035, 0.03, n),
            rounded(0.115, 0.095, 0.035, 0.80, n),
            rounded(0.165, 0.125, 0.04, 0.88, n),
            rounded(0.165, 0.125, 0.04, 1.20, n),
        ],
        b,
        caps=True,
        crease=0.7,
    )
    side = [(-0.125, 1.20), (0.125, 1.20), (0.065, 1.50), (0.045, 1.56), (-0.125, 1.56)]
    mk.prism(side, -0.165, 0.165, b, 'yz')
    mk.pad(-0.185, 0.185, -0.15, 0.10, 1.555, 1.59, 0.03, t, 0.010)  # head with the sloping panel
    k = (math.cos(math.atan2(0.30, -0.06)), math.sin(math.atan2(0.30, -0.06)))

    def on(u, w, o=0.0):
        return (
            u,
            0.125 + k[0] * w * 0.306 + k[1] * o,
            1.20 + k[1] * w * 0.306 - k[0] * o,
        )  # a place on the panel: across, 0 to 1 up, out

    def plate(u0, u1, w0, w1, m, h=0.006):
        vs = [on(u, w, o) for o in (-0.002, h) for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))]
        mk.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], m)

    if mk.lod < 2:
        plate(-0.145, 0.145, 0.04, 0.97, M['cont_base'], 0.003)
        plate(-0.115, 0.045, 0.56, 0.92, M['glass'], 0.006)
        mk.tube([(0, -0.09, 1.58), (0, -0.09, 1.62)], 0.02, S, 8)
        mk.box(
            -0.17,
            0.17,
            -0.15,
            0.09,
            1.598,
            1.606,
            M['solar'] if 'solar' in M and not isinstance(M['solar'], list) else M['glass'],
        )
        mk.box(-0.075, 0.075, 0.122, 0.130, 0.98, 1.10, M['cont_hole'])
        mk.pad(-0.085, 0.085, 0.11, 0.150, 0.955, 0.985, 0.02, S)  # where the ticket falls
    if near:
        for i in range(12):
            plate(
                0.070 + (i % 3) * 0.024,
                0.088 + (i % 3) * 0.024,
                0.88 - 0.085 * (i // 3),
                0.88 - 0.085 * (i // 3) + 0.06,
                S,
                0.007,
            )
        for i, c in enumerate((M['door_col'][2], M['door_col'][0], M['door_col'][3])):
            plate(-0.115 + i * 0.056, -0.075 + i * 0.056, 0.30, 0.42, c, 0.009)
        plate(0.075, 0.125, 0.22, 0.28, M['cont_hole'], 0.0045)
        plate(-0.115, 0.045, 0.12, 0.20, S, 0.005)
        for s in (-1, 1):
            q = Mesh(0)
            q.pad(-0.075, 0.075, -0.004, 0.004, -0.10, 0.10, 0.003, t)
            q.text('P', 0.15, M['frame'][0], 0, 0.005, 0, 0.002)
            mk.merge(q, (s * 0.170, -0.01, 1.36), -s * math.pi / 2)
        mk.box(-0.10, 0.10, -0.099, -0.094, 0.12, 0.72, M['cont_base'], 0.002)
        mk.lathe([(0.012, 0), (0.012, 0.006)], 0.07, 0.0935, S, 10, z=0.45, axis='y')


def planter(mk: Mesh, M: dict, v: int = 0) -> None:
    """jardinera: concrete trough on two feet with a clipped shrub and a few flowers"""
    import random
    from nature_kits import puff

    c = M['concrete']
    n = (4, 2, 1)[mk.lod]
    near = mk.lod == 0

    def R(q, z, d=0.0):
        return rounded(0.60 * q - d, 0.30 * q - d, 0.04, z, n)

    mk.skin([R(0.90, 0.05), R(0.92, 0.07), R(1.0, 0.47), R(1.0, 0.50)], c, caps='first')
    mk.skin([R(1.0, 0.50), R(1.0, 0.50, 0.05), R(1.0, 0.42, 0.055)], c, caps=False, closed=False)
    [mk.box(x - 0.05, x + 0.05, -0.24, 0.24, 0, 0.06, c) for x in (-0.40, 0.40)]
    mk.add(R(1.0, 0.455, 0.05), [tuple(range(4 * (n + 1)))], M['soil'], closed=False)
    rnd = random.Random(4)
    puff(
        mk,
        M['leaf']['hedge'],
        (0, 0, 0.62),
        (0.50, 0.21, 0.28),
        (120, 36, 10)[mk.lod],
        (0.20, 0.34, 0.62)[mk.lod],
        rnd,
        (0, 0, 0.42),
        0.35,
    )
    for _ in range(16 if near else 0):
        a, q = rnd.uniform(0, 6.28), rnd.uniform(0.4, 0.95)
        x, y = 0.52 * q * math.cos(a), 0.24 * q * math.sin(a)
        mk.lathe(
            [(0.004, -0.012), (0.022, 0.004), (0.012, 0.014)],
            x,
            y,
            M['petal'][0],
            6,
            z=0.64 + 0.27 * math.sqrt(1 - q * q),
        )


# ======================================================================== registry
# kind -> (category, number of variants, LOD levels available)
KINDS = {
    1: ('Medium', 1, 2),
    2: ('Small', 1, 2),
    3: ('Small', 1, 2),
    4: ('Medium', 1, 2),
    5: ('Lamps', 1, 3),
    6: ('Lamps', 1, 3),
    7: ('Medium', 5, 3),
    8: ('Medium', 1, 2),
    9: ('Small', 2, 2),
    10: ('Medium', 1, 3),
    12: ('Small', 1, 2),
}
CATEGORIES = ['Lamps', 'Medium', 'Small']
MAKE = {1: bench, 2: bin_, 3: bollard, 4: fountain, 7: container, 8: bike_rack, 9: sign, 10: planter, 12: meter}


def build_all(M, coll):
    """K[(kind, variant, lod)] -> mesh object in the collection (kinds 5/6 are imported models, handled by props_tree)"""
    K = {}
    for kind, f in MAKE.items():
        _, nv, nl = KINDS[kind]
        for v in range(nv):
            for lod in range(nl):
                mk = Mesh(lod)
                f(mk, M, v)
                name = f'Prop_{f.__name__.strip("_").capitalize()}{v if nv > 1 else ""}_L{lod}'
                ob = K[kind, v, lod] = bpy.data.objects.new(
                    name, mk.without_hidden('prop').to_mesh(name, materials.UV_SCALE)
                )
                coll.objects.link(ob)
    return K
