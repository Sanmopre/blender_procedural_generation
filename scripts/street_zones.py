"""Streets and yards of a place with zones (scripts/style_map.py): which style paves and furnishes which piece of ground.

A street keeps one style from crossing to crossing, so the paving never changes in the middle of a block. Every block of street is
looked up like a building: near a border some take the style of the other side. A yard goes with its closest building, so a house
that stands among blocks of flats keeps its garden."""

import json, math, random
from shapely import make_valid, union_all
from shapely.geometry import LineString, MultiPoint, Point
from shapely.ops import substring, unary_union, voronoi_diagram
from shapely.prepared import prep
from shapely.strtree import STRtree

LONGEST = 110.0  # metres; longer blocks are split in equal pieces
YARD = {'lawn': 9.0}  # classes of yard that get trees: distance between them


def blocks(ways, to_local):
    """[(line, key)]: the streets of an extract, cut at their crossings. The key does not depend on the extract"""
    ways = [
        w
        for w in ways
        if w['tags'].get('highway')
        and w['tags']['highway'] not in ('steps',)
        and w['tags'].get('footway') != 'crossing'
        and len(w['pts']) > 1
    ]

    def at(p):
        return (round(p[0], 1), round(p[1], 1))

    use = {}
    for w in ways:
        for i, p in enumerate(w['pts']):
            use[at(p)] = use.get(at(p), 0) + (1 if i in (0, len(w['pts']) - 1) else 2)
    out = []
    for w in ways:
        run = [w['pts'][0]]
        for i, p in enumerate(w['pts'][1:], 1):
            run.append(p)
            if use[at(p)] > 2 or i == len(w['pts']) - 1:
                l = LineString(to_local(run))
                a, b = sorted((run[0], run[-1]))
                run = [p]
                n = max(1, math.ceil(l.length / LONGEST))
                for k in range(n):
                    if l.length > 0.5:
                        out.append(
                            (
                                substring(l, l.length * k / n, l.length * (k + 1) / n),
                                f'{round(a[0])},{round(a[1])}-{round(b[0])},{round(b[1])}:{k}',
                            )
                        )
    return out


def by_street(placed, area, ways, to_local, styles):
    """Patches of the closest street. area: the work area. styles: {name: style file}"""
    owner = {}
    for l, key in blocks(ways, to_local):
        m = l.interpolate(0.5, normalized=True)
        if l.distance(area) > 60:
            continue
        s = placed.style_of(key, m.x, m.y)
        n = max(1, int(l.length / 5))
        for i in range(n):  # (not on the crossings themselves: they are shared)
            p = l.interpolate((i + 0.5) / n, normalized=True)
            q = (round(p.x, 2), round(p.y, 2))
            owner.setdefault(q, s)
    c = area.centroid
    return Patches(owner, area, styles, placed.style_of('ground', c.x, c.y))


def by_building(buildings, area, styles, default):
    """Patches of the closest building. buildings: [(outline, style)]"""
    owner = {}
    for g, s in buildings:
        r = g.buffer(-0.15).exterior if g.buffer(-0.15).geom_type == 'Polygon' else g.exterior
        n = max(4, int(r.length / 0.8))
        for i in range(n):
            p = r.interpolate(i / n, normalized=True)
            if area.contains(p):
                owner.setdefault((round(p.x, 2), round(p.y, 2)), s)
    return Patches(owner, area, styles, default)


