"""What scripts/layout.py builds a style from: two crossing streets and what stands on their four corners.

The "layout" part of styles/<name>.json:
  size        [width, depth] of the piece of town, metres
  streets     {"x": {...}, "y": {...}}  w: distance between the building lines, type / name / tags as in OpenStreetMap
  corners     {"ne", "nw", "sw", "se"}  each with any of these, in metres from the corner of the two building lines
                buildings  [{parts: [[u0, v0, u1, v1, floors, {role, axis, pitch, cap, over}]], ...style of the building}]
                           u runs along street x, v along street y, both away from the crossing
                house, cottage   a family house or a village cottage with its garden (functions below)
                surfaces   [{cls, box: [u0, v0, u1, v1]} or {cls, line: [[u, v]...], w}]
                things     [{kit, at: [u, v], yaw (degrees, 0 = its front looks north), up, s, ...parameters}]
                trees      [{box, species, step, keep, s}]
                fences     [{kit, pts, L, ...}]
                square     [u0, v0, u1, v1], paved like the pedestrian streets
  things, surfaces, trees, fences   the same in world coordinates
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import math
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

if TYPE_CHECKING:
    from layout import Layout


SIDE = {'ne': (1, 1), 'nw': (-1, 1), 'sw': (-1, -1), 'se': (1, -1)}
AXIS = {'x': 0.0, 'y': math.pi / 2}
HOUSE_WALLS = [12, 13, 14, 15, 16, 17, 12, 25]
CARS = ['hatch', 'sedan', 'suv', 'estate', 'hatch', 'suv']


class Frame:
    """local axes of one lot: u along the street, v towards it"""

    def __init__(self, x: float, y: float, front: float) -> None:
        self.x, self.y, self.front = x, y, front  # front: direction (radians) that looks at the street
        self.vx, self.vy = math.cos(front), math.sin(front)
        self.ux, self.uy = -self.vy, self.vx  # +u = to the left of somebody leaving the house
        self.yaw = front - math.pi / 2  # kits: +Y outward

    def at(self, u: float, v: float) -> tuple[float, float]:
        return self.x + self.ux * u + self.vx * v, self.y + self.uy * u + self.vy * v

    def rect(self, u0: float, u1: float, v0: float, v1: float) -> Polygon:
        return Polygon([self.at(u0, v0), self.at(u1, v0), self.at(u1, v1), self.at(u0, v1)])


class Corner:
    """one of the four corners: u, v -> world"""

    def __init__(self, sx: float, sy: float, hx: float, hy: float) -> None:
        self.sx, self.sy, self.hx, self.hy = sx, sy, hx, hy  # hx, hy: half widths of the streets y and x

    def at(self, u: float, v: float) -> tuple[float, float]:
        return self.sx * (self.hx + u), self.sy * (self.hy + v)

    def box(self, u0: float, v0: float, u1: float, v1: float) -> Polygon:
        a, b = self.at(u0, v0), self.at(u1, v1)
        return box(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))


class World(Corner):
    def __init__(self) -> None:
        super().__init__(1, 1, 0, 0)


def crossing(L: Layout) -> None:
    """a crossing of two streets with four corners, as styles/*.json describe it"""
    p = L.p
    X, Y = L.box[2], L.box[3]
    relief = p.get('relief', 0)
    if relief == 'beach':  # flat town, a step down to the sand, a slope into the water
        sh = p['shore']
        L.height = lambda x, y: (
            0.0
            if y > -5.5
            else -0.80 + min(0, (y + 9) * 0.065)
            if y > sh
            else max(-3.4, -0.80 + (sh + 9) * 0.065 + (y - sh) * 0.22)
        )
    elif relief:
        L.height = lambda x, y: relief * (0.5 + 0.5 * math.sin(x / 34 + 0.5) * math.cos(y / 30 - 0.2))
    sx, sy = p['streets']['x'], p['streets']['y']
    bend = p.get('bend', 0)  # old lanes are not quite straight
    lines = {
        'x': [(-X, bend), (-X / 2, bend * 0.2), (0, 0), (X / 2, -bend * 0.3), (X, bend * 0.5)]
        if bend
        else [(-X, 0), (0, 0), (X, 0)],
        'y': [(-bend, -Y), (0, -Y / 2), (0, 0), (bend * 0.4, Y / 2), (bend * 0.6, Y)]
        if bend
        else [(0, -Y), (0, 0), (0, Y)],
    }
    for k, s in (('x', sx), ('y', sy)):
        L.road(
            [q for q in lines[k] if s.get('half') != 'n' or q[1] > -0.01],
            s.get('type', 'residential'),
            s.get('name', ''),
            **s.get('tags', {}),
        )
    for q in p.get('crossings', []):
        L.tag(*q, highway='crossing')
    if p.get('ground'):  # one surface under everything that is not street
        L.ground = p['ground']
    for name, (a, b) in SIDE.items():
        z = p['corners'].get(name)
        if z:
            fill(L, Corner(a, b, sy['w'] / 2, sx['w'] / 2), z)
    fill(L, World(), p)


def fill(L: Layout, c: Corner | World, z: dict) -> None:
    """one corner of it: square, houses, garden, field, car park..."""
    solid = []
    if 'square' in z:
        L.ways.append(
            {
                'nodes': [],
                'pts': [list(q) for q in c.box(*z['square']).exterior.coords],
                'tags': {'place': 'square', 'name': ''},
            }
        )
    for b in z.get('buildings', []):
        b = dict(b)
        parts = []
        for q in b.pop('parts'):
            r = q[5] if len(q) > 5 else {}
            roof = {k: v for k, v in r.items() if k in ('pitch', 'cap', 'over', 'eaves')}
            if 'axis' in r:
                roof['axis'] = AXIS[r['axis']]
            parts.append((c.box(*q[:4]), q[4], roof or None, r.get('role', 'wing' if parts else 'main')))
        if isinstance(b.get('front'), str):  # which street it looks at
            b['front'] = -math.pi / 2 * c.sy if b['front'] == 'x' else (math.pi if c.sx > 0 else 0.0)
        solid += [q[0] for q in parts]
        L.building(parts, use=b.pop('use', 'residential'), year=b.pop('year', 1970), **b)
    for kind, f in (('house', house), ('cottage', cottage)):
        for h in z.get(kind, []) if isinstance(z.get(kind), list) else [z[kind]] if kind in z else []:
            h = dict(h)
            x, y = c.at(*h.pop('at'))
            to = h.pop('front')
            f(L, Frame(x, y, -math.pi / 2 * c.sy if to == 'x' else (math.pi if c.sx > 0 else 0.0)), **h)
    done = None
    for s in z.get('surfaces', []):
        g = (
            c.box(*s['box'])
            if 'box' in s
            else LineString([c.at(*q) for q in s['line']]).buffer(s['w'] / 2, cap_style='flat', join_style='round')
            if 'line' in s
            else Point(c.at(*s['disc'][:2])).buffer(s['disc'][2])
        )
        g = g if done is None else g.difference(done)  # the first one wins
        done = g if done is None else done.union(g)
        L.surface(s['cls'], g)
    for t in z.get('things', []):
        t = dict(t)
        x, y = c.at(*t.pop('at'))
        L.put(t.pop('kit'), x, y, yaw=math.radians(t.pop('yaw', 0)), s=t.pop('s', 1.0), up=t.pop('up', 0.0), **t)
    for f in z.get('fences', []):
        f = dict(f)
        L.fence(f.pop('kit'), [c.at(*q) for q in f.pop('pts')], f.pop('L', 2.0), **f)
    for t in z.get('trees', []):
        tree_grid(
            L,
            c.box(*t['box']).difference(unary_union(solid).buffer(2.2)),
            t.get('species', ['oak']),
            t.get('step', 7),
            t.get('keep', 0.8),
            t.get('s', (0.8, 1.05)),
            t.get('under', 0),
        )


def tree_grid(
    L: Layout,
    area: Polygon,
    species: list[str],
    step: float,
    keep: float,
    s: list[float] | tuple[float, float] = (0.8, 1.1),
    under: int = 0,
) -> None:
    """trees on a loose grid, `under` shrubs for each"""
    if area.is_empty:
        return
    x0, y0, x1, y1 = area.bounds
    L.key('trees', x0, y0)
    rnd = L.rnd
    nx, ny = max(1, round((x1 - x0) / step)), max(1, round((y1 - y0) / step))
    for j in range(ny):
        for i in range(nx):
            q = (
                x0 + (i + 0.5) * (x1 - x0) / nx + rnd.uniform(-0.15, 0.15) * step,
                y0 + (j + 0.5) * (y1 - y0) / ny + rnd.uniform(-0.15, 0.15) * step,
            )
            if area.contains(Point(q)) and rnd.random() < keep:
                L.put(
                    'tree',
                    *q,
                    yaw=rnd.uniform(0, 6.28),
                    s=round(rnd.uniform(*s), 2),
                    sp=rnd.choice(species),
                    v=rnd.randrange(2),
                )
                for _ in range(under):
                    a, d = rnd.uniform(0, 6.28), rnd.uniform(1.0, step * 0.45)
                    w = (q[0] + d * math.cos(a), q[1] + d * math.sin(a))
                    if area.contains(Point(w)):
                        L.put(
                            'shrub',
                            *w,
                            yaw=a,
                            s=round(rnd.uniform(0.6, 1.1), 2),
                            seed=rnd.randrange(4),
                            flower=rnd.random() < 0.4,
                        )


# ======================================================================== houses with garden
def house(
    L,
    F,
    w=11.0,
    d=8.5,
    side=1,
    setback=8.5,
    lot=(24.0, 31.0),
    k=0,
    garage=None,
    garden=('pool',),
    hedge='picket',
    cars=1,
    **style,
):
    """family house. F: middle of the house; the street edge of the lot is `setback` m in front of the facade.
    k: plan (0 front gable, 1 gable to the street, 2 garage in front and a sun room)"""
    L.key('house', float(F.x), float(F.y))
    rnd = L.rnd
    lot_w, lot_d = lot
    ax = F.front + math.pi / 2  # ridge parallel to the street
    pitch = style.pop('pitch', 36)
    plan = k % 3
    gw, gd = garage or ((6.2, 6.8) if k % 2 else (3.9, 6.6))
    main = F.rect(-w / 2, w / 2, -d / 2, d / 2)
    parts = [(main, 2, {'axis': ax if plan != 1 else F.front, 'pitch': pitch, 'cap': 9})]
    g0 = side * w / 2
    gv1 = d / 2 + (1.2 if plan == 2 else -1.0)
    parts.append(
        (
            F.rect(*sorted((g0, g0 + side * gw)), gv1 - gd, gv1),
            1,
            {'axis': F.front if gw > 5 else ax, 'pitch': pitch, 'cap': 9},
            'garage',
        )
    )
    if plan == 0:  # front gable over part of the facade
        a = -side * w / 2
        u = sorted((a, a + side * w * 0.42))
        parts.append(
            (
                F.rect(*u, d / 2, d / 2 + 1.7),
                2,
                {'axis': F.front, 'pitch': pitch, 'cap': 9, 'poly': F.rect(*u, d / 2 - w * 0.21, d / 2 + 1.7)},
            )
        )
    elif plan == 2:
        parts.append(
            (F.rect(-w / 2 + 0.8, w / 2 - 3.2, -d / 2 - 3.0, -d / 2), 1, {'axis': F.front, 'pitch': 22, 'cap': 9})
        )
    door_u = (0.12 if plan == 0 else 0.0) * w * side
    L.building(
        parts,
        year=1995,
        front=F.front,
        door=[round(v, 2) for v in F.at(door_u, d / 2)],
        **{
            'family': 'house',
            'wall_mat': HOUSE_WALLS[k % 8],
            'roof_mat': [2, 4, 3][k % 3],
            'fr': 0,
            'accent': k % 6,
            **style,
        },
    )
    um = g0 + side * gw / 2
    dw = gw - 0.7
    drive = F.rect(um - dw / 2, um + dw / 2, gv1 + 0.05, d / 2 + setback + 0.6)
    L.surface('drive', drive)
    walls = unary_union([q[0] for q in parts]).buffer(0.05)
    path = LineString(
        [F.at(door_u, d / 2 + 1.7), F.at(door_u, d / 2 + 4.2), F.at(um - side * (dw / 2 - 0.1), d / 2 + 4.8)]
    ).buffer(0.62, join_style='mitre')
    L.surface('path', path.difference(drive.buffer(0.02)).difference(walls))
    if cars:
        L.put(
            'car',
            *F.at(um - (0 if gw < 5 else side * 1.4), gv1 + 3.7),
            yaw=F.front + math.pi,
            st=CARS[k % 6],
            c=(k * 3 + 1) % 10,
        )
    if gw > 5 and cars > 1:
        L.put('car', *F.at(um + side * 1.4, gv1 + 3.4), yaw=F.front, st=CARS[(k + 2) % 6], c=(k * 3 + 5) % 10)
    fv = d / 2 + (1.7 if plan == 0 else 0)
    for i in range(4):  # planting along the front
        u = -side * w / 2 + side * (0.7 + i * 1.05)
        if abs(u - door_u) > 2.2:
            L.put(
                'shrub',
                *F.at(u, fv + 0.80),
                yaw=rnd.uniform(0, 6),
                s=round(rnd.uniform(0.6, 0.8), 2),
                seed=rnd.randrange(4),
                flower=i % 2 == 0,
            )
    trees = L.p.get('species', ['oak', 'birch', 'fir', 'fruit'])
    L.put(
        'tree',
        *F.at(-side * (lot_w * 0.32), d / 2 + setback * 0.62),
        yaw=rnd.uniform(0, 6),
        s=round(rnd.uniform(0.72, 0.85), 2),
        sp=trees[k % len(trees)],
        v=k % 2,
    )
    back = -d / 2 - (3.0 if plan == 2 else 0)
    end = d / 2 + setback - lot_d
    L.surface('path', F.rect(-w / 2 + 1, w / 2 - 1.5, back - 3.6, back - 0.05).difference(walls))
    L.put('garden_table', *F.at(-1.4, back - 1.9), yaw=F.yaw + 0.1, c=k % 5)
    L.put('bbq', *F.at(w / 2 - 2.4, back - 0.9), yaw=F.yaw)
    for i, g in enumerate(garden):
        L.put(g, *F.at(-side * 1.2 + i * 5.2, (back - 3.6 + end) / 2 - 0.3), yaw=F.yaw)
    hw = lot_w / 2 - 0.25
    L.put('garden_shed', *F.at(side * (hw - 1.9), end + 2.1), yaw=F.yaw, c=k % 3)
    for q in (-0.38 * side, 0.06 * side):  # behind, away from the shed
        L.put(
            'tree',
            *F.at(q * lot_w, end + 2.4),
            yaw=rnd.uniform(0, 6),
            s=round(rnd.uniform(0.65, 0.85), 2),
            sp=trees[(k + (q > 0) + 1) % len(trees)],
            v=rnd.randrange(2),
        )
    # tall boards behind, pickets or a hedge in front
    L.fence(
        'board_fence',
        [F.at(-hw, d / 2 - 2), F.at(-hw, end + 0.3), F.at(hw, end + 0.3), F.at(hw, d / 2 - 2)],
        2.0,
        c=k % 3,
    )
    front = d / 2 + setback - 0.5
    ends = sorted((um - dw / 2 - 0.4, um + dw / 2 + 0.4))
    if hedge:
        for u0, u1 in ((-hw, ends[0]), (ends[1], hw)):
            if u1 - u0 > 1.5:
                L.fence(hedge, [F.at(u0, front), F.at(u1, front)], 2.0 if hedge == 'picket' else 1.5)
    L.put('mailbox', *F.at(ends[0] + 0.1 if side > 0 else ends[1] - 0.1, front + 0.75), yaw=F.yaw, num=k * 2 + 1)
    for i in range(2):
        L.put('wheelie', *F.at(g0 + side * (gw + 0.5), gv1 - 1.4 - i * 0.8), yaw=F.yaw + math.pi / 2 * -side, c=i)


# ======================================================================== village
def cottage(L, F, w=9.0, d=6.0, setback=1.4, k=0, side=1, back=9.0, **style):
    """stone cottage with a lean-to, a flower strip in front and a walled garden behind. F: middle of the house"""
    L.key('cottage', float(F.x), float(F.y))
    rnd = L.rnd
    ax = F.front + math.pi / 2
    pitch = style.pop('pitch', 46)
    u = side * w / 2
    parts = [
        (
            F.rect(-w / 2, w / 2, -d / 2, d / 2),
            style.pop('floors', 2),
            {'axis': ax, 'pitch': pitch, 'cap': 9, 'over': 0.35},
        )
    ]
    if k % 3 != 0:
        parts.append(
            (
                F.rect(*sorted((u, u + side * 3.2)), -d / 2 + 0.4, d / 2 - 1.0),
                1,
                {'axis': ax, 'pitch': pitch, 'cap': 9, 'over': 0.35},
            )
        )
    L.building(
        parts,
        year=1750,
        front=F.front,
        **{'family': 'cottage', 'fr': rnd.choice([0, 2, 4, 1]), 'accent': k % 6, **style},
    )
    for i in range(int(w / 1.3)):
        q = -w / 2 + 0.6 + i * 1.3
        if abs(q) > 1.3:
            L.put('flower_bed', *F.at(q, d / 2 + 0.46), yaw=F.yaw, seed=rnd.randrange(5))
    hw = w / 2 + 3.6
    b = -d / 2 - back
    L.fence('drystone', [F.at(-hw, d / 2 - 0.5), F.at(-hw, b), F.at(hw, b), F.at(hw, d / 2 - 0.5)], 1.0, st=k % 2)
    L.surface('path', F.rect(-1.2, 1.2, -d / 2 - 2.4, -d / 2 - 0.05))
    for i in range(3):
        L.surface('crop', F.rect(-side * 4.6 - 2.0, -side * 4.6 + 2.0, b + 1.0 + i * 1.6, b + 2.1 + i * 1.6))
        for j in range(3):
            L.put('crop_row', *F.at(-side * 4.6 - 1.3 + j * 1.3, b + 1.55 + i * 1.6), yaw=F.yaw, seed=i)
    L.put('tree', *F.at(side * (hw - 2.6), b + 2.8), yaw=k, sp='fruit', v=k % 2, s=0.85)
    L.put('tree', *F.at(side * 0.6, b + 2.2), yaw=k + 2, sp='fruit', v=1 - k % 2, s=0.75)
    L.put('wood_pile', *F.at(-side * (w / 2 + 0.06), -0.8), yaw=F.yaw - side * math.pi / 2)
    L.put('clothesline', *F.at(side * 1.5, b + 5.9), yaw=F.yaw, seed=k % 5)
