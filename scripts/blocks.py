"""Large places in blocks. The whole place is planned once (prep.py --block, prep_site.py): the looks of every building, the streets,
where everything stands. Then the plan is cut in square blocks that Blender builds one by one, with little memory and several at a
time. Every building, tree and bench belongs to one block, and the ground is cut exactly at the border, so nothing is made twice and
there is no seam.

usage: python scripts/blocks.py <plan.json> <folder>      site_<plan>.json next to it; writes <folder>/<block>.json, site_<block>.json

A block is {id, box [x0, y0, x1, y1] in the frame of the plan, closest: the closest level of detail it is built with, 0 or 1}.
What stands within HALO metres of a block comes along, marked, so that both sides of a border solve collisions alike; it is not built. Other lists of the plan go by the building of each row ("bid"), those of the site by the
place of each row ("p").
"""

import json, math, os, sys
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from shapely.strtree import STRtree

HALO = 5.0
PLANNED = (
    'buildings',
    'parts',
    'segments',
    'openings',
    'trims',
    'decor',
    'shops',
    'props',
    'street',
)  # the lists with a rule of their own in split


def cells(core, size, ring, middle=0.0):
    """blocks that cover what lies within ring metres of the buildings in core, and those within `middle` metres of them"""
    all_ = unary_union(core)
    x0, y0, x1, y1 = all_.bounds
    x0, y0, x1, y1 = math.floor(x0 - ring), math.floor(y0 - ring), math.ceil(x1 + ring), math.ceil(y1 + ring)
    n, m = max(1, round((x1 - x0) / size)), max(1, round((y1 - y0) / size))
    k = math.ceil(middle / size)

    def cut(a, b, n, i):
        return round(a + (b - a) * i / n)

    tree, inner, outer = STRtree(core), [], []
    for j in range(-k, m + k):
        for i in range(-k, n + k):
            b = [cut(x0, x1, n, i), cut(y0, y1, m, j), cut(x0, x1, n, i + 1), cut(y0, y1, m, j + 1)]
            q = box(*b)
            d = q.distance(core[tree.nearest(q)])
            c = {'id': f'{i + k:02d}_{j + k:02d}', 'box': b, 'closest': 0 if d < ring else 1}
            (inner if d < ring else outer).append(c)
    near = area(inner).buffer(0.5) if inner else Polygon()

    def filled(g):
        return unary_union([Polygon(p.exterior) for p in getattr(g, 'geoms', [g])])

    ring_ = [c for c in outer if middle and box(*c['box']).distance(near) < middle]
    everything = filled(area(inner + ring_))  # (no holes: a park between the houses belongs to them)
    core_ = filled(area(inner))
    out = inner
    for c in outer:
        p = box(*c['box']).representative_point()
        if everything.contains(p):
            out.append({**c, 'closest': 0 if core_.contains(p) else 1})
    return sorted(out, key=lambda c: c['id'])


def area(cs):
    return unary_union([box(*c['box']) for c in cs])


def owner(cs, p):
    """the block of a point: the one it lies in, or the closest"""
    for c in cs:
        x0, y0, x1, y1 = c['box']
        if x0 <= p[0] < x1 and y0 <= p[1] < y1:
            return c['id']
    return min(
        cs,
        key=lambda c: math.hypot(
            max(c['box'][0] - p[0], 0, p[0] - c['box'][2]), max(c['box'][1] - p[1], 0, p[1] - c['box'][3])
        ),
    )['id']


def _polys(g):
    return [h for h in getattr(g, 'geoms', [g]) if h.geom_type == 'Polygon' and h.area > 0.02]


def _lines(g):
    return [h for h in getattr(g, 'geoms', [g]) if h.geom_type == 'LineString' and h.length > 0.02]