class Patches:
    def __init__(self, owner, area, styles, default):
        """owner: {point: style}; every place goes with its closest point"""
        self.styles = styles
        rnd = random.Random(1)  # (points in regular rows break the Voronoi diagram)
        owner = {(x + rnd.uniform(-0.03, 0.03), y + rnd.uniform(-0.03, 0.03)): s for (x, y), s in owner.items()}
        pts = list(owner)
        kinds = set(owner.values())
        if len(kinds) < 2:
            self.area = {next(iter(kinds), default): area}
        else:
            cells, tree = {}, STRtree([Point(q) for q in pts])
            for g in voronoi_diagram(MultiPoint(pts), envelope=area.buffer(80)).geoms:
                x, y = g.representative_point().coords[0]
                cells.setdefault(owner[pts[tree.nearest(Point(x, y))]], []).append(g)
            self.area = {
                s: union_all([make_valid(q) for q in g], grid_size=0.001).buffer(0.002).intersection(area)
                for s, g in cells.items()
            }
            done = None  # no overlaps: they would show as two surfaces in one place
            for s in sorted(self.area, key=lambda s: s or ''):  # (None: the ground outside the drawn zones)
                g = self.area[s] if done is None else self.area[s].difference(done)
                done = g if done is None else done.union(g)
                self.area[s] = g
        self.look_up = [(prep(g), s) for s, g in self.area.items()]

    def name_at(self, x, y):
        p = Point(x, y)
        return next((s for g, s in self.look_up if g.contains(p)), self.look_up[0][1])

    def style(self, name):
        return self.styles.get(name, {})

    def street(self, x, y):
        return self.style(self.name_at(x, y)).get('street', {})

    def join(self, f):
        """union of f(street part of a style, its patch) over the patches"""
        return unary_union([f(self.style(s).get('street', {}), g) for s, g in self.area.items()])

    def by_material(self, geom, cls, base):
        """splits a surface where the styles pave it with different materials: {None: geometry in the base material, material: geometry}"""
        out = {}
        for s, g in self.area.items():
            m = self.style(s).get('look', {}).get(cls)
            out.setdefault(None if m == base else m or 'default', []).append(geom.intersection(g))
        return {m: unary_union(g) for m, g in out.items()}

    # ------------------------------------------------------------ yards
    def yards(self, yard):
        """{class: geometry} of the private ground, for the styles that say what a yard looks like"""
        out = {}
        for s, g in self.area.items():
            y = self.style(s).get('street', {}).get('yard')
            if y:
                q = yard.intersection(g).buffer(-0.03).buffer(0.03)
                if not q.is_empty:
                    out.setdefault(y['cls'], []).append(q)
        return {k: unary_union(g) for k, g in out.items()}

    def garden(self, yard, public, build, seed):
        """fences between yard and street, trees and shrubs: (fences, rows) in the form of scripts/layout.py"""
        fences, rows = [], []
        far = build.buffer(3.0)
        for s, g in sorted(self.area.items(), key=lambda a: a[0] or ''):
            y = self.style(s).get('street', {}).get('yard')
            if not y:
                continue
            mine = yard.intersection(g)
            f = y.get('fence')
            if f:
                kit, L = f['kit'], f.get('L', 2.0)
                spec = kit + '|' + json.dumps({'L': L, **f.get('with', {})}, sort_keys=True)
                edge = (
                    mine.buffer(-0.35, join_style='mitre')
                    .boundary.intersection(public.buffer(0.6))
                    .difference(build.buffer(0.5))
                )
                for l in lines(edge):
                    l = l.simplify(0.15)
                    if l.length < 3:
                        continue
                    mid = l.length / 2  # a way in
                    for a, b in ((0, mid - 0.8), (mid + 0.8, l.length)) if l.length > 7 else ((0, l.length),):
                        c = list(substring(l, a, b).coords)
                        fences += [
                            {'k': spec, 'pts': [p, q], 'L': L} for p, q in zip(c, c[1:]) if math.dist(p, q) > 0.7
                        ]
            step = y.get('trees', 0)
            if step:
                room = mine.buffer(-1.6).difference(far)
                rnd = random.Random(f'{seed}{s}')
                if room.is_empty:
                    continue
                x0, y0, x1, y1 = room.bounds
                ok = prep(room)
                for i in range(int(x0 // step), int(x1 // step) + 1):
                    for j in range(int(y0 // step), int(y1 // step) + 1):
                        x, z = (i + rnd.uniform(0.2, 0.8)) * step, (j + rnd.uniform(0.2, 0.8)) * step
                        r = [rnd.random() for _ in range(5)]
                        if ok.contains(Point(x, z)) and r[0] < 0.8:
                            sp = y.get('species', ['oak', 'birch', 'fruit'])
                            rows.append(
                                {
                                    'k': 'tree|'
                                    + json.dumps({'sp': sp[int(r[1] * len(sp))], 'v': int(r[2] * 2)}, sort_keys=True),
                                    'x': round(x, 3),
                                    'y': round(z, 3),
                                    'yaw': round(r[3] * 6.28, 3),
                                    's': round(0.6 + r[4] * 0.3, 2),
                                    'up': 0.0,
                                }
                            )
        return fences, rows


def lines(g):
    from shapely.ops import linemerge

    if g.geom_type == 'MultiLineString':
        g = linemerge(g)
    return [l for l in getattr(g, 'geoms', [g]) if l.geom_type == 'LineString' and l.length > 0]
