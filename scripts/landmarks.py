"""Churches, markets, town halls, palaces... of real places. The map gives an outline, a kind and a name, seldom a height; here the
outline becomes a plausible building of that kind, which fills it exactly:

  church   nave with a transept, lower aisles, a tower at a corner of the front, a dome over the crossing when there is room;
           small ones: one nave with a bell gable. Where the map has the parts with their heights, those are kept.
  market   one high hall: arched windows between brick piers, a glazed lantern along the ridge
  civic    town halls, palaces, theatres, museums...: the family "civic" of facade.py with a centre (columns, pediment, clock or
           coat of arms, name on the frieze) and, on large old palaces, corner towers with slate spires

design(building, centre, streets) is called by prep.py before anything else and returns new parts and what is decided about the
style. The facades of the families below are drawn by the functions at the end, like those of families.py.
"""

from __future__ import annotations


import math, random

from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

CHURCH = {'church', 'cathedral', 'chapel', 'basilica'}
HALL = {'market', 'station'}
CIVIC = {
    'townhall',
    'palace',
    'theatre',
    'museum',
    'government',
    'school',
    'university',
    'library',
    'public',
    'monastery',
    'hospital',
}
FAMILIES = ('iglesia', 'mercado')


def polygons(g: Polygon) -> list[Polygon]:
    return [q for q in getattr(g, 'geoms', [g]) if q.geom_type == 'Polygon' and q.area > 0.5]


def sound(g: Polygon, w: float = 0.7) -> Polygon:
    """without spikes and strips narrower than w, which no wall and no roof can follow"""
    return g.buffer(-w / 2, join_style='mitre').buffer(w / 2, join_style='mitre').intersection(g.buffer(0.001))


def _part(g, wall, role, floors=None, **m):
    def ring(r):
        return [list(c) for c in list(r.coords)[:-1]]

    return {
        'floors_above': floors or max(1, round(wall / 4)),
        'role': role,
        'map': {'wall': round(wall, 2), **m},
        'polys': [{'exterior': ring(q.exterior), 'holes': [ring(h) for h in q.interiors]} for q in polygons(g)],
    }


def _edges(P):
    c = list(P.exterior.coords)
    if not P.exterior.is_ccw:
        c = c[::-1]
    return [(a, b) for a, b in zip(c, c[1:]) if math.dist(a, b) > 0.05]


def _axis(P):
    c = list(P.minimum_rotated_rectangle.exterior.coords)
    k = max((0, 1), key=lambda i: math.dist(c[i], c[i + 1]))
    L, W = math.dist(c[k], c[k + 1]), math.dist(c[k + 1], c[(k + 2) % 4])
    return ((c[k + 1][0] - c[k][0]) / L, (c[k + 1][1] - c[k][1]) / L), L, W


def _front(P, streets, across=None):
    """(a, b) the edge where the main door is: towards a street, long, and at the end of the axis `across` if given"""

    def score(e):
        """how much a side looks like the front: long, and towards a street"""
        a, b = e
        L = math.dist(a, b)
        n = (b[1] - a[1]) / L, -(b[0] - a[0]) / L
        m = Point((a[0] + b[0]) / 2 + n[0] * 4, (a[1] + b[1]) / 2 + n[1] * 4)
        d = min((s.distance(m) for s in streets), default=5.0)
        along = abs(n[0] * across[0] + n[1] * across[1]) if across else 0
        return (
            min(L, 30 if not across else 12)
            - 1.2 * min(d, 25)
            + (14 * along if across else 0)
            - (60 if P.contains(m) else 0)
        )

    return max(_edges(P), key=score)


def _square(P, v, d1, d2, s):
    """a square of side s in the corner v of the outline, or None if it is not a corner that can carry a tower"""
    if abs(d1[0] * d2[0] + d1[1] * d2[1]) > 0.30:
        return None
    q = (
        Polygon(
            [
                v,
                (v[0] + d1[0] * s, v[1] + d1[1] * s),
                (v[0] + (d1[0] + d2[0]) * s, v[1] + (d1[1] + d2[1]) * s),
                (v[0] + d2[0] * s, v[1] + d2[1] * s),
            ]
        )
        .buffer(0.02, join_style='mitre')
        .intersection(P)
    )
    return q if q.geom_type == 'Polygon' and q.area > 0.9 * s * s else None


def _corners(P, e, s):
    """squares at both ends of the edge e"""
    a, b = e
    L = math.dist(a, b)
    u = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    n = -u[1], u[0]
    out = [_square(P, a, u, n, s), _square(P, b, (-u[0], -u[1]), n, s)]
    return [q for q in out if q is not None]


