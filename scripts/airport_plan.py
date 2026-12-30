"""The plan of an airport from the map: which building is what, where the stands are and what stands on them, the paint on the ground, the
car parks and streets in front of the terminal, fences, masts. For any airport: what the map knows is used, the rest follows from the shape
of the aprons. No Blender here; scripts/airport.py calls it, blender/airport_build.py builds what it writes.

Everything is in metres from the centre of the plan, x east, y north. A stand has its own frame: the nose wheel at the origin, +Y where the
nose points."""

import collections, json, math, random, re

import numpy as np
import shapely
import shapely.affinity as A
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import linemerge, nearest_points, unary_union
from shapely.strtree import STRtree

BLOCK = 130.0
LIFT = 0.42  # height of the apron over the terrain, as in the airport layer of the tileset (taxiways .40, aprons .45)
F1 = 4.8  # upper floor of a terminal, where the bridges start
NEED = {
    'airliner': (35.8, 37.6, 5.07),
    'turboprop': (27.1, 27.2, 1.72),
    'bizjet': (16.6, 15.9, 2.35),
    'light_plane': (11.1, 8.3, 1.35),
}  # width, length, nose in front of its wheel
GAP = {'airliner': 4.5, 'turboprop': 3.5, 'bizjet': 3.0, 'light_plane': 2.0}
FAST = ('motorway', 'motorway_link', 'trunk', 'trunk_link', 'primary')
WIDTH = {
    'motorway': 11,
    'trunk': 10,
    'primary': 9,
    'secondary': 8,
    'tertiary': 7,
    'residential': 6.5,
    'unclassified': 6.5,
    'service': 5.5,
    'living_street': 5.5,
    'track': 3.5,
}
MODELS = ('hatch', 'sedan', 'suv', 'estate', 'hatch', 'suv', 'van')


def polys(g):
    return [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > 0.01]


def lines_of(g):
    return [
        l
        for q in getattr(g, 'geoms', [g])
        for l in ([q] if q.geom_type in ('LineString', 'LinearRing') else getattr(q, 'geoms', []))
        if l.geom_type in ('LineString', 'LinearRing') and l.length > 0.05
    ]


def rect(w0, w1, d0, d1):
    return box(min(w0, w1), min(d0, d1), max(w0, w1), max(d0, d1))


class Frame:
    """a place and a direction: local +Y looks along `a` (radians from east)"""

    def __init__(self, x, y, a):
        self.x, self.y, self.a = x, y, a
        self.c, self.s = math.cos(a - math.pi / 2), math.sin(a - math.pi / 2)

    def at(self, u, v):
        return self.x + u * self.c - v * self.s, self.y + u * self.s + v * self.c

    def geom(self, g):
        return A.affine_transform(g, [self.c, -self.s, self.s, self.c, self.x, self.y])

    @property
    def yaw(self):
        return self.a - math.pi / 2


