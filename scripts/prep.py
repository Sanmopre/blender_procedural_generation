"""Turn raw catastro buildings/parts into generator input for the Blender GN setup.

Output JSON (local metric coords, origin = region center):
  parts:    footprint polygons (CCW) with height/floors/roof info + per-edge eave flags
  segments: exposed facade runs (direction chosen so that the LEFT side is outward)
  buildings: per-building style parameters

--style <name>: styles/<name>.json, for the architecture; a layout made by scripts/layout.py brings its own outline and roofs.

Usage: python prep.py data/barajas_center.json <radius_m> data/input.json [offset_x offset_y] [--osm data/osm.json] [--ring 25] [--zones zones.geojson]
  --osm: an exposed facade only counts as a street front (doors, shops...) if an OSM street / path is nearby;
         otherwise it faces a private yard (windows only).
  --ring: metres of street around the selected buildings (the site box). Every building that reaches into it is
         generated too, so no street ends in blank walls; 0 = only the buildings inside the radius.
  --zones: styles drawn on a map, mixed along the borders (scripts/style_map.py). Outside the zones, the style of the file's
         "style_defaults" or --style.
  --block: a large place is planned whole and built in square blocks of about this size (metres), one Blender run each
         (scripts/blocks.py). The place then is the blocks within reach of the ring instead of one rectangle.
  --middle: metres of further blocks around those, planned the same but built without the closest level of detail.
  --dem <file>: height of the ground ("-" for invented places). Every building then stands at the height of its street, with doors
         and shops at the pavement in front of them. Without it, buildings stand on the lowest ground around them.

Parts of real places may carry "map": {height, roof_height, roof_shape, roof_colour, colour} (metres; the values of OpenStreetMap)
and buildings "kind" and "name" (scripts/landmarks.py: churches, markets, town halls...).
"""

from __future__ import annotations

from collections.abc import Iterator

import argparse, itertools, math, os, re, sys
from dataclasses import dataclass, field

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.validation import make_valid

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blocks, clutter, facade, ground, landmarks, layout, near, plans, roofs, style_map
from files import read_json, write_json
from roofs import clean

GROUND_H_RES = 3.5  # metres, height of the ground floor
GROUND_H_SHOP = 4.2
UPPER_H = 2.95
DEEP = 9.0  # metres that a building may reach below its street
STEP, OFF = 0.25, 0.2  # along the walls, and how far in front of them, it is looked what stands there
COVERS = {
    'roof_tiles': 0,
    'tile': 0,
    'tiles': 0,
    'clay': 0,
    'slate': 2,
    'stone': 3,
    'metal': 6,
    'metal_sheet': 6,
    'zinc': 6,
    'copper': 6,
    'lead': 6,
    'tin': 6,
    'wood': 4,
    'thatch': 5,
}
PAINTED = 100  # numbers of roofs from here on: the list "roof_paint" of the plan
NAMED = {
    'grey': '#808080',
    'gray': '#808080',
    'black': '#202020',
    'darkgrey': '#404040',
    'dimgray': '#606060',
    'silver': '#c0c0c0',
    'white': '#ffffff',
}


def _pseg(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    u = 0 if L2 == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L2))
    return math.hypot(px - ax - u * dx, py - ay - u * dy)


def area(poly: list[tuple[float, float]]) -> float:
    a = 0
    for i in range(len(poly)):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % len(poly)]
        a += x0 * y1 - x1 * y0
    return a / 2


def convex(poly: list[tuple[float, float]], tol: float = 0.02) -> bool:
    n = len(poly)
    for i in range(n):
        p0, p1, p2 = poly[i - 1], poly[i], poly[(i + 1) % n]
        cr = (p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])
        l = math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * math.hypot(p2[0] - p1[0], p2[1] - p1[1])
        if cr / (l + 1e-9) < -tol:
            return False
    return True


def inside(pt: tuple[float, float], poly: list[tuple[float, float]]) -> bool:
    x, y = pt
    c = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y):
            xi = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xi > x:
                c = not c
    return c


def plot_of(b: dict) -> dict[str, float]:
    """what the rules of a style ask about a real building"""
    q = [clean(p['exterior']) for part in b['parts'] if part['floors_above'] > 0 for p in part['polys']]
    q = [r if area(r) > 0 else r[::-1] for r in q if len(r) > 2]
    return {
        'area': sum(area(r) for r in q),
        'simple': bool(q) and all(convex(r) and len(r) <= 8 for r in q),
        'floors': max([part['floors_above'] for part in b['parts']] + [1]),
    }


def roof_cover(P):
    """the tiles of a part: what the map says about the material, or slates when it says grey; None = as the style wants"""
    m = P['map']
    if P.get('paint') is not None:
        return P['paint']
    c = (m.get('roof_colour') or '').lower()
    c = NAMED.get(c, c)
    k = COVERS.get((m.get('roof_material') or '').lower())
    if k is None and re.fullmatch('#[0-9a-f]{6}', c):
        r, g, b = (int(c[i : i + 2], 16) for i in (1, 3, 5))
        k = 2 if max(r, g, b) - min(r, g, b) < 28 and max(r, g, b) < 170 else None
    return k


def facing(s: tuple[float, float], e: tuple[float, float], st: dict) -> int | None:
    """1 the run looks where the building looks (its street, by default), 0 a side, -1 the back"""
    if st.get('front') is None:
        return None
    c = math.cos(math.atan2(e[0] - s[0], -(e[1] - s[1])) - st['front'])
    return 1 if c > 0.7 else -1 if c < -0.7 else 0


@dataclass
class Options:
    """what the planner is asked for (see the usage above)"""

    radius: float
    offset: tuple[float, float] = (0.0, 0.0)
    ring: float = 25.0
    block: float = 0.0
    middle: float = 0.0
    dem: str | None = None
    preset: dict = field(default_factory=dict)  # a style (scripts/layout.py: load_style)
    zones: style_map.StyleMap | None = None


