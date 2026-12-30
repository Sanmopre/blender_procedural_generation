"""A detailed district of a real place, from a few streets to a whole city, for other programs (the tileset pipeline calls it). This is the stable way in:
what happens behind it may change with every version, the request and the package it writes only with CONTRACT.

usage: python scripts/district.py <request.json> <package folder> [--blender <blender executable>] [--jobs <Blenders at the same time>]
       python scripts/district.py --contract                              prints the contract number

request.json, coordinates in metres in the projected system "crs" (absolute, not local):
  contract    2
  name        letters, digits, "_" and "-"
  crs         "EPSG:25830"
  center      [E, N]; radius: the buildings whose centre is this near are built, and every one that reaches into the
              streets around them (ring, default 25 m)
  middle      metres around that where everything is built without the closest level of detail; optional, default 0
  block       size of the blocks in metres; optional, default 100. The place is planned once and built block by block (blocks.py)
  dem         orthometric heights, GeoTIFF in crs
  style       name of a file in styles/, or path of one (relative to the request); optional
  zones       GeoJSON with styles by area (prep.py --zones); optional
  years       [[from, to, weight], ...] for the buildings without a year; optional
  buildings   [{ref, use, year (or null), dwellings, units, parts: [{floors_above, polys: [{exterior, holes}], and what the map
                knows: height, roof_height (metres), roof_shape, roof_colour, roof_material, colour, material}],
                kind (church, market, townhall, palace, theatre...: scripts/landmarks.py), name,
                style (what is already decided about it, such as {"family": "civic"}); all but ref and parts are optional}]
  ways        [{id, pts, nodes (one id per point: ways that share one meet there), tags (OpenStreetMap; stairs are
                highway=steps, bridges bridge=yes)}]
  nodes       [{id, xy, tags}]; a natural=tree with height and diameter_crown (metres) is drawn that high and wide
  trees       "surveyed": the trees of "nodes" are all there are, none is made up in streets, squares and yards; optional
  roads       the streets as a curated network, the same that traffic simulations use; optional. Then the roadway, its kerbs, junctions
              and paint come from here, and the car streets of "ways" are only used for bridges and names:
                streets [{id, pts (the middle between the kerbs), highway, oneway, lanes, lane_width, width (kerb to kerb), park [left, right],
                bridge, tunnel}], junctions [{id, kind, highway, xy, rings, bridge}] (the paved area, where the streets end),
                marks [{kind (lane, centre, edge, stop, yield, zebra), pts, width, dash}] (stop, yield and zebra: across the street),
                islands [{id, kind, rings}] (roundabout; median: paved round the edge)
  credits     lines about where the data comes from; optional
  states      false: no damaged and collapsed versions of the buildings; optional, default true

The package folder gets
  district.json   contract, name, crs, origin [E, N, height], generator {commit}, footprints (the ground it covers,
                  rings in crs),
                  buildings [{ref, base, parts: [{height, poly}] (the plain volumes), height (metres), levels, and what the request
                  knows: name, use, year_built}], materials {glTF material: what it is made
                  of}, lod_ranges {group: [[from, to] metres]}, credits, blocks [{id, uri, box [x0, y0, x1, y1] in crs, closest (its
                  closest level of detail, 0 or 1), triangles, states (uri)}]
  blocks/*.glb    x east, y up, z south, metres from origin. Nodes: extras lod_group, lod (0 = closest); B_<ref> holds a building
                  with B_<ref>_LOD<n> and B_<ref>_kits_LOD<n> (one child per repeated piece, which share their mesh);
                  Site_Ground is the ground
  blocks/*_states.glb  the buildings of the block after an explosion, to show in their place: nodes B_<ref>_damaged and B_<ref>_collapsed
                  (extras state), with the same levels of detail as children (scripts/damage.py)
  blocks/textures/  the pictures of all blocks
  work/           the plan, the logs, and what is needed to go on after a stop: the same request again builds only the blocks that are
                  missing or have changed
"""

