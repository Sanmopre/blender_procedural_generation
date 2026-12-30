"""Keeps the planned pieces out of each other. The planners (scripts/facade.py, street_life.py) place things by rule;
here, with the real meshes at hand, every piece is tested triangle by triangle against its neighbours:

  * structure (balconies, window frames, shop fronts, mouldings...) never moves;
  * loose pieces (plants, laundry, signs, lamps, awnings, parasols...) are placed one by one, most important first. One
    that would cut through something already there is shifted a little, then shrunk, and left out if nothing works.

Pieces that are made to touch (a pane in its frame, a flower box on its sill) are listed in FITS.
"""

from __future__ import annotations

from typing import Any
from collections.abc import Iterator
from typing import TYPE_CHECKING

import math, collections
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

if TYPE_CHECKING:
    import bpy


# loose pieces, in the order in which they claim their place, with the moves that are tried (metres: along the wall,
# outwards, up) and the scales. Street pieces: see STREET
SHIFT = [(0, 0, 0)]
SIDE = [
    (0, 0, 0),
    (0.12, 0, 0),
    (-0.12, 0, 0),
    (0.25, 0, 0),
    (-0.25, 0, 0),
    (0.4, 0, 0),
    (-0.4, 0, 0),
    (0.6, 0, 0),
    (-0.6, 0, 0),
]
UPDOWN = [(x, 0, z) for z in (0, -0.2, 0.2, -0.4) for x in (0, 0.15, -0.15, 0.3, -0.3, 0.5, -0.5)]
OUT = [(0, y, z) for y in (0, 0.05, 0.1, 0.16) for z in (0, -0.06, 0.06, -0.14)]  # mounted in front of a moulding
OUTDOWN = [(x, y, z) for y in (0.06, 0.12) for z in (0, -0.25, 0.25) for x in (0, 0.2, -0.2, 0.45, -0.45)]
POT = [(x, y, 0) for y in (0, -0.05, 0.05) for x in (0, -0.08, 0.08, -0.16, 0.16, -0.26, 0.26, 0.4, -0.4)]
LOOSE = collections.OrderedDict(
    [
        ('awning', (OUT, (1, 0.92))),
        ('shop_awning', (OUT, (1, 0.92))),
        ('downpipe', (SIDE, (1,))),
        ('blade_sign', (UPDOWN + OUTDOWN, (1,))),
        ('shop_blade', (UPDOWN + OUTDOWN, (1,))),
        ('hanging_basket', (UPDOWN + OUTDOWN, (1, 0.85))),
        ('urn', (SHIFT, (1,))),
        ('flag', (UPDOWN, (1, 0.8))),
        ('lantern', (UPDOWN + OUTDOWN, (1, 0.8))),
        ('plate', (UPDOWN, (1, 0.8))),
        ('giant_order', (SHIFT, (1,))),
        ('lettering', (UPDOWN, (1, 0.8))),
        ('pilaster', (SHIFT, (1,))),
        ('medallion', (SIDE, (1, 0.8))),
        ('meterbox', (SIDE, (1,))),
        ('box_flowers', (SHIFT, (1,))),
        ('aircon', (UPDOWN, (1, 0.8))),
        ('laundry', (UPDOWN, (1,))),
        ('dish', (UPDOWN, (1, 0.75))),
        ('wallpot', (UPDOWN, (1, 0.8))),
        ('ivy', (SIDE, (1, 0.8, 0.6))),
        ('model:security_camera_01', (UPDOWN + OUTDOWN, (1,))),
        ('model:lion_head', (SIDE, (1, 0.8))),
        ('vent', (UPDOWN, (1,))),
        ('pot_plant', (POT, (1, 0.8, 0.62, 0.48))),
        ('model', (POT, (1, 0.8, 0.62, 0.48))),
        ('graffito', (SHIFT, (1,))),
        ('bills', (SHIFT, (1,))),
        ('notice', (SHIFT, (1,))),
    ]
)
ROUND = [(0, 0, 0)] + [
    (r * math.cos(a), r * math.sin(a), 0) for r in (0.4, 0.8, 1.3) for a in (0, 0.79, 1.57, 2.36, 3.14, 3.93, 4.71, 5.5)
]
NUDGE = [
    (0, 0, 0),
    (0.08, 0, 0),
    (-0.08, 0, 0),
    (0, 0.06, 0),
]  # clutter stays where it was planned: a lane or a door may be close
WIRE = [(0, y, z) for z in (0, 0.3, -0.2, 0.6) for y in (0, 0.3, -0.3)]
STREET = collections.OrderedDict(
    [
        ('street_tree', (SHIFT, (1, 0.94, 0.88, 0.80))),
        ('tree', (ROUND, (1, 0.88, 0.76, 0.64))),
        ('car', (SIDE, (1,))),
        ('shrub', (ROUND, (1, 0.8, 0.6))),
        ('park_bench', (ROUND, (1,))),
        ('food_truck', (SIDE, (1,))),
        (
            'model',
            (
                [(0, 0, 0)]
                + [(r * math.cos(a), r * math.sin(a), 0) for r in (0.3, 0.6, 1.0) for a in (0, 1.57, 3.14, 4.71)],
                (1,),
            ),
        ),
        (
            'cafe_set',
            (
                [(0, 0, 0)]
                + [(r * math.cos(a), r * math.sin(a), 0) for r in (0.3, 0.6) for a in (0, 1.57, 3.14, 4.71)],
                (1,),
            ),
        ),
        ('shop_stand', ([(0, y, 0) for y in (0, 0.05, 0.12)] + [(x, 0.02, 0) for x in (-0.15, 0.15)], (1, 0.9))),
        ('advert', (SIDE, (1,))),
        ('planter', (SIDE, (1, 0.85))),
        ('parasol', ([(0, 0, 0)] + [(x, y, 0) for x in (-0.2, 0.2) for y in (-0.2, 0.2)], (1, 0.9, 0.8))),
        *(
            (k, (SHIFT, (1,)))
            for k in (
                'trench',
                'pit_edge',
                'works_fence',
                'sand_heap',
                'stones',
                'works_sign',
                'cone',
                'scaffold',
                'skip',
                'toilet',
                'poster_column',
                'utility_pole',
                'pole_wires',
            )
        ),
        *(
            (k, (NUDGE, (1,)))
            for k in ('bicycle', 'moped', 'kick_scooter', 'parcels', 'bottle_crates', 'kegs', 'gas_bottles')
        ),
        ('cable_span', (WIRE, (1,))),
        ('sitter', (SHIFT, (1,))),
        ('person', (ROUND, (1,))),
        ('sail', ([(0, y, z) for z in (0, 0.5, -0.5, 1.0, 1.6) for y in (0, 0.8, -0.8)], (1, 0.9, 0.8, 0.7))),
        ('bulbs', ([(0, y, z) for z in (0, 0.4, -0.4, 0.9, 1.4) for y in (0, 0.8, -0.8)], (1, 0.94, 0.86, 0.78))),
        ('garland', ([(0, y, z) for z in (0, 0.4, -0.4, 0.9, 1.4) for y in (0, 0.8, -0.8)], (1, 0.94, 0.86, 0.78))),
    ]
)
# fixed pieces that give way when two of them meet (inner corners, crossing roofs), first to go first. When two
# windows or balconies meet, the whole second opening goes, with its hole in the wall and what stands on it
YIELD = (
    'velux',
    'roof_aerial',
    'roof_stack',
    'dormer',
    'wall_lamp',
    'slat_panel',
    'joist_end',
    'glass_rail',
    'tile_coping',
    'gutter',
    'door_hood',
    'wall_fan',
    'light_band',
    'roof_garden',
    'sunbeds',
    'hvac',
    'terrace_set',
    'gable_window',
    'canopy',
    'wall_sign',
    'clothesline',
    'solar',
    'antenna',
    'skylight',
    'blind',
    'shutters',
    'sill',
    'surround',
    'hood',
    'dentils',
    'modillion',
    'urn',
    'quoins',
    'balustrade',
    'eave',
)
FLAT = {
    'grime',
    'weather',
    'weed',
    'grate',
    'cover',
    'tree_pit',
    'pane',
    'sea',
    'surf',
    'shop_room',
}  # lie on a surface, nothing to hit
FITS = {
    frozenset(p)
    for p in (
        ('box_flowers', 'sill'),
        ('box_flowers', 'surround'),
        ('blind', 'frame'),
        ('dentils', 'dentils'),
        ('modillion', 'modillion'),
        ('quoins', 'quoins'),
        ('eave', 'eave'),
        ('balustrade', 'balustrade'),
        ('balustrade', 'urn'),
        ('pilaster', 'trim'),
        ('downpipe', 'trim'),
    )
}
FITS |= {
    frozenset(p)
    for p in (
        ('sitter', 'model:outdoor_table_chair_set_01'),
        ('sitter', 'cafe_set'),
        ('sitter', 'prop:1'),
        ('sitter', 'sitter'),
    )
}  # on their seats
# families of pieces that join, lap or grow into each other
for _g in (
    ('curtain', 'lobby', 'corner_post', 'crown', 'canopy', 'wall_sign'),
    (
        'rake',
        'gutter',
        'quoins',
        'gable_window',
        'gable_frame',
        'buttress',
        'timber_bay',
        'downpipe',
        'clock',
        'louvre',
        'stained',
    ),
    (
        'timber_bay',
        'joist_end',
        'gable_frame',
        'frame',
        'sill',
        'box_flowers',
        'surround',
        'door',
        'quoins',
        'shop_front',
        'shop_sign',
        'gable_window',
    ),
    ('lintel', 'frame', 'door_hood', 'plank_door', 'quoins', 'surround', 'sill', 'shutters'),
    ('fire_escape', 'frame', 'sill', 'surround'),
    ('stained', 'surround'),
    ('bell', 'surround'),
    ('bell', 'louvre'),
    ('church_portal', 'church_door', 'surround', 'oculus', 'entablature'),
    ('hall_window', 'surround'),
    ('fronton', 'balustrade', 'lettering', 'urn'),
    ('dome', 'chapitel', 'monitor', 'espadana', 'eave'),
    ('louvre', 'surround'),
    ('church_door', 'surround'),
    ('barn_door', 'surround'),
    ('terrace', 'frame'),
    ('house_door', 'porch'),
    ('sawtooth', 'sawtooth'),
    ('light_band', 'light_band'),
    ('glass_rail', 'glass_rail'),
    ('dock', 'wall_lamp'),
    ('tile_coping', 'tile_coping'),
    ('trench', 'pit_edge'),
    ('works_fence', 'works_fence'),
    ('utility_pole', 'pole_wires', 'cable_span'),
    ('bicycle', 'prop:8'),
    (
        'board_fence',
        'picket',
        'hedge',
        'drystone',
        'post_rail',
        'chainlink',
        'gate_post',
        'kerb_seat',
        'sea_wall',
        'beach_steps',
    ),
    ('tree', 'street_tree', 'shrub', 'hedge', 'flower_bed'),
    ('container', 'container'),
    ('pipe_rack', 'silo'),
):
    FITS |= {frozenset((a, b)) for a in _g for b in _g}