class TownPlanner:
    """buildings of a map or a layout -> the plan of their models. run() takes the steps in order; each leaves its result in the planner"""

    def __init__(self, source: dict, osm: dict, o: Options) -> None:
        """source: the buildings (scripts/extract_catastro.py, scripts/layout.py, scripts/district.py); osm: the streets, or {}"""
        self.source, self.osm, self.o = source, osm, o
        self.preset, self.zones, self.presets = o.preset, o.zones, {}
        if self.zones:
            self.presets = {n: layout.load_style(n) for n in self.zones.styles()}
            self.preset = dict(self.presets.get(self.zones.defaults['style'], {}))
            if self.zones.lang:
                for q in [self.preset, *self.presets.values()]:
                    q['buildings'] = {**q.get('buildings', {}), 'lang': self.zones.lang}
        self.look = self.preset.get('buildings', {})
        cx, cy = source['center']
        self.cx, self.cy = cx + o.offset[0], cy + o.offset[1]
        self.street_lines, self.street_grid = [], near.Grid(20.0)
        if osm:
            self.read_streets()
        self.own_look = {}  # number of a building -> the looks of its zone
        self.core = set()  # the buildings near enough to matter in detail
        self.pieces, self.piece_grid = [], near.Grid(12.0)  # the parts of all buildings as the map has them
        self.chosen, self.styles, self.by_building = {}, {}, {}
        self.site_box, self.site_cells = None, None
        self.place = None  # the polygons that were asked for instead of a circle
        if source.get('area'):

            def here(ring):
                return [(x - self.cx, y - self.cy) for x, y in ring]

            self.place = unary_union(
                [Polygon(here(q['exterior']), [here(h) for h in q.get('holes', [])]).buffer(0) for q in source['area']]
            )
        self.ground = None  # (x, y) -> height, with a height model
        self.base = {}  # number of a building -> the height it stands at
        self.bids = {}  # number of a building in the source -> its number in the plan
        self.parts, self.segments, self.roofs = [], [], []
        self.roof_paint = []
        self.end_grid, self.part_grid = near.Grid(4.0), near.Grid(12.0)
        self.facades = facade.Facades()
        self.style_of, self.base_of, self.pavement_of = {}, {}, {}

    def run(self) -> dict:
        """all the steps; -> the plan"""
        self.zone_styles()
        self.read_parts()
        self.choose()
        self.choose_styles()
        self.set_heights()
        self.stand_on_ground()
        self.make_walls()
        self.make_roofs()
        self.index_walls()
        self.dress_walls()
        self.dress_roofs()
        return self.result()

    def read_streets(self) -> None:
        """street lines (any highway=*) in the frame of this place"""
        dx, dy = self.osm['center_utm'][0] - self.cx, self.osm['center_utm'][1] - self.cy
        for w in self.osm['ways']:
            if 'highway' in w['tags'] and w['tags']['highway'] != 'steps':
                pts = [(x + dx, y + dy) for x, y in w['pts']]
                name = w['tags'].get('name', '')
                for a, b in itertools.pairwise(pts):
                    self.street_lines.append((a, b))
                    self.street_grid.add(
                        (a, b, name), min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1])
                    )

    def zone_styles(self):
        """a style for every building from the zones it stands in, and floors where the style decides them"""
        if self.zones:
            placed = style_map.Placed(self.zones, (self.cx, self.cy), self.source.get('crs', 'EPSG:25830'))
            count = {}
            for bi, b in enumerate(self.source['buildings']):
                if not any(p['floors_above'] > 0 for p in b['parts']):
                    continue
                at = self.bld_centroid(b)
                z = placed.zone_of(b['ref'], *at)
                name = self.zones.name(z)
                self.own_look[bi] = {**self.presets.get(name, {}).get('buildings', {}), 'zone': name}
                count[name] = count.get(name, 0) + 1
                if self.zones.heights_of(z) == 'style' and not b.get('style'):
                    q = plot_of(b)
                    had = q.pop('floors')
                    mix = placed.shares(*at)
                    rng = {
                        n: (facade.rule(self.presets[n].get('buildings', {}), q) or {}).get('height') or [had, had]
                        for n in {name, *mix}
                        if n
                    }
                    if name:
                        lo, hi = rng[name]
                        want = lo + int(style_map.unit(b['ref'], 5) * (hi - lo + 1))
                        t = 1 - max(mix.values())  # inside a transition: towards the mean of what stands around
                        want = want * (1 - t) + sum(w * (sum(rng[n]) / 2 if n else had) for n, w in mix.items()) * t
                        for p in b['parts']:
                            if p['floors_above'] > 0:
                                p['floors_above'] = max(1, round(p['floors_above'] * want / had))
            print('styles by zone:', count)

    def street_near(self, p: tuple[float, float]) -> float:
        """1 where a seam in the wall would be seen"""
        return (
            1.0 if self.street_lines and any(_pseg(p, a, b) < 12 for a, b, _ in self.street_grid.at(*p, 12.0)) else 0.2
        )

    def outlines(self, q: dict[str, list[list]]) -> list[list[tuple]]:
        """a polygon of the map as rings without holes: one with courtyards becomes touching pieces, whose walls inside vanish"""
        ring = [(x - self.cx, y - self.cy) for x, y in q['exterior']]
        holes = [
            clean([(x - self.cx, y - self.cy) for x, y in h])
            for h in q.get('holes', q.get('interiors', []))
            if len(h) > 3
        ]
        holes = [h for h in holes if len(h) > 2 and abs(area(h)) > 3.0]
        if not holes:
            return [ring]
        P = Polygon(clean(ring), holes).buffer(0)
        P = max(getattr(P, 'geoms', [P]), key=lambda g: g.area)
        corners = [Point(c) for c in P.exterior.coords]
        return [
            list(g.exterior.coords)[:-1]
            for g in roofs.split_holes(
                P, lambda c: 0.0 if min(Point(c).distance(k) for k in corners) < 0.3 else self.street_near(c)
            )
        ]

    def bld_centroid(self, b: dict) -> tuple[float, float]:
        pts = [p for f in b['footprint'] for p in f['exterior']]
        return sum(p[0] for p in pts) / len(pts) - self.cx, sum(p[1] for p in pts) / len(pts) - self.cy

    def faces_street(self, s: tuple[float, float], e: tuple[float, float]) -> bool:
        """facade run s->e (left = outward): is there an OSM street/path within ~12 m in front of it?"""
        if not self.street_lines:
            return True
        L = math.dist(s, e)
        nx, ny = -(e[1] - s[1]) / L, (e[0] - s[0]) / L
        for f in (0.25, 0.5, 0.75):
            p = (s[0] + (e[0] - s[0]) * f + nx * 3.0, s[1] + (e[1] - s[1]) * f + ny * 3.0)
            if any(_pseg(p, a, b) < 10.0 for a, b, _ in self.street_grid.at(*p, 10.0)):
                return True
        return False

    def outside(self, b: dict) -> float:
        """metres from the centre of a building to the place that was asked for, 0 in it: a circle, or the polygons of source['area']"""
        x, y = self.bld_centroid(b)
        if self.place is not None:
            return self.place.distance(Point(x, y))
        return max(0.0, math.hypot(x, y) - self.o.radius)

    def read_parts(self) -> None:
        """every part of every building as rings, those near the centre cleaned and designed"""
        self.core = {
            bi
            for bi, b in enumerate(self.source['buildings'])
            if self.outside(b) < 60 + self.o.middle + 2 * self.o.block
        }
        designed = {
            bi: landmarks.design(
                {**self.source['buildings'][bi], 'landmark': self.look.get('landmarks')},
                (self.cx, self.cy),
                self.street_lines,
            )
            for bi in self.core
            if self.source['buildings'][bi].get('kind')
        }
        for bi, b in enumerate(self.source['buildings']):
            if designed.get(bi):
                b['parts'], b['style'] = designed[bi]['parts'], {**designed[bi]['style'], **(b.get('style') or {})}
            for p in b['parts']:
                for q in p['polys']:
                    for poly in (
                        [[(x - self.cx, y - self.cy) for x, y in q['exterior']]]
                        if p.get('roof') or bi not in self.core
                        else self.outlines(q)
                    ):
                        if not p.get('roof'):  # (the eaves of a given roof go by the number of the edge)
                            poly = clean(poly)
                        if len(poly) < 3 or abs(area(poly)) < 1.0:
                            continue
                        if (
                            not p.get('roof') and bi in self.core
                        ):  # spikes and slits: neither walls nor roofs can follow them
                            whole = Polygon(poly).buffer(0)
                            solid = max(
                                landmarks.polygons(landmarks.sound(whole, 0.3)), key=lambda g: g.area, default=None
                            )
                            if (
                                solid is not None
                                and not solid.interiors
                                and 0.02 < abs(Polygon(poly).area - solid.area) < 0.3 * solid.area
                            ):
                                poly = clean(list(solid.exterior.coords)[:-1])
                        if area(poly) < 0:
                            poly = poly[::-1]
                        self.pieces.append(
                            {
                                'b': bi,
                                'ref': b['ref'],
                                'floors': p['floors_above'],
                                'poly': poly,
                                'rf': p.get('roof'),
                                'role': p.get('role', 'main'),
                                'map': p.get('map') or {},
                                'bbox': (
                                    min(x for x, _ in poly),
                                    min(y for _, y in poly),
                                    max(x for x, _ in poly),
                                    max(y for _, y in poly),
                                ),
                            }
                        )
        for j, p in enumerate(self.pieces):
            self.piece_grid.add(j, *p['bbox'])

    def choose(self):
        """the buildings of the place, and the ground it covers"""
        for bi, b in enumerate(self.source['buildings']):
            if self.outside(b) > 0:
                continue
            if not any(p['floors_above'] > 0 for p in b['parts']):
                continue
            self.chosen[bi] = b
        if not self.chosen:
            where = 'in the area' if self.place is not None else f'within {self.o.radius:g} m'
            sys.exit(f'no building with floors {where} around {self.cx:.0f}, {self.cy:.0f}')
        _core = (
            []
            if 'site_box' in self.source
            else [p['bbox'] for p in self.pieces if p['b'] in self.chosen and p['floors'] > 0]
        )
        self.site_box = (
            self.source['site_box']
            if 'site_box' in self.source
            else [
                math.floor(min(b[0] for b in _core) - self.o.ring),
                math.floor(min(b[1] for b in _core) - self.o.ring),
                math.ceil(max(b[2] for b in _core) + self.o.ring),
                math.ceil(max(b[3] for b in _core) + self.o.ring),
            ]
        )
        self.site_cells = None
        if self.o.ring > 0 and 'site_box' not in self.source:
            _box = box(*self.site_box)
            if self.o.block:  # the place is a set of blocks
                self.site_cells = blocks.cells(
                    [Polygon(p['poly']).buffer(0) for p in self.pieces if p['b'] in self.chosen and p['floors'] > 0],
                    self.o.block,
                    self.o.ring,
                    self.o.middle,
                )
                _box = blocks.area(self.site_cells)
                self.site_box = [round(v) for v in _box.bounds]

                _box = prep(_box)
            for p in self.pieces:
                if p['b'] not in self.chosen and p['floors'] > 0 and _box.intersects(Polygon(p['poly']).buffer(0)):
                    self.chosen[p['b']] = self.source['buildings'][p['b']]

    def choose_styles(self) -> None:
        """the looks of every building: family, colours, height of the floors..."""
        own_boxes = {}
        for p in self.pieces:
            own_boxes.setdefault(p['b'], []).append(p['bbox'])
        for bi, b in sorted(self.chosen.items(), key=lambda kv: kv[1]['ref']):
            boxes = own_boxes[bi]
            beside = {
                q['b']
                for x0, y0, x1, y1 in boxes
                for q in (self.pieces[j] for j in self.piece_grid.around(x0 - 4, y0 - 4, x1 + 4, y1 + 4))
                if q['b'] in self.styles
                and q['bbox'][0] < x1 + 4
                and q['bbox'][2] > x0 - 4
                and q['bbox'][1] < y1 + 4
                and q['bbox'][3] > y0 - 4
            }
            year = int(b['year'] or 1970)
            look = self.own_look.get(bi, self.look)
            if not b['year'] and look.get('years'):  # unknown: any year that suits the style
                year = facade.random.Random(b['ref'] + 'year').randint(*look['years'])
            st = facade.choose_style(
                b['ref'],
                year,
                b['use'] or '',
                max([p['floors_above'] for p in b['parts']] + [1]),
                [self.styles[n] for n in sorted(beside)],
                look,
                b.get('style'),
                plot_of(b),
            )
            if 'zone' in look:
                st['zone'] = look['zone']
            st.update(year=year, use=b['use'] or '', ref=b['ref'])
            street = (self.presets.get(look['zone'], {}) if self.zones and 'zone' in look else self.preset).get(
                'street', {}
            )
            st.update({k: clutter.amount(street, k) for k in ('graffiti', 'bills')})
            st.setdefault(
                'ground_h', GROUND_H_SHOP if st['shops'] or st['family'] in ('eclectic', 'civic') else GROUND_H_RES
            )
            self.styles[bi] = st
        for bi, st in self.styles.items():
            self.fit_storeys(bi, st)

    def fit_storeys(self, bi: float, st: dict) -> None:
        """mapped heights: the storeys of the tallest part that has one become a little higher or lower"""
        q = [
            P
            for P in self.pieces
            if P['b'] == bi and P['floors'] > 1 and P['map'].get('height') and P['role'] == 'main'
        ]
        if q and st['family'] not in landmarks.FAMILIES:
            P = max(q, key=lambda P: P['map']['height'])
            wall = P['map']['height'] - (
                P['map'].get('roof_height') or (1.0 if st['pitched'] and P['map'].get('roof_shape') != 'flat' else 0)
            )
            k = (wall - st['ground_h']) / (P['floors'] - 1) / st['upper_h']
            st['upper_h'] = round(st['upper_h'] * min(max(k, 0.88), 1.22), 1)

    def part_height(self, P: dict) -> float:
        """height of the walls above the ground floor"""
        st = self.styles.get(P['b'])
        if P['floors'] <= 0:
            return 0
        if P['map'].get('wall'):  # (decided by landmarks.py)
            return P['map']['wall']
        return st['ground_h'] + (P['floors'] - 1) * st['upper_h'] if st else GROUND_H_RES + (P['floors'] - 1) * UPPER_H

    def paint_roofs(self) -> list[list[str]]:
        """roofs whose cover and colour were seen from above: as few paints as look right, [cover, colour] each; every part gets the number
        of its own"""
        seen: dict[tuple[str, tuple[int, ...]], float] = {}
        mine = {}
        for i, P in enumerate(self.pieces):
            kind, c = P['map'].get('roof_cover'), P['map'].get('roof_rgb') or ''
            if kind and re.fullmatch('#[0-9a-f]{6}', c):
                mine[i] = kind, tuple(int(c[k : k + 2], 16) for k in (1, 3, 5))
                seen[mine[i]] = seen.get(mine[i], 0) + Polygon(P['poly']).area
        paints: list[tuple[str, tuple[int, ...]]] = []
        for q in sorted(
            seen, key=lambda q: (-seen[q], q)
        ):  # the large roofs first; what is close to one of them takes its paint
            if not any(p[0] == q[0] and math.dist(p[1], q[1]) < 24 for p in paints):
                paints.append(q)
        for i, q in mine.items():
            k = min((k for k, p in enumerate(paints) if p[0] == q[0]), key=lambda k: (math.dist(paints[k][1], q[1]), k))
            self.pieces[i]['paint'] = PAINTED + k
        return [[kind, '#{:02x}{:02x}{:02x}'.format(*c)] for kind, c in paints]

    def set_heights(self) -> None:
        """how high the walls of every part are, and what their roofs are painted with"""
        self.roof_paint = self.paint_roofs()
        for P in self.pieces:
            P['H'] = self.part_height(P)
        self.by_building = {}
        for i, P in enumerate(self.pieces):
            self.by_building.setdefault(P['b'], []).append(i)

    def stand_on_ground(self):
        """every building stands at the height of its street"""
        if not self.o.dem:
            return
        cells = blocks.area(self.site_cells) if self.site_cells else None
        height = ground.sampler(self.osm, self.o.dem, (self.cx, self.cy), self.site_box, cells)
        middle = round(height(0.0, 0.0), 2)
        self.ground = lambda x, y: height(x, y) - middle
        self.set_bases()

    def pavement(self, bi: int) -> float:
        """height of the pavement over the ground, as in prep_site.py"""
        name = self.styles[bi].get('zone') if bi in self.styles else None
        look = self.presets.get(name, {}) if self.zones and name else self.preset
        return 0.15 if look.get('street', {}).get('sidewalk', 5) else 0.04

    def along(self, s, e, step=1.0, out=0.6):
        """ground in front of the wall s -> e (left = outside), at every metre"""
        L = math.dist(s, e)
        n = max(1, round(L / step))
        ux, uy = (e[0] - s[0]) / L, (e[1] - s[1]) / L
        return [self.ground(s[0] + ux * L * k / n - uy * out, s[1] + uy * L * k / n + ux * out) for k in range(n + 1)]

    def set_bases(self):
        """the high end of the street front decides, so that nothing sinks; on level ground the lowest point, as without --dem"""
        for bi, idx in self.by_building.items():
            P = [self.pieces[i] for i in idx if self.pieces[i]['floors'] > 0]
            if not P or not any(
                q['bbox'][0] < self.site_box[2] + 30
                and q['bbox'][2] > self.site_box[0] - 30
                and q['bbox'][1] < self.site_box[3] + 30
                and q['bbox'][3] > self.site_box[1] - 30
                for q in P
            ):
                continue
            round_, front = [], []
            for q in P:
                r = q['poly']
                for k in range(len(r)):
                    a, b = r[(k + 1) % len(r)], r[k]
                    if math.dist(a, b) < 0.3:
                        continue
                    z = self.along(a, b)
                    round_ += z
                    if (
                        bi in self.styles
                        and math.dist(a, b) > 1.5
                        and self.faces_street(a, b)
                        and self.lookup(
                            (
                                (a[0] + b[0]) / 2 - (b[1] - a[1]) / math.dist(a, b) * 0.4,
                                (a[1] + b[1]) / 2 + (b[0] - a[0]) / math.dist(a, b) * 0.4,
                            ),
                            None,
                        )
                        is None
                    ):
                        front += z
            lo = min(round_)
            hi = max(front or round_)
            sw = self.pavement(bi)
            self.base[bi] = lo + sw if hi - lo < 0.4 else min(hi - 0.30, lo + DEEP) + sw
            if bi in self.styles:
                self.styles[bi]['base'] = round(self.base[bi], 3)
                self.styles[bi]['found'] = round(self.base[bi] - lo + 1.2, 2)

    def over(self, j: int, bi: int) -> float:
        """height of the walls of part j above the ground floor of the building bi"""
        Q = self.pieces[j]
        return (
            Q['H'] + self.base.get(Q['b'], 0.0) - self.base.get(bi, 0.0)
            if Q['b'] != bi and Q['floors'] > 0 and Q['b'] in self.base and bi in self.base
            else Q['H']
        )

    def lookup(self, pt: tuple[float, float], self_idx: float | None) -> int | None:
        """the roof piece at a point, other than its own"""
        best = None
        for j in self.piece_grid.at(pt[0], pt[1], 0.1):
            if j == self_idx:
                continue
            q = self.pieces[j]
            x0, y0, x1, y1 = q['bbox']
            if not (x0 - 0.1 <= pt[0] <= x1 + 0.1 and y0 - 0.1 <= pt[1] <= y1 + 0.1):
                continue
            if inside(pt, q['poly']):
                if best is None or q['H'] > self.pieces[best]['H']:
                    best = j
        return best

    def make_walls(self):
        """the parts, and the runs of facade that nothing stands in front of"""
        self.bids = {bi: k for k, bi in enumerate(sorted(self.chosen))}
        for idx, P in enumerate(self.pieces):
            if P['b'] not in self.chosen or P['floors'] <= 0:
                continue
            st = self.styles[P['b']]
            H = P['H']
            poly = P['poly']
            n = len(poly)
            eaves, bare = [], []
            for i in range(n):
                a = poly[i]
                b = poly[(i + 1) % n]
                dx, dy = b[0] - a[0], b[1] - a[1]
                L = math.hypot(dx, dy)
                ux, uy = dx / L, dy / L
                nx, ny = uy, -ux  # outward (polygon is CCW)
                ns = max(1, int(L / STEP))
                cls = []
                for k in range(ns):
                    t = (k + 0.5) / ns
                    px, py = a[0] + dx * t + nx * OFF, a[1] + dy * t + ny * OFF
                    j = self.lookup((px, py), idx)
                    if j is None:
                        cls.append(('open', 0, 0))
                    else:
                        Q = self.pieces[j]
                        same = Q['b'] == P['b']
                        qh = round(self.over(j, P['b']), 2)
                        if Q['floors'] <= 0 or qh < 0.3:
                            cls.append(('patio' if same else 'open', 0, 0))
                        elif qh >= H - 0.3:
                            cls.append(('covered', qh, 0))
                        else:
                            ff = (
                                Q['floors']
                                if same
                                else 1 + max(0, math.ceil((qh - st['ground_h'] - 0.3) / st['upper_h']))
                            )
                            cls.append(('same' if same else 'other', qh, ff))
                # runs
                runs = []
                for k, c in enumerate(cls):
                    if runs and runs[-1][0] == c:
                        runs[-1][2] = k + 1
                    else:
                        runs.append([c, k, k + 1])
                exposed_len = 0
                for (kind, z0, nf), k0, k1 in runs:
                    t0, t1 = k0 / ns, k1 / ns
                    if kind == 'covered':
                        continue
                    seg_len = (t1 - t0) * L
                    if seg_len < 0.5:
                        continue
                    exposed_len += seg_len
                    # LEFT side must be outward -> walk the CCW edge backwards
                    s = (a[0] + dx * t1, a[1] + dy * t1)
                    e = (a[0] + dx * t0, a[1] + dy * t0)
                    self.segments.append(
                        {
                            'start': s,
                            'end': e,
                            'z0': z0,
                            'z1': H,
                            'floors': P['floors'],
                            'first_floor': 0 if z0 <= 0.01 else nf,
                            'windows': 1 if kind in ('open', 'patio', 'same') else 0,
                            'street': 1 if kind == 'open' and self.faces_street(s, e) else 0,
                            'bid': self.bids[P['b']],
                            'part': len(self.parts),
                            'edge': i,
                            'part_i': idx,
                        }
                    )
                eaves.append(1 if exposed_len > 0.6 * L else 0)
                bare.append(exposed_len / L)
            roof, more = 0, {}
            if P['rf']:  # the layout decided the roof
                rf = P['rf']
                roof, eaves = 1, list(rf['eaves'])
                more = {k: rf[k] for k in ('pitch', 'cap', 'over') if k in rf}
                if 'poly' in rf:
                    more.update(
                        roof_poly=[[x - self.cx, y - self.cy] for x, y in rf['poly']], roof_eave=rf['poly_eaves']
                    )
            P['out'] = len(self.parts)
            self.parts.append(
                {
                    'poly': poly,
                    'height': H,
                    'floors': P['floors'],
                    'eave': eaves,
                    'roof': roof,
                    'bid': self.bids[P['b']],
                    'role': P['role'],
                    'bare': bare,
                    'pitch': st.get('pitch', 24),
                    'cap': st.get('cap', 2.6),
                    'over': st.get('over', 0.45),
                    **({'top': P['paint']} if P.get('paint') is not None else {}),
                    **more,
                }
            )

    def stands_beside(self, ring, k, group):
        """what stands along an edge of a roof: shares of nothing, a lower part of the same building, a lower neighbour, something higher"""
        a, b = ring[k], ring[(k + 1) % len(ring)]
        L = math.dist(a, b)
        n = max(1, int(L / 0.5))
        c = {'open': 0, 'same': 0, 'other': 0, 'high': 0}
        P = self.pieces[group[0]]
        for i in range(n):
            t = (i + 0.5) / n
            q = a[0] + (b[0] - a[0]) * t + (b[1] - a[1]) / L * 0.25, a[1] + (b[1] - a[1]) * t - (b[0] - a[0]) / L * 0.25
            j = self.lookup(q, None)
            if j is None or j in group or self.pieces[j]['floors'] <= 0:
                c['open'] += 1 / n
            elif self.over(j, P['b']) > P['H'] - 0.3:
                c['high'] += 1 / n
            else:
                c['same' if self.pieces[j]['b'] == P['b'] else 'other'] += 1 / n
        return c

    def tiled(self, P: dict) -> str | None:
        """does the part get tiles or slates? The map wins over the style"""
        st = self.styles[P['b']]
        if P['rf'] or P['floors'] <= 0:
            return None
        shape = P['map'].get('roof_shape') or ''
        if shape == 'flat':
            return None
        return (shape or 'any') if shape or st['pitched'] else None

    def cover(self, group: list[int], shape: str) -> list[dict]:
        """the roof over parts of one building that end at the same height"""
        P = self.pieces[group[0]]
        st = self.styles[P['b']]
        H = P['H']
        G = unary_union([Polygon(self.pieces[i]['poly']).buffer(0.03, join_style='mitre') for i in group]).buffer(
            -0.03, join_style='mitre'
        )
        if not G.is_valid:  # two points a rounding step apart, crossed
            G = make_valid(G)
        rows = []
        for g in getattr(G, 'geoms', [G]):
            if g.geom_type != 'Polygon' or g.area < 9:
                continue
            rings = [clean(list(r.coords)[:-1]) for r in [g.exterior, *g.interiors]]
            rings = [r if (area(r) > 0) == (i == 0) else r[::-1] for i, r in enumerate(rings) if len(r) > 2]
            near = [[self.stands_beside(r, k, group) for k in range(len(r))] for r in rings]
            ev = [[int(c['open'] + c['same'] > 0.5) for c in q] for q in near]
            if not any(map(any, ev)):
                continue
            ev[0] = roofs.gable_edges(rings[0], ev[0], None if shape == 'any' else shape)
            if not any(map(any, ev)):
                continue
            o = st.get('over', 0.45)
            x0, y0, x1, y1 = g.bounds
            walls = [
                Polygon(q['poly'])
                for j, q in ((j, self.pieces[j]) for j in self.piece_grid.around(x0 - 1, y0 - 1, x1 + 1, y1 + 1))
                if j not in group
                and q['floors'] > 0
                and q['bbox'][0] < x1 + 1
                and q['bbox'][2] > x0 - 1
                and q['bbox'][1] < y1 + 1
                and q['bbox'][3] > y0 - 1
                and (q['b'] != P['b'] or q['H'] > H - 0.3)
            ]
            free = g.union(g.buffer(o + 0.1, join_style='mitre').difference(unary_union(walls))) if walls else None
            if free is not None and free.geom_type != 'Polygon':
                free = max(free.geoms, key=lambda q: q.area)
            cap = P['map'].get('cap') or max(st.get('cap', 0), 6.2)
            r = roofs.roof(
                rings, ev, st.get('pitch', 24), o, cap, 'mansard' if shape in ('mansard', 'gambrel') else shape, free
            )
            if not r:
                print('no roof for', P['ref'], round(g.area), 'm2')
                continue
            want = P['map'].get('roof_height')
            k = min(max(want / r['top'], 0.4), 5.0) if want and r['top'] > 0.3 else 1.0
            faces = [
                {
                    'poly': [[round(x, 3), round(y, 3), round(z * k + 0.06, 3)] for x, y, z in f['poly']],
                    'kind': f['kind'],
                }
                for f in r['faces']
            ]
            rows.append(
                {
                    'bid': self.bids[P['b']],
                    'parts': [self.pieces[i]['out'] for i in group],
                    'base': round(H, 3),
                    'mat': next(
                        (m for m in (roof_cover(self.pieces[i]) for i in group) if m is not None),
                        st.get('roof_mat', -1),
                    ),
                    'over': r['over'],
                    'top': round(r['top'] * k, 3),
                    'pitch': st.get('pitch', 24)
                    if k == 1
                    else round(math.degrees(math.atan(math.tan(math.radians(st.get('pitch', 24))) * k)), 1),
                    'eaves': [
                        [*r_[i], *r_[(i + 1) % len(r_)]]
                        for r_, w_ in zip(r['rings'], r['eaves'])
                        for i in range(len(r_))
                        if w_[i]
                    ],
                    'ends': [
                        [*r_[i], *r_[(i + 1) % len(r_)]]
                        for r_, w_ in zip(r['rings'], r['eaves'])
                        for i in range(len(r_))
                        if not w_[i]
                    ],
                    'faces': faces,
                }
            )
        return rows

    def make_roofs(self) -> None:
        """tiled roofs over any outline (scripts/roofs.py)"""
        groups = {}
        for i, P in enumerate(self.pieces):
            if 'out' in P and self.tiled(P):
                groups.setdefault((P['b'], round(P['H'], 1), self.tiled(P), P['role'], P.get('paint')), []).append(i)
        for key, group in groups.items():
            rows = self.cover(group, key[2])
            self.roofs += rows
            for i in group:  # a part is under one of the roofs or stays flat
                pt = self.parts[self.pieces[i]['out']]
                c = Polygon(pt['poly']).representative_point()
                mine_ = [
                    r
                    for r in rows
                    if any(Polygon([v[:2] for v in f['poly']]).buffer(0.01).contains(c) for f in r['faces'])
                ]
                if mine_:
                    pt.update(roof=1, planned=1, pitch=mine_[0]['pitch'], over=mine_[0]['over'], cap=9)
                    for k in range(len(pt['poly'])):
                        a, b = pt['poly'][k], pt['poly'][(k + 1) % len(pt['poly'])]
                        m = Point((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
                        t = math.atan2(b[1] - a[1], b[0] - a[0])
                        pt['eave'][k] = int(
                            any(
                                LineString([e[:2], e[2:]]).distance(m) < 0.25
                                and abs(math.sin(math.atan2(e[3] - e[1], e[2] - e[0]) - t)) < 0.15
                                for e in mine_[0]['eaves']
                            )
                        )

    def street_name(self, s: tuple[float, float], e: tuple[float, float]) -> str:
        """name of the closest street, shortened like on the tiles: CALLE PUERTO -> C/ PUERTO"""
        m = ((s[0] + e[0]) / 2, (s[1] + e[1]) / 2)
        close = [(_pseg(m, a, b), n) for a, b, n in self.street_grid.at(*m, 25.0) if n]
        n = min(close)[1].upper() if close and min(close)[0] < 25 else ''
        if self.look.get('lang', 'es') != 'es':
            return n[:24]
        for a, b in (('CALLE ', 'C/ '), ('PLAZA ', 'PL. '), ('AVENIDA ', 'AV. '), ('PASAJE ', 'PJE. ')):
            n = n.replace(a, b)
        return n if len(n) < 26 else n[:25].rsplit(' ', 1)[0]

    def inner_corner(self, g: dict, p: tuple[float, float], tol: float = 0.45) -> int:
        """does another exposed wall come out of the facade run g next to its end p (concave corner)?"""
        L = math.dist(g['start'], g['end'])
        n = (-(g['end'][1] - g['start'][1]) / L, (g['end'][0] - g['start'][0]) / L)
        for h, a, b in self.end_grid.at(*p, tol):
            if h is g or h['z1'] < g['z0'] + 0.5 or h['z0'] > g['z1'] - 0.5:
                continue
            if math.dist(a, p) < tol and ((b[0] - a[0]) * n[0] + (b[1] - a[1]) * n[1]) > 0.3 * math.dist(a, b):
                return 1
        # a wall of a neighbour (covered or party wall) in front of the end counts too
        d = ((g['end'][0] - g['start'][0]) / L, (g['end'][1] - g['start'][1]) / L)
        s = -1 if p is g['start'] else 1
        q = (p[0] + n[0] * 0.5 + d[0] * s * 0.3, p[1] + n[1] * 0.5 + d[1] * s * 0.3)
        j = self.lookup(q, g['part_i'])
        return 1 if j is not None and self.pieces[j]['floors'] > g['first_floor'] else 0

    def on_roof(self, g: dict) -> int:
        """does the facade run rise out of a tiled roof (a lower part with a pitched roof right in front of it)?"""
        if g['z0'] < 0.5:
            return 0
        (ax, ay), (bx, by_) = g['start'], g['end']
        L = math.dist(g['start'], g['end'])
        for t in (0.2, 0.5, 0.8):
            q = (ax + (bx - ax) * t - (by_ - ay) / L * 0.4, ay + (by_ - ay) * t + (bx - ax) / L * 0.4)
            if any(
                p['roof'] and abs(p['height'] - g['z0']) < 1.2 and inside(q, p['poly']) for p in self.part_grid.at(*q)
            ):
                return 1
        return 0

    def index_walls(self) -> None:
        """to find the walls and parts next to a place"""
        for g in self.segments:
            for a, b in ((g['start'], g['end']), (g['end'], g['start'])):
                self.end_grid.add((g, a, b), *a)
        for p in self.parts:
            self.part_grid.add(
                p,
                min(x for x, _ in p['poly']),
                min(y for _, y in p['poly']),
                max(x for x, _ in p['poly']),
                max(y for _, y in p['poly']),
            )
        self.style_of = {self.bids[bi]: st for bi, st in self.styles.items()}
        self.base_of = {self.bids[bi]: z for bi, z in self.base.items() if bi in self.bids}
        self.pavement_of = {self.bids[bi]: self.pavement(bi) for bi in self.styles}

    def dress_walls(self) -> None:
        """every window, door, moulding and ornament of the walls (scripts/facade.py)"""
        for si, g in enumerate(self.segments):
            (ax, ay), (bx, by_) = g['start'], g['end']
            L = math.dist(g['start'], g['end'])
            pt = self.parts[g['part']]
            run = {
                'sx': ax,
                'sy': ay,
                'dx': (bx - ax) / L,
                'dy': (by_ - ay) / L,
                'yaw': math.atan2(by_ - ay, bx - ax),
                'L': L,
                'z0': g['z0'],
                'z1': g['z1'],
                'floors': g['floors'],
                'ff': g['first_floor'],
                'win': g['windows'],
                'street': g['street'],
                'bid': g['bid'],
                'roof': pt['roof'],
                'eave': pt['eave'][g['edge']],
                'gable': 1 - pt['eave'][g['edge']] if pt['roof'] else 0,
                'seg': si,
                'on_roof': self.on_roof(g),
                'pitch': pt['pitch'],
                'cap': pt['cap'],
                'over': pt['over'],
                'part_role': pt['role'],
                'poly': pt['poly'],
                'gz': [
                    round(z + self.pavement_of[g['bid']] - self.base_of[g['bid']], 3)
                    for z in self.along(g['start'], g['end'])
                ]
                if self.ground and g['z0'] <= 0.01 and g['bid'] in self.base_of
                else None,
                'in_s': self.inner_corner(g, g['start']),
                'in_e': self.inner_corner(g, g['end']),
            }
            st = self.style_of[g['bid']]
            f = facing(g['start'], g['end'], st)
            run['front'] = run['street'] if f is None else f
            t = (
                (st['door'][0] - self.cx - ax) * run['dx'] + (st['door'][1] - self.cy - ay) * run['dy']
                if 'door' in st
                else L / 2
            )
            run['door_u'] = t if 0.5 < t < L - 0.5 else None
            if st['family'] in facade.families.RUN and (
                run['on_roof'] or (run['z0'] > 0.1 and st['family'] in facade.families.GABLE)
            ):
                run['win'] = 0  # (behind the roof of a lower part)
            self.facades.run(run, st, self.street_name(g['start'], g['end']) or st['street'])

    def dress_roofs(self):
        """gables, terraces, domes, chimneys"""
        for i, pt in enumerate(self.parts):
            st = self.style_of[pt['bid']]
            if pt['roof'] and not pt.get('planned') and st['family'] in facade.families.RUN:  # gables, whole edges
                R, E = pt.get('roof_poly', pt['poly']), pt.get('roof_eave', pt['eave'])
                for k, e in enumerate(E):
                    b, a = R[k], R[(k + 1) % len(R)]
                    L = math.dist(a, b)
                    m = ((a[0] + b[0]) / 2 - (b[1] - a[1]) / L * 0.3, (a[1] + b[1]) / 2 + (b[0] - a[0]) / L * 0.3)
                    if not e and not any(
                        q['height'] > pt['height'] - 0.1 and inside(m, q['poly']) for q in self.part_grid.at(*m)
                    ):
                        self.facades.edge(
                            {
                                'sx': a[0],
                                'sy': a[1],
                                'dx': (b[0] - a[0]) / L,
                                'dy': (b[1] - a[1]) / L,
                                'yaw': math.atan2(b[1] - a[1], b[0] - a[0]),
                                'L': L,
                                'z1': pt['height'],
                                'pitch': pt['pitch'],
                                'over': pt['over'],
                                'bid': pt['bid'],
                                'seg': 1000 + i * 8 + k,
                            },
                            st,
                        )
            if not pt['roof']:
                if self.style_of[pt['bid']]['family'] not in landmarks.FAMILIES and pt['role'] != 'tower':
                    self.facades.roof(pt['poly'], pt['height'], self.style_of[pt['bid']], pt['bid'])
        for bid, st in self.style_of.items():
            if st.get('tops') or st.get('spires'):
                self.facades.tops(st, bid, (self.cx, self.cy), lambda x, y: self.pieces[self.lookup((x, y), None)]['H'])
        for i, r in enumerate(self.roofs):
            st = self.style_of[r['bid']]
            self.facades.on_tiles(r, st, i)
            if st['family'] in facade.families.RUN:
                for ax, ay, bx, by_ in r['ends']:  # the gables of a simple roof: a slope on both sides
                    L = math.dist((ax, ay), (bx, by_))
                    u = (bx - ax) / L, (by_ - ay) / L

                    def side(x, y):
                        return any(
                            min(math.dist((x, y), e[:2]), math.dist((x, y), e[2:])) < 0.3
                            and abs((e[2] - e[0]) * u[0] + (e[3] - e[1]) * u[1]) < 0.12 * math.dist(e[:2], e[2:])
                            for e in r['eaves']
                        )

                    q = ((ax + bx) / 2 + u[1] * 0.3, (ay + by_) / 2 - u[0] * 0.3)
                    if (
                        side(ax, ay)
                        and side(bx, by_)
                        and L / 2 * math.tan(math.radians(r['pitch'])) < r['top'] + 0.1
                        and self.lookup(q, None) is None
                    ):
                        self.facades.edge(
                            {
                                'sx': bx,
                                'sy': by_,
                                'dx': -u[0],
                                'dy': -u[1],
                                'yaw': math.atan2(-u[1], -u[0]),
                                'L': L,
                                'z1': r['base'],
                                'pitch': r['pitch'],
                                'over': r['over'],
                                'bid': r['bid'],
                                'seg': 90000 + i,
                            },
                            st,
                        )

    def buildings(self) -> list[dict]:
        """the looks of every building, with its number"""
        bl_out = []
        for bi in sorted(self.chosen):
            st = dict(self.styles[bi])
            st['bid'] = self.bids[bi]
            bl_out.append(st)
        return bl_out

    def result(self) -> dict:
        """the plan, as blender/build.py and prep_site.py read it"""
        return {
            'center_utm': [self.cx, self.cy],
            'site_box': self.site_box,
            'site_cells': self.site_cells,
            'crs': self.source.get('crs', 'EPSG:25830'),
            'style': self.preset,
            'parts': self.parts,
            'roofs': self.roofs,
            'roof_paint': self.roof_paint,
            'segments': self.segments,
            'buildings': self.buildings(),
            'openings': self.facades.openings,
            'trims': self.facades.trims,
            'decor': self.facades.decor,
            'shops': self.facades.shops,
        }

    def summary(self) -> Iterator[str]:
        """what was planned, for the log"""
        f, bases = self.facades, self.base.values()
        yield f'facades: {len(f.openings)} openings, {len(f.trims)} mouldings, {len(f.decor)} pieces of {len({d["k"] for d in f.decor})} kinds'
        yield f'roofs {len(self.roofs)}, faces {sum(len(r["faces"]) for r in self.roofs)}, bases ' + (
            f'{min(bases):.1f}..{max(bases):.1f}' if bases else '-'
        )
        yield f'buildings {len(self.chosen)}, parts {len(self.parts)}, pitched {sum(p["roof"] for p in self.parts)}, segments {len(self.segments)}, with windows {sum(s["windows"] for s in self.segments)}'


def options(argv: list[str]) -> tuple:
    """the command line -> (arguments, Options)"""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('source')
    p.add_argument('radius', type=float)
    p.add_argument('out')
    p.add_argument('offset', type=float, nargs='*', default=[0.0, 0.0])
    p.add_argument('--osm')
    p.add_argument('--ring', type=float, default=25.0)
    p.add_argument('--block', type=float, default=0.0)
    p.add_argument('--middle', type=float, default=0.0)
    p.add_argument('--dem')
    p.add_argument('--style')
    p.add_argument('--zones')
    a = p.parse_args(argv)
    if len(a.offset) != 2:
        p.error('the offset has two numbers')
    preset = layout.load_style(a.style) if a.style else {}
    zones = style_map.StyleMap.load(a.zones, preset.get('name')) if a.zones else None
    return a, Options(a.radius, tuple(a.offset), a.ring, a.block, a.middle, a.dem, preset, zones)


def main() -> None:
    a, o = options(sys.argv[1:])
    planner = TownPlanner(read_json(a.source), read_json(a.osm) if a.osm else {}, o)
    write_json(a.out, plans.check(planner.run(), plans.TownPlan, 'the plan of the buildings'), indent=1)
    print(*planner.summary(), sep='\n')


if __name__ == '__main__':
    main()
