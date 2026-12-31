"""What makes a street look lived in. Called by prep_site.py after the regulated furniture (furniture.py) is placed;
fills the pedestrian streets, squares and sidewalks with improvised, plausible elements:

  cafe terraces with parasols in front of the bars, shade sails, light strings and bunting across narrow streets, a fountain
  or bandstand and a kiosk in the squares, planters, barrels, boards, fruit crates, utility cabinets, rubbish bags, covered
  parked cars, everyday clutter (clutter.py), drain gratings, utility covers, stains and fallen leaves, and people.

Output rows: {k: "kit|{parameters}" (blender/street_kits.py, facade_kits.py or an imported model), p, yaw, s}
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import json, math, random
from typing import ClassVar
from shapely.geometry import Point, LineString, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely import affinity
from furniture import R as PROP_R
import clutter

if TYPE_CHECKING:
    from shapely.geometry import MultiPolygon
    from shapely.geometry.base import BaseGeometry
    from shapely.prepared import PreparedGeometry


LIFE = ['squares', 'shop_fronts', 'big_terraces', 'overhead', 'wall_side', 'ground']
RAD = {
    'car': 2.3,
    'truck': 5.0,
    'tree': 0.9,
    'fountain_big': 3.4,
    'sculpture': 2.8,
    'bus_shelter': 2.0,
    'food_truck': 2.6,
    'pool': 4.5,
    'container': 3.3,
}  # clearance around things that the layout placed
CAR = {
    'hatch': (4.35, 1.80),
    'sedan': (4.70, 1.88),
    'suv': (4.76, 1.90),
    'estate': (4.70, 1.87),
    'van': (5.02, 2.08),
}  # length, width of the largest of each kind (blender/vehicle_kits.py)


class StreetLife:
    def __init__(
        self,
        c: dict,
        props: list[dict],
        shops: list[dict],
        plazas: list[Polygon],
        drains: list[LineString],
        angle: float,
    ) -> None:
        """c: the streets of prep_site.py; props, shops: what is there already"""
        self.c, self.props, self.shops, self.plazas, self.drains, self.ang = c, props, shops, plazas, drains, angle
        self.seed0 = c['seed']
        self.rnd = random.Random(c['seed'] + 77)
        self.spots = []  # stains and leaves, laid on the ground by wear.py
        self.rows, self.solid = [], [(p['x'], p['y'], PROP_R.get(p['k'], 0.4)) for p in props if p['k'] != 6]
        self.st = c.get('style', {})
        self.st_at, self.doing = (
            c.get('street_at') or (lambda x, y: self.st),
            None,
        )  # with zones the style depends on the place
        self.solid += [(r['p'][0], r['p'][1], RAD.get(r['k'].partition('|')[0], 0.7)) for r in c.get('given', [])]
        self.ped = c['ped'].intersection(c['BOX'].buffer(-1))
        self.ped_p, self.build_p = prep(self.ped), prep(c['BUILD'])
        self.walk = unary_union([c['ped'], c['side']])
        self.walk_p = prep(self.walk)
        self.edge = c['BUILD'].boundary
        lanes = unary_union(
            [Point(1e6, 0).buffer(1)] + [r['line'].buffer(r['lanes'] * r['lw'] / 2) for r in c['roads']]
        )
        self.road_p = prep(
            unary_union([lanes, c['carr'].difference(c['park_zone'].buffer(0.5))])
        )  # (.5: the gutter) stays empty: the traffic is not ours
        self.lane = unary_union([l.buffer(1.1) for l in c['ped_lines']]) if c['ped_lines'] else Point(1e6, 0).buffer(1)
        self.lane_p = prep(self.lane)

    def put(
        self,
        kit: str,
        x: float,
        y: float,
        /,
        z: float | None = None,
        yaw: float = 0.0,
        s: float = 1.0,
        up: float = 0.0,
        **kw,
    ) -> None:
        if self.doing and self.doing not in self.st_at(x, y).get('life', LIFE):
            return
        z = (self.c['surface_z'](x, y) if z is None else z) + up
        self.rows.append(
            {
                'k': kit + '|' + json.dumps(kw, sort_keys=True, ensure_ascii=False),
                'p': [round(x, 3), round(y, 3), round(z, 4)],
                'yaw': round(yaw, 4),
                's': [round(s, 3)] * 3,
            }
        )

    def key(self, *parts) -> None:
        """the random choices that follow depend on this key alone (kind and place, with the seed), not on how many were drawn
        before: one more bench in one square leaves every other square, street and feature as it was"""
        self.rnd.seed(' '.join(f'{p:.1f}' if isinstance(p, float) else str(p) for p in (self.seed0, *parts)))

    def spot(self, x: float, y: float, k: int, r: float) -> None:
        """0-2 stains, 3 fallen leaves"""
        yaw = self.rnd.uniform(0, 6.28)
        if 'ground' in self.st_at(x, y).get('life', LIFE):
            self.spots.append({'x': x, 'y': y, 'k': k, 'r': r, 'yaw': yaw})

    def model(
        self,
        n: str,
        x: float,
        y: float,
        /,
        yaw: float = 0.0,
        s: float = 1.0,
        ratio: float = 0.4,
        tris: int | None = None,
        **kw,
    ) -> None:
        self.put('model', x, y, yaw=yaw, s=s, n=n, **({'tris': tris} if tris else {'ratio': ratio}), **kw)

    def free(self, x: float, y: float, r: float, area: PreparedGeometry | None = None) -> bool:
        return (area or self.walk_p).contains(Point(x, y).buffer(r * 0.9)) and all(
            math.hypot(x - a, y - b) > r + q + 0.15 for a, b, q in self.solid
        )

    def take(self, x: float, y: float, r: float) -> None:
        self.solid.append((x, y, r))

    # ------------------------------------------------------------ squares
    def squares(self) -> None:
        """the middle of large squares: a fountain or a bandstand, with benches and planters around it"""
        big = sorted(self.plazas, key=lambda g: -g.area)
        for i, pz in enumerate(big):
            if pz.area < 260:
                continue
            self.key('square', *pz.bounds[:2])
            core = pz.buffer(-5.5)
            if core.is_empty:
                continue
            c0 = max(getattr(core, 'geoms', [core]), key=lambda g: g.area).representative_point()
            best = None
            for dx in range(-10, 11, 2):
                for dy in range(-10, 11, 2):
                    x, y = c0.x + dx, c0.y + dy
                    if self.free(x, y, 3.8, self.ped_p):
                        d = -pz.exterior.distance(Point(x, y))
                        if best is None or d < best[0]:
                            best = (d, x, y)
            if best:
                _, x, y = best
                if i % 2 == 0:
                    self.put('fountain_big', x, y, yaw=self.ang, r=2.4)
                    r = 3.4
                else:
                    self.put('bandstand', x, y, yaw=self.ang)
                    r = 4.6
                self.take(x, y, r)
                for k in range(8):  # benches and planters in a ring around it
                    a = self.ang + (k + 0.5) * math.pi / 4
                    bx, by = x + (r + 2.3) * math.cos(a), y + (r + 2.3) * math.sin(a)
                    if self.free(bx, by, 0.9, self.ped_p):
                        if k % 2:
                            self.put('planter', bx, by, yaw=a, st='round', seed=k)
                            self.take(bx, by, 0.6)
                        else:
                            self.props.append(
                                {
                                    'k': 1,
                                    'v': 0,
                                    'x': round(bx, 3),
                                    'y': round(by, 3),
                                    'z': round(self.c['surface_z'](bx, by), 3),
                                    'yaw': round(a + math.pi / 2, 4),
                                    's': 1.0,
                                }
                            )
                            self.take(bx, by, 0.9)
            self.near(
                pz,
                'kiosk',
                1.9,
                dict(c=self.rnd.choice([1, 2, 4]), name=self.rnd.choice(['PRENSA', 'FLORES', 'HELADOS'])),
                1,
            )
            self.near(pz, 'advert', 0.8, dict(k=self.rnd.randrange(6)), 2)
            lamps = 0  # lamp posts and planters on a loose grid
            x0, y0, x1, y1 = pz.bounds
            for gx in range(int(x0), int(x1), 9):
                for gy in range(int(y0), int(y1), 9):
                    x, y = gx + self.rnd.uniform(-1, 1), gy + self.rnd.uniform(-1, 1)
                    if pz.buffer(-1.5).contains(Point(x, y)) and self.free(x, y, 0.75, self.ped_p):
                        if (gx // 9 + gy // 9) % 2 and lamps < 8:
                            self.props.append(
                                {
                                    'k': 5,
                                    'v': 0,
                                    'x': round(x, 3),
                                    'y': round(y, 3),
                                    'z': round(self.c['surface_z'](x, y), 3),
                                    'yaw': round(self.ang, 4),
                                    's': 1.0,
                                }
                            )
                            lamps += 1
                        else:
                            self.put(
                                'planter',
                                x,
                                y,
                                yaw=self.ang,
                                st=self.rnd.choice(['square', 'round', 'steel']),
                                seed=self.rnd.randrange(5),
                            )
                        self.take(x, y, 0.75)

    def near(self, pz: Polygon, kit: str, r: float, kw: dict, n: int) -> None:
        ring = pz.buffer(-3.2).difference(pz.buffer(-6.5))
        if ring.is_empty:
            return
        x0, y0, x1, y1 = ring.bounds
        self.key('near', kit, x0, y0)
        for _ in range(160):
            x, y = self.rnd.uniform(x0, x1), self.rnd.uniform(y0, y1)
            if n and ring.contains(Point(x, y)) and self.free(x, y, r + 0.5, self.ped_p):
                self.put(kit, x, y, yaw=self.ang + self.rnd.randrange(4) * math.pi / 2, **kw)
                self.take(x, y, r)
                n -= 1

    # ------------------------------------------------------------ in front of the shops
    # what a shop puts out: (piece of blender/shop_kits.py, its width) or an imported model
    PUTS: ClassVar = {
        'florist': ['flowers', 'pots', 'flowers'],
        'greengrocer': ['fruit', 'fruit'],
        'grocery': ['fruit', 'bench'],
        'minimarket': ['fruit', 'freezer'],
        'bookshop': ['books', 'cards'],
        'news': ['mags', 'cards'],
        'souvenirs': ['cards', 'table'],
        'clothes': ['clothes', 'topiary'],
        'shoes': ['shoes'],
        'hardware': ['tools'],
        'antiques': ['old', 'old'],
        'toys': ['toys'],
        'gelato': ['cone', 'bench', 'board'],
        'bakery': ['bench', 'board'],
        'pastry': ['topiary', 'board'],
        'cafe': ['board', 'topiary', 'bench'],
        'bar': ['barrel', 'board', 'menu'],
        'pub': ['barrel', 'bench', 'board'],
        'wine': ['barrel', 'board'],
        'restaurant': ['menu', 'topiary', 'board'],
        'butcher': ['board'],
        'deli': ['board', 'barrel'],
        'fishmonger': ['board'],
        'hairdresser': ['board', 'topiary'],
        'barber': ['board', 'bench'],
        'jeweller': ['topiary'],
        'furniture': ['old', 'topiary'],
        'spices': ['table', 'board'],
        'music': ['board', 'cards'],
        'haberdashery': ['table'],
        'estate': ['board'],
        'optician': ['topiary'],
        'laundry': ['bench'],
        'pharmacy': ['topiary'],
        'tobacco': ['cards'],
        'electronics': ['board'],
    }
    WIDE: ClassVar = {
        'flowers': (1.5, 0.86),
        'pots': (1.4, 0.64),
        'fruit': (1.7, 1.0),
        'books': (1.2, 0.58),
        'cards': (0.62, 0.64),
        'mags': (1.0, 0.46),
        'table': (1.4, 0.66),
        'clothes': (1.3, 0.56),
        'shoes': (1.2, 0.66),
        'tools': (1.8, 0.66),
        'old': (1.8, 0.92),
        'toys': (1.2, 0.64),
        'cone': (0.56, 0.64),
        'bench': (1.5, 0.52),
        'board': (0.50, 0.92),
        'topiary': (0.46, 0.56),
        'barrel': (1.95, 1.05),
        'menu': (0.44, 0.48),
        'freezer': (1.2, 0.74),
    }
    TERRACE: ClassVar = {
        'bar': 0.8,
        'pub': 0.7,
        'cafe': 0.95,
        'restaurant': 0.85,
        'gelato': 0.8,
        'bakery': 0.35,
        'pastry': 0.5,
        'wine': 0.5,
        'deli': 0.2,
    }
    SEATS: ClassVar = {
        'bar': ['plastic', 'wood', 'bistro', 'barrel', 'metal'],
        'pub': ['wood', 'barrel', 'dark'],
        'cafe': ['bistro', 'metal', 'wood', 'dark'],
        'restaurant': ['dark', 'wood', 'bistro'],
        'gelato': ['metal', 'plastic'],
        'bakery': ['bistro', 'metal'],
        'pastry': ['bistro'],
        'wine': ['barrel', 'dark'],
        'deli': ['barrel', 'wood'],
    }

    def shop_fronts(self) -> None:
        """goods, boards and tables in front of the shops"""
        for sh in self.shops:
            c, s = math.cos(sh['yaw']), math.sin(sh['yaw'])
            t = sh['trade']
            rnd = random.Random(sh['seed'])

            def at(u, o):
                return (sh['x'] + c * u - s * o, sh['y'] + s * u + c * o)

            if not sh['open'] or not self.c['BOX'].buffer(-1.5).contains(
                Point(at(0, 0.5))
            ):  # (beyond the box there is no street)
                continue
            if rnd.random() < self.TERRACE.get(t, 0):
                self.terrace(at, sh, rnd)
            puts = list(self.PUTS.get(t, []))
            rnd.shuffle(puts)
            puts.sort(key=lambda k: k in ('board', 'topiary', 'menu'))
            a, door = sh['w'] / 2, sh['door']
            # along the wall, clear of the door and of the way to it
            spots = (
                [(-a - 0.35, a + 0.35)]
                if not door
                else [q for q in ((-a - 0.35, door[0] - 0.12), (door[1] + 0.12, a + 0.35)) if q[1] - q[0] > 0.5]
            )
            for lo, hi in spots:
                n = 0
                for k in puts[:3]:
                    w, d = self.WIDE[k]
                    w = (
                        min(w, round(hi - lo, 1))
                        if k
                        in (
                            'flowers',
                            'pots',
                            'fruit',
                            'books',
                            'table',
                            'clothes',
                            'shoes',
                            'mags',
                            'toys',
                            'bench',
                            'old',
                        )
                        else w
                    )
                    if (
                        rnd.random() < (0.35 if n else 0) + (0.3 if k in ('board', 'topiary') else 0)
                        or w < min(self.WIDE[k][0], 0.9)
                        or hi - lo < w
                    ):
                        continue
                    if self.stand(at, sh, k, lo + w / 2, w, d, rnd):
                        lo += w + 0.12
                        n += 1
                        puts.remove(k)

    def stand(self, at, sh, k, u, w, d, rnd):
        """one thing in front of a shop: its whole footprint has to be free pavement"""
        foot = Polygon([at(u - w / 2, 0.13), at(u + w / 2, 0.13), at(u + w / 2, 0.13 + d), at(u - w / 2, 0.13 + d)])
        if (
            not self.walk_p.contains(foot.buffer(-0.04))
            or self.lane_p.intersects(foot)
            or any(foot.distance(Point(a, b)) < r for a, b, r in self.solid)
        ):
            return False
        x, y = at(u, 0.13)
        n = max(1, math.ceil(w / d))
        self.put(
            'shop_stand',
            x,
            y,
            yaw=sh['yaw'],
            kind=k,
            seed=rnd.randrange(24),
            lang=sh['lang'],
            **({'w': round(w, 1)} if w != 1.4 else {}),
        )
        for i in range(n):
            self.take(*at(u - w / 2 + w * (i + 0.5) / n, 0.13 + d / 2), min(d, w / n) / 2 + 0.05)
        return True

    def terrace(self, at: Callable, sh: dict, rnd: random.Random) -> None:
        """tables of a bar, with parasols and guests"""
        x, y = at(0, 3.4)
        if any(math.dist((x, y), q) < 13 for q in self.terraces):  # leave open street between two terraces
            return
        self.terraces.append((x, y))
        look = rnd.choice(self.SEATS.get(sh['trade'], ['metal'])), rnd.choice([2, 2, 3, 4]), rnd.randrange(12)
        c, m = rnd.randrange(8), 0
        shade = rnd.random() < 0.75
        for row in (3.4, 6.3):
            for u in (0, 2.9, -2.9, 5.8):
                x, y = at(u, row)
                if (
                    m < 5
                    and self.free(x, y, 1.15, self.ped_p)
                    and self.edge.distance(Point(x, y)) > 2.2
                    and not (row < 6 and self.lane_p.contains(Point(x, y)) and self.edge.distance(Point(x, y)) < 3.4)
                ):
                    self.set(x, y, sh['yaw'], c, shade and (row < 6 or rnd.random() < 0.5), look)
                    m += 1

    def set(
        self,
        x: float,
        y: float,
        line: float,
        c: float,
        parasol: bool = True,
        look: tuple[str, int, int] = ('metal', 2, 0),
    ) -> None:
        """table, chairs and a parasol; line: direction of the row (the parasols of a terrace stay parallel). look: kind of furniture, chairs, seed"""
        yaw = line + math.pi / 2 + self.rnd.uniform(-0.12, 0.12)
        kind, n, seed = look
        if kind == 'metal':
            self.model('outdoor_table_chair_set_01', x, y, yaw=yaw, ratio=0.45)
        else:
            self.put('cafe_set', x, y, yaw=yaw, st=kind, n=n, seed=(seed + len(self.rows)) % 5 + seed)
        if kind != 'barrel':
            self.tables.append((x, y, yaw))
        self.take(x, y, 1.15)
        if parasol:
            self.put('parasol', x - 0.80 * math.sin(line), y + 0.80 * math.cos(line), yaw=line, c=c, r=1.35)

    def big_terraces(self) -> None:
        """terraces that belong to nobody in particular, in the squares"""
        for pz in sorted(self.plazas, key=lambda g: -g.area)[:4]:
            in_ = prep(pz.buffer(-2.4))
            x0, y0, x1, y1 = pz.bounds
            self.key('terraces', x0, y0)
            c = self.rnd.randrange(8)
            n = 0
            look = (
                self.rnd.choice(['metal', 'wood', 'bistro', 'plastic', 'dark']),
                self.rnd.choice([2, 4]),
                self.rnd.randrange(12),
            )
            for _ in range(60):
                x, y = self.rnd.uniform(x0, x1), self.rnd.uniform(y0, y1)
                if n >= 2 or not in_.contains(Point(x, y)) or any(math.dist((x, y), q) < 13 for q in self.terraces):
                    continue
                got = 0
                for i in range(3):
                    for j in range(2):
                        a, b = (i - 1) * 2.9, (j - 0.5) * 2.9
                        q = self.ang
                        px, py = x + a * math.cos(q) - b * math.sin(q), y + a * math.sin(q) + b * math.cos(q)
                        if in_.contains(Point(px, py)) and self.free(px, py, 1.15, self.ped_p):
                            self.set(px, py, q, c, True, look)
                            got += 1
                if got >= 3:
                    n += 1
                    self.terraces.append((x, y))
                    c = self.rnd.randrange(8)
                    look = (
                        self.rnd.choice(['metal', 'wood', 'bistro', 'plastic', 'dark']),
                        self.rnd.choice([2, 4]),
                        self.rnd.randrange(12),
                    )

    # ------------------------------------------------------------ across the pedestrian streets
    def overhead(self):
        """sails, garlands and cables across narrow streets"""
        BOX = self.c['BOX'].buffer(-2)
        for li, l0 in enumerate(self.c['ped_lines']):
            l0 = l0.intersection(BOX)
            if l0.is_empty:
                continue
            self.key('overhead', *l0.bounds[:2])
            style = self.rnd.choice(['sail', 'sail', 'bulbs', 'mix', 'garland', None, None])
            for g in getattr(l0, 'geoms', [l0]):
                if style is None or g.geom_type != 'LineString' or g.length < 8:
                    continue
                s, k = self.rnd.uniform(2.5, 5), 0
                while s < g.length - 2:
                    p, q = g.interpolate(s), g.interpolate(min(s + 0.5, g.length))
                    tx, ty = q.x - p.x, q.y - p.y
                    n = math.hypot(tx, ty) or 1
                    nx, ny = -ty / n, tx / n
                    d = []
                    for sg in (1, -1):
                        h = LineString([(p.x, p.y), (p.x + nx * 9 * sg, p.y + ny * 9 * sg)]).intersection(self.edge)
                        d.append(p.distance(h) if not h.is_empty else None)
                    if None not in d and 3.5 < d[0] + d[1] < 13 and min(d) > 0.8 and self.ped_p.contains(p):
                        L = d[0] + d[1]
                        off = (d[0] - d[1]) / 2
                        x, y = p.x + nx * off, p.y + ny * off
                        yaw = math.atan2(ny, nx)
                        z = self.c['surface_z'](x, y)
                        kind = style if style != 'mix' else ('sail', 'bulbs')[k % 2]
                        if kind == 'sail':
                            self.put(
                                'sail',
                                x,
                                y,
                                z=z + 7.1 + 0.35 * (k % 2),
                                yaw=yaw,
                                L=round(L * 2) / 2,
                                w=3.1,
                                c=(li + k) % 3,
                                seed=k % 4,
                            )
                        elif kind == 'bulbs':
                            self.put(
                                'bulbs', x, y, z=z + 5.7, yaw=yaw + (0.35 if k % 2 else -0.35), L=round(L * 2) / 2 + 0.5
                            )
                        else:
                            self.put(
                                'garland',
                                x,
                                y,
                                z=z + 6.0,
                                yaw=yaw + (0.3 if k % 2 else -0.3),
                                L=round(L * 2) / 2 + 0.5,
                                seed=k % 3,
                            )
                    s += 4.3 if style == 'sail' else 5.0
                    k += 1

    # ------------------------------------------------------------ along the walls, on the ground
    def wall_side(self) -> None:
        """cabinets, planters and bags leaning on the facades"""
        ls = self.edge.intersection(self.walk.buffer(0.6)).intersection(self.c['BOX'].buffer(-1.5))
        near_shop = [(s['x'], s['y'], s['w'] / 2 + 0.9) for s in self.shops]
        for g in getattr(ls, 'geoms', [ls]):
            if g.geom_type != 'LineString':
                continue
            self.key('wall', *g.coords[0])
            s = self.rnd.uniform(1, 6)
            while s < g.length:
                p, q = g.interpolate(s), g.interpolate(min(s + 0.3, g.length))
                tx, ty = q.x - p.x, q.y - p.y
                n = math.hypot(tx, ty)
                if n > 0.1:
                    for sg in (1, -1):
                        nx, ny = -ty / n * sg, tx / n * sg
                        x, y = p.x + nx * 0.42, p.y + ny * 0.42
                        if (
                            self.walk_p.contains(Point(x, y).buffer(0.3))
                            and self.free(x, y, 0.45)
                            and not any(math.hypot(x - a, y - b) < r for a, b, r in near_shop)
                        ):
                            yaw = math.atan2(ny, nx) - math.pi / 2
                            r = self.rnd.random()
                            if r < 0.16:
                                self.model(
                                    self.rnd.choice(['utility_box_01', 'utility_box_02']), x, y, yaw=yaw + math.pi
                                )
                            elif r < 0.50 and self.edge.distance(Point(p.x + nx * 3.4, p.y + ny * 3.4)) > 0.9:
                                self.put(
                                    'planter',
                                    x + nx * 0.1,
                                    y + ny * 0.1,
                                    yaw=yaw,
                                    st='long',
                                    seed=self.rnd.randrange(4),
                                )
                            elif r < 0.56:
                                self.model('trashbag', x, y, yaw=self.rnd.uniform(0, 6))
                                self.model(
                                    'trashbag', x + tx / n * 0.5, y + ty / n * 0.5, yaw=self.rnd.uniform(0, 6), s=0.85
                                )
                            elif r < 0.72:
                                self.model(
                                    self.rnd.choice(['potted_plant_01', 'potted_plant_02']),
                                    x,
                                    y,
                                    yaw=self.rnd.uniform(0, 6),
                                    tris=4500,
                                )
                            else:
                                break
                            self.take(x, y, 0.8)
                            break
                s += self.rnd.uniform(5, 11)

    def ground(self) -> None:
        """gratings, covers and weeds"""
        rnd = self.rnd
        for d in self.drains:  # grating along the central channel
            n = int(d.length)
            for i in range(n):
                p, q = d.interpolate(i + 0.5), d.interpolate(min(i + 0.7, d.length))
                if self.ped_p.contains(p) and self.c['BOX'].contains(p):
                    self.put('grate', p.x, p.y, yaw=math.atan2(q.y - p.y, q.x - p.x), L=1.0)
        every = unary_union([self.walk, self.c['carr']]).intersection(self.c['BOX'].buffer(-1.5))
        ep = prep(every.buffer(-0.7))
        x0, y0, x1, y1 = every.bounds
        drain = unary_union(self.drains).buffer(0.7) if self.drains else Point(1e6, 0)
        dp = prep(drain)
        n = int(every.area / 26)
        for i in range(int(n * (x1 - x0) * (y1 - y0) / max(every.area, 1))):
            self.key('spot', i)
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            P = Point(x, y)
            if not ep.contains(P):
                continue
            car = self.c['carr'].contains(P)
            r = rnd.random()
            if r < 0.20 and not car and not dp.contains(P) and self.free(x, y, 0.5):
                self.put('cover', x, y, yaw=self.ang, st=rnd.choice([0, 0, 1, 2]))
                self.take(x, y, 0.5)
            else:
                k = rnd.choice([0, 1, 2]) if not car else rnd.choice([0, 0, 2])
                q = rnd.choice([0.5, 0.8, 1.2]) if not car else rnd.choice([0.8, 1.4])
                if ep.contains(P.buffer(q)):
                    self.spot(x, y, k, q)
        for t in [p for p in self.props if p['k'] in (0, 11)]:  # leaves under the trees
            self.key('leaves', float(t['x']), float(t['y']))
            for _ in range(2):
                a, d = rnd.uniform(0, 6.28), rnd.uniform(0.8, 2.4)
                x, y = t['x'] + d * math.cos(a), t['y'] + d * math.sin(a)
                if every.contains(Point(x, y).buffer(0.8)):
                    self.spot(x, y, 3, 1.0)
        self.key('covers')
        pk = self.c['park_zone']  # cars under covers in the parking lane
        if not pk.is_empty:
            for g in getattr(pk, 'geoms', [pk]):
                if g.geom_type == 'Polygon' and g.area > 25:
                    m = g.minimum_rotated_rectangle.exterior.coords
                    e = max(zip(m, m[1:]), key=lambda s: math.dist(*s))
                    yaw = math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])
                    for _ in range(0 if self.st_at(g.centroid.x, g.centroid.y).get('cars') else 12):
                        x, y = rnd.uniform(g.bounds[0], g.bounds[2]), rnd.uniform(g.bounds[1], g.bounds[3])
                        if (
                            g.buffer(-0.7).contains(Point(x, y))
                            and self.c['BOX'].buffer(-4).contains(Point(x, y))
                            and all(math.hypot(x - a, y - b) > 2.6 + q for a, b, q in self.solid)
                            and self.off_road(x, y, yaw, 4.6, 1.8)
                        ):
                            self.model('covered_car', x, y, yaw=yaw + math.pi / 2, ratio=0.6)
                            self.take(x, y, 2.4)

    def off_road(self, x: float, y: float, along: float, L: float, W: float) -> bool:
        """whether a vehicle of that size stands clear of every driving lane"""
        c, s = math.cos(along), math.sin(along)
        return not self.road_p.intersects(
            Polygon(
                [
                    (x + c * u * L / 2 - s * v * W / 2, y + s * u * L / 2 + c * v * W / 2)
                    for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
            )
        )

    # ------------------------------------------------------------ parked cars, signals
    def cars(self) -> None:
        """street["cars"]: share of the parking spaces taken. The lanes stay empty, whoever uses the town has traffic of their own.
        street["lights"]: signals"""
        rnd = self.rnd
        BOX = self.c['BOX'].buffer(-3.0)
        jun = self.c['junctions']
        cross = [LineString([x['a'], x['b']]) for x in self.c['crossings']]

        def put(p, yaw, r=2.2):
            P = Point(p)
            if (
                BOX.contains(P)
                and self.free(p[0], p[1], r, prep(self.c['carr'].buffer(1.5)))
                and all(l.distance(P) > 4.6 for l in cross)
            ):
                st = rnd.choice(self.st_at(*p).get('car_kinds', ['hatch', 'sedan', 'suv', 'estate', 'hatch', 'van']))
                if self.off_road(*p, yaw, *CAR[st]):
                    self.put('car', *p, yaw=yaw - math.pi / 2, st=st, c=rnd.randrange(10))
                    self.take(*p, r)

        for r in self.c['roads']:
            m = r['line'].interpolate(0.5, normalized=True)
            if not self.st_at(m.x, m.y).get('cars'):
                continue
            L, half = r['line'], r['lanes'] * r['lw'] / 2
            self.key('parked', m.x, m.y)
            for sg, w in ((1, r['pl']), (-1, r['pr'])):
                s = 3.5
                while w and s < L.length - 3:
                    a, b = L.interpolate(s - 0.5), L.interpolate(s + 0.5)
                    t = math.atan2(b.y - a.y, b.x - a.x)
                    o = sg * (half + w / 2 + 0.04)
                    q = ((a.x + b.x) / 2 - math.sin(t) * o, (a.y + b.y) / 2 + math.cos(t) * o)
                    if rnd.random() < self.st_at(*q).get('cars', 0) and all(math.dist(q, j) > 13 for j in jun):
                        put(q, t + (0 if sg < 0 or r['oneway'] else math.pi) + rnd.uniform(-0.02, 0.02))
                    s += 5.7
        for x in self.c['crossings']:  # a signal at the end of every zebra on the drivers' right
            a, b = x['a'], x['b']
            m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            self.key('signal', float(m[0]), float(m[1]))
            if not self.st_at(*m).get('lights'):
                continue
            j = min(jun, key=lambda q: math.dist(q, m), default=None)
            if j is None:
                continue
            w = math.dist(a, b)
            d = ((m[0] - j[0]), (m[1] - j[1]))
            n = math.hypot(*d)
            d = (d[0] / n, d[1] / n)
            right = (-d[1], d[0])  # of somebody driving towards the junction
            for e in (a, b):
                if (e[0] - m[0]) * right[0] + (e[1] - m[1]) * right[1] > 0:
                    px, py = e[0] + right[0] * 0.75 + d[0] * 2.7, e[1] + right[1] * 0.75 + d[1] * 2.7
                    if self.walk_p.contains(Point(px, py)):
                        self.put('traffic_light', px, py, yaw=math.atan2(d[1], d[0]) - math.pi / 2, arm=0)
                        self.take(px, py, 0.4)

    # ------------------------------------------------------------ people
    def people(self) -> None:
        """street["people"]: how many on their feet per 100 m2 of pavement; the same number decides how full terraces and benches are"""
        rnd = random.Random(self.c['seed'] + 990)

        def key(*parts):  # as self.key(), for the people's own stream
            rnd.seed(' '.join(f'{p:.1f}' if isinstance(p, float) else str(p) for p in (self.seed0, 'people', *parts)))

        def busy(x, y):
            return self.st_at(x, y).get('people', 1.0)

        last = [None]

        def who(names):  # never the same one twice in a row
            n = rnd.choice([a for a in names if a != last[0]] or names)
            last[0] = n
            return n

        def put(kit, v, x, y, yaw, up=0.0, s=None):
            return self.put(kit, x, y, yaw=yaw, s=s or rnd.uniform(0.96, 1.04), up=up, v=v, c=rnd.randrange(4))

        for x, y, yaw in self.tables:  # the two chairs stand along the Y axis of the set
            key('table', float(x), float(y))
            if rnd.random() < min(0.75, 0.5 * busy(x, y)):
                pair = (
                    [('sit_man', 1), ('sit_woman', -1)]
                    if rnd.random() < 0.7
                    else [(rnd.choice(['sit_man', 'sit_woman']), rnd.choice([-1, 1]))]
                )
                for v, sg in pair:
                    d = 0.56 * sg
                    put(
                        'sitter',
                        v,
                        x - math.sin(yaw) * d,
                        y + math.cos(yaw) * d,
                        yaw + (math.pi if sg > 0 else 0),
                        s=0.97,
                    )
        for p in self.props:
            key('bench', float(p['x']), float(p['y']))
            if p['k'] == 1 and rnd.random() < min(0.6, 0.4 * busy(p['x'], p['y'])):
                two = rnd.random() < 0.4
                for v, u in (
                    (('sit_old', -0.42), ('sit_friend', 0.42))
                    if two
                    else ((rnd.choice(['sit_old', 'sit_friend']), rnd.uniform(-0.45, 0.45)),)
                ):
                    c, s = math.cos(p['yaw']), math.sin(p['yaw'])
                    put(
                        'sitter',
                        v,
                        p['x'] + c * u - s * 0.02,
                        p['y'] + s * u + c * 0.02,
                        p['yaw'] + math.pi,
                        up=0.05,
                        s=1.0,
                    )
        zone = self.walk.intersection(self.c['BOX'].buffer(-1.5))
        zp = prep(zone.buffer(-0.45))
        if zone.is_empty:
            return
        x0, y0, x1, y1 = zone.bounds
        n = zone.area / 100
        tries = int(6 * n * (x1 - x0) * (y1 - y0) / zone.area)
        WALK = ['man_walk', 'woman_walk', 'man_jacket', 'woman_dress', 'old_woman', 'student']
        for i in range(tries):  # (on average six tries per 100 m2: keep one in 6 / density)
            key('walker', i)  # each try on its own: who is kept here does not change who comes there
            x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
            if rnd.random() > busy(x, y) / 6 * 1.5 or not zp.contains(Point(x, y)) or not self.free(x, y, 0.45):
                continue
            e = self.edge.interpolate(self.edge.project(Point(x, y)))
            d = math.hypot(x - e.x, y - e.y)
            along = (
                math.atan2(y - e.y, x - e.x) + math.pi / 2 if d > 0.05 else self.ang
            )  # parallel to the nearest front
            q = rnd.random()
            if q < 0.62 or d > 9:  # on their way, alone or two abreast
                a = along + rnd.choice([0, math.pi]) + rnd.uniform(-0.18, 0.18)
                put('person', who(WALK), x, y, a - math.pi / 2)
                self.take(x, y, 0.45)
                if rnd.random() < 0.38:
                    v, w = (who(WALK), 0.72) if rnd.random() < 0.7 else ('boy', 0.62)
                    u, t = x - math.sin(a) * w, y + math.cos(a) * w
                    if zp.contains(Point(u, t)) and self.free(u, t, 0.2):
                        put('person', v, u, t, a - math.pi / 2)
                        self.take(u, t, 0.4)
            elif q < 0.86:  # a chat: two or three facing each other
                k = 3 if rnd.random() < 0.3 else 2
                a0 = rnd.uniform(0, 6.28)
                r = 0.52 if k == 2 else 0.62
                names = rnd.sample(['man_talk', 'woman_talk', 'tourist', 'old_man', 'woman_phone'], k)
                if self.free(x, y, 1.0) and zp.contains(Point(x, y).buffer(r)):
                    for i, v in enumerate(names):
                        a = a0 + i * math.tau / k
                        put(
                            'person',
                            v,
                            x + r * math.cos(a),
                            y + r * math.sin(a),
                            a + math.pi / 2 + rnd.uniform(-0.15, 0.15),
                        )
                    self.take(x, y, 1.0)
            else:  # waiting, on the phone
                put(
                    'person',
                    who(['man_call', 'woman_phone', 'tourist', 'girl', 'old_man']),
                    x,
                    y,
                    along + rnd.uniform(-1.2, 1.2),
                )
                self.take(x, y, 0.5)

    def run(self):
        """plans the life of all streets -> [piece]"""
        zones = self.c.get('styles_here') or [self.st]  # the styles choose
        life = [f for f in LIFE if any(f in st.get('life', LIFE) for st in zones)]
        self.terraces, self.tables = [], []
        extra = clutter.Clutter(self)
        self.holes = extra.holes
        extra.early()
        self.key('cars')
        self.cars()
        for f in life:
            if f == 'ground':  # (the ground goes around the people)
                self.doing = None
                extra.late()
                self.people()
            self.doing = f if len(zones) > 1 else None
            self.key(f)  # every kind of thing draws from its own stream, and within it every place from its own
            getattr(self, f)()
        if 'ground' not in life:
            self.doing = None
            extra.late()
            self.people()
        return self.rows


# ---------------------------------------------------------------- pavement design
def main_angle(build: MultiPolygon) -> float:
    """dominant direction of the walls (radians, modulo 90 degrees)"""
    sx = sy = 0.0
    for g in getattr(build, 'geoms', [build]):
        c = list(g.exterior.coords)
        for a, b in zip(c, c[1:]):
            l = math.dist(a, b)
            if l > 2:
                q = 4 * math.atan2(b[1] - a[1], b[0] - a[0])
                sx += l * math.cos(q)
                sy += l * math.sin(q)
    return math.atan2(sy, sx) / 4


def pavement(
    ped: BaseGeometry, build: MultiPolygon, ped_lines: list[LineString], clip: Polygon, ang: float, seed: int = 1
) -> tuple[dict[str, BaseGeometry], list[Polygon], list[LineString]]:
    """splits the pedestrian surface into materials. returns ({class: geometry}, squares, drain lines)"""
    rnd = random.Random(seed)
    ped = ped.intersection(clip)

    def geoms(g):
        return [h for h in getattr(g, 'geoms', [g]) if h.geom_type == 'Polygon' and h.area > 0.3]

    open_ = ped.buffer(-6.5).buffer(6.4)
    plazas = [g for g in geoms(open_.intersection(ped)) if g.area > 180]
    P = unary_union(plazas) if plazas else Point(1e6, 0).buffer(0.1)
    border = build.buffer(1.25, join_style='mitre').intersection(ped)
    slabs, brick, mosaic, drains = [border], [], [], []
    for l in ped_lines:  # cross bands + central channel
        l = l.intersection(clip)
        for g in getattr(l, 'geoms', [l]):
            if g.geom_type != 'LineString' or g.length < 4:
                continue
            g = g.simplify(0.4)
            out = g.difference(P.buffer(0.5))
            for h in getattr(out, 'geoms', [out]):
                if h.geom_type == 'LineString' and h.length > 3:
                    drains.append(h)
                    slabs.append(h.buffer(0.42, cap_style='flat', join_style='mitre'))
            s, k, style = 2.0, 0, rnd.random()
            cuts = []
            while s < g.length:
                p, q = g.interpolate(s), g.interpolate(min(s + 0.4, g.length))
                n = math.hypot(q.x - p.x, q.y - p.y)
                if n > 0.05:
                    nx, ny = -(q.y - p.y) / n, (q.x - p.x) / n
                    b = LineString([(p.x - nx * 9, p.y - ny * 9), (p.x + nx * 9, p.y + ny * 9)])
                    slabs.append(b.buffer(0.30, cap_style='flat').difference(P))
                    cuts.append((p, nx, ny))
                s += 6.4
            if style < 0.45:  # every other panel in brick
                for (p, nx, ny), (q, mx, my) in list(zip(cuts, cuts[1:]))[::2]:
                    from shapely.geometry import Polygon

                    brick.append(
                        Polygon(
                            [
                                (p.x - nx * 9, p.y - ny * 9),
                                (p.x + nx * 9, p.y + ny * 9),
                                (q.x + mx * 9, q.y + my * 9),
                                (q.x - mx * 9, q.y - my * 9),
                            ]
                        )
                        .buffer(0)
                        .difference(P)
                    )
    for pz in plazas:  # squares: slab grid with mosaic and sett panels
        core = pz.buffer(-3.4, join_style='mitre')
        if core.is_empty:
            continue
        ring = core.difference(core.buffer(-0.7, join_style='mitre'))
        slabs.append(ring)
        inner = core.buffer(-0.7, join_style='mitre')
        cx, cy = pz.centroid.x, pz.centroid.y
        T, cells = 8.0, []
        k = int(math.hypot(pz.bounds[2] - pz.bounds[0], pz.bounds[3] - pz.bounds[1]) / T) + 2
        for i in range(-k, k + 1):
            for j in range(-k, k + 1):
                cell = affinity.rotate(
                    box(cx + i * T + 0.35, cy + j * T + 0.35, cx + (i + 1) * T - 0.35, cy + (j + 1) * T - 0.35),
                    math.degrees(ang),
                    origin=(cx, cy),
                )
                if cell.intersects(inner):
                    cells.append(cell.intersection(inner))  # the others keep the fan setts
                    if (i + j) % 2 == 0:
                        mosaic.append(cells[-1])
        slabs.append(inner.difference(unary_union(cells)))
    # (each class takes what is left by the ones before it)
    out, used = {}, None
    for name, gs in (('slabs', slabs), ('mosaic', mosaic), ('brickpave', brick)):
        g = unary_union(gs).intersection(ped) if gs else Point(1e6, 0).buffer(0.01).intersection(ped)
        g = g if used is None else g.difference(used)
        g = g.buffer(-0.02, join_style='mitre').buffer(0.02, join_style='mitre')
        used = g if used is None else used.union(g)
        out[name] = g
    wide = ped.buffer(-10).buffer(9.9).intersection(ped)  # the squares proper, without the streets they run into
    return out, [g for g in geoms(wide) if g.area > 260], drains