def kind(spec: str) -> str:
    n = spec.partition('|')[0]
    if n == 'model':
        import json

        m = json.loads(spec.partition('|')[2])['n']
        return 'model:' + m
    return n


class Space:
    CELL = 2.0

    def __init__(self) -> None:
        self.shape, self.cells, self.items, self.trees = {}, collections.defaultdict(list), [], {}

    def geo(self, spec: str, me: bpy.types.Mesh) -> tuple[list, list[tuple]]:
        if spec not in self.shape:
            me.calc_loop_triangles()
            vs = [v.co.copy() for v in me.vertices]
            self.shape[spec] = (vs, [tuple(t.vertices) for t in me.loop_triangles])
        return self.shape[spec]

    def world(self, vs: list, m: Any) -> tuple[list, list[float], list[float]]:
        w = [m @ v for v in vs]
        return w, [min(v[a] for v in w) for a in range(3)], [max(v[a] for v in w) for a in range(3)]

    def keys(self, lo: list[float], hi: list[float]) -> Iterator[tuple[int, ...]]:
        C = self.CELL
        for x in range(math.floor(lo[0] / C), math.floor(hi[0] / C) + 1):
            for y in range(math.floor(lo[1] / C), math.floor(hi[1] / C) + 1):
                for z in range(math.floor(lo[2] / C), math.floor(hi[2] / C) + 1):
                    yield x, y, z

    def add(self, k: str, vs: list, fs: list, m: Any, tag: tuple | None = None) -> int:
        w, lo, hi = self.world(vs, m)
        i = len(self.items)
        self.items.append((k, w, fs, lo, hi, tag))
        for c in self.keys(lo, hi):
            self.cells[c].append(i)
        return i

    def remove(self, tag: tuple[int, float, float, float]) -> None:
        for i, it in enumerate(self.items):
            if it[5] == tag:
                self.items[i] = ('-', [], [], [1e9] * 3, [-1e9] * 3, None)

    def tree(self, i: int) -> Any:
        if i not in self.trees:
            self.trees[i] = BVHTree.FromPolygons(self.items[i][1], self.items[i][2])
        return self.trees[i]

    def hits(
        self,
        k: str,
        vs: list,
        fs: list,
        m: Any,
        tag: tuple | None = None,
        skip: float | None = None,
        first: bool = True,
    ) -> list[str]:
        """kinds of the pieces that this one would cut"""
        w, lo, hi = self.world(vs, m)
        seen, t, out = set(), None, []
        for c in self.keys(lo, hi):
            for i in self.cells.get(c, ()):
                if i in seen or i == skip:
                    continue
                seen.add(i)
                k2, _, _, l2, h2, tag2 = self.items[i]
                if any(hi[a] <= l2[a] or h2[a] <= lo[a] for a in range(3)) or frozenset((k, k2)) in FITS:
                    continue
                if tag is not None and tag == tag2:
                    continue
                t = t or BVHTree.FromPolygons(w, fs)
                if t.overlap(self.tree(i)):
                    out.append(k2)
                    if first:
                        return out
        return out