def split(plan, site):
    """[(block, plan of it, site of it)]"""
    cs = plan['site_cells']
    shapes = {}
    for p in plan['parts']:
        shapes.setdefault(p['bid'], []).append(Polygon(p['poly']).buffer(0))
    home = {bid: owner(cs, unary_union(gs).centroid.coords[0]) for bid, gs in shapes.items()}
    T = site['terrain']
    out = []
    cuts = {}
    for c in site['crossings']:
        cuts.setdefault(owner(cs, [(a + b) / 2 for a, b in zip(c['a'], c['b'])]), []).append(c)
    everywhere = {k: [Polygon(p[0], p[1:]).buffer(0) for p in v['polys']] for k, v in site['areas'].items()}
    trees = {k: STRtree(g) for k, g in everywhere.items()}
    for c in cs:
        B = box(*c['box'])
        x0, y0, x1, y1 = c['box']
        mine = {bid for bid, i in home.items() if i == c['id']}
        near = unary_union([B] + [g for bid in mine for g in shapes[bid]]).buffer(HALO)
        nb = near.bounds

        def rows(rs, own, at):
            """the rows of this block, and those next to it marked as halo, in the order of the plan"""
            r = []
            for q in rs:
                p = at(q)
                if own(q):
                    r.append(q)
                elif nb[0] < p[0] < nb[2] and nb[1] < p[1] < nb[3] and near.contains(Point(p[0], p[1])):
                    r.append({**q, 'halo': 1})
            return r

        def by_bid(q):
            return q['bid'] in mine

        def here(q):
            return owner(cs, q['p']) == c['id'] if 'p' in q else owner(cs, (q['x'], q['y'])) == c['id']

        number, parts, segs = {}, [], []
        for i, p in enumerate(plan['parts']):
            if p['bid'] in mine:
                number[i] = len(parts)
                parts.append(p)
        for s in plan['segments']:
            if s['bid'] in mine:
                segs.append({**s, 'part': number[s['part']]})
        more = {
            k: [dict(q) for q in v if q['bid'] in mine]
            for k, v in plan.items()
            if k not in PLANNED and isinstance(v, list) and v and isinstance(v[0], dict) and 'bid' in v[0]
        }
        for q in more.get('roofs', []):
            q['parts'] = [number[i] for i in q['parts']]
        P = {
            **{k: v for k, v in plan.items() if k not in ('site_cells', 'shops')},
            **more,
            'site_box': c['box'],
            'closest': c['closest'],
            'parts': parts,
            'segments': segs,
            'buildings': [b for b in plan['buildings'] if b['bid'] in mine],
            'shops': [],
            'openings': rows(plan['openings'], by_bid, lambda q: q['p']),
            'trims': rows(plan['trims'], by_bid, lambda q: q['c']),
            'decor': rows(plan['decor'], by_bid, lambda q: q['p']),
        }

        def crop(a0, b0, a1, b1):
            i0, j0 = max(0, round((a0 - T['x0']) / T['step'])), max(0, round((b0 - T['y0']) / T['step']))
            i1, j1 = (
                min(T['nx'] - 1, round((a1 - T['x0']) / T['step'])),
                min(T['ny'] - 1, round((b1 - T['y0']) / T['step'])),
            )
            return {
                'x0': T['x0'] + i0 * T['step'],
                'y0': T['y0'] + j0 * T['step'],
                'step': T['step'],
                'nx': i1 - i0 + 1,
                'ny': j1 - j0 + 1,
                **{k: [r[i0 : i1 + 1] for r in T[k][j0 : j1 + 1]] for k in ('h', 'road') if k in T},
            }

        areas = {}
        for k, v in site['areas'].items():
            q = []
            for i in trees[k].query(B, predicate='intersects') if everywhere[k] else []:
                for g in _polys(everywhere[k][i].intersection(B)):
                    g = orient(g, 1.0)
                    q.append(
                        [
                            [[round(x, 3), round(y, 3)] for x, y in list(r.coords)[:-1]]
                            for r in (g.exterior, *g.interiors)
                        ]
                    )
            areas[k] = {'dz': v['dz'], 'polys': q}
        more = {
            k: [q for q in v if here(q)]
            for k, v in site.items()
            if k not in PLANNED and isinstance(v, list) and v and isinstance(v[0], dict) and 'p' in v[0]
        }
        inside = B.buffer(-0.01)

        def clip(ls):
            return [
                (i, [list(p) for p in g.coords])
                for i, l in enumerate(ls)
                for g in _lines(LineString(l).intersection(inside))
            ]

        W = clip(site['walls'])
        S = {
            **{k: v for k, v in site.items() if k not in ('points', 'stops', 'context')},
            **more,
            'box': c['box'],
            'terrain': crop(x0, y0, x1, y1),
            'areas': areas,
            'wear': [
                q
                for q in site.get('wear', [])
                if min(p[0] for p in q['q']) < x1
                and max(p[0] for p in q['q']) > x0
                and min(p[1] for p in q['q']) < y1
                and max(p[1] for p in q['q']) > y0
            ],  # (what reaches over the border is cut by the ground of each block)
            'crossings': cuts.get(c['id'], []),
            'curb_lines': [p for _, p in clip(site['curb_lines'])],
            'axes': [p for _, p in clip(site['axes'])],
            'walls': [p for _, p in W],
            'wall_ids': [i for i, _ in W],
            'context': [q for q in site['context'] if owner(cs, Polygon(q['poly']).centroid.coords[0]) == c['id']],
            'props': rows(site['props'], here, lambda q: (q['x'], q['y'])),
            'street': rows(site['street'], here, lambda q: q['p']),
        }
        out.append((c, P, S))
    return out


def write(path, folder):
    """the blocks of a plan as files; -> [block]. A block whose plan did not change keeps its files, and their dates"""
    with open(path, encoding='utf-8') as f:
        plan = json.load(f)
    with open(os.path.join(os.path.dirname(path), 'site_' + os.path.basename(path)), encoding='utf-8') as f:
        site = json.load(f)
    os.makedirs(folder, exist_ok=True)
    cs = []
    for c, P, S in split(plan, site):
        for name, d in ((f'{c["id"]}.json', P), (f'site_{c["id"]}.json', S)):
            text = json.dumps(d)
            p = os.path.join(folder, name)
            if not os.path.exists(p) or open(p, encoding='utf-8').read() != text:
                with open(p, 'w', encoding='utf-8') as f:
                    f.write(text)
        cs.append(c)
        print(f'block {c["id"]}: {len(P["buildings"])} buildings, closest level {c["closest"]}', flush=True)
    return cs


if __name__ == '__main__':
    write(sys.argv[1], sys.argv[2])