import concurrent.futures, glob, hashlib, importlib.util, json, os, random, re, shutil, subprocess, sys, time

CONTRACT = 2
MEMORY = 6.5  # GB that one Blender with a block of 100 m needs at most
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'blender'))
YEARS = [[1880, 1935, 0.6], [1945, 1961, 0.12], [1962, 1990, 0.2], [1993, 2015, 0.08]]


MAPPED = ('height', 'roof_height', 'roof_shape', 'roof_colour', 'roof_material', 'colour', 'material')


def run(*a):
    print('+', *a, flush=True)
    subprocess.run([str(x) for x in a], cwd=ROOT, check=True)


def option(argv, name):
    if name in argv:
        i = argv.index(name)
        v = argv[i + 1]
        del argv[i : i + 2]
        return v


def commit():
    r = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() or None


def textures(py):
    """downloaded and derived once, and again (only what is missing) when a newer version asks for other ones"""
    h = hashlib.sha256()
    for f in (
        'assets/manifest.json',
        'scripts/assets.py',
        'scripts/make_textures.py',
        'scripts/paving_textures.py',
        'scripts/decor_textures.py',
        'scripts/detail_textures.py',
        'scripts/foliage.py',
        'scripts/make_trees.py',
        'scripts/tree_pictures.py',
        'scripts/tree_table.py',
        'scripts/world_textures.py',
        'scripts/wear_textures.py',
        'scripts/shop_textures.py',
        'scripts/shop_atlas.py',
        'assets/shops/goods.jpg',
    ):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            with open(p, 'rb') as g:
                h.update(g.read())
    stamp = os.path.join(ROOT, 'textures', 'generated', 'made_for.txt')
    if os.path.exists(stamp):
        with open(stamp) as f:
            if f.read() == h.hexdigest():
                return
    run(py, 'scripts/assets.py')
    run(py, 'scripts/make_textures.py')
    with open(stamp, 'w') as f:
        f.write(h.hexdigest())


