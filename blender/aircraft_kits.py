"""Parked aircraft: an airliner, a turboprop, a business jet and a light aircraft. Origin on the ground under the nose wheel, which
is where the stop bar of a stand is; the nose towards +Y. No type of any maker is copied exactly, and the airlines are invented
(scripts/airport_textures.py paints the skins). Four levels of detail: mk.lod 0 to 3."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math
from vehicle_kits import loft

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def curve(pts: list[tuple[float, float]]) -> Callable:
    """smooth through the points, without overshoot"""
    from vehicle_kits import curve

    return curve(pts)


class Tube:
    """a fuselage: top line, bottom line and half width along it; s metres from the nose, a degrees around it from the keel over
    the right side"""

    def __init__(
        self, L: float, nose: float, top: list[tuple], bottom: list[tuple], width: list[tuple[float, float]]
    ) -> None:
        self.L, self.nose, self.top, self.bot, self.w = L, nose, curve(top), curve(bottom), curve(width)

    def at(self, s: float, a: float, o: float = 0.0) -> tuple[float, ...]:
        t, b, w = self.top(s), self.bot(s), self.w(s)
        h = (t - b) / 2
        q = math.radians(a)
        return ((w + o) * math.sin(q), self.nose - s, (t + b) / 2 - (h + o) * math.cos(q))

    def skin(self, mk: Any, mat: Any, stations: list, n: int) -> None:
        """the surface between these cross-sections, n faces around"""
        vs, uv, fs = [], [], []
        for s in stations:
            for k in range(n + 1):
                a = 360 * k / n
                vs.append(self.at(s, a))
                uv.append((s / self.L, 1 - k / n))
        r = n + 1
        fs = [
            (i * r + k, i * r + k + 1, (i + 1) * r + k + 1, (i + 1) * r + k)
            for i in range(len(stations) - 1)
            for k in range(n)
        ]
        mk.add(vs, [f[::-1] for f in fs] if not self.out(vs, fs) else fs, mat, uvs=uv, smooth=True, closed=False)

    @staticmethod
    def out(vs: list[tuple[float, ...]], fs: list) -> bool:
        """whether the faces look away from the axis"""
        a, b, c = (vs[fs[len(fs) // 2][i]] for i in range(3))
        n = [
            (b[(i + 1) % 3] - a[(i + 1) % 3]) * (c[(i + 2) % 3] - a[(i + 2) % 3])
            - (b[(i + 2) % 3] - a[(i + 2) % 3]) * (c[(i + 1) % 3] - a[(i + 1) % 3])
            for i in range(3)
        ]
        m = [sum(v[i] for v in vs) / len(vs) for i in range(3)]
        return n[0] * (a[0] - m[0]) + n[2] * (a[2] - m[2]) > 0

    def patch(self, mk, corners, mat, o=0.012, n=3):
        """a pane that follows the skin; corners (s, a) in order"""
        g = [[None] * (n + 1) for _ in range(n + 1)]
        for i in range(n + 1):
            for j in range(n + 1):
                u, v = i / n, j / n
                p = [
                    (1 - u) * (1 - v) * c0 + u * (1 - v) * c1 + u * v * c2 + (1 - u) * v * c3
                    for c0, c1, c2, c3 in zip(*corners)
                ]
                g[i][j] = self.at(p[0], p[1], o)
        vs = [p for r in g for p in r]
        k = n + 1
        fs = [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(n) for j in range(n)]
        a, b, c = (vs[i] for i in fs[0][:3])
        nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1])
        nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        zc = (self.top(corners[0][0]) + self.bot(corners[0][0])) / 2
        mk.add(vs, fs if nx * a[0] + nz * (a[2] - zc) > 0 else [f[::-1] for f in fs], mat, smooth=True, closed=False)


def section(n: int, t: float = 0.12, camber: float = 0.02) -> list[tuple[float, float]]:
    """outline of a wing section, from the trailing edge over the top to the nose and back below: [(x from the nose, height)] of a chord 1"""

    def q(x):
        return 5 * t * (0.2969 * math.sqrt(x) - 0.126 * x - 0.3516 * x * x + 0.2843 * x**3 - 0.1036 * x**4)

    def m(x):
        return 4 * camber * x * (1 - x)

    xs = [(1 + math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]
    return [(x, m(x) + q(x)) for x in xs] + [(x, m(x) - q(x)) for x in xs[-2:0:-1]]


def blade(
    mk: Mesh,
    M: dict,
    stations: list[tuple],
    mats: tuple[bpy.types.Material, bpy.types.Material | None],
    n: int,
    side: float = 1,
    upright: bool = False,
    thin: float = 0.12,
    uv: Any = None,
) -> None:
    """a wing or a fin. stations: [(span, s of the leading edge, chord, height, twist)], in the frame of the aircraft (y = -s); mats: skin, bare
    metal of the leading edge or None"""
    prof = section(n, thin)
    secs = []
    for p, y, c, z, tw in stations:
        ring = []
        for x, h in prof:
            hh = h * c - (x - 0.3) * c * math.sin(math.radians(tw))
            ring.append((hh, y - x * c, p + z) if upright else (side * p, y - x * c, z + hh))
        secs.append(ring)
    k = len(prof)
    lead = {i for i in range(k) if (prof[i][0] + prof[(i + 1) % k][0]) / 2 < 0.035}
    loft(mk, secs, (lambda i, a: mats[1] if a in lead else mats[0]) if mats[1] and mk.lod < 2 else mats[0])
    if uv:  # one picture over the whole fin
        y0, y1, z0, z1 = uv
        P = len(mk.f)
        for f in range(P):
            if mk.m[f] is mats[0] and mk.uv[f] is None:
                mk.uv[f] = [((y1 - mk.v[i][1]) / (y1 - y0), (mk.v[i][2] - z0) / (z1 - z0)) for i in mk.f[f]]


def tyres(mk: Mesh, M: dict, x: float, y: float, r: float, w: float, gap: float, n: int = 2) -> None:
    """a pair of wheels on one axle across the aircraft"""
    for i in range(n):
        c = x + (i - (n - 1) / 2) * gap
        seg = (24, 14, 8, 6)[mk.lod]

        def ring(q, o):
            return [
                (c + o, y + q * math.cos(k * math.tau / seg), r + q * math.sin(k * math.tau / seg)) for k in range(seg)
            ]

        loft(
            mk,
            [
                ring(r * 0.55, -w * 0.42),
                ring(r * 0.90, -w / 2),
                ring(r, -w * 0.30),
                ring(r, w * 0.30),
                ring(r * 0.90, w / 2),
                ring(r * 0.55, w * 0.42),
            ],
            M['rubber'],
        )
        if mk.lod < 2:
            loft(mk, [ring(r * 0.54, -w * 0.46), ring(r * 0.54, w * 0.46)], M['alu_light'], smooth=False)
        if mk.lod == 0:
            loft(mk, [ring(r * 0.20, -w * 0.52), ring(r * 0.20, w * 0.52)], M['steel'], smooth=False)
    mk.tube([(x - gap / 2, y, r), (x + gap / 2, y, r)], r * 0.13, M['steel'], 8)


def nacelle(
    mk: Mesh,
    M: dict,
    x: float,
    y: float,
    z: float,
    R: float,
    L: float,
    skin: bpy.types.Material,
    lip: bpy.types.Material,
) -> None:
    """a fan engine; y: its intake"""
    seg = (40, 22, 12, 8)[mk.lod]

    def ring(q, d, dz=0):
        return [
            (
                x + q * math.cos(k * math.tau / seg),
                y - d,
                z + dz + q * math.sin(k * math.tau / seg) * (0.965 if math.sin(k * math.tau / seg) < 0 else 1),
            )
            for k in range(seg)
        ]

    loft(
        mk,
        [
            ring(R * 0.80, 0.30),
            ring(R * 0.82, 0.10),
            ring(R * 0.87, 0.01),
            ring(R * 0.93, 0.0),
            ring(R * 0.975, 0.06),
            ring(R * 1.0, 0.22),
        ],
        lip,
        caps=False,
    )
    loft(
        mk,
        [
            ring(R * 1.0, 0.22),
            ring(R * 1.06, 0.7),
            ring(R * 1.08, L * 0.35),
            ring(R * 1.02, L * 0.60),
            ring(R * 0.86, L * 0.80),
            ring(R * 0.84, L * 0.80),
            ring(R * 0.80, L * 0.70),
        ],
        skin,
        caps=False,
    )
    loft(mk, [ring(R * 0.80, 0.30), ring(R * 0.80, 0.75)], M['plastic_dark'], caps=False)
    d = ring(R * 0.80, 0.78)
    mk.add(d, [tuple(range(seg)), tuple(reversed(range(seg)))], M['cont_hole'], closed=False)
    d = ring(R * 0.82, L * 0.68)
    mk.add(d, [tuple(range(seg)), tuple(reversed(range(seg)))], M['cont_hole'], closed=False)
    loft(
        mk,
        [ring(R * 0.60, L * 0.66), ring(R * 0.56, L * 0.86), ring(R * 0.40, L * 1.0), ring(R * 0.36, L * 0.98)],
        M['engine_metal'],
        caps=False,
    )
    loft(mk, [ring(R * 0.33, L * 0.9), ring(R * 0.24, L * 1.04), ring(R * 0.03, L * 1.20)], M['engine_metal'])
    loft(
        mk, [ring(R * 0.26, 0.74), ring(R * 0.20, 0.56), ring(R * 0.10, 0.42), ring(R * 0.01, 0.36)], M['plastic_dark']
    )
    if mk.lod < 2:
        nb = 24 if mk.lod == 0 else 12
        for k in range(nb):  # twisted fan blades
            a = k * math.tau / nb
            e = math.tau / nb * 0.62
            P = [(R * 0.24, 0, 0.62), (R * 0.24, e * 0.5, 0.70), (R * 0.78, e, 0.74), (R * 0.78, 0.12 * e, 0.60)]
            v = [(x + r * math.cos(a + q), y - dd, z + r * math.sin(a + q)) for r, q, dd in P]
            mk.add(v, [(0, 1, 2, 3), (3, 2, 1, 0)], M['engine_metal'], closed=False)
        if mk.lod == 0:  # white spiral on the spinner
            mk.tube(
                [
                    (
                        x + R * (0.05 + 0.018 * i) * math.cos(i * 0.55),
                        y - 0.40 - 0.030 * i,
                        z + R * (0.05 + 0.018 * i) * math.sin(i * 0.55),
                    )
                    for i in range(9)
                ],
                0.018,
                M['aero_white'],
                4,
            )


def lamp(mk: Mesh, m: bpy.types.Material, x: float, y: float, z: float, r: float = 0.06) -> None:
    if mk.lod < 2:
        mk.lathe([(r * 0.3, -r), (r, -r * 0.4), (r, r * 0.4), (r * 0.3, r)], x, y, m, 8, z=z)


@kit
def airliner(mk, M, c=0):
    """twin jet for 180 passengers: 37.6 m long, 35.8 m wide"""
    N, nw, R, zc = 37.57, 5.07, 1.975, 3.72
    F = Tube(
        N,
        nw,
        [
            (0, zc - 0.52),
            (0.10, zc - 0.28),
            (0.45, zc + 0.02),
            (1.0, zc + 0.32),
            (1.55, zc + 0.58),
            (2.35, zc + 1.20),
            (3.1, zc + 1.62),
            (4.2, zc + 1.90),
            (5.8, zc + 2.07),
            (28, zc + 2.07),
            (33, zc + 2.0),
            (36.6, zc + 1.62),
            (N, zc + 1.36),
        ],
        [
            (0, zc - 0.52),
            (0.10, zc - 0.78),
            (0.45, zc - 1.10),
            (1.0, zc - 1.38),
            (2.0, zc - 1.72),
            (3.5, zc - 1.97),
            (5.5, zc - 2.07),
            (24.5, zc - 2.07),
            (27.5, zc - 1.82),
            (31.5, zc - 0.78),
            (35, zc + 0.32),
            (36.8, zc + 0.84),
            (N, zc + 1.04),
        ],
        [
            (0, 0.0),
            (0.10, 0.30),
            (0.45, 0.68),
            (1.0, 1.04),
            (2.0, 1.46),
            (3.5, 1.80),
            (5.5, R),
            (25.5, R),
            (29, 1.72),
            (33, 0.98),
            (36.6, 0.38),
            (N, 0.17),
        ],
    )
    skin, W, fin = M['skin_jet'][c], M['aero_white'], M['fin'][c]
    body = [W, M['aero_orange'], M['aero_wine'], M['aero_navy']][c]
    ns = (54, 26, 13, 9)[mk.lod]
    st = [N * i / ns for i in range(ns + 1)]
    F.skin(
        mk,
        skin,
        sorted(
            set(
                [0, 0.03, 0.10, 0.22, 0.45, 0.8, 1.25, 1.8, 2.5, 3.3, 4.4] + st
                if mk.lod < 2
                else [0, 0.1, 0.45, 1.2, 2.3, 4] + st
            )
        ),
        (56, 28, 14, 10)[mk.lod],
    )
    for s in (-1, 1):  # cockpit: six panes; the frames between them stay white

        def q(a):
            return a if s > 0 else 360 - a

        for P in (
            [(1.62, 176), (1.70, 140), (2.42, 144), (2.48, 176)],
            [(1.72, 136), (2.16, 109), (2.82, 118), (2.46, 140)],
            [(2.24, 106), (2.88, 103), (3.10, 119), (2.92, 116)],
        ):
            F.patch(mk, [(a, q(b)) for a, b in P], M['car_glass'])
        if mk.lod < 2:
            F.patch(mk, [(1.52, q(178)), (1.62, q(106)), (1.70, q(108)), (1.60, q(178))], M['plastic_dark'], 0.008, 5)
    # belly between the wings
    secs = [
        [(w * math.sin(k * math.tau / 20), nw - s, zc - 0.55 - h * math.cos(k * math.tau / 20)) for k in range(20)]
        for s, w, h in (
            (11.2, 0.9, 1.42),
            (12.4, 1.75, 1.66),
            (14.0, 2.10, 1.80),
            (18.5, 2.12, 1.82),
            (20.5, 1.75, 1.66),
            (22.2, 0.85, 1.45),
        )
    ]
    loft(mk, secs, M['aero_grey'])
    G, B, nf = M['aero_grey'], M['alu_light'], (14, 9, 5, 4)[mk.lod]

    def LE(p):
        return 11.4 + p * 0.53 if p < 17 else 20.41 + (p - 17) * 0.9  # leading edge, dihedral, chord

    def H(p):
        return zc - 1.22 + (p - 1.5) * math.tan(math.radians(5.1)) + 0.00065 * max(p - 4, 0) ** 2

    def C(p):
        return 7.05 - (p - 1.5) * 0.60 if p < 6.4 else 4.11 - (p - 6.4) * 0.236

    for s in (-1, 1):
        ps = [1.2, 3.0, 4.8, 6.4, 8.5, 10.6, 12.7, 14.8, 16.6] if mk.lod < 2 else [1.2, 6.4, 16.6]
        blade(mk, M, [(p, nw - LE(p), C(p), H(p), 3.5 - p * 0.28) for p in ps], (G, B), nf, s)
        tip = [
            (16.6, 0, 1.0),
            (17.05, 0.10, 0.95),
            (17.42, 0.45, 0.86),
            (17.66, 1.05, 0.74),
            (17.85, 1.85, 0.58),
            (17.98, 2.45, 0.36),
        ]  # swept-up tips
        blade(
            mk,
            M,
            [(p, nw - LE(16.6) - (p - 16.6) * 0.9 - dz * 0.55, C(16.6) * q, H(16.6) + dz, -1.1) for p, dz, q in tip],
            (body, None),
            nf,
            s,
            thin=0.10,
        )
        nacelle(mk, M, s * 5.75, nw - 10.75, 1.98, 1.02, 4.5, body if c in (1, 3) else W, B)
        loft(
            mk,
            [
                [(s * 5.75 + a, nw - y, z) for a, z in ((-w, z0), (w, z0), (w * 0.8, z1), (-w * 0.8, z1))]
                for y, w, z0, z1 in (
                    (11.5, 0.12, 2.9, 3.06),
                    (13.0, 0.20, 2.8, 3.25),
                    (15.2, 0.20, 2.5, 3.1),
                    (17.4, 0.06, 2.55, 2.9),
                )
            ],
            W,
        )
        if mk.lod < 3:
            for p, l in ((4.0, 3.6), (8.3, 3.2), (11.7, 2.7)):  # covers of the flap tracks
                y0 = nw - LE(p) - C(p) * 0.60
                z = H(p) - 0.22
                loft(
                    mk,
                    [
                        [
                            (
                                s * p + w * math.cos(k * math.tau / 8),
                                y0 - d * l,
                                z - 0.08 * d + h * math.sin(k * math.tau / 8),
                            )
                            for k in range(8)
                        ]
                        for d, w, h in ((0, 0.02, 0.02), (0.25, 0.16, 0.20), (0.6, 0.17, 0.24), (1, 0.015, 0.02))
                    ],
                    G,
                )
        if mk.lod == 0:  # joints of slats, flaps and spoilers on top of the wing

            def up(p, f):
                return (
                    s * p,
                    nw - LE(p) - C(p) * f,
                    H(p)
                    + C(p) * (0.062 * math.sin(math.pi * min(1, f**0.55)) + 0.016 * (1 - f))
                    + 0.004
                    - (f - 0.3) * C(p) * math.sin(math.radians(3.5 - p * 0.28)),
                )

            for a, b, f0, f1 in ((2.6, 16.2, 0.13, 0.13), (2.6, 12.4, 0.70, 0.72), (12.9, 16.2, 0.74, 0.74)):
                pts = [up(a + (b - a) * i / 14, f0 + (f1 - f0) * i / 14) for i in range(15)]
                mk.tube(pts, 0.012, M['plastic_dark'], 4)
            for p in (6.4, 12.65, 16.2):
                mk.tube([up(p, 0.70 + 0.06 * i) for i in range(5)], 0.010, M['plastic_dark'], 4)
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 17.0, nw - LE(16.8) + 0.02, H(16.6) + 0.06)
        blade(
            mk,
            M,
            [
                (p, nw - 32.0 - (p - 0.3) * 0.62, 3.35 - (p - 0.3) * 0.335, zc + 0.80 + (p - 0.3) * 0.105, -1)
                for p in ((0.3, 2.2, 4.2, 6.2) if mk.lod < 2 else (0.3, 6.2))
            ],
            (G, B),
            nf,
            s,
            thin=0.10,
        )
        tyres(mk, M, s * 3.8, nw - 17.71, 0.585, 0.42, 0.93)  # main gear
        mk.tube([(s * 3.8, nw - 17.71, 0.585), (s * 3.8, nw - 17.62, 2.75)], 0.13, M['alu_light'], 10)
        mk.tube([(s * 3.8, nw - 17.68, 1.6), (s * 2.2, nw - 17.6, 2.55)], 0.07, M['alu_light'], 6)
        if mk.lod < 2:
            mk.box(s * 4.12, s * 4.17, nw - 18.3, nw - 17.05, 1.05, 2.60, W, 0.01)
            mk.tube(
                [(s * 3.8, nw - 17.85, 0.9), (s * 3.8, nw - 17.98, 1.25), (s * 3.8, nw - 17.84, 1.6)],
                0.045,
                M['alu_light'],
                6,
            )
    y0 = nw - 29.0
    zf = zc + 1.80
    blade(
        mk,
        M,
        [
            (p, y0 - q, c_, zf, 0)
            for p, q, c_ in (
                ((-0.2, 0, 6.3), (0.7, 1.45, 5.35), (2.2, 2.75, 4.7), (4.2, 4.42, 3.45), (6.1, 6.0, 2.25))
                if mk.lod < 2
                else ((-0.2, 0.2, 6.2), (6.1, 6.0, 2.25))
            )
        ],
        (fin, B),
        nf,
        upright=True,
        thin=0.10,
        uv=(y0 - 8.3, y0, zf, zf + 6.1),
    )
    tyres(mk, M, 0, 0, 0.38, 0.22, 0.50)  # nose gear
    mk.tube([(0, 0, 0.38), (0, 0.10, 1.95)], 0.085, M['alu_light'], 10)
    mk.tube([(0, 0.02, 0.95), (0, -0.95, 1.80)], 0.05, M['alu_light'], 6)
    if mk.lod < 2:
        for s in (-1, 1):
            mk.box(s * 0.42, s * 0.46, -0.75, 0.80, 1.05, 1.72, W, 0.01)
            mk.lathe([(0.10, 0), (0.10, 0.05)], s * 0.17, 0.16, M['lamp_white'], 12, z=1.30, axis='y')
        for y, z, r in ((9.5, zc + 2.06, 0.34), (13.5, zc + 2.06, 0.30), (12.5, zc - 2.42, 0.30)):  # blade antennas
            q = 1 if z > zc else -1
            mk.prism(
                [(nw - y, z), (nw - y - 0.42, z), (nw - y - 0.38, z + q * r), (nw - y - 0.20, z + q * r)],
                -0.015,
                0.015,
                W,
                'yz',
            )
        for a in (62, 298):
            x, y, z = F.at(2.6, a)
            mk.tube([(x, y, z), (x * 1.06, y + 0.02, z - 0.03), (x * 1.06, y + 0.24, z - 0.03)], 0.016, M['steel'], 5)
        lamp(mk, M['nav_red'], 0, nw - 16.2, zc + 2.12, 0.09)
        lamp(mk, M['nav_red'], 0, nw - 16.2, zc - 2.42, 0.09)
        lamp(mk, M['aero_white'], 0, nw - N - 0.02, zc + 1.2, 0.05)


@kit
def turboprop(mk: Mesh, M: dict, c: int = 0) -> None:
    """high-wing propeller aircraft for 70 passengers: 27.2 m long, 27 m wide"""
    N, nw, R, zc = 27.17, 1.72, 1.435, 2.28
    F = Tube(
        N,
        nw,
        [
            (0, zc - 0.42),
            (0.10, zc - 0.20),
            (0.5, zc + 0.08),
            (1.2, zc + 0.40),
            (1.7, zc + 0.72),
            (2.4, zc + 1.18),
            (3.4, zc + 1.38),
            (4.4, zc + R),
            (19, zc + R),
            (24, zc + 1.36),
            (N, zc + 0.95),
        ],
        [
            (0, zc - 0.42),
            (0.10, zc - 0.64),
            (0.5, zc - 0.92),
            (1.2, zc - 1.14),
            (2.5, zc - 1.36),
            (4, zc - R),
            (16.5, zc - R),
            (19, zc - 1.18),
            (24, zc + 0.18),
            (N, zc + 0.70),
        ],
        [
            (0, 0),
            (0.10, 0.26),
            (0.5, 0.56),
            (1.2, 0.88),
            (2.5, 1.24),
            (4.2, R),
            (17, R),
            (21, 1.12),
            (25, 0.46),
            (N, 0.12),
        ],
    )
    skin, W, G, B = M['skin_prop'][c % 2], M['aero_white'], M['aero_grey'], M['alu_light']
    body = [M['aero_navy'], M['aero_orange']][c % 2]
    ns = (42, 22, 12, 8)[mk.lod]
    nf = (12, 8, 5, 4)[mk.lod]
    F.skin(
        mk,
        skin,
        sorted(set([0, 0.03, 0.10, 0.25, 0.5, 0.9, 1.4, 2.0, 2.8, 3.8] + [N * i / ns for i in range(ns + 1)])),
        (44, 24, 12, 8)[mk.lod],
    )
    for s in (-1, 1):

        def q(a):
            return a if s > 0 else 360 - a

        for P in (
            [(1.36, 176), (1.42, 142), (2.02, 145), (2.05, 176)],
            [(1.46, 138), (1.86, 110), (2.50, 116), (2.08, 141)],
        ):
            F.patch(mk, [(a, q(b)) for a, b in P], M['car_glass'])
        zw = zc + R + 0.30

        def C(p):
            return 2.57 if p < 4.8 else 2.57 - (p - 4.8) * 0.113

        def y(p):
            return nw - 11.0 - max(p - 4.8, 0) * 0.055

        blade(
            mk,
            M,
            [
                (p, y(p), C(p), zw + max(p - 4.8, 0) * 0.043, 1.5)
                for p in ((0, 2.4, 4.8, 9, 13.5) if mk.lod < 2 else (0, 4.8, 13.5))
            ],
            (G, M['rubber']),
            nf,
            s,
            thin=0.17,
        )
        x = s * 4.05
        n = (24, 14, 8, 6)[mk.lod]

        def ring(d, w, h, dz):
            return [
                (x + w * math.cos(k * math.tau / n), nw - 9.0 - d, zw - 0.32 + dz + h * math.sin(k * math.tau / n))
                for k in range(n)
            ]

        loft(
            mk,
            [
                ring(0, 0.30, 0.34, 0),
                ring(0.25, 0.42, 0.50, -0.02),
                ring(1.2, 0.50, 0.64, -0.08),
                ring(3.0, 0.50, 0.62, -0.06),
                ring(4.8, 0.36, 0.40, 0.06),
                ring(6.0, 0.05, 0.08, 0.16),
            ],
            body,
        )
        loft(
            mk,
            [
                ring(0, 0.30, 0.33, 0),
                ring(-0.25, 0.24, 0.26, 0),
                ring(-0.52, 0.10, 0.10, 0),
                ring(-0.62, 0.01, 0.01, 0),
            ],
            M['plastic_dark'],
        )
        mk.box(x - 0.22, x + 0.22, nw - 9.16, nw - 9.0, zw - 1.0, zw - 0.72, M['cont_hole'], 0.03)
        for k in range(6):  # curved propeller blades
            a = k * math.tau / 6 + 0.2
            pts = []
            for r, w, tw, sw in (
                (0.25, 0.10, 0.9, 0),
                (0.7, 0.17, 0.8, 0.02),
                (1.2, 0.20, 0.62, 0.0),
                (1.65, 0.16, 0.50, -0.08),
                (1.95, 0.05, 0.42, -0.20),
            ):
                for u in (-1, 1):
                    t = u * w
                    e = sw + t * math.cos(tw)
                    pts.append(
                        (
                            x + r * math.cos(a) - e * math.sin(a),
                            nw - 8.80 + t * math.sin(tw) * 0.6,
                            zw - 0.32 + r * math.sin(a) + e * math.cos(a),
                        )
                    )
            fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(4)]
            mk.add(pts, fs + [f[::-1] for f in fs], M['plastic_dark'], closed=False)
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 13.52, y(13.4) - 0.1, zw + 0.38)
        loft(
            mk,
            [
                [
                    (s * (1.0 + w * math.sin(k * math.tau / 12)), nw - d, 1.32 + h * math.cos(k * math.tau / 12))
                    for k in range(12)
                ]
                for d, w, h in ((10.6, 0.15, 0.10), (11.6, 0.85, 0.52), (13.6, 0.88, 0.54), (15.4, 0.10, 0.10))
            ],
            W,
        )
        tyres(mk, M, s * 2.05, nw - 12.42, 0.43, 0.30, 0.52)
        mk.tube([(s * 2.05, nw - 12.42, 0.43), (s * 1.7, nw - 12.42, 1.15)], 0.10, B, 8)
        zt = zc + 1.15 + 4.55
        blade(
            mk,
            M,
            [(p, nw - 25.0 - p * 0.10, 1.75 - p * 0.17, zt, 0) for p in (0.0, 3.65)],
            (G, M['rubber']),
            nf,
            s,
            thin=0.11,
        )
    mk.box(-0.75, 0.75, nw - 14.3, nw - 10.6, zc + R - 0.15, zc + R + 0.32, W, 0.16)
    y0 = nw - 20.6
    blade(
        mk,
        M,
        [(p, y0 - q, c_, zc + 1.15, 0) for p, q, c_ in ((0.0, 0, 5.4), (0.9, 2.3, 3.7), (4.6, 4.3, 2.35))],
        ([M['fin'][0], M['fin'][1]][c % 2], B),
        nf,
        upright=True,
        thin=0.12,
        uv=(y0 - 6.6, y0, zc + 1.15, zc + 5.75),
    )
    tyres(mk, M, 0, 0, 0.23, 0.16, 0.30)
    mk.tube([(0, 0, 0.23), (0, 0.05, 1.0)], 0.055, B, 8)
    lamp(mk, M['nav_red'], 0, nw - 25.6, zc + 5.86, 0.08)


@kit
def bizjet(mk: Mesh, M: dict, c: int = 0) -> None:
    """business jet with its engines at the tail: 15.9 m long, 16 m wide"""
    N, nw, R, zc = 15.9, 2.35, 0.92, 1.62
    W, B = [M['aero_white'], M['aero_navy']][c % 2], M['chrome']
    nf = (12, 8, 5, 4)[mk.lod]
    ns = (34, 18, 10, 7)[mk.lod]
    F = Tube(
        N,
        nw,
        [
            (0, zc - 0.30),
            (0.10, zc - 0.16),
            (0.6, zc + 0.10),
            (1.5, zc + 0.30),
            (1.9, zc + 0.44),
            (2.6, zc + 0.84),
            (3.4, zc + R),
            (11, zc + R),
            (14, zc + 0.80),
            (N, zc + 0.52),
        ],
        [
            (0, zc - 0.30),
            (0.10, zc - 0.44),
            (0.6, zc - 0.62),
            (1.8, zc - 0.80),
            (3.4, zc - R),
            (9.5, zc - R),
            (12.5, zc - 0.45),
            (N, zc + 0.30),
        ],
        [(0, 0), (0.10, 0.17), (0.6, 0.42), (1.8, 0.72), (3.4, R), (10, R), (13, 0.60), (N, 0.10)],
    )
    F.skin(
        mk,
        M['skin_biz'],
        sorted(set([0, 0.03, 0.10, 0.25, 0.5, 1.0, 1.6, 2.2, 3.0] + [N * i / ns for i in range(ns + 1)])),
        (36, 20, 10, 8)[mk.lod],
    )
    for s in (-1, 1):

        def q(a):
            return a if s > 0 else 360 - a

        for P in (
            [(1.78, 177), (1.92, 132), (2.52, 138), (2.52, 177)],
            [(1.98, 128), (2.40, 104), (3.00, 112), (2.62, 134)],
        ):
            F.patch(mk, [(a, q(b)) for a, b in P], M['car_glass'])

        def y(p):
            return nw - 6.6 - p * 0.52

        def C(p):
            return 2.9 - p * 0.235

        def z(p):
            return zc - 0.66 + p * 0.055

        blade(
            mk,
            M,
            [(p, y(p), C(p), z(p), 1) for p in ((0.4, 2, 4, 6, 7.7) if mk.lod < 2 else (0.4, 7.7))],
            (M['aero_white'], B),
            nf,
            s,
            thin=0.10,
        )
        blade(
            mk,
            M,
            [
                (p, y(7.7) - (p - 7.7) * 0.8 - d * 0.8, C(7.7) * k, z(7.7) + d, 0)
                for p, d, k in ((7.7, 0, 1), (7.95, 0.12, 0.9), (8.15, 0.55, 0.7), (8.28, 1.0, 0.5))
            ],
            (W, None),
            nf,
            s,
            thin=0.09,
        )
        nacelle(mk, M, s * 1.62, nw - 9.7, zc + 0.62, 0.46, 2.7, W, B)
        mk.box(s * 0.75, s * 1.35, nw - 11.8, nw - 10.4, zc + 0.50, zc + 0.64, M['aero_white'], 0.05)
        blade(
            mk,
            M,
            [(p, nw - 14.0 - p * 0.55, 1.6 - p * 0.22, zc + 3.02, 0) for p in (0, 2.9)],
            (M['aero_white'], B),
            nf,
            s,
            thin=0.09,
        )
        tyres(mk, M, s * 1.35, nw - 8.9, 0.30, 0.17, 0.24)
        mk.tube([(s * 1.35, nw - 8.9, 0.3), (s * 1.35, nw - 8.8, 1.0)], 0.06, M['alu_light'], 7)
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 8.0, y(8), z(8) + 0.1, 0.04)
    blade(
        mk,
        M,
        [(p, nw - 11.4 - q, k, zc + 0.7, 0) for p, q, k in ((0, 0, 3.6), (2.4, 2.35, 1.9))],
        (W, B),
        nf,
        upright=True,
        thin=0.10,
    )
    tyres(mk, M, 0, 0, 0.20, 0.12, 0.22)
    mk.tube([(0, 0, 0.2), (0, 0.05, 0.9)], 0.045, M['alu_light'], 7)


@kit
def light_plane(mk: Mesh, M: dict, c: int = 0) -> None:
    """four-seat high-wing propeller aircraft: 8.3 m long, 11 m wide"""
    W = M['aero_white']
    K = [M['aero_navy'], M['aero_wine'], M['aero_orange'], M['aero_teal']][c % 4]
    nw = 1.35
    nf = (10, 7, 4, 4)[mk.lod]
    n = (20, 14, 8, 8)[mk.lod]

    def ring(s, w, z0, z1, e=0.62):
        """one cross-section: s behind the nose, w half as wide, e: 1 is round, less is more square"""
        out = []
        for k in range(n):
            a = k * math.tau / n
            u, v = math.sin(a), -math.cos(a)
            out.append(
                (
                    w * math.copysign(abs(u) ** e, u),
                    nw - s,
                    (z0 + z1) / 2 + (z1 - z0) / 2 * math.copysign(abs(v) ** e, v),
                )
            )
        return out

    S = [
        (0.0, 0.36, 0.92, 1.42),
        (0.12, 0.44, 0.84, 1.50),
        (0.9, 0.52, 0.74, 1.60),
        (1.75, 0.56, 0.70, 1.66),
        (2.35, 0.57, 0.69, 2.12),
        (2.55, 0.57, 0.69, 2.18),
        (4.1, 0.55, 0.70, 2.18),
        (4.9, 0.44, 0.78, 1.92),
        (6.4, 0.24, 0.96, 1.62),
        (7.9, 0.07, 1.12, 1.44),
    ]
    G = M['car_glass']

    def skin(i, a):
        t = (a + 0.5) / n * 360
        t = min(t, 360 - t)
        s = (S[i][0] + S[i + 1][0]) / 2
        if 1.75 < s < 2.35 and t > 96:
            return G
        if 2.3 < s < 4.9 and 104 < t < 150 and abs(s - 3.3) > 0.1:
            return G
        return K if 62 < t < 90 else W

    loft(mk, [ring(*q) for q in S], skin)
    mk.lathe([(0.02, 0.34), (0.12, 0.22), (0.17, 0.02), (0.17, 0)], 0, nw, K, 14, z=1.17, axis='y')
    for a in (0.4, 0.4 + math.pi):
        mk.prism(
            [
                (math.cos(a + q) * r, 1.17 + math.sin(a + q) * r)
                for r, q in ((0.1, -0.5), (0.55, -0.14), (0.95, -0.03), (0.95, 0.03), (0.55, 0.12), (0.1, 0.5))
            ],
            nw + 0.10,
            nw + 0.13,
            M['plastic_dark'],
            'xz',
        )
    for s in (-1, 1):
        blade(
            mk,
            M,
            [
                (p, nw - 2.25 - max(p - 2.8, 0) * 0.05, 1.62 - max(p - 2.8, 0) * 0.19, 2.17 + p * 0.03, 1.5)
                for p in (0, 2.8, 5.5)
            ],
            (W, None),
            nf,
            s,
            thin=0.12,
        )
        mk.tube([(s * 0.55, nw - 2.75, 0.85), (s * 2.7, nw - 2.75, 2.15)], 0.035, W, 6)
        blade(
            mk, M, [(p, nw - 7.0 - p * 0.12, 1.05 - p * 0.16, 1.38, 0) for p in (0, 1.7)], (W, None), nf, s, thin=0.08
        )
        mk.box(s * 5.3, s * 5.52, nw - 3.6, nw - 2.35, 2.30, 2.36, K, 0.02)
        tyres(mk, M, s * 1.27, nw - 3.35, 0.20, 0.15, 0, 1)
        mk.tube([(s * 0.4, nw - 3.2, 0.78), (s * 1.18, nw - 3.35, 0.26)], 0.035, W, 6)
        mk.lathe([(0.05, -0.30), (0.13, -0.1), (0.13, 0.1), (0.04, 0.34)], s * 1.27, nw - 3.35, W, 10, z=0.24, axis='y')
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 5.55, nw - 2.6, 2.33, 0.03)
    blade(
        mk,
        M,
        [(p, nw - 5.9 - q, k, 1.4, 0) for p, q, k in ((0, 0, 2.2), (0.35, 0.75, 1.45), (1.35, 1.35, 0.85))],
        (K, None),
        nf,
        upright=True,
        thin=0.09,
    )
    tyres(mk, M, 0, 0, 0.18, 0.13, 0, 1)
    mk.tube([(0, 0, 0.18), (0, -0.10, 0.8)], 0.035, M['alu_light'], 6)
    mk.tube([(0.0, nw - 3.2, 2.2), (0.0, nw - 3.35, 2.55)], 0.008, M['steel'], 4)


SIZE = {
    'airliner': (35.8, 37.57, 5.07),
    'turboprop': (27.05, 27.17, 1.72),
    'bizjet': (16.6, 15.9, 2.35),
    'light_plane': (11.1, 8.3, 1.35),
}  # width, length, nose wheel behind the nose
