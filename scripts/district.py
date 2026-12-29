"""One detailed district of a real place, for other programs (the tileset pipeline calls it). This is the stable way in:
what happens behind it may change with every version, the request and the package it writes only with CONTRACT.

usage: python scripts/district.py <request.json> <package folder> [--blender <blender executable>]
       python scripts/district.py --contract                              prints the contract number

request.json, coordinates in metres in the projected system "crs" (absolute, not local):
  contract    2
  name        letters, digits, "_" and "-"
  crs         "EPSG:25830"
  center      [E, N]; radius: the buildings whose centre is this near are built, and every one that reaches into the
              streets around them (ring, default 25 m)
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
  nodes       [{id, xy, tags}]
  credits     lines about where the data comes from; optional

The package folder gets
  district.json   contract, name, crs, origin [E, N, height], generator {commit}, footprint (the ground it covers, a ring in crs),
                  buildings [{ref, base, parts: [{height, poly}]}] (the plain volumes), materials {glTF material: what it is made
                  of}, lod_ranges {group: [[from, to] metres]}, credits, blocks [{uri, triangles}]
  blocks/*.glb    x east, y up, z south, metres from origin. Nodes: extras lod_group, lod (0 = closest); B_<ref> holds a building
                  with B_<ref>_LOD<n> and B_<ref>_kits_LOD<n> (one child per repeated piece, which share their mesh);
                  Site_Ground is the ground
  blocks/textures/  the pictures of all blocks
"""
import hashlib, importlib.util, json, os, random, re, shutil, subprocess, sys, time

CONTRACT = 2
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'blender'))
YEARS = [[1880, 1935, .6], [1945, 1961, .12], [1962, 1990, .2], [1993, 2015, .08]]


MAPPED = ('height', 'roof_height', 'roof_shape', 'roof_colour', 'roof_material', 'colour', 'material')


def run(*a):
    print('+', *a, flush=True)
    subprocess.run([str(x) for x in a], cwd=ROOT, check=True)


def option(argv, name):
    if name in argv:
        i = argv.index(name); v = argv[i + 1]; del argv[i:i + 2]
        return v


def commit():
    r = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() or None


def textures(py):
    """downloaded and derived once, and again (only what is missing) when a newer version asks for other ones"""
    h = hashlib.sha256()
    for f in ('assets/manifest.json', 'scripts/assets.py', 'scripts/make_textures.py', 'scripts/paving_textures.py', 'scripts/decor_textures.py', 'scripts/detail_textures.py', 'scripts/foliage.py', 'scripts/make_trees.py', 'scripts/tree_table.py'):
        p = os.path.join(ROOT, f)
        if os.path.exists(p):
            with open(p, 'rb') as g:
                h.update(g.read())
    stamp = os.path.join(ROOT, 'textures', 'generated', 'made_for.txt')
    if os.path.exists(stamp):
        with open(stamp) as f:
            if f.read() == h.hexdigest():
                return
    run(py, 'scripts/assets.py'); run(py, 'scripts/make_textures.py')
    with open(stamp, 'w') as f:
        f.write(h.hexdigest())


def convert(q, folder, style):
    """request -> the inputs of prep.py and prep_site.py"""
    cx, cy = q['center']
    cat = []
    for b in q['buildings']:
        year = b.get('year')
        if not year and not q.get('zones'):                 # plausible and always the same for one building
            rnd = random.Random('year' + b['ref'])
            a, z, _ = rnd.choices(q.get('years') or YEARS, [y[2] for y in q.get('years') or YEARS])[0]
            year = rnd.randint(a, z)
        parts = [{'id': f"{b['ref']}_{i}", 'floors_above': int(p['floors_above']), 'floors_below': 0, 'polys': p['polys'], 'map': {k: p[k] for k in MAPPED if p.get(k)}} for i, p in enumerate(b['parts'])]
        cat.append({'ref': b['ref'], 'use': b.get('use') or '', 'condition': '', 'year': year, 'dwellings': b.get('dwellings'), 'units': b.get('units'),
                    'floors_above': max(p['floors_above'] for p in parts), 'footprint': [r for p in parts for r in p['polys']], 'parts': parts,
                    **{k: b[k] for k in ('style', 'kind', 'name') if b.get(k)}})
    local = lambda pts: [[round(x - cx, 3), round(y - cy, 3)] for x, y in pts]
    osm = {'center_utm': [cx, cy], 'half': q['radius'] + 200, 'ways': [{**w, 'pts': local(w['pts'])} for w in q['ways']],
           'nodes': [{**n, 'xy': local([n['xy']])[0]} for n in q['nodes']],
           'style': {k: v for k, v in style.items() if k not in ('seed', 'layout', 'shots')}, 'blend_border': 10.0, 'street_seed': sum(ord(c) * 31 ** (i % 5) for i, c in enumerate(q['name'])) % 100000}
    for name, d in (('buildings', {'crs': q['crs'], 'center': [cx, cy], 'buildings': cat}), ('streets', osm)):
        with open(os.path.join(folder, f'{name}.json'), 'w', encoding='utf-8') as f:
            json.dump(d, f)


