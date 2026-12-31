"""Facade kit pieces (see scripts/facade.py for where they go). Every function gets a Mesh, the materials and its
own parameters; the planner refers to a piece by name + parameters, so only the variants in use are built.

Local frame: origin on the wall plane at floor level, centred on the opening; +X along the wall (to the LEFT when
looking at the facade), +Y outward, +Z up. mk.lod: 0 close, 1 lighter, 2 flat shapes on the
wall; mk.mid marks the richer version of 2, for middle distances: frames, surrounds, sills and hoods without depth in the wall.
"""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


R = 0.20  # window reveal
KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def SQ(r: float) -> list[tuple[float, float]]:
    return [(-r, -r), (r, -r), (r, r), (-r, r)]


# small print on the pieces, in the language of the style (build.py)
WORDS = {'garage': 'VADO', 'garage2': 'PERMANENTE'}
LANGUAGES = {'en': {'garage': 'GARAGE', 'garage2': 'NO PARKING'}, 'de': {'garage': 'AUSFAHRT', 'garage2': 'FREIHALTEN'}}


def outline(
    w: float, h: float, z: float = 0.0, arch: str = 'flat', grow: float = 0.0, seg: int = 14
) -> list[tuple[float, float]]:
    """opening outline, bottom right -> up -> over -> bottom left (open at the bottom)"""
    a, t = w / 2 + grow, z + h
    if arch == 'round':
        c = t - w / 2
        return (
            [(a, z)]
            + [(a * math.cos(q * math.pi / seg), c + a * math.sin(q * math.pi / seg)) for q in range(seg + 1)]
            + [(-a, z)]
        )
    if arch == 'segment':
        s = w * 0.13
        r = (w * w / 4 + s * s) / (2 * s)
        c = t - r
        half = math.asin(w / 2 / r)
        rr = r + grow
        k = seg // 2
        return (
            [(a, z)]
            + [(rr * math.sin(half * (1 - 2 * q / k)), c + rr * math.cos(half * (1 - 2 * q / k))) for q in range(k + 1)]
            + [(-a, z)]
        )
    return [(a, z), (a, t + grow), (-a, t + grow), (-a, z)]


def P3(pts: list[tuple[float, float]], y: float) -> list[tuple[float, ...]]:
    return [(x, y, z) for x, z in pts]


def band(
    mk: Mesh, inner: list[tuple[float, float]], outer: list[tuple[float, float]], y: float, m: bpy.types.Material
) -> None:
    """flat strip between two outlines with the same number of points"""
    n = len(inner)
    mk.add(P3(inner, y) + P3(outer, y), [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], m, closed=False)


def cutter(mk: Mesh, M: Any, w: float, h: float, z: float = 0.0, arch: str = 'flat', rec: float = R) -> None:
    mk.prism(outline(w, h, z, arch), -rec, 0.6, None)


# ======================================================================== windows
@kit
def pane(
    mk: Mesh,
    M: dict,
    w: float,
    h: float,
    z: float = 0.0,
    arch: str = 'flat',
    i: int = 0,
    rec: float = R,
    disp: bool = False,
    lit: bool = False,
) -> None:
    """what is seen through the glass: one picture over the whole opening. lit: one of the windows that light up at night"""
    y = 0.015 if mk.lod == 2 else -rec + 0.035
    o = outline(w, h, z, arch, seg=14 if mk.lod == 0 else 6)
    m = M['display' if disp else 'pane_lit' if lit else 'pane'][i]
    mk.add(P3(o, y), [tuple(reversed(range(len(o))))], m, uvs=[(0.5 - x / w, (q - z) / h) for x, q in o], closed=False)


@kit
def frame(
    mk: Mesh,
    M: dict,
    w: float,
    h: float,
    z: float = 0.0,
    arch: str = 'flat',
    leaves: Any = 2,
    bars: int = 0,
    vbars: int = 0,
    transom: float = 0.0,
    panel: float = 0.0,
    fr: int = 0,
    rec: float = R,
    th: float = 0.055,
    handle: bool = True,
) -> None:
    """the frame of a window with its bars; transom: height of the fanlight, panel: of the closed part below"""
    m = M['frame'][fr]
    if mk.lod == 2:
        if mk.mid:
            t = th + 0.03  # (a little wider: the reveal is missing)
            band(mk, outline(w, h, z, arch, -t, 6), outline(w, h, z, arch, 0, 6), 0.03, m)

            def put(x0, x1, z0, z1):
                return mk.add(P3([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], 0.03), [(3, 2, 1, 0)], m, closed=False)

            put(-w / 2 + t, w / 2 - t, z, z + t)
            spring = z + h - (w / 2 if arch == 'round' else w * 0.13 if arch == 'segment' else 0)
            top = spring if arch == 'round' else z + h - max(transom, t)
            if transom or arch == 'round':
                put(-w / 2 + t, w / 2 - t, top - 0.03, top + 0.03)
            for k in range(1, leaves):
                x = -w / 2 + w * k / leaves
                put(x - 0.05, x + 0.05, z + t, top)
            if panel:
                put(-w / 2 + t, w / 2 - t, z + t, z + t + panel)
        return
    y0, y1 = -rec, -rec + 0.08
    o = outline(w, h, z, arch, seg=14 if mk.lod == 0 else 8)
    mk.sweep(
        P3(o, y0),
        [(0, 0), (-th, 0), (-th, 0.065), (-th * 0.55, 0.08), (0, 0.08)]
        if mk.lod == 0
        else [(0, 0), (-th, 0), (-th, 0.08), (0, 0.08)],
        m,
    )
    mk.box(-w / 2, w / 2, y0, y1, z, z + th * 1.15, m)
    spring = z + h - (w / 2 if arch == 'round' else w * 0.13 if arch == 'segment' else 0)
    top = z + h - th
    if transom > 0 or arch == 'round':
        top = spring if arch == 'round' else z + h - transom
        mk.box(-w / 2, w / 2, y0, y1 + 0.01, top - 0.03, top + 0.03, m)
        if arch == 'round':  # fanlight
            for q in (60, 120) if w < 1.3 else (45, 90, 135):
                a = math.radians(q)
                mk.tube(
                    [
                        (0, y0 + 0.05, top),
                        ((w / 2 - 0.03) * math.cos(a), y0 + 0.05, top + (w / 2 - 0.03) * math.sin(a)),
                    ],
                    0.014,
                    m,
                    4,
                )
            mk.tube(
                [
                    (w * 0.2 * math.cos(a * math.pi / 8), y0 + 0.05, top + w * 0.2 * math.sin(a * math.pi / 8))
                    for a in range(9)
                ],
                0.014,
                m,
                4,
            )
        elif leaves > 1:
            mk.box(-0.022, 0.022, y0, y1, top, z + h - th, m)
    lw = (w - 2 * th) / leaves
    st = 0.05  # leaf stiles
    for k in range(leaves):
        a, b = -w / 2 + th + k * lw, -w / 2 + th + (k + 1) * lw
        y = y1 + 0.002 if k % 2 == 0 else y1 - 0.012
        e = 0.003
        mk.box(a + e, a + st, y0 + 0.02, y, z + th, top - 0.02, m, 0.006)
        mk.box(b - st, b - e, y0 + 0.02, y, z + th, top - 0.02, m, 0.006)
        mk.box(a + st, b - st, y0 + 0.02, y, z + th, z + th + 0.07, m)
        mk.box(a + st, b - st, y0 + 0.02, y, top - 0.08, top - 0.02, m)
        lo = z + th + 0.07
        if panel:
            mk.box(a + st, b - st, y0 + 0.02, y - 0.02, lo, lo + panel, m)
            mk.box(a + st + 0.04, b - st - 0.04, y0 + 0.03, y - 0.004, lo + 0.05, lo + panel - 0.05, m, 0.012)
            mk.box(a + st, b - st, y0 + 0.02, y, lo + panel, lo + panel + 0.05, m)
            lo += panel + 0.05
        hi = top - 0.08
        for q in range(1, bars + 1):
            c = lo + (hi - lo) * q / (bars + 1)
            mk.box(a + st, b - st, y0 + 0.03, y - 0.015, c - 0.012, c + 0.012, m)
        for q in range(1, vbars + 1):
            c = a + st + (b - a - 2 * st) * q / (vbars + 1)
            mk.box(c - 0.012, c + 0.012, y0 + 0.03, y - 0.015, lo, hi, m)
        if handle and mk.lod == 0 and k == leaves // 2:
            c = z + min(h * 0.45, 1.0)
            mk.box(
                a + 0.012,
                a + 0.034,
                y,
                y + 0.03,
                c - 0.06,
                c + 0.06,
                M['brass'] if fr in (1, 2, 4) else M['steel'],
                0.004,
            )


@kit
def sill(mk: Mesh, M: dict, w: float, z: float, stone: bool = True, grime: bool = True) -> None:
    """window sill with the dirt that runs down from it"""
    m = M['stone'] if stone else M['dado'][5]
    a = w / 2 + 0.1
    if mk.lod == 2:
        if mk.mid:
            mk.box(-a, a, 0, 0.085, z - 0.07, z + 0.006, m)
        return
    prof = [(-R, -0.07), (0.045, -0.07), (0.045, -0.055), (0.085, -0.045), (0.085, -0.005), (0.07, 0.006), (-R, 0.022)]
    mk.prism([(y, z + q) for y, q in prof], -a, a, m, 'yz')
    if grime and mk.lod == 0:
        mk.card(
            (a + 0.12, 0.006, z - 1.0),
            (-a - 0.12, 0.006, z - 1.0),
            (-a - 0.12, 0.006, z - 0.06),
            (a + 0.12, 0.006, z - 0.06),
            M['grime_sill'],
        )