def _top(kit, c, z, yaw=0.0, **kw):
    return {'k': kit, 'p': [round(c[0], 3), round(c[1], 3)], 'z': round(z, 2), 'yaw': round(yaw, 4), 'kw': kw}


def church(b, P, rest, centre, streets, rnd, spec):
    """a real church: nave, aisles, apse and a tower, inside the outline from the map"""
    ax, _L, W = _axis(P)
    mapped = [p for p in b['parts'] if (p.get('map') or {}).get('height')]
    wall = spec.get('wall_mat', rnd.choice([10, 7, 10, 1]))
    slate = spec.get('slate', 1)
    st = {
        'family': 'iglesia',
        'wall_mat': wall,
        'pitched': 1,
        'pitch': 26,
        'cap': 9,
        'over': 0.35,
        'shops': 0,
        'ground_h': 5.0,
        'upper_h': 4.0,
    }
    front = _front(P, streets, ax)
    fa, fb = front
    FL = math.dist(fa, fb)
    out = (fb[1] - fa[1]) / FL, -(fb[0] - fa[0]) / FL
    st['front'] = math.atan2(out[1], out[0])
    st['door'] = [(fa[0] + fb[0]) / 2, (fa[1] + fb[1]) / 2]
    parts, tops = [], []
    if len(mapped) >= 3 and len(mapped) >= 0.6 * len(b['parts']):  # the map knows the masses
        areas = sorted((p['map']['height'], sum(Polygon(q['exterior']).area for q in p['polys'])) for p in mapped)
        half, acc, mid = sum(a for _, a in areas) / 2, 0, areas[-1][0]
        for h, a in areas:
            acc += a
            if acc >= half:
                mid = h
                break
        for p in b['parts']:
            m = p.get('map') or {}
            g = unary_union([Polygon(q['exterior'], q.get('holes', [])).buffer(0) for q in p['polys']])
            h = m.get('height') or mid
            shape = m.get('roof_shape') or ''
            x0, y0, x1, y1 = g.bounds
            c = g.centroid
            compact = g.area > 0.55 * (x1 - x0) * (y1 - y0) and max(x1 - x0, y1 - y0) < 16
            r = math.sqrt(g.area / math.pi)
            if shape in ('dome', 'round', 'onion') and compact and r > 1.5:
                rh = m.get('roof_height') or r * 1.6
                w = max(4.0, h - rh * 1.35 - 1.3)
                parts.append(_part(g, w, 'drum', roof_shape='flat'))
                tops.append(
                    _top(
                        'dome',
                        (c.x, c.y),
                        w,
                        st['front'],
                        r=round(r * 0.92, 1),
                        drum=round(max(1.6, rh * 0.35), 1),
                        st=0 if slate else 1,
                        wall=f'wall:{wall}',
                    )
                )
            elif compact and g.area < 110 and h > mid * 1.3:
                rh = m.get('roof_height') or (h * 0.22 if shape in ('pyramidal', '') else 0)
                w = h - rh
                parts.append(_part(g, w, 'tower', roof_shape='flat'))
                if shape != 'flat':
                    tops.append(
                        _top(
                            'chapitel',
                            (c.x, c.y),
                            w,
                            st['front'],
                            w=round(math.sqrt(g.area), 1),
                            h=round(max(rh, 3.0), 1),
                            st=0 if slate else 1,
                        )
                    )
            else:
                rh = m.get('roof_height') or 0
                parts.append(
                    _part(g, max(3.5, h - rh), 'nave', roof_shape=shape or 'any', **({'roof_height': rh} if rh else {}))
                )
        st['tops'] = tops
        return parts, st
    known = max((p['map']['height'] for p in mapped), default=0)
    H = min(max(known * 0.95, 0.62 * W + 2.5, 6.5), 17.0) if P.area > 180 else min(max(known, 5.5), 8.0)
    body = P
    if P.area > 220:
        s = round(min(max(0.30 * W, 4.0), 6.4), 1)
        q = _corners(P, front, s)
        if q:
            t = q[0] if len(q) == 1 or rnd.random() < 0.5 else q[1]
            TH = H + s * 1.1 + 4.5
            parts.append(_part(t, TH, 'tower', roof_shape='flat'))
            body = P.difference(t.buffer(0.005, join_style='mitre'))
            tops.append(
                _top(
                    'chapitel',
                    (t.centroid.x, t.centroid.y),
                    TH,
                    st['front'],
                    w=s,
                    h=round(s * (1.55 if slate else 1.0), 1),
                    st=0 if slate else 1,
                )
            )
    if not parts:
        st['gable_bells'] = 1
    d = -out[0], -out[1]  # the nave runs from the front inwards
    long_ = max(((x - fa[0]) * d[0] + (y - fa[1]) * d[1] for x, y in P.exterior.coords))
    side = [(x - fa[0]) * -d[1] + (y - fa[1]) * d[0] for x, y in P.exterior.coords]
    wide = max(side) - min(side)
    tc = (max(side) + min(side)) / 2
    if P.area > 350 and wide > 14 and long_ > 14:
        hw = min(max(wide * 0.26, 3.6), 6.5)

        def rect(s0, s1, t0, t1):
            return Polygon(
                [
                    (fa[0] + d[0] * s - d[1] * t, fa[1] + d[1] * s + d[0] * t)
                    for s, t in ((s0, t0), (s1, t0), (s1, t1), (s0, t1))
                ]
            )

        x0 = long_ * 0.58
        cross = unary_union([rect(-5, long_ + 5, tc - hw, tc + hw), rect(x0, x0 + 2 * hw, tc - wide, tc + wide)])
        aisles = [g for g in polygons(body.difference(cross)) if g.area > 14 and not g.buffer(-1.0).is_empty]
        nave = sound(body.difference(unary_union(aisles))) if aisles else body
        aisles = [sound(g) for g in aisles]
        for g in polygons(nave):
            parts.append(_part(g, H, 'nave', roof_shape='any'))
        for g in aisles:
            parts.append(_part(g, max(4.2, H * 0.60), 'aisle', roof_shape='any', cap=3.0))
        c = fa[0] + d[0] * (x0 + hw) - d[1] * tc, fa[1] + d[1] * (x0 + hw) + d[0] * tc
        if hw > 3.5 and nave.buffer(0.05).contains(Point(c).buffer(hw * 0.8)):
            r = round(hw * 0.80, 1)
            tan = math.tan(math.radians(st['pitch']))
            tops.append(
                _top(
                    'dome',
                    c,
                    H + hw * tan - 0.9,
                    st['front'],
                    r=r,
                    drum=round(r * 0.75, 1),
                    st=0 if slate else 1,
                    wall=f'wall:{wall}',
                    deep=round(max(1.2, (r + 0.4) * tan + 0.4), 1),
                )
            )
    else:
        parts += [
            _part(g, H, 'nave', roof_shape='gabled' if P.area < 350 and len(P.exterior.coords) < 8 else 'any')
            for g in polygons(body)
        ]
    parts += [_part(g, 5.0, 'annex', roof_shape='any') for g in rest]
    st['tops'] = tops
    return parts, st


