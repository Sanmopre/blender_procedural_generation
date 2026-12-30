"""What shop goes into a bay of a ground floor and what it looks like. Facades.shop() (facade.py) asks for it; the pieces are built by
blender/shop_kits.py (front, sign, hanging sign, awning) and blender/shop_rooms.py (the room behind the glass).

Every shop draws its own trade, name, front, colours, lettering, sign, awning and room. Several draws are made and the one that repeats
least of what stands nearby is taken: the same trade not within sight, never the same name twice, neighbours with other fronts and colours.
A style weighs the trades with "buildings": {"trades": {"pub": 4, "electronics": 0}} (docs/make-a-style.md)."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

import math, random
import shop_names

if TYPE_CHECKING:
    from facade import Facades


TRADES = dict(
    pharmacy=3,
    bakery=5,
    pastry=3,
    bar=9,
    pub=4,
    wine=3,
    cafe=7,
    gelato=2.5,
    restaurant=7,
    greengrocer=4,
    butcher=3,
    deli=3,
    fishmonger=2,
    grocery=3,
    minimarket=3,
    florist=4.5,
    bookshop=3.5,
    news=2.5,
    tobacco=2,
    clothes=7,
    shoes=3.5,
    haberdashery=2.5,
    hairdresser=4.5,
    barber=3,
    jeweller=2.5,
    hardware=2.5,
    electronics=2.5,
    toys=2.5,
    optician=2.5,
    furniture=2.5,
    antiques=2.5,
    laundry=1.5,
    estate=2,
    music=2,
    spices=2,
    souvenirs=2.5,
    vacant=1.2,
)
# fronts by the kind of house and by trade
OLD, TOWN, NEW, WORKS = (
    dict(timber=6, tile=2.5, stone=2, grid=1.2, pub=1, alu=0.8, panel=0.8),
    dict(alu=3, panel=2.5, stone=2, tile=1.5, grid=1.5, timber=1.5),
    dict(grid=2.5, panel=3, stone=2.5, alu=1.5, timber=0.8),
    dict(grid=4, timber=2.5, pub=1, stone=1),
)
HOUSE = {
    'block': TOWN,
    'modern': NEW,
    'condo': NEW,
    'resort': NEW,
    'tower': NEW,
    'loft': WORKS,
    'cottage': dict(timber=5, pub=1),
    'timber': dict(timber=5, pub=2, stone=1),
}
SUITS = dict(
    pub=dict(pub=14),
    wine=dict(pub=2, timber=1),
    restaurant=dict(pub=1),
    greengrocer=dict(open=5),
    fishmonger=dict(tile=5, open=2),
    butcher=dict(tile=5),
    minimarket=dict(alu=5, open=1),
    pharmacy=dict(panel=3, stone=2),
    laundry=dict(alu=4, panel=2),
    electronics=dict(panel=4, alu=3),
    estate=dict(panel=3, stone=3),
    jeweller=dict(stone=5),
    antiques=dict(timber=4),
    bookshop=dict(timber=3),
    barber=dict(timber=2, tile=2),
    hardware=dict(open=1, alu=2),
    vacant=dict(alu=8),
    cafe=dict(grid=2),
    furniture=dict(grid=3),
)
DARK, LIGHT = (
    ['black', 'bottle', 'green', 'navy', 'blue', 'wine', 'red', 'violet', 'grey', 'brown', 'teal'],
    ['white', 'cream', 'sage', 'sky', 'orange', 'mustard', 'pink'],
)
LIKES = dict(
    pharmacy=['white', 'green', 'bottle', 'white'],
    bakery=['mustard', 'brown', 'cream', 'sage', 'orange', 'teal'],
    pastry=['pink', 'sky', 'cream', 'wine', 'sage'],
    bar=['red', 'wine', 'green', 'mustard', 'blue', 'brown', 'black'],
    pub=['black', 'bottle', 'wine', 'navy', 'brown', 'red', 'green'],
    wine=['wine', 'black', 'brown', 'violet'],
    cafe=['teal', 'grey', 'brown', 'sage', 'black', 'cream', 'orange'],
    gelato=['pink', 'sky', 'white', 'orange', 'teal'],
    greengrocer=['green', 'orange', 'bottle', 'mustard', 'red'],
    butcher=['red', 'white', 'wine', 'navy'],
    fishmonger=['blue', 'sky', 'white', 'teal'],
    florist=['sage', 'violet', 'pink', 'bottle', 'white', 'teal'],
    jeweller=['navy', 'black', 'wine', 'cream', 'bottle'],
    toys=['red', 'blue', 'orange', 'sky', 'mustard'],
    bookshop=['bottle', 'navy', 'red', 'brown', 'teal'],
    barber=['navy', 'black', 'red', 'cream', 'bottle'],
    tobacco=['brown', 'wine', 'mustard'],
)
CLASSIC, MERRY, PLAIN, RETRO = (
    ['playfair-display', 'cinzel', 'abril-fatface', 'im-fell-english-sc', 'great-vibes'],
    ['lobster', 'pacifico', 'fredoka', 'yellowtail'],
    ['montserrat', 'josefin-sans', 'bebas-neue', 'oswald'],
    ['limelight', 'rye', 'special-elite', 'alfa-slab-one', 'yellowtail'],
)
FONTS = dict(
    pharmacy=PLAIN * 2 + ['cinzel'],
    bakery=CLASSIC + MERRY + ['alfa-slab-one'],
    pastry=MERRY + CLASSIC,
    bar=RETRO * 2 + MERRY + PLAIN,
    pub=CLASSIC + ['rye', 'im-fell-english-sc'],
    gelato=MERRY,
    restaurant=CLASSIC + RETRO + MERRY,
    clothes=PLAIN * 2 + CLASSIC,
    jeweller=CLASSIC,
    toys=MERRY + ['alfa-slab-one'],
    electronics=PLAIN,
    minimarket=PLAIN + ['alfa-slab-one'],
    laundry=PLAIN + ['fredoka'],
    estate=PLAIN,
    antiques=CLASSIC + ['special-elite', 'rye'],
    music=RETRO + ['bebas-neue'],
    furniture=PLAIN,
    optician=PLAIN + ['abril-fatface'],
)
CAPITALS, SMALL_ONLY = (
    {'cinzel', 'bebas-neue', 'limelight', 'rye', 'special-elite'},
    set(MERRY) | {'great-vibes', 'unifrakturcook', 'im-fell-english-sc'},
)
SIGNS = dict(
    timber=['board'] * 5 + ['glassgold'],
    pub=['board'] * 3 + ['glassgold'],
    grid=['letters', 'neon', 'glassgold', 'letters', 'board'],
    alu=['light'] * 4 + ['neon'],
    stone=['slab', 'slab', 'letters'],
    tile=['tile', 'tile', 'painted', 'board'],
    panel=['panel'] * 3 + ['light'],
    open=['light', 'painted', 'board', 'tile'],
)
ICON = dict(
    bakery='loaf',
    pastry='cone',
    bar='cup',
    pub='glass',
    wine='grapes',
    cafe='cup',
    gelato='cone',
    restaurant='fish',
    greengrocer='leaf',
    butcher='pig',
    deli='pig',
    fishmonger='fish',
    florist='flower',
    bookshop='book',
    news='book',
    clothes='dress',
    shoes='boot',
    haberdashery='spool',
    hairdresser='scissors',
    barber='scissors',
    jeweller='ring',
    hardware='key',
    optician='spectacles',
    music='note',
    spices='leaf',
    antiques='key',
    estate='key',
)
THING = dict(
    bakery=['croissant'],
    shoes=['boots'],
    music=['ukulele'],
    antiques=['horse', 'mantel_clock'],
    spices=['teapot'],
    hardware=['hammer'],
    toys=['duck', 'football'],
    cafe=['teapot'],
    greengrocer=['pear', 'apple'],
    wine=['jug'],
    souvenirs=['elephant'],
)
SHADE = dict(
    cafe=0.7,
    bar=0.6,
    bakery=0.65,
    pastry=0.6,
    gelato=0.8,
    greengrocer=0.95,
    butcher=0.7,
    fishmonger=0.8,
    florist=0.8,
    restaurant=0.6,
    deli=0.6,
    grocery=0.6,
    souvenirs=0.6,
    clothes=0.4,
    vacant=0,
    pub=0.1,
    estate=0.1,
    minimarket=0.4,
)
BRIGHT = {
    0,
    1,
    2,
    3,
    7,
    8,
    9,
    21,
    25,
    29,
    30,
    33,
    34,
    35,
}  # house walls that dark letters stand out against (the ground floor of 'modern' is dark granite)
DEPTHS = (2.4, 1.6, 1.0)  # of the rooms; thinner houses get a picture behind the glass


def ink(rnd: random.Random, c: str) -> str:
    return rnd.choice(
        ['gold', 'gold', 'white', 'cream']
        if c in DARK
        else ['black', 'navy', 'wine', 'bottle', 'white' if c in ('orange', 'mustard', 'pink', 'sage') else 'brown']
    )


def apart(trade: str, weights: dict[str, float]) -> float:
    """metres before the same kind comes again: a bar on every corner, one antiques shop in the quarter"""
    return min(60, max(21, 40 * math.sqrt(3 / max(weights.get(trade, 3), 0.1))))


class Shops:
    """the shops of a town so far"""

    def __init__(self, facades: Facades) -> None:
        self.F, self.names, self.rooms, self.last = facades, set(), {}, None

    # ------------------------------------------------------------ room for a room
    def depth(self, u: float, w: float) -> float:
        """metres of free space behind the window"""
        from shapely.geometry import Polygon

        F = self.F
        g = F.g
        if not g.get('poly'):
            return 0
        inside = Polygon(g['poly']).buffer(0).buffer(-0.34)
        taken = self.rooms.setdefault(F.bid, [])
        for d in DEPTHS:
            box = Polygon(
                [
                    F.at(u + a * (w / 2 + 0.02), o)[:2]
                    for a, o in ((-1, -0.45), (1, -0.45), (1, -d - 0.1), (-1, -d - 0.1))
                ]
            )
            if inside.contains(box) and not any(box.buffer(0.12).intersects(q) for q in taken):
                taken.append(box)
                return d
        return 0

    # ------------------------------------------------------------ one draw
    def draw(self, rnd, fam, st, near, w):
        """draws one trade, by weight and by what is near"""
        weights = {**TRADES, **({'pub': 7, 'tobacco': 1} if st.get('lang') == 'en' else {}), **(st.get('trades') or {})}
        usual = dict(weights)
        for s, d in near:
            if s['trade'] in weights and d < 90:
                weights[s['trade']] *= 0.02 if d < apart(s['trade'], usual) else 0.25
        trade = rnd.choices(list(weights), list(weights.values()))[0]
        lang = st.get('lang', 'es')
        fronts = dict(HOUSE.get(fam, OLD))
        for k, v in SUITS.get(trade, {}).items():
            fronts[k] = fronts.get(k, 0) + v * (0.4 if k in ('alu', 'panel') and fam in ('cottage', 'timber') else 1)
        front = rnd.choices(list(fronts), list(fronts.values()))[0]
        c = rnd.choice(LIKES.get(trade, DARK + LIGHT) if rnd.random() < 0.75 else DARK + LIGHT)
        if front == 'pub' and c in LIGHT:
            c = rnd.choice(DARK)
        name, sub, short = shop_names.name(trade, lang, rnd)
        font = rnd.choice(FONTS.get(trade, CLASSIC + PLAIN + RETRO))
        if (
            lang == 'de'
            and trade in ('pub', 'bakery', 'pharmacy', 'butcher', 'restaurant', 'wine')
            and rnd.random() < 0.3
        ):
            font = 'unifrakturcook'
        if font in CAPITALS or (font not in SMALL_ONLY and rnd.random() < 0.45):
            name = name.upper()
        return dict(
            trade=trade,
            front=front,
            c=c,
            name=name,
            sub=sub,
            short=short,
            font=font,
            sign=rnd.choice(SIGNS[front]),
            lang=lang,
            apart=apart(trade, usual),
        )

    def pick(self, rnd, fam, st, x, y, w):
        """a trade that is not next door already"""
        near = [(s, math.dist((x, y), (s['x'], s['y']))) for s in self.F.shops]
        near = [q for q in near if q[1] < 90]
        best = None
        for _ in range(14):
            k = self.draw(rnd, fam, st, near, w)
            clash = 9 * (k['name'].upper() in self.names) + sum(
                (6 if d < k['apart'] else 2 * (k['apart'] / 40) ** 2) * (s['trade'] == k['trade'])
                + (d < 26)
                * (
                    2 * (s['c'] == k['c'])
                    + 1.5 * (s['front'] == k['front'])
                    + (s['font'] == k['font'])
                    + (s['sign'] == k['sign'])
                )
                + (d < 9) * 2 * (s['front'] == k['front']) * (s['c'] == k['c'])
                for s, d in near
            )
            if best is None or clash < best[0]:
                best = (clash, k)
        return best[1]

    # ------------------------------------------------------------ the shop in its bay
    def place(self, u, bw, gh, fam):
        """a whole shop in a bay of the ground floor: front, room, sign, awning"""
        F = self.F
        st = F.st
        x, y, _ = F.at(u)
        rnd = random.Random(f'{st["seed"]} {x:.1f} {y:.1f}')
        rise = max(0, F.shift(u, 0))
        room = gh - rise - 0.24
        w = max(1.3, min(math.floor((bw - 0.72) * 5) / 5, 4.4))
        h = 2.8 if room > 3.4 else 2.5 if room > 3.02 else 2.3 if room > 2.75 else round(max(1.95, room - 0.40), 2)
        fh = round(min(0.72, room - h), 2)
        side = rnd.choice([-1, 1])
        if F.buried(u, 0):
            return
        # a large shop goes on in the next bay
        p = self.last
        far = p and u - p['u']
        more = (
            p
            and p['g'] is F.g
            and not p['more']
            and 0.5 < far < bw + 1.2
            and p['w'] > 2
            and w > 1.6
            and p['k']['front'] != 'open'
            and p['k']['trade'] not in ('vacant', 'barber', 'news', 'tobacco')
            and not p['closed']
            and abs(F.shift(u, 0) - F.shift(p['u'], 0)) < 0.02
            and rnd.random() < 0.16
        )
        k = p['k'] if more else self.pick(rnd, fam, st, x, y, w)
        trade, front = k['trade'], k['front']
        closed = (
            1.0 if front in ('alu', 'open', 'panel') and trade != 'vacant' and not more and rnd.random() < 0.12 else 0.0
        )
        d = 0 if closed else self.depth(u, w)
        v = rnd.randrange(6) if not more else p['v']
        # the door: at one side or in the middle, one or two leaves, in line with the window or set back
        door, leaves, back = None, 1, 0.0
        if not more and not (front == 'open' and w < 3.4):
            leaves = 2 if w >= 3.0 and rnd.random() < 0.35 else 1
            dw = 1.5 if leaves == 2 else 1.0 if w > 1.9 else 0.9
            a = w / 2 - 0.06
            door = (
                [round(-dw / 2, 2), round(dw / 2, 2)]
                if w >= 3.2 and rnd.random() < 0.3
                else [round(a - dw, 2), round(a, 2)]
                if side > 0
                else [round(-a, 2), round(-a + dw, 2)]
            )
            if d >= 1.6 and front != 'open' and rnd.random() < 0.28:
                back = 0.7
        if closed:
            F.rolled.append(
                (u, w, h, -0.104 if front == 'panel' else -0.074)
            )  # (just in front of the slats: shop_front in blender/shop_kits.py)
        F.cut(u, 0, w=w, h=h, z=0.0, arch='flat', rec=d or 0.22)
        F.put('shop_room', u, 0, t=trade, w=w, h=h, d=d, v=v, door=door)
        light = k['c'] in LIGHT
        frame = {
            'timber': 'paint',
            'pub': 'paint',
            'grid': 'dark',
            'stone': ['dark', 'wood', 'paint'][v % 3],
            'tile': ['wood', 'white', 'paint'][v % 3],
            'panel': 'dark' if light else 'white',
            'alu': ['dark', 'white'][v % 2],
            'open': 'dark',
        }[front]
        sticks = (
            []
            if front == 'open' or trade in ('vacant', 'pub')
            else rnd.sample(
                range(6)
                if trade in ('clothes', 'shoes', 'electronics', 'souvenirs')
                else [1, 3, 4]
                if trade in ('bakery', 'pastry', 'cafe')
                else [0, 3, 4, 5],
                rnd.choice([0, 0, 1, 1, 2]),
            )
        )
        F.put(
            'shop_front',
            u,
            0,
            w=w,
            h=h,
            st=front,
            c=k['c'],
            door=door,
            leaves=leaves,
            glazed=int(d > 0),
            closed=closed,
            ajar=int(d >= 1.6 and not back and leaves == 1 and rnd.random() < 0.22),
            back=back,
            arch=int(front in ('timber', 'tile') and rnd.random() < 0.3),
            frame=frame,
            tile=1 + v % 3,
            sticks=sticks,
            band=rnd.randrange(4) if rnd.random() < 0.3 and front != 'open' else None,
            lang=k['lang'],
            vacant=int(trade == 'vacant'),
        )
        if more:
            self.sign(p, k, st, w=round(far + (w + p['w']) / 2, 2), x=round(far / 2 + (w - p['w']) / 4, 2))
            p['more'] = True
            self.aside(p, u, bw)
        else:
            self.names.add(k['name'].upper())
            rec = {
                'x': x,
                'y': y,
                'yaw': F.g['yaw'],
                'w': w,
                'door': door,
                'trade': trade,
                'open': not closed and trade != 'vacant',
                'bid': F.bid,
                'lang': k['lang'],
                'c': k['c'],
                'front': front,
                'font': k['font'],
                'sign': k['sign'],
                'name': k['name'],
                'seed': rnd.randrange(1 << 20),
            }
            F.shops.append(rec)
            self.last = {
                'u': u,
                'w': w,
                'h': h,
                'fh': fh,
                'g': F.g,
                'k': k,
                'more': False,
                'closed': closed,
                'v': v,
                'rnd': rnd.randrange(1 << 20),
                'i': None,
                'rec': rec,
                'blade': None,
            }
            if trade != 'vacant':
                self.sign(self.last, k, st, w, 0.0)
        # hanging sign, awning, baskets
        end = u + side * -1 * (bw / 2 - 0.10)
        z = round(h + 0.12, 2)
        if not more and trade != 'vacant' and gh > 2.9:
            n = len(F.decor)
            self.blade(rnd, k, end, z, front)
            if len(F.decor) > n:
                self.last['blade'] = (n, end)
        c2 = None
        shade = SHADE.get(trade, 0.3) * (1.0 if front != 'pub' else 0.3)
        q = random.Random(self.last['rnd'])  # (both bays of a large shop alike)
        if not closed and q.random() < shade:
            ac = q.choice(
                [
                    'green',
                    'navy',
                    'red',
                    'wine',
                    'mustard',
                    'cream',
                    'teal',
                    'orange',
                    'black',
                    'sand',
                    'sky',
                    'pink',
                    'olive',
                    'blue',
                ]
            )
            c2 = q.choice(['white', 'cream']) if ac not in ('cream', 'sand') and q.random() < 0.5 else None
            kind = q.choice(['slope'] * 5 + ['box'] * 2 + (['dome'] if w < 3 else [])) if front != 'open' else 'slope'
            F.put(
                'shop_awning',
                u,
                h - 0.10,
                w=round(w - 0.08, 2),
                d=1.25 if front != 'open' else 1.5,
                drop=round(max(0.2, min(0.6, h - 2.2)), 2),
                st=kind,
                c=ac,
                c2=c2,
                text=k['short'] if kind != 'dome' and not c2 and q.random() < 0.6 else None,
                font=k['font'],
                edge=q.choice(['scallop', 'straight', 'point']),
            )
        elif (
            trade in ('pub', 'cafe', 'restaurant', 'florist', 'bar')
            and h > 2.4
            and rnd.random() < (0.75 if trade in ('pub', 'florist') else 0.3)
        ):
            for s in (-1, 1):
                F.put(
                    'hanging_basket',
                    u + s * (w / 2 + 0.13),
                    h - 0.02,
                    out=0.12 if front in ('timber', 'pub') else 0.06,
                    seed=rnd.randrange(6),
                )

    def aside(self, p: dict, u: float, bw: float) -> None:
        """the hanging sign of a shop that goes on in the next bay moves away from the middle of its front"""
        if p['blade'] and (p['blade'][1] - p['u']) * (u - p['u']) > 0:
            i, at = p['blade']
            r = self.F.decor[i]
            r['p'] = self.F.at(2 * p['u'] - at, 0, r['p'][2])

    def sign(self, p: Any, k: dict, st: dict, w: float, x: float) -> None:
        """(again, wider, when the shop turns out to go on in the next bay)"""
        F = self.F
        rnd = random.Random(p['rnd'] + 1)
        s, c = k['sign'], k['c']
        over = 0.5 if k['front'] in ('timber', 'pub', 'panel', 'tile') else 0.3
        tc = ink(rnd, c)
        if s in ('letters', 'painted'):
            tc = rnd.choice(
                ['black', 'navy', 'wine', 'brown', 'bottle']
                if st.get('rustic') or (st['wall_mat'] in BRIGHT and st['family'] != 'modern')
                else ['white', 'cream', 'steel' if s == 'letters' else 'white']
            )
        elif s == 'light':
            c = (
                c
                if c
                in (
                    'white',
                    'cream',
                    'red',
                    'green',
                    'blue',
                    'navy',
                    'orange',
                    'teal',
                    'wine',
                    'mustard',
                    'sky',
                    'pink',
                )
                else rnd.choice(['white', 'red', 'green', 'blue', 'orange', 'teal'])
            )
            tc = (
                'white'
                if c not in ('white', 'cream', 'sky', 'pink', 'mustard')
                else rnd.choice(['red', 'black', 'blue', 'green', 'navy'])
            )
        elif s == 'neon':
            tc = 'neon_' + rnd.choice(['red', 'blue', 'green', 'pink', 'warm', 'white'])
        elif s == 'glassgold':
            tc = 'gold'
        elif s == 'slab':
            tc = rnd.choice(['black', 'navy', 'wine', 'brown'])
        elif s == 'tile':
            c = rnd.choice(['blue', 'green', 'navy', 'wine', 'mustard'])
            tc = 'navy' if c in ('blue', 'mustard') else 'bottle' if c == 'green' else c
        kw = dict(
            w=round(w + over, 2),
            h=p['h'],
            fh=p['fh'],
            st=s,
            text=k['name'],
            sub=k['sub'] if p['fh'] > 0.5 and rnd.random() < 0.65 else None,
            font=k['font'],
            font2=rnd.choice(['montserrat', 'josefin-sans', 'oswald']),
            c=c,
            tc=tc,
            lamp=rnd.choice(['swan', 'swan', 'spot', 'strip', None])
            if s not in ('light', 'neon') and p['fh'] > 0.55
            else None,
            x=x,
        )
        F.put('shop_sign', p['u'], 0, **kw)
        if p['i'] is not None:
            F.decor[p['i']] = F.decor.pop()
        else:
            p['i'] = len(F.decor) - 1

    def blade(self, rnd: random.Random, k: dict, u: float, z: float, front: str) -> None:
        """the sign that stands out from the wall"""
        F = self.F
        t, r = k['trade'], rnd.random()
        c = k['c']
        if t == 'pharmacy':
            return F.put('blade_sign', u, z + 0.15, st='cross') if r < 0.85 else None
        if t == 'barber' and r < 0.85:
            return F.put('shop_blade', u, z - 0.45, st='pole')
        if r > 0.62:
            return
        if t in THING and rnd.random() < 0.5:
            return F.put('shop_blade', u, z + 0.1, st='good', good=rnd.choice(THING[t]))
        if front in ('alu', 'panel', 'open', 'grid') and rnd.random() < 0.7:
            if len(k['short']) < 8 and rnd.random() < 0.5:
                return F.put(
                    'shop_blade',
                    u,
                    z + 0.2,
                    st='neon',
                    text=k['short'],
                    font=rnd.choice(['bebas-neue', 'oswald', 'limelight']),
                    tc='neon_' + rnd.choice(['red', 'blue', 'green', 'pink', 'warm']),
                )
            b = rnd.choice(['white', 'red', 'green', 'blue', 'orange'])
            return F.put(
                'shop_blade',
                u,
                z + 0.1,
                st='box',
                text=k['short'],
                pic=ICON.get(t),
                font=rnd.choice(PLAIN),
                c=b,
                tc='white' if b != 'white' else rnd.choice(['red', 'black', 'blue']),
            )
        pic = ICON.get(t)
        F.put(
            'shop_blade',
            u,
            z + 0.1,
            st=rnd.choice(['round', 'oval', 'rect', 'shield']),
            pic=pic if rnd.random() < 0.7 else None,
            text=k['short'] if pic is None or rnd.random() < 0.45 else None,
            font=k['font'] if k['font'] != 'great-vibes' else 'playfair-display',
            c=c,
            tc=ink(rnd, c),
        )
