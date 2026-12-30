"""The inside of every kind of shop, seen through its window: ROOMS says what each one is made of, shop_room() puts it together.
A room is w wide, h high, d deep behind the glass; `door` is the piece of its width that the door needs (kept free)."""

from __future__ import annotations

from typing import Any

import math
from shop_goods import Room, A, size
import shop_views

# floor, wall and lamp choices; back wall; counter; what stands behind the window. One of each list is taken by the variant
BREAD, SWEET = (
    ['loaf', 'loaf', 'loaf', 'good:croissant'],
    ['pastry', 'pastry', 'good:croissant', 'pie', 'good:berry_cake', 'good:carrot_cake', 'good:bun'],
)
PACKS, WINES = (
    ['pack', 'pack', 'pack', 'jar', 'tin', 'oil', 'good:can_beans', 'good:can_tomatoes', 'good:carton_milk'],
    ['bottle', 'bottle', 'bottle', 'bottle', 'good:wine_1', 'crate_wine'],
)
TOOLS = [
    'good:drill',
    'good:hammer',
    'good:pein_hammer',
    'good:screwdriver',
    'good:tape',
    'good:pliers',
    'good:hatchet',
    'good:trowel',
    'paint',
    'paint',
    'good:spray_can',
    'good:toolbox*.8',
    'good:bulb',
    'pack',
    'good:watering_can',
]
DECO = [
    'good:vase_1',
    'good:vase_2',
    'good:vase_3',
    'good:vase_4',
    'good:elephant',
    'books',
    'plant',
    'good:bowl_wood',
    'good:goblet',
    'good:jug',
    'good:picture_frame*.6',
]
OLD = [
    'good:vase_old',
    'good:vase_brass*.6',
    'good:brass_pot*.7',
    'good:horse',
    'good:mantel_clock',
    'good:alarm_clock',
    'good:goblet',
    'good:camera',
    'good:teapot',
    'good:elephant',
    'books:old',
    'good:brass_pan',
    'good:plate_carved',
    'good:cassette',
    'good:shell',
    'good:enamel_pot',
]
FRUIT = ['fruit']
TOYS = [
    'plush',
    'plush',
    'blocks',
    'pack',
    'good:duck',
    'good:football',
    'good:rugby_ball',
    'globe',
    'cover',
    'good:chess*.5',
]
ROOMS = {
    'pharmacy': dict(
        floor=['c_white', 'm_marble', 'm_concrete'],
        wall=['c_white', 'c_mint', 'm_painted'],
        back=(['pill', 'pill', 'pill', 'shampoo'], 7, ['m_painted', 'c_white', 'm_walnut']),
        counter=dict(front='c_white', top='c_mint', things=['shampoo', 'pill']),
        window=('steps', ['shampoo', 'pill', 'pack', 'perfume']),
        lamp='tubes',
        art=['poster_2', 'poster_0'],
    ),
    'bakery': dict(
        floor=['m_checker', 'm_terrazzo', 'm_oak'],
        wall=['m_metro', 'm_stripes', 'm_brick'],
        back=(BREAD + ['baguette'], 4, ['m_pine', 'm_oak', 'm_walnut']),
        counter=dict(front='m_pine', top='m_marble', case=SWEET),
        window=('steps', BREAD + ['pastry', 'baguette']),
        lamp='globes',
        art=['menu_3'],
    ),
    'pastry': dict(
        floor=['m_checker', 'm_marble', 'm_hydraulic'],
        wall=['c_pink', 'c_mint', 'm_stripes'],
        back=(SWEET + ['jar:sweets', 'tin'], 4, ['m_painted', 'c_white']),
        counter=dict(front='m_marble', top='m_marble', case=SWEET),
        window=('steps', SWEET + ['pie', 'tin']),
        lamp='chandelier',
    ),
    'bar': dict(
        floor=['m_hydraulic', 'm_terrazzo', 'm_checker'],
        wall=['m_green_tile', 'm_brick', 'm_metro', 'c_mustard'],
        back=(['liquor', 'bottle', 'liquor', 'cups', 'glasses_row'], 3, ['m_walnut', 'm_oak']),
        counter=dict(
            front=['m_walnut', 'm_metro', 'm_green_tile', 'm_oak'],
            top='m_marble',
            things=['cups', 'good:plate', 'good:cheese_box'],
        ),
        window=('stools', []),
        lamp='industrial',
        art=['menu_0', 'poster_12', 'poster_15'],
        hams=1,
        bar=1,
    ),
    'pub': dict(
        floor=['m_oak', 'm_walnut', 'm_carpet'],
        wall=['m_walnut', 'm_paper', 'c_wine'],
        back=(['liquor', 'bottle', 'liquor', 'glasses_row'], 4, ['m_walnut']),
        counter=dict(front='m_walnut', top='m_walnut', things=['cups'], taps=1),
        window=('stools', []),
        lamp='lantern',
        art=['poster_13', 'poster_6', 'menu_1'],
        bar=1,
    ),
    'wine': dict(
        floor=['m_terrazzo', 'm_walnut', 'm_concrete'],
        wall=['m_brick', 'c_wine', 'c_cream'],
        back=(WINES, 5, ['m_walnut', 'm_pine']),
        counter=dict(front='m_walnut', top='m_oak', things=['bottle', 'glasses_row']),
        window=('barrels', WINES),
        lamp='industrial',
        art=['poster_12'],
    ),
    'cafe': dict(
        floor=['m_concrete', 'm_oak', 'm_hydraulic'],
        wall=['m_brick', 'm_painted', 'c_teal', 'm_metro'],
        back=(['cups', 'jar:beans', 'cups', 'tin', 'plant'], 3, ['m_oak', 'm_pine']),
        counter=dict(front=['m_oak', 'm_metro', 'm_painted'], top='m_oak', case=SWEET),
        window=('tables', ['chair_dining', 'chair_wood']),
        lamp='industrial',
        art=['menu_3', 'poster_14'],
        bar=1,
    ),
    'gelato': dict(
        floor=['m_checker', 'c_white', 'm_terrazzo'],
        wall=['c_pink', 'c_mint', 'c_sky', 'c_peach'],
        back=(['jar:sweets', 'jar:nuts', 'cups', 'pack'], 2, ['c_white', 'm_painted']),
        counter=dict(front=['c_rose', 'c_teal', 'c_white', 'c_yellow'], top='c_white', case=['gelato']),
        window=('gelato', ['gelato']),
        lamp='globes',
        art=['menu_3'],
    ),
    'restaurant': dict(
        floor=['m_oak', 'm_hydraulic', 'm_carpet'],
        wall=['c_wine', 'm_paper', 'm_brick', 'c_cream'],
        back=(['bottle', 'glasses_row', 'liquor', 'bottle'], 3, ['m_walnut']),
        counter=dict(front='m_walnut', top='m_marble', things=['glasses_row', 'bouquet']),
        window=('tables', ['chair_wood', 'chair_dining']),
        lamp='globes',
        art=['poster_7', 'poster_8', 'menu_0'],
        bar=1,
    ),
    'greengrocer': dict(
        floor=['m_concrete', 'm_terrazzo'],
        wall=['m_metro', 'c_green', 'c_cream'],
        back=(['fruit'], 3, ['m_pine']),
        counter=dict(front='m_pine', top='m_pine', things=['fruit']),
        window=('produce', FRUIT),
        lamp='tubes',
        art=[],
    ),
    'butcher': dict(
        floor=['m_terrazzo', 'm_checker'],
        wall=['m_metro', 'c_white'],
        back=(['pack', 'jar', 'tin'], 1, ['c_steel']),
        counter=dict(front=['c_red', 'm_marble', 'c_white'], top='m_marble', case=['meat']),
        window=('hanging', ['chorizo', 'salami', 'jamon_cut']),
        lamp='tubes',
        art=['poster_14'],
    ),
    'deli': dict(
        floor=['m_checker', 'm_hydraulic'],
        wall=['m_walnut', 'm_metro', 'c_cream'],
        back=(['cheese', 'cheese', 'bottle', 'tin', 'oil'], 4, ['m_oak', 'm_walnut']),
        counter=dict(front='m_oak', top='m_marble', case=['cheese', 'meat', 'good:cheese_box']),
        window=('hams', ['cheese', 'bottle', 'oil', 'tin']),
        lamp='industrial',
    ),
    'fishmonger': dict(
        floor=['c_white', 'm_terrazzo'],
        wall=['m_metro', 'c_sky', 'c_ice'],
        back=(['jar', 'pack', 'good:lemon'], 1, ['c_steel']),
        counter=dict(front='c_blue', top='m_marble'),
        window=('ice', []),
        lamp='tubes',
        art=['poster_7'],
    ),
    'grocery': dict(
        floor=['m_hydraulic', 'm_terrazzo', 'm_oak'],
        wall=['c_cream', 'c_green', 'm_painted'],
        back=(PACKS, 5, ['m_oak', 'm_walnut', 'm_painted']),
        counter=dict(front='m_oak', top='m_marble', things=['jar:sweets', 'good:cash_register', 'cheese']),
        window=('steps', PACKS + ['good:basket_flat', 'cheese']),
        lamp='globes',
    ),
    'minimarket': dict(
        floor=['c_white', 'c_grey'],
        wall=['c_white', 'c_yellow'],
        back=(
            ['pack', 'pack', 'shampoo', 'oil', 'good:carton_milk', 'good:cleaner_1', 'good:cleaner_2'],
            6,
            ['c_steel'],
        ),
        counter=dict(front='c_red', top='c_grey', things=['good:cash_register', 'pack']),
        window=('steps', ['pack', 'pack', 'oil', 'good:cleaner_1', 'fruit']),
        lamp='tubes',
        art=['poster_14'],
    ),
    'florist': dict(
        floor=['m_concrete', 'm_slate', 'm_oak'],
        wall=['c_mint', 'm_brick', 'm_painted', 'c_teal'],
        back=(['bouquet', 'plant', 'good:clay_pot', 'good:vase_1'], 3, ['m_pine', 'm_painted']),
        counter=dict(front='m_pine', top='m_pine', things=['bouquet', 'plant']),
        window=('buckets', ['bouquet', 'bouquet', 'bouquet', 'plant']),
        lamp='industrial',
    ),
    'bookshop': dict(
        floor=['m_oak', 'm_carpet', 'm_walnut'],
        wall=['m_walnut', 'c_cream', 'c_green'],
        back=(['books'], 6, ['m_walnut', 'm_oak', 'm_painted']),
        counter=dict(front='m_walnut', top='m_walnut', things=['books', 'globe', 'good:desk_lamp*.6']),
        window=('steps', ['cover', 'cover', 'cover', 'books']),
        lamp='globes',
    ),
    'news': dict(
        floor=['c_grey', 'm_terrazzo'],
        wall=['c_white', 'c_blue'],
        back=(['mag', 'mag', 'mag', 'books'], 5, ['c_white', 'm_oak']),
        counter=dict(front='c_blue', top='c_white', things=['jar:sweets', 'good:cash_register']),
        window=('steps', ['mag', 'mag', 'cover', 'mag']),
        lamp='tubes',
    ),
    'tobacco': dict(
        floor=['m_terrazzo', 'm_oak'],
        wall=['c_wine', 'c_cream'],
        back=(['pill', 'pill', 'tin', 'pack'], 6, ['m_walnut']),
        counter=dict(front='m_walnut', top='m_walnut', things=['jar:sweets', 'good:cash_register']),
        window=('steps', ['tin', 'pack', 'mag', 'pill', 'good:alarm_clock', 'tin']),
        lamp='tubes',
    ),
    'clothes': dict(
        floor=['m_oak', 'm_concrete', 'c_white'],
        wall=['c_white', 'c_cream', 'c_dark', 'm_brick'],
        back=('rail', 0, ['m_oak']),
        counter=dict(front='m_oak', top='m_oak', things=['folded', 'folded']),
        window=('mannequins', ['bag', 'shoes', 'folded']),
        lamp='spots',
        art=['poster_0', 'poster_4', 'poster_1'],
    ),
    'shoes': dict(
        floor=['m_oak', 'm_carpet', 'm_marble'],
        wall=['c_cream', 'c_white', 'c_sand'],
        back=(['shoes', 'shoebox', 'shoes'], 6, ['m_oak', 'c_white']),
        counter=dict(front='m_oak', top='c_white', things=['shoes', 'bag']),
        window=('steps', ['shoes', 'shoes', 'shoes', 'bag']),
        lamp='spots',
        art=['poster_1'],
    ),
    'haberdashery': dict(
        floor=['m_oak', 'm_hydraulic'],
        wall=['m_stripes', 'c_cream', 'm_paper'],
        back=(['rolls', 'folded', 'thread', 'folded'], 5, ['m_oak', 'm_walnut']),
        counter=dict(front='m_oak', top='m_oak', things=['thread', 'rolls']),
        window=('steps', ['rolls', 'thread', 'folded', 'thread', 'good:pillow_1*.6']),
        lamp='globes',
    ),
    'hairdresser': dict(
        floor=['m_checker', 'm_oak', 'c_white'],
        wall=['c_lilac', 'c_white', 'm_painted', 'c_rose'],
        back='mirrors',
        window=('chairs', ['shampoo', 'perfume']),
        lamp='spots',
        art=['poster_0', 'poster_4', 'poster_1'],
    ),
    'barber': dict(
        floor=['m_checker', 'm_hydraulic'],
        wall=['m_metro', 'm_walnut', 'm_green_tile', 'm_brick'],
        back='mirrors',
        window=('chairs', ['shampoo', 'liquor']),
        lamp='globes',
        art=['poster_13', 'poster_9'],
        chair='barber_chair',
    ),
    'jeweller': dict(
        floor=['m_marble', 'm_carpet'],
        wall=['c_navy', 'c_cream', 'm_walnut'],
        back=(['watch', 'neck', 'good:alarm_clock', 'neck', 'good:vase_slim', 'watch'], 4, ['m_walnut', 'c_white']),
        counter=dict(front='m_walnut', top='m_marble', case=['watch', 'neck']),
        window=('steps', ['watch', 'neck', 'neck', 'watch', 'good:mantel_clock*.7']),
        lamp='chandelier',
    ),
    'hardware': dict(
        floor=['m_concrete', 'c_grey'],
        wall=['c_yellow', 'm_pine', 'c_white'],
        back=(TOOLS, 5, ['m_pine', 'c_steel']),
        counter=dict(front='m_pine', top='m_oak', things=['good:toolbox', 'good:bulb']),
        window=('steps', TOOLS),
        lamp='tubes',
        lean=['ladder', 'broom'],
    ),
    'electronics': dict(
        floor=['c_white', 'c_grey', 'm_concrete'],
        wall=['c_white', 'c_dark', 'c_blue'],
        back=(['screen', 'pack', 'phone', 'good:kettle', 'good:microwave'], 4, ['c_white', 'c_coal']),
        counter=dict(front='c_white', top='c_white', case=['phone', 'phone', 'screen']),
        window=('steps', ['screen', 'phone', 'phone', 'good:laptop', 'good:gamepad', 'good:boombox*.6', 'pack']),
        lamp='tubes',
    ),
    'toys': dict(
        floor=['c_yellow', 'm_oak', 'm_checker'],
        wall=['c_sky', 'c_yellow', 'c_mint'],
        back=(TOYS, 4, ['m_painted', 'm_pine', 'c_red']),
        counter=dict(front='c_red', top='m_pine', things=['plush', 'blocks']),
        window=('steps', TOYS),
        lamp='globes',
    ),
    'optician': dict(
        floor=['c_white', 'm_oak'],
        wall=['c_white', 'c_teal', 'c_cream'],
        back=(['glasses'], 6, ['c_white', 'm_oak']),
        counter=dict(front='c_white', top='m_oak', things=['glasses', 'cover']),
        window=('steps', ['glasses', 'glasses', 'glasses', 'plant']),
        lamp='spots',
        art=['eyes', 'poster_1'],
    ),
    'furniture': dict(
        floor=['m_oak', 'm_walnut', 'm_concrete'],
        wall=['c_cream', 'c_teal', 'c_mustard', 'm_painted'],
        back=(DECO, 3, ['m_oak', 'm_walnut']),
        window=('lounge', DECO),
        lamp='modern',
        art=['poster_9', 'poster_10', 'poster_11'],
    ),
    'antiques': dict(
        floor=['m_walnut', 'm_carpet', 'm_hydraulic'],
        wall=['m_paper', 'c_wine', 'c_olive'],
        back=(OLD, 4, ['m_walnut']),
        window=('old', OLD),
        lamp='chandelier',
        art=['poster_7', 'poster_6'],
    ),
    'laundry': dict(
        floor=['m_checker', 'c_white'],
        wall=['c_sky', 'c_white', 'c_yellow'],
        back='washers',
        window=('bench', ['folded', 'good:cleaner_2']),
        lamp='tubes',
        art=['poster_10'],
    ),
    'estate': dict(
        floor=['c_grey', 'm_oak'],
        wall=['c_white', 'c_navy'],
        back=(['books', 'plant', 'pack'], 3, ['c_white']),
        counter=dict(front='c_white', top='m_oak', things=['screen', 'plant']),
        window=('cards', ['home']),
        lamp='spots',
    ),
    'music': dict(
        floor=['m_carpet', 'm_concrete'],
        wall=['c_dark', 'm_brick', 'c_orange'],
        back=(['vinyl', 'vinyl', 'good:boombox', 'good:cassette', 'vinyl'], 4, ['m_pine', 'm_walnut']),
        counter=dict(front='m_walnut', top='m_walnut', things=['good:boombox*.8', 'vinyl']),
        window=('steps', ['vinyl', 'vinyl', 'good:ukulele', 'good:cassette', 'vinyl']),
        lamp='industrial',
        art=['poster_13', 'poster_9'],
    ),
    'spices': dict(
        floor=['m_hydraulic', 'm_oak'],
        wall=['c_mustard', 'c_teal', 'm_green_tile'],
        back=(['jar', 'tin', 'jar', 'tin'], 6, ['m_walnut', 'm_oak']),
        counter=dict(front='m_walnut', top='m_oak', things=['jar', 'good:brass_pot*.6']),
        window=('steps', ['jar', 'tin', 'good:teapot', 'jar:grain', 'good:brass_pan', 'good:bowl_wood']),
        lamp='lantern',
    ),
    'souvenirs': dict(
        floor=['m_terrazzo', 'c_grey'],
        wall=['c_yellow', 'c_sky', 'c_white'],
        back=(['cover', 'plush', 'good:plate_carved', 'cups', 'folded', 'good:shell'], 5, ['m_pine', 'c_white']),
        counter=dict(front='c_blue', top='c_white', things=['cups', 'jar:sweets']),
        window=('steps', ['cups', 'plush', 'good:plate_carved', 'good:elephant', 'bag', 'good:vase_4*.7', 'good:hat']),
        lamp='tubes',
    ),
    'vacant': dict(
        floor=['m_concrete'], wall=['c_white', 'c_cream', 'm_brick'], back=None, window=('empty', []), lamp='none'
    ),
}
KEEPER = {
    'pharmacy': ('c_white', 'c_white'),
    'butcher': ('c_white', 'c_white'),
    'fishmonger': ('c_white', 'c_blue'),
    'bakery': ('c_cream', 'c_white'),
    'hardware': ('c_blue', 'c_navy'),
    'greengrocer': ('c_green', 'c_dark'),
}