def market(b, P, rest, centre, streets, rnd, spec):
    """market hall of iron and glass"""
    ax, L, _W = _axis(P)
    known = max(((p.get('map') or {}).get('height') or 0 for p in b['parts']), default=0)
    H = min(max(known - 2.0, 6.5), 12.0)
    pitch = 17
    tan = math.tan(math.radians(pitch))
    r = next((k * 0.5 for k in range(80, 1, -1) if not P.buffer(-k * 0.5).is_empty), 1.0)
    top = min(4.0, (r + 0.5) * tan)
    front = _front(P, streets)
    a, e = front
    st = {
        'family': 'mercado',
        'wall_mat': spec.get('wall_mat', rnd.choice([10, 4, 10])),
        'pitched': 1,
        'pitch': pitch,
        'cap': 4.0,
        'over': 0.5,
        'roof_mat': spec.get('roof_mat', 6),
        'shops': 0,
        'ground_h': H,
        'upper_h': 4.0,
        'front': math.atan2(-(e[0] - a[0]), e[1] - a[1]),
        'door': [(a[0] + e[0]) / 2, (a[1] + e[1]) / 2],
        'sign': name_on_wall(b.get('name'), 34),
    }
    c = P.buffer(-r * 0.85)
    c = (c if c.geom_type == 'Polygon' and not c.is_empty else P).representative_point()
    m = 0
    for k in range(int(L), 5, -1):  # the lantern: as long as fits
        if P.contains(
            LineString([(c.x - ax[0] * k / 2, c.y - ax[1] * k / 2), (c.x + ax[0] * k / 2, c.y + ax[1] * k / 2)]).buffer(
                max(2.4, r * 0.72)
            )
        ):
            m = k
            break
    if m:
        st['tops'] = [
            _top(
                'monitor',
                (c.x, c.y),
                H + top - 0.1,
                math.atan2(ax[1], ax[0]),
                L=float(m),
                w=3.2,
                deep=round(1.9 + 1.0 * tan, 1),
            )
        ]
    return [_part(P, H, 'hall', 1, roof_shape='any')] + [_part(g, 5.0, 'annex', roof_shape='any') for g in rest], st


