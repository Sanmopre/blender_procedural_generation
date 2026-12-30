"""Public stairs, bridges and retaining walls: what a street needs where the ground is steep. Called by prep_site.py.

  stairs     highway=steps: flights with landings that follow the ground, cheek walls and handrails on the open sides
  bridges    ways with bridge=yes or a layer above 0 that really stand clear of the ground: one deck for all the ways side by
             side (carriageway, kerbs, footpaths, railings), abutments, and arches or piers that leave the streets below free
  walls      where a yard or a garden is much higher or lower than the street next to it: a wall holds it, and the ground behind
             becomes a terrace

Every piece is a small solid {'p': middle point, 'm': material key, 'v': vertices, 'f': faces}; blender/site_build.py draws them.
Heights are the ones of the site (0 = the ground at the centre).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

import math
import statistics

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import linemerge, unary_union
from shapely.prepared import prep

if TYPE_CHECKING:
    from shapely.geometry import MultiPolygon


RISER, TREAD = 0.16, 0.32
CONCRETE, STONE, STEP, RUBBLE = 'wall:29', 'g_yard', 'g_plaza', 'wall:20'
RAIL_H = 1.05


def lines_of(g: LineString) -> list[LineString]:
    """all the lines in a shapely result"""
    if g.is_empty:
        return []
    if g.geom_type == 'LineString':
        return [g]
    return [x for h in getattr(g, 'geoms', []) for x in lines_of(h)]


class Path:
    """a line with a direction and a left-hand normal at every distance"""

    def __init__(self, line: LineString) -> None:
        self.line, self.L = line, line.length

    def at(self, s: float) -> tuple[tuple[float, float], tuple[float, float]]:
        c = self.line.interpolate(min(max(s, 0.0), self.L))
        a, b = self.line.interpolate(max(s - 0.4, 0.0)), self.line.interpolate(min(s + 0.4, self.L))
        d = math.hypot(b.x - a.x, b.y - a.y) or 1.0
        return (c.x, c.y), (-(b.y - a.y) / d, (b.x - a.x) / d)

    def side(self, s: float, o: float) -> tuple[float, float]:
        (x, y), n = self.at(s)
        return x + n[0] * o, y + n[1] * o

    def yaw(self, s):
        n = self.at(s)[1]
        return math.atan2(-n[0], n[1])


class Works:
    def __init__(self) -> None:
        self.rows = []

    def solid(self, m, v, f):
        mid = [sum(p[k] for p in v) / len(v) for k in range(3)]
        self.rows.append({'p': [round(c, 3) for c in mid], 'm': m, 'v': [[round(c, 3) for c in p] for p in v], 'f': f})

    def strip(self, m, path, ss, left, right, top, low):
        """a bar along the path between two offsets (left > right); every size is a number or a function of the distance"""

        def val(q, s):
            return q(s) if callable(q) else q

        v = []
        for s in ss:
            l, r = path.side(s, val(left, s)), path.side(s, val(right, s))
            t, b = val(top, s), val(low, s)
            v += [(*l, t), (*r, t), (*r, b), (*l, b)]
        f = [[3, 2, 1, 0]]
        for i in range(len(ss) - 1):
            a, b = 4 * i, 4 * i + 4
            f += [[a + k, a + (k + 1) % 4, b + (k + 1) % 4, b + k] for k in range(4)]
        e = len(v) - 4
        f.append([e, e + 1, e + 2, e + 3])
        self.solid(m, v, f)

    def box(self, m, c, yaw, sx, sy, z0, z1):
        ca, sa = math.cos(yaw), math.sin(yaw)
        v = [
            (c[0] + ca * x * sx / 2 - sa * y * sy / 2, c[1] + sa * x * sx / 2 + ca * y * sy / 2, z)
            for z in (z0, z1)
            for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))
        ]
        self.solid(m, v, [[3, 2, 1, 0], [4, 5, 6, 7]] + [[k, (k + 1) % 4, (k + 1) % 4 + 4, k + 4] for k in range(4)])

    def railing(self, path, s0, s1, o, foot, bars=True):
        """iron railing: posts, two rails and bars; foot: height of its foot at a distance"""
        n = max(1, round((s1 - s0) / 1.9))
        step = (s1 - s0) / n
        ss = [s0 + step * i for i in range(n + 1)]
        for s in ss:
            self.box('iron', path.side(s, o), path.yaw(s), 0.05, 0.05, foot(s) - 0.05, foot(s) + RAIL_H)
        for z, h, w in ((RAIL_H - 0.04, 0.045, 0.055), (0.10, 0.03, 0.03)):
            self.strip('iron', path, ss, o + w / 2, o - w / 2, lambda s: foot(s) + z + h, lambda s: foot(s) + z)
        if bars:
            k = max(2, round(step / 0.14))
            v, f = [], []
            for a in ss[:-1]:
                for i in range(1, k):
                    s = a + step * i / k
                    (x, y) = path.side(s, o)
                    z = foot(s)
                    b = len(v)
                    r = 0.008
                    v += [
                        (x + p * r, y + q * r, z + h)
                        for h in (0.12, RAIL_H - 0.03)
                        for p, q in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                    ]
                    f += [[b + j, b + (j + 1) % 4, b + (j + 1) % 4 + 4, b + j + 4] for j in range(4)]
            self.solid('iron', v, f)


def clearance(path, s, sign, obstacle, reach):
    p = path.at(s)[0]
    hit = LineString([p, path.side(s, sign * reach)]).intersection(obstacle)
    return reach if hit.is_empty else Point(p).distance(hit)


# ---------------------------------------------------------------- stairs
def treads(h, L):
    """[(from, to, height)]: the steps of a stair of length L over the ground h(s), which rises from 0 to L"""
    out, s, z = [], 0.0, h(0.0)
    end = max(h(L), z)
    while s < L - 0.05:

        def ahead(d):
            return max(h(min(s + d * i / 4, L)) for i in range(5))

        if ((s > 0 or not out) and ahead(0.45) > z + 0.005) or ahead(TREAD * 2) > z + RISER:
            n = 0  # a flight: at least three steps, then as many as the ground asks for
            while s < L - 0.05 and (ahead(TREAD * 1.5) > z or (n < 3 and z < end - 0.02)):
                rise = min(max(RISER, ahead(TREAD) - z), 0.19 if ahead(TREAD) - z < 0.3 else 9)
                z = min(z + rise, max(end, ahead(TREAD))) if n else z + rise
                e = min(s + TREAD, L)
                out.append((s, e, z))
                s, n = e, n + 1
        else:
            e = min(s + 0.4, L)
            if out and out[-1][2] == z and out[-1][1] - out[-1][0] < 3:
                out[-1] = (out[-1][0], e, z)
            else:
                out.append((s, e, z))
            s = e
    return out


def stairs(
    W: Works, ways: list[tuple[list, dict]], terrain: Callable, build: MultiPolygon, keep_off: Polygon, box: Polygon
) -> Polygon:
    """returns the ground the stairs stand on"""
    taken = []
    edge = build.boundary
    for pts, tags in ways:
        free = LineString(pts).intersection(box.buffer(-0.6)).difference(build.buffer(0.4)).difference(keep_off)
        for line in lines_of(free):
            if line.length < 0.6:
                continue
            path = Path(line)
            if terrain(*path.at(0)[0]) > terrain(*path.at(path.L)[0]):
                path = Path(LineString(list(line.coords)[::-1]))
            if terrain(*path.at(path.L)[0]) - terrain(*path.at(0)[0]) < 0.22:
                continue
            ss = [path.L * i / 8 for i in range(9)]
            cl, cr = (sorted(clearance(path, s, k, edge, 6.0) for s in ss)[1] for k in (1, -1))
            try:
                half = min(max(float(tags['width'].replace('m', '')) / 2, 0.7), 6.0)
            except (KeyError, ValueError):
                half = 1.5
            narrow = cl + cr < 7.5  # a stepped lane: from house to house
            l, r = (max(c - 0.04, 0.5) if narrow or c < half + 0.5 else half for c in (cl, cr))
            zone = LineString([path.side(s, (l - r) / 2) for s in ss]).buffer((l + r) / 2, cap_style='flat')
            if any(zone.intersection(q).area > 0.25 * zone.area for q in taken) or zone.area < 0.5:
                continue
            taken.append(zone)

            def h(s):
                return max(terrain(*path.side(s, o)) for o in (l, 0, -r)) + 0.05

            low = min(terrain(*path.side(s, o)) for s in ss for o in (l, 0, -r)) - 0.5
            steps = treads(h, path.L)
            for s0, s1, z in steps:  # the edge of a step stands out a little
                W.strip(STONE, path, [s0, s1], l, -r, z - 0.045, max(low, z - 1.6))
                W.strip(STEP, path, [s0 - 0.025, s1], l, -r, z, z - 0.045)

            def level(s):
                """the slope over the edges of the steps"""
                k = next((i for i, q in enumerate(steps) if s <= q[1] + 1e-6), len(steps) - 1)
                _s0, s1, z = steps[k]
                nxt = steps[min(k + 1, len(steps) - 1)][2]
                return z + (nxt - z) * min(max((s - s1 + 0.32) / 0.32, 0), 1)

            grid = sorted({0.0, path.L, *[q[0] for q in steps], *[max(q[0], q[1] - 0.32) for q in steps]})
            for c, o in ((cl, l), (cr, -r)):
                k = 1 if o > 0 else -1
                if c > abs(o) + 0.35:  # an open side: cheek wall and railing
                    a, b = sorted((o, o + 0.22 * k), reverse=True)
                    W.strip(STONE, path, grid, a, b, lambda s: level(s) + 0.10, lambda s: min(low, level(s) - 0.4))
                    if steps[-1][2] - steps[0][2] > 0.6:
                        W.railing(path, 0.1, path.L - 0.1, o + 0.11 * k, lambda s: level(s) + 0.10, bars=False)
                elif steps[-1][2] - steps[0][2] > 0.8 and o > 0:  # a handrail on the wall
                    pass
            if l + r > 3.6 and steps[-1][2] - steps[0][2] > 1:
                W.railing(path, 0.1, path.L - 0.1, (l - r) / 2, level, bars=False)
    return unary_union(taken) if taken else Polygon()


# ---------------------------------------------------------------- bridges
CAR = (
    'motorway',
    'trunk',
    'primary',
    'secondary',
    'tertiary',
    'unclassified',
    'residential',
    'service',
    'living_street',
)


def is_bridge(t: dict[str, str]) -> bool:
    try:
        layer = float(t.get('layer') or 0)
    except ValueError:
        layer = 0
    return (
        bool(t.get('highway'))
        and t.get('highway') != 'steps'
        and t.get('tunnel') != 'yes'
        and (t.get('bridge') not in (None, 'no') or layer > 0)
    )


def find_bridges(ways, terrain):
    """groups of ways that make up one bridge each: [{'path', 'deck', 'cars', 'z', 'ways'}]. ways: [(key, points, tags)]"""
    one = []
    for key, pts, t in ways:
        if not is_bridge(t) or len(pts) < 2:
            continue
        line = LineString(pts)
        car = t['highway'].replace('_link', '') in CAR
        try:
            lanes = max(1, int(float(t.get('lanes') or (2 if t['highway'] != 'service' else 1))))
        except ValueError:
            lanes = 2
        half = lanes * 1.65 + 0.3 if car else 3.0 if t['highway'] == 'pedestrian' else 1.4
        one.append(
            {
                'key': key,
                'line': line,
                'car': car,
                'half': half,
                'lanes': lanes,
                'zone': line.buffer(half, cap_style='flat'),
            }
        )
    out = []
    whole = unary_union([o['zone'].buffer(1.2) for o in one]) if one else Polygon()
    for g in getattr(whole, 'geoms', [whole]):
        mine = [o for o in one if g.intersects(o['zone'])]
        if not mine:
            continue
        lead = max(mine, key=lambda o: (o['car'], o['line'].length))
        path = Path(lead['line'])
        n = max(2, round(path.L / 2))
        ss = [path.L * i / n for i in range(n + 1)]
        ground = [terrain(*path.at(s)[0]) for s in ss]
        z = [ground[0] + (ground[-1] - ground[0]) * s / path.L for s in ss]
        for _ in range(3):  # over a rise of the ground
            z = [max(a, b + 0.04) for a, b in zip(z, ground)]
            z = z[:1] + [max((z[i - 1] + 2 * z[i] + z[i + 1]) / 4, z[i]) for i in range(1, n)] + z[-1:]
        if max(a - b for a, b in zip(z, ground)) < 1.2:
            continue  # mapped as a bridge, but nothing under it in the height model
        deck = (
            unary_union([o['zone'] for o in mine])
            .buffer(1.2, join_style='mitre')
            .buffer(-1.2, join_style='mitre')
            .buffer(0.35, join_style='mitre')
        )
        cars = unary_union([o['zone'] for o in mine if o['car']]) if lead['car'] else None

        def extents(geom, extra=0.0):
            r = []
            for s in ss:
                cut = LineString([path.side(s, 25), path.side(s, -25)]).intersection(geom)
                q = [Point(path.side(s, 25)).distance(Point(c)) for l in lines_of(cut) for c in l.coords] or [
                    25 - lead['half'],
                    25 + lead['half'],
                ]
                r.append((25 - min(q) + extra, 25 - max(q) - extra))
            mid = r[len(r) // 5 : -(len(r) // 5) or None] or r  # one width all along: the ends of the ways are ragged
            return statistics.median(a for a, _ in mid), statistics.median(b for _, b in mid)

        lanes = []
        for o in mine:
            if o['car']:
                m = o['line'].interpolate(0.5, normalized=True)
                s = path.line.project(m)
                (x, y), nrm = path.at(s)
                off = (m.x - x) * nrm[0] + (m.y - y) * nrm[1]
                if all(abs(off - q[0]) > 1.5 for q in lanes):
                    lanes.append((off, o['lanes'], o['half']))
        l, r = extents(deck)
        cl, cr = extents(cars) if cars else (None, None)
        if cars:  # room for a footpath on both sides
            l, r = max(l, cl + 1.0), min(r, cr - 1.0)
        out.append(
            {
                'path': path,
                'ss': ss,
                'z': z,
                'l': l,
                'r': r,
                'cl': cl,
                'cr': cr,
                'lanes': sorted(lanes),
                'ways': {o['key'] for o in mine},
                'deck': LineString([path.side(s, (l + r) / 2) for s in ss]).buffer((l - r) / 2, cap_style='flat'),
            }
        )
    return out


def bridge(W, b, terrain, roads_below, box):
    """the parts of one bridge; returns the lamp posts on it"""
    path, ss, l, r = b['path'], b['ss'], b['l'], b['r']
    zs = b['z']

    def z(s):
        i = min(max(s / path.L * (len(ss) - 1), 0), len(ss) - 1)
        k = min(int(i), len(ss) - 2)
        return zs[k] + (zs[k + 1] - zs[k]) * (i - k)

    ends = box.buffer(0.01)
    inside = [s for s in ss if ends.contains(Point(path.at(s)[0]))]
    if len(inside) < 2:
        return []
    a0, a1 = inside[0], inside[-1]
    parts = [
        [s for s in inside if a <= s <= a + 12.001] for a in inside[:-1:6]
    ]  # (small pieces, so that a district can be cut)
    parts = [p for p in parts if len(p) > 1]

    def under(s):
        return min(terrain(*path.side(s, o)) for o in (l, (l + r) / 2, r))

    walk = 0.16 if b['cl'] is not None else 0.04
    for p in parts:
        W.strip(CONCRETE, path, p, l, r, lambda s: z(s) - 0.02, lambda s: z(s) - 0.75)
        W.strip(CONCRETE, path, p, l + 0.22, l - 0.1, lambda s: z(s) + walk + 0.12, lambda s: z(s) - 0.42)  # edge beams
        W.strip(CONCRETE, path, p, r + 0.1, r - 0.22, lambda s: z(s) + walk + 0.12, lambda s: z(s) - 0.42)
        if b['cl'] is None:
            W.strip('slabs', path, p, l - 0.1, r + 0.1, lambda s: z(s) + walk, lambda s: z(s) - 0.02)
        else:
            W.strip('road_asphalt', path, p, b['cl'], b['cr'], lambda s: z(s) + 0.02, lambda s: z(s) - 0.02)
            for u, v in ((l - 0.1, b['cl'] + 0.18), (b['cr'] - 0.18, r + 0.1)):
                W.strip('slabs', path, p, u, v, lambda s: z(s) + walk, lambda s: z(s) - 0.02)
            for u in (b['cl'] + 0.18, b['cr']):
                W.strip('road_curb', path, p, u, u - 0.18, lambda s: z(s) + walk + 0.01, lambda s: z(s) - 0.02)
        for o in (l + 0.05, r - 0.05):
            W.railing(path, p[0], p[-1], o, lambda s: z(s) + walk + 0.12)
    if b['cl'] is not None:  # markings
        for off, n, _half in b['lanes']:
            for k in range(1, n):
                o = off - n * 1.65 + k * 3.3
                s = a0 + 1
                while s + 3 < a1:
                    W.strip(
                        'paint',
                        path,
                        [s, s + 1.5, s + 3],
                        o + 0.05,
                        o - 0.05,
                        lambda q: z(q) + 0.026,
                        lambda q: z(q) + 0.01,
                    )
                    s += 7.5
        for (o0, _, h0), (o1, _, h1) in zip(b['lanes'], b['lanes'][1:]):
            o = (o0 + h0 + o1 - h1) / 2
            for p in parts:
                for d in (0.12, -0.12):
                    W.strip('paint', path, p, o + d + 0.05, o + d - 0.05, lambda q: z(q) + 0.026, lambda q: z(q) + 0.01)

    # what carries it: solid ends where there is little room below, arches or piers between them
    def clear(s):
        return z(s) - 0.75 - under(s)

    low = [s for s in inside if clear(s) < 2.6]
    opened = [s for s in inside if clear(s) >= 2.6]
    for p, q in zip(inside, inside[1:]):
        if p in low or q in low:
            if max(clear(p), clear(q)) > 0:
                W.strip(
                    RUBBLE,
                    path,
                    [p, q],
                    l - 0.05,
                    r + 0.05,
                    lambda s: z(s) - 0.74,
                    lambda s: min(under(p), under(q)) - 1,
                )
    lamps = []
    s = a0 + 6
    while s < a1 - 3:
        for o, turn in ((l - 0.55, -math.pi / 2), (r + 0.55, math.pi / 2)):
            x, y = path.side(s, o)
            lamps.append((x, y, z(s) + walk, path.yaw(s) + turn))
        s += 20
    if not opened:
        return lamps
    m0, m1 = opened[0], opened[-1]
    M = m1 - m0
    tall = max(map(clear, opened))
    below = prep(roads_below.buffer(0.6))

    def feet(n, depth):
        at = [m0 + M * i / n for i in range(n + 1)]
        return at, sum(
            below.intersects(LineString([path.side(s, l), path.side(s, r)]).buffer(depth / 2)) for s in at[1:-1]
        )

    w = l - r
    if tall > 7 and M > 24:
        n = min(range(1, 12), key=lambda n: (feet(n, 2.6)[1], abs(M / n - 34)))
        at, _ = feet(n, 2.6)
        k = max(2, round(w / 5.5))
        wide = min(1.9, w / k * 0.5)
        ribs = [l - 0.9 - wide / 2 - (w - 1.8 - wide) * i / (k - 1) for i in range(k)]
        for i, s in enumerate(at):
            if 0 < i < n:
                W.strip(
                    CONCRETE,
                    path,
                    [s - 1.3, s, s + 1.3],
                    l - 0.5,
                    r + 0.5,
                    lambda q: z(q) - 0.74,
                    lambda q: under(s) - 1.5,
                )
                W.strip(
                    RUBBLE,
                    path,
                    [s - 1.6, s, s + 1.6],
                    l - 0.2,
                    r + 0.2,
                    lambda q: under(s) + 1.6,
                    lambda q: under(s) - 1.5,
                )
        for a, c in zip(at, at[1:]):
            crown = min(z(a), z(c), z((a + c) / 2)) - 0.95
            span = c - a
            foot = max(min(under(a), under(c)) + 1.0, crown - span * 0.62)

            def curve(s):
                return foot + (crown - foot) * (1 - (2 * (s - a) / span - 1) ** 2)

            q = [a + span * i / 20 for i in range(21)]

            def thick(s):
                return 0.75 + 0.7 * abs(2 * (s - a) / span - 1)

            for o in ribs:
                for j in (0, 5, 10, 15):
                    W.strip(
                        CONCRETE,
                        path,
                        q[j : j + 6],
                        o + wide / 2,
                        o - wide / 2,
                        lambda s: curve(s),
                        lambda s: curve(s) - thick(s),
                    )
                m = max(4, round(span / 3))
                for i in range(1, m):
                    s = a + span * i / m
                    if z(s) - 0.75 - curve(s) > 0.3:
                        W.box(CONCRETE, path.side(s, o), path.yaw(s), 0.45, wide * 0.8, curve(s) - 0.3, z(s) - 0.7)
            for s in (a + span * 0.28, a + span * 0.72):  # beams between the ribs
                W.strip(
                    CONCRETE,
                    path,
                    [s - 0.3, s + 0.3],
                    ribs[0],
                    ribs[-1],
                    lambda q: curve(s) - 0.15,
                    lambda q: curve(s) - 0.75,
                )
    else:
        n = min(range(1, 40), key=lambda n: (feet(n, 1.2)[1], abs(M / n - 13)))
        at, _ = feet(n, 1.2)
        for o in [l - 0.6 - (w - 1.2) * i / max(1, round(w / 3)) for i in range(max(1, round(w / 3)) + 1)]:
            for a, c in zip(at, at[1:]):
                W.strip(
                    CONCRETE,
                    path,
                    [a, (a + c) / 2, c],
                    o + 0.25,
                    o - 0.25,
                    lambda s: z(s) - 0.74,
                    lambda s: z(s) - 1.35,
                )
        for s in at[1:-1]:
            W.strip(CONCRETE, path, [s - 0.5, s + 0.5], l - 0.3, r + 0.3, lambda q: z(s) - 1.3, lambda q: z(s) - 1.95)
            m = max(2, round(w / 4))
            for i in range(m):
                W.box(
                    CONCRETE,
                    path.side(s, l - 1.1 - (w - 2.2) * i / (m - 1)),
                    path.yaw(s),
                    0.8,
                    0.8,
                    under(s) - 1,
                    z(s) - 1.9,
                )
    return lamps


# ---------------------------------------------------------------- retaining walls
def retaining(W, inner, street, build, keep_off, box, terrain, grid, green):
    """walls along the edge of the streets. grid: {'x0', 'y0', 'step', 'h'}, changed where a terrace starts. Returns the walls as lines"""
    inner = unary_union(
        [g for g in getattr(inner, 'geoms', [inner]) if g.geom_type in ('Polygon', 'MultiPolygon')]
    )  # (a difference may leave stray lines)
    if inner.is_empty:
        return []
    edges = (
        inner.boundary.intersection(street.buffer(0.06))
        .difference(build.buffer(1.0))
        .difference(keep_off)
        .intersection(box.buffer(-1.0))
    )
    lines = lines_of(edges)
    if len(lines) > 1:
        lines = lines_of(linemerge(lines))
    room, near, wide = prep(inner), prep(build.buffer(1.2)), prep(build.buffer(3.0))
    meadow = prep(green)
    done = []
    for line in lines:
        line = line.simplify(0.25)
        if line.length < 5:
            continue
        path = Path(line)
        k = max(4, round(path.L))
        ss = [path.L * i / k for i in range(k + 1)]
        turn = sum(
            1 if room.contains(Point(path.side(s, 0.5))) else -1 if room.contains(Point(path.side(s, -0.5))) else 0
            for s in ss
        )
        if turn < 0:
            path = Path(LineString(list(line.coords)[::-1]))
        rise = []
        for s in ss:  # how much higher the yard is, three metres in
            q = path.side(s, 3.0)
            rise.append(
                terrain(*q) - terrain(*path.at(s)[0])
                if room.contains(Point(q)) and room.contains(Point(path.side(s, 1.5)))
                else 0.0
            )
        rise = [statistics.median(rise[max(0, i - 2) : i + 3]) for i in range(len(rise))]
        i = 0
        while i < len(ss):
            j = i
            while j < len(ss) and abs(rise[j]) > 0.8 and (rise[j] > 0) == (rise[i] > 0):
                j += 1
            if j - i >= 5:
                run, up = ss[i:j], rise[i] > 0
                foot = [terrain(*path.at(s)[0]) for s in run]
                tops = [f + min(max(rise[i + n], 0.8), 6) + 0.25 if up else f + 0.95 for n, f in enumerate(foot)]
                tops = [sum(tops[max(0, n - 2) : n + 3]) / len(tops[max(0, n - 2) : n + 3]) for n in range(len(tops))]
                far = [foot[n] + rise[i + n] for n in range(len(run))]

                def pick(rows):
                    return lambda s: rows[min(range(len(run)), key=lambda n: abs(run[n] - s))]

                top, down = pick(tops), pick([min(a, b) - 0.8 for a, b in zip(foot, far)])
                stuff = 'grass' if meadow.contains(Point(path.side(run[len(run) // 2], 1.5))) else 'dirt'
                for n in range(0, len(run) - 1, 10):
                    q = run[n : n + 11]
                    W.strip(RUBBLE, path, q, 0.50, 0.04, top, down)
                    W.strip(STONE, path, q, 0.56, -0.02, lambda s: top(s) + 0.10, top)
                    if up:  # the edge of the terrace, up to where the height grid takes over
                        W.strip(stuff, path, q, 1.95, 0.52, lambda s: top(s) - 0.12, lambda s: top(s) - 0.9)
                wall = LineString([path.at(s)[0] for s in run])
                done.append(wall)
                x0, y0, x1, y1 = wall.buffer(3.4).bounds
                st = grid['step']
                H = grid['h']
                for b in range(max(0, int((y0 - grid['y0']) / st)), min(len(H), int((y1 - grid['y0']) / st) + 2)):
                    for a in range(
                        max(0, int((x0 - grid['x0']) / st)), min(len(H[0]), int((x1 - grid['x0']) / st) + 2)
                    ):
                        p = Point(grid['x0'] + a * st, grid['y0'] + b * st)
                        d = wall.distance(p)
                        if not 1.45 <= d <= 3.4 or not room.contains(p) or (near if up else wide).contains(p):
                            continue
                        n = min(range(len(run)), key=lambda n: p.distance(Point(path.at(run[n])[0])))
                        H[b][a] = round(max(H[b][a], tops[n] - 0.16) if up else min(H[b][a], far[n]), 3)
            i = max(j, i + 1)
    return done