@kit
def surround(
    mk: Mesh, M: dict, w: float, h: float, z: float = 0.0, arch: str = 'flat', st: str = 'mould', mat: str = 'cornice'
) -> None:
    """what frames an opening: moulding, flat stone, brick arch or tiles (st)"""
    m = M[mat]
    if st == 'azul':
        m = M['dado'][1 + (int(w * 10) % 3)]
    if mk.lod == 2:
        if mk.mid and st == 'brick':
            mk.box(-w / 2 - 0.12, w / 2 + 0.12, 0, 0.022, z + h, z + h + 0.24, M['wall'][10])
        elif mk.mid:
            band(
                mk,
                outline(w, h, z, arch, 0, 6),
                outline(w, h, z, arch, {'quoin': 0.24, 'flat': 0.13, 'azul': 0.16}.get(st, 0.17), 6),
                0.045,
                m,
            )
        return
    seg = 14 if mk.lod == 0 else 8
    o = outline(w, h, z, arch, seg=seg)
    if st == 'quoin':  # long and short stones up the jambs, voussoirs above
        spring = z + h - (w / 2 if arch == 'round' else 0)
        n = max(2, round((spring - z) / 0.3))
        q = (spring - z) / n
        for i in range(n):
            e = 0.30 if i % 2 else 0.18
            for s in (-1, 1):
                mk.box(s * w / 2, s * (w / 2 + e), -0.02, 0.05, z + i * q + 0.004, z + (i + 1) * q - 0.004, m, 0.012)
        if arch == 'round':
            k = 11
            for i in range(k):
                a0, a1 = math.pi * (i + 0.02) / k, math.pi * (i + 0.98) / k
                r0, r1 = w / 2, w / 2 + (0.36 if i == k // 2 else 0.26)
                y = 0.085 if i == k // 2 else 0.05
                mk.prism(
                    [
                        (r * math.cos(a), spring + r * math.sin(a))
                        for r, a in ((r0, a0), (r1, a0), (r1, (a0 + a1) / 2), (r1, a1), (r0, a1), (r0, (a0 + a1) / 2))
                    ],
                    -0.02,
                    y,
                    m,
                )
        else:
            k = 5
            for i in range(k):
                x0, x1 = -w / 2 - 0.18 + (w + 0.36) * i / k, -w / 2 - 0.18 + (w + 0.36) * (i + 1) / k
                l = (x0 + x1) / w * 0.06
                c = i == k // 2
                mk.prism(
                    [
                        (x0 + 0.004, z + h),
                        (x1 - 0.004, z + h),
                        (x1 + l * 0.5 - 0.004, z + h + (0.36 if c else 0.28)),
                        (x0 + l * 0.5 + 0.004, z + h + (0.36 if c else 0.28)),
                    ],
                    -0.02,
                    0.09 if c else 0.05,
                    m,
                )
        return
    if st == 'brick':  # soldier course
        n = int((w + 0.24) / 0.075)
        for i in range(n):
            x = -w / 2 - 0.12 + (w + 0.24) * i / n
            mk.box(x + 0.003, x + (w + 0.24) / n - 0.003, -0.02, 0.022, z + h, z + h + 0.24, M['wall'][10])
        return
    prof = {
        'flat': [(0, -0.02), (0.13, -0.02), (0.13, 0.03), (0, 0.03)],
        'azul': [(0, -0.02), (0.14, -0.02), (0.14, 0.012), (0, 0.012)],
        'mould': [
            (0, -0.02),
            (0.17, -0.02),
            (0.17, 0.035),
            (0.15, 0.055),
            (0.12, 0.055),
            (0.105, 0.035),
            (0.05, 0.035),
            (0.04, 0.02),
            (0, 0.02),
        ],
    }[st]
    if mk.lod and st == 'mould':
        prof = [(0, -0.02), (0.17, -0.02), (0.17, 0.05), (0, 0.03)]
    mk.sweep(P3(o, 0), prof, m)
    if st == 'mould' and arch == 'flat':  # ears + drops
        for s in (-1, 1):
            mk.box(s * (w / 2 + 0.16), s * (w / 2 + 0.23), -0.02, 0.035, z + h - 0.22, z + h + 0.17, m, 0.01)
            if z > 0.2:
                mk.box(s * (w / 2 + 0.02), s * (w / 2 + 0.15), -0.02, 0.06, z - 0.24, z - 0.07, m, 0.02)
    if st == 'azul':
        mk.sweep(
            P3(outline(w, h, z, arch, 0.14, seg), 0),
            [(0, -0.02), (0.025, -0.02), (0.025, 0.025), (0, 0.025)],
            M['dado'][1],
        )
    if arch != 'flat':
        t = z + h
        mk.prism([(-0.07, t - 0.03), (0.07, t - 0.03), (0.11, t + 0.26), (-0.11, t + 0.26)], -0.02, 0.10, m)


@kit
def hood(mk: Mesh, M: dict, w: float, z: float, st: str = 'cornice', mat: str = 'cornice') -> None:
    """moulded cornice / pediment over an opening; z = top of the surround"""
    m = M[mat]
    a = w / 2 + 0.26
    if mk.lod == 2:
        if mk.mid:
            mk.box(-a, a, 0, 0.16, z + 0.02, z + 0.15, m)
            if st == 'pediment':
                mk.prism([(-a, z + 0.15), (a, z + 0.15), (0, z + 0.2 + w * 0.20)], 0, 0.09, m)
            elif st == 'arc':
                mk.prism(
                    [
                        (a * math.cos(math.pi * i / 6), z + 0.15 + w * 0.22 * math.sin(math.pi * i / 6))
                        for i in range(7)
                    ],
                    0,
                    0.09,
                    m,
                )
        return
    prof = [
        (0, 0),
        (0.05, 0),
        (0.06, 0.03),
        (0.10, 0.045),
        (0.13, 0.08),
        (0.17, 0.09),
        (0.17, 0.125),
        (0.03, 0.15),
        (0, 0.15),
    ]
    if mk.lod:
        prof = [(0, 0), (0.06, 0), (0.17, 0.09), (0.17, 0.125), (0, 0.15)]
    mk.prism([(y, z + q) for y, q in prof], -a, a, m, 'yz')
    for s in (-1, 1):  # scrolled brackets
        x = s * (w / 2 + 0.14)
        mk.prism(
            [
                (-0.01, z - 0.30),
                (0.035, z - 0.28),
                (0.04, z - 0.17),
                (0.075, z - 0.12),
                (0.12, z - 0.05),
                (0.12, z),
                (-0.01, z),
            ],
            x - 0.05,
            x + 0.05,
            m,
            'yz',
        )
    if st == 'pediment':
        t = 0.16 + w * 0.20
        mk.prism([(-a + 0.06, z + 0.14), (a - 0.06, z + 0.14), (0, z + t)], -0.01, 0.05, m)
        mk.sweep(
            [(a, 0, z + 0.13), (0, 0, z + t + 0.04), (-a, 0, z + 0.13)],
            [(0, 0), (0.09, 0), (0.09, 0.16), (0.06, 0.17), (0.03, 0.11), (0, 0.10)],
            m,
        )
    elif st == 'arc':
        n = 12 if mk.lod == 0 else 6
        t = w * 0.22
        arc = [(a * math.cos(math.pi * i / n), z + 0.14 + t * math.sin(math.pi * i / n)) for i in range(n + 1)]
        mk.prism(arc, -0.01, 0.045, m)
        mk.sweep(P3(arc, 0), [(0, 0), (0.08, 0), (0.08, 0.15), (0.05, 0.16), (0.02, 0.10), (0, 0.09)], m)
        if mk.lod == 0:  # shell
            for i in range(7):
                q = math.pi * (i + 0.5) / 7
                mk.tube(
                    [
                        (0.03 * math.cos(q), 0.05, z + 0.17),
                        (a * 0.42 * math.cos(q), 0.06, z + 0.17 + t * 0.62 * math.sin(q)),
                    ],
                    0.018,
                    m,
                    6,
                )


# ======================================================================== wrought iron
def _arc(cx: float, cz: float, r: float, a0: float, a1: float, n: int) -> list[tuple[float, float]]:
    return [
        (cx + r * math.cos(a0 + (a1 - a0) * i / n), cz + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)
    ]


def scroll(
    mk: Mesh, put: Callable, cx: float, cz: float, r: float, m: bpy.types.Material, flip: float = 1, th: float = 0.006
) -> None:
    """C-scroll: put(a, z) -> 3D point on the railing plane"""
    pts = []
    for i in range(19):
        q = i / 18
        a = -math.pi * 0.5 + math.tau * 1.15 * q
        rr = r * (1 - 0.72 * q)
        pts.append(put(cx + flip * rr * math.cos(a), cz + rr * math.sin(a)))
    mk.tube(pts, th, m, 5)


def iron_run(
    mk: Mesh,
    M: dict,
    put: Callable,
    a0: float,
    a1: float,
    z0: float,
    z1: float,
    m: bpy.types.Material,
    st: str = 'classic',
    step: float = 0.115,
    belly: float | None = None,
) -> None:
    """bars between z0 and z1 along the railing; put(a, z, out) -> 3D point"""
    L = a1 - a0
    n = max(2, round(L / (step if mk.lod == 0 else step * 2)))
    band = 0.17 if st != 'plain' else 0.0
    zt = z1 - band
    for i in range(n + 1):
        a = a0 + L * i / n
        if belly:
            pts = [
                put(
                    a,
                    z0 + (zt - z0) * q / 8,
                    belly * math.sin(math.pi * min(1, (1 - q / 8) * 1.15)) if q else belly * 0.35,
                )
                for q in range(9)
            ]
        else:
            pts = [put(a, z0, 0), put(a, zt, 0)]
        mk.tube(pts, 0.0085 if mk.lod == 0 else 0.012, m, 6)
        if mk.lod == 0 and not belly and st == 'classic' and i % 2 == 0:  # forged collars
            c = (z0 + zt) / 2
            p = put(a, c, 0)
            mk.lathe([(0.009, -0.05), (0.02, -0.02), (0.02, 0.02), (0.009, 0.05)], p[0], p[1], m, 6, z=p[2])
    if band:
        p, q = put(a0, zt, 0), put(a1, zt, 0)
        mk.tube([p, q], 0.010, m, 4)
        if mk.lod == 0:
            k = max(1, round(L / 0.16))
            s = L / k
            for i in range(k):
                c = a0 + (i + 0.5) * s
                if st == 'scroll':
                    scroll(mk, lambda a, z: put(a, z, 0), c, (zt + z1) / 2, band * 0.43, m, 1 if i % 2 else -1)
                else:
                    r = min(s, band) / 2 - 0.008
                    mk.tube(
                        [put(x, z, 0) for x, z in _arc(c, (zt + z1) / 2, r, 0, math.tau * 11 / 12, 11)],
                        0.0055,
                        m,
                        5,
                        closed=True,
                    )


@kit
def reja(mk: Mesh, M: dict, w: float, h: float, z: float, st: str = 'flat') -> None:
    """window grille; 'bulge' = Andalusian pot-bellied one"""
    if mk.lod == 2:
        return
    m = M['iron']
    a, y = w / 2 + 0.09, 0.12
    z0, z1 = z - 0.05, z + h + 0.08

    def put(x, q, o=0):
        return (x, y + o, q)

    if st == 'bulge':
        mk.box(-a - 0.03, a + 0.03, -0.02, y + 0.22, z0 - 0.06, z0, M['stone'], 0.015)
        mk.box(-a - 0.05, a + 0.05, -0.02, y + 0.16, z1, z1 + 0.07, M['stone'], 0.015)
        iron_run(mk, M, put, -a, a, z0, z1, m, 'scroll', belly=0.13)
    else:
        iron_run(mk, M, put, -a, a, z0, z1, m, 'scroll' if st == 'scroll' else 'classic')
        if mk.lod == 0:
            for i in range(9):  # spear heads on top
                x = -a + 2 * a * i / 8
                mk.lathe([(0.007, 0), (0.018, 0.03), (0.004, 0.09)], x, y, m, 5, z=z1)
    for q in (z0 + 0.02, z0 + (z1 - z0) * 0.33, z1 - 0.01):
        o = 0.13 * math.sin(math.pi * 0.77) if st == 'bulge' and z0 + 0.1 < q < z1 - 0.1 else 0
        mk.tube([(-a, 0, q), (-a, y + o, q), (a, y + o, q), (a, 0, q)], 0.011, m, 4)


@kit
def balcony(mk: Mesh, M: dict, w: float, st: str = 'classic', d: float = 0.62, box: float | None = None) -> None:
    """balcony; w = width of the platform. box: random seed for flower boxes on the rail (None = none)"""
    a = w / 2
    iron, stone = M['iron'], M['stone']
    if mk.lod == 2:
        mk.box(-a, a, 0, d, -0.16, 0, stone)
        mk.box(
            -a, a, d - 0.06, d - 0.03, 0, 1.0, M['rail_glass'] if st == 'glass' else stone if st == 'stone' else iron
        ) if st in ('glass', 'stone') else mk.box(-a, a, d - 0.05, d - 0.03, 0.92, 1.0, iron)
        if mk.mid:
            rail_boxes(mk, M, w, st, d - 0.06, box)
        return
    y = d - 0.06
    path = [(a - 0.05, 0), (a - 0.05, y), (-a + 0.05, y), (-a + 0.05, 0)]
    if st in ('classic', 'scroll', 'belly', 'stone'):
        prof = [
            (-0.4, -0.17),
            (-0.10, -0.17),
            (-0.085, -0.13),
            (-0.05, -0.115),
            (-0.03, -0.07),
            (0, -0.06),
            (0, 0),
            (-0.012, 0.012),
            (-0.4, 0.012),
        ]
        mk.box(-a + 0.05, a - 0.05, -R + 0.01, d - 0.05, -0.165, 0.010, stone)
        mk.sweep(
            [(a, -0.02, 0), (a, d, 0), (-a, d, 0), (-a, -0.02, 0)],
            [(p if p > -0.3 else -0.06, q) for p, q in prof],
            stone,
            normal=(0, 0, 1),
            ccw=True,
        ) if mk.lod == 0 else mk.box(-a, a, -0.02, d, -0.12, 0.012, stone)
        n = 2 if w < 2.6 else round(w / 1.3) + 1
        for i in range(n):  # scrolled corbels
            x = (-a + 0.22) + (w - 0.44) * i / (n - 1)
            pts = [
                (-0.02, -0.62),
                (0.05, -0.60),
                (0.09, -0.52),
                (0.08, -0.44),
                (0.13, -0.38),
                (0.24, -0.34),
                (0.34, -0.27),
                (0.42, -0.22),
                (0.44, -0.17),
                (-0.02, -0.17),
            ]
            mk.prism(
                pts if mk.lod == 0 else [pts[0], pts[3], pts[7], pts[8], pts[9]], x - 0.075, x + 0.075, stone, 'yz'
            )
    elif st == 'glass':
        mk.box(-a, a, -R + 0.01, d, -0.18, 0.012, M['cornice'], 0.008)
        mk.box(-a, a, -0.02, d + 0.005, -0.19, -0.15, M['steel'])
        for s in (-1, 1):
            mk.box(s * (a - 0.03), s * (a - 0.045), 0.02, y, 0.06, 1.02, M['rail_glass'])
        k = max(1, round(w / 1.2))
        for i in range(k):
            x0, x1 = -a + 0.03 + (w - 0.06) * i / k, -a + 0.03 + (w - 0.06) * (i + 1) / k
            mk.box(x0 + 0.012, x1 - 0.012, y - 0.008, y + 0.008, 0.06, 1.02, M['rail_glass'])
            for x in (x0 + 0.15, x1 - 0.15):
                mk.box(x - 0.02, x + 0.02, y - 0.02, y + 0.02, 0, 0.16, M['steel'], 0.004)
        mk.sweep(
            [(x, q, 1.03) for x, q in path],
            [(-0.02, -0.02), (0.02, -0.02), (0.02, 0.02), (-0.02, 0.02)],
            M['steel'],
            normal=(0, 0, 1),
            ccw=True,
        )
    else:  # 'bars': plain slab, flat steel bars
        mk.box(-a, a, -R + 0.01, d, -0.18, 0.012, M['cornice'], 0.008)
    if st == 'stone':
        baluster_row(mk, M, -a + 0.16, a - 0.16, y - 0.04, 0.0)
        for s in (-1, 1):
            mk.box(s * (a - 0.02), s * (a - 0.20), y - 0.13, y + 0.05, 0, 0.98, stone, 0.012)
            mk.box(s * (a - 0.02), s * (a - 0.16), 0, y - 0.13, 0.82, 0.95, stone)
            for q in (0.12, 0.29):
                mk.lathe(BALUSTER, s * (a - 0.09), q, stone, 8, z=0.05)
    elif st != 'glass':
        belly = 0.10 if st == 'belly' else None
        kind = {'classic': 'classic', 'scroll': 'scroll', 'belly': 'scroll', 'bars': 'plain'}[st]
        m = iron if st != 'bars' else M['frame'][3]
        x = a - 0.05
        iron_run(
            mk, M, lambda q, z, o=0: (q, y + o, z), -x, x, 0.08, 0.97, m, kind, 0.115 if st != 'bars' else 0.10, belly
        )
        for s in (-1, 1):
            iron_run(mk, M, lambda q, z, o=0, s=s: (s * (x + o), q, z), 0.06, y, 0.08, 0.97, m, kind, 0.115, belly)
        for z, r in ((0.08, 0.011), (0.985, 0.021)):
            mk.sweep(
                [(p[0], p[1], z) for p in path],
                SQ(r)
                if z < 0.5
                else [
                    (-0.026, -0.01),
                    (0.026, -0.01),
                    (0.026, 0.006),
                    (0.012, 0.016),
                    (-0.012, 0.016),
                    (-0.026, 0.006),
                ],
                m,
                normal=(0, 0, 1),
                ccw=True,
            )
        for s in (-1, 1):
            mk.tube([(s * x, y, 0), (s * x, y, 1.0)], 0.014, m, 6)
            if mk.lod == 0 and st != 'bars':
                mk.lathe(
                    [(0.008, 0), (0.03, 0.02), (0.036, 0.045), (0.03, 0.07), (0.008, 0.09)],
                    s * x,
                    y,
                    M['brass'],
                    10,
                    z=0.995,
                )
    rail_boxes(mk, M, w, st, d - 0.06, box)


def rail_boxes(mk: Mesh, M: dict, w: float, st: str, y: float, box: float | None) -> None:
    """flower boxes on the rail of a balcony"""
    if box is None:
        return
    rnd = random.Random(box)
    a = w / 2
    n = max(1, int((w - 0.3) / 0.75))
    for i in range(n):
        if rnd.random() < 0.8:
            flowerbox(
                mk, M, 0.6, -a + 0.15 + (w - 0.3) * (i + 0.5) / n, y + (0.17 if st == 'belly' else 0.13), 0.72, rnd
            )


def flowerbox(mk: Mesh, M: dict, w: float, x: float, y: float, z: float, rnd: random.Random) -> None:
    """window box with geraniums spilling over the front"""
    a = w / 2
    mk.prism([(y - 0.07, z), (y + 0.07, z), (y + 0.09, z + 0.16), (y - 0.09, z + 0.16)], x - a, x + a, M['clay'], 'yz')
    n = max(3, int(w / (0.10 if mk.lod == 0 else 0.30 if mk.mid else 0.22)))
    for i in range(n):
        for layer in range(3 if mk.lod == 0 else 1 if mk.mid else 2):
            c = rnd.randrange(4)
            u, v = (c % 2) * 0.5, (c // 2) * 0.5
            s = rnd.uniform(0.26, 0.38)
            px = x - a + w * (i + rnd.random()) / n
            yaw = rnd.uniform(-0.35, 0.35)
            dx, dy = math.cos(yaw) * s / 2, math.sin(yaw) * s / 2  # (nearly parallel to the rail: never through it)
            lean = (0.02, 0.12, 0.20)[layer]
            base = z + (0.10, 0.06, -0.12)[layer]
            mk.card(
                (px + dx, y + dy + lean * 0.3, base),
                (px - dx, y - dy + lean * 0.3, base),
                (px - dx, y - dy + lean, base + s),
                (px + dx, y + dy + lean, base + s),
                M['geranium'],
                (u, v, u + 0.5, v + 0.5),
            )


BALUSTER = [
    (0.075, 0),
    (0.075, 0.06),
    (0.045, 0.08),
    (0.04, 0.11),
    (0.075, 0.22),
    (0.085, 0.30),
    (0.07, 0.40),
    (0.042, 0.54),
    (0.038, 0.62),
    (0.055, 0.65),
    (0.055, 0.68),
    (0.04, 0.70),
    (0.07, 0.73),
    (0.07, 0.78),
]


def baluster_row(
    mk: Mesh, M: dict, a0: float, a1: float, y: float, z: float, mat: str = 'stone', step: float = 0.21
) -> None:
    """a stone balustrade from a0 to a1"""
    m = M[mat]
    mk.box(a0, a1, y - 0.09, y + 0.09, z, z + 0.06, m, 0.008)
    mk.box(a0 - 0.02, a1 + 0.02, y - 0.11, y + 0.11, z + 0.82, z + 0.95, m, 0.02)
    n = max(1, round((a1 - a0) / step))
    for i in range(n):
        mk.lathe(
            BALUSTER if mk.lod == 0 else BALUSTER[::3] + [BALUSTER[-1]],
            a0 + (a1 - a0) * (i + 0.5) / n,
            y,
            m,
            10 if mk.lod == 0 else 5,
            z=z + 0.05,
        )


@kit
def balustrade(mk: Mesh, M: dict, L: float, pier: bool = True) -> None:
    """roof parapet section between two piers, 1.05 m tall, sits on the cornice (y 0 = wall plane)"""
    m = M['cornice']
    if mk.lod == 2:
        mk.box(-L / 2, L / 2, -0.22, -0.04, 0, 1.0, m)
        return
    baluster_row(mk, M, -L / 2 + 0.16, L / 2 - 0.16, -0.14, 0.04, 'cornice', 0.23)
    if pier:
        x = -L / 2
        mk.box(x - 0.17, x + 0.17, -0.31, 0.03, 0, 1.0, m, 0.015)
        mk.box(x - 0.21, x + 0.21, -0.35, 0.07, 1.0, 1.08, m, 0.02)


@kit
def urn(mk: Mesh, M: dict) -> None:
    """stone urn on its foot, for the top of a parapet"""
    if mk.lod < 2:
        mk.box(-0.15, 0.15, -0.29, 0.01, 0, 0.12, M['cornice'], 0.015)
        mk.lathe(
            [
                (0.10, 0.12),
                (0.06, 0.18),
                (0.07, 0.22),
                (0.18, 0.34),
                (0.23, 0.48),
                (0.21, 0.60),
                (0.13, 0.66),
                (0.17, 0.70),
                (0.17, 0.74),
                (0.06, 0.80),
                (0.035, 0.90),
                (0.055, 0.95),
                (0.02, 1.02),
            ],
            0,
            -0.14,
            M['cornice'],
            16,
        )


# ======================================================================== glazed bay (cierro / mirador)
@kit
def mirador(mk: Mesh, M: dict, w: float, h: float, fr: int = 0, i: int = 0, roof: bool = True, d: float = 0.62) -> None:
    """closed glazed balcony: moulded base on corbels, panelled apron, sash windows on three sides, cornice"""
    a = w / 2
    m = M['frame'][fr]
    if mk.lod == 2:
        mk.box(-a, a, 0, d, -0.2, h, m)
        mk.card(
            (a * 0.94, d + 0.01, 0.8),
            (-a * 0.94, d + 0.01, 0.8),
            (-a * 0.94, d + 0.01, h - 0.25),
            (a * 0.94, d + 0.01, h - 0.25),
            M['pane'][i],
        )
        return
    mk.box(-a - 0.04, a + 0.04, -0.02, d + 0.04, -0.14, 0.0, M['stone'], 0.02)
    mk.box(-a + 0.02, a - 0.02, -0.02, d - 0.02, -0.24, -0.14, M['stone'], 0.03)
    for s in (-1, 1):
        mk.prism(
            [(-0.02, -0.62), (0.08, -0.58), (0.12, -0.44), (0.30, -0.36), (0.42, -0.24), (-0.02, -0.24)],
            s * (a - 0.25) - 0.08,
            s * (a - 0.25) + 0.08,
            M['stone'],
            'yz',
        )
    n = 3 if w < 1.9 else 4
    ph = 0.74
    for q in range(n + 1):  # posts
        x = -a + 0.035 + (w - 0.07) * q / n
        mk.box(x - 0.035, x + 0.035, d - 0.07, d, 0, h, m, 0.006)
    for s in (-1, 1):
        mk.box(s * a, s * (a - 0.07), 0, 0.06, 0, h, m)
        mk.box(s * (a - 0.02), s * (a - 0.05), 0.06, d - 0.07, 0, ph, m)
        mk.box(s * a, s * (a - 0.06), 0.06, d - 0.07, ph, ph + 0.07, m)
        mk.box(s * a, s * (a - 0.06), 0.06, d - 0.07, h - 0.5, h - 0.45, m)
        x = s * (a - 0.03)
        e = (x, 0.06, ph), (x, d - 0.07, ph), (x, d - 0.07, h - 0.06), (x, 0.06, h - 0.06)
        mk.card(*(e if s > 0 else (e[1], e[0], e[3], e[2])), M['pane'][(i + 1) % 8], (0, 0, 0.4, 1))
        if mk.lod == 0:
            mk.box(s * (a - 0.005), s * (a - 0.03), 0.13, d - 0.14, 0.12, ph - 0.10, m, 0.012)
            mk.box(
                s * a,
                s * (a - 0.04),
                0.06 + (d - 0.13) / 2 - 0.012,
                0.06 + (d - 0.13) / 2 + 0.012,
                h - 0.45,
                h - 0.06,
                m,
            )
    mk.box(-a + 0.04, a - 0.04, d - 0.05, d - 0.02, 0, ph, m)
    for z0, z1 in ((0, 0.07), (ph, ph + 0.07), (h - 0.5, h - 0.45), (h - 0.07, h)):
        mk.box(-a, a, d - 0.065, d + 0.004, z0, z1, m)
    for q in range(n):
        x0, x1 = -a + 0.07 + (w - 0.07) * q / n, -a + (w - 0.07) * (q + 1) / n
        if mk.lod == 0:
            mk.box(x0 + 0.05, x1 - 0.05, d - 0.04, d - 0.004, 0.14, ph - 0.08, m, 0.014)
            mk.box((x0 + x1) / 2 - 0.011, (x0 + x1) / 2 + 0.011, d - 0.05, d - 0.01, h - 0.45, h - 0.07, m)
            mk.box(x0, x1, d - 0.05, d - 0.012, (ph + h) / 2 - 0.16, (ph + h) / 2 - 0.135, m)
    mk.card(
        (a - 0.04, d - 0.035, ph),
        (-a + 0.04, d - 0.035, ph),
        (-a + 0.04, d - 0.035, h - 0.06),
        (a - 0.04, d - 0.035, h - 0.06),
        M['pane'][i],
    )
    if roof:
        prof = [(-0.3, 0), (0, 0), (0.02, 0.03), (0.06, 0.05), (0.09, 0.10), (0.09, 0.14), (-0.3, 0.2)]
        mk.sweep([(a, -0.02, h), (a, d, h), (-a, d, h), (-a, -0.02, h)], prof, M['cornice'], normal=(0, 0, 1), ccw=True)
        mk.prism(
            [(a - 0.2, h + 0.18), (-a + 0.2, h + 0.18), (-a + 0.35, h + 0.34), (a - 0.35, h + 0.34)],
            -0.02,
            d - 0.2,
            M['steel'],
        )
        mk.box(-a + 0.2, a - 0.2, -0.02, d - 0.2, h + 0.1, h + 0.19, M['steel'])


# ======================================================================== blinds, shutters, awnings
@kit
def blind(mk: Mesh, M: dict, w: float, h: float, z: float, frac: float = 1.0, c: int = 0, rec: float = R) -> None:
    """roller blind, let down over a share `frac` of the window"""
    if mk.lod == 2:
        return
    H = h * frac
    n = max(2, round(H / 0.055))
    m = M['blind'][c]
    y = -rec + 0.10
    mk.box(-w / 2, w / 2, y - 0.02, y + 0.05, z + h - 0.10, z + h, m)
    if mk.lod:
        mk.box(-w / 2 + 0.02, w / 2 - 0.02, y, y + 0.012, z + h - H, z + h, m)
        return
    for i in range(n):
        q = z + h - H * i / n
        mk.prism(
            [
                (y, q - H / n + 0.004),
                (y + 0.006, q - H / n + 0.001),
                (y + 0.015, q - H / n * 0.5),
                (y + 0.006, q - 0.003),
                (y, q - 0.001),
            ],
            -w / 2 + 0.025,
            w / 2 - 0.025,
            m,
            'yz',
        )
    for s in (-1, 1):
        mk.box(s * w / 2, s * (w / 2 - 0.03), y - 0.015, y + 0.03, z, z + h, m)


@kit
def shutters(mk: Mesh, M: dict, w: float, h: float, z: float, fr: int = 2, open_: float = 1.0) -> None:
    """louvred shutters folded back against the wall"""
    if mk.lod == 2:
        for s in (-1, 1):
            mk.box(s * (w / 2 + 0.05), s * w, 0, 0.03, z, z + h, M['frame'][fr])
        return
    m = M['frame'][fr]
    l = w / 2 - 0.02
    for s in (-1, 1):
        a, b = sorted((s * (w / 2 + 0.115), s * (w / 2 + 0.115 + l)))
        y0, y1 = 0.03, 0.07
        for x0, x1, q0, q1 in (
            (a, a + 0.06, z, z + h),
            (b - 0.06, b, z, z + h),
            (a + 0.055, b - 0.055, z, z + 0.08),
            (a + 0.055, b - 0.055, z + h - 0.08, z + h),
            (a + 0.055, b - 0.055, z + h * 0.48, z + h * 0.48 + 0.07),
        ):
            mk.box(x0, x1, y0, y1, q0, q1, m, 0.005)
        if mk.lod:
            mk.box(a, b, y0 + 0.01, y1 - 0.012, z, z + h, m)
        else:
            n = int(h / 0.055)
            for i in range(n):
                q = z + 0.08 + (h - 0.16) * i / n
                mk.prism(
                    [(y0 + 0.002, q + 0.03), (y0 + 0.008, q + 0.036), (y1 - 0.002, q + 0.006), (y1 - 0.008, q)],
                    a + 0.05,
                    b - 0.05,
                    m,
                    'yz',
                )
            for q in (z + 0.2, z + h - 0.2):
                mk.box(s * (w / 2 + 0.10), s * (w / 2 + 0.17), 0.0, 0.078, q - 0.02, q + 0.02, M['iron'])


@kit
def awning(mk: Mesh, M: dict, w: float, c: int = 0, d: float = 0.8, drop: float = 0.55, name: Any = None) -> None:
    """canvas awning: sagging cloth, scalloped valance, folding arms, roller"""
    a = w / 2
    m = M['awning'][c]
    alu = M['alu_dark']
    if mk.lod == 2:
        mk.add(
            [(a, 0.05, 0), (-a, 0.05, 0), (-a, d, -drop), (a, d, -drop)], [(0, 1, 2, 3), (3, 2, 1, 0)], m, closed=False
        )
        return
    k = 10 if mk.lod == 0 else 4
    top = [(0.05 + (d - 0.05) * i / k, -drop * i / k - 0.05 * math.sin(math.pi * i / k)) for i in range(k + 1)]
    cs = [(y, z + 0.008) for y, z in top] + [(y, z - 0.004) for y, z in reversed(top)]
    mk.prism(cs, -a, a, m, 'yz')
    n = max(3, round(w / 0.28))
    r = w / n / 2
    val = [(a, -drop)]
    for i in range(n):
        c0 = a - (2 * i + 1) * r
        val += (
            [
                (c0 + r * math.cos(math.pi * q / 6), -drop - 0.16 - 0.07 * math.sin(math.pi * q / 6))
                for q in range(7 if mk.lod == 0 else 1)
            ]
            if mk.lod == 0
            else [(c0 + r, -drop - 0.2), (c0 - r, -drop - 0.2)]
        )
    val.append((-a, -drop))
    mk.prism(val, d - 0.006, d + 0.006, m)
    mk.box(-a - 0.02, a + 0.02, d - 0.025, d + 0.02, -drop - 0.03, -drop + 0.02, alu, 0.006)
    mk.box(-a - 0.04, a + 0.04, -0.01, 0.12, -0.02, 0.12, M['ac'], 0.02)
    for s in (-1, 1):
        x = s * (a - 0.08)
        mk.tube(
            [(x, 0.05, -0.06), (x - s * 0.12, (d + 0.05) / 2, -drop * 0.5 - 0.12), (x, d - 0.02, -drop - 0.01)],
            0.013,
            alu,
            6,
        )
    if name and mk.lod == 0:
        mk.text(name, 0.13, M['letters'], 0, d + 0.006, -drop - 0.10, 0.004, w * 0.8)


# ======================================================================== doors
@kit
def door(
    mk: Mesh,
    M: dict,
    w: float,
    h: float,
    st: str = 'panel',
    arch: str = 'flat',
    num: int = 1,
    rec: float = 0.28,
    wood: str = 'wood_door',
) -> None:
    """entrance door: panels, glass and iron, modern or iron (st), with its number"""
    if mk.lod == 2:
        o = outline(w, h, 0, arch, seg=6)
        mk.prism(o, 0, 0.015, M['frame'][3] if st == 'modern' else M[wood])
        return
    y = -rec
    m = M[wood] if st != 'modern' else M['frame'][3]
    if st == 'iron':
        m = M['iron']
    seg = 14 if mk.lod == 0 else 8
    spring = h - (w / 2 if arch == 'round' else 0.42)
    o = outline(w, h, 0, arch, seg=seg)
    mk.sweep(P3(o, y), [(0, 0), (-0.07, 0), (-0.07, 0.07), (-0.03, 0.10), (0, 0.10)], m)
    mk.box(-w / 2, w / 2, y, y + 0.11, spring - 0.04, spring + 0.04, m, 0.008)
    # lit hall behind the glass
    mk.add(
        P3(o, y + 0.01),
        [tuple(reversed(range(len(o))))],
        M['pane'][3],
        uvs=[(0.5 - x / w, z / h) for x, z in o],
        closed=False,
    )
    if arch == 'round':
        r = w / 2 - 0.06
        for q in range(1, 8):
            a = math.pi * q / 8
            mk.tube(
                [
                    (0.14 * math.cos(a), y + 0.05, spring + 0.04 + 0.14 * math.sin(a)),
                    (r * math.cos(a), y + 0.05, spring + r * math.sin(a)),
                ],
                0.010,
                M['iron'],
                5,
            )
        if mk.lod == 0:
            for q in range(8):
                a = math.pi * (q + 0.5) / 8
                scroll(
                    mk,
                    lambda x, z: (x, y + 0.05, z),
                    r * 0.72 * math.cos(a),
                    spring + r * 0.72 * math.sin(a),
                    0.085,
                    M['iron'],
                )
        mk.tube(
            [
                (0.14 * math.cos(math.pi * q / 8), y + 0.05, spring + 0.04 + 0.14 * math.sin(math.pi * q / 8))
                for q in range(9)
            ],
            0.012,
            M['iron'],
            5,
        )
    else:
        for q in range(1, 7):
            x = -w / 2 + w * q / 7
            mk.tube([(x, y + 0.05, spring), (x, y + 0.05, h - 0.06)], 0.009, M['iron'], 5)
    lw = w / 2 - 0.07
    top = spring - 0.04
    for s in (-1, 1):
        a, b = sorted((s * 0.004, s * lw))
        if st == 'panel':
            mk.box(a, b, y + 0.015, y + 0.06, 0.01, top, m)
            zs = (0.14, 0.74), (0.84, top - 0.72), (top - 0.62, top - 0.12)
            for z0, z1 in zs:
                mk.box(a + 0.09, b - 0.09, y + 0.05, y + 0.072, z0, z1, m, 0.012)
                mk.box(a + 0.14, b - 0.14, y + 0.05, y + 0.095, z0 + 0.05, z1 - 0.05, m, 0.025)
                if mk.lod == 0:
                    for q in (z0 - 0.02, z1 + 0.005):
                        mk.box(a + 0.075, b - 0.075, y + 0.055, y + 0.085, q, q + 0.015, m)
        elif st == 'iron':
            for x0, x1, z0, z1 in (
                (a, a + 0.06, 0, top),
                (b - 0.06, b, 0, top),
                (a + 0.055, b - 0.055, 0, 0.5),
                (a + 0.055, b - 0.055, top - 0.06, top),
                (a + 0.055, b - 0.055, 1.0, 1.05),
            ):
                mk.box(x0, x1, y + 0.02, y + 0.065, z0, z1, m, 0.006)
            mk.box(a + 0.08, b - 0.08, y + 0.06, y + 0.08, 0.08, 0.42, m, 0.02)

            def put(q, z, o=0):
                return (q, y + 0.06, z)

            iron_run(mk, M, put, a + 0.06, b - 0.06, 1.05, top - 0.06, m, 'scroll', 0.09)
            if mk.lod == 0:
                for q in (0.62, 0.86):
                    scroll(mk, lambda x, z: (x, y + 0.06, z), (a + b) / 2 - 0.13, q, 0.10, m)
                    scroll(mk, lambda x, z: (x, y + 0.06, z), (a + b) / 2 + 0.13, q, 0.10, m, -1)
        else:
            for x0, x1, z0, z1 in (
                (a, a + 0.05, 0, top),
                (b - 0.05, b, 0, top),
                (a + 0.045, b - 0.045, 0, 0.12),
                (a + 0.045, b - 0.045, top - 0.06, top),
            ):
                mk.box(x0, x1, y + 0.02, y + 0.07, z0, z1, m, 0.004)
        x = s * 0.055
        if st == 'panel' and mk.lod == 0:  # knocker, knob
            mk.lathe(
                [(0.03, 0), (0.03, 0.01), (0.015, 0.02), (0.02, 0.04), (0.034, 0.055), (0.03, 0.075), (0.01, 0.085)],
                s * lw / 2,
                y + 0.07,
                M['brass'],
                10,
                z=1.62,
                axis='y',
            )
            mk.tube(
                [(s * lw / 2 + p, y + 0.12, 1.54 + q) for p, q in _arc(0, 0, 0.055, 0, math.tau * 11 / 12, 11)],
                0.008,
                M['brass'],
                6,
                closed=True,
            )
            mk.lathe(
                [(0.018, 0), (0.018, 0.03), (0.038, 0.05), (0.036, 0.075), (0.01, 0.085)],
                x,
                y + 0.06,
                M['brass'],
                12,
                z=1.02,
                axis='y',
            )
        elif s > 0:
            mk.tube(
                [(x, y + 0.07, 0.85), (x, y + 0.12, 0.85), (x, y + 0.12, 1.35), (x, y + 0.07, 1.35)],
                0.013,
                M['brass'] if st == 'iron' else M['steel'],
                8,
            )
    mk.box(-w / 2 - 0.22, w / 2 + 0.22, y, 0.16, -0.02, 0.035, M['granite'], 0.012)
    mk.box(-w / 2, w / 2, y, 0.0, -0.02, 0.05, M['granite'])
    # intercom + enamel house number beside the door (to the right of whoever arrives)
    if mk.lod == 0:
        x = -w / 2 - 0.46
        mk.box(x - 0.07, x + 0.07, 0.0, 0.03, 1.25, 1.62, M['steel'], 0.006)
        for i in range(5):
            for j in (0, 1):
                mk.box(
                    x - 0.045 + j * 0.05,
                    x - 0.005 + j * 0.05,
                    0.03,
                    0.035,
                    1.29 + i * 0.042,
                    1.315 + i * 0.042,
                    M['letters'],
                )
        mk.box(x - 0.05, x + 0.05, 0.03, 0.034, 1.53, 1.59, M['iron_grate'])
        mk.box(x - 0.11, x + 0.11, 0.0, 0.016, 2.02, 2.22, M['cornice'], 0.005)
        mk.text(str(num), 0.14, M['sign'][2], x, 0.016, 2.12, 0.004)


@kit
def garage(mk: Mesh, M: Any, w: float, h: float, st: Any = 0, sign: int = 1) -> None:
    """garage door (st) with its sign"""
    if mk.lod == 2:
        mk.box(-w / 2, w / 2, 0, 0.015, 0, h, M['garage'])
        return
    y = -0.18
    m = M['garage'] if st == 0 else M['frame'][{1: 3, 2: 2, 3: 0}[st]]
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-0.08, 0), (-0.08, 0.10), (0, 0.10)], M['alu_dark'])
    if st == 0:
        n = round(h / 0.10)
        for i in range(n):
            z0, z1 = h * i / n, h * (i + 1) / n
            mk.prism(
                [(y, z0), (y + 0.02, z0 + 0.005), (y + 0.035, (z0 + z1) / 2), (y + 0.02, z1 - 0.005), (y, z1)],
                -w / 2 + 0.07,
                w / 2 - 0.07,
                m,
                'yz',
            ) if mk.lod == 0 else mk.box(-w / 2 + 0.07, w / 2 - 0.07, y, y + 0.03, z0, z1, m)
    else:
        for i in range(4):
            z0, z1 = h * i / 4, h * (i + 1) / 4
            mk.box(-w / 2 + 0.07, w / 2 - 0.07, y, y + 0.03, z0 + 0.006, z1 - 0.006, m, 0.004)
            for j in range(4):
                x0 = -w / 2 + 0.1 + (w - 0.2) * j / 4
                if i == 3 and st in (1, 3):
                    mk.box(
                        x0 + 0.06, x0 + (w - 0.2) / 4 - 0.06, y + 0.03, y + 0.035, z0 + 0.15, z1 - 0.15, M['shop_glass']
                    )
                else:
                    mk.box(x0 + 0.06, x0 + (w - 0.2) / 4 - 0.06, y + 0.03, y + 0.045, z0 + 0.09, z1 - 0.09, m, 0.014)
    mk.box(-w / 2 - 0.06, w / 2 + 0.06, -0.02, 0.05, h, h + 0.13, M['stone'], 0.012)
    if mk.lod == 0 and sign:
        x = -w / 2 - 0.40
        mk.box(x - 0.20, x + 0.20, 0, 0.012, 1.55, 2.10, M['letters'], 0.003)
        mk.box(x - 0.20, x + 0.20, 0.012, 0.015, 1.99, 2.10, M['sign'][2])
        mk.text(WORDS['garage'], 0.07, M['letters'], x, 0.015, 2.045, 0.002)
        mk.lathe([(0.13, 0), (0.13, 0.004)], x, 0.012, M['sign'][0], 24, z=1.83, axis='y', smooth=False)
        mk.lathe([(0.10, 0.004), (0.10, 0.007)], x, 0.012, M['sign'][2], 24, z=1.83, axis='y', smooth=False)
        mk.text(WORDS['garage2'], 0.045, M['sign'][0], x, 0.012, 1.62, 0.002)