def civic(b, P, rest, centre, streets, rnd, spec):
    """town hall, palace, school, museum...: one front with a middle part and a cornice"""
    kind = b['kind']
    front = _front(P, streets)
    a, e = front
    FL = math.dist(a, e)
    st = {
        'family': 'civic',
        'front': math.atan2(-(e[0] - a[0]), e[1] - a[1]),
        'door': [(a[0] + e[0]) / 2, (a[1] + e[1]) / 2],
        'centre': {
            'clock': int(kind in ('townhall', 'school', 'university')),
            'sign': name_on_wall(b.get('name'), 30),
            'order': int(kind in ('theatre', 'museum', 'university', 'government', 'townhall')),
        },
    }
    if kind == 'monastery' or kind == 'school':
        st['centre']['order'] = 0
    parts = b['parts']
    levels = max(p['floors_above'] for p in parts)
    if (
        kind in ('palace', 'townhall')
        and P.area > 600
        and FL > 22
        and spec.get('spires', 1)
        and len(parts) < 4
        and levels < 6
    ):
        st['pitched'], st['roof_mat'] = 1, 2
        s = 6.2
        q = _corners(P, front, s)
        if len(q) == 2:
            keep = []
            for p in parts:
                g = unary_union([Polygon(r['exterior'], r.get('holes', [])).buffer(0) for r in p['polys']]).difference(
                    unary_union(q).buffer(0.005, join_style='mitre')
                )
                if polygons(g):
                    keep.append({**p, 'polys': _part(g, 1, '')['polys']})
            parts = keep
            for t in q:
                parts.append(
                    {
                        'floors_above': levels + 1,
                        'role': 'main',
                        'spire': 1,
                        'map': {'roof_shape': 'flat'},
                        'polys': _part(t, 1, '')['polys'],
                    }
                )
            st['spires'] = [[round(t.centroid.x, 3), round(t.centroid.y, 3), s] for t in q]
    return parts, st


def name_on_wall(name, most):
    n = (name or '').split(',')[0].split('(')[0].strip(' .').upper()
    return n if 3 < len(n) <= most else ''


def design(b, centre, streets):
    """the plan of one landmark, or None for an ordinary building"""
    kind = b['kind']
    make = church if kind in CHURCH else market if kind in HALL else civic if kind in CIVIC else None
    above = [p for p in b['parts'] if p['floors_above'] > 0]
    if not make or not above:
        return None
    G = unary_union(
        [
            Polygon(q['exterior'], q.get('holes', q.get('interiors', []))).buffer(0.02, join_style='mitre')
            for p in above
            for q in p['polys']
        ]
    ).buffer(-0.02, join_style='mitre')
    pieces = sorted(polygons(sound(G) if make is church else G), key=lambda g: -g.area)
    if not pieces or pieces[0].area < 40:
        return None
    P = pieces[0].simplify(0.05)
    if make is market and P.area < 250:
        return None
    # (streets come in local coordinates)
    lines = [LineString([(x + centre[0], y + centre[1]) for x, y in s]) for s in streets]
    near = [s for s in lines if s.distance(P) < 40 and s.length > 0.01]
    parts, st = make(
        {**b, 'parts': above},
        P,
        pieces[1:],
        centre,
        near,
        random.Random('landmark' + b['ref']),
        b.get('landmark') or {},
    )
    return {'parts': parts, 'style': st}


# ======================================================================== facades (F: Facades, g: run, st: style)
def _pier_strips(F, g, st, us, z0, z1, m, w=0.34, d=0.16):
    for u in us:
        F.strip(m, max(0, u - w), min(g['L'], u + w), -0.1, d, z0, z1)