def lamps(R: Room, x0: float, x1: float, d: float, h: float, kind: str, door: list[float] | None = None) -> None:
    """lamps in rows below the ceiling"""
    n = max(1, round((x1 - x0) / 1.3))
    M = R.M
    rows = [-0.45, -d * 0.62] if d > 1.5 else [-d * 0.45]
    at = [(x0 + (x1 - x0) * (i + 0.5) / n, y) for y in rows for i in range(n)]
    if door and kind != 'spots':  # (the entrance may be set back)
        at = [
            (x, y)
            for x, y in at
            if y < -1
            or not door[0] - (0.55 if kind == 'tubes' else 0.25) < x < door[1] + (0.55 if kind == 'tubes' else 0.25)
        ] or at[-1:]
    if kind == 'tubes':
        for x, y in at:
            R.box(x - 0.5, x + 0.5, y - 0.07, y + 0.07, h - 0.06, h - 0.02, 'c_white', faces='flrk')
            R.mk.box(x - 0.48, x + 0.48, y - 0.045, y + 0.045, h - 0.068, h - 0.06, M['shop_lamp'])
    elif kind == 'spots':
        for x, y in at:
            R.mk.lathe([(0.05, -0.012), (0.05, 0)], x, y, M['shop_lamp'], 10, z=h - 0.012)
            R.rod([(x + 0.3, y, h - 0.02), (x + 0.3, y, h - 0.12), (x + 0.33, y + 0.06, h - 0.16)], 0.02, 'black', 5)
    elif kind == 'globes':
        for x, y in at:
            R.rod([(x, y, h), (x, y, h - 0.34)], 0.006, 'black', 3)
            R.globe(x, y, h - 0.43, 0.10)
    elif kind in ('industrial', 'lantern', 'modern', 'chandelier'):
        g, k = {
            'industrial': ('lamp_industrial', 0.62),
            'lantern': ('lantern_chandelier', 0.62),
            'modern': ('lamp_modern', 0.75),
            'chandelier': ('chandelier', 0.55),
        }[kind]
        H = size(g)[2] * k
        for x, y in at if kind in ('industrial', 'modern') else [((x0 + x1) / 2, rows[-1])]:
            R.good(g, x, y, h - H, 0, k)
            R.globe(x, y, h - H + (0.05 if kind != 'chandelier' else 0.16), 0.045)