@kit
def blade_sign(mk: Mesh, M: dict, name: str = 'BAR', sign: int = 0, st: str = 'box') -> None:
    """sign at right angles to the wall, z 0 = its centre"""
    if mk.lod == 2:
        return
    if st == 'cross':  # pharmacy cross
        a, t = 0.42, 0.14
        pts = [
            (-t, -a),
            (t, -a),
            (t, -t),
            (a, -t),
            (a, t),
            (t, t),
            (t, a),
            (-t, a),
            (-t, t),
            (-a, t),
            (-a, -t),
            (-t, -t),
        ]
        mk.prism([(y + 0.62, z) for y, z in pts], -0.07, 0.07, M['ac_dark'], 'yz')
        for s in (-1, 1):
            mk.prism([(y * 0.9 + 0.62, z * 0.9) for y, z in pts], s * 0.07, s * 0.08, M['cross'], 'yz')
        mk.box(-0.03, 0.03, 0, 0.25, -0.04, 0.04, M['steel'])
        return
    mk.tube([(0, 0, 0.30), (0, 0.82, 0.30)], 0.012, M['iron'], 6)
    mk.tube([(0, 0, 0.02), (0, 0.16, 0.06), (0, 0.30, 0.18), (0, 0.40, 0.30)], 0.008, M['iron'], 6)
    mk.box(-0.025, 0.025, 0.14, 0.80, -0.24, 0.24, M['sign'][sign], 0.008)
    for y in (0.24, 0.70):
        mk.tube([(0, y, 0.24), (0, y, 0.30)], 0.005, M['iron'], 4)
    for s in (-1, 1):
        t = type(mk)(mk.lod)
        t.text(name, 0.16, M['letters'], 0, 0.025, 0, 0.008, 0.56)
        mk.merge(t, (0, 0.47, 0), -s * math.pi / 2)