def iglesia(F, g, st):
    """the walls of a church"""
    L, z0, z1, role = g['L'], g['z0'], g['z1'], g['part_role']
    wall, low, brick = f'wall:{st["wall_mat"]}', g['z0'] < 0.01, st['wall_mat'] in (4, 5, 10)
    trim = 'stone' if brick else 'cornice'
    if not g['win'] and low:
        return
    if low:
        F.strip('dado:0', -0.08, L + 0.08, -0.12, 0.08, -1.2, 0.85)
        F.strip('stone', -0.11, L + 0.11, -0.1, 0.11, 0.85, 0.97)
    for y, a, b in ((0.10, 0.62, 0.50), (0.18, 0.34, 0.18), (0.28, 0.18, 0)):
        F.strip(trim, -y, L + y, -0.1, y, z1 - a, z1 - b)
    if role == 'tower':
        bell = min(4.4, L * 0.85)
        F.strip(trim, -0.14, L + 0.14, -0.1, 0.14, z1 - bell - 1.15, z1 - bell - 0.85)
        for a, b in ((-0.05, 0.55), (L - 0.55, L + 0.05)):  # corner piers
            F.strip(trim if not brick else wall, a, b, -0.1, 0.09, max(z0, 0.97), z1 - 0.62)
        n = 2 if L > 5.2 else 1
        w = round(min(1.25, (L - 1.8) / n - 0.4), 2)
        for i in range(n):
            u = L / 2 + (i - (n - 1) / 2) * (w + 0.65)
            z = round(z1 - bell - 0.45, 2)
            h = round(bell - 0.75, 2)
            F.cut(u, 0, w=w, h=h, z=z, arch='round', rec=0.55)
            F.put('louvre', u, 0, w=w, h=h, z=z)
            F.put('surround', u, 0, w=w, h=h, z=z, arch='round', st='flat', mat='stone')
        for k in range(1, int((z1 - bell - 2 - max(z0, 1)) / 4.6) + 1):
            z = max(z0, 0.97) + 4.6 * k
            if z < z1 - bell - 2.5:
                F.strip(trim, -0.10, L + 0.10, -0.1, 0.10, z, z + 0.22)
                F.cut(L / 2, 0, w=0.55, h=1.3, z=round(z - 2.6, 2), arch='round', rec=0.4)
                F.put('stained', L / 2, 0, w=0.55, h=1.3, z=round(z - 2.6, 2), rec=0.4)
        return
    if role == 'drum' or L < 2.2:
        return
    main = g['front'] == 1 and low and role == 'nave' and g['door_u'] is not None and L > 5
    if main:
        u = g['door_u']
        h = min(3.6, z1 - 2.6)
        w = 2.0
        F.cut(u, 0, w=w, h=h, z=0.0, arch='round', rec=0.5)
        F.put('church_door', u, 0, w=w, h=h)
        F.put('church_portal', u, 0, w=w, h=h, H=round(min(z1 - 0.8, h + 4.6), 1))
        r = round(min(1.15, L * 0.10), 2)
        z = h + 4.9 + r
        if z + r + 0.4 < z1 - 0.7:
            F.put('oculus', u, round(z, 2), r=r)
        if L > 9:
            q = [0.38, L - 0.38] + [x for x in (u - 3.3, u + 3.3) if 1.6 < x < L - 1.6]
            _pier_strips(F, g, st, q, 0.97, z1 - 0.62, trim)
            for x in ((u - 3.3) / 2, (L + u + 3.3) / 2):
                if min(x, L - x) > 1.7 and z1 > 7:
                    F.cut(x, 0, w=1.0, h=2.4, z=round(z1 * 0.48, 2), arch='round', rec=0.35)
                    F.put('stained', x, 0, w=1.0, h=2.4, z=round(z1 * 0.48, 2), rec=0.35)
                    F.put('surround', x, 0, w=1.0, h=2.4, z=round(z1 * 0.48, 2), arch='round', st='flat', mat='stone')
        if st.get('gable_bells'):
            F.put('espadana', u, z1 - 0.02, w=round(min(4.2, L * 0.6), 1), h=4.4, wall=wall)
        return
    n = max(1, round(L / 4.6))
    bw = L / n
    space = z1 - max(z0, 0.97) - 0.7
    if g['on_roof']:
        z0 += 0.9
        space -= 0.9
    if space < 1.5:
        return
    h = round(min(2.8 if role != 'annex' else 1.4, space * 0.62), 1)
    w = round(min(1.15, h * 0.48), 2)
    z = round(z1 - 0.95 - h, 2)
    for b in range(n):
        u = (b + 0.5) * bw
        F.cut(u, 0, w=w, h=h, z=z, arch='round', rec=0.35)
        F.put('stained', u, 0, w=w, h=h, z=z, rec=0.35, i=b % 3)
        F.put('surround', u, 0, w=w, h=h, z=z, arch='round', st='flat', mat='stone')
    if role in ('nave', 'aisle') and L > 6:
        _pier_strips(
            F,
            g,
            st,
            [min(max(b * bw, 0.34), L - 0.34) for b in range(n + 1)],
            max(z0, 0.97),
            z1 - 0.62,
            wall if brick else trim,
            d=0.22,
        )
    if low and L > 5 and g['street']:
        F.put('downpipe', 0.85, 0.02, h=round(z1 - 0.5, 2), bands=1)