def figure_place(R: Room, x: float, y: float, yaw: float, trade: str, v: int) -> None:
    """somebody who works there, dressed for the trade"""
    r = R.rnd
    t = KEEPER.get(trade) or (
        'c_' + r.choice(['white', 'navy', 'olive', 'sky', 'wine', 'black', 'mustard']),
        'c_' + r.choice(['black', 'dark', 'navy', 'brown']),
    )
    R.figure(
        r.choice(['man_talk', 'woman_talk', 'woman_phone', 'man_talk', 'old_man']),
        x,
        y,
        0.02,
        yaw,
        (
            r.choice(['skin', 'tan', 'peach', 'brown']),
            r.choice(['choc', 'coal', 'gold', 'grey', 'copper']),
            *t,
            'c_coal',
        ),
    )
    R.keep(x - 0.29, x + 0.29, y - 0.14, y + 0.14, 0, 1.75)


def window(R, kind, kinds, x0, x1, d, h, spec, y=-0.10):
    """what stands behind the glass between x0 and x1; -> how deep it reaches"""
    w = x1 - x0
    r = R.rnd
    m = r.choice(['c_white', 'm_oak', 'm_painted', 'm_walnut', 'c_cream', 'c_black'])
    if kind == 'steps':
        q = r.choice([(0.42, 0.66, 0.90), (0.30, 0.62, 0.94), (0.62, 0.84), (0.50, 0.72, 0.94, 1.16)])
        q = q[:2] if d < 1.2 else q
        run = r.choice([0.21, 0.25]) if any(k.startswith('good') for k in kinds) else 0.19
        run = max(run, 0.33 if 'fruit' in kinds or 'baguette' in kinds else 0.30 if 'shoes' in kinds else 0)
        run = min(run, (d - 0.55) / len(q))
        R.steps(x0, x1, y, kinds, q, run, m)
        return -y + run * len(q)
    if kind == 'mannequins':
        R.box(x0, x1, y - 0.75, y, 0, 0.14, m)
        n = max(1, round(w / 0.78))
        wear = [f'cloth_{r.randrange(18)}' for _ in range(9)]
        for i in range(n):
            x = x0 + w * (i + 0.5) / n
            v = r.choice(
                ['woman_dress', 'man_talk', 'woman_talk', 'man_call', 'old_man', 'woman_phone', 'girl']
                if n > 1
                else ['woman_dress', 'woman_talk', 'man_talk']
            )

            def c():
                return r.choice(
                    wear + ['c_black', 'c_navy', 'c_wine', 'c_sand', 'c_white', 'c_rose', 'c_teal', 'c_mustard']
                )

            if i == 0:  # the figures of one window are alike
                s = r.choice(['white', 'bone', 'dark'])
            R.figure(
                v,
                x,
                y - 0.40,
                0.14,
                r.uniform(-0.45, 0.45),
                (s, s, c(), c(), 'c_' + r.choice(['black', 'brown', 'white'])),
            )
            R.keep(x - 0.30, x + 0.30, y - 0.62, y - 0.12, 0.14, 1.9)
        for i in range(n + 1):
            x = x0 + w * i / n
            a, b = max(x0 + 0.02, x - 0.13), min(x1 - 0.02, x + 0.13)
            if b - a > 0.25 and w / n > 0.86:
                R.fill(a, b, y - 0.05, 0.14, 0.4, 0.26, kinds)  # (clear of the figures)
        return 0.85
    if kind in ('hanging', 'hams'):
        z = h - 0.32
        R.rod([(x0, y - 0.22, z), (x1, y - 0.22, z)], 0.014, 'steel')
        n = int(w / (0.20 if kind == 'hams' else 0.13))
        for i in range(n):
            x = x0 + w * (i + 0.5) / n
            if kind == 'hams':
                R.hang(x, y - 0.22, z, 'ham', 0.62, 0.095, 0.8)
            else:
                c = r.choice(kinds)
                R.hang(
                    x,
                    y - 0.22,
                    z,
                    c,
                    r.uniform(0.32, 0.5) if c != 'jamon_cut' else 0.5,
                    0.034 if c != 'jamon_cut' else 0.055,
                    0.9,
                )
        R.box(x0, x1, y - 0.42, y, 0, 0.62, m if kind == 'hams' else 'm_metro', top='m_marble')
        R.fill(
            x0 + 0.03, x1 - 0.03, y - 0.03, 0.625, 0.5, 0.38, kinds if kind == 'hams' else ['meat', 'meat', 'cheese']
        )
        return 0.52
    if kind == 'produce':
        for i, z in enumerate((0.42, 0.68, 0.94)):
            R.box(x0, x1, y - 0.34 * (i + 1), y - 0.34 * i, 0 if i == 0 else z - 0.26, z, 'm_pine')
            R.fill(x0, x1, y - 0.34 * i - 0.01, z, 0.25, 0.33, kinds, gap=0.006)
        for i in range(max(1, int(w / 0.55))):
            R.good('bananas', x0 + 0.25 + i * 0.5, y - 0.55, 1.52, r.uniform(0, 6), 1.1)
            R.rod([(x0 + 0.25 + i * 0.5, y - 0.55, 1.68), (x0 + 0.25 + i * 0.5, y - 0.55, h)], 0.004, 'black', 3)
        return 1.12
    if kind == 'ice':  # a sloping bed of ice with fish
        z0, z1, y1 = 0.72, 1.02, y - 0.80
        R.box(x0, x1, y1, y, 0, z0, 'm_metro')
        R.quad((x1, y, z0), (x0, y, z0), (x0, y1, z1), (x1, y1, z1), 'c_ice')
        R.quad((x1, y, z0 - 0.1), (x0, y, z0 - 0.1), (x0, y, z0 + 0.05), (x1, y, z0 + 0.05), 'c_blue')
        k, n = 5, max(2, int(w / 0.34))
        s = (z1 - z0) / 0.80
        for j in range(k):
            for i in range(n):
                x, q = x0 + w * (i + 0.5) / n, 0.06 + 0.15 * j
                c = f'fish_{(j + r.randrange(2)) % 5}'
                l, b = min(0.33, w / n) * 0.5, 0.062

                def f(a, t, u=0):
                    return (a, y - t, z0 + s * t + u)

                R.quad(f(x + l, q, 0.012), f(x - l, q, 0.012), f(x - l, q + b, 0.035), f(x + l, q + b, 0.035), c)
                R.quad(
                    f(x + l, q + b, 0.035),
                    f(x - l, q + b, 0.035),
                    f(x - l, q + 2 * b, 0.012),
                    f(x + l, q + 2 * b, 0.012),
                    c,
                    uv=(lambda u: (u[0], u[1] + (u[3] - u[1]) * 0.5, u[2], u[3]))(A.uv(c)),
                )
        for i in range(max(1, int(w / 0.5))):
            R.good('lemon', x0 + 0.2 + i * 0.5, y - 0.03, z0 + 0.03, i, 1)
        return 0.92
    if kind == 'gelato':
        R.box(x0, x1, y - 0.62, y, 0, 0.92, r.choice(['c_rose', 'c_teal', 'c_white', 'c_mint']))
        R.fill(x0, x1, y - 0.02, 0.92, 0.2, 0.31, ['gelato'], gap=0.004)
        R.fill(x0, x1, y - 0.33, 0.95, 0.2, 0.31, ['gelato'], gap=0.004)
        return 0.74
    if kind in ('buckets',):
        for i, z in enumerate((0.02, 0.30, 0.62)):
            (R.box(x0, x1, y - 0.30 * (i + 1), y - 0.30 * i, 0, z, 'm_pine') if i else None)
            R.fill(x0, x1, y - 0.30 * i - 0.01, z, 0.52 if i < 2 else 0.8, 0.29, kinds, gap=0.004)
        return 1.0
    if kind in ('tables', 'stools'):
        n = max(1, int(w / 1.5))
        y0 = y - 0.55
        for i in range(n):
            x = x0 + w * (i + 0.5) / n
            if kind == 'stools':  # a high shelf along the window
                a, b = x0 + w * i / n, x0 + w * (i + 1) / n
                R.box(a, b, y - 0.32, y - 0.02, 1.02, 1.06, 'm_oak', faces='flrtb')
                R.fill(
                    a + 0.1,
                    b - 0.1,
                    y - 0.08,
                    1.06,
                    0.3,
                    0.22,
                    ['cups', 'bottle', 'plant', 'good:plate'],
                    gap=0.2,
                    dense=0.4,
                )
                for s in (-0.32, 0.32):
                    R.good(
                        ['bar_stool', 'metal_stool', 'wood_stool'][r.randrange(2)],
                        x + s * min(1, w / n),
                        y - 0.62,
                        0.02,
                        r.uniform(-0.4, 0.4),
                    )
            else:
                R.good('round_table', x, y0, 0.02, 0, 0.72)
                g = r.choice(kinds)
                for s in (-1, 1):
                    R.good(
                        g,
                        x + s * 0.62 * min(1, w / n / 1.7),
                        y0,
                        0.02,
                        s * math.pi / 2 + (0 if g != 'chair_wood' else math.pi),
                        0.95,
                    )
                R.fill(
                    x - 0.22,
                    x + 0.22,
                    y0 + 0.12,
                    0.02 + size('round_table')[2] * 0.72,
                    0.4,
                    0.24,
                    ['cups', 'good:plate', 'bouquet'],
                    gap=0.05,
                )
        return 1.0
    if kind == 'barrels':
        n = max(1, int(w / 0.95))
        for i in range(n):
            x = x0 + w * (i + 0.5) / n
            R.good('barrel', x, y - 0.40, 0.02, i, 0.92)
            R.fill(x - 0.24, x + 0.24, y - 0.22, 0.02 + size('barrel')[2] * 0.92, 0.5, 0.3, kinds)
        return 0.85
    if kind == 'lounge':
        R.box(x0, x1, y - 1.0, y, 0, 0.10, m)
        g = (
            r.choice(['sofa', 'armchair', 'lounge_chair', 'armchair_old'])
            if w > 1.9
            else r.choice(['armchair', 'lounge_chair', 'armchair_old'])
        )
        a = size(g)[0]
        k = min(1, (w - 0.1) / a)
        x = x0 + a * k / 2 + 0.04 if r.random() < 0.5 or w > 2.2 else x1 - a * k / 2 - 0.04
        R.good(
            g,
            x,
            y - 0.52,
            0.10,
            {'sofa': math.pi, 'armchair': math.pi}.get(g, math.pi) + r.uniform(-0.2, 0.2) * (g != 'sofa'),
            k,
        )
        q = x + a * k / 2 + 0.28
        if q + 0.22 < x1:
            R.good('side_table', q, y - 0.4, 0.10, 0, 0.75)
            R.fill(q - 0.17, q + 0.17, y - 0.26, 0.10 + size('side_table')[2] * 0.75, 0.5, 0.28, kinds)
        q += 0.75
        if q + 0.35 < x1:
            R.good('ottoman', q, y - 0.55, 0.10, 1.3, 0.8)
        return 1.05
    if kind == 'old':
        R.box(x0, x1, y - 0.8, y, 0, 0.10, m)
        x = x0 + 0.05
        for g, k in (('grandfather_clock', 0.85), ('chair_wicker', 1), ('console', 0.85), ('suitcase', 1)):
            a = size(g)[0] * k
            if x + a < x1 - 0.02:
                R.good(g, x + a / 2, y - 0.45, 0.10, math.pi, k)
                R.keep(x, x + a, y - 0.75, y - 0.1, 0.1, min(1, 0.10 + size(g)[2] * k))
                if g == 'console':
                    R.fill(x + 0.05, x + a - 0.05, y - 0.32, 0.10 + size(g)[2] * k, 0.55, 0.30, kinds)
                x += a + 0.08
        return 0.88
    if kind == 'chairs':
        g = spec.get('chair', 'armchair')
        n = max(1, int(w / 1.15))
        for i in range(n):
            x = x0 + w * (i + 0.5) / n
            R.good(spec.get('chair', 'barber_chair'), x, y - 0.85, 0.02, r.uniform(0.5, 0.9), 0.92)
        R.box(x0, x1, y - 0.20, y - 0.02, 0.45, 0.48, m, faces='flrtb')
        R.fill(x0 + 0.05, x1 - 0.05, y - 0.04, 0.48, 0.3, 0.15, kinds, gap=0.1, dense=0.4)
        return 1.45
    if kind == 'bench':
        R.box(x0 + 0.1, x1 - 0.1, y - 0.45, y - 0.1, 0.40, 0.45, 'm_pine', faces='flrtb')
        [R.box(x - 0.03, x + 0.03, y - 0.42, y - 0.13, 0, 0.40, 'c_steel') for x in (x0 + 0.25, x1 - 0.25)]
        R.fill(x0 + 0.15, x1 - 0.15, y - 0.14, 0.45, 0.4, 0.3, kinds, gap=0.25, dense=0.4)
        return 0.6
    if kind == 'cards':
        for z in (0.95, 1.25, 1.55):
            R.fill(x0 + 0.04, x1 - 0.04, y - 0.02, z, 0.25, 0.08, ['home'], gap=0.035)
        for x in (x0 + 0.06, (x0 + x1) / 2, x1 - 0.06):
            R.rod([(x, y - 0.03, 0.8), (x, y - 0.03, h)], 0.003, 'steel', 3)
        R.box(x0, x1, y - 0.30, y, 0, 0.5, m)
        R.fill(x0 + 0.05, x1 - 0.05, y - 0.05, 0.5, 0.4, 0.24, ['plant', 'home'], gap=0.3, dense=0.4)
        return 0.42
    if kind == 'empty':
        R.good('ladder', x0 + w * 0.3, y - 0.8, 0.02, 0.5, 0.9)
        R.good('box', x0 + w * 0.7, y - 0.5, 0.02, 0.3)
        R.good('box', x0 + w * 0.66, y - 0.5, 0.36, 1.1, 0.9)
        R.good('broom', x1 - 0.3, y - 0.9, 0.02, 0, 1)
        return 1.1
    raise KeyError(kind)