# ======================================================================== small stuff on walls
@kit
def laundry(mk: Mesh, M: dict, w: float, seed: int = 0) -> None:
    """lines under a window with washing pegged on them: shirts, trousers, towels, sheets, socks"""
    if mk.lod == 2 and not mk.mid:
        return
    rnd = random.Random(seed)
    a = w / 2
    near = mk.lod == 0

    def sag(x):
        return 0.02 - 0.03 * (1 - (x / a) ** 2)

    if not mk.mid:  # (from far only the clothes)
        for s in (-1, 1):
            mk.tube([(s * a, 0, 0), (s * a, 0.48, 0.03)], 0.008, M['steel'], 5)
            mk.tube([(s * a, 0, -0.16), (s * a, 0.30, 0.015)], 0.006, M['steel'], 4)
        for y in (0.18, 0.32, 0.46):
            mk.tube([(-a + w * i / 8, y, sag(-a + w * i / 8)) for i in range(9)], 0.0022, M['letters'], 3)
    mk.swing = lambda x, y, z: (max(0.0, -0.012 - z), 0.0)  # from the lines down
    SHAPE = {  # outlines from the line down, half width at a height: (z, x) of size 1
        'towel': (0.36, 0.70, [(0, 0.5), (0.33, 0.5), (0.66, 0.49), (1, 0.49)]),
        'sheet': (0.80, 0.85, [(0, 0.5), (0.33, 0.495), (0.66, 0.49), (1, 0.485)]),
        'shirt': (0.52, 0.62, [(0, 0.5), (0.12, 0.49), (0.38, 0.47), (1, 0.5)]),
        'trousers': (0.36, 0.95, [(0, 0.5), (0.25, 0.52), (0.6, 0.47), (1, 0.42)]),
    }
    for y in (0.18, 0.32, 0.46):
        x = -a + 0.06
        while x < a - 0.16:
            kind = rnd.choice(['towel', 'shirt', 'shirt', 'trousers', 'sheet', 'socks'])
            m = M['cloth_hung'][rnd.randrange(6)]
            ph = rnd.uniform(0, 6)
            if kind == 'socks':
                if not mk.mid and near:
                    for i in range(2):
                        q = x + i * 0.11
                        mk.prism(
                            [
                                (q, -0.23),
                                (q + 0.02, -0.255),
                                (q + 0.11, -0.255),
                                (q + 0.125, -0.235),
                                (q + 0.115, -0.21),
                                (q + 0.075, -0.195),
                                (q + 0.075, sag(q)),
                                (q, sag(q)),
                            ],
                            y - 0.004,
                            y + 0.004,
                            m,
                        )
                x += 0.27
                continue
            l, h, out = SHAPE[kind]
            s = rnd.uniform(0.85, 1.1)
            l, h = l * s, h * s
            if x + l > a - 0.04:
                if l > 0.5 or x + 0.3 > a - 0.04:
                    x += 0.12
                    continue
                x += 0.05
                continue
            n = 9 if near else 1 if mk.mid else 3
            k = 5 if near else 1 if mk.mid else 2
            cx = x + l / 2

            def P(u, v):  # u across, v down
                """a point of the cloth, u along the line and v down"""
                q = next(
                    (b[1] + (d[1] - b[1]) * (v - b[0]) / (d[0] - b[0]) for b, d in zip(out, out[1:]) if v <= d[0]),
                    out[-1][1],
                )
                hang = (
                    0.035 * math.cos((u - 0.5) * math.tau * 1.0) * (1 - v)
                )  # pegged at two places, it sags between them
                return (
                    cx + l * 2 * q * (u - 0.5),
                    y + (0.012 + 0.030 * v) * math.sin(u * 11 + ph) + 0.012 * math.sin(v * 7 + ph),
                    sag(cx) - 0.012 - max(0, 0.02 - hang) - h * v,
                )

            def cloth(P, n, k):
                """a cloth from the function of its points"""
                vs = [P(i / n, j / k) for j in range(k + 1) for i in range(n + 1)]
                mk.add(
                    vs,
                    [
                        (j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1)
                        for j in range(k)
                        for i in range(n)
                    ],
                    m,
                    smooth=True,
                    closed=False,
                )

            if kind == 'trousers' and not mk.mid:  # two legs below the crotch
                cloth(lambda u, v: P(u, v * 0.28), n, 2 if near else 1)
                for g in (0, 1):
                    cloth(lambda u, v: P((u * 0.47 if g == 0 else 0.53 + u * 0.47), 0.28 + v * 0.72), max(2, n // 2), k)
            else:
                cloth(P, n, k)
            if kind == 'shirt' and not mk.mid:  # sleeves hang down beside it
                for g in (-1, 1):
                    q = P(0.5 + g * 0.5, 0.02)
                    e = P(0.5 + g * 0.5, 0.30)
                    cloth(
                        lambda u, v: (
                            q[0] + g * (0.02 + 0.11 * u * (1 - 0.35 * v)) - g * 0.02 * (1 - u),
                            q[1] + 0.012 * math.sin(u * 6 + v * 3 + ph),
                            q[2] - 0.05 * u - (q[2] - e[2]) * (v * (1.05 + 0.25 * u)) + 0.0,
                        ),
                        2,
                        3 if near else 1,
                    )
            if near:
                for u in (0.12, 0.88):
                    q = P(u, 0)
                    mk.box(
                        q[0] - 0.006,
                        q[0] + 0.006,
                        y - 0.010,
                        y + 0.010,
                        sag(cx) - 0.035,
                        sag(cx) + 0.022,
                        M['cloth'][(seed + int(u * 9)) % 6],
                    )
            x += l + rnd.uniform(0.05, 0.14)


@kit
def box_flowers(mk: Mesh, M: dict, w: float, seed: int = 0) -> None:
    if mk.lod < 2 or mk.mid:
        flowerbox(mk, M, w, 0, 0.12, 0.0, random.Random(seed))


@kit
def wallpot(mk: Mesh, M: dict, seed: int = 0) -> None:
    """flower pot in an iron ring on the wall"""
    if mk.lod == 2:
        return
    rnd = random.Random(seed)
    mk.tube(
        [(x, 0.14 + y, 0.0) for x, y in _arc(0, 0, 0.105, 0, math.tau * 11 / 12, 11)], 0.006, M['iron'], 5, closed=True
    )
    mk.box(-0.012, 0.012, 0, 0.05, -0.05, 0.05, M['iron'])
    mk.lathe(
        [(0.065, -0.14), (0.095, 0.01), (0.11, 0.01), (0.112, 0.045), (0.09, 0.045)],
        0,
        0.14,
        M['clay'] if seed % 3 else M['sign'][2],
        12,
    )
    for i in range(6 if mk.lod == 0 else 3):
        q = rnd.randrange(4)
        u, v = (q % 2) * 0.5, (q // 2) * 0.5
        yaw = math.pi * i / 6
        s = 0.32
        dx, dy = math.cos(yaw) * s / 2, math.sin(yaw) * s / 2
        z = 0.0 if i % 2 else -0.06
        mk.card(
            (dx, 0.16 + dy, z),
            (-dx, 0.16 - dy, z),
            (-dx, 0.19 - dy, z + s),
            (dx, 0.19 + dy, z + s),
            M['geranium'],
            (u, v, u + 0.5, v + 0.5),
        )


@kit
def dish(mk: Mesh, M: dict, seed: int = 0) -> None:
    """satellite dish on a wall bracket, looking up to the south"""
    if mk.lod == 2:
        return
    n, k = (28, 7) if mk.lod == 0 else (16, 3)
    t = 0.42
    R = 0.40
    c, s = math.cos(t), math.sin(t)
    O = (0, 0.30, 0.22)
    A = M['ac']

    def at(x, z, d):
        return (O[0] + x, O[1] + d * c - z * s, O[2] + z * c + d * s)  # in the dish: across, up, towards the satellite

    rings = [
        [
            at(
                R * j / k * math.cos(i * math.tau / n),
                R * j / k * 1.08 * math.sin(i * math.tau / n),
                0.115 * (j / k) ** 2 + o,
            )
            for i in range(n)
        ]
        for o, js in ((0, range(1, k + 1)), (-0.012, range(k, 0, -1)))
        for j in js
    ]
    mk.skin(rings, A, crease=1.0)
    if mk.lod == 0:
        mk.tube(
            [
                at((R + 0.004) * math.cos(i * math.tau / n), (R + 0.004) * 1.08 * math.sin(i * math.tau / n), 0.110)
                for i in range(n)
            ],
            0.006,
            A,
            5,
            closed=True,
        )
    mk.tube([at(0, -0.41, 0.10), at(0, -0.40, 0.16), at(0, -0.12, 0.47)], 0.009, M['steel'], 6)
    mk.tube([at(0, -0.13, 0.44), at(0, -0.065, 0.40)], 0.030, A, 10)
    mk.tube([at(0, -0.065, 0.40), at(0, -0.045, 0.388)], 0.024, M['plastic_dark'], 10)
    mk.tube([at(0, 0, -0.015), at(0, -0.02, -0.10), (0, 0.16, 0.02), (0, 0.16, -0.16)], 0.020, M['steel'], 8)
    mk.tube([(0, 0.16, -0.08), (0, 0, -0.08)], 0.020, M['steel'], 8)
    mk.box(-0.06, 0.06, 0, 0.012, -0.18, 0.02, M['steel'], 0.003)
    mk.box(-0.045, 0.045, 0.15, 0.22, 0.02, 0.13, M['steel'], 0.004)
    if mk.lod == 0:
        mk.tube(
            [
                at(0, -0.13, 0.46),
                at(0.0, -0.42, 0.13),
                at(0.01, -0.38, 0.02),
                (0.02, 0.20, -0.14),
                (0.03, 0.012, -0.17),
                (0.03, 0.002, -0.19),
            ],
            0.0035,
            M['cable'],
            4,
        )


@kit
def lantern(mk: Mesh, M: dict, st: float = 0) -> None:
    """wall lantern on a scrolled bracket, z 0 = bracket"""
    m = M['iron']
    if mk.lod == 2:
        return
    y = 0.52
    mk.box(-0.05, 0.05, 0, 0.025, -0.32, 0.12, m, 0.008)
    mk.tube([(0, 0, 0.05), (0, y, 0.05)], 0.012, m, 6)
    pts = [(0, 0.02, -0.28), (0, 0.10, -0.24), (0, 0.22, -0.12), (0, 0.36, 0.0), (0, 0.46, 0.04)]
    mk.tube(pts, 0.010, m, 6)
    if mk.lod == 0:
        scroll(mk, lambda a, z: (0, a, z), 0.12, -0.06, 0.075, m, 1, 0.007)
    mk.tube([(0, y, 0.06), (0, y, -0.02)], 0.008, m, 5)
    n = 6 if st else 4
    mk.lathe(
        [(0.012, 0.0), (0.03, -0.02), (0.05, -0.05), (0.17, -0.12), (0.18, -0.14)][::-1],
        0,
        y,
        m,
        n * (1 if mk.lod == 0 else 2),
        smooth=False,
    )
    mk.lathe([(0.10, -0.44), (0.145, -0.14)], 0, y, M['lamp_glass'], n * (1 if mk.lod == 0 else 2), smooth=False)
    for k in range(n):
        a = k * math.tau / n
        mk.tube(
            [
                (0.102 * math.cos(a), y + 0.102 * math.sin(a), -0.45),
                (0.148 * math.cos(a), y + 0.148 * math.sin(a), -0.14),
            ],
            0.008,
            m,
            4,
        )
    mk.lathe([(0.01, -0.53), (0.03, -0.50), (0.06, -0.47), (0.115, -0.455), (0.115, -0.435)], 0, y, m, n * 2)


@kit
def flag(mk: Mesh, M: dict, kind: int = 0) -> None:
    """flag on a slanted pole (Spain, Andalusia, EU)"""
    p0, p1 = (0, 0, 0), (0, 1.15, 1.45)
    mk.tube([p0, p1], 0.018, M['letters'], 6)
    mk.lathe([(0.01, 0), (0.035, 0.03), (0.01, 0.07)], 0, 1.15, M['brass'], 8, z=1.44)
    bands = {0: ((2, 0.25), (3, 0.5), (2, 0.25)), 1: ((5, 1 / 3), (0, 1 / 3), (5, 1 / 3)), 2: ((1, 1.0),)}[kind]
    n = 12 if mk.lod == 0 else 4
    v0 = 0.0
    # (the pole is where u is 0: how far a point lies below it)
    mk.swing = lambda x, y, z: (max(0.0, (y + 0.02) / p1[1] * p1[2] - z) * 0.7, 0.0)
    for c, s in bands:  # hangs from the pole, folded by the wind
        vs = []
        for v in (v0, v0 + s):
            for i in range(n + 1):
                u = i / n
                k = 0.30 + 0.68 * (1 - v)
                b = (0, p1[1] * k, p1[2] * k)
                vs.append(
                    (
                        0.10 * math.sin(u * 7 + v * 2) * u + 0.02 * u,
                        b[1] - 0.02 + 0.16 * math.sin(u * 5) * u - 0.15 * u,
                        b[2] - 1.15 * u,
                    )
                )
        fs = [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)]
        mk.add(vs, fs + [tuple(reversed(f)) for f in fs], M['cloth_hung'][c], smooth=True, closed=False)
        v0 += s


@kit
def plate(mk: Mesh, M: dict, text: str = 'CALLE') -> None:
    """street name on glazed tiles"""
    if mk.lod:
        return
    mk.box(-0.42, 0.42, 0, 0.012, -0.15, 0.15, M['cornice'], 0.004)
    mk.sweep(
        [(0.40, 0.012, -0.13), (0.40, 0.012, 0.13), (-0.40, 0.012, 0.13), (-0.40, 0.012, -0.13)],
        [(-0.012, 0), (0, 0), (0, 0.003), (-0.012, 0.003)],
        M['sign'][2],
        closed=True,
    )
    mk.text(text, 0.10, M['sign'][2], 0, 0.012, 0, 0.003, 0.70)


@kit
def downpipe(mk: Mesh, M: dict, h: float, bands: float = 2) -> None:
    """zinc rainwater pipe with a hopper head, brackets and a cast-iron shoe"""
    m, y = M['pipe'], 0.115
    if mk.lod == 2:
        return
    mk.lathe([(0.045, 0.0), (0.045, h - 0.35)], 0, y, m, 10)
    if mk.lod == 0:
        mk.lathe([(0.055, 0.02), (0.055, 1.9), (0.062, 1.92), (0.062, 1.97), (0.05, 1.98)], 0, y, M['iron'], 10)
        for i in range(int(h / 1.6)):
            mk.box(-0.06, 0.06, 0.056, y + 0.055, 2.3 + i * 1.6, 2.33 + i * 1.6, M['iron'])
    mk.prism(
        [(-0.06, h - 0.42), (0.06, h - 0.42), (0.12, h - 0.22), (0.12, h - 0.05), (-0.12, h - 0.05), (-0.12, h - 0.22)],
        0.058,
        y + 0.07,
        m,
    )


@kit
def meterbox(mk: Mesh, M: dict) -> None:
    if mk.lod:
        return
    mk.box(-0.28, 0.28, -0.01, 0.012, 0.47, 1.25, M['steel'], 0.004)
    mk.box(-0.25, 0.25, 0.012, 0.02, 0.48, 1.22, M['jbox'], 0.004)
    for i in range(6):
        mk.box(-0.15, 0.15, 0.02, 0.024, 1.02 + i * 0.025, 1.03 + i * 0.025, M['iron_grate'])
    mk.box(0.19, 0.215, 0.02, 0.035, 0.82, 0.88, M['iron'])


@kit
def vent(mk: Mesh, M: dict) -> None:
    if mk.lod:
        return
    mk.box(-0.10, 0.10, 0, 0.015, -0.10, 0.10, M['steel'], 0.004)
    for i in range(5):
        mk.box(-0.08, 0.08, 0.015, 0.025, -0.075 + i * 0.035, -0.06 + i * 0.035, M['iron_grate'])


@kit
def grime(mk: Mesh, M: dict, L: float) -> None:
    """splash-back dirt at the foot of a wall"""
    if mk.lod < 2:
        a = L / 2
        mk.card((a, 0, 0), (-a, 0, 0), (-a, 0, 0.8), (a, 0, 0.8), M['grime_base'], (0, 0, L / 2.5, 1))


@kit
def weather(mk: Mesh, M: dict, i: int = 0) -> None:
    """a stain 1 x 1 m, bottom left corner on the origin's height: 0-2 runs below a ledge, 3-4 rising damp, 5-7 fallen plaster"""
    if mk.lod < 2 or mk.mid:
        y = 0.02 if mk.mid else 0  # (further off the wall, or the two flicker at that distance)
        mk.card((0.5, y, 0), (-0.5, y, 0), (-0.5, y, 1), (0.5, y, 1), M['weather'][i])


@kit
def aircon(mk: Mesh, M: dict, seed: int = 0) -> None:
    """outdoor unit of an air conditioner on its brackets, .80 x .55 m: louvred case, fan behind a wire guard, pipes into the wall"""
    if mk.lod == 2:
        if mk.mid:
            mk.box(-0.40, 0.40, 0.12, 0.40, 0.02, 0.55, M['ac'])
        return
    w, d0, d1, h = 0.40, 0.12, 0.40, 0.55
    m, dk = M['ac'], M['ac_dark']
    near = mk.lod == 0
    fx = -0.10
    mk.box(-w, w, d0, d1, 0.02, h, m, 0.012)
    for s in (-1, 1):  # brackets
        mk.box(s * 0.27, s * 0.30, 0, d1 + 0.02, -0.03, 0.0, M['steel'])
        mk.box(s * 0.27, s * 0.30, 0, 0.03, -0.26, 0, M['steel'])
        if near:
            mk.tube([(s * 0.285, 0.02, -0.24), (s * 0.285, d1 - 0.06, -0.02)], 0.010, M['steel'], 4)
    n = 24 if near else 10
    y = d1 + 0.003
    R0 = 0.215
    cz = 0.285

    def ring(r, o):
        return [(fx + r * math.cos(-k * math.tau / n), y + o, cz + r * math.sin(-k * math.tau / n)) for k in range(n)]

    mk.add(ring(R0, 0), [tuple(range(n))], dk, closed=False)  # the dark hole
    if near:
        for k in range(5):  # blades
            a = k * math.tau / 5 + seed

            def P(r, t):
                return (fx + r * math.cos(a + t), y + 0.004, cz + r * math.sin(a + t))

            mk.add(
                [P(0.05, -0.3), P(0.18, -0.16), P(0.185, 0.34), P(0.05, 0.5)], [(3, 2, 1, 0)], M['steel'], closed=False
            )
        for r in (0.05, 0.085, 0.12, 0.155, 0.19):  # wire guard: flat rings, two triangles a side
            a, b = ring(r, 0.016), ring(r + 0.006, 0.016)
            mk.add(a + b, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], m, closed=False)
        for k in range(4):
            a = k * math.pi / 4 + 0.39
            c, q = 0.215 * math.cos(a), 0.215 * math.sin(a)
            mk.tube([(fx - c, y + 0.013, cz - q), (fx + c, y + 0.013, cz + q)], 0.003, m, 3)
        mk.sweep(
            ring(R0 + 0.006, 0.004),
            [(-0.009, -0.006), (0.009, -0.006), (0.009, 0.016), (-0.009, 0.016)],
            m,
            closed=True,
        )
        for k in range(9):
            mk.box(0.19, 0.36, y - 0.004, y + 0.004, 0.08 + k * 0.05, 0.095 + k * 0.05, dk)
        for k in range(8):
            mk.box(-w - 0.003, -w + 0.004, d0 + 0.04, d1 - 0.04, 0.10 + k * 0.05, 0.115 + k * 0.05, dk)
        mk.box(0.20, 0.34, y - 0.002, y + 0.003, 0.035, 0.06, M['sign'][2])  # maker's plate
        mk.tube(
            [(w + 0.03, 0.30, 0.16), (w + 0.05, 0.24, 0.10), (w + 0.05, 0.10, 0.06), (w + 0.05, -0.02, 0.06)],
            0.016,
            M['cable'],
            5,
        )
        mk.tube([(w, 0.30, 0.16), (w + 0.03, 0.30, 0.16)], 0.016, M['cable'], 5)
        mk.tube([(-0.2, 0.2, 0.02), (-0.2, 0.16, -0.12), (-0.17, 0.03, -0.40), (-0.17, 0.02, -0.9)], 0.008, m, 4)


@kit
def medallion(mk: Mesh, M: dict) -> None:
    """round stone ornament"""
    if mk.lod < 2:
        m = M['cornice']
        mk.lathe(
            [(0.20, -0.01), (0.20, 0.03), (0.17, 0.05), (0.14, 0.035), (0.10, 0.035), (0.07, 0.07), (0.01, 0.09)],
            0,
            0,
            m,
            20,
            axis='y',
        )
        for k in range(8 if mk.lod == 0 else 0):
            a = k * math.tau / 8
            mk.lathe(
                [(0.03, 0.03), (0.025, 0.05), (0.005, 0.06)],
                0.12 * math.cos(a),
                0,
                m,
                8,
                z=0.12 * math.sin(a),
                axis='y',
            )


# ======================================================================== runs along the wall (1 m modules etc.)
@kit
def dentils(mk: Mesh, M: dict, L: float, n: int = 5) -> None:
    if mk.lod:
        return
    for i in range(n):
        x = -L / 2 + L * (i + 0.5) / n
        mk.box(x - 0.05, x + 0.05, 0, 0.10, -0.12, 0, M['cornice'], 0.008)


@kit
def modillion(mk: Mesh, M: dict, m: str = 'cornice') -> None:
    """bracket under a cornice, z 0 = underside"""
    if mk.lod < 2:
        mk.prism(
            [(-0.02, -0.34), (0.04, -0.33), (0.06, -0.22), (0.12, -0.14), (0.21, -0.09), (0.22, 0), (-0.02, 0)],
            -0.06,
            0.06,
            M[m],
            'yz',
        )


@kit
def pilaster(mk: Mesh, M: dict, h: float, w: float = 0.42, mat: str = 'cornice') -> None:
    """flat pilaster with base and capital"""
    m = M[mat]
    a = w / 2
    mk.box(-a, a, -0.02, 0.06, 0.0, h, m, 0.01)
    if mk.lod == 2:
        return
    mk.box(-a - 0.05, a + 0.05, -0.02, 0.10, 0, 0.22, m, 0.015)
    mk.box(-a - 0.025, a + 0.025, -0.02, 0.085, 0.22, 0.29, m, 0.02)
    for i in range(3 if mk.lod == 0 else 0):
        x = (-1 + i) * w * 0.28
        mk.box(x - 0.025, x + 0.025, 0.05, 0.075, 0.45, h - 0.5, m, 0.012)
    mk.box(-a - 0.02, a + 0.02, -0.02, 0.08, h - 0.34, h - 0.29, m, 0.01)
    mk.box(-a - 0.05, a + 0.05, -0.02, 0.11, h - 0.18, h - 0.08, m, 0.02)
    mk.box(-a - 0.08, a + 0.08, -0.02, 0.14, h - 0.08, h, m, 0.012)
    if mk.lod == 0:
        for s in (-1, 1):
            scroll(mk, lambda x, z: (x, 0.10, z), s * (a - 0.02), h - 0.22, 0.075, m, s, 0.017)


@kit
def quoins(mk: Mesh, M: dict, n: int, mat: str = 'stone', side: float = 1) -> None:
    """corner stones, n courses of 0.38 m; the corner is at x 0, the stones run towards side * X"""
    if mk.lod == 2:
        mk.box(0, side * 0.42, 0, 0.04, 0, n * 0.38, M[mat])
        return
    for i in range(n):
        mk.box(
            side * -0.045,
            side * (0.52 if i % 2 else 0.32),
            -0.02,
            0.045,
            i * 0.38 + 0.012,
            (i + 1) * 0.38 - 0.012,
            M[mat],
            0.015,
        )


@kit
def eave(mk: Mesh, M: dict, L: float, st: str = 'rafter', tile: str = 'roof_tile') -> None:
    """under and over a tiled eave (overhang 0.45, pitch 24 deg): rafter tails or corbelled brick, first row of tiles"""
    if mk.lod == 2:
        if mk.mid:
            mk.box(
                -L / 2,
                L / 2,
                0,
                0.30,
                -0.36,
                -0.21,
                M['rafter'] if st == 'rafter' else M['cornice'] if st == 'mould' else M['wall'][10],
            )
        return
    n = max(1, round(L / 0.48))
    if st == 'rafter':
        for i in range(n):
            x = -L / 2 + L * (i + 0.5) / n
            mk.prism(
                [(-0.02, -0.36), (0.26, -0.36), (0.38, -0.30), (0.42, -0.24), (0.42, -0.205), (-0.02, -0.205)],
                x - 0.05,
                x + 0.05,
                M['rafter'],
                'yz',
            )
    else:
        for k, (y, z) in enumerate(((0.09, -0.42), (0.19, -0.35), (0.30, -0.28))):
            mk.box(-L / 2, L / 2, -0.02, y, z, z + 0.072, M['cornice'] if st == 'mould' else M['wall'][10])
    k = max(1, round(L / 0.21))
    s = L / k
    tp = math.tan(math.radians(24))
    m = M[tile]
    if mk.lod == 0:
        for i in range(k):
            x = -L / 2 + (i + 0.5) * s
            half = [(x + s * 0.40 * math.cos(math.pi * q / 6), s * 0.36 * math.sin(math.pi * q / 6)) for q in range(7)]
            vs = [(px, y, 0.075 - (y) * tp - 0.0 + q) for y in (0.52, -0.05) for px, q in half]
            fs = [(q, q + 1, 8 + q, 7 + q) for q in range(6)] + [tuple(range(7))]
            mk.add(
                vs,
                [tuple(reversed(f)) for f in fs[:-1]] + [fs[-1], tuple(reversed(fs[-1]))] + fs[:-1],
                m,
                smooth=False,
                closed=False,
            )


def model(mk, M, **k):
    raise RuntimeError('imported in kit_library.py')


# ======================================================================== roofs
@kit
def solar(mk, M, n=3):
    """panels in aluminium frames on a rack"""
    t = math.radians(30)
    c, s = math.cos(t), math.sin(t)
    F, S = M['alu_light'] if 'alu_light' in M else M['skin_metal'][1], M['steel']

    def at(x, y, d):
        return (x, y * c - d * s, 0.25 + y * s + d * c)

    def bar(x0, x1, y0, y1, d0, d1, m):
        mk.add(
            [at(x, y, d) for d in (d0, d1) for y in (y0, y1) for x in (x0, x1)],
            [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)],
            m,
        )

    for i in range(n):
        x0 = (i - n / 2) * 1.05
        x1 = x0 + 1.02
        if mk.lod == 2:
            bar(x0, x1, 0, 1.7, 0, 0.035, M['solar'])
            continue
        bar(x0 + 0.012, x1 - 0.012, 0.012, 1.688, 0.004, 0.030, M['solar'])
        for a in (
            (x0, x1, 0, 0.014),
            (x0, x1, 1.686, 1.7),
            (x0, x0 + 0.014, 0.014, 1.686),
            (x1 - 0.014, x1, 0.014, 1.686),
        ):
            bar(*a, 0, 0.035, F)
        if mk.lod == 0:  # cells: silver lines between them
            for j in range(1, 10):
                bar(
                    x0 + 0.016,
                    x1 - 0.016,
                    0.014 + 1.672 * j / 10 - (0.0035 if j != 5 else 0.008),
                    0.014 + 1.672 * j / 10 + (0.0035 if j != 5 else 0.008),
                    0.0302,
                    0.0306,
                    F,
                )
            for j in range(1, 6):
                bar(
                    x0 + 0.014 + 0.992 * j / 6 - 0.003,
                    x0 + 0.014 + 0.992 * j / 6 + 0.003,
                    0.016,
                    1.684,
                    0.0302,
                    0.0306,
                    F,
                )
            for x in (x0 - 0.015, x1 - 0.0):
                [bar(x, x + 0.03, y - 0.02, y + 0.02, 0.034, 0.042, F) for y in (0.38, 1.32)]
    a, b = -n / 2 * 1.05 - 0.05, n / 2 * 1.05 + 0.02
    if mk.lod < 2:
        for y in (0.38, 1.32):
            bar(a, b, y - 0.02, y + 0.02, -0.042, 0, F)
        for i in range(n + 1):
            x = a + 0.15 + (b - a - 0.3) * i / n
            p, q = at(x, 0.10, -0.045), at(x, 1.58, -0.045)
            mk.tube([p, q], 0.018, S, 6)
            mk.tube([(x, p[1], 0.03), p], 0.018, S, 6)
            mk.tube([(x, q[1], 0.03), q], 0.018, S, 6)
            mk.tube([(x, p[1], 0.03), (x, q[1], 0.03)], 0.018, S, 6)
            if mk.lod == 0:
                mk.tube([(x, q[1], 0.10), at(x, 0.75, -0.045)], 0.010, S, 5)
                [mk.box(x - 0.11, x + 0.11, y - 0.16, y + 0.16, 0, 0.055, M['concrete'], 0.008) for y in (p[1], q[1])]


