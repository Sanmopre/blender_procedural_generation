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
  area        [{exterior, holes}]: polygons that the place has instead of a circle: the buildings whose centre lies in one of them;
              optional. center is then its middle and radius reaches its farthest corner
  middle      metres around that where everything is built without the closest level of detail; optional, default 0
  block       size of the blocks in metres; optional, default 100. The place is planned once and built block by block (blocks.py)
  dem         orthometric heights, GeoTIFF in crs
  style       name of a file in styles/, or path of one (relative to the request); optional
  zones       GeoJSON with styles by area (prep.py --zones); optional
  years       [[from, to, weight], ...] for the buildings without a year; optional
  buildings   [{ref, use, year (or null), dwellings, units, parts: [{floors_above, polys: [{exterior, holes}], and what the map
                knows: height, roof_height (metres), roof_shape, roof_colour, roof_material, colour, material; seen from above: roof_cover, roof_rgb}],
                kind (church, market, townhall, palace, theatre...: scripts/landmarks.py), name,
                style (what is already decided about it, such as {"family": "civic"}); all but ref and parts are optional}]
  ways        [{id, pts, nodes (one id per point: ways that share one meet there), tags (OpenStreetMap; stairs are
                highway=steps, bridges bridge=yes)}]
  nodes       [{id, xy, tags}]; a natural=tree with height and diameter_crown (metres) is drawn that high and wide
  trees       "surveyed": the trees of "nodes" are all there are, none is made up in streets, squares and yards; optional
  landmarks   [{exterior, holes}] the ground of models that the program that asks puts there itself (monuments, towers, chimneys):
              it counts as built, so nothing is placed, parked or planted on it, and no building is made there; optional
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
  tree_views/     pictures of the trees from all sides, for programs that draw one that is far away as a card turned to the camera
                  (scripts/tree_views.py): views.json {grid, trees [{name, at, centre, radius}]}, <name>_{colour,cover,normal,height}.jpg
  work/           the plan, the logs, and what is needed to go on after a stop: the same request again builds only the blocks that are
                  missing or have changed