# street furniture that comes from node kits or imported lamps: (half length, half width, height) boxes; the wall
# lantern (6) sticks out of the wall along +X
PROP_BOX = {
    1: (0.9, 0.35, 0.9),
    2: (0.25, 0.25, 1.0),
    3: (0.09, 0.09, 0.85),
    4: (0.3, 0.3, 1.1),
    5: (0.24, 0.24, 3.9),
    6: (0.42, 0.2, 0.95),
    7: (0.8, 0.7, 1.7),
    8: (1.5, 0.4, 0.85),
    9: (0.3, 0.06, 2.6),
    10: (0.65, 0.35, 0.8),
    12: (0.2, 0.2, 1.6),
}


def settle_props(props, space, log=print):
    """moves the furniture of the streets out of what stands there already, or leaves it out -> what is left"""
    out, moved, gone = [], 0, 0
    for p in props:
        a, b, h = PROP_BOX.get(p['k'], (0.3, 0.3, 1.0))
        x0 = 0.03 if p['k'] == 6 else -a
        x1 = 2 * a if p['k'] == 6 else a
        vs = [Vector((x, y, z)) for z in (0.05, h) for y in (-b, b) for x in (x0, x1)]
        fs = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
        tries = [(0, 0, 0)]
        if p['k'] == 6:
            tries = [(0, y, z) for z in (0, 0.5, -0.4, 1.0) for y in (0, 0.4, -0.4, 0.8, -0.8, 1.3, -1.3, 1.8, -1.8)]
        else:
            tries += [(r * math.cos(q), r * math.sin(q), 0) for r in (0.5, 1.0) for q in (0, 1.57, 3.14, 4.71)]
        for n, d in enumerate(tries):
            m = matrix((p['x'], p['y'], p['z']), p['yaw'], (p['s'],) * 3, d)
            if not space.hits(f'prop:{p["k"]}', vs, fs, m):
                space.add(f'prop:{p["k"]}', vs, fs, m)
                q = m @ Vector((0, 0, 0))
                out.append({**p, 'x': round(q.x, 3), 'y': round(q.y, 3), 'z': round(q.z, 3)})
                moved += n > 0
                break
        else:
            gone += 1
    log(f'collisions furniture: {len(out)} kept ({moved} moved) {gone} removed')
    return out