def interior(R, trade, w, d, h, door, v):
    """door: (x0, x1) kept free, or None"""
    S = ROOMS[trade]
    r = R.rnd

    def pick(q):
        return q[v % len(q)] if isinstance(q, list) else q

    a = w / 2 - 0.012
    wall = pick(S['wall'])
    R.tiled(-a, a, -d, -0.02, 0.015, 0, pick(S['floor']), 'floor', 0.9)
    R.tiled(-a, a, -d + 0.012, 0, 0, h, wall, 'back', 0.9, level=1)
    R.tiled(0, a, -d, -0.02, 0, h, wall, 'left', 0.9, level=2)
    R.tiled(-a, 0, -d, -0.02, 0, h, wall, 'right', 0.9, level=2)
    R.quad((a, -d, h), (-a, -d, h), (-a, -0.02, h), (a, -0.02, h), 'c_white', level=1)
    lamps(R, -a, a, d, h, S['lamp'], door)
    y = -0.75 if d > 1.5 else -d * 0.8
    R.mk.box(
        -0.1, 0.1, y - 0.1, y + 0.1, h - 0.012, h - 0.004, R.M['shop_bulb']
    )  # (the lamp that lights the pavement at night in Iris; the others only glow)
    # the window keeps clear of the door, everything else of the way in
    side = (
        [(-a + 0.02, a - 0.02)]
        if not door
        else [q for q in ((-a + 0.02, door[0] - 0.04), (door[1] + 0.04, a - 0.02)) if q[1] - q[0] > 0.32]
    )
    deep = (
        max([window(R, S['window'][0], S['window'][1], x0, x1, d, h, S) for x0, x1 in side] or [0.2])
        if not (S['window'][0] in ('old', 'lounge') and d < 1.1)
        else 0
    )
    if (
        S['window'][0] in ('steps', 'mannequins', 'chairs', 'tables', 'stools')
        and d < 1.1
        and S['back'] in ('mirrors', 'washers')
    ):
        deep = 0
    B = S['back']
    y0 = -d + 0.016
    if B is None or deep > d - 0.30:
        return
    if B == 'mirrors':
        n = max(1, int(2 * a / 1.15))
        for i in range(n):
            x = -a + 2 * a * (i + 0.5) / n
            R.box(x - 0.36, x + 0.36, y0, y0 + 0.02, 0.95, 1.95, 'c_gold' if v % 2 else 'c_black')
            R.front(x - 0.32, x + 0.32, y0 + 0.024, 0.99, 1.91, 'c_ice')
            R.box(
                x - 0.45, x + 0.45, y0, y0 + 0.26, 0.78, 0.82, pick(['m_walnut', 'm_marble', 'c_white']), faces='flrtb'
            )
            R.fill(x - 0.42, x + 0.42, y0 + 0.24, 0.82, 0.13, 0.2, S['window'][1], dense=0.6)
            R.globe(x, y0 + 0.06, 2.08, 0.05)
    elif B == 'washers':
        n = max(1, int(2 * a / 0.66))
        q = 2 * a / n
        for i in range(n):
            x = -a + q * (i + 0.5)
            for z in (0.05, 0.98):
                R.box(x - 0.31, x + 0.31, y0, y0 + 0.5, z, z + 0.9, 'c_white')
                R.front(x - 0.22, x + 0.22, y0 + 0.505, z + 0.16, z + 0.60, 'drum')
                R.front(x - 0.28, x + 0.28, y0 + 0.503, z + 0.72, z + 0.85, 'c_' + ['blue', 'orange', 'green'][v % 3])
                R.front(x + 0.10, x + 0.24, y0 + 0.506, z + 0.75, z + 0.82, 'screen_0')
    elif B[0] == 'rail':
        R.rail(-a + 0.05, a - 0.05, y0 + 0.24, 1.62)
        R.box(-a + 0.02, a - 0.02, y0, y0 + 0.30, 1.92, 1.95, 'm_oak', faces='flrtb')
        R.fill(-a + 0.05, a - 0.05, y0 + 0.28, 1.95, 0.35, 0.26, ['folded', 'bag', 'good:hat', 'folded'], dense=0.7)
    else:
        dep = 0.33 if d > 1.5 else 0.24
        n = B[1]
        lo = 1.05 if S.get('bar') else 0.10
        hi = min(h - 0.45, 1.95)
        zs = [lo + (hi - lo) * i / max(1, n - 1) for i in range(n)] if n > 1 else [1.45]
        kinds = B[0] if dep > 0.3 else [k for k in B[0] if k not in ('fruit', 'baguette', 'bouquet')] or ['cover']
        if deep < d - dep - 0.02:
            R.shelves(
                -a + 0.02,
                a - 0.02,
                y0,
                y0 + dep,
                zs,
                min(h - 0.1, zs[-1] + 0.36),
                kinds,
                pick(B[2]),
                pick(B[2]) if v % 2 else None,
                dense=0.92,
                foot=lo < 0.5 and n > 1,
            )
    C = S.get('counter')
    front = -d + 0.78
    if C and d > 2.1 and deep < d - 1.36:
        x0, x1 = (-a + 0.05, a - 0.55) if v % 2 else (-a + 0.55, a - 0.05)
        y1 = front + 0.52
        R.counter(x0, x1, front, y1, 1.0, pick(C['front']), pick(C['top']), C.get('case'), C.get('things'))
        if C.get('taps') or trade == 'bar':
            x = x0 + (x1 - x0) * 0.4
            R.rod(
                [
                    (x - 0.12, y1 - 0.2, 1.04),
                    (x - 0.12, y1 - 0.2, 1.36),
                    (x + 0.12, y1 - 0.2, 1.36),
                    (x + 0.12, y1 - 0.2, 1.04),
                ],
                0.022,
                'gold',
                6,
            )
        if v % 3 != 2:
            figure_place(R, r.uniform(x0 + 0.4, x1 - 0.4), front - 0.20, r.uniform(-0.3, 0.3), trade, v)
    for g in S.get('lean', []):
        if d > 2.1:
            R.good(g, a - 0.35 if g == 'broom' else -a + 0.5, -d + 0.62 if g == 'broom' else -d + 0.72, 0.02, 1.6, 1)
    art = S.get('art') or []  # on the side walls, seen at an angle
    for i, c in enumerate(art[:2]):
        s = 1 if i % 2 else -1
        W, H = A.DRAWN[c][2:]
        k = 0.62 / H
        y = -d * 0.5
        X = s * (a - 0.015)
        q = [
            (X, y - s * W * k / 2, 1.35),
            (X, y + s * W * k / 2, 1.35),
            (X, y + s * W * k / 2, 1.35 + H * k),
            (X, y - s * W * k / 2, 1.35 + H * k),
        ]
        u = A.uv(c)
        R.quad(*q, c, level=1, uv=(u[2], u[1], u[0], u[3]))


def shop_room(
    mk: Any,
    M: dict,
    t: str,
    w: float,
    h: float,
    d: float,
    v: int = 0,
    door: list[float] | None = None,
    only: bool = False,
) -> None:
    """what is seen through the window of a shop: the room itself from close by, its picture from afar or where the house is too thin"""
    if mk.lod or d < 0.8:
        a = w / 2 - 0.01
        y = 0.02 if mk.lod == 2 else -0.20
        u0, v0, u1, v1 = shop_views.uv(t, v)
        mk.add(
            [(a, y, 0.02), (-a, y, 0.02), (-a, y, h - 0.02), (a, y, h - 0.02)],
            [(0, 1, 2, 3)],
            M['shop_view'],
            uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
            closed=False,
        )
        return
    R = Room(mk, M, h - 0.05, d, v * 97 + sum(map(ord, t)) + int(w * 10) * 7)
    # everything in the room starts behind the glass
    import meshkit

    part = meshkit.Mesh(0)
    R.mk = part
    interior(R, t, w - 0.06, d - 0.20, h - 0.05, door, v)
    mk.merge(part, (0, -0.20, 0))
    mk.boxes = R.boxes


KITS = {'shop_room': shop_room}
