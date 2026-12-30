"""An invented town with several styles side by side, to try zones and their transitions (scripts/style_map.py).

An avenue, a parallel street and crossing streets, 210 x 122 m. The zones lie next to each other from west to east. The buildings
arrive like those of a real place: footprints without any architecture, which prep.py decides from the zones.

usage: python scripts/mixed_town.py <name> [--zones suburb,urban,business] [--transition 90] [--mix 1.0] [--seed 3]
writes data/gen/<name>_{buildings,streets,zones}.json; then, like scripts/generate.py:
  prep.py data/gen/<name>_buildings.json 1e6 data/gen/<name>.json --osm data/gen/<name>_streets.json --ring 0 --zones data/gen/<name>_zones.json
  prep_site.py data/gen/<name>.json <buildings> <streets> - data/gen/site_<name>.json --zones data/gen/<name>_zones.json
--build runs those two and Blender (out/<name>.blend, out/<name>_*.png); --photos aerial,street picks the photos
"""

import json, math, os, random, subprocess, sys
import style_map

ROOT = style_map.ROOT
X, Y0, Y1 = 105.0, -38.0, 84.0
AVENUE, STREET, CROSS = 11.0, 7.0, 7.5  # half distances between the building lines
CROSSES = [-66.0, 4.0, 72.0]
ROWS = [
    (-AVENUE, -1, 24),
    (AVENUE, 1, 20),
    (52.0 - STREET, -1, 19),
    (52.0 + STREET, 1, 20),
]  # building line, direction away from the street, depth of the plots
SHAPES = {
    'suburb': ((14, 17), (9, 11), (8, 9.5), 4.0),
    'village': ((11, 15), (8, 10), (6, 7), 1.6),
    'business': ((25, 30), (22, 26), (17, 19), 1.2),
    'industrial': ((26, 32), (23, 28), (17, 18.5), 1.0),
    'medieval': ((7.5, 10), None, (9, 11), 0.0),
    'andalusian': ((9, 15), None, (11, 14), 0.0),
    'seaside': ((10, 17), None, (11, 14), 0.5),
    'urban': ((14, 21), None, (13, 16), 0.0),
}  # plot, house (None: from side to side), depth, front garden


def opt(a, name, default):
    return type(default)(a[a.index(name) + 1]) if name in a else default