@kit
def pergola(mk: Mesh, M: dict, w: float = 3.4, d: float = 2.6, seed: int = 0) -> None:
    """timber frame with braces, cloth hung in waves between the beams, a table with two chairs"""
    from world_kits import garden_chair

    m = M['rafter']
    h = 2.3
    near = mk.lod == 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * w / 2, sy * d / 2
            mk.box(x - 0.055, x + 0.055, y - 0.055, y + 0.055, 0.03, h, m, 0.010)
            if mk.lod < 2:
                mk.box(x - 0.075, x + 0.075, y - 0.075, y + 0.075, 0, 0.05, M['steel'], 0.006)
                mk.prism(
                    [(x - sx * 0.05, h - 0.42), (x - sx * 0.05, h - 0.34), (x - sx * 0.40, h), (x - sx * 0.48, h)],
                    y - 0.025,
                    y + 0.025,
                    m,
                )
    mk.turned = True
    for sy in (-1, 1):
        e = w / 2 + 0.28
        mk.prism(
            [(-e, h + 0.05), (-e + 0.10, h), (e - 0.10, h), (e, h + 0.05), (e, h + 0.15), (-e, h + 0.15)],
            sy * d / 2 - 0.035,
            sy * d / 2 + 0.035,
            m,
        )
    mk.turned = False
    n = 8 if mk.lod < 2 else 3
    for i in range(n):
        x = -w / 2 + w * i / (n - 1)
        e = d / 2 + 0.28
        mk.prism(
            [(-e, h + 0.20), (-e + 0.10, h + 0.15), (e - 0.10, h + 0.15), (e, h + 0.20), (e, h + 0.26), (-e, h + 0.26)],
            x - 0.025,
            x + 0.025,
            m,
            'yz',
        )
    k = (28, 14, 6)[mk.lod]  # the cloth lies on the rafters and hangs between them
    vs = [
        (-w / 2 + w * i / k, y, h + 0.268 - 0.075 * abs(math.sin(math.pi * (n - 1) * i / k)) * (1 if near else 0.5))
        for y in (-d / 2, d / 2)
        for i in range(k + 1)
    ]
    mk.add(vs, [(i, i + 1, k + 2 + i, k + 1 + i) for i in range(k)], M['sail'][seed % 3], closed=False, smooth=True)
    if mk.lod < 2:
        mk.lathe(
            [(0.21, 0), (0.21, 0.015), (0.05, 0.035), (0.028, 0.06), (0.028, 0.69), (0.06, 0.70)],
            0,
            0,
            M['frame'][1],
            14,
        )
        mk.lathe([(0.38, 0.70), (0.40, 0.705), (0.402, 0.72), (0.395, 0.73)], 0, 0, m, 22)
        for a in (0.5, 3.4):
            t = type(mk)(mk.lod)
            garden_chair(t, M, M['frame'][1], M['cloth'][seed % 5], m)
            mk.merge(t, (0.72 * math.cos(a), 0.72 * math.sin(a), 0), a - math.pi / 2)