"""

import argparse, concurrent.futures, glob, os, random, re, subprocess, sys, time

CONTRACT = 3
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.path.insert(0, os.path.join(ROOT, 'blender'))
import blender_jobs, plans
from files import read_json, write_json, write_text
from stamps import drop_broken, says, source_hash

YEARS = [[1880, 1935, 0.6], [1945, 1961, 0.12], [1962, 1990, 0.2], [1993, 2015, 0.08]]


MAPPED = (
    'height',
    'roof_height',
    'roof_shape',
    'roof_colour',
    'roof_material',
    'colour',
    'material',
    'roof_cover',
    'roof_rgb',
)


def run(*a):
    print('+', *a, flush=True)
    subprocess.run([str(x) for x in a], cwd=ROOT, check=True)


def commit():
    r = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=False)
    return r.stdout.strip() or None


TEXTURE_SOURCES = (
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
    'scripts/tree_views.py',
    'scripts/world_textures.py',
    'scripts/wear_textures.py',
    'scripts/shop_textures.py',
    'scripts/shop_atlas.py',
    'assets/shops/goods.jpg',
)


def make_once(stamp, now, calls):
    """runs the calls that make the pictures, unless the stamp says that they were made with the code of now. They skip what is there,
    so after a stop the half written pictures have to go first"""
    if says(stamp, now):
        return
    os.makedirs(os.path.dirname(stamp), exist_ok=True)
    started = stamp + '.started'
    if os.path.exists(started):
        for p in drop_broken(os.path.join(ROOT, 'textures'), os.path.getmtime(started)):
            print('left half written by the last run:', p, flush=True)
    write_text(started, now)
    for c in calls:
        run(*c)
    write_text(stamp, now)
    os.remove(started)


def textures(py):
    """downloaded and derived once, and again (only what is missing) when a newer version asks for other ones"""
    now = source_hash(os.path.join(ROOT, f) for f in TEXTURE_SOURCES)
    make_once(
        os.path.join(ROOT, 'textures', 'generated', 'made_for.txt'),
        now,
        [[py, 'scripts/assets.py'], [py, 'scripts/make_textures.py']],
    )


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
    if q.get('landmarks'):
        osm['landmarks'] = [[local(r) for r in (p['exterior'], *p.get('holes', []))] for p in q['landmarks']]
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
    places = {'area': q['area']} if q.get('area') else {}
    for name, d in (('buildings', {'crs': q['crs'], 'center': [cx, cy], **places, 'buildings': cat}), ('streets', osm)):
        write_json(os.path.join(folder, f'{name}.json'), d)


def build(start, cs, work, out, n):
    """the models of the blocks, n at a time; those that are there already stay"""
    same = source_hash(
        [
            *sorted(glob.glob(os.path.join(ROOT, 'blender', '*.py'))),
            os.path.join(ROOT, 'textures', 'generated', 'made_for.txt'),
        ]
    )
    jobs = []
    for c in cs:
        plans = [os.path.join(work, 'blocks', f) for f in (f'{c["id"]}.json', f'site_{c["id"]}.json')]
        c['stamp'] = source_hash(plans) + same
        jobs.append(blender_jobs.Job(c['id'], plans[0], os.path.join(out, f'{c["id"]}.glb'), c['stamp']))
    blender_jobs.build(start, jobs, n)


def ruins(cs, work, out):
    """the damaged and collapsed versions of the buildings of each block, made from its model; those that are there already stay"""
    same = source_hash([os.path.join(ROOT, 'scripts', 'damage.py')])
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
        """one block; its stamp is written last"""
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
            check=False,
        )
        if r.returncode:
            return f'{c["id"]}: {r.stderr[-600:]}'
        n = int(r.stdout.split()[0])
        c['states'] = c['states'] if n else None
        write_text(done, f'{n} {stamp}')

    with concurrent.futures.ThreadPoolExecutor(max(1, min(os.cpu_count() or 2, 2 * blender_jobs.at_once()))) as pool:
        failed = [e for e in pool.map(lambda t: one(*t), todo) if e]
    if failed:
        sys.exit('no damaged buildings for block ' + '\n'.join(failed))
    print(f'  {time.time() - t0:.0f} s', flush=True)


def describe(q, work, out, cs):
    """district.json of what was built"""
    import blocks, lod, share_textures, surfaces

    name = q['name']
    inp = read_json(os.path.join(work, f'{name}.json'))
    site = read_json(os.path.join(work, f'site_{name}.json'))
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


def read_request(path, contract, kind):
    """the request, when this generator understands it"""
    q = read_json(path)
    if q.get('contract') != contract:
        sys.exit(
            f'the request follows contract {q.get("contract")}, this generator {contract}: update the program that wrote it'
        )
    if not re.fullmatch(r'[\w-]+', str(q.get('name', ''))):
        sys.exit('name: letters, digits, "_" and "-" only')
    return plans.check(q, kind, path, lenient=True)


def options(what):
    """the command line, the same for districts and airports"""
    p = argparse.ArgumentParser(description=what)
    p.add_argument('request', help='what to build (JSON, described at the top of this script)')
    p.add_argument('out', help='folder of the package')
    p.add_argument('--blender', help='Blender executable; default: the package bpy, else the installed one')
    p.add_argument('--jobs', type=int, help='Blenders at the same time; default: what this computer takes')
    p.add_argument('--contract', action='store_true', help='prints the contract number and ends')
    p.add_argument('--plan-only', action='store_true', help='the plan without its models')
    return p


def folders(out):
    """the folders of a package -> plan and logs, models"""
    work, models = os.path.join(out, 'work'), os.path.join(out, 'blocks')
    for d in (work, models):
        os.makedirs(d, exist_ok=True)
    return work, models


def tidy(folder, wanted):
    """removes the files of an earlier request"""
    for f in os.listdir(folder):
        if os.path.isfile(os.path.join(folder, f)) and f not in wanted:
            os.remove(os.path.join(folder, f))


def plan(q, beside, work):
    """the request -> the plan of the whole place and of its streets; beside: where the files are that it names -> path of the plan"""
    import layout

    b, s, i = (os.path.join(work, f) for f in ('buildings.json', 'streets.json', f'{q["name"]}.json'))
    style = q.get('style')
    if style and style.endswith('.json'):
        style = beside(style)
    convert(q, work, layout.load_style(style) if style else {})
    zones = ['--zones', beside(q['zones'])] if q.get('zones') else []
    size = [x for k, v in (('ring', 25), ('block', 100), ('middle', 0)) for x in (f'--{k}', q.get(k, v))]
    more = [*size, *(['--style', style] if style else []), *zones]
    run(sys.executable, 'scripts/prep.py', b, q['radius'], i, '--osm', s, '--dem', beside(q['dem']), *more)
    run(
        sys.executable,
        'scripts/prep_site.py',
        i,
        b,
        s,
        beside(q['dem']),
        os.path.join(work, f'site_{q["name"]}.json'),
        *zones,
    )
    return i


def main():
    if '--contract' in sys.argv:
        print(CONTRACT)
        return
    a = options('a detailed district of a real place').parse_args()
    request, out, t0 = os.path.abspath(a.request), os.path.abspath(a.out), time.time()
    q = read_request(request, CONTRACT, plans.Request)
    start = blender_jobs.command('blender/build.py', a.blender)  # (says at once when there is none)
    textures(sys.executable)
    work, models = folders(out)
    i = plan(q, lambda p: os.path.join(os.path.dirname(request), p), work)
    import blocks, share_textures, tree_views

    cs = blocks.write(i, os.path.join(work, 'blocks'))
    if a.plan_only:
        return
    states = q.get('states', True)
    tidy(models, {c['id'] + e for c in cs for e in (('.glb', '_states.glb') if states else ('.glb',))})
    build(start, cs, work, models, a.jobs or blender_jobs.at_once())
    if states:
        ruins(cs, work, models)
    share_textures.prune(models)
    tree_views.put(out)
    package = describe(q, work, models, cs)
    write_json(os.path.join(out, 'district.json'), package, ensure_ascii=False, indent=1)
    print(
        f'district {q["name"]}: {len(package["buildings"])} buildings in {len(cs)} blocks, {time.time() - t0:.0f} s -> {out}'
    )


if __name__ == '__main__':
    main()