def main():
    a = sys.argv[1:]
    name = a[0]
    styles, width, mix, seed = (
        opt(a, '--zones', 'suburb,urban,business').split(','),
        opt(a, '--transition', 90.0),
        opt(a, '--mix', 1.0),
        opt(a, '--seed', 3),
    )
    n = len(styles)
    xs = [-X - 200] + [-X + 2 * X * i / n for i in range(1, n)] + [X + 200]
    zones = {
        'type': 'FeatureCollection',
        'crs': 'local',
        'style_defaults': {'style': styles[0], 'transition_m': width, 'mix': mix, 'heights': 'style', 'lang': 'es'},
        'features': [
            {
                'type': 'Feature',
                'properties': {'name': s, 'style': s},
                'geometry': {
                    'type': 'Polygon',
                    'coordinates': [[[x0, -300], [x1, -300], [x1, 300], [x0, 300], [x0, -300]]],
                },
            }
            for s, x0, x1 in zip(styles, xs, xs[1:])
        ],
    }
    m = style_map.StyleMap(zones)
    rnd = random.Random(seed)
    buildings, k = [], 0
    edges = [-X] + [c for q in CROSSES for c in (q - CROSS, q + CROSS)] + [X]
    for r, (y, away, depth) in enumerate(ROWS):
        for x0, x1 in zip(edges[::2], edges[1::2]):
            x = x0
            while x1 - x > 7:
                k += 1
                key = f'{r}{k}'
                s = m.style_of(key, x + 9, y + away * 8)
                w, house, d, setback = SHAPES[s]
                w = rnd.uniform(*w)
                if x1 - x - w < 7.5:  # the last plot takes the rest, or shares it
                    w = x1 - x if x1 - x < w * 1.35 else (x1 - x) / 2
                hw = w if not house else min(w - 1.5, rnd.uniform(*house))
                hd = min(depth - setback, rnd.uniform(*d))
                u = x + (w - hw) / 2
                v = sorted((y + away * setback, y + away * (setback + hd)))
                if hw > 5:
                    gap = 0.01 if not house else 0
                    poly = [[u + gap, v[0]], [u + hw - gap, v[0]], [u + hw - gap, v[1]], [u + gap, v[1]]]
                    poly = [[round(p, 3), round(q, 3)] for p, q in poly]
                    c = [sum(p[i] for p in poly) / 4 for i in (0, 1)]
                    ref = next(
                        q for q in (f'MIX{key}-{i}' for i in range(5000)) if m.style_of(q, *c) == s or i_far(m, s, c)
                    )
                    f = [{'exterior': poly, 'holes': []}]
                    buildings.append(
                        {
                            'ref': ref,
                            'year': 1970,
                            'use': 'residential',
                            'footprint': f,
                            'parts': [{'floors_above': 3, 'polys': f}],
                        }
                    )
                x += w
    ways, nodes, ids = [], [], {}

    def road(pts, hw, nm, **t):
        for q in pts:
            if q not in ids:
                ids[q] = len(ids) + 1
                nodes.append({'id': ids[q], 'xy': list(q), 'tags': {}})
        ways.append(
            {
                'nodes': [ids[q] for q in pts],
                'pts': [list(q) for q in pts],
                'tags': {'highway': hw, 'name': nm, **{k.replace('__', ':'): v for k, v in t.items()}},
            }
        )

    xs = [-X - 20, *CROSSES, X + 20]
    road([(q, 0.0) for q in xs], 'tertiary', 'Avenida del Puerto', lanes='2', width='6.6', parking__both='parallel')
    road([(q, 52.0) for q in xs], 'residential', 'Calle Nueva', lanes='2', width='6.0')
    for i, q in enumerate(CROSSES):
        road(
            [(q, Y0 - 20), (q, 0.0), (q, 52.0), (q, Y1 + 20)],
            'residential',
            ['Calle Norte', 'Calle del Olmo', 'Calle Real'][i],
            lanes='2',
            width='6.0',
            parking__right='parallel',
        )
        for dx in (-9.5, 9.5):
            nodes.append({'id': 1000 + len(nodes), 'xy': [q + dx, 0.0], 'tags': {'highway': 'crossing'}})
    box = [-X, Y0, X, Y1]
    g = {'x0': -X - 20, 'y0': Y0 - 20, 'step': 10.0}
    meta = {'center': [0, 0], 'crs': 'local', 'site_box': box}
    out = os.path.join(ROOT, 'data', 'gen')
    os.makedirs(out, exist_ok=True)
    os.makedirs(os.path.join(ROOT, 'out'), exist_ok=True)
    dump = lambda part, o: json.dump(
        o, open(os.path.join(out, f'{name}_{part}.json'), 'w', encoding='utf-8'), ensure_ascii=False
    )
    dump('buildings', {**meta, 'buildings': buildings})
    dump('zones', zones)
    dump(
        'streets',
        {'center_utm': [0, 0], 'ways': ways, 'nodes': nodes, 'relief': {**g, 'h': [[0.0] * 26 for _ in range(18)]}},
    )
    print(len(buildings), 'buildings', styles, f'transition {width:g} m, mix {mix:g}')
    if '--build' in a:
        b, s, z, i = (f'data/gen/{name}{q}.json' for q in ('_buildings', '_streets', '_zones', ''))
        for cmd in (
            ['scripts/prep.py', b, '1e6', i, '--osm', s, '--ring', '0', '--zones', z],
            ['scripts/prep_site.py', i, b, s, '-', f'data/gen/site_{name}.json', '--zones', z],
        ):
            subprocess.run([sys.executable, *cmd], cwd=ROOT, check=True)
        f = os.path.join(out, f'{name}.json')
        d = json.load(open(f, encoding='utf-8'))
        d['style']['shots'] = {
            'aerial': [[-20, -165, 150], [6, 22, 8], 34],
            'west': [[-104, -1.7, 2.2], [-40, 4, 5], 22],
            'middle': [[-52, -5.5, 2.0], [30, 5, 9], 24],
            'east': [[-8, -6, 2.4], [70, 6, 16], 22],
        }
        if '--photos' in a:
            d['style']['shots'] = {q: d['style']['shots'][q] for q in opt(a, '--photos', '').split(',')}
        json.dump(d, open(f, 'w', encoding='utf-8'))
        subprocess.run(
            [
                sys.executable,
                'blender/build.py',
                '--',
                i,
                f'out/{name}',
                '--shots',
                *(['--no-export'] if '--no-export' in a else []),
                *(['--draft'] if '--draft' in a else []),
            ],
            cwd=ROOT,
            check=True,
        )


def i_far(m, s, c):
    """no reference can give this style here (the plot was picked a few metres away)"""
    return s not in m.shares(*c)


if __name__ == '__main__':
    main()
