"""A detailed airport of a real place for other programs (the tileset pipeline calls it): terminals with their halls, passenger bridges, control
tower, hangars, cargo sheds, car parks, and aprons with their markings, machines and parked aircraft, for any airport. This is the stable
way in: what happens behind it may change, the request only with CONTRACT, the package with that of scripts/district.py.

usage: python scripts/airport.py <request.json> <package folder> [--blender <blender executable>] [--jobs <Blenders at the same time>] [--plan-only]
       python scripts/airport.py --contract                              prints the contract number

request.json, coordinates in metres in the projected system "crs" (absolute); a polygon is {exterior, holes}:
  contract    1
  name        letters, digits, "_" and "-"; crs "EPSG:25830"
  dem         orthometric heights, GeoTIFF in crs, already level under the pavements
  part        polygon: only what lies in it; or null
  code        of the airport, for the names of its light groups; lettering: its name on the terminal
  aircraft    share of the stands with a parked aircraft, 0 to 1. Nothing ever stands on a taxiway or a road
  look        of the terminals: roof (wave, arch, flat, shed, gable), soffit, frame, base; optional
  field, aprons   polygons (aprons also id, ref, surface)
  lines       [{id, kind (runway, taxiway, taxilane, stopway, parking_position), ref, width, pts}]
  points      [{id, kind (gate...), ref, xy}]
  buildings   [{ref, osm_ids, building, name, height, levels, polys}]: what each one is follows from its type, its name and its place
  ways, nodes as in scripts/district.py (ways also width); areas [{tag, name, polys}] (car parks)
  block       size of the blocks in metres; optional, default 130

The package is that of scripts/district.py. Its footprints are not square: they follow the aprons and the grounds of the buildings. The runways, and the
taxiways between the aprons, are not part of it.
"""

import concurrent.futures, glob, hashlib, importlib.util, json, os, re, shutil, subprocess, sys, time

CONTRACT = 1
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'blender')]
import district


def pictures(py):
    """the textures of the towns, and those that only airports need"""
    district.textures(py)
    f, stamp = (
        os.path.join(ROOT, 'scripts', 'airport_textures.py'),
        os.path.join(ROOT, 'textures', 'generated', 'made_for_airports.txt'),
    )
    with open(f, 'rb') as g:
        h = hashlib.sha256(g.read()).hexdigest()
    if os.path.exists(stamp):
        with open(stamp) as g:
            if g.read() == h:
                return
    district.run(py, 'scripts/airport_textures.py')
    with open(stamp, 'w') as g:
        g.write(h)


def crop(G, b, m=16):
    """heights around a block"""
    s = G.STEP
    i0, j0 = max(0, int((b[0] - m - G.x0) / s)), max(0, int((b[1] - m - G.y0) / s))
    i1, j1 = min(G.nx, int((b[2] + m - G.x0) / s) + 2), min(G.ny, int((b[3] + m - G.y0) / s) + 2)
    return {
        'x0': G.x0 + i0 * s,
        'y0': G.y0 + j0 * s,
        'step': s,
        'h': [[round(float(v), 3) for v in r] for r in G.h[j0:j1, i0:i1]],
    }


def write(plan, folder, q):
    import airport_plan

    os.makedirs(folder, exist_ok=True)
    cs = plan.blocks(q.get('block', airport_plan.BLOCK))
    T = plan.terminals
    axis = airport_plan.axis_of(max(airport_plan.polys(T if not T.is_empty else plan.apron), key=lambda p: p.area))
    for c in cs:
        d = {**c, 'axis': round(axis, 6), 'heights': crop(plan.G, c['box']), 'code': q.get('code') or 'airport'}
        text = json.dumps(d)
        p = os.path.join(folder, c['id'] + '.json')
        if not os.path.exists(p) or open(p, encoding='utf-8').read() != text:
            with open(p, 'w', encoding='utf-8') as f:
                f.write(text)
    for f in glob.glob(os.path.join(folder, '*.json')):  # of an earlier plan
        if os.path.basename(f)[:-5] not in {c['id'] for c in cs}:
            os.remove(f)
    return cs


def code():
    h = hashlib.sha256()
    for p in sorted(glob.glob(os.path.join(ROOT, 'blender', '*.py'))) + [
        os.path.join(ROOT, 'textures', 'generated', f) for f in ('made_for.txt', 'made_for_airports.txt')
    ]:
        with open(p, 'rb') as f:
            h.update(f.read())
    return h.hexdigest()


def build(start, cs, work, out, n):
    """the models of the blocks, n at a time, the fullest first; those that are there already stay"""
    same, todo = code(), []
    for c in cs:
        j = os.path.join(work, 'blocks', c['id'] + '.json')
        size = os.path.getsize(j) + 400000 * len(c['houses']) + 60000 * len(c['tall'])
        with open(j, 'rb') as f:
            stamp = hashlib.sha256(same.encode() + f.read()).hexdigest()
        done = os.path.join(work, 'blocks', c['id'] + '.done')
        if os.path.exists(done) and os.path.exists(os.path.join(out, c['id'] + '.glb')):
            with open(done) as f:
                if f.read() == stamp:
                    continue
        todo.append((size, c['id'], stamp, done))
    print(f'{len(cs)} blocks, {len(cs) - len(todo)} of them already built; {n} at a time', flush=True)
    t0, count, failed = time.time(), 0, []

    def one(t):
        _, i, stamp, done = t
        glb, log = os.path.join(out, i + '.glb'), os.path.join(work, 'blocks', i + '.log')
        for f in (glb, done):
            if os.path.exists(f):
                os.remove(f)
        with open(log, 'w', encoding='utf-8') as f:
            r = subprocess.run(
                [*start, '--', os.path.join(work, 'blocks', i + '.json'), glb[:-4], '--no-webp'],
                cwd=ROOT,
                stdout=f,
                stderr=subprocess.STDOUT,
            )
        if r.returncode or not os.path.exists(glb):
            return log
        with open(done, 'w') as f:
            f.write(stamp)

    with concurrent.futures.ThreadPoolExecutor(n) as pool:
        for r in concurrent.futures.as_completed([pool.submit(one, t) for t in sorted(todo, reverse=True)]):
            count += 1
            failed += [r.result()] if r.result() else []
            print(f'  block {count}/{len(todo)}, {time.time() - t0:.0f} s', flush=True)
    if failed:
        sys.exit(
            'Blender wrote no model for ' + ', '.join(failed) + ' (the same call again builds only what is missing)'
        )