@kit
def clothesline(mk: Mesh, M: dict, w: float = 3.2, seed: int = 0) -> None:
    if mk.lod == 2 and not mk.mid:
        return
    for s in (-1, 1) if not mk.mid else ():
        mk.tube([(s * w / 2, 0, 0), (s * w / 2, 0, 1.95)], 0.022, M['steel'], 6)
        mk.tube([(s * w / 2, -0.45, 1.9), (s * w / 2, 0.45, 1.9)], 0.018, M['steel'], 6)
    t = type(mk)(mk.lod, mk.mid)
    laundry(t, M, w, seed)
    mk.merge(t, (0, -0.32, 1.9))


@kit
def skylight(mk: Mesh, M: dict) -> None:
    mk.box(-0.65, 0.65, -0.45, 0.45, 0, 0.32, M['cornice'], 0.01)
    mk.prism([(-0.5, 0.32), (0.5, 0.32), (0, 0.66)], -0.68, 0.68, M['rail_glass'], 'yz')
    for i in range(5 if mk.lod == 0 else 0):
        x = -0.68 + 1.36 * i / 4
        mk.sweep([(x, 0.5, 0.32), (x, 0, 0.66), (x, -0.5, 0.32)], SQ(0.014), M['steel'], normal=(1, 0, 0))


