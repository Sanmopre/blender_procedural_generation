"""Building families beyond the Spanish ones of facade.py. Same rules: a family only decides where openings (F.cut), mouldings
(F.strip) and pieces (F.put, modelled in blender/world_kits.py and facade_kits.py) go on one run of facade.

  loft      brick warehouse turned flats: big multi-pane windows, piers, bracketed cornice, fire escapes, shops
  condo     recent block of flats: brick or panels, wide openings, glass balconies, planted penthouse
  tower     office tower: a curtain wall of 3 m modules, tall lobby, crown.  st['skin']: glass, fins, bands, grid
  house     detached family house: sidings, sash windows with casings, porch, garage
  cottage   stone village house: small windows under timber or stone lintels, plank door, climbers
  timber    half-timbered town house: posts, braces and rails around every window
  church    nave with buttresses and tall windows, bell tower with clock
  barn      plank or stone barn with big doors
  shed      industrial shed: metal cladding, loading docks, light bands, company name
  factory   brick factory: arched multi-pane windows, sawtooth roof
  medit     white seaside house: blue or green woodwork, small balconies, roof terrace
  resort    seaside hotel: a glazed terrace for every room

g['front']: 1 the run looks at the street, 0 a side, -1 the back.  Walls and roofs are numbers in the lists M['wall'] and
M['tile'] / M['top'] of blender/materials.py.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

import math

if TYPE_CHECKING:
    from facade import Facades


BASE = {
    'fr': 0,
    'dado': 0,
    'rustic': 0,
    'corner': 'none',
    'sur': 'none',
    'bal': 'bars',
    'arched': 0,
    'bay_w': 3.0,
    'pitched': 0,
    'cornice': 'thin',
    'shops': 0,
    'upper_h': 3.0,
    'ground_h': 3.5,
    'street': '',
    'plate': 0,
    'roof_mat': 0,
}
DEFAULTS = {
    'loft': {
        'walls': [26, 28, 4, 27, 25],
        'upper_h': 3.6,
        'ground_h': 4.4,
        'bay_w': 3.5,
        'fr': 3,
        'shops': 1,
        'top': 3,
    },
    'condo': {
        'walls': [27, 25, 29, 32, 26],
        'upper_h': 3.05,
        'ground_h': 4.2,
        'bay_w': 3.9,
        'fr': 3,
        'shops': 1,
        'top': 4,
        'bal': 'glass',
    },
    'tower': {'walls': [32], 'upper_h': 3.8, 'ground_h': 7.6, 'bay_w': 3.0, 'fr': 3, 'top': 4, 'skin': 'glass'},
    'house': {'walls': [12, 13, 14, 15, 16], 'upper_h': 2.75, 'ground_h': 3.0, 'bay_w': 2.9, 'pitched': 1},
    'cottage': {'walls': [18, 19, 20, 21], 'upper_h': 2.45, 'ground_h': 2.65, 'bay_w': 2.7, 'pitched': 1, 'fr': 0},
    'timber': {
        'walls': [0, 1, 7, 2, 3],
        'upper_h': 2.8,
        'ground_h': 3.3,
        'bay_w': 2.5,
        'pitched': 1,
        'fr': 1,
        'plate': 1,
        'pitch': 52,
        'cap': 14,
        'over': 0.3,
    },
    'church': {'walls': [19], 'upper_h': 4.4, 'ground_h': 4.4, 'bay_w': 3.6, 'pitched': 1},
    'barn': {'walls': [22], 'upper_h': 2.4, 'ground_h': 3.4, 'pitched': 1},
    'shed': {'walls': [23, 24], 'upper_h': 4.0, 'ground_h': 4.4, 'pitched': 1, 'fr': 3, 'top': 3},
    'factory': {'walls': [26], 'upper_h': 4.0, 'ground_h': 4.6, 'bay_w': 3.3, 'fr': 3, 'top': 3},
    'medit': {
        'walls': [30, 30, 30, 33, 34, 35],
        'upper_h': 2.9,
        'ground_h': 3.4,
        'bay_w': 2.9,
        'fr': 4,
        'bal': 'classic',
        'top': 0,
        'shops': 0,
    },
    'resort': {
        'walls': [30, 30, 33],
        'upper_h': 3.0,
        'ground_h': 4.0,
        'bay_w': 3.7,
        'fr': 0,
        'bal': 'glass',
        'shops': 1,
        'top': 0,
    },
}


def bays(g: dict, st: dict, margin: float = 0.5, deep: float = 0.35) -> tuple[float, float, int]:
    """(start, bay width, number) of the bays, clear of inner corners"""
    m0, m1 = g['in_s'] * deep, g['in_e'] * deep
    L = g['L'] - m0 - m1
    n = max(1, int((L - margin) / st['bay_w']))
    return m0, L / n, n


def floors(g: dict, st: dict) -> Iterator[tuple[int, float]]:
    for f in range(g['ff'], g['floors']):
        yield f, 0.0 if f == 0 else st['ground_h'] + (f - 1) * st['upper_h']


# ======================================================================== city
def loft(F, g, st):
    """old warehouse turned into homes: brick, large windows with many bars, fire stairs"""
    rnd, L, gh, H = F.rnd, g['L'], st['ground_h'], st['upper_h']
    z0, z1, low, street = g['z0'], g['z1'], g['z0'] < 0.01, g['street']
    wall = f'wall:{st["wall_mat"]}'
    parapet(F, g, st, wall, 'cornice' if street else 'stone')
    if not g['win'] or L < 1.6:
        return
    m0, bw, n = bays(g, st)
    if street:
        F.strip('stone', -0.06, L + 0.06, -0.1, 0.10, gh - 0.30, gh - 0.02)
        if low:
            F.strip('granite', -0.05, L + 0.05, -0.12, 0.05, -1.2, 0.55)
        for f in range(max(2, g['ff'] + 1), g['floors']):
            F.strip('stone', -0.03, L + 0.03, -0.1, 0.045, gh + (f - 1) * H - 0.02, gh + (f - 1) * H + 0.12)
        if n > 1 and bw > 2.9:  # brick piers between the bays
            for b in range(n + 1):
                u = min(max(m0 + b * bw, 0.30), L - 0.30)
                F.strip(wall, u - 0.28, u + 0.28, -0.1, 0.10, max(z0, gh), z1 - 0.75)
        for q, (y, a, b) in enumerate(((0.10, 0.78, 0.66), (0.26, 0.34, 0.24), (0.42, 0.24, 0.10), (0.50, 0.10, 0))):
            F.strip('metal_trim', -y, L + y, -0.1, y, z1 - a, z1 - b)
        k = max(1, round(L / 0.7))
        q = L / k
        for i in range(k):
            F.put('modillion', q * (i + 0.5), z1 - 0.24, m='metal_trim')
    escape = rnd.randrange(n) if street and g['floors'] > 3 and bw > 2.9 and rnd.random() < 0.6 else None
    for f, z in floors(g, st):
        if f == 0:
            if street:
                shop_row(F, g, st, m0, bw, n)
                continue
        for b in range(n):
            u = m0 + (b + 0.5) * bw
            w = round(min(2.3 if street else 1.7, bw - 1.0), 1)
            if w < 0.8 or (not street and rnd.random() < 0.12):
                continue
            top = f == g['floors'] - 1
            F.window(
                u,
                z,
                w,
                2.15 if street else 1.75,
                0.75 if street else 0.95,
                arch='segment' if top or st['seed'] % 3 == 0 else 'flat',
                fr=st['fr'],
                sur='brick' if st['wall_mat'] != 25 else 'flat',
                leaves=2 if w < 2 else 3,
                bars=2,
                vbars=1,
                handle=False,
                th=0.05,
            )
            if f and not street and rnd.random() < 0.16:
                F.ac(u, z + 0.10)
    if escape is not None:
        F.put(
            'fire_escape',
            m0 + (escape + 0.5) * bw,
            gh,
            n=g['floors'] - 1 - max(0, g['ff'] - 1),
            H=H,
            w=round(bw - 0.75, 2),
        )
    if low and street:
        for b in range(0, n + 1, 2):
            F.put('wall_lamp', min(max(m0 + b * bw, 0.3), L - 0.3), 3.35, out=0)


def shop_row(F, g, st, m0, bw, n):
    """ground floor of a city block: entrance, shops, now and then a garage"""
    rnd, gh, fam = F.rnd, st['ground_h'], st['family']
    door = rnd.randrange(n) if n < 4 else n // 2
    for b in range(n):
        u = m0 + (b + 0.5) * bw
        if b == door and bw > 2.2 and g['L'] > 4:
            w, h = 1.6, 2.7
            F.cut(u, 0, w=w, h=h, z=0.0, arch='flat', rec=0.28)
            F.put('door', u, 0, w=w, h=h, st='modern' if fam != 'loft' else 'iron', arch='flat', num=st['number'])
            F.put('canopy', u, h + 0.22, w=2.3, d=1.3, st=rnd.randrange(2))
        elif st['shops'] and bw > 2.2:
            F.shop(u, bw - 0.5, gh, 'eclectic' if fam == 'loft' and rnd.random() < 0.5 else fam)
        elif bw > 1.8:
            F.window(u, 0, round(min(1.8, bw - 0.8), 1), 1.8, 0.95, fr=st['fr'], leaves=2, handle=False)


def parapet(F: Facades, g: dict, st: dict, wall: str, cap: str = 'cornice', h: float = 1.0) -> None:
    F.strip(wall, 0, g['L'], -0.25, 0, g['z1'] - 0.05, g['z1'] + h, 2)
    F.strip(cap, -0.04, g['L'] + 0.04, -0.29, 0.05, g['z1'] + h, g['z1'] + h + 0.08, 2)


def condo(F, g, st):
    """new block of flats with wide balconies"""
    rnd, L, gh, H = F.rnd, g['L'], st['ground_h'], st['upper_h']
    wall = f'wall:{st["wall_mat"]}'
    street = g['street']
    z1 = g['z1']
    F.strip(wall, 0, L, -0.2, 0, z1 - 0.05, z1 + 0.45, 2)
    F.strip('dado:5', -0.02, L + 0.02, -0.24, 0.03, z1 + 0.45, z1 + 0.51, 2)
    n = max(1, round(L / 1.5))
    if street and L > 3:
        for i in range(n):
            F.put('glass_rail', L * (i + 0.5) / n, z1 + 0.5, out=-0.12, L=1.5, s=(L / n / 1.5, 1, 1))
    if not g['win'] or L < 1.6:
        return
    m0, bw, n = bays(g, st, deep=1.4 if street else 0.4)
    if n < 1 or bw < 1.2:
        return
    base = rnd.randrange(2)
    if street:
        F.strip('dado:5', -0.06, L + 0.06, -0.1, 0.06, gh - 0.34, gh - 0.06)
        for f in range(max(2, g['ff'] + 1), g['floors']):
            F.strip(
                'dado:5' if st['wall_mat'] != 32 else 'cornice',
                -0.03,
                L + 0.03,
                -0.1,
                0.03,
                gh + (f - 1) * H - 0.14,
                gh + (f - 1) * H + 0.04,
            )
    for f, z in floors(g, st):
        if f == 0 and street:
            shop_row(F, g, st, m0, bw, n)
            continue
        for b in range(n):
            u = m0 + (b + 0.5) * bw
            i = min(b, n - 1 - b)
            if street and (i + (f // 2 if st['seed'] % 2 else 0)) % 2 == base and bw > 2.8 and f:
                w = round(min(2.8, bw - 0.7), 1)
                F.window(u, z, w, 2.4, 0.0, fr=3, leaves=2, handle=False, th=0.045, rec=0.26)
                F.put('balcony', u, z, w=round(min(bw - 0.25, w + 0.7), 2), st='glass', d=1.35, box=None)
                F.balcony_life(u, z, w, 1.35)
            else:
                w = round(min((1.1, 1.9, 2.4)[(st['seed'] + i) % 3] if street else 1.4, bw - 0.7), 1)
                if w < 0.7:
                    continue
                F.window(
                    u,
                    z,
                    w,
                    2.0 if street else 1.5,
                    0.45 if street else 0.95,
                    fr=3,
                    leaves=1 if w < 1.4 else 2,
                    handle=False,
                    th=0.045,
                    rec=0.24,
                    blind=not street,
                )
                if street and st['wall_mat'] in (25, 29) and w > 1.4 and bw > w + 1.2:
                    F.put('slat_panel', u + w / 2 + 0.40, z + 0.45, w=0.62, h=2.0)


def tower(F, g, st):
    """no holes are cut: the skin is a layer of modules in front of a dark core"""
    L, z0, z1, H, gh, skin = g['L'], g['z0'], g['z1'], st['upper_h'], st['ground_h'], st['skin']
    rnd = F.rnd
    F.strip('wall:32', 0, L, -0.3, 0, z1 - 0.05, z1 + 1.6, 2)
    if not g['win'] or L < 0.6:
        return
    n = max(1, round(L / 3.0))
    q = L / n
    tint = st.get('tint', 0)
    low = z0 < 0.01
    for f, z in floors(g, st):
        for b in range(n):
            u = (b + 0.5) * q
            if f == 0:
                door = low and g['front'] == 1 and n > 3 and b in (n // 2 - 1, n // 2)
                F.put('lobby', u, 0, s=(q / 3, 1, 1), h=gh, door=1 if door else 0, i=(b + g['seg']) % 6)
            else:
                v = rnd.choice([0, 0, 1, 2, 3, 4, 5]) if skin != 'grid' else rnd.randrange(6)
                F.put(
                    'curtain', u, z, s=(q / 3, 1, 1), h=H, st=skin, i=v, tint=tint, top=1 if f == g['floors'] - 1 else 0
                )
    if low and g['front'] == 1 and n > 3:
        F.put('canopy', (n // 2) * q, 3.7, w=round(2 * q + 1.2, 1), d=2.6, st=2)
        if st.get('sign'):
            F.put(
                'wall_sign',
                (n // 2) * q,
                gh + 0.2,
                out={'fins': 0.54, 'grid': 0.48, 'bands': 0.39}.get(skin, 0.24),
                text=st['sign'],
                h=1.1,
                w=round(min(L * 0.5, 14), 1),
            )
    k = max(1, round(L / 3.0))
    for b in range(k):  # screen around the plant on the roof
        F.put(
            'crown',
            L * (b + 0.5) / k,
            z1,
            s=(L / k / 3, 1, 1),
            st={'glass': 0, 'fins': 1, 'bands': 2, 'grid': 3}[skin],
            tint=tint,
        )
    if g.get('convex_s', 1):
        F.put('corner_post', 0, gh if low else z0, h=round(z1 - (gh if low else z0) + 1.4, 2), st=skin)


# ======================================================================== houses
def casing(F, u, z, w, h, sill, st, shutters=False, **kw):
    """a window with a flat wooden frame around it, as on wooden houses"""
    F.window(
        u,
        z,
        w,
        h,
        sill,
        fr=st['fr'],
        sur='flat',
        leaves=1 if w < 1.25 else 2,
        handle=False,
        bars=1,
        vbars=1 if w < 1.25 else 0,
        rec=0.10,
        th=0.05,
        **kw,
    )
    if shutters:
        F.put('shutters', u, z, w=w, h=h, z=sill, fr=[4, 2, 3, 1, 4, 3][st.get('accent', 0)], out=0.03)


def gutters(F: Facades, g: dict, board: str = 'frame:0') -> None:
    """gutter below the eaves and its downpipe"""
    if g['roof'] and g.get('eave') and (g['win'] or g['z0'] < 0.1):
        L = g['L']
        n = max(1, round(L / 2))
        q = L / n
        for i in range(n):
            F.put(
                'gutter',
                q * (i + 0.5),
                g['z1'],
                s=(q / 2, 1, 1),
                L=2.0,
                p=round(math.tan(math.radians(g['pitch'])), 3),
                o=g['over'],
                st=board,
            )


# family: (overhang of the gable, material of the boards)
GABLE = {
    'house': (0.42, 'frame:0'),
    'cottage': (0.22, 'rafter'),
    'timber': (0.34, 'timber'),
    'church': (0.18, 'stone'),
    'barn': (0.35, 'rafter'),
    'shed': (0.12, 'steel'),
}


def edge(F: Facades, g: dict[str, float], st: dict) -> None:
    """a gable: overhanging roof edge, window or timber frame in the triangle"""
    fam, L, z1 = st['family'], g['L'], g['z1']
    if fam not in GABLE or L < 2:
        return
    over, board = GABLE[fam]
    t = math.tan(math.radians(g['pitch']))
    h = L / 2 * t
    F.put('rake', L / 2, z1, w=round(L, 2), p=round(t, 3), o=over, eo=g['over'], tile=st['roof_mat'], board=board)
    if fam == 'house' and L > 3.2:
        F.put('gable_window', L / 2, z1 + h * 0.36, st=st['seed'] % 3, fr=st['fr'])
    elif fam == 'cottage' and L > 4.4:
        F.put('gable_window', L / 2, z1 + h * 0.30, st=1, fr=st['fr'], s=(0.8, 0.8, 0.8))
    elif fam == 'timber' and L > 4:
        F.put('gable_frame', L / 2, z1, w=round(L, 2), p=round(t, 3))
        for i in range(2 if h > 4 else 1):
            F.put(
                'gable_window',
                L / 2,
                z1 + h * (0.20 + 0.28 * i),
                st=1,
                fr=st['fr'],
                s=(0.9, 0.9, 0.9) if i == 0 else (0.65, 0.65, 0.65),
            )
    elif fam == 'barn':
        F.put('gable_window', L / 2, z1 + 1.0, st=2, fr=1, s=(1.3, 1.3, 1.3))


def house(F, g, st):
    """detached wooden house"""
    rnd, L, _gh, _H = F.rnd, g['L'], st['ground_h'], st['upper_h']
    front, low = g['front'], g['z0'] < 0.01
    gutters(F, g)
    if low:
        F.strip(
            'wall:28' if st['wall_mat'] != 26 else 'stone',
            -0.05,
            L + 0.05,
            -0.1,
            0.05,
            -1.2,
            0.32 if front != 1 or st['seed'] % 3 else 0.95,
        )
        F.strip(
            'frame:0',
            -0.06,
            L + 0.06,
            -0.1,
            0.065,
            (0.32 if front != 1 or st['seed'] % 3 else 0.95),
            (0.40 if front != 1 or st['seed'] % 3 else 1.02),
        )
    if L > 1.2 and st['wall_mat'] not in (26, 25):
        for a, b in ((-0.03, 0.11), (L - 0.11, L + 0.03)):
            F.strip('frame:0', a, b, -0.1, 0.035, max(g['z0'], 0.4), g['z1'] - 0.02)
    if not g['win'] or L < 1.5:
        return
    if g['part_role'] == 'garage':
        if front == 1 and low:
            k = 1 if L < 5 else 2
            w = 2.7 if k == 1 else 2.45
            for i in range(k):
                u = L * (i + 0.5) / k
                F.cut(u, 0, w=w, h=2.25, z=0.0, arch='flat', rec=0.18)
                F.put('garage', u, 0, w=w, h=2.25, st=1 + st['seed'] % 2 * 2, sign=0)
            for u in (0.32, L - 0.32):
                F.put('wall_lamp', u, 1.95, out=0.0)
        elif front == 0 and low and L > 4:
            casing(F, L * 0.5, 0, 0.9, 0.9, 1.25, st)
    else:
        m0, bw, n = bays(g, st, deep=0.8)
        door, t = None, g['door_u']
        if front == 1 and low and g['part_role'] == 'main' and t is not None:
            door = min(range(n), key=lambda b: abs(m0 + (b + 0.5) * bw - t))
        for f, z in floors(g, st):
            for b in range(n):
                u = m0 + (b + 0.5) * bw
                if f == 0 and b == door:
                    F.cut(u, 0, w=1.1, h=2.15, z=0.0, arch='flat', rec=0.12)
                    F.put('house_door', u, 0, w=1.1, h=2.15, c=st.get('accent', 0), num=st['number'])
                    F.put('porch', u, 0, w=2.6, d=1.55, h=2.65, tile=st['roof_mat'])
                    continue
                if bw < 1.5:
                    continue
                big = f == 0 and front != 0 and bw > 2.5
                w = (1.9 if front == 1 else 2.2) if big else 1.05
                w = min(w, round(bw - 1.0 if f else bw - 0.6, 1))
                if front == -1 and f == 0 and b == n // 2 and bw > 2.6:  # doors to the garden
                    F.window(
                        u, z, 2.2, 2.1, 0.02, fr=3 if st['fr'] == 3 else 0, sur='flat', leaves=2, rec=0.10, th=0.05
                    )
                    continue
                if front == 0 and rnd.random() < 0.3:
                    continue
                casing(
                    F,
                    u,
                    z,
                    w,
                    1.45 if big else 1.3,
                    0.72 if big else 0.88,
                    st,
                    shutters=front == 1 and bw > w * 2 + 0.5 and w < 1.5,
                )
                if front == 1 and f == 0 and rnd.random() < 0.5 and w < 1.5:
                    F.put('box_flowers', u, z + 0.90, w=w, seed=rnd.randrange(6), out=0.02)
        if front == 0 and low and L > 5:
            F.put('meterbox', 0.7, 0.55, out=0.012) if rnd.random() < 0.5 else F.put('vent', 0.9, 1.0)
        if front == -1 and rnd.random() < 0.5:
            F.ac(L - 0.8, 0.45)
    if g.get('eave') and L > 3 and low and g['seg'] % 2 == 0:
        F.put('downpipe', L - 0.28, 0.02, h=round(g['z1'] - 0.02, 2), bands=1)


# ======================================================================== village
LINTEL = {18: 'wood', 19: 'stone', 20: 'wood', 21: 'stone', 22: 'wood'}


def cottage(F: Facades, g: dict, st: dict) -> None:
    """village house of stone or plaster"""
    rnd, L = F.rnd, g['L']
    front, low = g['front'], g['z0'] < 0.01
    if st['roof_mat'] != 5:
        gutters(F, g, 'frame:3')
    if L > 2.4 and low and g['win']:
        n = int((g['z1'] - 0.1) / 0.38)
        F.put('quoins', 0, 0, n=n, side=1)
        F.put('quoins', L, 0, n=n, side=-1)
    if not g['win'] or L < 1.6:
        return
    m0, bw, n = bays(g, st, margin=0.9, deep=0.5)
    door = n // 2 if front == 1 and low and g['part_role'] == 'main' else None
    ln = LINTEL.get(st['wall_mat'], 'wood')
    for f, z in floors(g, st):
        for b in range(n):
            u = m0 + (b + 0.5) * bw
            if f == 0 and b == door:
                F.cut(u, 0, w=1.0, h=2.0, z=0.0, arch='flat', rec=0.24)
                F.put('plank_door', u, 0, w=1.0, h=2.0, c=st.get('accent', 0), num=st['number'])
                F.put('lintel', u, 2.0, w=1.0, st=ln)
                F.put('lantern', u + 0.95, 1.95, st=0, s=(0.72, 0.72, 0.72))
                if rnd.random() < 0.5:
                    F.put('door_hood', u, 2.32, w=1.6, tile=st['roof_mat'] if st['roof_mat'] != 5 else 3)
                continue
            if st['shops'] and front == 1 and f == 0 and bw > 2.4:
                F.shop(u, bw - 0.1, st['ground_h'], 'cottage')
                continue
            if front != 1 and rnd.random() < (0.45 if front == 0 else 0.2):
                continue
            w = 0.95 if bw > 1.9 else 0.6
            top = f == g['floors'] - 1 and f > 0
            h, s = (0.95, 0.75) if top else (1.05, 0.90)
            F.window(u, z, w, h, s, fr=st['fr'], leaves=2 if w > 0.8 else 1, bars=1, handle=False, rec=0.24)
            F.put('lintel', u, z + s + h, w=w, st=ln)
            if front == 1 and st['seed'] % 2 and bw > 2.3:
                F.put('shutters', u, z, w=w, h=h, z=s, fr=[2, 4, 1, 3, 4, 2][st.get('accent', 0)])
            if front == 1 and rnd.random() < 0.7:
                F.put('box_flowers', u, z + s + 0.02, w=w, seed=rnd.randrange(6), out=0.02)
    if low and ((front == 1 and rnd.random() < 0.45) or (front == 0 and rnd.random() < 0.5)) and L > 4:
        F.put(
            'ivy',
            0.9 if rnd.random() < 0.5 else L - 0.9,
            0,
            w=1.7,
            h=round(min(g['z1'] - 0.5, rnd.uniform(2.6, 4.6)), 1),
            seed=rnd.randrange(4),
        )


def timber(F: Facades, g: dict, st: dict) -> None:
    """half-timbering: a frame of posts, sill and lintel rails per bay, laid on the render"""
    rnd, L, gh, H = F.rnd, g['L'], st['ground_h'], st['upper_h']
    low, _z1 = g['z0'] < 0.01, g['z1']
    gutters(F, g, 'timber')
    if not g['roof']:
        parapet(F, g, st, f'wall:{st["wall_mat"]}', 'stone', 0.5)
    if not g['win'] or L < 1.4:
        return
    m0, bw, n = bays(g, st, margin=0.3, deep=0.4)
    vis = g['street'] or g['front'] == 1
    if low:
        F.strip('dado:0', -0.05, L + 0.05, -0.12, 0.05, -1.2, 0.45)
    door = n // 2 if vis and low else None
    pat = st['seed'] % 3
    for f, z in floors(g, st):
        zb = z if f else 0.45
        zt = (gh if f == 0 else z + H) - (0.02 if f < g['floors'] - 1 else 0.30)
        stone_ground = f == 0 and (st['shops'] or st['seed'] % 2)
        for b in range(n):
            u = m0 + (b + 0.5) * bw
            if f == 0 and b == door and bw > 1.8:
                F.cut(u, 0, w=1.2, h=2.45, z=0.0, arch='round' if st['seed'] % 2 else 'flat', rec=0.24)
                F.put(
                    'door',
                    u,
                    0,
                    w=1.2,
                    h=2.45,
                    st='panel',
                    arch='round' if st['seed'] % 2 else 'flat',
                    num=st['number'],
                )
                F.put(
                    'surround',
                    u,
                    0,
                    w=1.2,
                    h=2.45,
                    z=0.0,
                    arch='round' if st['seed'] % 2 else 'flat',
                    st='quoin',
                    mat='stone',
                )
                F.put('lantern', u + bw / 2, 2.3, st=1)
                continue
            if stone_ground and vis:
                if st['shops'] and bw > 2.2:
                    F.shop(u, bw - 0.3, gh, 'timber')
                elif bw > 1.6:
                    F.window(
                        u, 0, 1.05, 1.4, 0.95, arch='segment', fr=st['fr'], sur='flat', leaves=2, bars=2, handle=False
                    )
                continue
            w = 1.0 if bw > 1.9 else 0.7
            win = bw > 1.35 and (vis or rnd.random() < 0.7)
            if win:
                F.window(u, z, w, 1.25, 0.92, fr=st['fr'], leaves=2 if w > 0.8 else 1, bars=2, handle=False, rec=0.12)
                if vis and f and rnd.random() < 0.8:
                    F.put('box_flowers', u, z + 0.94, w=w, seed=rnd.randrange(6), out=0.05)
            F.put(
                'timber_bay',
                u,
                zb,
                w=round(bw, 2),
                h=round(zt - zb, 2),
                win=[w, round(z + 0.92 - zb, 2), 1.25] if win else None,
                st=(pat + (0 if (b + f) % 2 else 1)) % 3 if f else 0,
            )
        if f and vis:
            F.strip('timber', -0.06, L + 0.06, -0.1, 0.11, z - 0.20, z + 0.02)
            k = max(1, round(L / 0.62))
            for i in range(k):
                F.put('joist_end', L * (i + 0.5) / k, z - 0.20)
    if vis and low and L > 4:
        F.put('plate', 0.75, 2.7, text=F.street_name or st['street']) if (F.street_name or st['street']) else None
        if rnd.random() < 0.5:
            F.put(
                'blade_sign',
                L - 0.35,
                2.9,
                name=['GASTHAUS', 'BÄCKER', 'APOTHEKE', 'WEIN'][st['seed'] % 4]
                if st.get('lang') == 'de'
                else ['INN', 'BOOKS', 'TOYS', 'WINE'][st['seed'] % 4],
                sign=st['seed'] % 3,
            )


def church(F: Facades, g: dict, st: dict) -> None:
    """small church of the villages"""
    L, z0, z1, front = g['L'], g['z0'], g['z1'], g['front']
    role = g['part_role']
    gutters(F, g, 'stone')
    if not g['win'] or L < 1.5:
        return
    low = z0 < 0.01
    if low:
        F.strip('stone', -0.10, L + 0.10, -0.1, 0.10, -1.2, 0.55)
        F.strip('stone', -0.14, L + 0.14, -0.1, 0.14, 0.55, 0.66)
    if role == 'tower':
        F.put('quoins', 0, max(z0, 0.66), n=int((z1 - max(z0, 0.66)) / 0.38), side=1)
        F.put('quoins', L, max(z0, 0.66), n=int((z1 - max(z0, 0.66)) / 0.38), side=-1)
        F.strip('stone', -0.12, L + 0.12, -0.1, 0.12, z1 - 5.0, z1 - 4.8)
        F.strip('stone', -0.22, L + 0.22, -0.1, 0.22, z1 - 0.35, z1 - 0.02)
        for u in (L / 2 - 0.95, L / 2 + 0.95):  # bell openings
            F.cut(u, 0, w=1.1, h=2.9, z=round(z1 - 3.9, 2), arch='round', rec=0.5)
            F.put('louvre', u, 0, w=1.1, h=2.9, z=round(z1 - 3.9, 2))
            F.put('surround', u, 0, w=1.1, h=2.9, z=round(z1 - 3.9, 2), arch='round', st='flat', mat='stone')
        if z0 < z1 - 9:
            F.put('clock', L / 2, z1 - 6.2)
            F.cut(L / 2, 0, w=0.6, h=1.8, z=5.6, arch='round', rec=0.35)
            F.put('stained', L / 2, 0, w=0.6, h=1.8, z=5.6, rec=0.35)
        return
    if role == 'porch':
        if front == 1:
            F.cut(L / 2, 0, w=1.7, h=3.0, z=0.0, arch='round', rec=0.5)
            F.put('church_door', L / 2, 0, w=1.7, h=3.0)
            F.put('surround', L / 2, 0, w=1.7, h=3.0, z=0.0, arch='round', st='quoin', mat='stone')
        return
    n = max(1, round(L / st['bay_w']))
    bw = L / n
    if g.get('gable'):
        F.cut(L / 2, 0, w=2.2, h=5.4, z=2.4, arch='round', rec=0.35)
        F.put('stained', L / 2, 0, w=2.2, h=5.4, z=2.4, rec=0.35, i=1)
        F.put('surround', L / 2, 0, w=2.2, h=5.4, z=2.4, arch='round', st='flat', mat='stone')
        return
    for b in range(n):
        u = (b + 0.5) * bw
        if z1 > 7:
            F.cut(u, 0, w=1.2, h=4.4, z=2.6, arch='round', rec=0.35)
            F.put('stained', u, 0, w=1.2, h=4.4, z=2.6, rec=0.35, i=b % 3)
            F.put('surround', u, 0, w=1.2, h=4.4, z=2.6, arch='round', st='flat', mat='stone')
        else:
            F.cut(u, 0, w=0.8, h=1.9, z=1.4, arch='round', rec=0.35)
            F.put('stained', u, 0, w=0.8, h=1.9, z=1.4, rec=0.35, i=b % 3)
    if low:
        for b in range(n + 1):
            F.put('buttress', min(max(b * bw, 0.35), L - 0.35), 0, h=round(z1 * 0.8, 2))


def barn(F: Facades, g: dict, st: dict) -> None:
    L, front = g['L'], g['front']
    if not g['win']:
        return
    F.strip('wall:20', -0.06, L + 0.06, -0.1, 0.06, -1.2, 0.7)
    if front == 1 and L > 6:
        F.cut(L / 2, 0, w=3.4, h=3.6, z=0.0, arch='flat', rec=0.2)
        F.put('barn_door', L / 2, 0, w=3.4, h=3.6)
        for u in (L * 0.16, L * 0.84):
            F.window(u, 0, 0.8, 0.7, 1.7, fr=1, leaves=1, bars=1, vbars=1, handle=False)
    elif g.get('gable'):
        F.window(L / 2, 0, 1.0, 0.7, 1.7, fr=1, leaves=1, bars=1, vbars=1, handle=False)


# ======================================================================== industry
def shed(F: Facades, g: dict, st: dict) -> None:
    """industrial hall of sheet metal"""
    _rnd, L, z1, front, low = F.rnd, g['L'], g['z1'], g['front'], g['z0'] < 0.01
    acc = ['sign:2', 'sign:0', 'cont_lid:0', 'sign:1', 'frame:4', 'frame:3'][st.get('accent', 0)]
    if g['part_role'] == 'office':
        parapet(F, g, st, 'wall:32', 'steel', 0.4)
        if g['win'] and L > 2:
            m0, bw, n = bays(g, {'bay_w': 2.6})
            for f, z in floors(g, st):
                for b in range(n):
                    u = m0 + (b + 0.5) * bw
                    if f == 0 and front == 1 and b == n // 2:
                        F.cut(u, 0, w=1.9, h=2.5, z=0.0, arch='flat', rec=0.2)
                        F.put('door', u, 0, w=1.9, h=2.5, st='modern', arch='flat', num=st['number'])
                        F.put('canopy', u, 2.8, w=2.6, d=1.4, st=1)
                    else:
                        F.window(u, z, round(bw - 0.5, 1), 1.7, 0.9, fr=3, leaves=2, handle=False)
            F.strip(acc, -0.04, L + 0.04, -0.1, 0.05, st['ground_h'] - 0.35, st['ground_h'] + 0.15)
        return
    if g['roof']:
        gutters(F, g, 'steel')
    else:
        parapet(F, g, st, f'wall:{st["wall_mat"]}', 'steel', 0.5)
    if not g['win'] or L < 2:
        return
    if low:
        F.strip('concrete', -0.05, L + 0.05, -0.12, 0.05, -1.2, 0.9)
    F.strip(acc, -0.03, L + 0.03, -0.1, 0.035, z1 - 0.95, z1 - 0.45)
    k = max(1, round(L / 3))
    q = L / k
    sign = 0
    if front == 1 and low:
        for b in range(k):
            u = (b + 0.5) * q
            r = (b + st['seed']) % 5
            if q < 2.6:
                continue
            if r in (0, 1, 2) and st.get('docks', 1):
                F.cut(u, 0, w=2.4, h=2.7, z=1.0, arch='flat', rec=0.15)
                F.put('dock', u, 0, w=2.4, h=2.7, n=b + 1, open=1 if r == 1 else 0)
            elif r == 3:
                F.cut(u, 0, w=2.6, h=3.9, z=0.0, arch='flat', rec=0.15)
                F.put('garage', u, 0, w=2.6, h=3.9, st=0, sign=0)
            else:
                F.cut(u, 0, w=1.0, h=2.1, z=0.0, arch='flat', rec=0.12)
                F.put('steel_door', u, 0, w=1.0, h=2.1, c=st.get('accent', 0))
            F.put('wall_lamp', u, 4.6, out=0)
        if st.get('sign') and L > 14:
            sign = min(L * 0.7, 1.5 * 0.82 * len(st['sign'])) / 2 + 0.3
            F.put('wall_sign', L / 2, z1 - 2.4, out=0.03, text=st['sign'], h=1.5, w=round(L * 0.7, 1))
    else:
        for b in range(k):
            u = (b + 0.5) * q
            F.put('light_band', u, z1 - 2.6, s=(q / 3, 1, 1), L=3.0, h=1.1)
            if b % 3 == 1 and low:
                F.put('wall_fan', u, 3.2)
    for b in range(0, k + 1, 4):
        if abs(b * q - L / 2) < sign:  # (no pipe through the company name)
            continue
        F.put('downpipe', min(max(b * q, 0.3), L - 0.3), 0.02, h=round(z1 - 0.3, 2), bands=1)


def factory(F: Facades, g: dict, st: dict) -> None:
    """brick factory with tall windows"""
    _rnd, L, gh, H, low = F.rnd, g['L'], st['ground_h'], st['upper_h'], g['z0'] < 0.01
    wall = f'wall:{st["wall_mat"]}'
    parapet(F, g, st, wall, 'stone', 0.9)
    if not g['win'] or L < 1.6:
        return
    m0, bw, n = bays(g, st)
    F.strip('stone', -0.08, L + 0.08, -0.1, 0.08, -1.2 if low else g['z0'], 0.6 if low else g['z0'] + 0.2)
    for f in range(max(1, g['ff']), g['floors']):
        F.strip('stone', -0.05, L + 0.05, -0.1, 0.06, gh + (f - 1) * H - 0.25, gh + (f - 1) * H - 0.02)
    F.strip(wall, -0.10, L + 0.10, -0.1, 0.10, g['z1'] - 0.55, g['z1'] - 0.3)
    F.strip(wall, -0.18, L + 0.18, -0.1, 0.18, g['z1'] - 0.3, g['z1'])
    for b in range(n + 1):
        u = min(max(m0 + b * bw, 0.32), L - 0.32)
        F.strip(wall, u - 0.30, u + 0.30, -0.1, 0.14, max(g['z0'], 0.6), g['z1'] - 0.55)
    for f, z in floors(g, st):
        for b in range(n):
            u = m0 + (b + 0.5) * bw
            if f == 0 and g['front'] == 1 and b == n // 2 and bw > 2.8:
                F.cut(u, 0, w=2.4, h=3.6, z=0.0, arch='segment', rec=0.25)
                F.put('barn_door', u, 0, w=2.4, h=3.25, c=1)
                continue
            w = round(min(2.1, bw - 0.95), 1)
            if w > 0.7:
                F.window(
                    u,
                    z,
                    w,
                    2.7,
                    0.95 if f == 0 else 0.6,
                    arch='segment',
                    fr=3,
                    sur='brick',
                    leaves=2,
                    bars=4,
                    vbars=1,
                    handle=False,
                    th=0.045,
                )
    if g['front'] == 1 and st.get('sign') and L > 12:
        F.put('wall_sign', L / 2, g['z1'] + 0.1, out=-0.05, text=st['sign'], h=1.2, w=round(L * 0.72, 1), frame=1)


# ======================================================================== seaside
def medit(F: Facades, g: dict, st: dict) -> None:
    """white house at the sea"""
    rnd, L, gh, _H = F.rnd, g['L'], st['ground_h'], st['upper_h']
    wall = f'wall:{st["wall_mat"]}'
    street = g['street']
    low = g['z0'] < 0.01
    fr = [4, 2, 4, 1, 4, 2][st.get('accent', 0) % 6]
    F.strip(wall, 0, L, -0.25, 0, g['z1'] - 0.05, g['z1'] + 0.95, 2)
    F.strip('cornice', -0.03, L + 0.03, -0.28, 0.04, g['z1'] + 0.95, g['z1'] + 1.02, 2)
    if street and st['seed'] % 2:
        k = max(1, round(L / 0.5))
        for i in range(k):
            F.put('tile_coping', L * (i + 0.5) / k, g['z1'] + 1.02, s=(L / k / 0.5, 1, 1))
    if not g['win'] or L < 1.5:
        return
    m0, bw, n = bays(g, st, deep=1.0 if street else 0.4)
    if low and street:
        F.strip(['wall:35', 'wall:34', 'dado:1', 'dado:2'][st['seed'] % 4], -0.03, L + 0.03, -0.12, 0.03, -1.2, 0.75)
    door = rnd.randrange(n)
    arch = 'round' if st['seed'] % 3 == 0 else 'flat'
    for f, z in floors(g, st):
        for b in range(n):
            u = m0 + (b + 0.5) * bw
            if bw < 1.3:
                continue
            if f == 0 and street:
                if b == door:
                    F.cut(u, 0, w=1.2, h=2.45, z=0.0, arch=arch, rec=0.26)
                    F.put('door', u, 0, w=1.2, h=2.45, st='panel', arch=arch, num=st['number'])
                    if bw > 2.3:
                        F.put('lantern', u + 1.0, 2.2, st=0)
                elif st['shops'] and bw > 2.2:
                    F.shop(u, bw - 0.3, gh, 'andaluz')
                else:
                    F.window(u, 0, 1.0, 1.4, 1.0, fr=fr, sur='flat', leaves=2, bars=2)
                    F.put('reja', u, 0, w=1.0, h=1.4, z=1.0, st='classic')
                continue
            bal = street and f and ((b + f) % 2 == 0 or n == 1)
            if bal:
                F.window(u, z, 1.15, 2.2, 0.0, arch=arch, fr=fr, sur='flat', leaves=2, panel=0.42, bars=1)
                F.put(
                    'balcony',
                    u,
                    z,
                    w=round(min(bw - 0.3, 2.2), 2),
                    st=['classic', 'bars', 'belly'][st['seed'] % 3],
                    d=0.8,
                    box=rnd.randrange(8) if rnd.random() < 0.7 else None,
                )
                F.balcony_life(u, z, 1.15, 0.8)
                if rnd.random() < 0.3:
                    F.put('awning', u, z + 2.36, w=1.6, c=[3, 0, 1][rnd.randrange(3)], d=0.8, drop=0.5)
            elif street or rnd.random() < 0.75:
                F.window(u, z, 0.95, 1.25, 0.95, fr=fr, sur='flat' if street else 'none', leaves=2, bars=1)
                if street and bw > 2.2:
                    F.put('shutters', u, z, w=0.95, h=1.25, z=0.95, fr=fr, out=0.03)
                if street and rnd.random() < 0.6:
                    F.put('box_flowers', u, z + 0.97, w=0.95, seed=rnd.randrange(6), out=0.02)
            if not street and f and rnd.random() < 0.25:
                F.put('laundry', u, z + 0.72, w=1.5, seed=rnd.randrange(6))
    if street and low and rnd.random() < 0.55 and L > 5:
        F.put(
            'ivy',
            m0 + bw * (n - 1) if n > 1 else 0.8,
            0,
            w=1.8,
            h=round(min(g['z1'] - 0.6, 4.6), 1),
            seed=rnd.randrange(4),
            flower=1,
        )


def resort(F: Facades, g: dict, st: dict) -> None:
    """hotel with a balcony for every room"""
    rnd, L, gh, H = F.rnd, g['L'], st['ground_h'], st['upper_h']
    wall = f'wall:{st["wall_mat"]}'
    street = g['street']
    z1 = g['z1']
    F.strip(wall, 0, L, -0.2, 0, z1 - 0.05, z1 + 0.5, 2)
    F.strip('cornice', -0.05, L + 0.05, -0.25, 0.06, z1 + 0.5, z1 + 0.58, 2)
    if street:
        k = max(1, round(L / 1.5))
        for i in range(k):
            F.put('glass_rail', L * (i + 0.5) / k, z1 + 0.56, out=-0.12, L=1.5, s=(L / k / 1.5, 1, 1))
        if st.get('sign') is None and L > 12 and g['front'] == 1:
            F.put(
                'wall_sign',
                L / 2,
                z1 + 0.56,
                out=-0.35,
                text=['HOTEL MIRAMAR', 'PLAYA SOL', 'HOTEL ARENA', 'COSTA AZUL'][st['number'] % 4],
                h=1.4,
                w=round(L * 0.6, 1),
                frame=1,
            )
    if not g['win'] or L < 1.6:
        return
    m0, bw, n = bays(g, st, margin=0.1, deep=1.6 if street else 0.4)
    if street and g['front'] == 1:
        for f, z in floors(g, st):
            for b in range(n):
                u = m0 + (b + 0.5) * bw
                if f == 0:
                    if b == n // 2:
                        F.cut(u, 0, w=2.4, h=2.8, z=0.0, arch='flat', rec=0.25)
                        F.put('door', u, 0, w=2.4, h=2.8, st='modern', arch='flat', num=st['number'])
                        F.put('canopy', u, 3.05, w=3.0, d=1.9, st=1)
                    else:
                        F.shop(u, bw - 0.3, gh, 'modern')
                    continue
                w = round(min(2.6, bw - 0.8), 1)
                F.window(u, z, w, 2.3, 0.0, fr=0, leaves=2, handle=False, th=0.05)
                F.put(
                    'terrace',
                    u,
                    z,
                    w=round(bw, 2),
                    d=1.75,
                    H=H,
                    glass=st['number'] % 2,
                    acc=st.get('accent', 0) % 6,
                    last=1 if b == n - 1 else 0,
                )
                F.balcony_set(u, z, bw, 1.75)
    else:
        for f, z in floors(g, st):
            for b in range(n):
                u = m0 + (b + 0.5) * bw
                if rnd.random() < 0.85 and bw > 1.7:
                    F.window(u, z, 1.2, 1.3, 0.95, fr=0, leaves=2, handle=False, blind=True)
                    if f and rnd.random() < 0.3:
                        F.ac(u, z + 0.15)


# ======================================================================== on the roofs: (piece, radius, parameters)
ROOF = {
    'loft': [
        ('water_tower', 2.0, {}),
        ('skylight', 1.1, {}),
        ('skylight', 1.1, {}),
        ('vent_cowl', 0.5, {}),
        ('vent_cowl', 0.5, {}),
        ('hvac', 1.7, {'n': 1}),
        ('antenna', 0.8, {}),
        ('stair', 2.4, {}),
    ],
    'condo': [
        ('stair', 2.4, {}),
        ('pergola', 2.6, {'seed': 1}),
        ('solar', 2.3, {'n': 3}),
        ('solar', 2.3, {'n': 3}),
        ('hvac', 1.7, {'n': 2}),
        ('roof_garden', 1.7, {'seed': 1}),
        ('roof_garden', 1.7, {'seed': 2}),
    ],
    'tower': [
        ('hvac', 1.8, {'n': 2}),
        ('hvac', 1.8, {'n': 2}),
        ('cooling_tower', 2.4, {}),
        ('cooling_tower', 2.4, {}),
        ('hvac', 1.8, {'n': 1}),
        ('mast', 1.6, {'h': 14}),
        ('bmu', 2.6, {}),
    ],
    'factory': [('vent_cowl', 0.5, {}), ('vent_cowl', 0.5, {}), ('hvac', 1.7, {'n': 1})],
    'shed': [('hvac', 1.7, {'n': 2})],
    'medit': [
        ('stair', 2.2, {}),
        ('pergola', 2.6, {'seed': 0}),
        ('clothesline', 2.0, {'seed': 2}),
        ('sunbeds', 1.6, {'seed': 1}),
        ('solar', 2.3, {'n': 2}),
    ],
    'resort': [
        ('stair', 2.4, {}),
        ('roof_pool', 4.2, {}),
        ('sunbeds', 1.6, {'seed': 1}),
        ('sunbeds', 1.6, {'seed': 2}),
        ('sunbeds', 1.6, {'seed': 3}),
        ('hvac', 1.7, {'n': 2}),
        ('pergola', 2.6, {'seed': 1}),
    ],
}


def sawtooth(F: Facades, poly: list[tuple[float, float]], z: float, st: dict, bid: int) -> bool:
    """rows of north lights over a rectangular flat roof"""
    e = max(zip(poly, poly[1:] + poly[:1]), key=lambda s: math.dist(*s))
    L = math.dist(*e)
    ux, uy = (e[1][0] - e[0][0]) / L, (e[1][1] - e[0][1]) / L
    D = max((p[0] - e[0][0]) * -uy + (p[1] - e[0][1]) * ux for p in poly)
    if L < 10 or D < 8:
        return False
    k = max(1, round((L - 1.2) / 5.2))
    q = (L - 1.2) / k
    for i in range(k):
        s = 0.6 + (i + 0.5) * q
        F.decor.append(
            {
                'k': f'sawtooth|{{"L": {D - 1.2:.2f}, "w": {q:.2f}}}',
                'p': [round(e[0][0] + ux * s - uy * D / 2, 3), round(e[0][1] + uy * s + ux * D / 2, 3), z],
                'yaw': round(math.atan2(uy, ux), 4),
                'bid': bid,
                's': [1, 1, 1],
            }
        )
    return True


RUN = {k: v for k, v in list(globals().items()) if k in DEFAULTS and callable(v)}

import landmarks  # (churches and markets of real places)

RUN.update(landmarks.RUN)
DEFAULTS.update({k: dict(landmarks.BASE) for k in landmarks.RUN})