def mercado(F, g, st):
    """the walls of a market hall"""
    L, z0, z1, low = g['L'], g['z0'], g['z1'], g['z0'] < 0.01
    wall = f'wall:{st["wall_mat"]}'
    if not g['win'] or L < 2:
        return
    for y, a, b in ((0.10, 0.70, 0.55), (0.20, 0.38, 0.20), (0.32, 0.20, 0)):
        F.strip('stone', -y, L + y, -0.1, y, z1 - a, z1 - b)
    if low:
        F.strip('dado:0', -0.06, L + 0.06, -0.12, 0.06, -1.2, 0.75)
    n = max(1, round(L / 4.4))
    bw = L / n
    for b in range(n + 1):
        u = min(max(b * bw, 0.42), L - 0.42)
        F.strip(wall, u - 0.42, u + 0.42, -0.1, 0.18, max(z0, 0.75), z1 - 0.70)
    if not low:
        return
    door = (
        min(range(n), key=lambda b: abs((b + 0.5) * bw - g['door_u']))
        if g['front'] == 1 and g['door_u'] is not None
        else n // 2
        if g['street'] and L > 12
        else None
    )
    w = round(min(3.2, bw - 1.2), 1)
    h = round(min(z1 - 2.7, 6.0), 1)
    for b in range(n):
        u = (b + 0.5) * bw
        if w < 1.0:
            continue
        if b == door and w > 1.9:
            F.cut(u, 0, w=2.2, h=3.2, z=0.0, arch='flat', rec=0.28)
            F.put('door', u, 0, w=2.2, h=3.2, st='iron', arch='flat', num=st['number'])
            F.put('canopy', u, 3.45, w=round(bw - 0.9, 1), d=2.0, st=0)
            if z1 > 7.4:
                k = round(z1 - (5.9 if g['front'] == 1 and st.get('sign') else 5.6), 1)  # (the name goes above it)
                if k > 1.2:
                    F.cut(u, 0, w=w, h=min(k, round(w * 0.75, 1)), z=4.4, arch='round', rec=0.28)
                    F.put('hall_window', u, 0, w=w, h=min(k, round(w * 0.75, 1)), z=4.4)
            if g['front'] == 1 and st.get('sign'):
                x = L / 2 if n < 3 else u
                F.put(
                    'lettering',
                    x,
                    round(z1 - 1.05, 2),
                    out=0.19,
                    text=st['sign'],
                    w=round(min(L * 0.8, 14, 2 * min(x, L - x) - 0.4), 1),
                    h=0.5,
                )
            continue
        F.cut(u, 0, w=w, h=h, z=0.95, arch='round', rec=0.28)
        F.put('hall_window', u, 0, w=w, h=h, z=0.95)
        F.put('surround', u, 0, w=w, h=h, z=0.95, arch='round', st='flat', mat='stone')


def centrepiece(F, g, st):
    """the middle of the main front of a public building: columns, pediment, clock or coat of arms, name"""
    c, L, z1 = st['centre'], g['L'], g['z1']
    if g['front'] != 1 or g['z0'] > 0.01 or g['door_u'] is None or L < 9:
        return
    w = round(min(max(L * 0.32, 5.0), 9.0), 1)
    u = L / 2
    F.put('fronton', u, z1, w=w, h=round(w * 0.21, 2), st=c['clock'])
    if c['sign']:
        w = round(min(L * 0.7, 13), 1)
        if F.clear(u - w / 2, u + w / 2, z1 - 1.0, z1 - 0.6, 0.28):  # (a single storey too low for a name goes without)
            F.put('lettering', u, round(z1 - 0.80, 2), out=0.03, text=c['sign'], w=w, h=0.38)


RUN = {'iglesia': iglesia, 'mercado': mercado}
BASE = {'walls': [10], 'ground_h': 5.0, 'upper_h': 4.0, 'pitched': 1, 'fr': 2, 'roof_mat': 0}
