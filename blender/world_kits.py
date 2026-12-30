"""Facade and roof pieces of the building families in scripts/families.py, built with meshkit.
Origin on the wall plane, +X along the wall, +Y outwards, +Z up (roof pieces: on the roof, centred)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random
from facade_kits import P3, outline

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def bars(
    mk: Mesh,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    n: int,
    t: float,
    m: bpy.types.Material,
    vertical: bool = True,
) -> None:
    """n thin bars spread over a rectangle"""
    for i in range(n):
        if vertical:
            x = x0 + (x1 - x0) * i / max(n - 1, 1)
            mk.box(x - t / 2, x + t / 2, y0, y1, z0, z1, m)
        else:
            z = z0 + (z1 - z0) * i / max(n - 1, 1)
            mk.box(x0, x1, y0, y1, z - t / 2, z + t / 2, m)


# ======================================================================== city blocks
@kit
def fire_escape(mk: Mesh, M: dict, n: int = 4, H: float = 3.6, w: float = 2.8) -> None:
    """iron platforms joined by stairs, z 0 = floor of the first upper storey"""
    ir = M['iron']
    d = 1.15
    a = w / 2
    for f in range(n):
        z = f * H - 0.06
        mk.box(-a, a, 0.02, d, z - 0.05, z, ir)
        if mk.lod == 0:
            bars(mk, -a, a, 0.02, d, z, z + 0.012, 24, 0.02, ir)
        for x in (-a, a):
            mk.box(x - 0.02, x + 0.02, 0.02, d, z - 0.02, z + 0.02, ir)
            mk.tube([(x, 0.04, z - 0.75), (x, d - 0.1, z - 0.06)], 0.018, ir, 4)
        for q in (0.5, 1.0):
            mk.tube([(-a, 0.03, z + q), (-a, d, z + q), (a, d, z + q), (a, 0.03, z + q)], 0.014, ir, 4)
        if mk.lod < 2:
            k = 16 if mk.lod == 0 else 6
            for i in range(k + 1):
                x = -a + w * i / k
                mk.box(x - 0.007, x + 0.007, d - 0.007, d + 0.007, z, z + 1.0, ir)
        if f < n - 1:  # stair in front of the wall, between two platforms
            s = 1 if f % 2 else -1
            x0, x1 = -s * (a - 0.35), s * (a - 0.55)
            for y in (0.42, 0.98):
                mk.tube([(x0, y, z), (x1, y, z + H)], 0.022, ir, 4)
            k = 13 if mk.lod == 0 else 6
            for i in range(1, k):
                x, zz = x0 + (x1 - x0) * i / k, z + H * i / k
                mk.box(x - 0.10, x + 0.10, 0.42, 0.98, zz - 0.012, zz + 0.012, ir)
            mk.tube([(x0, 0.98, z + 0.9), (x1, 0.98, z + H + 0.9)], 0.012, ir, 4)
    x = a - 0.3
    for q in (-0.2, 0.2):  # drop ladder
        mk.box(x + q - 0.015, x + q + 0.015, d - 0.12, d - 0.09, -1.75, 0.0, ir)
    for i in range(6):
        mk.box(x - 0.2, x + 0.2, d - 0.115, d - 0.095, -1.6 + i * 0.3, -1.57 + i * 0.3, ir)


@kit
def canopy(mk: Mesh, M: dict, w: float = 2.4, d: float = 1.3, st: int = 0) -> None:
    """entrance canopy: 0 steel and glass on rods, 1 flat slab, 2 big lobby canopy"""
    if st == 0:
        f = M['metal_trim']
        for x in (-w / 2, w / 2 - 0.06, -0.03):
            mk.box(x, x + 0.06, 0.0, d, -0.04, 0.04, f)
        mk.box(-w / 2, w / 2, d - 0.06, d, -0.07, 0.07, f, 0.008)
        mk.box(-w / 2, w / 2, 0.02, d - 0.05, 0.035, 0.05, M['rail_glass'])
        for x in (-w / 2 + 0.03, w / 2 - 0.03):
            mk.tube([(x, 0.02, 1.0), (x, d - 0.15, 0.04)], 0.012, f, 5)
            mk.box(x - 0.06, x + 0.06, 0, 0.02, 0.92, 1.08, f)
    else:
        m = M['metal_trim'] if st == 1 else M['skin_metal'][1]
        t = 0.16 if st == 1 else 0.34
        mk.box(-w / 2, w / 2, 0, d, 0, t, m, 0.015)
        mk.box(-w / 2 + 0.08, w / 2 - 0.08, 0.05, d - 0.08, -0.012, 0, M['soffit'])
        k = max(2, round(w / 1.4))
        for i in range(k):
            mk.lathe([(0.07, -0.02), (0.07, -0.008)], -w / 2 + w * (i + 0.5) / k, d * 0.55, M['bulb'], 10)
        if st == 2:
            for x in (-w / 2 + 0.4, w / 2 - 0.4):
                mk.lathe([(0.11, -3.7), (0.11, 0)], x, d - 0.45, M['skin_metal'][1], 14)


@kit
def glass_rail(mk: Mesh, M: dict, L: float = 1.5) -> None:
    if mk.lod < 2:
        mk.box(-L / 2 + 0.02, L / 2 - 0.02, -0.008, 0.008, 0.06, 0.98, M['rail_glass'])
    mk.box(-L / 2, L / 2, -0.025, 0.025, 0.98, 1.02, M['steel'])
    mk.box(-L / 2, L / 2, -0.03, 0.03, 0, 0.06, M['alu_dark'])


@kit
def slat_panel(mk: Mesh, M: dict, w: float = 0.6, h: float = 2.0) -> None:
    """wooden slats beside a window"""
    mk.box(-w / 2, w / 2, 0, 0.015, 0, h, M['plastic_dark'])
    n = max(3, round(w / 0.085)) if mk.lod < 2 else 1
    for i in range(n):
        x = -w / 2 + w * (i + 0.5) / n
        q = 0.026 if n > 1 else w / 2
        mk.box(x - q, x + q, 0.015, 0.05, 0, h, M['deck'])


@kit
def wall_lamp(mk: Mesh, M: dict) -> None:
    f = M['metal_trim']
    mk.box(-0.05, 0.05, 0, 0.03, -0.10, 0.10, f, 0.006)
    mk.tube([(0, 0.03, 0.05), (0, 0.16, 0.10), (0, 0.22, 0.06)], 0.012, f, 6)
    mk.lathe([(0.02, 0.06), (0.10, -0.02), (0.105, -0.04), (0.09, -0.04)], 0, 0.22, f, 14)
    mk.lathe([(0.035, -0.07), (0.045, -0.045), (0.03, -0.02)], 0, 0.22, M['bulb'], 10)


@kit
def wall_sign(mk: Mesh, M: dict, text: str = '', h: float = 1.0, w: float = 8.0, frame: float = 0) -> None:
    """company name in raised letters, optionally on a frame standing on the parapet"""
    q = M['letters']
    if frame:
        f = M['metal_trim']
        W = min(w, h * 0.82 * len(text) * 0.72)
        for z in (0.12, 0.12 + h * 0.9):
            mk.box(-W / 2 - 0.2, W / 2 + 0.2, -0.03, 0.0, z - 0.03, z + 0.03, f)
        k = max(2, round(W / 1.6))
        for i in range(k + 1):
            x = -W / 2 + W * i / k
            mk.box(x - 0.025, x + 0.025, -0.05, -0.01, 0, h + 0.1, f)
            mk.tube([(x, -0.03, h * 0.9), (x, -0.7, 0)], 0.02, f, 4)
        mk.text(text, h, q, 0, 0.02, 0.12 + h * 0.45, 0.07, w)
    else:
        mk.text(text, h, q, 0, 0, h / 2, 0.06, w)


@kit
def tile_coping(mk: Mesh, M: dict) -> None:
    """short row of barrel tiles on a parapet, 0.5 m"""
    for i in range(2 if mk.lod < 2 else 1):
        x = -0.125 + 0.25 * i if mk.lod < 2 else 0
        n = 6 if mk.lod == 0 else 3
        P = (
            [(x + 0.125 * math.cos(math.pi * k / n), 0.02 + 0.085 * math.sin(math.pi * k / n)) for k in range(n + 1)]
            if mk.lod < 2
            else [(0.25, 0), (0.25, 0.08), (-0.25, 0.08), (-0.25, 0)]
        )
        mk.prism(P, -0.36, 0.11, M['tile'][0])


@kit
def terrace(
    mk: Mesh, M: dict, w: float = 3.7, d: float = 1.75, H: float = 3.0, glass: float = 1, acc: int = 0, last: float = 0
) -> None:
    """one bay of a hotel terrace: slab, partition walls, railing"""
    s = M['cornice']
    t = 0.09
    mk.box(-w / 2, w / 2, 0, d, -0.20, 0.0, s, 0.01)
    mk.box(-w / 2 + t, w / 2 - t, 0.02, d - 0.12, 0, 0.022, M['top'][0])
    for x in [-w / 2 + t / 2] + ([w / 2 - t / 2] if last else []):
        mk.prism(
            [(0, 0), (d * 0.98, 0), (d * 0.98, 1.05), (d * 0.62, H - 0.22), (0, H - 0.22)],
            x - t / 2,
            x + t / 2,
            [M['wall'][30], M['wall'][33], M['wall'][35], M['wall'][30], M['wall'][34], M['wall'][30]][acc],
            'yz',
        )
    y = d - 0.08
    if glass:
        mk.box(-w / 2 + t, w / 2 - t, y - 0.008, y + 0.008, 0.08, 0.98, M['rail_glass'])
        mk.box(-w / 2 + t, w / 2 - t, y - 0.025, y + 0.025, 0.98, 1.02, M['steel'])
        mk.box(-w / 2 + t, w / 2 - t, y - 0.02, y + 0.02, 0.02, 0.07, M['steel'])
    else:
        f = M['frame'][0]
        mk.box(-w / 2 + t, w / 2 - t, y - 0.025, y + 0.025, 0.97, 1.02, f)
        bars(
            mk,
            -w / 2 + t + 0.06,
            w / 2 - t - 0.06,
            y - 0.01,
            y + 0.01,
            0.02,
            0.98,
            round((w - 0.3) / (0.12 if mk.lod == 0 else 0.4)),
            0.018,
            f,
        )


@kit
def terrace_set(mk: Mesh, M: dict, c: int = 0) -> None:
    """a round metal table and two chairs, a cushion on one of them"""
    f = M['frame'][0]
    n = 20 if mk.lod == 0 else 10
    if mk.lod == 2:
        mk.lathe([(0.29, 0.68), (0.29, 0.71)], 0, 0, f, 8, smooth=False)
        mk.box(-0.03, 0.03, -0.03, 0.03, 0, 0.68, f)
        for s in (-1, 1):
            mk.box(s * 0.42, s * 0.84, -0.21, 0.21, 0.40, 0.45, f)
            mk.box(s * 0.80, s * 0.85, -0.21, 0.21, 0.45, 0.84, f)
        return
    mk.lathe([(0.28, 0.690), (0.300, 0.692), (0.304, 0.702), (0.300, 0.712), (0.28, 0.714)], 0, 0, f, n)
    mk.tube([(0, 0, 0.30), (0, 0, 0.69)], 0.018, f, 8)
    for k in range(3):
        a = k * math.tau / 3 + 0.5
        ca, sa = math.cos(a), math.sin(a)
        mk.tube(
            [
                (0.0, 0.0, 0.34),
                (0.05 * ca, 0.05 * sa, 0.22),
                (0.16 * ca, 0.16 * sa, 0.10),
                (0.24 * ca, 0.24 * sa, 0.012),
            ],
            0.011,
            f,
            6,
        )
    for s in (-1, 1):
        t = type(mk)(mk.lod)
        garden_chair(t, M, f, M['cloth'][c] if s > 0 else None)
        mk.merge(t, (s * 0.60, 0, 0), -s * math.pi / 2 + s * 0.12)


# ======================================================================== office towers
def garden_chair(
    mk: Mesh,
    M: dict,
    f: bpy.types.Material,
    cushion: bpy.types.Material | None = None,
    slats: bpy.types.Material | None = None,
) -> None:
    """folding chair of bent tube with slats, looking to -Y (towards its table)... its back at +Y"""
    slats = slats or f
    near = mk.lod == 0
    for s in (-1, 1):
        x = s * 0.20
        mk.tube(
            [(x, -0.23, 0.012), (x, -0.19, 0.10), (x, 0.03, 0.43), (x, 0.17, 0.62), (x, 0.215, 0.72), (x, 0.235, 0.86)],
            0.0105,
            f,
            7,
        )
        mk.tube(
            [(x * 0.92, 0.25, 0.012), (x * 0.92, 0.20, 0.10), (x * 0.92, -0.10, 0.425), (x * 0.92, -0.205, 0.432)],
            0.0105,
            f,
            7,
        )
    mk.tube([(-0.20, 0.235, 0.86), (-0.17, 0.24, 0.885), (0.17, 0.24, 0.885), (0.20, 0.235, 0.86)], 0.0105, f, 7)
    mk.tube([(-0.20, -0.21, 0.05), (0.20, -0.21, 0.05)], 0.008, f, 5)
    mk.tube([(-0.185, 0.225, 0.05), (0.185, 0.225, 0.05)], 0.008, f, 5)
    n = 8 if near else 4
    mk.turned = True
    for i in range(n):
        y = -0.205 + 0.40 * i / n
        mk.box(-0.215, 0.215, y, y + 0.40 / n - 0.010, 0.434, 0.446, slats, 0.003)
    for i in range(3 if near else 2):
        z = (0.60, 0.69, 0.78)[i] if near else (0.62, 0.76)[i]
        y = 0.165 + (z - 0.60) * 0.30
        g = 0.070 if near else 0.11
        mk.prism(
            [(y - 0.006, z), (y + 0.006, z - 0.002), (y + 0.006 + g * 0.28, z + g), (y - 0.006 + g * 0.28, z + g)],
            -0.205,
            0.205,
            slats,
            'yz',
        )
    mk.turned = False
    if cushion:
        mk.pad(-0.20, 0.20, -0.20, 0.18, 0.446, 0.490, 0.05, cushion, 0.018)


@kit
def curtain(mk: Mesh, M: dict, h: float = 3.8, st: str = 'glass', i: int = 0, tint: int = 0, top: float = 0) -> None:
    """3 m module of a curtain wall: vision glass with the office behind it, spandrel, mullions"""
    sp = M['spandrel'][tint % 4]
    mt = M['skin_metal'][{'glass': 0, 'fins': 1, 'bands': 3, 'grid': 2}[st] if tint < 4 else tint - 4]
    sill, y = {'glass': 0.55, 'fins': 0.55, 'bands': 1.05, 'grid': 0.35}[st], 0.10
    if mk.lod == 2:
        mk.card((1.5, y, sill), (-1.5, y, sill), (-1.5, y, h), (1.5, y, h), M['office'][i])
        mk.box(-1.5, 1.5, 0, y, 0, sill, sp if st != 'bands' else mt)
        return
    px = [(-1.5, 0), (0, 1.5)] if st in ('glass', 'fins') else [(-1.5, 1.5)]
    for a, b in px:
        u0, u1 = 0.5 - b / 3, 0.5 - a / 3
        mk.card(
            (b, y - 0.02, sill), (a, y - 0.02, sill), (a, y - 0.02, h), (b, y - 0.02, h), M['office'][i], (u0, 0, u1, 1)
        )
    if st == 'grid':  # deep stone frame
        s = M['wall'][31] if tint % 2 else M['wall'][29]
        for x in (-1.5, 1.14):
            mk.box(x, x + 0.36, 0, 0.46, 0, h, s, 0.02)
        mk.box(-1.14, 1.14, 0, 0.42, 0, sill, s, 0.02)
        for x in (-0.38, 0.38):
            mk.box(x - 0.025, x + 0.025, y - 0.02, y + 0.06, sill, h, mt)
        return
    if st == 'bands':  # projecting light bands
        mk.box(-1.5, 1.5, 0, 0.34, 0, sill - 0.02, mt)
        mk.box(-1.5, 1.5, 0, 0.37, sill - 0.02, sill + 0.03, M['skin_metal'][1])
        for x in (-1.5, 0):
            mk.box(x - 0.02, x + 0.02, y - 0.02, y + 0.05, sill, h, M['skin_metal'][0])
        return
    mk.box(-1.5, 1.5, 0, y - 0.015, 0, sill, sp)
    for z in (0, sill):
        mk.box(-1.5, 1.5, y - 0.03, y + 0.03, z - 0.025 if z else 0, z + 0.025, mt)
    if mk.lod == 0 and st == 'glass':
        mk.box(-1.5, 1.5, y - 0.03, y + 0.02, 2.75, 2.785, mt)
    for x in (-1.5, 0):
        if st == 'fins':
            mk.box(x - 0.03, x + 0.03, y - 0.03, 0.52 if x else 0.34, 0, h, M['skin_metal'][1])
        else:
            mk.box(x - 0.03, x + 0.03, y - 0.03, y + 0.07, 0, h, mt)


@kit
def lobby(mk: Mesh, M: dict, h: float = 7.6, door: float = 0, i: int = 0) -> None:
    """3 m module of a double-height ground floor"""
    f = M['skin_metal'][0]
    y = 0.06
    if mk.lod == 2:
        mk.card((1.5, y, 0.1), (-1.5, y, 0.1), (-1.5, y, h - 0.5), (1.5, y, h - 0.5), M['display'][i % 6])
        mk.box(-1.5, 1.5, 0, 0.3, h - 0.5, h, M['skin_metal'][1])
        return
    mk.card((1.5, y, 0.1), (-1.5, y, 0.1), (-1.5, y, 3.5), (1.5, y, 3.5), M['display'][i % 6])
    mk.card((1.5, y, 3.5), (-1.5, y, 3.5), (-1.5, y, h - 0.5), (1.5, y, h - 0.5), M['office'][i % 6])
    mk.box(-1.5, 1.5, 0, 0.34, h - 0.5, h, M['skin_metal'][1], 0.01)
    mk.box(-1.5, 1.5, 0, 0.14, -0.6, 0.12, M['dado'][5])
    mk.box(-1.72, -1.28, 0, 0.30, 0.0, h - 0.5, M['dado'][5], 0.02)
    for z in (2.6, 3.5, 5.3):
        mk.box(-1.28, 1.5, y, y + 0.07, z - 0.03, z + 0.03, f)
    mk.box(0.07, 0.13, y, y + 0.09, 0.12, h - 0.5, f)
    if door:
        for x in (-0.95, -0.12, 0.3, 1.15):
            mk.box(x - 0.03, x + 0.03, y, y + 0.10, 0.12, 2.6, f)
        for x in (-0.2, 0.38):
            mk.tube([(x, y + 0.15, 0.9), (x, y + 0.15, 1.7)], 0.016, M['steel'], 6)


@kit
def corner_post(mk: Mesh, M: dict, h: float = 30.0, st: str = 'glass') -> None:
    m = {'glass': M['skin_metal'][0], 'fins': M['skin_metal'][1], 'bands': M['skin_metal'][3], 'grid': M['wall'][29]}[
        st
    ]
    q = {'glass': 0.14, 'fins': 0.22, 'bands': 0.36, 'grid': 0.46}[st]
    mk.box(-q, 0.04, -0.04, q, 0, h, m, 0.015)


@kit
def crown(mk: Mesh, M: dict, st: int = 0, tint: int = 0) -> None:
    """3 m of the screen that hides the machines on top of a tower"""
    m = M['skin_metal'][[0, 1, 3, 2][st]]
    mk.box(-1.5, 1.5, -0.32, 0.14, 1.55, 1.75, m)
    if st == 0:
        mk.box(-1.5, 1.5, 0.02, 0.06, 0, 1.55, M['spandrel'][tint % 4])
        for x in (-1.5, 0):
            mk.box(x - 0.03, x + 0.03, 0.0, 0.14, 0, 1.55, m)
    elif st == 1:
        n = 10 if mk.lod == 0 else 5 if mk.lod == 1 else 2
        for i in range(n):
            x = -1.5 + 3 * (i + 0.5) / n
            mk.box(x - 0.03, x + 0.03, 0.0, 0.34, 0, 2.9, M['skin_metal'][1])
        mk.box(-1.5, 1.5, 0.02, 0.10, 2.75, 2.9, M['skin_metal'][1])
    else:
        n = 9 if mk.lod == 0 else 3
        for i in range(n):
            z = 0.1 + 1.4 * i / n
            mk.prism([(0.02, z), (0.14, z + 0.02), (0.14, z + 0.04), (0.02, z + 0.10)], -1.5, 1.5, m, 'yz')


# ======================================================================== houses
@kit
def gutter(mk: Mesh, M: dict, L: float = 2.0, p: float = 0.7, o: float = 0.45, st: str = 'frame:0') -> None:
    """gutter and fascia under an eave (roof overhang o, slope p)"""
    k, _, i = st.partition(':')
    m = M[k][int(i)] if i else M[k]
    z = -o * p
    if mk.lod == 2:
        mk.box(-L / 2, L / 2, o, o + 0.02, z - 0.12, z + 0.04, m)
        return
    mk.box(-L / 2, L / 2, o, o + 0.022, z - 0.13, z + 0.045, m)
    g = (
        M['alu_dark']
        if k == 'steel'
        else M['pipe']
        if k == 'stone'
        else M['frame'][0]
        if st == 'frame:0'
        else M['alu_dark']
    )
    n = 5 if mk.lod == 0 else 3
    c = (o + 0.087, z + 0.02)
    out = [(c[0] - 0.062 * math.cos(math.pi * i / n), c[1] - 0.07 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    ins = [(c[0] + 0.052 * math.cos(math.pi * i / n), c[1] - 0.058 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    mk.prism(out + ins, -L / 2, L / 2, g, 'yz')


@kit
def rake(
    mk: Mesh,
    M: dict,
    w: float = 8.0,
    p: float = 0.7,
    o: float = 0.4,
    eo: float = 0.45,
    tile: int = 2,
    board: str = 'frame:0',
) -> None:
    """the roof carried over a gable: two sloping slabs with a barge board. z 0 = eaves height"""
    k, _, i = board.partition(':')
    m = M[k][int(i)] if i else M[k]
    a, h = w / 2, w / 2 * p

    def top(x):
        return 0.06 + (a - abs(x)) * p

    q = math.sqrt(1 + p * p)
    th = (0.10 if tile != 5 else 0.26) * q
    for s in (-1, 1):
        e = s * (a + eo)
        mk.prism(
            [(e, top(e) + 0.012), (0, h + 0.072), (0, h + 0.072 - th), (e, top(e) + 0.012 - th)],
            -0.12,
            o,
            M['tile'][tile] if tile < 7 else M['tile'][0],
        )
        if mk.lod < 2 and board != 'steel':
            b = 0.17 * q
            mk.prism(
                [(e, top(e) - 0.03), (0, h + 0.03), (0, h + 0.03 - b), (e, top(e) - 0.03 - b)], o - 0.045, o + 0.012, m
            )
            if board in ('rafter', 'timber'):  # purlin ends under the overhang
                for f in (0.0, 0.5, 0.92):
                    x = s * a * f
                    z = top(x) - th - 0.02
                    mk.box(x - 0.06, x + 0.06, -0.05, o - 0.05, z - 0.16, z, M['timber'], 0.008)


@kit
def gable_window(mk: Mesh, M: dict, st: int = 0, fr: int = 0) -> None:
    """0 round louvred vent, 1 small casement, 2 hatch or loft door"""
    f = M['frame'][fr if fr < 5 else 0]
    w = M['frame'][0]
    if st == 0:
        mk.lathe([(0.36, 0), (0.36, 0.05), (0.27, 0.05), (0.27, 0.02)], 0, 0, w, 22, z=0, axis='y', smooth=False)
        mk.lathe([(0.27, 0), (0.27, 0.015)], 0, 0, M['plastic_dark'], 18, axis='y', smooth=False)
        if mk.lod == 0:
            for i in range(-3, 4):
                z = i * 0.075
                a = math.sqrt(0.27**2 - z * z)
                mk.box(-a, a, 0.012, 0.04, z - 0.02, z + 0.02, w)
    elif st == 1:
        mk.card((0.36, 0.02, -0.5), (-0.36, 0.02, -0.5), (-0.36, 0.02, 0.5), (0.36, 0.02, 0.5), M['pane'][3])
        for a, b, c, d in (
            (-0.44, -0.36, -0.58, 0.58),
            (0.36, 0.44, -0.58, 0.58),
            (-0.36, 0.36, 0.5, 0.58),
            (-0.36, 0.36, -0.58, -0.5),
            (-0.02, 0.02, -0.5, 0.5),
            (-0.36, 0.36, 0.10, 0.13),
        ):
            mk.box(a, b, 0, 0.055, c, d, f if (a > -0.1 and b < 0.1) or c == 0.10 else w if fr == 0 else f)
        mk.box(-0.5, 0.5, 0, 0.10, -0.63, -0.58, w if fr == 0 else M['stone'])
    else:
        for a, b, c, d in (
            (-0.48, -0.40, -0.6, 0.6),
            (0.40, 0.48, -0.6, 0.6),
            (-0.48, 0.48, 0.6, 0.68),
            (-0.48, 0.48, -0.68, -0.6),
        ):
            mk.box(a, b, 0, 0.05, c, d, w)
        n = 6 if mk.lod == 0 else 2
        for i in range(n):
            x = -0.40 + 0.8 * i / n
            mk.box(x + 0.005, x + 0.8 / n - 0.005, 0, 0.03, -0.6, 0.6, M['fence_wood'][2])
        mk.tube([(-0.38, 0.038, -0.55), (0.38, 0.038, 0.55)], 0.022, w, 4)


@kit
def house_door(mk: Mesh, M: dict, w: float = 1.1, h: float = 2.15, c: int = 0, num: int = 1) -> None:
    """front door with side light, letter plate, number and a mat"""
    y = -0.12
    m, f = M['door_col'][c], M['frame'][0]
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-0.06, 0), (-0.06, 0.10), (0, 0.10)], f)
    for a, b, t in ((-w / 2 - 0.11, -w / 2, 0.03), (w / 2, w / 2 + 0.11, 0.03)):
        mk.box(a, b, 0, t, 0, h + 0.02, f)
    mk.box(-w / 2 - 0.16, w / 2 + 0.16, 0, 0.06, h, h + 0.15, f, 0.01)
    mk.box(-w / 2, w / 2, -0.12, 0.10, -0.10, 0.02, M['granite'])
    mk.box(-w / 2 + 0.06, w / 2 - 0.06, y + 0.02, y + 0.065, 0.02, h - 0.06, m)
    W = w - 0.12
    if mk.lod < 2:
        for x0, x1, z0, z1 in (
            (-0.36, -0.05, 0.22, 0.85),
            (0.05, 0.36, 0.22, 0.85),
            (-0.36, -0.05, 0.98, 1.45),
            (0.05, 0.36, 0.98, 1.45),
        ):
            mk.box(x0 * W, x1 * W, y + 0.06, y + 0.078, z0, z1, m, 0.014)
        mk.card(
            (0.36 * W, y + 0.068, 1.58),
            (-0.36 * W, y + 0.068, 1.58),
            (-0.36 * W, y + 0.068, h - 0.2),
            (0.36 * W, y + 0.068, h - 0.2),
            M['pane'][1],
        )
        for x in (-0.12 * W, 0.12 * W):
            mk.box(x - 0.01, x + 0.01, y + 0.06, y + 0.08, 1.58, h - 0.2, m)
        mk.box(-0.13, 0.13, y + 0.066, y + 0.076, 0.90, 0.95, M['brass'])
        mk.lathe(
            [(0.012, 0), (0.03, 0.03), (0.026, 0.055), (0.0, 0.06)],
            w / 2 - 0.14,
            y + 0.065,
            M['brass'],
            10,
            z=1.04,
            axis='y',
        )
    if mk.lod == 0:
        mk.text(str(num), 0.14, M['brass'], w / 2 + 0.28, 0, 1.75, 0.012)
        mk.box(-0.38, 0.38, 0.14, 0.62, 0.0, 0.018, M['straw'])


@kit
def porch(mk: Mesh, M: dict, w: float = 2.6, d: float = 1.55, h: float = 2.65, tile: int = 2) -> None:
    """small gabled porch on two posts with a step"""
    f = M['frame'][0]
    a = w / 2
    t = M['tile'][tile] if tile < 7 else M['tile'][2]
    mk.box(-a, a, 0, d, -0.45, -0.02, M['g_drive'], 0.012)
    for x in (-a + 0.12, a - 0.12):
        mk.box(x - 0.08, x + 0.08, d - 0.22, d - 0.06, 0, 0.85, M['wall'][28])
        mk.box(x - 0.06, x + 0.06, d - 0.20, d - 0.08, 0.85, h, f, 0.008)
        mk.box(x - 0.09, x + 0.09, d - 0.23, d - 0.05, h - 0.12, h, f)
    mk.box(-a, a, d - 0.24, d - 0.04, h, h + 0.18, f)
    mk.box(-a, -a + 0.12, 0, d - 0.1, h, h + 0.18, f)
    mk.box(a - 0.12, a, 0, d - 0.1, h, h + 0.18, f)
    p = 0.62
    e = a + 0.20
    R = h + 0.18 + a * p
    mk.prism([(-a, h + 0.18), (a, h + 0.18), (0, R)], d - 0.16, d - 0.10, f)
    for s in (-1, 1):
        mk.prism([(s * e, h + 0.18 - 0.20 * p), (0, R), (0, R + 0.10), (s * e, h + 0.28 - 0.20 * p)], 0, d + 0.14, t)
        mk.prism(
            [(s * e, h + 0.10 - 0.20 * p), (0, R - 0.06), (0, R + 0.06), (s * e, h + 0.24 - 0.20 * p)],
            d + 0.10,
            d + 0.155,
            f,
        )
    mk.lathe([(0.05, h - 0.22), (0.075, h - 0.10), (0.03, h - 0.02)], 0, d * 0.5, M['bulb'], 10)


# ======================================================================== village, old town
@kit
def lintel(mk: Mesh, M: dict, w: float = 1.0, st: str = 'wood') -> None:
    """a beam of wood, or flat stones, above an opening"""
    if st == 'wood':
        mk.box(-w / 2 - 0.20, w / 2 + 0.20, -0.06, 0.035, 0.0, 0.20, M['timber'], 0.012)
    else:
        n = 5
        e = 0.16
        for i in range(n):
            a, b = -w / 2 - e + (w + 2 * e) * i / n, -w / 2 - e + (w + 2 * e) * (i + 1) / n
            mk.box(
                a + 0.006,
                b - 0.006,
                -0.06,
                0.03 + (0.02 if i == 2 else 0),
                0,
                0.25 + (0.05 if i == 2 else 0),
                M['stone'],
                0.010,
            )


@kit
def plank_door(mk: Mesh, M: dict, w: float = 1.0, h: float = 2.0, c: int = 0, num: int = 1) -> None:
    """boarded cottage door with strap hinges, two-part like a stable door"""
    y = -0.24
    m = M['door_col'][c] if c != 3 else M['fence_wood'][0]
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-0.08, 0), (-0.08, 0.10), (0, 0.10)], M['timber'])
    mk.box(-w / 2 - 0.1, w / 2 + 0.1, -0.24, 0.16, -0.35, 0.015, M['granite'], 0.015)
    n = 6 if mk.lod == 0 else 1
    for z0, z1 in ((0.02, 1.08), (1.10, h - 0.08)):
        for i in range(n):
            x = -w / 2 + 0.08 + (w - 0.16) * i / n
            mk.box(x + 0.004, x + (w - 0.16) / n - 0.004, y + 0.03, y + 0.07, z0, z1, m, 0.006)
    if mk.lod < 2:
        for z in (0.3, 0.85, 1.3, 1.75):
            mk.box(-w / 2 + 0.08, w / 2 - 0.28, y + 0.07, y + 0.08, z, z + 0.045, M['iron'])
        mk.lathe([(0.05, 0), (0.05, 0.008)], w / 2 - 0.17, y + 0.07, M['iron'], 10, z=1.02, axis='y')
        mk.tube([(w / 2 - 0.17, y + 0.10, 0.96), (w / 2 - 0.17, y + 0.10, 1.08)], 0.012, M['iron'], 5)
    if mk.lod == 0:
        mk.box(w / 2 + 0.20, w / 2 + 0.42, 0, 0.02, 1.6, 1.76, M['letters'], 0.003)
        mk.text(str(num), 0.11, M['iron'], w / 2 + 0.31, 0.02, 1.68, 0.004)


@kit
def door_hood(mk: Mesh, M: dict, w: float = 1.6, tile: int = 3) -> None:
    t = M['tile'][tile] if tile < 7 else M['tile'][3]
    mk.prism([(0, 0.42), (0.72, 0.0), (0.72, 0.07), (0, 0.50)], -w / 2, w / 2, t, 'yz')
    mk.prism([(0, 0.40), (0.70, -0.02), (0.70, -0.07), (0, 0.33)], -w / 2 + 0.05, w / 2 - 0.05, M['timber'], 'yz')
    for x in (-w / 2 + 0.12, w / 2 - 0.18):
        mk.box(x, x + 0.06, 0, 0.06, -0.38, 0.33, M['timber'])
        mk.prism(
            [(0.06, -0.34), (0.55, 0.0), (0.55, 0.06), (0.45, 0.06), (0.06, -0.20)], x, x + 0.06, M['timber'], 'yz'
        )


@kit
def ivy(mk, M, w=1.7, h=3.4, seed=0, flower=0):
    """climber on a wall: branching stems, and a thick coat of leaves that thins out towards its edge"""
    from nature_kits import cell

    rnd = random.Random(seed + 91)
    top = [rnd.uniform(0.62, 1.0) for _ in range(9)]
    near = mk.lod == 0

    def edge(u):
        return (lambda q: top[int(q)] * (1 - q % 1) + top[min(int(q) + 1, 8)] * (q % 1))((u + 0.5) * 7.99) * h

    if mk.lod < 2:
        for i in range(6 if near else 3):
            u = 0.0
            g = (i + 0.5) / (6 if near else 3) - 0.5
            P = [(rnd.uniform(-0.08, 0.08), 0.025, 0)]
            for k in range(1, 7):
                u = g * k / 6 + rnd.uniform(-0.03, 0.03)
                P.append((max(-0.47, min(0.47, u)) * w, 0.025, edge(u) * 0.92 * k / 6))
            mk.tube(P, 0.020 - 0.002 * i, M['bark_world']['oak'], 5)
    n = int({0: 400, 1: 84, 2: 17}[mk.lod] * w * h / 3)
    s0 = {0: 0.21, 1: 0.42, 2: 0.90}[mk.lod]
    for i in range(n):
        u = rnd.uniform(-0.5, 0.5)
        t = edge(u)
        z = 0.04 + (t - 0.06) * rnd.random() ** 0.85
        x = u * w * (0.62 + 0.38 * min(1, z / h * 1.6))
        thin = min(1, (t - z) / 0.35 + 0.35)
        y = rnd.uniform(0.035, 0.05 + 0.11 * thin)
        s = s0 * rnd.uniform(0.75, 1.25) * (0.7 + 0.3 * thin)
        a = rnd.uniform(-1.6, 1.6)
        k = rnd.uniform(-0.5, 0.5)
        c, q = math.cos(a) * s / 2, math.sin(a) * s / 2

        def P(p, r):
            return (
                max(-w / 2, min(w / 2, x + p * c - r * q)),
                max(0.012, y + k * s * r * 0.5 + p * 0.2 * s),
                max(0.01, z + p * q + r * c),
            )

        f = flower and rnd.random() < 0.30

        def m(p, r):
            return (lambda v: tuple(o / math.sqrt(sum(e * e for e in v)) for o in v))(
                (p * 0.45 + rnd.uniform(-0.25, 0.25), 1.0, 0.35 + r * 0.35)
            )

        mk.card(
            P(1, -1),
            P(-1, -1),
            P(-1, 1),
            P(1, 1),
            M['geranium'] if f else M['leaf']['hedge'],
            cell(rnd),
            n=[m(1, -1), m(-1, -1), m(-1, 1), m(1, 1)],
        )


@kit
def joist_end(mk: Mesh, M: dict) -> None:
    mk.box(-0.07, 0.07, 0.10, 0.22, 0.02, 0.17, M['timber'], 0.015)


@kit
def timber_bay(mk: Mesh, M: dict, w: float = 2.5, h: float = 2.6, win: list[float] | None = None, st: int = 0) -> None:
    """one bay of half-timbering laid on the render: posts, rails, braces. win: [width, height of the sill, height]"""
    m = M['timber']
    d = 0.055
    q = 0.09

    def B(x0, x1, z0, z1):
        return mk.box(x0, x1, -0.02, d, z0, z1, m, 0.008)

    B(-w / 2, -w / 2 + q, 0, h)
    B(w / 2 - q, w / 2, 0, h)
    B(-w / 2 + q, w / 2 - q, 0, 0.13)
    B(-w / 2 + q, w / 2 - q, h - 0.14, h)

    def brace(x0, z0, x1, z1, t=0.13):
        L = math.hypot(x1 - x0, z1 - z0)
        nx, nz = -(z1 - z0) / L * t / 2, (x1 - x0) / L * t / 2
        mk.prism([(x0 + nx, z0 + nz), (x1 + nx, z1 + nz), (x1 - nx, z1 - nz), (x0 - nx, z0 - nz)], -0.02, d - 0.008, m)

    a = w / 2 - q
    if win:
        ww, s, wh = win
        e = ww / 2
        B(-e - 0.12, -e, 0.13, h - 0.14)
        B(e, e + 0.12, 0.13, h - 0.14)
        B(-a, a, s - 0.15, s - 0.035) if st != 1 else (
            B(-a, -e - 0.12, s - 0.15, s - 0.035),
            B(e + 0.12, a, s - 0.15, s - 0.035),
            B(-e, e, s - 0.15, s - 0.035),
        )
        if s + wh < h - 0.2:
            B(-e, e, s + wh, s + wh + 0.10)
        if a - e - 0.12 > 0.22:
            for k in (-1, 1):
                if st == 0:
                    brace(k * (a - 0.04), 0.16, k * (e + 0.16), s - 0.18) if s > 0.6 else None
                elif st == 1:
                    brace(k * (e + 0.16), 0.16, k * (a - 0.04), s - 0.18) if s > 0.6 else None
                if st != 2:
                    brace(k * (a - 0.04), s + 0.05, k * (e + 0.16), h - 0.20)
        if s > 0.5 and st != 0:  # St Andrew's cross under the window
            brace(-e + 0.04, 0.16, e - 0.04, s - 0.18, 0.09)
            brace(e - 0.04, 0.16, -e + 0.04, s - 0.18, 0.09)
    else:
        B(-a, a, h * 0.45, h * 0.45 + 0.11)
        brace(-a + 0.05, 0.16, a - 0.05, h * 0.44, 0.13)
        brace(-a + 0.05, h - 0.18, a - 0.05, h * 0.45 + 0.14, 0.13)


@kit
def gable_frame(mk: Mesh, M: dict, w: float = 8.0, p: float = 1.2) -> None:
    """half-timbering of a gable"""
    m = M['timber']
    H = w / 2 * p
    d = 0.055

    def y(z):
        return w / 2 * (1 - z / H)

    for f in (0.0, 0.20, 0.42, 0.66):
        z = H * f
        a = y(z + 0.16) - 0.05
        if a > 0.3:
            mk.box(-a, a, -0.02, d, z, z + 0.14, m, 0.008)
    n = max(3, round(w / 1.15))
    for i in range(1, n):
        x = -w / 2 + w * i / n
        top = H * (1 - abs(x) * 2 / w) - 0.16
        if top > 0.4:
            for z0, z1 in (
                (0.14, H * 0.20),
                (H * 0.20 + 0.14, H * 0.42),
                (H * 0.42 + 0.14, H * 0.66),
                (H * 0.66 + 0.14, H),
            ):
                if min(z1, top) - z0 > 0.15 and not (abs(x) < 0.6 and z0 > 0.1 and z0 < H * 0.6):
                    mk.box(x - 0.055, x + 0.055, -0.02, d - 0.008, z0, min(z1, top), m)
    for s in (-1, 1):
        mk.prism(
            [
                (s * w * 0.40, 0.14),
                (s * (w * 0.40 - 0.16), 0.14),
                (s * w * 0.27, H * 0.20),
                (s * (w * 0.27 + 0.13), H * 0.20),
            ],
            -0.02,
            d - 0.012,
            m,
        )


@kit
def louvre(mk: Mesh, M: dict, w: float = 1.1, h: float = 2.9, z: float = 0.0) -> None:
    """sound louvres of a bell opening"""
    mk.prism(outline(w, h, z, 'round', seg=10 if mk.lod == 0 else 6), -0.46, -0.44, M['plastic_dark'])
    n = 11 if mk.lod == 0 else 5
    for i in range(n):
        q = z + 0.1 + (h - w / 2 - 0.1) * i / n
        mk.prism(
            [(-0.40, q + 0.20), (-0.14, q), (-0.11, q + 0.02), (-0.37, q + 0.22)], -w / 2, w / 2, M['timber'], 'yz'
        )
    mk.box(-0.05, 0.05, -0.24, -0.10, z, z + h - 0.05, M['stone'])


@kit
def clock(mk: Mesh, M: dict, r: float = 0.8) -> None:
    """round clock face with its hands and a brass rim"""
    mk.lathe(
        [(r + 0.1, 0), (r + 0.1, 0.06), (r, 0.09), (r, 0.05)], 0, 0, M['brass'], 32 if mk.lod == 0 else 16, axis='y'
    )
    mk.card(
        (r * 0.98, 0.06, -r * 0.98),
        (-r * 0.98, 0.06, -r * 0.98),
        (-r * 0.98, 0.06, r * 0.98),
        (r * 0.98, 0.06, r * 0.98),
        M['clockface'],
    ) if mk.lod == 2 else mk.add(
        [(r * math.cos(k * math.tau / 32), 0.06, r * math.sin(k * math.tau / 32)) for k in range(32)],
        [tuple(reversed(range(32)))],
        M['clockface'],
        uvs=[(0.5 - 0.5 * math.cos(k * math.tau / 32), 0.5 + 0.5 * math.sin(k * math.tau / 32)) for k in range(32)],
        closed=False,
    )
    for a, l, t in ((0.9, 0.5, 0.05), (2.6, 0.74, 0.035)):
        mk.prism(
            [
                (-math.sin(a) * t * r, math.cos(a) * t * r),
                (math.cos(a) * l * r, math.sin(a) * l * r),
                (math.sin(a) * t * r, -math.cos(a) * t * r),
            ],
            0.068,
            0.08,
            M['iron'],
        )


@kit
def stained(mk: Mesh, M: dict, w: float = 1.2, h: float = 4.4, z: float = 2.6, rec: float = 0.35, i: int = 0) -> None:
    """church window: stained glass, stone mullion and tracery"""
    y = -rec + 0.04 if mk.lod < 2 else 0.012
    o = outline(w, h, z, 'round', seg=14 if mk.lod == 0 else 8)
    mk.add(
        P3(o, y),
        [tuple(reversed(range(len(o))))],
        M['stained'][i],
        uvs=[(0.5 - a / w, (q - z) / h) for a, q in o],
        closed=False,
    )
    if mk.lod == 2:
        return
    s = M['stone']
    k = 1 if w < 1.5 else 2
    sp = z + h - w / 2
    if w > 0.7:
        for j in range(1, k + 1):
            x = -w / 2 + w * j / (k + 1)
            mk.box(x - 0.035, x + 0.035, y, y + 0.10, z, sp + 0.02, s)
        r = w / (k + 1) / 2
        for j in range(k + 1):
            cx = -w / 2 + r * (2 * j + 1)
            mk.tube(
                [
                    (cx + r * math.cos(q * math.pi / 8), y + 0.05, sp - 0.02 + r * math.sin(q * math.pi / 8))
                    for q in range(9)
                ],
                0.035,
                s,
                5,
            )
        mk.tube(
            [
                (
                    0.21 * w * math.cos(q * math.tau / 14),
                    y + 0.05,
                    sp + w * 0.23 + 0.2 * w * math.sin(q * math.tau / 14),
                )
                for q in range(14)
            ],
            0.03,
            s,
            5,
            closed=True,
        )
    mk.prism([(-rec, z), (0.10, z - 0.10), (0.10, z - 0.16), (-rec, z - 0.16)], -w / 2 - 0.06, w / 2 + 0.06, s, 'yz')


@kit
def church_door(mk: Mesh, M: dict, w: float = 1.7, h: float = 3.0) -> None:
    """wooden double door under a round arch, with steps"""
    y = -0.5
    o = outline(w, h, 0, 'round', seg=14 if mk.lod == 0 else 8)
    mk.turned = True
    mk.prism(o, y, y + 0.06, M['fence_wood'][2])
    mk.turned = False
    mk.box(-w / 2 - 0.1, w / 2 + 0.1, -0.5, 0.35, -0.5, 0.02, M['granite'], 0.015)
    if mk.lod < 2:
        for s in (-1, 1):
            for z in (0.45, 1.25, 2.0):
                mk.box(s * 0.06, s * (w / 2 - 0.06), y + 0.06, y + 0.075, z, z + 0.06, M['iron'])
                if mk.lod == 0:
                    for k in (0.35, 0.6):
                        x = s * (w / 2) * k
                        mk.tube(
                            [
                                (x, y + 0.07, z + 0.03),
                                (x - s * 0.10, y + 0.07, z + 0.16),
                                (x - s * 0.02, y + 0.07, z + 0.20),
                            ],
                            0.014,
                            M['iron'],
                            5,
                        )
                        mk.tube(
                            [
                                (x, y + 0.07, z + 0.03),
                                (x - s * 0.10, y + 0.07, z - 0.10),
                                (x - s * 0.02, y + 0.07, z - 0.14),
                            ],
                            0.014,
                            M['iron'],
                            5,
                        )
        mk.box(-0.012, 0.012, y + 0.06, y + 0.075, 0, h - 0.05, M['plastic_dark'])
        mk.tube(
            [
                (0.14 + 0.06 * math.cos(q * math.tau / 12), y + 0.09, 1.1 + 0.06 * math.sin(q * math.tau / 12))
                for q in range(12)
            ],
            0.012,
            M['iron'],
            5,
            closed=True,
        )


@kit
def buttress(mk: Mesh, M: dict, h: float = 7.0) -> None:
    """stepped stone buttress"""
    m = M['wall'][19]
    s = M['stone']
    mk.prism(
        [(0, -1), (1.15, -1), (1.15, h * 0.5), (0.70, h * 0.5 + 0.55), (0.70, h * 0.86), (0, h)], -0.32, 0.32, m, 'yz'
    )
    mk.prism(
        [(0.70, h * 0.5 + 0.50), (1.22, h * 0.5 - 0.10), (1.22, h * 0.5 - 0.01), (0.70, h * 0.5 + 0.61)],
        -0.36,
        0.36,
        s,
        'yz',
    )
    mk.prism([(0, h - 0.02), (0.77, h * 0.86 - 0.10), (0.77, h * 0.86), (0, h + 0.09)], -0.36, 0.36, s, 'yz')


@kit
def barn_door(mk: Mesh, M: dict, w: float = 3.4, h: float = 3.6, c: int = 0) -> None:
    """double doors with Z braces"""
    y = -0.2
    m = M['fence_wood'][2] if c == 0 else M['door_col'][2]
    e = M['frame'][0] if c == 0 else m
    for s in (-1, 1):
        a, b = sorted((s * 0.01, s * (w / 2 - 0.02)))
        n = 8 if mk.lod == 0 else 2
        for i in range(n):
            x = a + (b - a) * i / n
            mk.box(x + 0.004, x + (b - a) / n - 0.004, y, y + 0.05, 0.04, h - 0.03, m)
        for z in (0.05, h / 2 - 0.08, h - 0.20):
            mk.box(a, b, y + 0.05, y + 0.085, z, z + 0.16, e)
        for x in (a, b - 0.14):
            mk.box(x, x + 0.14, y + 0.05, y + 0.085, 0.05, h - 0.04, e)
        if mk.lod < 2:
            for z0, z1 in ((0.21, h / 2 - 0.08), (h / 2 + 0.08, h - 0.20)):
                x0, x1 = (a + 0.14, b - 0.14) if s > 0 else (b - 0.14, a + 0.14)
                d = 0.10 * (1 if x1 > x0 else -1)
                mk.prism([(x0, z0), (x0 + d, z0), (x1, z1), (x1 - d, z1)], y + 0.05, y + 0.08, e)


# ======================================================================== industry
@kit
def dock(mk: Mesh, M: dict, w: float = 2.4, h: float = 2.7, n: int = 1, open: float = 0) -> None:
    """loading dock: sectional door, rubber shelter, bumpers, number. The floor is 1 m above the yard"""
    y = -0.15
    r = M['rubber']
    if open:
        mk.card((w / 2, y - 0.0, 1.0), (-w / 2, y, 1.0), (-w / 2, y, 1.0 + h), (w / 2, y, 1.0 + h), M['cont_hole'])
        mk.box(-w / 2, w / 2, y, y + 0.05, 1.0 + h - 0.5, 1.0 + h, M['frame'][0])
    else:
        for i in range(5):
            z = 1.0 + h * i / 5
            mk.box(-w / 2, w / 2, y, y + 0.05, z + 0.008, z + h / 5 - 0.008, M['frame'][0], 0.006)
        for x in (-0.55, 0.55):
            mk.box(x - 0.28, x + 0.28, y + 0.05, y + 0.06, 1.0 + h * 0.64, 1.0 + h * 0.76, M['shop_glass'])
    for a, b in ((-w / 2 - 0.42, -w / 2 + 0.02), (w / 2 - 0.02, w / 2 + 0.42)):
        mk.box(a, b, 0, 0.55, 0.92, 1.0 + h + 0.1, r, 0.03)
        x = a if a < 0 else b - 0.10
        mk.box(x, x + 0.10, 0.55, 0.556, 1.1, 1.0 + h, M['machine_yellow'])
    mk.box(-w / 2 - 0.42, w / 2 + 0.42, 0, 0.58, 1.0 + h, 1.0 + h + 0.55, r, 0.03)
    mk.box(-w / 2 - 0.5, w / 2 + 0.5, 0, 0.16, -0.6, 0.92, M['concrete'], 0.01)
    mk.box(-w / 2 + 0.15, w / 2 - 0.15, 0.10, 0.62, 0.90, 0.98, M['steel'])
    for x in (-w / 2 + 0.05, w / 2 - 0.05):
        mk.box(x - 0.13, x + 0.13, 0.16, 0.32, 0.45, 0.90, r, 0.02)
    if mk.lod == 0:
        mk.text(str(n), 0.55, M['letters'], 0, 0.59, 1.0 + h + 0.28, 0.01)


@kit
def steel_door(mk: Mesh, M: dict, w: float = 1.0, h: float = 2.1, c: int = 0) -> None:
    y = -0.12
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-0.05, 0), (-0.05, 0.12), (0, 0.12)], M['frame'][3])
    mk.box(-w / 2 + 0.05, w / 2 - 0.05, y + 0.02, y + 0.06, 0, h - 0.05, M['door_col'][c], 0.004)
    mk.box(-0.12, 0.12, y + 0.06, y + 0.065, 1.35, 1.75, M['shop_glass'])
    mk.box(w / 2 - 0.22, w / 2 - 0.10, y + 0.06, y + 0.11, 1.0, 1.03, M['steel'])
    mk.box(-w / 2 - 0.1, w / 2 + 0.1, 0, 0.9, -0.4, -0.0, M['concrete'], 0.01)


@kit
def light_band(mk: Mesh, M: dict, L: float = 3.0, h: float = 1.1) -> None:
    mk.card(
        (L / 2 - 0.05, 0.035, 0.05),
        (-L / 2 + 0.05, 0.035, 0.05),
        (-L / 2 + 0.05, 0.035, h - 0.05),
        (L / 2 - 0.05, 0.035, h - 0.05),
        M['pane'][2],
    )
    for z in (0, h):
        mk.box(-L / 2, L / 2, 0, 0.07, z - 0.05, z + 0.05, M['metal_trim'])
    for x in (-L / 2, 0, L / 2 - 0.05):
        mk.box(x, x + 0.05, 0, 0.06, 0.05, h - 0.05, M['metal_trim'])


@kit
def wall_fan(mk: Mesh, M: dict) -> None:
    """fan of a workshop in its box"""
    m = M['steel']
    mk.box(-0.45, 0.45, 0, 0.22, -0.45, 0.45, m, 0.02)
    mk.lathe([(0.38, 0.22), (0.38, 0.225)], 0, 0, M['cont_hole'], 20, axis='y', smooth=False)
    if mk.lod == 0:
        for k in range(5):
            a = k * math.tau / 5
            mk.prism(
                [
                    (0, 0),
                    (0.36 * math.cos(a), 0.36 * math.sin(a)),
                    (0.36 * math.cos(a + 0.6), 0.36 * math.sin(a + 0.6)),
                ],
                0.228,
                0.238,
                M['alu_dark'],
            )
        for r in (0.12, 0.24, 0.36):
            mk.tube(
                [(r * math.cos(k * math.tau / 18), 0.26, r * math.sin(k * math.tau / 18)) for k in range(18)],
                0.006,
                m,
                4,
                closed=True,
            )


@kit
def sawtooth(mk: Mesh, M: dict, L: float = 20.0, w: float = 5.2) -> None:
    """one tooth of a north-light roof, along Y; the glazed side looks to -X"""
    h = 2.5
    a = w / 2
    b = L / 2
    for y in (-b, b - 0.25):
        mk.prism([(-a, -0.02), (a, -0.02), (a, 0.15), (-a, h)], y, y + 0.25, M['wall'][26])
    vs = [(-a, -b + 0.1, h - 0.12), (a, -b + 0.1, 0.05), (a, b - 0.1, 0.05), (-a, b - 0.1, h - 0.12)]
    mk.add(
        vs + [(x, y, z + 0.14) for x, y, z in vs],
        [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)],
        M['tile'][6],
    )
    n = max(2, round((L - 0.5) / 1.6))
    q = (L - 0.5) / n
    mk.box(-a - 0.06, -a + 0.06, -b, b, 0, 0.32, M['wall'][26])
    mk.box(-a - 0.08, -a + 0.06, -b, b, h - 0.12, h + 0.03, M['metal_trim'])
    for i in range(n):
        y = -b + 0.25 + q * i
        mk.card(
            (-a - 0.01, y + q, 0.32),
            (-a - 0.01, y, 0.32),
            (-a - 0.01, y, h - 0.12),
            (-a - 0.01, y + q, h - 0.12),
            M['pane'][i % 8],
        )
        if mk.lod < 2:
            mk.box(-a - 0.05, -a + 0.03, y - 0.04, y + 0.04, 0.32, h - 0.12, M['metal_trim'])
            mk.box(-a - 0.04, -a + 0.02, y, y + q, 1.25, 1.30, M['metal_trim'])


# ======================================================================== on the roofs
@kit
def water_tower(mk: Mesh, M: dict) -> None:
    """timber tank on a steel frame, New York style"""
    ir = M['iron']
    w = M['fence_wood'][1]
    for x in (-1.0, 1.0):
        for y in (-1.0, 1.0):
            mk.box(x - 0.07, x + 0.07, y - 0.07, y + 0.07, 0, 2.6, ir)
        mk.tube([(x, -1, 0.2), (x, 1, 2.4)], 0.025, ir, 4)
        mk.tube([(-1, x, 0.2), (1, x, 2.4)], 0.025, ir, 4)
        mk.tube([(x, 1, 0.2), (x, -1, 2.4)], 0.025, ir, 4)
        mk.tube([(1, x, 0.2), (-1, x, 2.4)], 0.025, ir, 4)
    for i in range(5):
        mk.box(-1.35, 1.35, -1.2 + i * 0.6 - 0.06, -1.2 + i * 0.6 + 0.06, 2.6, 2.78, ir)
    n = 20 if mk.lod == 0 else 10
    mk.prism(
        [(1.45 * math.cos(k * math.tau / n), 1.45 * math.sin(k * math.tau / n)) for k in range(n)], 2.78, 5.6, w, 'xy'
    )
    if mk.lod < 2:
        for z in (3.0, 3.35, 3.75, 4.25, 4.8, 5.35):
            mk.tube(
                [(1.465 * math.cos(k * math.tau / n), 1.465 * math.sin(k * math.tau / n), z) for k in range(n)],
                0.018,
                ir,
                4,
                closed=True,
            )
    mk.lathe([(1.62, 5.58), (1.62, 5.64), (0.06, 6.75), (0.02, 6.9)], 0, 0, M['tile'][4], n, smooth=False)
    mk.tube([(0, 0, 0), (0, 0, 2.8)], 0.10, M['pipe'], 8)
    mk.box(1.45, 1.55, -0.18, 0.18, 0, 5.6, ir) if mk.lod == 2 else [
        mk.box(1.47, 1.51, y - 0.02, y + 0.02, 0, 5.9, ir) for y in (-0.18, 0.18)
    ] + [mk.box(1.475, 1.505, -0.18, 0.18, 0.3 + i * 0.32, 0.33 + i * 0.32, ir) for i in range(17)]


@kit
def hvac(mk: Mesh, M: dict, n: int = 2) -> None:
    """rooftop air handling units"""
    for i in range(n):
        x = (i - (n - 1) / 2) * 1.75
        m = M['ac']
        mk.box(x - 0.75, x + 0.75, -0.85, 0.85, 0.22, 1.55, m, 0.02)
        mk.box(x - 0.7, x + 0.7, -0.8, 0.8, 0, 0.22, M['alu_dark'])
        mk.lathe([(0.55, 1.55), (0.55, 1.68), (0.50, 1.68), (0.50, 1.60)], x, 0, M['alu_dark'], 20, smooth=False)
        mk.lathe([(0.5, 1.56), (0.5, 1.585)], x, 0, M['cont_hole'], 16, smooth=False)
        if mk.lod == 0:
            for k in range(4):
                a = k * math.pi / 2
                mk.prism(
                    [
                        (x, 0),
                        (x + 0.47 * math.cos(a), 0.47 * math.sin(a)),
                        (x + 0.47 * math.cos(a + 0.7), 0.47 * math.sin(a + 0.7)),
                    ],
                    1.60,
                    1.615,
                    M['steel'],
                    'xy',
                )
            for s in (-1, 1):
                bars(mk, x - 0.65, x + 0.65, s * 0.85, s * 0.862, 0.4, 1.4, 12, 0.025, M['ac_dark'], False)
    mk.tube(
        [(-0.6, 0.85, 0.5), (-0.6, 1.25, 0.5), (-0.6, 1.25, 0.12), (-0.6 + n * 0.9, 1.25, 0.12)], 0.06, M['pipe'], 6
    )


@kit
def cooling_tower(mk: Mesh, M: dict) -> None:
    m = M['tank']
    mk.box(-1.7, 1.7, -1.4, 1.4, 0.3, 2.5, m, 0.03)
    for x in (-1.5, 1.5):
        mk.box(x - 0.1, x + 0.1, -1.3, 1.3, 0, 0.3, M['iron'])
    for s in (-1, 1):
        bars(mk, -1.6, 1.6, s * 1.4, s * 1.43, 0.5, 1.7, 11 if mk.lod == 0 else 5, 0.06, M['ac_dark'], False)
    for x in (-0.85, 0.85):
        mk.lathe([(0.72, 2.5), (0.66, 2.8), (0.72, 3.15), (0.66, 3.15), (0.62, 2.8), (0.62, 2.62)], x, 0, m, 20)
        mk.lathe([(0.62, 2.55), (0.62, 2.6)], x, 0, M['cont_hole'], 14, smooth=False)


@kit
def mast(mk: Mesh, M: dict, h: float = 14.0) -> None:
    """red and white lattice mast"""
    r = M['sign'][0]
    w = M['frame'][0]
    a = 0.45
    for k in range(3):
        q = k * math.tau / 3
        mk.tube([(a * math.cos(q), a * math.sin(q), 0), (0.05 * math.cos(q), 0.05 * math.sin(q), h)], 0.035, w, 5)
    n = 14 if mk.lod < 2 else 4
    for i in range(n):
        z = h * i / n
        f = a + (0.05 - a) * i / n
        g = a + (0.05 - a) * (i + 1) / n
        for k in range(3):
            q, p = k * math.tau / 3, (k + 1) * math.tau / 3
            mk.tube(
                [(f * math.cos(q), f * math.sin(q), z), (g * math.cos(p), g * math.sin(p), z + h / n)],
                0.014,
                r if i % 4 < 2 else w,
                3,
            )
    mk.tube([(0, 0, h - 0.3), (0, 0, h + 2.4)], 0.025, w, 5)
    mk.lathe([(0.07, h + 2.4), (0.09, h + 2.5), (0.05, h + 2.62)], 0, 0, M['lamp_red'], 8)
    for z, q in ((h * 0.5, 0), (h * 0.62, 2.2)):
        mk.lathe(
            [(0.05, 0), (0.42, 0.12), (0.42, 0.16), (0.05, 0.1)],
            0.3 * math.cos(q),
            0.35 + 0.1 * math.sin(q),
            w,
            14,
            z=z,
            axis='y',
        )


@kit
def bmu(mk: Mesh, M: dict) -> None:
    """window cleaning crane"""
    m = M['machine_yellow']
    mk.box(-1.2, 1.2, -0.6, 0.6, 0.15, 1.2, M['ac'], 0.03)
    for x in (-1.0, 1.0):
        mk.box(x - 0.1, x + 0.1, -1.8, 1.8, 0, 0.12, M['steel'])
    mk.box(-0.2, 0.2, -0.2, 0.2, 1.2, 2.1, m, 0.02)
    mk.tube([(0, -1.2, 1.9), (0, 0, 2.1), (0, 2.4, 2.9)], 0.11, m, 6)
    mk.box(-0.9, 0.9, 2.3, 2.45, 2.75, 2.9, m)


@kit
def roof_garden(mk: Mesh, M: dict, seed: int = 0) -> None:
    """planter box with grasses and a seat"""
    from nature_kits import tuft

    rnd = random.Random(seed)
    w = M['deck']
    for x0, x1, y0, y1 in (
        (-1.4, 1.4, -0.5, -0.44),
        (-1.4, 1.4, 0.44, 0.5),
        (-1.4, -1.34, -0.5, 0.5),
        (1.34, 1.4, -0.5, 0.5),
    ):
        mk.box(x0, x1, y0, y1, 0, 0.55, w)
    mk.box(-1.34, 1.34, -0.44, 0.44, 0, 0.48, M['soil'])
    for i in range(7):
        tuft(mk, M, -1.1 + i * 0.37, rnd.uniform(-0.15, 0.15), 0.48, rnd.uniform(0.55, 1.0), rnd, 'hedge')
    mk.box(-1.4, 1.4, 0.5, 0.95, 0.38, 0.44, w)
    [mk.box(x - 0.04, x + 0.04, 0.55, 0.9, 0, 0.38, M['steel']) for x in (-1.2, 1.2)]


@kit
def sunbeds(mk: Mesh, M: dict, seed: int = 0) -> None:
    from place_kits import lounger

    for s in (-1, 1):
        lounger(mk, M, s * 0.55, 0, seed + (s > 0))


@kit
def roof_pool(mk: Mesh, M: dict) -> None:
    """swimming pool with a deck around it, on a roof"""
    w, d = 3.2, 1.9
    t = M['pool_tile']
    mk.box(-w - 0.55, w + 0.55, -d - 0.55, d + 0.55, 0, 0.10, M['deck'])
    for a, b, c, e in (
        (-w - 0.25, w + 0.25, -d - 0.25, -d),
        (-w - 0.25, w + 0.25, d, d + 0.25),
        (-w - 0.25, -w, -d, d),
        (w, w + 0.25, -d, d),
    ):
        mk.box(a, b, c, e, 0.1, 0.75, t, 0.02)
    mk.box(-w, w, -d, d, 0.1, 0.66, M['pool_water'])
    for y in (-0.25, 0.25):
        mk.tube(
            [(w - 0.3, y, 0.5), (w - 0.3, y, 1.25), (w + 0.1, y, 1.35), (w + 0.45, y, 1.2), (w + 0.45, y, 0.1)],
            0.022,
            M['steel'],
            6,
        )