@kit
def antenna(mk: Mesh, M: dict) -> None:
    """television aerial on a pole"""
    if mk.lod == 2:
        return
    m = M['steel']
    mk.tube([(0, 0, 0), (0, 0, 3.0)], 0.02, m, 6)
    for z, l, n in ((2.9, 1.1, 11), (2.35, 0.8, 7)):
        mk.tube([(0, -l * 0.3, z), (0, l * 0.7, z)], 0.010, m, 5)
        for i in range(n if mk.lod == 0 else 4):
            y = -l * 0.3 + l * i / ((n if mk.lod == 0 else 4) - 1)
            r = 0.22 - 0.10 * i / n
            mk.tube([(-r, y, z), (r, y, z)], 0.005, m, 4)
    for a in (0, 2.1, 4.2):
        mk.tube([(0, 0, 1.9), (1.1 * math.cos(a), 1.1 * math.sin(a), 0)], 0.003, m, 3)
    mk.box(-0.15, 0.15, -0.15, 0.15, 0, 0.06, M['concrete'])


@kit
def vent_cowl(mk: Mesh, M: dict) -> None:
    mk.lathe([(0.11, 0), (0.11, 0.7), (0.16, 0.72), (0.20, 0.80), (0.16, 0.92), (0.04, 0.98)], 0, 0, M['steel'], 14)