def describe(q, work, glb):
    """district.json of what was built"""
    import lod, share_textures, surfaces
    name = q['name']
    g = share_textures.read_glb(glb)[0]
    with open(os.path.join(work, f'{name}.json'), encoding='utf-8') as f:
        inp = json.load(f)
    with open(os.path.join(work, f'site_{name}.json'), encoding='utf-8') as f:
        site = json.load(f)
    ox, oy = inp['center_utm']
    x0, y0, x1, y1 = site['box']
    to = lambda pts: [[round(x + ox, 3), round(y + oy, 3)] for x, y in pts]
    count = lambda p: g['accessors'][p['indices']]['count'] // 3 if 'indices' in p else 0
    mesh = [sum(count(p) for p in m['primitives']) for m in g['meshes']]
    return {
        'contract': CONTRACT, 'name': name, 'crs': q['crs'], 'origin': [ox, oy, site['z0']], 'heights': 'orthometric',
        'generator': {'name': 'blender_procedural_generation', 'commit': commit()},
        'footprint': to([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]),
        'buildings': [{'ref': st['ref'], 'base': round(site['z0'] + site['bases'].get(str(st['bid']), 0.0), 3),
                       'parts': [{'height': round(p['height'], 3), 'poly': to(p['poly'])} for p in inp['parts'] if p['bid'] == st['bid']]} for st in inp['buildings']],
        'materials': {m['name']: surfaces.of(m['name']) for m in g['materials']}, 'lod_ranges': lod.RANGES,
        'credits': ['Detailed districts: textures and models by Poly Haven (polyhaven.com), CC0 1.0'] + q.get('credits', []),
        'blocks': [{'uri': f'blocks/{name}.glb', 'triangles': sum(mesh[n['mesh']] for n in g['nodes'] if 'mesh' in n)}]}


def main():
    argv = sys.argv[1:]
    if '--contract' in argv:
        print(CONTRACT); return
    blender = option(argv, '--blender')
    request, out = os.path.abspath(argv[0]), os.path.abspath(argv[1])
    with open(request, encoding='utf-8') as f:
        q = json.load(f)
    if q.get('contract') != CONTRACT:
        sys.exit(f"the request follows contract {q.get('contract')}, this generator {CONTRACT}: update the program that wrote it")
    if not re.fullmatch(r'[\w-]+', q['name']):
        sys.exit('name: letters, digits, "_" and "-" only')
    beside = lambda p: p if os.path.isabs(p) else os.path.join(os.path.dirname(request), p)
    py, name, t0 = sys.executable, q['name'], time.time()
    textures(py)
    work, blocks = os.path.join(out, 'work'), os.path.join(out, 'blocks')
    for d in (work, blocks):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    b, s, i = (os.path.join(work, f) for f in ('buildings.json', 'streets.json', f'{name}.json'))
    style = q.get('style')
    if style:
        import layout
        style = beside(style) if style.endswith('.json') else style
    convert(q, work, layout.load_style(style) if style else {})
    style = ['--style', style] if style else []
    zones = ['--zones', beside(q['zones'])] if q.get('zones') else []
    run(py, 'scripts/prep.py', b, q['radius'], i, '--osm', s, '--dem', beside(q['dem']), '--ring', q.get('ring', 25), *style, *zones)
    run(py, 'scripts/prep_site.py', i, b, s, beside(q['dem']), os.path.join(work, f'site_{name}.json'), *zones)
    if not blender and importlib.util.find_spec('bpy') is None:
        blender = shutil.which('blender') or sys.exit('Blender is missing: --blender <executable>, or Python with the bpy package')
    start = [blender, '-b', '--factory-startup', '--python', 'blender/build.py'] if blender else [py, 'blender/build.py']
    glb = os.path.join(blocks, f'{name}.glb')
    run(*start, '--', i, glb[:-4], '--no-webp')             # (the pictures as they are: whoever makes the tiles compresses them once)
    if not os.path.exists(glb):
        sys.exit('Blender wrote no model')
    package = describe(q, work, glb)
    with open(os.path.join(out, 'district.json'), 'w', encoding='utf-8') as f:
        json.dump(package, f, ensure_ascii=False, indent=1)
    for f in os.listdir(blocks):
        if f.endswith(('.blend', '.blend1')):
            os.remove(os.path.join(blocks, f))
    print(f"district {name}: {len(package['buildings'])} buildings, {time.time() - t0:.0f} s -> {out}")


if __name__ == '__main__':
    main()