def convert(q, folder, style):
    """request -> the inputs of prep.py and prep_site.py"""
    cx, cy = q['center']
    cat = []
    for b in q['buildings']:
        year = b.get('year')
        if not year and not q.get('zones'):  # plausible and always the same for one building
            rnd = random.Random('year' + b['ref'])
            a, z, _ = rnd.choices(q.get('years') or YEARS, [y[2] for y in q.get('years') or YEARS])[0]
            year = rnd.randint(a, z)
        parts = [
            {
                'id': f'{b["ref"]}_{i}',
                'floors_above': int(p['floors_above']),
                'floors_below': 0,
                'polys': p['polys'],
                'map': {k: p[k] for k in MAPPED if p.get(k)},
            }
            for i, p in enumerate(b['parts'])
        ]
        cat.append(
            {
                'ref': b['ref'],
                'use': b.get('use') or '',
                'condition': '',
                'year': year,
                'dwellings': b.get('dwellings'),
                'units': b.get('units'),
                'floors_above': max(p['floors_above'] for p in parts),
                'footprint': [r for p in parts for r in p['polys']],
                'parts': parts,
                **{k: b[k] for k in ('style', 'kind', 'name') if b.get(k)},
            }
        )

    def local(pts):
        return [[round(x - cx, 3), round(y - cy, 3)] for x, y in pts]

    osm = {
        'center_utm': [cx, cy],
        'half': q['radius'] + 200,
        'ways': [{**w, 'pts': local(w['pts'])} for w in q['ways']],
        'nodes': [{**n, 'xy': local([n['xy']])[0]} for n in q['nodes']],
        'style': {k: v for k, v in style.items() if k not in ('seed', 'layout', 'shots')},
        'blend_border': 10.0,
        'street_seed': sum(ord(c) * 31 ** (i % 5) for i, c in enumerate(q['name'])) % 100000,
    }
    if q.get('trees'):
        osm['trees'] = q['trees']
    if q.get('roads'):
        n = q['roads']
        osm['roads'] = {
            'streets': [{**r, 'pts': local(r['pts'])} for r in n['streets']],
            'junctions': [
                {**r, 'xy': local([r['xy']])[0], 'rings': [local(p) for p in r['rings']]} for r in n['junctions']
            ],
            'marks': [{**r, 'pts': local(r['pts'])} for r in n['marks'] if len(r['pts']) > 1],
            'islands': [{**r, 'rings': [local(p) for p in r['rings']]} for r in n['islands']],
        }
    for name, d in (('buildings', {'crs': q['crs'], 'center': [cx, cy], 'buildings': cat}), ('streets', osm)):
        with open(os.path.join(folder, f'{name}.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f)


def code():
    """what the look of a block depends on besides its plan"""
    h = hashlib.sha256()
    for p in sorted(glob.glob(os.path.join(ROOT, 'blender', '*.py'))) + [
        os.path.join(ROOT, 'textures', 'generated', 'made_for.txt')
    ]:
        with open(p, 'rb') as f:
            h.update(f.read())
    return h.hexdigest()


def jobs():
    """how many Blenders this computer takes: two processors and MEMORY for each"""
    try:
        free = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 1e9
    except (AttributeError, ValueError):  # Windows
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
                (k, ctypes.c_ulonglong)
                for k in ('total', 'free', 'page', 'page_free', 'virtual', 'virtual_free', 'extended')
            ]

        s = Status()
        s.length = ctypes.sizeof(Status)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
        free = s.total / 1e9
    return max(1, min((os.cpu_count() or 2) // 2, int(free / MEMORY)))


def build(start, cs, work, out, n):
    """the models of the blocks, n at a time; those that are there already stay"""
    same = code()
    todo = []
    for c in cs:
        h = hashlib.sha256(same.encode())
        for f in (f'{c["id"]}.json', f'site_{c["id"]}.json'):
            with open(os.path.join(work, 'blocks', f), 'rb') as g:
                h.update(g.read())
        c['stamp'], c['made'] = h.hexdigest(), os.path.join(work, 'blocks', f'{c["id"]}.done')
        if os.path.exists(c['made']) and os.path.exists(os.path.join(out, f'{c["id"]}.glb')):
            with open(c['made']) as f:
                if f.read() == c['stamp']:
                    continue
        todo.append(c)
    print(f'{len(cs)} blocks, {len(cs) - len(todo)} of them already built; {n} at a time', flush=True)
    t0, count = time.time(), 0

    def one(c):
        glb, log = os.path.join(out, f'{c["id"]}.glb'), os.path.join(work, 'blocks', f'{c["id"]}.log')
        for f in (glb, c['made']):
            if os.path.exists(f):
                os.remove(f)
        with open(
            log, 'w', encoding='utf-8'
        ) as f:  # (the pictures as they are: whoever makes the tiles compresses them once)
            subprocess.run(
                [*start, '--', os.path.join(work, 'blocks', f'{c["id"]}.json'), glb[:-4], '--no-webp'],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.STDOUT,
            )
        for f in (glb[:-4] + '.blend', glb[:-4] + '.blend1'):
            if os.path.exists(f):
                os.remove(f)
        if not os.path.exists(glb):
            return log
        with open(c['made'], 'w') as f:
            f.write(c['stamp'])

    failed = []
    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        for r in concurrent.futures.as_completed([pool.submit(one, c) for c in todo]):
            count += 1
            if r.result():
                failed.append(r.result())
            print(f'  block {count}/{len(todo)}, {time.time() - t0:.0f} s', flush=True)
    if failed:
        sys.exit(
            'Blender wrote no model for ' + ', '.join(failed) + ' (the same call again builds only what is missing)'
        )


def ruins(cs, work, out):
    """the damaged and collapsed versions of the buildings of each block, made from its model; those that are there already stay"""
    with open(os.path.join(ROOT, 'scripts', 'damage.py'), 'rb') as f:
        same = hashlib.sha256(f.read()).hexdigest()
    todo = []
    for c in cs:
        c['states'], done, stamp = (
            f'{c["id"]}_states.glb',
            os.path.join(work, 'blocks', f'{c["id"]}_states.done'),
            same + c['stamp'],
        )
        if os.path.exists(done):
            with open(done) as f:
                n, was = f.read().split(' ', 1)
            if was == stamp and (n == '0' or os.path.exists(os.path.join(out, c['states']))):
                c['states'] = c['states'] if n != '0' else None
                continue
        todo.append((c, done, stamp))
    if not todo:
        return
    t0 = time.time()
    print(f'damaged and collapsed buildings of {len(todo)} blocks', flush=True)

    def one(c, done, stamp):
        plan, glb = os.path.join(work, 'blocks', f'{c["id"]}.json'), os.path.join(out, c['states'])
        if os.path.exists(glb):
            os.remove(glb)
        r = subprocess.run(
            [
                sys.executable,
                os.path.join(ROOT, 'scripts', 'damage.py'),
                os.path.join(out, f'{c["id"]}.glb'),
                plan,
                os.path.join(work, 'blocks', f'site_{c["id"]}.json'),
                glb,
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        if r.returncode:
            return f'{c["id"]}: {r.stderr[-600:]}'
        n = int(r.stdout.split()[0])
        c['states'] = c['states'] if n else None
        with open(done, 'w') as f:
            f.write(f'{n} {stamp}')

    with concurrent.futures.ThreadPoolExecutor(max(1, min(os.cpu_count() or 2, 2 * jobs()))) as pool:
        failed = [e for e in pool.map(lambda t: one(*t), todo) if e]
    if failed:
        sys.exit('no damaged buildings for block ' + '\n'.join(failed))
    print(f'  {time.time() - t0:.0f} s', flush=True)


def describe(q, work, out, cs):
    """district.json of what was built"""
    import blocks, lod, share_textures, surfaces

    name = q['name']
    with open(os.path.join(work, f'{name}.json'), encoding='utf-8') as f:
        inp = json.load(f)
    with open(os.path.join(work, f'site_{name}.json'), encoding='utf-8') as f:
        site = json.load(f)
    ox, oy = inp['center_utm']

    def to(pts):
        return [[round(x + ox, 3), round(y + oy, 3)] for x, y in pts]

    materials, built = {}, []
    for c in cs:
        g = share_textures.read_glb(os.path.join(out, f'{c["id"]}.glb'))[0]

        def count(p):
            return g['accessors'][p['indices']]['count'] // 3 if 'indices' in p else 0

        mesh = [sum(count(p) for p in m['primitives']) for m in g['meshes']]
        used = g['materials'] + (
            share_textures.read_glb(os.path.join(out, c['states']))[0]['materials'] if c.get('states') else []
        )
        materials |= {m['name']: surfaces.of(m['name']) for m in used}
        x0, y0, x1, y1 = c['box']
        built.append(
            {
                'id': c['id'],
                'uri': f'blocks/{c["id"]}.glb',
                'box': [x0 + ox, y0 + oy, x1 + ox, y1 + oy],
                'closest': c['closest'],
                'triangles': sum(mesh[n['mesh']] for n in g['nodes'] if 'mesh' in n),
                **({'states': f'blocks/{c["states"]}'} if c.get('states') else {}),
            }
        )
    ground, parts = blocks.area(cs), {}
    for p in inp['parts']:
        parts.setdefault(p['bid'], []).append({'height': round(p['height'], 3), 'poly': to(p['poly'])})
    asked = {b['ref']: b for b in q['buildings']}

    def known(ref, p):
        b = asked.get(ref, {})
        return {
            'height': round(max(x['height'] for x in p), 2),
            'levels': max((int(x['floors_above']) for x in b.get('parts', ())), default=0),
            **{to: b[k] for k, to in (('name', 'name'), ('use', 'use'), ('year', 'year_built')) if b.get(k)},
        }

    return {
        'contract': CONTRACT,
        'name': name,
        'crs': q['crs'],
        'origin': [ox, oy, site['z0']],
        'heights': 'orthometric',
        'generator': {'name': 'blender_procedural_generation', 'commit': commit()},
        'footprints': [to(p.exterior.coords[:-1]) for p in getattr(ground, 'geoms', [ground])],
        'buildings': [
            {
                'ref': st['ref'],
                'base': round(site['z0'] + site['bases'].get(str(st['bid']), 0.0), 3),
                'parts': parts[st['bid']],
                **known(st['ref'], parts[st['bid']]),
            }
            for st in inp['buildings']
        ],
        'materials': materials,
        'lod_ranges': lod.RANGES,
        'credits': ['Detailed districts: textures and models by Poly Haven (polyhaven.com), CC0 1.0']
        + q.get('credits', []),
        'blocks': built,
    }


def main():
    argv = sys.argv[1:]
    if '--contract' in argv:
        print(CONTRACT)
        return
    blender, n = option(argv, '--blender'), option(argv, '--jobs')
    request, out = os.path.abspath(argv[0]), os.path.abspath(argv[1])
    with open(request, encoding='utf-8') as f:
        q = json.load(f)
    if q.get('contract') != CONTRACT:
        sys.exit(
            f'the request follows contract {q.get("contract")}, this generator {CONTRACT}: update the program that wrote it'
        )
    if not re.fullmatch(r'[\w-]+', q['name']):
        sys.exit('name: letters, digits, "_" and "-" only')

    def beside(p):
        return p if os.path.isabs(p) else os.path.join(os.path.dirname(request), p)

    py, name, t0 = sys.executable, q['name'], time.time()
    textures(py)
    work, models = os.path.join(out, 'work'), os.path.join(out, 'blocks')
    for d in (work, models):
        os.makedirs(d, exist_ok=True)
    b, s, i = (os.path.join(work, f) for f in ('buildings.json', 'streets.json', f'{name}.json'))
    style = q.get('style')
    if style:
        import layout

        style = beside(style) if style.endswith('.json') else style
    convert(q, work, layout.load_style(style) if style else {})
    style = ['--style', style] if style else []
    zones = ['--zones', beside(q['zones'])] if q.get('zones') else []
    run(
        py,
        'scripts/prep.py',
        b,
        q['radius'],
        i,
        '--osm',
        s,
        '--dem',
        beside(q['dem']),
        '--ring',
        q.get('ring', 25),
        '--block',
        q.get('block', 100),
        '--middle',
        q.get('middle', 0),
        *style,
        *zones,
    )
    run(py, 'scripts/prep_site.py', i, b, s, beside(q['dem']), os.path.join(work, f'site_{name}.json'), *zones)
    if not blender and importlib.util.find_spec('bpy') is None:
        blender = shutil.which('blender') or sys.exit(
            'Blender is missing: --blender <executable>, or Python with the bpy package'
        )
    start = (
        [blender, '-b', '--factory-startup', '--python', 'blender/build.py'] if blender else [py, 'blender/build.py']
    )
    import blocks, share_textures

    cs = blocks.write(i, os.path.join(work, 'blocks'))
    for f in os.listdir(models):  # (of an earlier request)
        if os.path.isfile(os.path.join(models, f)) and f not in {
            c['id'] + e for c in cs for e in (('.glb', '_states.glb') if q.get('states', True) else ('.glb',))
        }:
            os.remove(os.path.join(models, f))
    build(start, cs, work, models, int(n) if n else jobs())
    if q.get('states', True):
        ruins(cs, work, models)
    share_textures.prune(models)
    package = describe(q, work, models, cs)
    with open(os.path.join(out, 'district.json'), 'w', encoding='utf-8') as f:
        json.dump(package, f, ensure_ascii=False, indent=1)
    print(
        f'district {name}: {len(package["buildings"])} buildings in {len(cs)} blocks, {time.time() - t0:.0f} s -> {out}'
    )


if __name__ == '__main__':
    main()
