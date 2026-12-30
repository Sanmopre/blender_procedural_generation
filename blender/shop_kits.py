"""Shop fronts, signs, awnings and what shops put out on the pavement (planned by scripts/shops.py and scripts/street_life.py; the rooms
behind the glass are in shop_rooms.py). Frame of every piece: +X along the wall, +Y towards the street, +Z up, y 0 = the wall."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from collections.abc import Callable
import math, random
import meshkit
from facade_kits import outline, P3
from shop_goods import Room, A, size

if TYPE_CHECKING:
    from meshkit import Mesh
    import bpy


KITS: dict[str, Callable] = {}


def kit(f: Callable) -> Callable:
    KITS[f.__name__] = f
    return f


def PAINT(M: dict, c: str) -> bpy.types.Material:
    return M['front'].get(c) or M['gilt'] if c != 'steel' else M['steel']


DOOR = {'es': 'ABIERTO', 'en': 'OPEN', 'de': 'OFFEN'}
VACANT = {'es': ('SE ALQUILA', 'LOCAL COMERCIAL'), 'en': ('TO LET', 'SHOP UNIT'), 'de': ('ZU VERMIETEN', 'LADENLOKAL')}


def plain(
    mk: Mesh,
    M: dict,
    cell: str,
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    z0: float,
    z1: float,
    level: int = 4,
    faces: str = 'flrtb',
) -> None:
    Room(mk, M, outside=True).box(x0, x1, y0, y1, z0, z1, cell, faces=faces) if level == 4 else lit(
        mk, M, cell, x0, x1, y1, z0, z1, level
    )


def lit(mk: Mesh, M: dict, cell: str, x0: float, x1: float, y: float, z0: float, z1: float, level: int = 0) -> None:
    """a face that glows from behind"""
    u0, v0, u1, v1 = A.uv(cell)
    mk.add(
        [(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)],
        [(0, 1, 2, 3)],
        M['shop'][level],
        uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
        closed=False,
    )


def glass(mk: Mesh, M: dict, x0: float, x1: float, y: float, z0: float, z1: float) -> None:
    mk.add([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], [(0, 1, 2, 3)], M['shop_pane'], closed=False)


def sticker(mk: Mesh, M: dict, cell: str, x: float, y: float, z: float, w: float) -> None:
    u = A.STICKERS[cell]
    h = w * u[3] / u[2]
    mk.card(
        (x + w / 2, y, z - h / 2),
        (x - w / 2, y, z - h / 2),
        (x - w / 2, y, z + h / 2),
        (x + w / 2, y, z + h / 2),
        M['shop_cut'][1],
        A.uv(cell, True),
    )


# ------------------------------------------------------------------------ the front
FRAME = {  # depth of the profile, its width, metres between mullions, stall riser, height of the transom light, rows and columns of small panes in it
    'timber': (0.09, 0.06, 1.3, 0.50, 0.42, 1, 4),
    'pub': (0.10, 0.07, 0.85, 0.82, 0.50, 2, 3),
    'grid': (0.05, 0.035, 1.4, 0.32, 0, 0, 0),
    'alu': (0.08, 0.05, 1.35, 0.22, 0.34, 0, 0),
    'stone': (0.06, 0.045, 1.9, 0.45, 0, 0, 0),
    'tile': (0.08, 0.06, 1.3, 0.55, 0.38, 1, 2),
    'panel': (0.05, 0.035, 2.4, 0.10, 0, 0, 0),
    'open': (0.08, 0.05, 9, 0, 0.34, 0, 0),
}


@kit
def shop_front(
    mk: Mesh,
    M: dict,
    w: float,
    h: float,
    st: str = 'timber',
    c: str = 'bottle',
    door: list[float] | None = None,
    leaves: int = 1,
    glazed: float = 1,
    closed: float = 0.0,
    ajar: float = 0,
    back: float = 0.0,
    arch: float = 0,
    frame: str = 'paint',
    tile: int = 1,
    sticks: Any = (),
    band: float | None = None,
    lang: str = 'es',
    vacant: float = 0,
    rec: float = 0.22,
    fh: float = 0.6,
) -> None:
    """door: (x0, x1) or none (a greengrocer open to the street). back: how far the entrance is set back. frame: 'paint' (c), 'white', 'dark' or 'wood'.
    glazed: 1 if there is a room behind (a flat picture brings its own reflections)"""
    dp, t, step, kick, light, rows, cols = FRAME[st]
    f = {'white': M['frame'][0], 'dark': M['frame'][3], 'wood': M['frame'][1]}.get(frame) or PAINT(M, c)
    s_ = PAINT(M, c)
    a = w / 2
    y = -rec
    kick *= 0.72 if h < 2.2 else 1
    top = h - light if light else h - t
    clad = {'stone': M['stone'], 'tile': M['dado'][tile % 6 if tile else 1]}.get(st, s_)
    if mk.lod == 2:
        for s in (-1, 1):
            mk.box(
                s * a, s * (a + 0.24), 0, 0.05, 0, h, clad if st in ('timber', 'pub', 'tile', 'stone', 'panel') else f
            )
        if kick > 0.2 and door:
            for x0, x1 in ((-a, door[0]), (door[1], a)):
                if x1 - x0 > 0.2:
                    mk.box(x0, x1, 0, 0.04, 0, kick, clad)
        if closed:
            mk.box(-a, a, 0, 0.05, (h - 0.3) * (1 - closed), h, M['shutter'])
        return
    y1 = y + dp
    near = mk.lod == 0
    if st != 'open':
        mk.sweep(P3(outline(w, h), y), [(0, 0), (-t, 0), (-t, dp), (0, dp)], f)
    spans = [(-a + t, a - t)] if not door else [q for q in ((-a + t, door[0]), (door[1], a - t)) if q[1] - q[0] > 0.12]
    head = h - t
    if st != 'open':
        for x0, x1 in spans:
            n = max(1, round((x1 - x0) / step))
            q = (x1 - x0) / n
            for i in range(0 if x0 > -a + t + 0.01 else 1, n + (1 if x1 < a - t - 0.01 else 0)):
                x = x0 + q * i
                mk.box(x - t / 2, x + t / 2, y, y1, 0, head, f, 0.005)
            if kick > 0.15:  # stall riser
                k = clad if st in ('stone', 'tile') else f
                mk.box(x0, x1, y - 0.02, y + (dp - 0.02 if k is f else dp + 0.02), 0, kick, k)
                mk.box(x0, x1, y - 0.02, y + dp + 0.04, kick, kick + 0.05, f if st != 'stone' else M['stone'], 0.008)
                if st in ('timber', 'pub') and near:
                    for i in range(n):
                        mk.box(
                            x0 + q * i + 0.09, x0 + q * (i + 1) - 0.09, y + 0.05, y + dp, 0.10, kick - 0.09, f, 0.018
                        )
            else:
                mk.box(x0, x1, y, y1, 0, kick, f)
            if st == 'grid' and near:  # small panes in steel
                k = max(2, round(q / 0.42))
                m = max(3, round((head - kick) / 0.55))
                for i in range(n):
                    for j in range(1, k):
                        x = x0 + q * i + q * j / k
                        mk.box(x - 0.011, x + 0.011, y + 0.012, y + 0.04, kick, head, f)
                for j in range(1, m):
                    z = kick + (head - kick) * j / m
                    mk.box(x0, x1, y + 0.010, y + 0.038, z - 0.011, z + 0.011, f)
            if arch and near:  # arched heads
                for i in range(n):
                    p, e = x0 + q * i + t / 2, x0 + q * (i + 1) - t / 2
                    r = (e - p) / 2
                    g = min(r, 0.42)
                    zt = top - (0.03 if light else 0)
                    k = 8
                    arc = [
                        ((p + e) / 2 + r * math.cos(math.pi * j / k), zt - g + g * math.sin(math.pi * j / k))
                        for j in range(k + 1)
                    ]
                    mk.prism([(e, zt + 0.002)] + arc[: k // 2 + 1], y + 0.015, y + dp - 0.02, f)
                    mk.prism([(p, zt + 0.002)] + arc[k // 2 :][::-1], y + 0.015, y + dp - 0.02, f)
            if near and glazed:
                glass(mk, M, x0, x1, y + 0.03, kick, h - t)
        if light:
            mk.box(-a + t, a - t, y, y1, top - 0.03, top + 0.03, f, 0.005)
            if rows and near:
                for x0, x1 in [*spans, *([door] if door else [])]:
                    n = max(1, round((x1 - x0) / (step / cols)))
                    for i in range(1, n):
                        x = x0 + (x1 - x0) * i / n
                        mk.box(x - 0.010, x + 0.010, y + 0.02, y + 0.06, top, head, f)
                    for j in range(1, rows):
                        z = top + (head - top) * j / rows
                        mk.box(x0, x1, y + 0.02, y + 0.058, z - 0.010, z + 0.010, f)
            if door and near and glazed:
                glass(mk, M, door[0], door[1], y + 0.03, top, head)
    # the entrance
    if door:
        d0, d1 = door
        yd = y - back
        zd = top - 0.03 if light else head
        if back:  # a little lobby: glass at both sides, a soffit
            for x in (d0, d1):
                mk.box(x - t / 2, x + t / 2, yd, yd + t, 0, zd, f)
                mk.box(x - 0.02, x + 0.02, yd, y, 0, kick, clad if st in ('stone', 'tile') else f)
                mk.box(x - 0.02, x + 0.02, yd, y, zd - 0.05, zd, f)
                if near and glazed:
                    e = 1 if x == d0 else -1
                    q = [
                        (x + 0.001 * e, y, kick),
                        (x + 0.001 * e, yd, kick),
                        (x + 0.001 * e, yd, zd),
                        (x + 0.001 * e, y, zd),
                    ]
                    mk.add(q, [(0, 1, 2, 3) if e < 0 else (3, 2, 1, 0)], M['shop_pane'], closed=False)
            mk.box(d0, d1, yd - 0.01, y, zd - 0.04, zd, f)
            if near:
                mk.box(
                    (d0 + d1) / 2 - 0.06,
                    (d0 + d1) / 2 + 0.06,
                    (yd + y) / 2 - 0.06,
                    (yd + y) / 2 + 0.06,
                    zd - 0.055,
                    zd - 0.04,
                    M['shop_lamp'],
                )
        g = t / 2
        W = (d1 - d0 - 2 * g) / leaves
        low = {'timber': 0.62, 'pub': 0.85, 'grid': 0.32, 'tile': 0.5}.get(st, 0.12)
        zt = zd - (0.045 if back else 0.005)
        for k in range(leaves):
            hinge = (
                -1 if (leaves == 2 and k == 0) or (leaves == 1 and abs(d0 + a) < abs(d1 - a)) else 1
            )  # at the side of the wall
            L = meshkit.Mesh(mk.lod)
            b = min(0.08, 0.05 + dp * 0.3) if st not in ('panel', 'stone', 'grid') else 0.05
            e = 0.006
            for p, q, z0, z1 in (
                (e, b, 0.01, zt),
                (W - b, W - e, 0.01, zt),
                (b, W - b, 0.01, low),
                (b, W - b, zt - b, zt),
            ):
                L.box(p, q, 0, 0.05, z0, z1, f, 0.005)
            if st in ('timber', 'pub', 'tile') and near:
                L.box(b + 0.05, W - b - 0.05, 0.045, 0.062, 0.10, low - 0.07, f, 0.014)
            if st == 'pub' and near:
                for z in (low + (zt - b - low) * 0.5,):
                    L.box(b, W - b, 0.008, 0.045, z - 0.012, z + 0.012, f)
                L.box(W / 2 - 0.012, W / 2 + 0.012, 0.008, 0.045, low, zt - b, f)
            hm = M['gilt'] if st in ('timber', 'pub', 'tile') else M['steel']
            hx = W - b * 0.5
            if near:
                if closed:
                    pass
                elif st in ('panel', 'stone', 'grid'):
                    L.tube([(hx, 0.05, 0.7), (hx, 0.11, 0.7), (hx, 0.11, 1.75), (hx, 0.05, 1.75)], 0.014, hm, 8)
                else:
                    L.tube([(hx, 0.05, 1.0), (hx, 0.10, 1.0), (hx, 0.10, 1.25), (hx, 0.05, 1.25)], 0.012, hm, 6)
                    L.box(hx - 0.02, hx + 0.02, 0.05, 0.054, 0.92, 1.33, hm)
                if glazed:
                    L.add(
                        [(W - b, 0.02, low), (b, 0.02, low), (b, 0.02, zt - b), (W - b, 0.02, zt - b)],
                        [(0, 1, 2, 3)],
                        M['shop_pane'],
                        closed=False,
                    )
            turn = (1.15 if ajar else 0) if k == 0 else 0
            if hinge < 0:
                mk.merge(L, (d0 + g, yd + 0.012, 0), -turn)
            else:  # the same leaf, mirrored
                R = meshkit.Mesh(mk.lod)
                R.v = [(-p[0], p[1], p[2]) for p in L.v]
                R.f = [tuple(reversed(q)) for q in L.f]
                R.m, R.s = L.m, L.s
                R.uv = [u and u[::-1] for u in L.uv]
                R.n = L.n
                mk.merge(R, (d1 - g, yd + 0.012, 0), turn)
        if near and glazed and not ajar:  # the paper with the hours and the sign that says open
            x = (d0 + d1) / 2 + (W / 2 if leaves == 2 else 0)
            sticker(mk, M, f'hours_{lang}', x, yd + 0.042, 1.42, 0.17)
        elif near and spans:
            x0, x1 = max(spans, key=lambda q: q[1] - q[0])
            x = x1 - 0.2 if x1 < a - 0.2 else x0 + 0.2
            sticker(mk, M, f'hours_{lang}', x, y + 0.036, 1.45, 0.17)
    if near and st != 'open' and spans:
        big = max(spans, key=lambda q: q[1] - q[0])
        X = (big[0] + big[1]) / 2
        B = big[1] - big[0]
        if band is not None:
            n = max(1, round(B / 1.1))
            for i in range(n):
                sticker(mk, M, f'band_{band}', big[0] + B * (i + 0.5) / n, y + 0.034, kick + (h - kick) * 0.33, B / n)
        for i, k in enumerate(sticks):
            sticker(
                mk,
                M,
                f'glass_{lang}_{k}',
                X + B * (-0.2 if i else 0.12) * (1 if len(sticks) > 1 else 0),
                y + 0.036,
                1.55 + 0.42 * i if not vacant else 1.5,
                min(0.95, B * 0.6),
            )
        if vacant:
            mk.box(X - 0.45, X + 0.45, y + 0.036, y + 0.04, 1.2, 1.75, M['front']['red'])
            mk.text(VACANT[lang][0], 0.17, M['letters'], X, y + 0.04, 1.55, 0.002, 0.82, 'bebas-neue')
            mk.text(VACANT[lang][1], 0.09, M['letters'], X, y + 0.04, 1.33, 0.002, 0.8, 'montserrat')
    # shutter box, shutter
    m = M['shutter']
    if st in ('alu', 'open') or closed:
        mk.box(-a + 0.01, a - 0.01, y + dp + 0.01, -0.012, h - 0.32, h - 0.005, m if closed or st == 'alu' else f, 0.01)
    if closed:
        H = (h - 0.3) * closed
        k = max(1, round(H / 0.09))
        y2 = y + dp + 0.035
        if near:
            for i in range(k):
                z0 = h - 0.3 - H + H * i / k
                mk.prism(
                    [(y2, z0), (y2 + 0.025, z0 + H / k * 0.3), (y2 + 0.025, z0 + H / k * 0.7), (y2, z0 + H / k)],
                    -a + 0.03,
                    a - 0.03,
                    m,
                    'yz',
                )
        else:
            mk.box(-a + 0.03, a - 0.03, y2, y2 + 0.015, h - 0.3 - H, h - 0.3, m)
        mk.box(-a + 0.03, a - 0.03, y2 - 0.015, y2 + 0.045, h - 0.33 - H, h - 0.28 - H, M['alu_dark'])
    # what frames the opening on the wall
    if st in ('timber', 'pub'):
        for s in (-1, 1):
            x = s * (a + 0.13)
            mk.box(x - 0.12, x + 0.12, -0.02, 0.07, 0, h + 0.02, f, 0.008)
            mk.box(x - 0.145, x + 0.145, -0.02, 0.11, 0, 0.34, f, 0.015)
            mk.box(x - 0.145, x + 0.145, -0.02, 0.12, h - 0.20, h + 0.02, f, 0.02)
            if near and st == 'timber':
                mk.box(x - 0.075, x + 0.075, 0.06, 0.085, 0.45, h - 0.32, f, 0.012)
            elif near:
                for i in (-1, 0, 1):
                    mk.box(x + i * 0.06 - 0.017, x + i * 0.06 + 0.017, 0.06, 0.088, 0.42, h - 0.28, f, 0.008)
    elif st == 'tile':
        for s in (-1, 1):
            mk.box(s * a, s * (a + 0.22), -0.02, 0.035, 0, h + 0.02, clad)
            mk.box(s * (a + 0.22), s * (a + 0.245), -0.02, 0.05, 0, h + 0.02, M['stone'])
    elif st == 'stone':
        for s in (-1, 1):
            mk.box(s * a, s * (a + 0.20), -0.02, 0.06, 0, h, M['stone'], 0.012)
        mk.box(-a - 0.20, a + 0.20, -0.02, 0.06, h, h + 0.05, M['stone'], 0.01)
    elif st == 'panel':
        for s in (-1, 1):
            mk.box(s * a, s * (a + 0.27), -0.02, 0.045, 0, h, s_, 0.004)
    elif st == 'grid':
        for s in (-1, 1):
            mk.box(s * a, s * (a + 0.08), -0.02, 0.03, 0, h + 0.02, f)


# ------------------------------------------------------------------------ signs
SCRIPT = ('lobster', 'pacifico', 'great-vibes', 'yellowtail')


def ink(M: dict, c: str) -> bpy.types.Material:
    return (
        M['neon'][c[5:]]
        if c.startswith('neon_')
        else M['gilt']
        if c == 'gold'
        else M['letters']
        if c == 'white'
        else M['steel']
        if c == 'steel'
        else M['front'][c]
    )


@kit
def shop_sign(
    mk: Mesh,
    M: dict,
    w: float,
    h: float,
    fh: float = 0.6,
    st: str = 'board',
    text: str = 'BAR',
    sub: str | None = None,
    font: str = 'playfair-display',
    font2: str = 'montserrat',
    c: str = 'bottle',
    tc: str = 'gold',
    lamp: str | None = None,
    x: float = 0.0,
    space: float = 1.0,
) -> None:
    """the band over the opening, from z = h (its top) to h + fh. x: its middle, for shops that take two bays"""
    a = w / 2
    near = mk.lod == 0
    z0, z1 = h + 0.03, h + fh
    bd = PAINT(M, c)
    y = 0.08
    F = fh - 0.05
    if mk.lod == 2:
        if st in ('letters', 'painted'):
            return
        mk.box(x - a, x + a, 0, 0.06, z0, z1, bd if st != 'tile' else M.get('cornice', bd))
        return
    if st == 'board':  # a painted fascia under a small cornice
        k = min(0.16, fh * 0.24)
        z1 -= k
        mk.box(x - a, x + a, -0.02, y, z0 - 0.01, z1, bd, 0.01)
        mk.prism(
            [
                (-0.02, z1),
                (y + 0.01, z1),
                (y + 0.04, z1 + k * 0.3),
                (y + 0.10, z1 + k * 0.55),
                (y + 0.10, z1 + k * 0.75),
                (-0.02, z1 + k),
            ],
            x - a - 0.05,
            x + a + 0.05,
            bd,
            'yz',
        )
        F -= k
        if near:
            for q0, q1, e0, e1 in (
                (x - a + 0.05, x + a - 0.05, z0 + 0.035, z0 + 0.05),
                (x - a + 0.05, x + a - 0.05, z1 - 0.05, z1 - 0.035),
            ):
                mk.box(q0, q1, y, y + 0.006, e0, e1, ink(M, tc) if tc in ('gold', 'white', 'cream') else bd)
    elif st == 'light':  # a box with a face lit from inside
        y = 0.16
        mk.box(x - a, x + a, -0.02, y - 0.005, z0, z1, M['alu'] if 'alu' in M else M['steel'], 0.008)
        lit(mk, M, 'c_' + c, x - a + 0.02, x + a - 0.02, y, z0 + 0.02, z1 - 0.02)
    elif st == 'panel':
        y = 0.055
        mk.box(x - a, x + a, -0.02, y, h, z1, bd, 0.004)
    elif st == 'glassgold':
        mk.box(x - a, x + a, -0.02, 0.05, z0, z1, M['front']['black'])
        y = 0.05
        [mk.box(x - a, x + a, 0.03, 0.065, q, q + 0.025, M['gilt']) for q in (z0, z1 - 0.025)]
    elif st == 'slab':
        y = 0.06
        mk.box(x - a, x + a, -0.02, y, z0, z1, M['stone'], 0.012)
    elif st == 'tile':
        y = 0.04
        plain(mk, M, 'c_white', x - a, x + a, -0.02, y, z0, z1)
        for q0, q1, e0, e1 in (
            (x - a, x + a, z0, z0 + 0.045),
            (x - a, x + a, z1 - 0.045, z1),
            (x - a, x - a + 0.045, z0, z1),
            (x + a - 0.045, x + a, z0, z1),
        ):
            plain(mk, M, 'c_' + (c if 'c_' + c in A.DRAWN else 'blue'), q0, q1, 0.0, y + 0.008, e0, e1)
    elif st == 'neon':
        y = 0.05
        mk.box(x - a, x + a, -0.02, y, z0, z1, M['front']['black'], 0.01)
        if near:
            q = 0.035
            mk.tube(
                [
                    (x - a + q, y + 0.02, z0 + q),
                    (x + a - q, y + 0.02, z0 + q),
                    (x + a - q, y + 0.02, z1 - q),
                    (x - a + q, y + 0.02, z1 - q),
                ],
                0.010,
                ink(M, tc),
                5,
                closed=True,
            )
    else:
        y = 0.03 if st == 'letters' else 0.0  # straight on the wall
    zm = (z0 + z1) / 2
    m = ink(M, tc)
    dep = {'painted': 0.006, 'letters': 0.035, 'neon': 0.02, 'tile': 0.004, 'light': 0.012, 'slab': 0.008}.get(
        st, 0.022
    )
    script = font in SCRIPT
    big = min(0.62, F * (0.60 if sub else 0.74)) * (1.12 if script else 1)
    mk.text(text, big, m, x, y, zm + (F * 0.15 if sub else 0), dep, 2 * a * 0.88, font, space)
    if sub and near:
        mk.text(
            sub,
            F * 0.20,
            m if st != 'neon' else M['letters'],
            x,
            y,
            zm - F * 0.31,
            min(dep, 0.010),
            2 * a * 0.82,
            font2,
            1.08,
        )
    if near and st == 'letters':
        for s in (-0.3, 0.3):
            mk.box(x + s * a - 0.006, x + s * a + 0.006, 0, y, zm, zm + 0.012, M['steel'])
    if lamp and near:
        n = max(2, round(w / 1.3))
        for i in range(n):
            q = x - a + w * (i + 0.5) / n
            z = h + fh + 0.02
            if lamp == 'swan':
                mk.tube([(q, 0, z), (q, 0.16, z + 0.13), (q, 0.32, z + 0.14), (q, 0.42, z + 0.04)], 0.010, M['iron'], 6)
                mk.lathe([(0.075, -0.05), (0.05, 0.0), (0.02, 0.03), (0.012, 0.05)], q, 0.43, M['iron'], 10, z=z)
                mk.lathe([(0.02, -0.07), (0.032, -0.045), (0.02, -0.02)], q, 0.43, M['bulb'], 8, z=z)
            elif lamp == 'spot':
                mk.box(q - 0.012, q + 0.012, 0, 0.34, z - 0.01, z + 0.014, M['alu_dark'])
                mk.box(q - 0.06, q + 0.06, 0.30, 0.38, z - 0.05, z + 0.014, M['alu_dark'], 0.008)
                mk.box(q - 0.05, q + 0.05, 0.31, 0.37, z - 0.054, z - 0.05, M['bulb'])
        if lamp == 'strip':
            z = h + fh + 0.03
            mk.box(x - a * 0.9, x + a * 0.9, 0.16, 0.20, z, z + 0.035, M['alu_dark'])
            mk.box(x - a * 0.89, x + a * 0.89, 0.165, 0.195, z - 0.006, z, M['neon']['warm'])
            mk.box(x - 0.1, x + 0.1, 0.16, 0.20, z - 0.010, z - 0.007, M['shop_bulb'])
            [
                mk.box(x + s * a * 0.8 - 0.01, x + s * a * 0.8 + 0.01, 0, 0.17, z + 0.01, z + 0.03, M['alu_dark'])
                for s in (-1, 1)
            ]


def _ring(
    cx: float, cz: float, r: float, n: int = 12, a0: float = 0.0, a1: float = math.tau, sx: float = 1.0
) -> list[tuple[float, float]]:
    return [
        (cx + r * sx * math.cos(a0 + (a1 - a0) * i / n), cz + r * math.sin(a0 + (a1 - a0) * i / n))
        for i in range(n + (a1 - a0 < math.tau - 0.01))
    ]


def _bar(x0: float, z0: float, x1: float, z1: float, t: float) -> list[tuple[float, float]]:
    l = math.hypot(x1 - x0, z1 - z0)
    n = (-(z1 - z0) / l * t / 2, (x1 - x0) / l * t / 2)
    return [(x0 + n[0], z0 + n[1]), (x1 + n[0], z1 + n[1]), (x1 - n[0], z1 - n[1]), (x0 - n[0], z0 - n[1])]


ICONS = {  # outlines in a square of -1 ... 1
    'cup': [
        [(-0.6, 0.3), (-0.5, -0.4), (-0.25, -0.55), (0.15, -0.55), (0.4, -0.4), (0.5, 0.3)],
        _bar(0.45, 0.2, 0.8, 0.1, 0.12),
        _bar(0.8, 0.14, 0.74, -0.18, 0.12),
        _bar(0.76, -0.15, 0.42, -0.25, 0.12),
        _bar(-0.8, -0.68, 0.7, -0.68, 0.10),
        _bar(-0.25, 0.45, -0.15, 0.85, 0.08),
        _bar(0.1, 0.45, 0.2, 0.85, 0.08),
    ],
    'glass': [
        [(-0.5, 0.85), (-0.45, 0.3), (-0.2, 0.02), (0.2, 0.02), (0.45, 0.3), (0.5, 0.85)],
        _bar(0, 0.05, 0, -0.7, 0.10),
        _bar(-0.4, -0.74, 0.4, -0.74, 0.11),
    ],
    'scissors': [
        _bar(-0.55, -0.35, 0.5, 0.85, 0.15),
        _bar(0.55, -0.35, -0.5, 0.85, 0.15),
        _ring(-0.55, -0.55, 0.30, 12),
        _ring(0.55, -0.55, 0.30, 12),
    ],
    'spectacles': [
        _ring(-0.48, 0, 0.40, 14),
        _ring(0.48, 0, 0.40, 14),
        _bar(-0.15, 0.12, 0.15, 0.12, 0.10),
        _bar(-0.95, 0.3, -0.82, 0.12, 0.09),
        _bar(0.95, 0.3, 0.82, 0.12, 0.09),
    ],
    'boot': [
        [(-0.35, 0.85), (0.2, 0.85), (0.2, -0.1), (0.75, -0.35), (0.8, -0.65), (-0.4, -0.65)],
        [(-0.4, -0.72), (0.8, -0.72), (0.8, -0.80), (-0.08, -0.80), (-0.08, -0.9), (-0.4, -0.9)],
    ],
    'key': [
        _ring(-0.55, 0, 0.36, 14),
        _bar(-0.25, 0, 0.85, 0, 0.16),
        _bar(0.55, -0.05, 0.55, -0.42, 0.13),
        _bar(0.78, -0.05, 0.78, -0.34, 0.13),
    ],
    'fish': [
        [
            (-0.85, 0),
            (-0.5, 0.3),
            (0, 0.42),
            (0.45, 0.15),
            (0.85, 0.42),
            (0.72, 0),
            (0.85, -0.42),
            (0.45, -0.15),
            (0, -0.42),
            (-0.5, -0.3),
        ]
    ],
    'book': [
        [(-0.03, 0.5), (-0.85, 0.62), (-0.85, -0.5), (-0.03, -0.62)],
        [(0.03, 0.5), (0.85, 0.62), (0.85, -0.5), (0.03, -0.62)],
    ],
    'flower': [
        *[_ring(0.5 * math.cos(i * math.tau / 6), 0.5 * math.sin(i * math.tau / 6) + 0.1, 0.27, 10) for i in range(6)],
        _ring(0, 0.1, 0.22, 10),
    ],
    'cone': [[(-0.42, 0.05), (0.42, 0.05), (0, -0.9)], _ring(0, 0.15, 0.46, 14, 0, math.pi), _ring(0, 0.52, 0.32, 12)],
    'loaf': [[(-0.85, -0.3), (-0.9, 0.05), (-0.6, 0.32), (0, 0.42), (0.6, 0.32), (0.9, 0.05), (0.85, -0.3)]],
    'pig': [
        _ring(0, 0.05, 0.5, 14, 0, math.tau, 1.35),
        _ring(-0.72, 0.15, 0.26, 10),
        _bar(-0.4, -0.3, -0.4, -0.75, 0.16),
        _bar(0.4, -0.3, 0.4, -0.75, 0.16),
        _bar(0.62, 0.2, 0.85, 0.4, 0.07),
    ],
    'grapes': [
        *[_ring(x, z, 0.19, 9) for x, z in ((-0.4, 0.3), (0, 0.3), (0.4, 0.3), (-0.2, -0.05), (0.2, -0.05), (0, -0.4))],
        [(-0.05, 0.5), (0.05, 0.5), (0.35, 0.85), (0.05, 0.75)],
    ],
    'dress': [
        [
            (-0.25, 0.85),
            (-0.12, 0.7),
            (0.12, 0.7),
            (0.25, 0.85),
            (0.3, 0.4),
            (0.18, 0.1),
            (0.6, -0.8),
            (-0.6, -0.8),
            (-0.18, 0.1),
            (-0.3, 0.4),
        ]
    ],
    'ring': [
        _ring(0, -0.2, 0.52, 16),
        [(-0.28, 0.38), (0.28, 0.38), (0.45, 0.62), (0.25, 0.85), (-0.25, 0.85), (-0.45, 0.62)],
    ],
    'note': [
        _ring(-0.4, -0.5, 0.25, 12),
        _ring(0.45, -0.35, 0.25, 12),
        _bar(-0.2, -0.5, -0.2, 0.7, 0.10),
        _bar(0.65, -0.35, 0.65, 0.85, 0.10),
        _bar(-0.24, 0.65, 0.69, 0.82, 0.20),
    ],
    'hammer': [_bar(0, -0.85, 0, 0.4, 0.18), [(-0.55, 0.35), (-0.55, 0.75), (0.3, 0.75), (0.75, 0.5), (0.3, 0.38)]],
    'spool': [
        _bar(-0.45, 0.7, 0.45, 0.7, 0.18),
        _bar(-0.45, -0.7, 0.45, -0.7, 0.18),
        [(-0.3, 0.55), (0.3, 0.55), (0.3, -0.55), (-0.3, -0.55)],
    ],
    'leaf': [_bar(0, -0.85, 0, 0.2, 0.09), [(0, 0.85), (0.4, 0.4), (0.3, -0.1), (0, -0.35), (-0.3, -0.1), (-0.4, 0.4)]],
}
HOLES = {
    'scissors': [(-0.55, -0.55, 0.17), (0.55, -0.55, 0.17)],
    'spectacles': [(-0.48, 0, 0.29), (0.48, 0, 0.29)],
    'key': [(-0.55, 0, 0.20)],
    'ring': [(0, -0.2, 0.38)],
}


def icon(mk, m, ground, name, x, y, z, s, dep=0.010):
    for p in ICONS[name]:
        mk.prism([(x - a * s, z + b * s) for a, b in p], y, y + dep, m)
    for a, b, r in HOLES.get(name, ()):
        mk.prism(
            [(x - a * s + r * s * p, z + b * s + r * s * q) for p, q in _ring(0, 0, 1, 12)],
            y + dep,
            y + dep + 0.002,
            ground,
        )


@kit
def shop_blade(
    mk: Mesh,
    M: dict,
    st: str = 'round',
    text: Any = None,
    pic: str | None = None,
    font: str = 'playfair-display',
    c: str = 'bottle',
    tc: str = 'gold',
    good: str | None = None,
    s: float = 1.0,
) -> None:
    """what hangs at right angles to the wall, z 0 = its middle. st: round, oval, rect, shield, box (lit), neon (letters above each other), pole (barber), good (a thing, far too large)"""
    if mk.lod == 2:
        return
    bd, m, iron = PAINT(M, c), ink(M, tc), M['iron']
    near = mk.lod == 0

    def both(draw):  # the same on both faces
        for q in (-1, 1):
            t = meshkit.Mesh(mk.lod)
            draw(t)
            mk.merge(t, (0, 0.47, 0), -q * math.pi / 2)

    if st == 'pole':
        mk.box(-0.05, 0.05, 0, 0.03, -0.45, 0.45, M['steel'])
        [mk.box(-0.012, 0.012, 0, 0.16, q - 0.012, q + 0.012, M['steel']) for q in (-0.33, 0.33)]
        mk.lathe([(0.05, -0.44), (0.085, -0.38), (0.085, -0.33), (0.07, -0.32), (0.07, -0.30)], 0, 0.16, M['steel'], 14)
        mk.lathe(
            [(0.07, 0.30), (0.07, 0.32), (0.085, 0.33), (0.085, 0.38), (0.05, 0.45), (0.02, 0.47)],
            0,
            0.16,
            M['steel'],
            14,
        )
        n, k = 12, 10 if near else 5  # the stripes wind around it
        for i in range(k):
            for j in range(n):

                def P(a, b):
                    return (
                        0.066 * math.cos(b * math.tau / n),
                        0.16 + 0.066 * math.sin(b * math.tau / n),
                        -0.30 + 0.6 * a / k,
                    )

                cell = ('c_red', 'c_white', 'c_blue', 'c_white')[(i + j // 1) % 12 // 3]
                u = A.uv(cell)
                q = ((u[0] + u[2]) / 2, (u[1] + u[3]) / 2)
                mk.add(
                    [P(i, j), P(i, j + 1), P(i + 1, j + 1), P(i + 1, j)],
                    [(0, 1, 2, 3)],
                    M['shop'][1],
                    uvs=[q] * 4,
                    smooth=True,
                    closed=False,
                )
        return
    if st == 'neon':
        t = text[:7]
        H = 0.23 * len(t) + 0.12
        mk.box(-0.07, 0.07, 0.16, 0.50, -H / 2, H / 2, M['front']['black'], 0.015)
        [mk.box(-0.012, 0.012, 0, 0.17, q - 0.012, q + 0.012, M['steel']) for q in (-H * 0.35, H * 0.35)]
        for e in (-1, 1):
            q = meshkit.Mesh(mk.lod)
            [q.text(k, 0.24, m, 0, 0.07, H / 2 - 0.06 - 0.23 * (i + 0.5), 0.02, 0.26, font) for i, k in enumerate(t)]
            mk.merge(q, (0, 0.33, 0), -e * math.pi / 2)
        return
    if st == 'box':
        mk.box(-0.08, 0.08, 0.14, 0.82, -0.26, 0.26, M['alu_dark'], 0.01)
        [mk.box(-0.012, 0.012, 0, 0.15, q - 0.012, q + 0.012, M['alu_dark']) for q in (-0.15, 0.15)]
        both(
            lambda t: (
                (
                    lit(t, M, 'c_' + c, -0.32, 0.32, 0.081, -0.24, 0.24),
                    icon(t, m, bd, pic, 0, 0.081, 0.06 if text else 0, 0.13 if text else 0.20),
                    text and t.text(text, 0.11, m, 0, 0.081, -0.16, 0.004, 0.58, font),
                )
                if pic
                else (
                    lit(t, M, 'c_' + c, -0.32, 0.32, 0.081, -0.24, 0.24),
                    t.text(text, 0.19, m, 0, 0.081, 0, 0.006, 0.58, font),
                )
            )
        )
        return
    # an iron arm with a scroll
    mk.tube([(0, 0, 0.36), (0, 0.86, 0.36)], 0.012, iron, 6)
    mk.box(-0.03, 0.03, 0, 0.015, 0.08, 0.44, iron)
    if near:
        mk.tube(
            [(0, 0, 0.10)]
            + [(0, 0.06 + 0.30 * (1 - math.cos(q * 0.32)), 0.12 + 0.22 * math.sin(q * 0.314)) for q in range(1, 6)],
            0.008,
            iron,
            6,
        )
        mk.tube(
            [(0, 0.86 + 0.035 * math.cos(q), 0.36 + 0.035 * math.sin(q) + 0.035) for q in [i * 0.7 for i in range(9)]],
            0.007,
            iron,
            5,
        )
    for y in (0.27, 0.67):
        mk.tube([(0, y, 0.24), (0, y, 0.36)], 0.005, iron, 4)
    if st == 'good':
        R = Room(mk, M, outside=True)
        a, b, H = size(good)
        k = 0.52 / max(a, b, H) * s
        R.good(good, 0, 0.47, 0.20 - H * k, math.pi / 2 if a > b else 0, k)
        mk.tube([(0, 0.27, 0.24), (0, 0.67, 0.24)], 0.006, iron, 4)
        mk.tube([(0, 0.47, 0.24), (0, 0.47, 0.18)], 0.006, iron, 4)
        return
    sh = {
        'round': _ring(0, -0.04, 0.29, 24),
        'oval': _ring(0, -0.02, 0.25, 24, 0, math.tau, 1.42),
        'rect': [(-0.33, -0.26), (0.33, -0.26), (0.33, 0.24), (-0.33, 0.24)],
        'shield': [(-0.27, 0.24), (0.27, 0.24), (0.27, -0.05)]
        + [(0.27 * math.cos(q * 0.314), -0.05 - 0.27 * math.sin(q * 0.314)) for q in range(1, 5)]
        + [(-0.27, -0.05)],
    }[st]
    mk.prism([(y + 0.47, z) for y, z in sh], -0.02, 0.02, m if near else bd, 'yz')
    if near:
        mk.prism([(y * 0.93 + 0.47, z * 0.93 - 0.002) for y, z in sh], -0.024, 0.024, bd, 'yz')
    both(
        lambda t: (
            pic and icon(t, m, bd, pic, 0, 0.024, -0.02 if not text else 0.05, 0.17 if not text else 0.12),
            text
            and t.text(
                text,
                0.14 if not pic else 0.085,
                m,
                0,
                0.024,
                -0.03 if not pic else -0.14,
                0.006,
                0.5 if st != 'round' else 0.46,
                font,
            ),
        )
    )


# ------------------------------------------------------------------------ awnings
@kit
def shop_awning(
    mk, M, w, d=1.2, drop=0.55, st='slope', c='green', c2=None, text=None, font='montserrat', edge='scallop'
):
    """slope: sun blind on folding arms; box: fixed, closed at the sides; dome: a ribbed half dome. c, c2: colours of the stripes"""
    a = w / 2
    n = max(4, 2 * round(w / 0.44) + 1) if c2 else max(1, round(w / 0.9))

    def cell(i):
        return 'c_' + (c2 if c2 and i % 2 else c)

    near = mk.lod == 0
    m = M['shop'][4]

    def face(ps, k):  # seen from both sides
        """a face of the cloth with the picture k"""
        u = A.uv(k)
        q = ((u[0] + u[2]) / 2, (u[1] + u[3]) / 2)
        n = meshkit.unit(meshkit.cross(meshkit.sub(ps[1], ps[0]), meshkit.sub(ps[-1], ps[0])))
        e = 0.003
        mk.add(
            [tuple(p[i] + n[i] * e for i in range(3)) for p in ps],
            [tuple(range(len(ps)))],
            m,
            uvs=[q] * len(ps),
            closed=False,
        )
        mk.add(
            [tuple(p[i] - n[i] * e for i in range(3)) for p in ps],
            [tuple(reversed(range(len(ps))))],
            m,
            uvs=[q] * len(ps),
            closed=False,
        )

    if mk.lod == 2:
        for i in range(n if c2 else 1):

            def e(j):
                return a - 2 * a * j / (n if c2 else 1)

            face([(e(i), 0.05, 0), (e(i + 1), 0.05, 0), (e(i + 1), d, -drop), (e(i), d, -drop)], cell(i))
        return
    if st == 'dome':
        k, g = 5 if near else 3, 12 if near else 6

        def P(i, j):
            return (
                a * math.cos(math.pi * i / g),
                0.03 + d * math.sin(math.pi * i / g) ** 0.8 * math.sin(math.pi / 2 * j / k),
                -drop * (1 - math.cos(math.pi / 2 * j / k)) ** 1.0,
            )

        for i in range(g):
            for j in range(k):
                face([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], cell(i))
            p, q = P(i, k), P(i + 1, k)
            face([p, q, (q[0], q[1], q[2] - 0.18), (p[0], p[1], p[2] - 0.18)], cell(i))
        for i in range(0, g + 1, 2):
            mk.tube(
                [(p[0], p[1] - 0.006, p[2] - 0.006) for p in [P(i, j) for j in range(k + 1)]], 0.008, M['alu_dark'], 4
            )
        return
    k = 8 if near and st == 'slope' else 1 if st == 'box' else 3

    def Y(j):
        return 0.05 + (d - 0.05) * j / k

    def Z(j):
        return -drop * j / k - (0.05 * math.sin(math.pi * j / k) if st == 'slope' else 0)

    for i in range(n):
        x0, x1 = a - 2 * a * i / n, a - 2 * a * (i + 1) / n
        for j in range(k):
            face([(x0, Y(j), Z(j)), (x1, Y(j), Z(j)), (x1, Y(j + 1), Z(j + 1)), (x0, Y(j + 1), Z(j + 1))], cell(i))
        b = max(1, round((x0 - x1) / 0.22))
        q = (x0 - x1) / b
        for e in range(b):  # valance
            p0, p1 = x0 - q * e, x0 - q * (e + 1)
            xm = (p0 + p1) / 2
            H = 0.20
            low = (
                [(p1, d, -drop - H), (p0, d, -drop - H)]
                if edge == 'straight' or not near
                else [
                    (xm + q / 2 * math.cos(t), d, -drop - H * 0.72 - 0.07 * math.sin(t))
                    for t in [math.pi * (1 - o / 6) for o in range(7)]
                ]
                if edge == 'scallop'
                else [(p1, d, -drop - H * 0.7), (xm, d, -drop - H * 1.15), (p0, d, -drop - H * 0.7)]
            )
            face([(p0, d, -drop), (p1, d, -drop), *low], cell(i) if c2 else cell(0))
    if st == 'box':
        for s in (-1, 1):
            face([(s * a, 0.05, 0), (s * a, d, -drop), (s * a, d, -drop - 0.2), (s * a, 0.05, -drop - 0.2)], cell(0))
        for s in (-1, 1):
            mk.tube(
                [(s * (a - 0.02), 0.03, -drop - 0.17), (s * (a - 0.02), d - 0.02, -drop - 0.17)],
                0.010,
                M['alu_dark'],
                4,
            )
    else:
        for s in (-1, 1):
            x = s * (a - 0.08)
            mk.tube(
                [(x, 0.05, -0.08), (x - s * 0.12, (d + 0.05) / 2, -drop * 0.5 - 0.16), (x, d - 0.02, -drop - 0.02)],
                0.013,
                M['alu_dark'],
                6,
            )
        mk.box(-a - 0.03, a + 0.03, 0, 0.11, -0.02, 0.10, M['ac'], 0.02)
    mk.box(-a - 0.01, a + 0.01, d - 0.028, d - 0.004, -drop - 0.025, -drop + 0.005, M['alu_dark'])
    if text and near:
        mk.text(
            text,
            0.15,
            M['letters'] if c not in ('white', 'cream', 'sand', 'yellow') else M['front']['navy'],
            0,
            d + 0.010,
            -drop - 0.095,
            0.004,
            w * 0.8,
            'montserrat' if font in SCRIPT else font,
            1.1,
        )  # (thin joined letters break up at this size)


@kit
def hanging_basket(mk, M, seed=0):
    """flowers in a basket on a bracket, z 0 = the bracket"""
    if mk.lod == 2:
        return
    r = random.Random(seed)
    R = Room(mk, M, seed=seed, outside=True)
    mk.tube([(0, 0, 0), (0, 0.36, 0.03)], 0.010, M['iron'], 5)
    mk.tube([(0, 0, -0.16), (0, 0.20, 0.015)], 0.007, M['iron'], 4)
    for k in range(3):
        q = k * 2.1
        mk.tube([(0, 0.34, 0.02), (0.15 * math.cos(q), 0.34 + 0.15 * math.sin(q), -0.36)], 0.003, M['iron'], 3)
    R.turned([(0.05, -0.50), (0.13, -0.44), (0.17, -0.35)], 0, 0.34, 0, 'c_choc', 10, 'c_leaf')
    names = [k for k in A.STICKERS if k.split('_')[0] in ('rose', 'daisy', 'tulip')]
    c = r.choice(names)
    for k in range(6):
        q = k * 1.05
        R.flowers(
            0.09 * math.cos(q), 0.34 + 0.09 * math.sin(q), -0.40, 0.30, 0.27, c if k % 3 else r.choice(names), q, 1
        )
    for k in range(5):
        q = k * 1.26
        mk.card(
            *[
                (0.17 * math.cos(q) + e * 0.11 * math.sin(q), 0.34 + 0.17 * math.sin(q) - e * 0.11 * math.cos(q), z)
                for e, z in ((-1, -0.34), (1, -0.34), (1, -0.62), (-1, -0.62))
            ],
            M['shop_cut'][1],
            A.uv(f'green_{r.randrange(6)}', True),
        )


# ------------------------------------------------------------------------ on the pavement. Origin: middle of the side at the wall
@kit
def shop_stand(mk: Mesh, M: dict, kind: str, seed: int = 0, lang: str = 'es', w: float = 1.4) -> None:
    """goods in front of the shop: crates of fruit, flowers, postcards, books..."""
    if mk.lod == 2 and not mk.mid:
        return
    R = Room(mk, M, h=2.4, seed=seed, outside=True)
    r = R.rnd
    a = w / 2
    wood = r.choice(['m_pine', 'm_oak', 'm_walnut', 'm_painted'])
    col = 'c_' + r.choice(['green', 'navy', 'red', 'teal', 'mustard', 'white', 'wine'])
    if kind == 'flowers':  # buckets on steps
        for i, z in enumerate((0.02, 0.26, 0.52)):
            y = 0.84 - 0.28 * i
            if i:
                R.box(-a, a, y - 0.27, y, 0, z, wood)
            R.fill(-a, a, y - 0.01, z, 0.56, 0.27, ['bouquet', 'bouquet', 'bouquet', 'plant'], gap=0.004)
    elif kind == 'pots':
        R.box(-a, a, 0.06, 0.30, 0, 0.28, wood)
        R.fill(-a, a, 0.29, 0.28, 0.44, 0.22, ['plant', 'plant', 'bouquet'], gap=0.02)
        R.fill(
            -a, a, 0.60, 0.02, 0.42, 0.26, ['plant', 'plant', 'good:clay_pot', 'bouquet', 'good:watering_can'], gap=0.03
        )
    elif kind == 'fruit':
        for i, z in enumerate((0.32, 0.56, 0.80)):
            y = 0.98 - 0.32 * i
            R.box(-a, a, y - 0.31, y, 0, z, wood)
            R.fill(-a, a, y - 0.005, z, 0.2, 0.305, ['fruit'], gap=0.004)
        for x in (-a + 0.02, a - 0.02):
            R.rod([(x, 0.06, 0), (x, 0.06, 1.35)], 0.012, 'steel')
        R.rod([(-a + 0.02, 0.06, 1.33), (a - 0.02, 0.06, 1.33)], 0.010, 'steel')
        [R.good('bananas', -a + 0.3 + i * 0.45, 0.16, 1.10, r.uniform(0, 6), 1.1) for i in range(int((w - 0.3) / 0.45))]
    elif kind == 'books':  # a barrow
        for x in (-a + 0.22, a - 0.22):
            for y in (0.10, 0.50):
                mk.lathe(
                    [(0.10, -0.018), (0.10, 0.018)], x, y, M['tyre'] if 'tyre' in M else M['iron'], 14, z=0.10, axis='y'
                )
        for x in (-a + 0.05, a - 0.05):
            R.box(x - 0.02, x + 0.02, 0.08, 0.54, 0.10, 0.98, wood, faces='flrtk')
        for z, y in ((0.32, 0.54), (0.72, 0.46)):
            R.box(-a + 0.05, a - 0.05, 0.08, y, z - 0.03, z, wood)
            R.box(-a + 0.05, a - 0.05, y - 0.015, y, z, z + 0.09, wood, faces='ftk')
            R.fill(-a + 0.08, a - 0.08, y - 0.03, z, 0.30, 0.3, ['books', 'books', 'cover'], gap=0.004)
    elif kind == 'clothes':
        R.rail(-a + 0.08, a - 0.08, 0.30, 1.50)
        [R.box(x - 0.02, x + 0.02, 0.06, 0.54, 0, 0.04, 'c_steel') for x in (-a + 0.08, a - 0.08)]
    elif kind == 'cards':  # turning rack
        R.rod([(0, 0.34, 0.03), (0, 0.34, 1.72)], 0.016, 'steel')
        R.turned([(0.24, -0.06), (0.24, 0.03), (0.03, 0.06)], 0, 0.34, 0, 'c_coal', 12)
        for k in range(4):
            q = k * math.pi / 2 + 0.5
            t = meshkit.Mesh(mk.lod)
            T = Room(t, M, seed=seed * 4 + k, outside=True)
            for z in (0.62, 0.90, 1.18, 1.46):
                T.fill(-0.17, 0.17, 0.19, z, 0.25, 0.10, ['cover', 'mag', 'home'], gap=0.012)
                T.box(-0.17, 0.17, 0.10, 0.20, z - 0.012, z, 'c_steel', faces='ftb')
            mk.merge(t, (0, 0.34, 0), q)
    elif kind == 'table':  # souvenirs, hats, bags on a cloth
        R.box(-a, a, 0.06, 0.62, 0.0, 0.72, f'cloth_{r.randrange(18)}')
        R.fill(
            -a,
            a,
            0.60,
            0.72,
            0.34,
            0.27,
            ['good:hat', 'bag', 'good:plate_carved', 'cups', 'plush', 'good:basket_flat'],
            gap=0.03,
        )
        R.box(-a, a, 0.06, 0.32, 0.72, 0.92, wood)
        R.fill(
            -a,
            a,
            0.31,
            0.92,
            0.42,
            0.25,
            ['bag', 'plush', 'good:vase_4*.7', 'cover', 'folded', 'good:elephant'],
            gap=0.02,
        )
    elif kind == 'tools':
        R.good('broom', -a + 0.22, 0.30, 0, 0, 1)
        R.good('ladder', a - 0.35, 0.34, 0, math.pi / 2, 0.80)
        R.fill(
            -a + 0.46,
            a - 0.66,
            0.62,
            0.0,
            0.5,
            0.46,
            ['good:bucket_wood', 'good:watering_can', 'good:toolbox', 'paint'],
            gap=0.05,
        )
        R.fill(-a + 0.46, a - 0.66, 0.20, 0.0, 0.75, 0.20, ['paint', 'paint'], gap=0.02)
    elif kind == 'board':  # an A-board, read from both ways along the street
        c = r.choice([f'menu_{r.randrange(4)}', f'menu_{r.randrange(4)}', f'poster_{r.randrange(16)}'])
        W, H = A.DRAWN[c][2:]
        k = 0.84 / H
        b = min(0.62, W * k)
        fr = 'c_' + r.choice(['choc', 'black', 'red', 'green', 'white'])
        for s in (-1, 1):
            t = meshkit.Mesh(mk.lod)
            T = Room(t, M, outside=True)
            g = 0.24

            def P(x, z, o=0.0):
                return (x, g * (1 - z / 1.02) + 0.012 + o, z)

            T.quad(P(b / 2, 0.08), P(-b / 2, 0.08), P(-b / 2, 0.95), P(b / 2, 0.95), c)
            for x0, x1, z0, z1 in (
                (-b / 2 - 0.035, -b / 2, 0, 1.0),
                (b / 2, b / 2 + 0.035, 0, 1.0),
                (-b / 2, b / 2, 0.95, 1.0),
                (-b / 2, b / 2, 0.04, 0.08),
            ):
                T.quad(P(x1, z0, 0.012), P(x0, z0, 0.012), P(x0, z1, 0.012), P(x1, z1, 0.012), fr)
                T.quad(P(x0, z0, -0.012), P(x1, z0, -0.012), P(x1, z1, -0.012), P(x0, z1, -0.012), fr)
                T.quad(P(x1, z0, -0.012), P(x1, z0, 0.012), P(x1, z1, 0.012), P(x1, z1, -0.012), fr)
                T.quad(P(x0, z0, 0.012), P(x0, z0, -0.012), P(x0, z1, -0.012), P(x0, z1, 0.012), fr)
            mk.merge(t, (0, 0.42, 0), s * math.pi / 2)
    elif kind == 'barrel':  # to stand at with a drink
        R.good('barrel', 0, 0.55, 0, r.uniform(0, 6), 1.12)
        z = size('barrel')[2] * 1.12
        g = r.choice(['metal_stool', 'bar_stool'])
        [R.good(g, s * 0.72, 0.55 + r.uniform(-0.1, 0.1), 0, r.uniform(0, 6)) for s in (-1, 1)]
        R.fill(-0.30, 0.30, 0.74, z, 0.34, 0.3, ['bottle:1', 'glasses_row:2', 'good:plate', 'cups'], gap=0.05)
    elif kind == 'bench':
        R.box(-a, a, 0.10, 0.46, 0.42, 0.46, wood)
        [R.box(x - 0.03, x + 0.03, 0.12, 0.44, 0, 0.42, 'c_coal') for x in (-a + 0.2, a - 0.2)]
        R.box(-a, a, 0.06, 0.10, 0.58, 0.84, wood, faces='flrtbk')
        [R.box(x - 0.02, x + 0.02, 0.07, 0.095, 0.4, 0.84, 'c_coal') for x in (-a + 0.2, a - 0.2)]
        R.fill(-a + 0.1, a - 0.1, 0.42, 0.46, 0.4, 0.3, ['plant', 'good:pillow_1*.7', 'baguette'], gap=0.5, dense=0.1)
    elif kind == 'mags':
        for i in range(4):
            z = 0.30 + 0.30 * i
            y = 0.42 - 0.07 * i
            R.box(-a, a, 0.06, y, z - 0.02, z, 'c_steel', faces='flrtb')
            R.fill(-a + 0.02, a - 0.02, y - 0.005, z, 0.28, 0.1, ['mag', 'mag', 'mag', 'cover'], gap=0.006)
        for x in (-a, a - 0.02):
            R.box(x, x + 0.02, 0.05, 0.09, 0, 1.45, 'c_steel')
        plain(mk, M, col, -a, a, 0.05, 0.08, 1.42, 1.62)
    elif kind == 'shoes':
        for i, z in enumerate((0.42, 0.68)):
            R.box(-a, a, 0.34 - 0.28 * i, 0.62 - 0.28 * i, 0, z, col)
            R.fill(-a, a, 0.61 - 0.28 * i, z, 0.2, 0.275, ['shoes'], gap=0.02)
    elif kind == 'old':
        x = -a
        for g, k, t in (
            ('chair_wicker', 1, math.pi),
            ('side_table', 0.9, 0),
            ('suitcase', 1, math.pi),
            ('armchair_old', 0.9, math.pi),
        ):
            q = size(g)[0] * k
            if x + q <= a:
                R.good(g, x + q / 2, 0.42, 0, t + r.uniform(-0.15, 0.15), k)
                (
                    R.fill(
                        x + 0.02,
                        x + q - 0.02,
                        0.55,
                        size(g)[2] * k,
                        0.5,
                        0.3,
                        ['good:vase_old', 'good:brass_pot*.7', 'good:horse', 'good:mantel_clock'],
                    )
                    if g == 'side_table'
                    else None
                )
                x += q + 0.07
    elif kind == 'toys':
        R.box(-a, a, 0.08, 0.60, 0, 0.42, col, front=f'pack_{r.randrange(36)}')
        R.fill(
            -a, a, 0.58, 0.42, 0.4, 0.25, ['good:football', 'good:duck', 'plush', 'blocks', 'good:rugby_ball'], gap=0.02
        )
        R.fill(-a, a, 0.32, 0.42, 0.5, 0.24, ['plush', 'pack', 'globe'], gap=0.02)
    elif kind == 'cone':  # the big ice cream
        x, y = 0, 0.36
        R.turned([(0.20, 0), (0.20, 0.06), (0.06, 0.10)], x, y, 0, 'c_white', 14)
        R.turned([(0.05, 0.08), (0.21, 0.95), (0.23, 0.95), (0.23, 1.02)], x, y, 0, 'm_pine', 14)
        for i, c in enumerate(r.sample(range(12), 3)):
            q = 0.23 - 0.025 * i
            R.turned(
                [(q * 0.8, 0), (q * 1.05, 0.07), (q, 0.16), (q * 0.6, 0.24), (0, 0.27)],
                x + 0.03 * (i % 2),
                y,
                1.00 + 0.19 * i,
                f'gelato_{c}',
                14,
            )
    elif kind == 'menu':
        R.turned([(0.17, 0), (0.17, 0.02), (0.02, 0.04), (0.02, 1.02)], 0, 0.30, 0, 'c_coal', 10)
        c = f'menu_{r.randrange(4)}'
        R.quad((0.20, 0.42, 1.0), (-0.20, 0.42, 1.0), (-0.20, 0.22, 1.36), (0.20, 0.22, 1.36), c)
        R.quad((-0.215, 0.425, 0.98), (0.215, 0.425, 0.98), (0.215, 0.21, 1.375), (-0.215, 0.21, 1.375), 'c_choc')
    elif kind == 'topiary':
        p = 'c_' + r.choice(['white', 'coal', 'copper', 'grey'])
        R.box(-0.19, 0.19, 0.10, 0.48, 0, 0.38, p, top='c_choc', faces='flrtk')
        R.rod([(0, 0.29, 0.36), (0, 0.29, 0.95)], 0.02, 'brown')
        for k in range(12 if mk.lod == 0 else 5):
            t, q = k * 2.4, math.acos(1 - 2 * (k + 0.5) / 12)
            X, Y, Z = 0.13 * math.sin(q) * math.cos(t), 0.13 * math.sin(q) * math.sin(t), 0.13 * math.cos(q)
            R.flowers(X, 0.29 + Y, 1.0 + Z, 0.32, 0.30, 'green_0' if k % 3 else 'green_4', t, 2)
    elif kind == 'freezer':
        R.box(-a, a, 0.08, 0.70, 0.06, 0.82, 'c_white', front=col)
        R.front(-a + 0.1, a - 0.1, 0.703, 0.22, 0.70, f'gelato_{r.randrange(12)}')
        plain(mk, M, 'c_steel', -a, a, 0.08, 0.70, 0.82, 0.88)
        plain(mk, M, 'c_ice', -a + 0.05, a - 0.05, 0.14, 0.64, 0.88, 0.89)
    else:
        raise KeyError(kind)


@kit
def cafe_set(mk: Mesh, M: dict, st: str = 'bistro', n: int = 2, seed: int = 0, c: str = 'c_white') -> None:
    """a table with its chairs, the first two along Y (scripts/street_life.py seats people there)"""
    if mk.lod == 2 and not mk.mid:
        return
    R = Room(mk, M, h=2.4, seed=seed, outside=True)
    r = R.rnd
    if st == 'barrel':
        R.good('barrel', 0, 0, 0, seed, 1.15)
        z = size('barrel')[2] * 1.15
        R.fill(-0.3, 0.3, 0.15, z, 0.34, 0.3, ['bottle:1', 'glasses_row:2', 'good:plate'], gap=0.05)
        [
            R.good(
                'metal_stool' if seed % 2 else 'bar_stool', 0.72 * math.sin(q), 0.72 * math.cos(q), 0, r.uniform(0, 6)
            )
            for q in [i * math.tau / n for i in range(n)]
        ]
        return
    chair, turn, k = {
        'bistro': ('chair_wicker', 0, 0.94),
        'wood': ('chair_wood', 0, 1.0),
        'dark': ('chair_dining', math.pi, 0.98),
        'plastic': ('chair_plastic', 0, 1.0),
    }[st]
    for i in range(n):
        q = (0, math.pi, math.pi / 2, -math.pi / 2)[i]
        R.good(chair, -0.62 * math.sin(q), 0.62 * math.cos(q), 0, q + turn + r.uniform(-0.12, 0.12), k)
    if st == 'plastic':
        R.box(-0.36, 0.36, -0.36, 0.36, 0.69, 0.72, 'c_white', faces='flrtbk')
        [
            R.box(x - 0.025, x + 0.025, y - 0.025, y + 0.025, 0, 0.69, 'c_white', faces='flrk')
            for x in (-0.3, 0.3)
            for y in (-0.3, 0.3)
        ]
    elif st == 'wood':
        R.good('round_table', 0, 0, 0, 0, 0.74)
        R.turned([(0.36, 0.53), (0.36, 0.72)], 0, 0, 0, f'cloth_{seed % 18}', 14, f'cloth_{seed % 18}')
    else:
        R.turned([(0.20, 0), (0.20, 0.02), (0.025, 0.05), (0.025, 0.70)], 0, 0, 0, 'c_coal', 12)
        R.turned(
            [(0.31, 0.70), (0.32, 0.705), (0.32, 0.725)],
            0,
            0,
            0,
            'c_steel' if st == 'dark' else 'm_marble',
            18,
            'm_marble' if st == 'bistro' else 'm_walnut',
        )
    R.fill(-0.20, 0.20, 0.12, 0.725, 0.3, 0.24, ['cups', 'good:plate', 'glasses_row:2', 'bottle:1'], gap=0.04)