class Taken:
    """what stands already: shapes in squares of 20 m, so that only the near ones are asked"""

    S = 20.0

    def __init__(self):
        self.all, self.cells = [], collections.defaultdict(list)

    def _keys(self, g, d=0.0):
        x0, y0, x1, y1 = g.bounds
        return [
            (i, j)
            for i in range(int((x0 - d) // self.S), int((x1 + d) // self.S) + 1)
            for j in range(int((y0 - d) // self.S), int((y1 + d) // self.S) + 1)
        ]

    def append(self, g):
        if g.is_empty:
            return
        self.all.append(g)
        [self.cells[k].append(g) for k in self._keys(g)]

    def extend(self, gs):
        [self.append(g) for g in gs]
        return self

    __iadd__ = extend

    def __iter__(self):
        return iter(self.all)

    def near(self, g, d):
        return (o for k in self._keys(g, d) for o in self.cells.get(k, ()))


class Ground:
    """heights: the terrain, levelled around buildings, raised under the pavements"""

    STEP = 2.5

    def __init__(self, dem, crop, area, apron, floors):
        """heights on a grid of STEP metres; the apron is made even, buildings stand on one height"""
        x0, y0, x1, y1 = area.buffer(12).bounds
        s = self.STEP
        self.x0, self.y0 = math.floor(x0), math.floor(y0)
        self.nx, self.ny = int((x1 - x0) / s) + 3, int((y1 - y0) / s) + 3
        X, Y = np.meshgrid(self.x0 + np.arange(self.nx) * s, self.y0 + np.arange(self.ny) * s)
        P = shapely.points(X.ravel(), Y.ravel())
        H = dem(X, Y)
        from scipy.ndimage import gaussian_filter

        def near(g, w):
            return np.clip(1 - shapely.distance(shapely.prepared.prep(g).context, P).reshape(X.shape) / w, 0, 1)

        def smooth(t):
            return t * t * (3 - 2 * t)

        inner = smooth(
            np.clip(shapely.distance(area.boundary, P).reshape(X.shape) / 14, 0, 1)
        ) * shapely.contains_properly(area, P).reshape(X.shape)
        H = H * (1 - inner) + gaussian_filter(H, 5) * inner
        self.z0 = float(np.median(H[shapely.contains_properly(area, P).reshape(X.shape)]))
        top, wsum = np.zeros_like(H), np.zeros_like(H)
        self.base = {}
        self.h = H
        for ref, g in floors:  # level around each building, less the farther away
            b = float(np.median([self.raw(x, y) for x, y in g.exterior.segmentize(4).coords]))
            self.base[ref] = b
            a0, b0, a1, b1 = g.buffer(12).bounds
            i = (
                slice(max(int((b0 - self.y0) / s), 0), int((b1 - self.y0) / s) + 2),
                slice(max(int((a0 - self.x0) / s), 0), int((a1 - self.x0) / s) + 2),
            )
            w = smooth(np.clip(1 - shapely.distance(g, P.reshape(X.shape)[i]) / 12.0, 0, 1))
            top[i] += w * w * b
            wsum[i] += w**2
        full = np.minimum(np.sqrt(wsum), 1)
        lev = np.divide(top, wsum, out=H.copy(), where=wsum > 1e-6)
        H = H * (1 - full * inner) + lev * full * inner
        self.h = H + LIFT * smooth(near(apron, 9.0)) - self.z0
        for ref, g in floors:
            self.base[ref] = round(float(np.max([self.raw(x, y) for x, y in g.exterior.segmentize(4).coords])), 3)

    def raw(self, x, y):
        i, j = (
            min(max((x - self.x0) / self.STEP, 0), self.nx - 1.001),
            min(max((y - self.y0) / self.STEP, 0), self.ny - 1.001),
        )
        a, b = int(i), int(j)
        u, v = i - a, j - b
        h = self.h
        return float(
            (h[b, a] * (1 - u) + h[b, a + 1] * u) * (1 - v) + (h[b + 1, a] * (1 - u) + h[b + 1, a + 1] * u) * v
        )

    def at(self, x, y):
        return self.raw(x, y)


def kind_of(b, area, apron_d, gate_d):
    """terminal, hangar, cargo...: the name decides before the type, then the place"""
    t, n = b['building'], (b['name'] or '').lower()

    def is_(p):
        return re.search(p, n) is not None

    if t == 'storage_tank' or t == 'silo':
        return 'tank'
    if (t in ('garages', 'parking', 'garage') and area > 500) or is_(r'\b(parking|aparcamiento|parkhaus|car park)\b'):
        return 'garage'
    if t in ('roof', 'carport', 'canopy'):
        return 'canopy'
    if t == 'fire_station' or is_(r'bombero|fire station|\bssei\b|extinci[oó]n'):
        return 'firestation'
    if t in ('control_tower',) or is_(r'torre de control|control tower|\btwr\b'):
        return 'tower'
    if is_(r'carga|cargo|mercanc|freight|correos|\bdhl\b|\bups\b|fedex|handling|catering'):
        return 'cargo'
    if (
        is_(r'terminal|dique|sat[eé]lite|pier\b|aerogare|a[eé]rogare')
        and area > 400
        and not is_(r'antigua|aviaci[oó]n general|general aviation')
    ):
        return 'terminal'
    if t in ('terminal', 'airport') and area > 400:
        return 'terminal'
    if is_(r'antigua terminal|aviaci[oó]n general|general aviation|\bfbo\b|pabell[oó]n|sala vip'):
        return 'oldterminal'
    if t in ('hangar', 'aircraft_hangar') or is_(r'hangar'):
        return 'hangar'
    if t == 'yes' and area > 2500 and gate_d < 40:
        return 'terminal'
    if t in ('industrial', 'warehouse', 'manufacture'):
        return 'cargo' if apron_d < 30 and area > 400 else 'shed'
    if t in ('office', 'commercial', 'public', 'civic', 'government', 'hotel', 'retail'):
        return 'office'
    if t in ('service', 'shed', 'hut', 'garage', 'transformer_tower', 'kiosk', 'guardhouse'):
        return 'shed'
    return 'office' if area > 170 else 'shed'


def height_of(b, k, p):
    """height of a building in metres: from the map, or usual for its kind and size"""
    _w, d = sides(p)
    if b.get('height') and float(b['height']) > 2.4:
        return max(
            float(b['height']), 13.0 if k == 'terminal' and p.area > 3000 else 0
        )  # (measured heights of halls are often those of their lowest roof)
    if b.get('levels'):
        return max(
            13.0 if k == 'terminal' and p.area > 3000 else 3.2,
            float(b['levels']) * (4.6 if k == 'terminal' else 3.6) + 0.6,
        )
    return {
        'terminal': 15.0 if p.area > 6000 else 11.0,
        'oldterminal': 9.6,
        'hangar': min(max(d * 0.30, 7.5), 22.0),
        'cargo': 9.4,
        'garage': 12.0 if p.area > 3000 else 9.0,
        'canopy': 5.0,
        'tank': min(max(math.sqrt(p.area) * 0.75, 4.5), 14.0),
        'tower': 36.0,
        'firestation': 7.0,
        'office': 11.0 if p.area > 900 else 7.4 if p.area > 300 else 4.0,
        'shed': 3.4 if p.area < 90 else 6.2,
    }[k]


def sides(p):
    """long and short side of the smallest rectangle around it"""
    c = list(p.minimum_rotated_rectangle.exterior.coords)
    a, b = math.dist(c[0], c[1]), math.dist(c[1], c[2])
    return max(a, b), min(a, b)


def axis_of(p):
    """direction of the long side, -90 to 90 degrees; from the walls themselves, so that a rounded corner does not turn it"""
    c = collections.Counter()
    r = list(p.exterior.coords)
    for a, b in zip(r, r[1:]):
        c[round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 90 / 1.5)] += math.dist(a, b)
    q = c.most_common(1)[0][0] * 1.5
    num = den = 0.0
    for a, b in zip(r, r[1:]):
        d = (math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) - q + 45) % 90 - 45
        if abs(d) < 3:
            l = math.dist(a, b)
            num += d * l
            den += l
    q = math.radians(q + (num / den if den else 0))

    def w(t):
        return (lambda b: b[2] - b[0])(A.rotate(p, -math.degrees(t), origin=(0, 0)).bounds)

    t = q if w(q) >= w(q + math.pi / 2) else q + math.pi / 2
    return (t + math.pi / 2) % math.pi - math.pi / 2


class Plan:
    def __init__(self, q, dem, seed=0):
        self.q = q
        self.rnd = random.Random(sum(ord(c) * 31 ** (i % 5) for i, c in enumerate(q['name'])) + seed)
        self.stands, self.things, self.houses, self.bridges = [], [], [], []
        ap = unary_union([self.poly_abs(p) for p in q['aprons']]).buffer(0)
        part = self.poly_abs(q['part']) if q.get('part') else None
        if part is not None:
            ap = unary_union(list(polys(ap.intersection(part.buffer(60)))))
        cx, cy = ap.envelope.centroid.coords[0]
        self.cx, self.cy = round(cx), round(cy)
        self.mark = {k: [] for k in ('yellow', 'white', 'red', 'black', 'blue')}
        self.letters = []
        P = self.poly
        self.part = P(q['part']) if q.get('part') else None
        apron = unary_union([P(p) for p in q['aprons']]).buffer(0)
        if self.part is not None:
            apron = apron.intersection(self.part)
        self.apron = self.fill(apron.buffer(0.6, join_style=2).buffer(-0.6, join_style=2), 500)
        self.lines = [dict(l, line=LineString(self.loc(l['pts']))) for l in q['lines'] if len(l['pts']) > 1]
        self.runway = (
            unary_union(
                [
                    l['line'].buffer((l.get('width') or 45) / 2 + 60, cap_style=2)
                    for l in self.lines
                    if l['kind'] in ('runway', 'stopway')
                ]
            )
            if self.lines
            else Polygon()
        )
        self.gates = [dict(p, p=Point(*self.loc([p['xy']])[0])) for p in q['points'] if p['kind'] == 'gate']
        self.classify()
        self.region()
        self.roads()
        self.ground(dem)
        self.sides_of_houses()
        self.taxi()
        self.taken = Taken()
        self.solid = unary_union([h['p'] for h in self.houses if h['kind'] != 'canopy'])
        self.contact()
        self.dead_ends()
        self.rows()
        self.serve()
        self.tower()
        self.edge_paint()
        self.parking()
        self.front()
        self.fence()
        self.masts()
        self.greens()
        self.stains()

    # ------------------------------------------------------------ helpers
    def loc(self, pts):
        return [(x - self.cx, y - self.cy) for x, y in pts]

    def poly_abs(self, p):
        return Polygon(p['exterior'], p['holes']).buffer(0)

    def poly(self, p):
        return Polygon(self.loc(p['exterior']), [self.loc(h) for h in p['holes']]).buffer(0)

    @staticmethod
    def fill(g, least=1e18):
        """without the holes smaller than that"""
        return unary_union([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > least]) for p in polys(g)])

    def free(self, g, gap=0.6):
        return not any(g.distance(t) < gap for t in self.taken.near(g, gap))

    def put(self, kit, x, y, yaw, foot=None, group='Street', gap=0.6, z=0.0, **k):
        """one thing on the ground, if its place is free. foot: (width, length) or a polygon"""
        if foot is not None:
            g = (
                foot
                if hasattr(foot, 'area')
                else Frame(x, y, yaw + math.pi / 2).geom(rect(-foot[0] / 2, foot[0] / 2, -foot[1] / 2, foot[1] / 2))
            )
            if not self.free(g, gap):
                return False
            self.taken.append(g)
        self.things.append(
            {
                'k': kit + ('|' + json.dumps(k) if k else ''),
                'x': round(x, 3),
                'y': round(y, 3),
                'yaw': round(yaw, 4),
                'z': z,
                'g': group,
            }
        )
        return True

    # ------------------------------------------------------------ buildings
    def classify(self):
        """which building is a terminal, hangar, cargo hall, tower..., from its type, its name and its size"""
        cand = []
        for b in self.q['buildings']:
            g = unary_union([self.poly(p) for p in b['polys']]) if b['polys'] else Polygon()
            for i, p in enumerate(sorted(polys(g), key=lambda p: -p.area)[:4]):
                if p.area < 7:
                    continue
                d = p.distance(self.apron)
                gd = min([p.distance(t['p']) for t in self.gates] or [999])
                cand.append(
                    {
                        'ref': b['ref'] + (f'_{i}' if i else ''),
                        'osm': b['osm_ids'],
                        'b': b,
                        'p': p,
                        'kind': kind_of(b, p.area, d, gd),
                        'd': d,
                        'gd': gd,
                    }
                )
        field = unary_union([self.poly(p) for p in self.q['field']]) if self.q['field'] else self.apron.buffer(300)
        terms = [c for c in cand if c['kind'] == 'terminal' and c['d'] < 60]
        if not terms:  # the largest house between an apron and the street
            big = sorted(
                (c for c in cand if c['d'] < 30 and c['p'].area > 500 and c['kind'] in ('office', 'oldterminal')),
                key=lambda c: -c['p'].area,
            )
            for c in big[:1]:
                c['kind'] = 'terminal'
                terms = [c]
        self.terminals = unary_union([c['p'] for c in terms])
        near = self.terminals.buffer(270) if terms else Polygon()
        self.drop = []
        keep = []
        for c in cand:
            p, k = c['p'], c['kind']
            if self.part is not None and not self.part.buffer(60).intersects(p):
                continue
            if self.runway.intersects(p):
                continue
            if (
                k not in ('terminal', 'canopy', 'tower')
                and terms
                and p.area < 700
                and (c['gd'] < 30 or p.distance(self.terminals) < 6)
                and p.intersection(self.apron.buffer(-1)).area > 0.3 * p.area
            ):
                self.drop.append(c)
                continue  # the fixed parts of the passenger bridges
            inside = field.contains(p.centroid) or c['d'] < 20
            if (inside and (c['d'] < 60 or (p.distance(self.terminals) < 90 and k != 'shed'))) or (
                p.intersects(near) and k in ('garage', 'canopy')
            ):
                keep.append(c)
        keep.sort(key=lambda c: -c['p'].area)
        done = Polygon()
        for c in keep:  # no ground belongs to two; what is almost inside another falls away
            p = c['p'].difference(done.buffer(0.02)) if c['p'].intersects(done) else c['p']
            ps = sorted(
                polys(p.buffer(-0.2, join_style=2).buffer(0.2, join_style=2).simplify(0.12)), key=lambda t: -t.area
            )
            if not ps or ps[0].area < 8 or ps[0].area < 0.4 * c['p'].area:
                self.drop.append(c)
                continue
            if (
                c['kind'] == 'terminal'
            ):  # without the narrow arms that lead to the passenger bridges: the bridges come new
                o = sorted(
                    polys(ps[0].buffer(-5.5, join_style=2).buffer(5.5, join_style=2).intersection(ps[0])),
                    key=lambda t: -t.area,
                )
                if o and o[0].area > 0.6 * ps[0].area:
                    ps = [o[0].simplify(0.2)]
            c['p'] = orient(self.fill(ps[0], 20) if ps[0].interiors else ps[0])
            done = unary_union([done, c['p']])
            c['h'] = height_of(c['b'], c['kind'], c['p'])
            c['axis'] = axis_of(c['p'])
            c['seed'] = sum(ord(x) * 31 ** (i % 6) for i, x in enumerate(c['ref'])) % 1000003
            self.houses.append(c)

    def region(self):
        """the ground that this airport brings along"""
        H = self.houses
        built = unary_union([h['p'] for h in H])
        for h in H:  # the apron reaches up to the walls that look at it
            if h['kind'] in ('canopy', 'tower', 'tank', 'shed') or h['d'] > 32:
                continue
            r = 24 if h['kind'] == 'terminal' else min(max(h['p'].distance(self.apron) * 0.8 + 4, 9), 22)
            near = h['p'].simplify(0.5)
            more = [
                g
                for g in polys(
                    unary_union([self.apron.intersection(h['p'].buffer(60)).simplify(0.3), near])
                    .buffer(r, quad_segs=3)
                    .buffer(-r, quad_segs=3)
                    .difference(unary_union([self.apron, built]))
                    .buffer(-0.3)
                    .buffer(0.4, join_style=2)
                )
                if g.distance(self.apron) < 0.1 and g.distance(h['p']) < 0.1
            ]
            self.apron = unary_union([self.apron] + more)
        self.apron = self.fill(self.apron.buffer(0.5, join_style=2).buffer(-0.5, join_style=2).simplify(0.08), 300)
        T = self.terminals = unary_union([h['p'] for h in H if h['kind'] == 'terminal'] or [Polygon()])
        near = T.buffer(270) if not T.is_empty else Polygon()
        P = self.poly
        self.lots = [
            p
            for a in self.q['areas']
            if 'amenity=parking' in a['tag']
            for s in a['polys']
            for p in polys(P(s))
            if p.intersects(near) or p.distance(self.apron) < 40
        ]
        roofs = (
            unary_union([h['p'] for h in H if h['kind'] == 'canopy' and 'carport' not in h]).buffer(9).buffer(-6)
        )  # car parks that are only mapped by their roofs
        self.lots = [p for p in polys(unary_union(self.lots + polys(roofs))) if p.area > 200]
        fast = unary_union(
            [
                LineString(self.loc(w['pts'])).buffer((w.get('width') or 10) / 2 + 5)
                for w in self.q['ways']
                if w['tags'].get('highway') in FAST and len(w['pts']) > 1
            ]
            or [Polygon()]
        )
        over = unary_union(
            [
                LineString(self.loc(w['pts'])).buffer(
                    max(float(w.get('width') or 7), 3.2 * float(str(w['tags'].get('lanes') or 1).split(';')[0])) / 2
                    + 1.5
                )
                for w in self.q['ways']
                if w['tags'].get('bridge')
                and not w['tags'].get('tunnel')
                and 'highway' in w['tags']
                and len(w['pts']) > 1
            ]
            or [Polygon()]
        )
        taxi = unary_union(
            [
                l['line'].buffer((l.get('width') or 23) / 2 + 4)
                for l in self.lines
                if l['kind'] in ('taxiway', 'taxilane')
            ]
            or [Polygon()]
        ).difference(self.apron)
        other = unary_union(
            [
                h.buffer(2)
                for h in (self.poly(s) for b in self.q['buildings'] for s in b['polys'])
                if not any(h.intersects(k['p']) for k in H)
            ]
            or [Polygon()]
        )
        extra = [h['p'].buffer(9, join_style=2) for h in H] + [T.buffer(38)] + [p.buffer(4) for p in self.lots]
        g = unary_union([self.apron] + extra).buffer(16).buffer(-16)
        g = unary_union([g, self.apron]).difference(unary_union([fast, over]))
        g = (
            g.difference(taxi.difference(self.apron))
            .difference(self.runway.difference(self.apron))
            .difference(other.difference(self.apron))
        )
        if self.part is not None:
            g = g.intersection(self.part.buffer(80))
        g = unary_union([self.fill(g.buffer(-4).buffer(4), 2500)] + [h['p'].buffer(3.5, join_style=2) for h in H])
        self.area = unary_union(
            [
                p
                for p in polys(g.simplify(0.25))
                if p.area > 900 and p.intersects(unary_union([h['p'] for h in H] + [self.apron]))
            ]
        ).buffer(0)
        self.houses = [h for h in H if self.area.buffer(1).contains(h['p'])]
        self.apron = self.apron.intersection(self.area).buffer(0)

    def ground(self, dem):
        self.G = Ground(
            lambda X, Y: dem(X + self.cx, Y + self.cy),
            None,
            self.area,
            self.apron,
            [(h['ref'], h['p']) for h in self.houses if h['kind'] != 'canopy'],
        )
        self.z = self.G.at

    def roads(self):
        """the roads of the land side with their widths, and those that lie on bridges"""
        self.ways = []
        for w in self.q['ways']:
            k = w['tags'].get('highway')
            if (
                w['id'][0] != 'r'
                or not k
                or k in FAST
                or len(w['pts']) < 2
                or k in ('pedestrian', 'footway', 'steps', 'path', 'track')
            ):
                continue
            l = LineString(self.loc(w['pts']))
            wd = min(float(w.get('width') or WIDTH.get(k, 6)), 14)
            if l.intersects(self.area):
                self.ways.append({'l': l, 'w': wd, 'k': k, 'one': w['tags'].get('oneway') == 'yes'})
        solid = unary_union([h['p'].buffer(1.2) for h in self.houses if h['kind'] not in ('canopy', 'garage')])
        air = self.apron.buffer(-1)
        self.road = (
            unary_union([w['l'].buffer(w['w'] / 2, cap_style=2, join_style=1) for w in self.ways] or [Polygon()])
            .buffer(1.5)
            .buffer(-1.5)
            .intersection(self.area)
            .difference(unary_union([solid, air]))
            .buffer(0)
        )

    def sides_of_houses(self):
        """what every wall looks at"""
        lots = unary_union(self.lots + [self.road.buffer(8)])
        tree = [h['p'] for h in self.houses]
        for h in self.houses:
            p = h['p'].simplify(0.35) if h['p'].simplify(0.35).is_valid and h['p'].area > 200 else h['p']
            h['p'] = p = orient(p)
            r = [tuple(c) for c in p.exterior.coords][:-1]
            s = []
            others = unary_union(
                [
                    q
                    for q in tree
                    if q is not h['p'] and q.distance(p) < 12 and not q.equals(p) and q.intersection(p).area < 1
                ]
                or [Polygon()]
            )
            for a, b in zip(r, r[1:] + r[:1]):
                L = math.dist(a, b) or 1
                n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)

                def at(d, t=0.5):
                    return Point(a[0] + (b[0] - a[0]) * t + n[0] * d, a[1] + (b[1] - a[1]) * t + n[1] * d)

                ts = [0.5] if L < 60 else [(i + 0.5) / int(L / 20) for i in range(int(L / 20))]
                apron = sum(self.apron.contains(at(6, t)) or self.apron.contains(at(12, t)) for t in ts) > (
                    0.3 if L >= 60 and h['kind'] == 'terminal' else 0.5
                ) * len(ts)
                strip = Polygon([a, b, (b[0] + n[0] * 5, b[1] + n[1] * 5), (a[0] + n[0] * 5, a[1] + n[1] * 5)]).buffer(
                    -0.05
                )
                wall = L > 0.5 and strip.intersection(others).area > 0.4 * strip.area
                s.append(
                    'plain'
                    if wall
                    else 'air'
                    if apron
                    else 'land'
                    if any(lots.distance(at(d)) < 6 for d in (6, 16, 28))
                    else 'plain'
                )
            h['ring'], h['sides'] = r, s
            if h['kind'] == 'hangar':  # its door: the wall that aircraft can reach
                lanes = unary_union(
                    [l['line'] for l in self.lines if l['kind'] in ('taxiway', 'taxilane')] or [Point(1e6, 1e6)]
                )

                def rank(i):
                    return (
                        lambda a, b: (
                            math.dist(a, b)
                            * (3 if s[i] == 'air' else 1.6 if s[i] == 'land' else 1)
                            / (1 + LineString([a, b]).distance(lanes) / 60)
                            * (0.1 if math.dist(a, b) < 9 else 1)
                        )
                    )(r[i], r[(i + 1) % len(r)])

                around = unary_union([t for t in tree if t is not h['p'] and t.distance(p) < 30] or [Polygon()])

                def shut(i):  # share of the ground before a wall that other buildings take
                    a, b = r[i], r[(i + 1) % len(r)]
                    L = math.dist(a, b) or 1
                    n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
                    f = Polygon(
                        [a, b, (b[0] + n[0] * 28, b[1] + n[1] * 28), (a[0] + n[0] * 28, a[1] + n[1] * 28)]
                    ).buffer(0)
                    return f.intersection(around).area / max(f.area, 1)

                i = max(range(len(r)), key=lambda i: rank(i) * (1 - min(shut(i) * 1.6, 0.98)))
                s[i] = 'door'
                h['door'] = i

    # ------------------------------------------------------------ stands
    def taxi(self):
        """centre lines on the aprons, and the room that a taxiing aircraft needs beside them"""
        self.lanes = [
            dict(l, c=c)
            for l in self.lines
            if l['kind'] in ('taxiway', 'taxilane')
            for c in lines_of(l['line'].intersection(self.apron.buffer(1)))
        ]
        self.net = unary_union([l['c'] for l in self.lanes]) if self.lanes else LineString([(1e6, 1e6), (1e6 + 1, 1e6)])
        self.need = lambda k: NEED[k][0] / 2 + GAP[k] + 1.5
        ends = collections.Counter()
        for l in self.lines:
            if l['kind'] in ('taxiway', 'taxilane', 'runway'):
                for p in l['line'].coords:
                    ends[round(p[0], 1), round(p[1], 1)] += 1
        self.ends = []
        for l in self.lines:
            if l['kind'] not in ('taxiway', 'taxilane', 'parking_position'):
                continue
            c = list(l['line'].coords)
            for p, _q in ((c[-1], c[-2]), (c[0], c[1])):
                if (
                    (l['kind'] == 'parking_position' or ends[round(p[0], 1), round(p[1], 1)] == 1)
                    and self.apron.contains(Point(p))
                    and Point(p).distance(self.apron.boundary) > 3
                ):
                    back = l['line'].interpolate(12) if p == c[0] else l['line'].interpolate(l['line'].length - 12)
                    self.ends.append((p, math.atan2(p[1] - back.y, p[0] - back.x), l))
                    if l['kind'] == 'parking_position':
                        break

    def envelope(self, k):
        w, l, n = NEED[k]
        g = GAP[k]
        return rect(-w / 2 - g / 2, w / 2 + g / 2, n - l - 2.0, n + 1.5)

    def stand(self, f, k, how, ref='', lane=None):
        """a place for an aircraft, if there is room; how: contact, remote, row"""
        e = f.geom(self.envelope(k))
        _w, _l, _n = NEED[k]
        if not self.apron.buffer(0.5).contains(e) or e.distance(self.solid) < 3.0:
            return None
        room = list(lines_of(self.net)) if lane is None else list(lines_of(self.net.difference(lane.buffer(2))))
        if any(
            t.distance(e) < (20 if k == 'airliner' or how == 'row' else 12 if k == 'turboprop' else 8) for t in room
        ):
            return None
        if how == 'row' and any(
            e.intersects(
                s['f'].geom(
                    rect(
                        -NEED[s['k']][0] / 2,
                        NEED[s['k']][0] / 2,
                        NEED[s['k']][2] - NEED[s['k']][1] - NEED[s['k']][0] - 6,
                        0,
                    )
                )
            )
            for s in self.stands
            if s['how'] == 'contact'
        ):
            return None  # their way out
        if any(e.distance(s['e']) < 0.2 for s in self.stands) or not self.free(e, 0.3):
            return None
        s = {'f': f, 'k': k, 'how': how, 'ref': ref, 'e': e, 'lane': lane, 'n': len(self.stands)}
        self.stands.append(s)
        return s

    def contact(self):
        """nose-in stands along the air side of the terminals, with bridges"""
        self.heads = []
        for h in self.houses:
            if h['kind'] not in ('terminal', 'oldterminal'):
                continue
            face = [(a, b) for a, b, s in zip(h['ring'], h['ring'][1:] + h['ring'][:1], h['sides']) if s == 'air']
            groups = []
            for a, b in face:  # walls that look the same way are one front
                t = math.atan2(b[1] - a[1], b[0] - a[0])
                g = next(
                    (
                        g
                        for g in groups
                        if abs((g['t'] - t + math.pi) % math.tau - math.pi) < 0.2
                        and abs(-math.sin(g['t']) * (a[0] - g['a'][0]) + math.cos(g['t']) * (a[1] - g['a'][1])) < 14
                    ),
                    None,
                )
                if g is None:
                    groups.append({'t': t, 'a': a, 'pts': [a, b], 'len': math.dist(a, b)})
                else:
                    g['pts'] += [a, b]
                    g['len'] += math.dist(a, b)
                    g['t'] = t if math.dist(a, b) > g['len'] / 2 else g['t']
            for g in sorted(groups, key=lambda g: -g['len']):
                if g['len'] < 24:
                    continue
                u = (math.cos(g['t']), math.sin(g['t']))
                n = (u[1], -u[0])
                s = [p[0] * u[0] + p[1] * u[1] for p in g['pts']]
                o = max(p[0] * n[0] + p[1] * n[1] for p in g['pts'])
                s0, s1 = min(s), max(s)
                near = [t for t in self.gates if t['p'].distance(h['p']) < 45]
                for k in ('airliner', 'turboprop', 'bizjet') if h['kind'] == 'terminal' else ('bizjet', 'light_plane'):
                    w = NEED[k][0] + GAP[k]
                    best = None
                    dist = 12.5 if k == 'airliner' else 11.0
                    for shift in np.linspace(0, w, 9)[:-1]:
                        got, before = [], len(self.stands)
                        x = s0 - w * 0.1 + shift - w / 2 + 1
                        while x < s1 + w * 0.15:
                            d = dist + NEED[k][2]
                            p = (u[0] * x + n[0] * (o + d), u[1] * x + n[1] * (o + d))
                            f = Frame(*p, math.atan2(-n[1], -n[0]))
                            t = self.stand(f, k, 'contact')
                            if t:
                                got.append(t)
                            x += w if t else 2.0
                        del self.stands[before:]
                        if best is None or len(got) > len(best):
                            best = got
                    if best:
                        for t in best:
                            t['n'] = len(self.stands)
                            x = t['f'].x, t['f'].y
                            gate = min(near, key=lambda q: q['p'].distance(Point(x)), default=None)
                            t.update(
                                house=h,
                                far=dist + NEED[k][2],
                                upper=h['kind'] == 'terminal' and h['h'] > 7.6 and k == 'airliner',
                                gate=(gate and gate['ref'] and gate['p'].distance(Point(x)) < 45 and gate['ref']) or '',
                            )
                            self.stands.append(t)
                        a = min(b['f'].x * u[0] + b['f'].y * u[1] for b in best) - w / 2
                        b = max(q['f'].x * u[0] + q['f'].y * u[1] for q in best) + w / 2

                        def at(x, d, u=u, n=n, o=o):
                            return (u[0] * x + n[0] * (o + d), u[1] * x + n[1] * (o + d))

                        self.heads.append(
                            {'at': at, 'a': a, 'b': b, 'road': (3.2, 9.6), 'u': u, 'n': n, 'k': k, 'stands': best}
                        )
                        break
        self.keep = [
            Polygon(
                [
                    h['at'](h['a'], h['road'][0]),
                    h['at'](h['b'], h['road'][0]),
                    h['at'](h['b'], h['road'][1]),
                    h['at'](h['a'], h['road'][1]),
                ]
            )
            for h in self.heads
        ]
        self.taken += self.keep  # the service road stays free

    def dead_ends(self):
        """a stand at the end of a taxiway that leads nowhere else"""
        for p, a, l in self.ends:
            for k in ('airliner', 'turboprop', 'bizjet', 'light_plane'):
                back = next(
                    (
                        d
                        for d in (0, 4, 8, 14)
                        if self.stand(
                            Frame(p[0] - math.cos(a) * d, p[1] - math.sin(a) * d, a),
                            k,
                            'remote',
                            l['ref'] if l['kind'] == 'parking_position' else '',
                            l['line'],
                        )
                    ),
                    None,
                )
                if back is not None:
                    break

    def rows(self):
        """small aircraft beside each other along the edges of the aprons, tail outwards; big ones where a wide empty apron has room"""
        big = 0
        rims = sorted(
            (p.exterior.simplify(2.0) for p in polys(self.apron.buffer(-3, join_style=2))), key=lambda r: -r.length
        )
        for ring in rims:
            left = int(min(max(Polygon(ring).area / 6500, 3), 14))
            c = list(orient(Polygon(ring)).exterior.coords)
            for a, b in sorted(zip(c, c[1:]), key=lambda s: -math.dist(*s)):
                L = math.dist(a, b)
                u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                n = (-u[1], u[0])
                if left < 2:
                    break
                if (
                    L < 26
                    or LineString([a, b]).distance(self.terminals if not self.terminals.is_empty else Point(1e6, 1e6))
                    < 30
                ):
                    continue
                doors = [
                    h
                    for h in self.houses
                    if h['kind'] in ('hangar', 'firestation', 'cargo') and h['p'].distance(LineString([a, b])) < 16
                ]
                order = (
                    ('airliner', 'turboprop', 'bizjet', 'light_plane')
                    if big < 6 and not doors
                    else ('bizjet', 'light_plane', 'turboprop')
                )
                for k in order:
                    w = NEED[k][0] + GAP[k] + 1
                    x = w / 2 + 2
                    m = 0
                    most = min(left, 4 if k in ('airliner', 'turboprop') else 6)
                    while x < L - w / 2 and m < most:
                        d = NEED[k][1] - NEED[k][2] + 4
                        q = (a[0] + u[0] * x + n[0] * d, a[1] + u[1] * x + n[1] * d)
                        front = Frame(*q, math.atan2(n[1], n[0])).geom(
                            rect(-w / 2, w / 2, 0, NEED[k][2] + 22 if k == 'airliner' else NEED[k][2] + 12)
                        )
                        clear = (
                            not any(front.intersects(s['e']) for s in self.stands)
                            and front.difference(self.apron).area < 12
                            and not any(
                                LineString(
                                    [h['ring'][h['door']], h['ring'][(h['door'] + 1) % len(h['ring'])]]
                                ).distance(Point(q))
                                < 34
                                for h in self.houses
                                if 'door' in h
                            )
                        )
                        t = self.stand(Frame(*q, math.atan2(n[1], n[0])), k, 'row') if clear else None
                        if t:
                            m += 1
                            x += w
                            big += k in ('airliner', 'turboprop')
                        else:
                            x += 3.0
                    left -= m
                    if m >= (2 if k != 'light_plane' else 3):
                        break

    def serve(self):
        """paint of the stands, bridges, aircraft, and what works around them"""
        rnd = self.rnd
        self.envelopes = [s['e'].buffer(-0.4) for s in self.stands]
        self.taken += self.envelopes
        share = float(self.q.get('aircraft', 0.5))
        count = collections.Counter()
        order = sorted(self.stands, key=lambda s: ('contact', 'remote', 'row').index(s['how']))
        for s in order:
            s['used'] = False
        for how in ('contact', 'remote', 'row'):  # the same share everywhere, not by luck
            g = [s for s in order if s['how'] == how]
            n = round(len(g) * min(max(share, 0), 1))
            [s.update(used=True) for s in rnd.sample(g, n)]
        for _i, s in enumerate(order):
            count[s['how']] += 1
            k, f = s['k'], s['f']
            W, L, N = NEED[k]
            s['no'] = str(
                (s.get('gate') or '').split('-')[0].split(';')[0]
                or s['ref']
                or {'contact': 0, 'remote': 40, 'row': 70}[s['how']] + count[s['how']]
            )[:4]

            def M(c, g):
                return self.mark[c].append(f.geom(g).intersection(self.apron))

            y0, y1 = N - L - 2, N + 1.2
            e = W / 2 + GAP[k] / 2 - 0.25
            if k != 'light_plane' or s['how'] != 'row':
                M('yellow', rect(-0.075, 0.075, y0 - 3, 0))
                M('yellow', rect(-0.9, 0.9, -0.15, 0.15))
                M(
                    'red',
                    unary_union(
                        [rect(-e, -e + 0.12, y0 + 0.4, y1), rect(e - 0.12, e, y0 + 0.4, y1), rect(-e, e, y1 - 0.12, y1)]
                    ),
                )
                if k == 'airliner':
                    [M('yellow', rect(-0.6, 0.6, -d - 0.1, -d + 0.1)) for d in (1.4, 2.8)]
            else:
                M('yellow', rect(-0.06, 0.06, y0, 0.3))
                M('yellow', rect(-1.0, 1.0, -0.08, 0.08))
                [M('white', rect(x - 0.05, x + 0.05, y0 + 0.5, N + 0.5)) for x in (-e, e)]
            if s['lane'] is not None or s['how'] == 'contact':
                self.lead_in(s, y0)
            self.letters.append(
                {
                    's': s['no'],
                    'size': 2.6 if k == 'airliner' else 1.5 if k != 'light_plane' else 0.9,
                    'x': f.at(0, y0 - 5.5 if k != 'light_plane' else y0 + 1)[0],
                    'y': f.at(0, y0 - 5.5 if k != 'light_plane' else y0 + 1)[1],
                    'yaw': f.yaw,
                    'c': 'yellow',
                }
            )
            far = s.get('far')
            if s.get('upper'):
                self.bridge(s)
            if s['how'] == 'contact':
                bx = f.at(-W / 2 + 1.0, far - 3.0)
                self.put('stand_board', *bx, f.yaw + math.pi, (1.9, 0.5), s=s['no'], h=5.6)
            if s['used']:
                self.park(s)
            elif s['how'] == 'contact':
                self.idle(s)

    def lead_in(self, s, y0):
        """the line from the centre line of the lane to the stand, in a bow"""
        f, _N = s['f'], NEED[s['k']]
        if s['lane'] is not None and s['how'] == 'remote':
            return
        start = f.at(0, y0 - 3)
        ray = LineString([f.at(0, y0 - 3), f.at(0, y0 - 130)])
        hit = ray.intersection(self.net)
        if hit.is_empty:
            return
        hit = min(
            (Point(c) for g in getattr(hit, 'geoms', [hit]) for c in g.coords), key=lambda p: p.distance(Point(start))
        )
        d = hit.distance(Point(start))
        lane = min((l for l in lines_of(self.net)), key=lambda l: l.distance(hit))
        m = lane.project(hit)
        r = min(28, max(d - 2, 4))
        P = [start, f.at(0, y0 - 3 - (d - r))]
        for sign in (1, -1):
            e = lane.interpolate(min(max(m + sign * r, 0), lane.length))
            a, b, c = P[1], (hit.x, hit.y), (e.x, e.y)
            bow = [
                (
                    (1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * c[0],
                    (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * c[1],
                )
                for t in np.linspace(0, 1, 13)
            ]
            l = LineString([P[0]] + bow)
            if not any(l.intersects(o['e'].buffer(1)) for o in self.stands if o is not s):
                self.mark['yellow'].append(l.buffer(0.075, cap_style=2).intersection(self.apron))
                return

    def bridge(self, s):
        """column between the building and the wing, tunnel to the front door on the left side"""
        f = s['f']
        far = s['far']
        col = (-13.0, 14.2 if far > 17 else far - 3.2)
        p = f.at(*col)
        ray = LineString([p, f.at(col[0], far + 16)])
        hit = ray.intersection(s['house']['p'])
        if hit.is_empty:
            return
        d = Point(p).distance(hit)
        base = self.G.base[s['house']['ref']]
        used = s['used']
        tip = (-4.75, 0.30) if used else (-9.6, 2.6)
        v = (tip[0] - col[0], tip[1] - col[1])
        L = math.hypot(*v)
        t = math.atan2(v[1], v[0])
        z = self.z(*p)
        zt = self.z(*f.at(*tip))
        foot = f.geom(unary_union([LineString([col, tip]).buffer(1.9), Point(tip).buffer(2.6), Point(col).buffer(1.2)]))
        wheels = f.geom(Point(col[0] + v[0] * 0.8, col[1] + v[1] * 0.8).buffer(3.4))
        self.mark['red'].append(wheels.difference(wheels.buffer(-0.15)))
        s['cab'] = foot
        self.taken.append(foot)
        self.bridges.append(
            {
                'ref': f'bridge_{s["n"]}',
                'x': p[0],
                'y': p[1],
                'z': z,
                'yaw': f.yaw + t - math.pi / 2,
                'k': {
                    'L': round(L, 2),
                    'z0': round(base + F1 - z, 3),
                    'z1': round(3.42 + zt - z, 3),
                    'cab': round(math.degrees(-t), 1),
                    'walk': [round(d + 0.15, 2), round(math.degrees(math.pi / 2 - t), 2)],
                    's': s['no'],
                    'c': s['house']['seed'] % 4,
                },
            }
        )

    def spot(self, s, kit, u, v, turn=0.0, gap=0.5, /, **k):
        """something beside the aircraft of stand s, in its frame, if nothing is there"""
        from_ = {
            'pushback': (2.7, 6.0),
            'bag_tug': (1.4, 2.9),
            'bag_train': (1.6, 14.4),
            'uld_train': (2.6, 13.0),
            'belt_loader': (2.1, 8.2),
            'gpu': (1.7, 4.2),
            'stair_truck': (2.5, 8.6),
            'catering': (2.6, 8.6),
            'fuel_truck': (2.9, 10.6),
            'hydrant': (2.5, 6.4),
            'service_truck': (2.4, 6.0),
            'high_loader': (3.4, 8.8),
            'air_start': (2.0, 4.6),
            'cone': (0.4, 0.4),
            'chock': (0.8, 1.4),
            'extinguisher': (0.7, 0.9),
            'person': (0.6, 0.6),
            'follow_me': (2.1, 4.7),
        }
        w, l = from_[kit]
        if kit == 'bag_train':
            l = 3.6 * k.get('n', 4)
        g = rect(-w / 2, w / 2, -l / 2, l / 2)
        g = A.translate(A.rotate(g, turn, origin=(0, 0)), u, v)
        G = s['f'].geom(g)
        if (
            any(g.distance(o) < gap for o in s['busy'])
            or not self.apron.buffer(-0.5).contains(G)
            or any(G.distance(o['e']) < 0.2 for o in self.stands if o is not s)
            or any(G.distance(t) < 0.3 for t in self.keep)
            or ('cab' in s and G.distance(s['cab']) < 0.6)
        ):
            return False
        s['busy'].append(g)
        x, y = s['f'].at(u, v)
        self.things.append(
            {
                'k': kit + ('|' + json.dumps(k) if k else ''),
                'x': round(x, 3),
                'y': round(y, 3),
                'yaw': round(s['f'].yaw + math.radians(turn), 4),
                'z': 0.0,
                'g': 'Street',
            }
        )
        return True

    def park(self, s):
        """an aircraft and the machines at work around it"""
        rnd, k = self.rnd, s['k']
        W, L, N = NEED[k]
        body = {'airliner': 2.1, 'turboprop': 1.6, 'bizjet': 1.1, 'light_plane': 0.8}[k]
        tail = N - L
        sill = s.get('upper')
        c = rnd.randrange({'airliner': 4, 'turboprop': 2, 'bizjet': 2, 'light_plane': 4}[k])
        x, y = s['f'].at(0, 0)
        self.bridges.append(
            {'ref': f'aircraft_{s["n"]}', 'kit': k, 'x': x, 'y': y, 'z': None, 'yaw': s['f'].yaw, 'k': {'c': c}}
        )
        mid = N - L * 0.46
        wing = {
            'airliner': rect(-W / 2, W / 2, mid - 8.5, mid + 1.5),
            'turboprop': rect(-6.5, 6.5, mid - 4, mid + 6),
            'bizjet': rect(-W / 2, W / 2, mid - 5, mid + 1),
            'light_plane': rect(-W / 2, W / 2, -2.5, 1.5),
        }[k]
        s['busy'] = [
            rect(-body, body, tail, N + 0.3),
            rect(-7.0, 7.0, tail, tail + 6.5) if k == 'airliner' else rect(-4, 4, tail, tail + 4),
            wing if k != 'airliner' else unary_union([wing, rect(-7.6, 7.6, mid - 4, mid + 4.5)]),
        ]

        def P(*a, **q):
            return self.spot(s, *a, **q)

        if k == 'airliner':
            if sill:
                P('pushback', 0, N + 4.4, 180, c=rnd.randrange(3))
            if not sill:
                P('stair_truck', -body - 4.4, 0.26, -90, 0.05, h=3.42, c=rnd.randrange(2))
            if rnd.random() < 0.55 or not sill:
                P('stair_truck', -body - 4.4, N - 0.845 * 37.57, -90, 0.05, h=3.42, c=rnd.randrange(2))
            P('belt_loader', body + 4.05, N - 0.25 * 37.57, 90, 0.02, h=2.35, c=rnd.randrange(3))
            P(
                'high_loader', body + 4.6, N - 0.66 * 37.57, 90, 0.05, h=2.35, c=rnd.randrange(2)
            ) if rnd.random() < 0.5 else P(
                'belt_loader', body + 4.05, N - 0.66 * 37.57, 90, 0.02, h=2.35, c=rnd.randrange(3)
            )
            P('catering', body + 4.45, 0.26, 90, 0.05, h=3.42, c=rnd.randrange(3)) if rnd.random() < 0.5 else None
            y = N - 0.25 * 37.57
            P('bag_train', 13.2, y - 4.4, 0, n=3, c=rnd.randrange(3), load=rnd.randrange(1, 4)) or P(
                'bag_train', 15.0, y - 1.0, 0, n=2, c=rnd.randrange(3), load=2
            )
            P('bag_tug', 13.2, y + 3.2, 0, c=rnd.randrange(4))
            P('uld_train', 12.4, tail + 5, 0, n=2, c=rnd.randrange(3))
            P('gpu', 3.6, N + 1.6 - 3, 0, c=rnd.randrange(3))
            P('hydrant', 11.6, mid - 13.5, 90, c=rnd.randrange(2)) or P(
                'fuel_truck', 11.8, mid - 13.5, 90, c=rnd.randrange(2)
            )
            P('service_truck', -8.5, tail + 1.5, -60, c=rnd.randrange(2))
            P('air_start', -3.8, N - 4.8, 0, c=0) if not sill else None
            for u, v in (
                (-W / 2 - 0.6, mid - 4.5),
                (W / 2 + 0.6, mid - 4.5),
                (-7.2, mid + 6),
                (7.2, mid + 6),
                (0, tail - 0.8),
                (1.6, N + 0.9),
            ):
                P('cone', u, v, 0, 0.1)
            P('extinguisher', -3.0, N + 0.6, 0, 0.2)
        elif k == 'turboprop':
            P('gpu', 4.4, N - 1, 0, c=rnd.randrange(3))
            P('bag_train', -8, N + 1 - 8, 0, n=2, c=rnd.randrange(3), load=2)
            P('bag_tug', -8, N - 1.8, 0, c=rnd.randrange(4))
            P('fuel_truck', 9, tail + 3, 90, c=1)
            for u, v in ((-W / 2 - 0.5, mid), (W / 2 + 0.5, mid), (0, tail - 0.7), (0, N + 0.9)):
                P('cone', u, v, 0, 0.1)
        elif k == 'bizjet':
            for u, v in ((-W / 2 - 0.5, mid - 3), (W / 2 + 0.5, mid - 3), (0, N + 0.8)):
                P('cone', u, v, 0, 0.1)
            if rnd.random() < 0.4:
                P('gpu', 4.0, 1.0, 0, c=1)
        if k != 'light_plane':
            for _ in range(rnd.randrange(1, 4)):
                P(
                    'person',
                    rnd.uniform(-9, 9),
                    rnd.uniform(-10, N + 1),
                    rnd.uniform(0, 360),
                    v=rnd.choice(('man_talk', 'man_walk', 'woman_walk', 'man_jacket')),
                    c=rnd.randrange(8),
                )

    def idle(self, s):
        """equipment that waits on an empty stand, behind its red line, out of the way of the aircraft to come"""
        s['busy'] = (
            [self.envelope(s['k'])]
            if s['k'] != 'airliner'
            else [rect(-W, W, -40, 6.6) for W in (NEED['airliner'][0] / 2 - 5,)]
        )
        N, r = NEED[s['k']][2], self.rnd
        if s['k'] != 'airliner':
            return
        for kit, u, v, t, k in (
            ('bag_train', 4.5, N + 3.0, 90, dict(n=3, load=0)),
            ('bag_tug', 13.0, N + 3.0, 90, {}),
            ('gpu', -6.8 if 'cab' not in s else 15.6, N + 3.0, 90, {}),
            ('cone', -2.4, N + 3.2, 0, {}),
            ('cone', -3.2, N + 3.2, 0, {}),
        ):
            self.spot(s, kit, u, v, t, **k, **({'c': r.randrange(3)} if kit != 'cone' else {}))

    # ------------------------------------------------------------ the rest of the air side
    def tower(self):
        """a control tower where the map has none"""
        if any(h['kind'] == 'tower' for h in self.houses) or (
            self.part is not None and not self.q.get('tower') and self.terminals.is_empty
        ):
            return
        ref = self.terminals if not self.terminals.is_empty else self.apron
        block = unary_union(
            [self.solid.buffer(9), self.road.buffer(7), self.apron.buffer(5)] + [l.buffer(5) for l in self.lots]
        )
        spot = polys(self.area.buffer(-9).difference(block))
        if not spot:
            return
        p = min((q.representative_point() for q in spot if q.area > 20), key=lambda p: p.distance(ref), default=None)
        if p is None:
            return
        c = min(spot, key=lambda q: q.distance(p))
        p = (
            c.representative_point()
            if c.area < 60
            else c.buffer(-3).representative_point()
            if not c.buffer(-3).is_empty
            else c.representative_point()
        )
        g = p.buffer(6.4)
        self.taken.append(g)
        self.bridges.append(
            {
                'ref': 'control_tower',
                'kit': 'control_tower',
                'x': p.x,
                'y': p.y,
                'z': None,
                'yaw': math.atan2(p.y - ref.centroid.y, p.x - ref.centroid.x),
                'k': {'h': 36.0},
            }
        )
        self.towerfoot = p.buffer(4.2)

    def edge_paint(self):
        """centre lines, service roads, the double line at the edge"""
        Y, W, K = self.mark['yellow'], self.mark['white'], self.mark['black']
        E = unary_union([s['e'] for s in self.stands]).buffer(0.3) if self.stands else Polygon()
        if self.lanes:
            c = self.net.difference(unary_union([s['e'] for s in self.stands if s['how'] != 'remote'] or [Polygon()]))
            K.append(c.buffer(0.22, cap_style=2).intersection(self.apron))
            Y.append(c.buffer(0.075, cap_style=2).intersection(self.apron))
        out = self.apron.difference(self.solid.buffer(3))
        r = out.buffer(-1.0, join_style=2)
        cross = unary_union([self.net.buffer(13), self.solid.buffer(14)])
        b = unary_union([p.exterior for p in polys(r)]).difference(cross).difference(E)
        for o in (0, 0.30):
            Y.append(
                unary_union([p.exterior for p in polys(out.buffer(-1.0 - o, join_style=2))])
                .difference(cross)
                .difference(E)
                .buffer(0.075, cap_style=2)
            )
        for h in self.heads:
            at, (d0, d1) = h['at'], h['road']
            a, b = h['a'] - 3, h['b'] + 3

            def line(x0, x1, d, w):
                return Polygon(
                    [at(x0, d - w / 2), at(x1, d - w / 2), at(x1, d + w / 2), at(x0, d + w / 2)]
                ).intersection(self.apron)

            W += [line(a, b, d0, 0.12), line(a, b, d1, 0.12)]
            W += [line(x, x + 2, (d0 + d1) / 2, 0.10) for x in np.arange(a, b - 2, 5.0)]
            for s in h['stands']:  # where passengers of stands without bridge cross
                if s.get('upper'):
                    continue
                x = s['f'].x * h['u'][0] + s['f'].y * h['u'][1] - 6
                W += [line(x + i * 0.9, x + i * 0.9 + 0.45, (d0 + d1) / 2, d1 - d0 - 0.5) for i in range(4)]
        for h in self.houses:  # keep-clear boxes before the doors of the fire station and the hangars
            if h['kind'] in ('hangar',) and 'door' in h:
                a, b = h['ring'][h['door']], h['ring'][(h['door'] + 1) % len(h['ring'])]
                L = math.dist(a, b)
                n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
                g = Polygon(
                    [
                        (a[0] + n[0] * 3, a[1] + n[1] * 3),
                        (b[0] + n[0] * 3, b[1] + n[1] * 3),
                        (b[0] + n[0] * 3.4, b[1] + n[1] * 3.4),
                        (a[0] + n[0] * 3.4, a[1] + n[1] * 3.4),
                    ]
                )
                self.mark['red'].append(g.intersection(self.apron))
                m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                near = nearest_points(self.net, Point(m[0] + n[0] * 30, m[1] + n[1] * 30))[0]
                if near.distance(Point(m)) < 90:
                    l = LineString(
                        [(m[0] - n[0] * 2, m[1] - n[1] * 2), (m[0] + n[0] * 12, m[1] + n[1] * 12), (near.x, near.y)]
                    )
                    self.mark['yellow'].append(
                        l.buffer(0.075, cap_style=2, join_style=1).intersection(self.apron).difference(E)
                    ) if not l.intersects(E) else None
        for h in self.houses:  # fire engines before their doors, cargo in front of the sheds
            r = self.rnd
            ring = h['ring']
            if h['kind'] not in ('firestation', 'cargo', 'hangar'):
                continue
            i = max(
                range(len(ring)),
                key=lambda i: (h['sides'][i] in ('air', 'door'), math.dist(ring[i], ring[(i + 1) % len(ring)])),
            )
            a, b = ring[i], ring[(i + 1) % len(ring)]
            L = math.dist(a, b)
            n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
            yaw = math.atan2(n[1], n[0]) - math.pi / 2
            x = 3.5

            def free(g):
                return (
                    self.area.contains(g)
                    and g.distance(self.road) > 0.5
                    and g.distance(self.net) > 9
                    and g.distance(self.solid) > 0.4
                )

            while x < L - 3:
                kit, foot, d, k = (
                    ('fire_engine', (3.3, 11.8), 8.2, {'c': r.randrange(2)})
                    if h['kind'] == 'firestation'
                    else r.choice(
                        [
                            ('uld_train', (2.6, 13.2), 9.5, {'n': 3, 'c': r.randrange(3)}),
                            ('container', (6.1, 2.5), 5, {'c': r.randrange(7)}),
                            ('forklift', (1.3, 3.4), 6, {}),
                            ('high_loader', (3.5, 8.9), 8, {'c': r.randrange(2)}),
                            ('pallets', (2.6, 2.6), 4, {}),
                        ]
                    )
                    if h['kind'] == 'cargo'
                    else (None, (1, 1), 1, {})
                )
                if kit and r.random() < (0.6 if h['kind'] == 'firestation' else 0.3):
                    p = (a[0] + (b[0] - a[0]) * x / L + n[0] * d, a[1] + (b[1] - a[1]) * x / L + n[1] * d)
                    g = Frame(*p, yaw + math.pi / 2).geom(rect(-foot[0] / 2, foot[0] / 2, -foot[1] / 2, foot[1] / 2))
                    if free(g):
                        self.put(kit, *p, yaw, foot, **k)
                x += foot[0] / 2 + 3.2
        self.depots()

    def depots(self):
        """rows of machines that wait, where the apron has room"""
        r = self.rnd
        busy = unary_union(
            [s['e'].buffer(5) for s in self.stands]
            + [self.net.buffer(21), self.solid.buffer(16)]
            + [k.buffer(2) for k in self.keep]
        )
        n = 0
        for p in sorted(polys(self.apron.buffer(-3).difference(busy)), key=lambda p: -p.area):
            a = axis_of(p)
            q = A.rotate(p, -math.degrees(a), origin=(0, 0))
            x0, y0, x1, y1 = q.bounds
            f = Frame(0, 0, a + math.pi / 2)
            for W, D in ((42, 17), (24, 16)):
                hit = next(
                    (
                        (x, y)
                        for y in np.arange(y0, y1 - D, 4)
                        for x in np.arange(x0, x1 - W, 4)
                        if q.contains(box(x, y, x + W, y + D))
                    ),
                    None,
                )
                if hit is None:
                    continue
                x, y = hit
                g = f.geom(box(x, y, x + W, y + D))
                self.mark['white'].append(g.difference(g.buffer(-0.12, join_style=2)))
                u = x + 2.4
                n += 1
                while u < x + W - 2:
                    kit, w, l, k = r.choice(
                        [
                            ('bag_train', 1.8, 14.4, {'n': 4, 'c': r.randrange(3), 'load': 0}),
                            ('bag_tug', 1.6, 2.9, {'c': r.randrange(4)}),
                            ('belt_loader', 2.2, 8.2, {'c': r.randrange(3), 'h': 1.4}),
                            ('stair_truck', 2.7, 8.6, {'c': r.randrange(2)}),
                            ('pushback', 2.9, 6, {'c': r.randrange(3)}),
                            ('gpu', 1.8, 4.2, {'c': r.randrange(3)}),
                            ('apron_bus', 3.6, 13.9, {'c': r.randrange(3)}),
                            ('fuel_truck', 3.0, 10.6, {'c': r.randrange(2)}),
                            ('uld_train', 2.7, 13, {'n': 3, 'c': r.randrange(4)}),
                            ('catering', 2.8, 8.6, {'c': r.randrange(3), 'h': 1.3}),
                            ('high_loader', 3.5, 8.8, {'c': r.randrange(2), 'h': 1.3}),
                            ('follow_me', 2.2, 4.7, {}),
                        ]
                    )
                    if u + w > x + W - 1:
                        break
                    X, Y = f.at(u + w / 2, y + 1.2 + l / 2)
                    self.put(kit, X, Y, f.yaw, (w, l), **k)
                    u += w + 0.9
                break
            if n > 5:
                break

    # ------------------------------------------------------------ land side
    def parking(self):
        """bays, aisles, cars, roofs with solar cells"""
        r = self.rnd
        W = self.mark['white']
        self.bays = []
        carports = [
            h
            for h in self.houses
            if h['kind'] == 'canopy' and any(h['p'].distance(l) < 3 for l in self.lots) and 3.5 < sides(h['p'])[1] < 22
        ]
        gone = unary_union([h['p'] for h in carports] or [Polygon()])
        self.houses = [h for h in self.houses if not any(h is c for c in carports)]
        hs = unary_union([h['p'].buffer(1.5) for h in self.houses if h['kind'] != 'canopy'] or [Polygon()])
        self.covered = list(carports)
        for h in carports:
            p, a = h['p'], h['axis']
            q = A.rotate(p, -math.degrees(a), origin=(0, 0))
            x0, y0, x1, y1 = q.bounds
            w, d = x1 - x0, y1 - y0
            f = Frame(0, 0, a + math.pi / 2)
            two = d > 8
            dd = d / 2 if two else d
            part = max(1, round(w / 25))
            n = max(1, int(w / part / 2.5))
            for i in range(part):
                for j in (0, 1) if two else (0,):
                    X, Y = f.at(x0 + w * (i + 0.5) / part, (y0 + y1) / 2)
                    cars = [[c, r.choice(MODELS[:-1]), r.randrange(10)] for c in range(n) if r.random() < 0.6]
                    self.things.append(
                        {
                            'k': 'carport|'
                            + json.dumps({'n': n, 'solar': 1, 'cars': cars, 'd': round(min(dd, 7), 2), 'p': 2.5}),
                            'x': round(X, 3),
                            'y': round(Y, 3),
                            'yaw': round(f.yaw + (0 if j else math.pi), 4),
                            'z': 0.0,
                            'g': 'Street',
                        }
                    )
                    for c in range(n + 1):
                        u = x0 + w * (i + 0.5) / part + (c - n / 2) * 2.5
                        v = (y0 + y1) / 2
                        W.append(
                            f.geom(rect(u - 0.05, u + 0.05, v + (0.3 if j else -5.2), v + (5.2 if j else -0.3)))
                            .intersection(self.area)
                            .difference(self.road)
                        )
            self.taken.append(p.buffer(0.4))
            self.bays.append(p.buffer(1.5))
        for h in self.houses:  # columns of the other roofs, before the cars
            if h['kind'] != 'canopy':
                continue
            q = A.rotate(h['p'], -math.degrees(h['axis']), origin=(0, 0))
            f = Frame(0, 0, h['axis'] + math.pi / 2)
            x0, y0, x1, y1 = q.bounds
            inn = q.buffer(-0.8)
            h['cols'] = []
            h['lot'] = any(h['p'].intersects(l) for l in self.lots)
            nx, ny = max(1, round((x1 - x0) / 7.5)), max(1, round((y1 - y0) / 7.5))
            for u in range(nx):
                for v in range(ny):
                    c = Point(x0 + (u + 0.5) * (x1 - x0) / nx, y0 + (v + 0.5) * (y1 - y0) / ny)
                    g = Point(f.at(c.x, c.y)).buffer(0.2)
                    if inn.contains(c) and g.distance(self.road) > 0.6 and g.distance(self.solid) > 0.3:
                        h['cols'].append([round(k, 3) for k in f.at(c.x, c.y)])
                        self.taken.append(g)
        for lot in self.lots:
            lot = (
                lot.intersection(self.area)
                .difference(unary_union([gone.buffer(6.0), hs, self.road.buffer(0.5), self.apron.buffer(3)]))
                .buffer(-1.0)
            )
            a = axis_of(lot.convex_hull) if not lot.is_empty and polys(lot) else 0
            for p in polys(lot):
                if p.area < 90:
                    continue
                a = axis_of(p)
                q = A.rotate(p, -math.degrees(a), origin=(0, 0))
                x0, y0, x1, y1 = q.bounds
                f = Frame(0, 0, a + math.pi / 2)
                y = y0 + 0.2
                i = 0
                while y < y1 - 4.8:
                    n = int((x1 - x0) / 2.5)
                    run = []
                    for c in range(n + 1):
                        ok = c < n and q.contains(box(x0 + c * 2.5 + 0.05, y, x0 + c * 2.5 + 2.45, y + 5.0))
                        run.append(ok)
                    for c in range(n + 1):
                        if run[c] or (c and run[c - 1]):
                            u = x0 + c * 2.5
                            W.append(f.geom(rect(u - 0.05, u + 0.05, y, y + 5)).intersection(self.area))
                        if c < n and run[c] and r.random() < 0.56:
                            X, Y = f.at(x0 + c * 2.5 + 1.25 + r.uniform(-0.1, 0.1), y + 2.5 + r.uniform(-0.12, 0.12))
                            self.put(
                                'car',
                                X,
                                Y,
                                f.yaw + (0 if (i % 2) ^ (r.random() < 0.25) else math.pi),
                                (1.95, 4.7),
                                'Street',
                                0.25,
                                st=r.choice(MODELS),
                                c=r.randrange(10),
                            )
                    y += 11.2 if i % 2 == 0 else 5.05
                    i += 1
                step = 26
                pts = [f.at(u, v) for u in np.arange(x0 + 8, x1, step) for v in np.arange(y0 + 5.2, y1, 32.45)]
                [
                    self.put('street_light', *p, f.yaw, (0.5, 0.5), 'Street', 0.1, h=9, arm=1.5)
                    for p in pts
                    if lot.contains(Point(p))
                ]
        self.asphalt = unary_union(self.lots).intersection(self.area) if self.lots else Polygon()

    def front(self):
        """pavement, roof over the doors, benches, trees and lamps before the terminals; crossings"""
        r = self.rnd
        T = (
            unary_union([h['p'] for h in self.houses if h['kind'] in ('terminal', 'oldterminal')])
            if self.houses
            else Polygon()
        )
        near = [h for h in self.houses if h['kind'] in ('terminal', 'oldterminal', 'office', 'garage', 'firestation')]
        walk = unary_union(
            [h['p'].buffer(11 if h['kind'] == 'terminal' else 3.0, join_style=2) for h in near] or [Polygon()]
        )
        block = unary_union([self.apron.buffer(0.3), self.road, self.asphalt])
        low = unary_union([h['p'].buffer(1) for h in self.houses if h['kind'] == 'canopy'] or [Polygon()])
        self.pave = (
            unary_union([walk, self.road.buffer(2.2).intersection(T.buffer(60))])
            .intersection(self.area)
            .difference(block)
            .buffer(-0.6)
            .buffer(0.6)
        )
        for h in near:
            ring = h['ring']
            for i, (a, b) in enumerate(zip(ring, ring[1:] + ring[:1])):
                L = math.dist(a, b)
                if h['sides'][i] != 'land' or L < 9:
                    continue
                u, n = ((b[0] - a[0]) / L, (b[1] - a[1]) / L), ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)

                def at(x, d):
                    return (a[0] + u[0] * x + n[0] * d, a[1] + u[1] * x + n[1] * d)

                yaw = math.atan2(n[1], n[0]) - math.pi / 2

                def ok(x, d, w):
                    return self.pave.contains(Point(at(x, d)).buffer(w))

                if h['kind'] == 'terminal':
                    for x in np.arange(6, L - 4, 6.5):
                        kit, d, foot, k = r.choice(
                            [
                                ('park_bench', 6.6, (1.9, 0.7), {}),
                                ('planter', 7.4, (1.3, 1.3), {'seed': r.randrange(40)}),
                                ('planter', 7.4, (1.3, 1.3), {'seed': r.randrange(40)}),
                                ('luggage_carts', 4.4, (4.6, 1.2), {}),
                                ('person', 5, (0.6, 0.6), None),
                                ('person', 6, (0.6, 0.6), None),
                            ]
                        )
                        if k is None:
                            k = {
                                'v': r.choice(
                                    (
                                        'tourist',
                                        'woman_walk',
                                        'man_walk',
                                        'woman_phone',
                                        'man_call',
                                        'student',
                                        'old_man',
                                        'woman_talk',
                                    )
                                ),
                                'c': r.randrange(8),
                            }
                        if ok(x, d, max(foot) / 2):
                            self.put(
                                kit,
                                *at(x, d),
                                yaw + (0 if kit != 'person' else r.uniform(0, 6)),
                                foot,
                                'Medium' if kit != 'person' else 'Street',
                                **k,
                            )
                for x in np.arange(12, L - 6, 24):
                    if ok(x, 9.6, 0.4) and Point(at(x, 9.6)).distance(low) > 0.5:
                        self.put('street_light', *at(x, 9.6), yaw, (0.5, 0.5), 'Street', h=8, arm=1.2)
        for w in self.ways:  # paint of the streets
            l = w['l'].intersection(self.area)
            for g in lines_of(l):
                if not w['one'] and w['w'] >= 5.5:
                    for d in np.arange(1.5, g.length - 3, 5.0):
                        self.mark['white'].append(
                            shapely.ops.substring(g, d, d + 2).buffer(0.06, cap_style=2).intersection(self.road)
                        )
        if not T.is_empty and not self.road.is_empty:
            for h in near:
                if h['kind'] != 'terminal':
                    continue
                for i, (a, b) in enumerate(zip(h['ring'], h['ring'][1:] + h['ring'][:1])):
                    L = math.dist(a, b)
                    if h['sides'][i] != 'land' or L < 20:
                        continue
                    n = ((b[1] - a[1]) / L, -(b[0] - a[0]) / L)
                    u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L)
                    for x in np.arange(15, L - 8, 60):  # crossings: bars along the traffic
                        p = (a[0] + u[0] * x, a[1] + u[1] * x)
                        q = (p[0] + n[0] * 45, p[1] + n[1] * 45)
                        for w in self.ways:
                            c = w['l'].intersection(LineString([p, q]))
                            if c.geom_type != 'Point':
                                continue
                            m = w['l'].project(c)
                            s0, s1 = w['l'].interpolate(max(m - 1, 0)), w['l'].interpolate(m + 1)
                            t = math.atan2(s1.y - s0.y, s1.x - s0.x)
                            f = Frame(c.x, c.y, t)
                            g = f.geom(rect(-w['w'] / 2, w['w'] / 2, -2.2, 2.2))
                            self.mark['white'] = [k.difference(g) if k.intersects(g) else k for k in self.mark['white']]
                            self.mark['white'] += [
                                f.geom(rect(e, e + 0.5, -2, 2)).intersection(self.road)
                                for e in np.arange(-w['w'] / 2 + 0.25, w['w'] / 2 - 0.5, 1.0)
                            ]

    def fence(self):
        """between the air side and the rest, from building to building"""
        solid = self.solid.buffer(0.4)
        air = self.apron.buffer(3.2, join_style=2)
        line = air.boundary.difference(solid).intersection(self.area.buffer(-1.0))
        land = self.area.difference(unary_union([air, solid]))
        pub = unary_union([self.road, self.asphalt, self.terminals.buffer(20)])
        cut = unary_union([self.net.buffer(18), self.road.buffer(0.3)])
        self.gatesat = []
        for g in lines_of(linemerge(line) if line.geom_type == 'MultiLineString' else line):
            for k in lines_of(g.difference(cut)):
                if k.length < 5:
                    continue
                n = max(1, round(k.length / 2.5))
                s = k.length / n
                for i in range(n):
                    a, b = k.interpolate(i * s), k.interpolate((i + 1) * s)
                    m = Point((a.x + b.x) / 2, (a.y + b.y) / 2)
                    d = math.dist(a.coords[0], b.coords[0])
                    if d < 1.5 or (m.distance(pub) > 70 and m.distance(land) > 2) or not self.free(m.buffer(0.4), 0.0):
                        continue
                    self.things.append(
                        {
                            'k': 'chainlink|' + json.dumps({'L': round(d, 2)}),
                            'x': round(m.x, 3),
                            'y': round(m.y, 3),
                            'yaw': round(math.atan2(b.y - a.y, b.x - a.x), 4),
                            'z': 0.0,
                            'g': 'Street',
                        }
                    )
                    self.taken.append(LineString([a, b]).buffer(0.35))

    def masts(self):
        """floodlights over the stands and along the edges"""
        for h in self.heads:
            for i, s in enumerate(h['stands']):
                if i % 2:
                    continue
                x = s['f'].x * h['u'][0] + s['f'].y * h['u'][1] + NEED[h['k']][0] / 2 + GAP[h['k']] / 2
                p = h['at'](x, h['road'][1] + 1.6)
                g = Point(p).buffer(0.9)
                own = {
                    id(e) for e in self.envelopes
                }  # between the noses of two aircraft, where the ground of their stands meets
                if self.apron.contains(g) and not any(
                    g.distance(t) < 0.3 for t in self.taken.near(g, 0.3) if id(t) not in own
                ):
                    self.taken.append(g)
                    self.mast(p, math.atan2(h['n'][1], h['n'][0]))
        for q in polys(self.apron.buffer(-2.2, join_style=2)):
            r = q.exterior
            n = int(r.length / 82)
            for i in range(n):
                p = r.interpolate((i + 0.5) * r.length / n)
                g = p.buffer(0.9)
                c = nearest_points(q.buffer(-25) if not q.buffer(-25).is_empty else q.centroid, p)[0]
                if (
                    self.free(g, 0.5)
                    and p.distance(self.net) > 24
                    and p.distance(self.solid) > 6
                    and all(p.distance(Point(b['x'], b['y'])) > 45 for b in self.bridges if b.get('kit') == 'high_mast')
                ):
                    self.taken.append(g)
                    self.mast((p.x, p.y), math.atan2(c.y - p.y, c.x - p.x))

    def mast(self, p, a):
        self.bridges.append(
            {
                'ref': f'mast_{len(self.bridges)}',
                'kit': 'high_mast',
                'x': p[0],
                'y': p[1],
                'z': None,
                'yaw': a - math.pi / 2,
                'k': {'h': 24.0},
            }
        )

    def greens(self):
        """trees and shrubs on what is left of the land side"""
        r = self.rnd
        rest = self.area.buffer(-2.0).difference(
            unary_union(
                [
                    self.apron.buffer(9),
                    self.solid.buffer(3.4),
                    self.road.buffer(1.6),
                    self.asphalt.buffer(1.2),
                    self.pave.buffer(0.6),
                ]
                + self.taken.all
            )
        )
        self.lawn = rest
        town = unary_union([self.road, self.asphalt, self.pave]).difference(self.apron.buffer(12))
        shade = town.buffer(16)
        for p in polys(rest.intersection(town.buffer(26))):
            n = int(p.area / 110)
            x0, y0, x1, y1 = p.bounds
            done = []
            for _ in range(n * 4):
                if len(done) >= n:
                    break
                q = Point(r.uniform(x0, x1), r.uniform(y0, y1))
                if p.buffer(-1.2).contains(q) and shade.contains(q) and all(q.distance(o) > 7.0 for o in done):
                    done.append(q)
                    self.things.append(
                        {
                            'k': 'tree|'
                            + json.dumps({'sp': r.choice(('olive', 'olive', 'palm', 'oak')), 'v': r.randrange(3)}),
                            'x': round(q.x, 3),
                            'y': round(q.y, 3),
                            'yaw': round(r.uniform(0, 6.28), 3),
                            'z': 0.0,
                            'g': 'Trees',
                        }
                    )
            for _ in range(min(int(p.area / 40), 60)):
                q = Point(r.uniform(x0, x1), r.uniform(y0, y1))
                if p.buffer(-0.8).contains(q) and all(q.distance(o) > 1.6 for o in done):
                    done.append(q)
                    self.things.append(
                        {
                            'k': 'shrub|' + json.dumps({'seed': r.randrange(12), 'flower': r.random() < 0.3}),
                            'x': round(q.x, 3),
                            'y': round(q.y, 3),
                            'yaw': round(r.uniform(0, 6.28), 3),
                            'z': 0.0,
                            'g': 'Medium',
                        }
                    )

    def stains(self):
        """tyre marks where wheels turn and brake, oil under the engines: [picture, x, y, yaw, length, width]"""
        r = self.rnd
        S = self.spots = []

        def ok(x, y):
            return self.apron.buffer(-3).contains(Point(x, y))

        for s in self.stands:
            f = s['f']
            big = s['k'] == 'airliner'
            for _ in range(5 if big else 2):
                u, v = r.uniform(-7, 7) if big else r.uniform(-3, 3), r.uniform(-24, 1) if big else r.uniform(-8, 1)
                x, y = f.at(u, v)
                w = r.uniform(0.6, 2.0)
                S.append(['oil', r.randrange(3), x, y, r.uniform(0, 6), w, w * r.uniform(0.7, 1.2)]) if ok(
                    x, y
                ) else None
            for u in (-3.8, 3.8) if big else ():
                x, y = f.at(u, -16)
                S.append(['tyre', r.randrange(3), x, y, f.yaw + r.uniform(-0.03, 0.03), 1.6, 9.0]) if ok(x, y) else None
        for l in self.lanes:
            for d in np.arange(6, l['c'].length - 6, 17):
                p, q = l['c'].interpolate(d), l['c'].interpolate(d + 1)
                a = math.atan2(q.y - p.y, q.x - p.x)
                if r.random() < 0.6:
                    o = r.uniform(-3.2, 3.2)
                    x, y = p.x - math.sin(a) * o, p.y + math.cos(a) * o
                    S.append(
                        [
                            'tyre',
                            r.randrange(3),
                            x,
                            y,
                            a - math.pi / 2 + r.uniform(-0.05, 0.05),
                            r.uniform(1.2, 2.2),
                            r.uniform(8, 15),
                        ]
                    ) if ok(x, y) else None
        for h in self.heads:
            for x in np.arange(h['a'], h['b'], 14):
                p = h['at'](x, sum(h['road']) / 2 + r.choice((-1.6, 1.6)))
                S.append(
                    ['tyre', r.randrange(3), *p, math.atan2(h['u'][1], h['u'][0]) - math.pi / 2, 1.8, r.uniform(7, 11)]
                ) if ok(*p) else None

    # ------------------------------------------------------------ what Blender gets
    def classes(self):
        """[(name of the surface, polygon, dz)], the upper ones first"""
        lanes = self.net.buffer(11.5).intersection(self.apron) if self.lanes else Polygon()
        floor = unary_union([h['p'].buffer(-0.12, join_style=2) for h in self.houses if h['kind'] != 'canopy'])
        road = self.road
        for h in self.heads:
            road_ = Polygon(
                [
                    h['at'](h['a'] - 3, h['road'][0]),
                    h['at'](h['b'] + 3, h['road'][0]),
                    h['at'](h['b'] + 3, h['road'][1]),
                    h['at'](h['a'] - 3, h['road'][1]),
                ]
            )
            lanes = unary_union([lanes, road_.intersection(self.apron)])
        out = [('hole', floor, 0)] + [
            (f'mark.{k}', unary_union([g for g in self.mark[k] if not g.is_empty]).buffer(0), None)
            for k in ('white', 'red', 'yellow', 'black', 'blue')
        ]
        return out + [
            ('tarmac', lanes.difference(self.solid.buffer(0.5)), 0),
            ('apron', self.apron, 0),
            ('road', unary_union([road, self.asphalt.difference(self.pave)]).buffer(0), 0),
            ('paving', self.pave, 0.13),
            ('grass', self.area, 0.03),
        ]

    def spec(self, h, ring, sides_, holes, i, whole, over):
        """what blender/airport_halls.py needs to build one house, or a piece of a long one"""
        look = dict(self.q.get('look') or {}) if h['kind'] in ('terminal',) else {}
        r = random.Random(h['seed'])
        k = h['kind']
        if k == 'terminal':
            look.setdefault('roof', r.choice(('wave', 'flat', 'arch', 'shed')))
            look.setdefault('soffit', int(r.random() < 0.5))
        if k == 'oldterminal':
            k = 'terminal'
            look = {'roof': 'flat', 'base': 'sand', 'frame': 'dark', 'air': 'white'}
        if k == 'hangar':
            look = {
                'clad': r.choice(('white', 'silver', 'blue', 'sand', 'green')),
                'roof': r.choice(('arch', 'gable', 'flat', 'arch')),
                'trim': r.choice(('blue', 'red', 'grey', 'white')),
                'open': r.choice((0, 0.35, 0.35, 0.5)),
                'aircraft': int(float(self.q.get('aircraft', 0.5)) > 0),
            }
        if k == 'cargo':
            look = {
                'clad': r.choice(('silver', 'white', 'blue', 'sand')),
                'trim': r.choice(('blue', 'red', 'green', 'yellow')),
            }
        if k == 'shed':
            look = {
                'clad': r.choice(('silver', 'white', 'sand', 'green')),
                'wall': r.randrange(4),
                'trim': r.choice(('grey', 'blue', 'white')),
            }
        if k == 'office':
            look = {
                'base': r.choice(('white', 'silver', 'sand', 'grey', 'white')),
                'frame': r.choice(('dark', 'silver')),
            }
        return {
            'ref': h['ref'],
            'id': h['ref'] + (f'-{i}' if i else ''),
            'kind': k,
            'h': round(h['h'], 2),
            'f1': F1,
            'poly': [[round(x, 4), round(y, 4)] for x, y in ring],
            'sides': sides_,
            'holes': [[[round(x, 4), round(y, 4)] for x, y in q] for q in holes],
            'seed': h['seed'] + i * 77,
            'axis': round(h['axis'], 5),
            'look': look,
            'whole': whole,
            **({'cols': h['cols'], 'solar': int(h['lot'])} if 'cols' in h else {}),
            'over': [[round(x, 3), round(y, 3)] for x, y in over.exterior.coords[:-1]] if over is not None else None,
            'z': self.G.base.get(h['ref'], 0.0)
            if h['kind'] != 'canopy'
            else round(self.z(*h['p'].centroid.coords[0]), 3),
        }

    def sections(self, h):
        """the specs of a building; long ones in stretches along their axis, cut where nothing shows"""
        p, a = h['p'], h['axis']
        t = (-math.sin(a), math.cos(a))
        d = [x * t[0] + y * t[1] for x, y in p.exterior.coords]
        d0, d1 = min(d), max(d)
        s = [x * math.cos(a) + y * math.sin(a) for x, y in p.exterior.coords]
        s0, s1 = min(s), max(s)
        span = d1 - d0
        whole = {
            'd': [round(t[0], 6), round(t[1], 6)],
            'o': [round(t[0] * d0, 3), round(t[1] * d0, 3)],
            'span': round(span, 3),
            'waves': max(1, round(span / 48)),
        }
        big = h['kind'] in ('terminal', 'garage') and s1 - s0 > 85
        n = max(1, round((s1 - s0) / 56)) if big else 1
        over = None
        if h['kind'] == 'terminal':
            others = unary_union([o['p'].buffer(0.4) for o in self.houses if o is not h] or [Polygon()])
            g = p.buffer(2.6, join_style=2, mitre_limit=2).difference(others)
            over = max(polys(g), key=lambda q: q.area)
            over = Polygon(over.exterior)
        if n == 1:
            return [
                self.spec(
                    h,
                    list(p.exterior.coords)[:-1],
                    list(h['sides']),
                    [list(q.coords)[:-1] for q in p.interiors],
                    0,
                    whole,
                    over,
                )
            ]
        out = []

        def at(u, v):
            return (u * math.cos(a) + v * t[0], u * math.sin(a) + v * t[1])

        edges = [(LineString([x, y]), k) for x, y, k in zip(h['ring'], h['ring'][1:] + h['ring'][:1], h['sides'])]
        i = 0
        for j in range(n):
            u, v = s0 + (s1 - s0) * j / n, s0 + (s1 - s0) * (j + 1) / n
            strip = Polygon(
                [
                    at(u - (50 if j == 0 else 0), d0 - 60),
                    at(v + (50 if j == n - 1 else 0), d0 - 60),
                    at(v + (50 if j == n - 1 else 0), d1 + 60),
                    at(u - (50 if j == 0 else 0), d1 + 60),
                ]
            )
            for q in polys(p.intersection(strip)):
                if q.area < 4:
                    continue
                q = orient(q)
                r = list(q.exterior.coords)[:-1]
                sd = []
                for x, y in zip(r, r[1:] + r[:1]):
                    m = Point((x[0] + y[0]) / 2, (x[1] + y[1]) / 2)
                    e = min(edges, key=lambda e: e[0].distance(m))
                    sd.append(e[1] if e[0].distance(m) < 0.02 else 'cut')
                o = None
                if over is not None:
                    o = max((k for k in polys(over.intersection(strip)) if k.intersects(q)), key=lambda k: k.area)
                    o = orient(Polygon(o.exterior))
                out.append(self.spec(h, r, sd, [list(k.coords)[:-1] for k in q.interiors], i, whole, o))
                i += 1
        return out

    def named(self, h, specs):
        """the airport's name on the longest wall towards the town of the largest terminal"""
        if (
            h['kind'] == 'terminal'
            and self.q.get('lettering')
            and h['p'].area == max(o['p'].area for o in self.houses if o['kind'] == 'terminal')
        ):
            _L, s, i = max(
                (
                    (math.dist(p, r) * (4 if s['sides'][i] == 'land' else 1), s, i)
                    for s in specs
                    for i, (p, r) in enumerate(zip(s['poly'], s['poly'][1:] + s['poly'][:1]))
                    if s['sides'][i] in ('land', 'plain')
                ),
                key=lambda t: t[0],
                default=(0, None, 0),
            )
            if s and math.dist(s['poly'][i], s['poly'][(i + 1) % len(s['poly'])]) > 12:
                s['name'] = [i, self.q['lettering']]
        return specs

    def blocks(self, size=BLOCK):
        """[{id, box, clip..., everything that stands in it}]"""
        x0, y0, x1, y1 = self.area.bounds
        x0, y0 = math.floor(x0), math.floor(y0)
        nx, ny = max(1, math.ceil((x1 - x0) / size)), max(1, math.ceil((y1 - y0) / size))
        cs = {}
        C = self.classes()
        for j in range(ny):
            for i in range(nx):
                b = box(x0 + i * size, y0 + j * size, x0 + (i + 1) * size, y0 + (j + 1) * size)
                if b.intersection(self.area).area > 1:
                    cs[i, j] = {
                        'id': f'{i:02d}_{j:02d}',
                        'box': list(b.bounds),
                        'houses': [],
                        'tall': [],
                        'things': [],
                        'letters': [],
                        'spots': [],
                        'ground': [],
                    }
        keys = list(cs)
        boxes = STRtree([box(*cs[k]['box']) for k in keys])

        def own(x, y):
            return cs[keys[int(boxes.nearest(Point(x, y)))]]

        for h in self.houses:
            for s in self.named(h, self.sections(h)):
                c = Polygon(s['poly']).centroid
                own(c.x, c.y)['houses'].append(s)
        for b in self.bridges:
            b['z'] = round(self.z(b['x'], b['y']), 3) if b['z'] is None else b['z']
            own(b['x'], b['y'])['tall'].append(
                {
                    **b,
                    'kit': b.get('kit', 'jetbridge'),
                    'x': round(b['x'], 3),
                    'y': round(b['y'], 3),
                    'yaw': round(b['yaw'], 4),
                }
            )
        pave = shapely.prepared.prep(self.pave)
        for t in self.things:
            t['z'] = round(self.z(t['x'], t['y']) + (0.13 if pave.contains(Point(t['x'], t['y'])) else 0) + t['z'], 3)
            own(t['x'], t['y'])['things'].append(t)
        for t in self.letters:
            own(t['x'], t['y'])['letters'].append(
                {**t, 'x': round(t['x'], 3), 'y': round(t['y'], 3), 'yaw': round(t['yaw'], 4)}
            )
        for t in self.spots:
            own(t[2], t[3])['spots'].append([t[0], t[1]] + [round(v, 3) for v in t[2:]])

        def rings(g):
            return [
                [[[round(x, 3), round(y, 3)] for x, y in r.coords[:-1]] for r in (p.exterior, *p.interiors)]
                for p in polys(g)
            ]

        for c in cs.values():
            b = box(*c['box']).buffer(0.5)
            c['ground'] = [[n, rings(g.intersection(b)), dz] for n, g, dz in C if g.intersects(b)]
        return list(cs.values())

    def summary(self):
        c = collections.Counter(h['kind'] for h in self.houses)
        s = collections.Counter((s['how'], s['k']) for s in self.stands)
        return f'{sum(c.values())} buildings ({", ".join(f"{n} {k}" for k, n in c.most_common())}); {len(self.stands)} stands ({", ".join(f"{n} {a} {b}" for (a, b), n in s.most_common())}); {sum(s["used"] for s in self.stands)} parked aircraft; {len(self.things)} things; {self.area.area / 1e4:.1f} ha'