def matrix(p: Any, yaw: float, s: tuple[float, ...] | list, d: tuple[float, ...] = (0, 0, 0), q: float = 1.0) -> Any:
    return (
        Matrix.Translation(p)
        @ Matrix.Rotation(yaw, 4, 'Z')
        @ Matrix.Translation(d)
        @ Matrix.Diagonal((s[0] * q, s[1] * q, s[2] * q, 1))
    )


def rule(table: dict, k: str) -> tuple[list, tuple] | None:
    return table.get(k) or table.get(k.partition(':')[0])


def rank(table: dict, k: str) -> int:
    keys = list(table)
    return keys.index(k) if k in table else keys.index(k.partition(':')[0])


def settle(rows, mesh_of, table, space, base=lambda r: 0.0, log=print, name='', openings=None):
    """moves, shrinks or drops the loose rows; returns the rows that stay. openings: cut rows, edited in place when an
    opening has to go"""
    fixed, loose = [], []
    for r in rows:
        k = kind(r['k'])
        if k in FLAT:
            continue
        (loose if rule(table, k) else fixed).append((k, r))

    def place(r, d=(0, 0, 0), q=1.0):
        return matrix(Vector((r['p'][0], r['p'][1], r['p'][2] + base(r))), r['yaw'], r['s'], d, q)

    def tag(r):
        return (r.get('bid'), *r['p'])

    dropped, holes = collections.Counter(), {}
    for k, r in sorted(
        fixed, key=lambda e: YIELD[::-1].index(e[0]) + 1 if e[0] in YIELD else 0
    ):  # the solid ones first
        geo, m = space.geo(r['k'], mesh_of(r['k'])), place(r)
        if tag(r) in holes:
            continue
        if [h for h in space.hits(k, *geo, m, tag(r), first=False) if h != 'trim']:
            dropped[k] += 1
            r['drop'] = True
            if k not in YIELD and openings is not None:
                holes[tag(r)] = r
                space.remove(tag(r))
            continue
        space.add(k, *geo, m, tag=tag(r))
    if holes:

        def near(r):
            return any(
                h['bid'] == r['bid'] and math.dist(h['p'][:2], r['p'][:2]) < 1.3 and -0.4 < r['p'][2] - h['p'][2] < 2.9
                for h in holes.values()
            )

        loose = [(k, r) for k, r in loose if not near(r)]
        rows = [r for r in rows if tag(r) not in holes and not (rule(table, kind(r['k'])) and near(r))]
        if openings is not None:
            openings[:] = [r for r in openings if tag(r) not in holes]
    rows = [r for r in rows if not r.get('drop')]
    if dropped:
        log(
            f'collisions {name}: fixed pieces that gave way: '
            + ', '.join(f'{k} {n}' for k, n in dropped.most_common())
            + f'; {len(holes)} openings closed'
        )
    why = collections.Counter()
    gone, stat = set(), collections.defaultdict(lambda: [0, 0, 0])
    for k, r in sorted(loose, key=lambda e: rank(table, e[0])):
        shifts, scales = rule(table, k)
        vs, fs = space.geo(r['k'], mesh_of(r['k']))
        for n, (q, d) in enumerate((q, d) for q in scales for d in shifts):
            m = place(r, d, q)
            if not space.hits(k, vs, fs, m):
                if n:
                    c, s = math.cos(r['yaw']), math.sin(r['yaw'])
                    r['p'] = [
                        round(r['p'][0] + d[0] * c - d[1] * s, 4),
                        round(r['p'][1] + d[0] * s + d[1] * c, 4),
                        round(r['p'][2] + d[2], 4),
                    ]
                    r['s'] = [round(v * q, 4) for v in r['s']]
                    stat[k][1] += 1
                space.add(k, vs, fs, place(r))
                stat[k][0] += 1
                break
        else:
            gone.add(id(r))
            stat[k][2] += 1
            why[k, space.hits(k, vs, fs, place(r))[0]] += 1
    log(
        f'collisions {name}: '
        + ', '.join(f'{k} {a} kept ({b} moved) {c} removed' for k, (a, b, c) in sorted(stat.items()))
    )
    if why:
        log('  removed because of: ' + ', '.join(f'{a} / {b} {n}' for (a, b), n in why.most_common(12)))
    return [r for r in rows if id(r) not in gone]


def audit(space: Space) -> dict:
    """counts the pairs of pieces that still cut each other, by kind (mouldings run through the pieces on purpose)"""
    pairs = collections.Counter()
    for i, (k, w, fs, _lo, _hi, tag) in enumerate(space.items):
        if k in ('trim', '-'):
            continue
        for k2 in space.hits(k, w, fs, Matrix.Identity(4), tag, skip=i, first=False):
            if k2 != 'trim':
                pairs[tuple(sorted((k, k2)))] += 1
    return {p: n // 2 for p, n in pairs.most_common()}