def describe(q, plan, out, cs):
    import airport_plan, lod, share_textures, surfaces

    cx, cy, z0 = plan.cx, plan.cy, plan.G.z0

    def to(pts):
        return [[round(x + cx, 3), round(y + cy, 3)] for x, y in pts]

    materials, built = {}, []
    for c in cs:
        g = share_textures.read_glb(os.path.join(out, c['id'] + '.glb'))[0]

        def count(p):
            return g['accessors'][p['indices']]['count'] // 3 if 'indices' in p else 0

        mesh = [sum(count(p) for p in m['primitives']) for m in g['meshes']]
        materials |= {
            m['name']: (m.get('extras') or {}).get('surface_material') or surfaces.of(m['name']) for m in g['materials']
        }
        b = c['box']
        built.append(
            {
                'id': c['id'],
                'uri': f'blocks/{c["id"]}.glb',
                'box': [b[0] + cx, b[1] + cy, b[2] + cx, b[3] + cy],
                'closest': 0,
                'triangles': sum(mesh[n['mesh']] for n in g['nodes'] if 'mesh' in n),
            }
        )
    houses = [
        {'ref': s['id'], 'base': round(z0 + s['z'], 3), 'parts': [{'height': s['h'], 'poly': to(s['poly'])}]}
        for c in cs
        for s in c['houses']
    ]
    rings = [to(p.exterior.coords[:-1]) for p in airport_plan.polys(plan.area)]
    return {
        'contract': district.CONTRACT,
        'name': q['name'],
        'crs': q['crs'],
        'origin': [cx, cy, round(z0, 3)],
        'heights': 'orthometric',
        'generator': {'name': 'blender_procedural_generation', 'commit': district.commit()},
        'footprints': rings,
        'buildings': houses,
        'materials': materials,
        'lod_ranges': lod.RANGES,
        'credits': ['Detailed airports: textures and models by Poly Haven (polyhaven.com), CC0 1.0; airlines invented']
        + q.get('credits', []),
        'blocks': built,
        'contains': sorted(
            {
                i
                for h in plan.houses + plan.covered + plan.drop
                for i in h['osm']
                if any(plan.area.buffer(1).contains(k['p'].representative_point()) for k in (h,))
            }
        ),
    }


def main():
    a = sys.argv[1:]
    if '--contract' in a:
        print(CONTRACT)
        return
    blender, n = district.option(a, '--blender'), district.option(a, '--jobs')
    request, out = os.path.abspath(a[0]), os.path.abspath(a[1])
    with open(request, encoding='utf-8') as f:
        q = json.load(f)
    if q.get('contract') != CONTRACT:
        sys.exit(
            f'the request follows contract {q.get("contract")}, this generator {CONTRACT}: update the program that wrote it'
        )
    if not re.fullmatch(r'[\w-]+', q['name']):
        sys.exit('name: letters, digits, "_" and "-" only')
    import airport_plan

    t0 = time.time()
    dem = q['dem'] if os.path.isabs(q['dem']) else os.path.join(os.path.dirname(request), q['dem'])
    plan = airport_plan.Plan(q, airport_plan.read_dem(dem))
    print(plan.summary(), flush=True)
    work, models = os.path.join(out, 'work'), os.path.join(out, 'blocks')
    for d in (work, models):
        os.makedirs(d, exist_ok=True)
    airport_plan.picture(plan, os.path.join(work, 'plan.png'))
    cs = write(plan, os.path.join(work, 'blocks'), q)
    if '--plan-only' in a:
        return
    pictures(sys.executable)
    if not blender and importlib.util.find_spec('bpy') is None:
        blender = shutil.which('blender') or sys.exit(
            'Blender is missing: --blender <executable>, or Python with the bpy package'
        )
    start = (
        [blender, '-b', '--factory-startup', '--python', 'blender/airport_build.py']
        if blender
        else [sys.executable, 'blender/airport_build.py']
    )
    for f in os.listdir(models):
        if os.path.isfile(os.path.join(models, f)) and f not in {c['id'] + '.glb' for c in cs}:
            os.remove(os.path.join(models, f))
    build(start, cs, work, models, int(n) if n else district.jobs())
    import share_textures

    share_textures.prune(models)
    with open(os.path.join(out, 'district.json'), 'w', encoding='utf-8') as f:
        json.dump(describe(q, plan, models, cs), f, ensure_ascii=False, indent=1)
    print(
        f'airport {q["name"]}: {len(plan.houses)} buildings, {len(plan.stands)} stands in {len(cs)} blocks, {time.time() - t0:.0f} s -> {out}'
    )


if __name__ == '__main__':
    main()