def read_dem(path):
    """f(E, N) -> heights of a GeoTIFF"""
    import tifffile

    with tifffile.TiffFile(path) as t:
        p = t.pages[0]
        h = p.asarray().astype(np.float64)
        sx, sy = p.tags['ModelPixelScaleTag'].value[:2]
        tie = p.tags['ModelTiepointTag'].value
        e0, n0 = tie[3] - tie[0] * sx, tie[4] + tie[1] * sy
        nd = p.tags.get('GDAL_NODATA')
    if nd:
        h[h == float(str(nd.value).strip('\x00 '))] = np.nan
    if np.isnan(h).any():
        h = np.where(np.isnan(h), np.nanmedian(h), h)

    def f(E, N):
        i, j = np.clip((E - e0) / sx - 0.5, 0, h.shape[1] - 1.001), np.clip((n0 - N) / sy - 0.5, 0, h.shape[0] - 1.001)
        a, b = i.astype(int), j.astype(int)
        u, v = i - a, j - b
        return (h[b, a] * (1 - u) + h[b, a + 1] * u) * (1 - v) + (h[b + 1, a] * (1 - u) + h[b + 1, a + 1] * u) * v

    return f


def picture(plan, path, view=None):
    """the plan seen from above, to look at it without Blender"""
    from PIL import Image, ImageDraw

    x0, y0, x1, y1 = view or plan.area.bounds
    k = min(2600 / (x1 - x0), 2600 / (y1 - y0))
    im = Image.new('RGB', (int((x1 - x0) * k), int((y1 - y0) * k)), (236, 236, 228))
    d = ImageDraw.Draw(im)

    def at(c):
        return [((x - x0) * k, (y1 - y) * k) for x, y in c]

    def fill(g, c, o=None):
        m = Image.new('L', im.size)
        e = ImageDraw.Draw(m)
        for p in polys(g):
            e.polygon(at(p.exterior.coords), fill=255)
            [e.polygon(at(h.coords), fill=0) for h in p.interiors]
        im.paste(c, mask=m)
        for p in polys(g) if o else ():
            d.polygon(at(p.exterior.coords), outline=o)

    col = {
        'tarmac': (120, 122, 126),
        'apron': (190, 190, 186),
        'road': (140, 140, 142),
        'paving': (214, 200, 180),
        'grass': (170, 196, 140),
        'mark.white': (255, 255, 255),
        'mark.red': (210, 40, 30),
        'mark.yellow': (240, 180, 0),
        'mark.black': (30, 30, 30),
    }
    for n, g, _ in plan.classes()[::-1]:
        if n in col:
            fill(g, col[n])
    hc = {
        'terminal': (200, 90, 60),
        'oldterminal': (200, 130, 90),
        'hangar': (90, 120, 190),
        'cargo': (150, 110, 180),
        'garage': (110, 110, 130),
        'tank': (250, 250, 250),
        'office': (190, 160, 90),
        'shed': (150, 140, 120),
        'firestation': (230, 30, 30),
        'tower': (0, 0, 0),
        'canopy': (120, 160, 200),
    }
    for h in plan.houses:
        fill(h['p'], hc[h['kind']], (40, 40, 40))
        c = h['p'].representative_point()
        d.text(at([(c.x, c.y)])[0], h['kind'], fill=(0, 0, 0))
    for h in plan.houses:
        for a, b, s in zip(h['ring'], h['ring'][1:] + h['ring'][:1], h['sides']):
            if s in ('door', 'air', 'land'):
                d.line(at([a, b]), fill={'door': (255, 0, 255), 'air': (255, 200, 0), 'land': (0, 200, 0)}[s], width=3)
    for s in plan.stands:
        d.polygon(at(s['e'].exterior.coords), outline=(0, 90, 220) if s['used'] else (130, 130, 220))
    for b in plan.bridges:
        x, y = at([(b['x'], b['y'])])[0]
        r = 5
        d.ellipse(
            [x - r, y - r, x + r, y + r],
            fill={'control_tower': (255, 0, 0), 'high_mast': (255, 255, 0)}.get(b.get('kit'), (0, 180, 220)),
        )
    for t in plan.things:
        x, y = at([(t['x'], t['y'])])[0]
        r = 1.5
        d.ellipse([x - r, y - r, x + r, y + r], fill=(20, 110, 30) if t['g'] == 'Trees' else (0, 0, 0))
    im.save(path)
