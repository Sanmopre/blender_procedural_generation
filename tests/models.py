"""Every model the generator makes, one by one: a photo, its triangles per level of detail, and how many of them nobody can see.

usage: python tests/models.py [kit ...] [--out out/models] [--jobs 4] [--no-photos] [--plans data/gen] [--spec 'kit|{json}' ...] [--lod N] [--size 420]
  kit      names of kits (car, bench...); default: all of them
Needs the plans of the styles (data/gen, made by scripts/generate.py) to know what is used and how often. Results: <out>/<kit>.jpg,
<out>/models.json, <out>/sheet_*.jpg (contact sheets).

unseen  = share of the closest level's triangles that no ray from outside reaches. Models that stand on the ground are taken from
          above it, those on a wall from in front of it.
levels  = triangles of the lighter levels as a share of the closest one.
"""

import argparse, collections, glob, json, math, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from files import read_json, write_json

WALL = {
    'pane',
    'frame',
    'sill',
    'surround',
    'curtain',
    'blind',
    'shutters',
    'reja',
    'balcony',
    'mirador',
    'door',
    'garage',
    'aircon',
    'awning',
    'plate',
    'lintel',
    'lantern',
    'shop_front',
    'shop_room',
    'shop_sign',
    'shop_blade',
    'shop_awning',
    'blade_sign',
    'wall_lamp',
    'wall_sign',
    'wall_fan',
    'louvre',
    'light_band',
    'steel_door',
    'dock',
    'canopy',
    'house_door',
    'plank_door',
    'church_door',
    'barn_door',
    'clock',
    'dish',
    'meterbox',
    'vent',
    'weather',
    'grime',
    'laundry',
    'clothesline',
    'wallpot',
    'hanging_basket',
    'porch',
    'door_hood',
    'fire_escape',
    'bills',
    'graffito',
    'notice',
    'medallion',
    'quoins',
    'pilaster',
    'gutter',
    'downpipe',
    'eave',
    'dentils',
    'modillion',
    'hood',
    'stained',
    'timber_bay',
    'gable_window',
    'ivy',
    'box_flowers',
    'urn_wall',
    'lobby',
    'hall_window',
    'oculus',
    'church_portal',
    'joist_end',
    'picture',
}


def used(plans):
    """kit name -> Counter of its specs in all planned styles; imported models under 'model:<name>'"""
    r = collections.defaultdict(collections.Counter)
    for f in glob.glob(os.path.join(plans, '*.json')):
        if f.endswith(('_buildings.json', '_streets.json')):
            continue
        d = read_json(f)
        for q in d.get('decor', []) + d.get('street', []):
            k, _, js = q['k'].partition('|')
            r['model:' + json.loads(js)['n'] if k == 'model' else k][q['k']] += 1
    return r


def tris(me):
    return sum(len(p.vertices) - 2 for p in me.polygons)


def unseen(me, wall):
    """share of the triangles that cannot be seen from outside"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    if not len(me.polygons):
        return 0.0
    bvh = BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])
    n = 60
    g = math.pi * (3 - 5**0.5)
    dirs = [
        Vector((math.cos(i * g) * math.sqrt(1 - z * z), math.sin(i * g) * math.sqrt(1 - z * z), z))
        for i in range(n)
        for z in [1 - (2 * i + 1) / n]
    ]
    dirs = [d for d in dirs if (d.y > 0.02 if wall else d.z > -0.12)]
    hid = tot = 0
    faces = list(me.polygons)
    step = max(1, len(faces) // 6000)
    for p in faces[::step]:
        t = len(p.vertices) - 2
        tot += t
        c = p.center
        nn = p.normal
        pts = [c] + [c.lerp(me.vertices[i].co, 0.8) for i in p.vertices[:3]]
        seen = any(
            bvh.ray_cast(q + d * 0.0008 + nn * (0.0004 if d.dot(nn) > 0 else -0.0004), d)[0] is None
            for d in dirs
            if d.dot(nn) > 0.01
            for q in pts
        )
        hid += 0 if seen else t
    return hid / max(tot, 1)


def work(a, names):
    import bpy
    from mathutils import Vector

    sys.path[:0] = [os.path.join(ROOT, 'blender'), os.path.join(ROOT, 'scripts')]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import materials, kit_library, props_kits, site_build, aircraft_kits, airport_kits, airport_materials

    M = materials.build()
    airport_materials.extend(M, 'airport')
    kit_library.KITS.update({k: f for m in (airport_kits, aircraft_kits) for k, f in m.KITS.items()})
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = True
    sc.render.threads_mode = 'FIXED'
    sc.render.threads = 1 if a.jobs > 1 else os.cpu_count()
    sc.render.resolution_x = sc.render.resolution_y = a.size
    sc.render.image_settings.file_format = 'JPEG'
    sc.render.image_settings.quality = 90
    sc.view_settings.view_transform = 'AgX'
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.62, 0.74, 0.92, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.75
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    sun.data.energy = 3.6
    sun.data.angle = 0.02
    sun.rotation_euler = (math.radians(48), 0, math.radians(205))
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    cam.data.lens = 60
    sc.collection.objects.link(cam)
    sc.camera = cam
    gm = bpy.data.materials.new('floor')
    gm.use_nodes = True
    gm.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value = (0.30, 0.30, 0.30, 1)
    gr = bpy.data.meshes.new('floor')
    gr.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)])
    gr.materials.append(gm)
    floor = bpy.data.objects.new('floor', gr)
    sc.collection.objects.link(floor)
    res, props, pm = {}, None, None
    for name, spec, n in names:
        wall = name in WALL
        row = {'n': n, 'spec': spec, 'tris': [], 'unseen': 0}
        shown = None
        try:
            for lv in range(3):
                if name.startswith('prop:'):
                    if props is None:
                        props = props_kits.build_all(M, sc.collection)
                        pm = site_build.build_props(sc.collection)[0]
                        for q in (
                            [o for v in pm.values() for o in v]
                            + list(props.values())
                            + [o for o in sc.objects if o.name == 'Prop_Manhole']
                        ):
                            q.hide_render = True
                    k, v = map(int, name.split(':')[1:3])
                    kk = (k, v, lv)
                    if k in pm:
                        me = pm[k][lv].data
                    elif kk in props:
                        me = props[kk].data
                    else:
                        row['tris'].append(row['tris'][-1] if row['tris'] else 0)
                        continue
                else:
                    r = kit_library.make(spec, M, lv)
                    me = r if isinstance(r, bpy.types.Mesh) else r.to_mesh(name, materials.UV_SCALE)
                row['tris'].append(tris(me))
                if lv == a.lod:
                    shown = me
            me = shown
            row['unseen'] = round(unseen(me, wall), 3)
            for o in list(kit_library._models.values()):
                o.hide_render = True
            if len(me.vertices) and not a.no_photos:
                ob = bpy.data.objects.new('shown', me)
                sc.collection.objects.link(ob)
                lo = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
                hi = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
                row['size'] = [round(q, 2) for q in hi - lo]
                c = (lo + hi) / 2
                R = max((hi - lo).length / 2, 0.05)
                floor.location.z = min(lo.z, 0) - 0.002 if not wall else lo.z - 5
                d = Vector((0.72, 1.0, 0.42) if not wall else (0.45, 1.0, 0.18)).normalized()
                cam.location = c + d * R * 3.75
                cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
                cam.data.clip_start = R * 0.02
                cam.data.clip_end = R * 400 + 400
                sc.render.filepath = os.path.join(a.out, name.replace(':', '_') + '.jpg')
                bpy.ops.render.render(write_still=True)
                bpy.data.objects.remove(ob)
        except Exception as e:  # noqa: BLE001 (the sheet shows which model failed, whatever the reason)
            row['error'] = repr(e)[:300]
        res[name] = row
    write_json(os.path.join(a.out, f'part_{a.part}.json'), res)


def sheets(a, rows):
    from PIL import Image, ImageDraw

    T, C, L = 300, 6, 4
    names = [n for n in rows if os.path.exists(os.path.join(a.out, n.replace(':', '_') + '.jpg'))]
    for s in range(0, len(names), C * L):
        im = Image.new('RGB', (C * T, L * (T + 26)), 'white')
        dr = ImageDraw.Draw(im)
        for i, n in enumerate(names[s : s + C * L]):
            x, y = i % C * T, i // C * (T + 26)
            q = rows[n]
            im.paste(Image.open(os.path.join(a.out, n.replace(':', '_') + '.jpg')).resize((T, T)), (x, y + 26))
            dr.text((x + 3, y + 1), f'{n} x{q["n"]} {"x".join(map(str, q.get("size", [])))}m', fill='black')
            dr.text((x + 3, y + 13), f'{"/".join(map(str, q["tris"]))} unseen {q["unseen"]:.0%}', fill='black')
        im.save(os.path.join(a.out, f'sheet_{s // (C * L):02d}.jpg'), quality=88)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('kits', nargs='*')
    p.add_argument('--out', default=os.path.join(ROOT, 'out/models'))
    p.add_argument('--jobs', type=int, default=4)
    p.add_argument('--no-photos', action='store_true')
    p.add_argument('--plans', default=os.path.join(ROOT, 'data/gen'))
    p.add_argument('--spec', action='append', default=[])
    p.add_argument('--lod', type=int, default=0)
    p.add_argument('--size', type=int, default=300)
    p.add_argument('--samples', type=int, default=16)
    p.add_argument('--part', type=int)
    a = p.parse_args()
    a.out = os.path.abspath(a.out)
    os.makedirs(a.out, exist_ok=True)
    if a.part is not None:
        return work(a, read_json(os.path.join(a.out, f'todo_{a.part}.json')))
    U = used(a.plans)
    for path in glob.glob(os.path.join(ROOT, 'blender/*_kits.py')):
        with open(path, encoding='utf-8') as f:
            for k in re.findall(r'@kit\s+def (\w+)\(', f.read()):
                U.setdefault(k, collections.Counter({k: 0}))
    for k, v in ((1, 1), (2, 1), (3, 1), (4, 1), (5, 1), (6, 1), (7, 5), (8, 1), (9, 2), (10, 1), (12, 1)):
        for i in range(v):
            U[f'prop:{k}:{i}'] = collections.Counter({'prop': 0})
    todo = (
        [(f'{s.partition("|")[0]}:{i}', s, 0) for i, s in enumerate(a.spec)]
        if a.spec
        else [
            (k, U[k].most_common(1)[0][0], sum(U[k].values()))
            for k in sorted(U)
            if not a.kits or k in a.kits or any(k.startswith(q + ':') for q in a.kits)
        ]
    )
    J = min(a.jobs, len(todo))
    for j in range(J):
        write_json(os.path.join(a.out, f'todo_{j}.json'), todo[j::J])
    args = list(sys.argv[1:])
    logs = [os.path.join(a.out, f'log_{j}.txt') for j in range(J)]
    ps = []
    for j, log in enumerate(logs):
        with open(log, 'w', encoding='utf-8') as f:
            call = [sys.executable, os.path.abspath(__file__), *args, '--part', str(j)]
            ps.append(subprocess.Popen(call, stdout=f, stderr=subprocess.STDOUT))
    for q in ps:
        q.wait()
    rows, broken = {}, []
    for j in range(J):
        f = os.path.join(a.out, f'part_{j}.json')
        if os.path.exists(f):
            rows.update(read_json(f))
            os.remove(f)
        else:
            broken.append(f'job {j}, see log_{j}.txt')
    rows = dict(sorted(rows.items()))
    write_json(os.path.join(a.out, 'models.json'), rows, indent=0)
    for n, q in rows.items():
        t = q['tris'] or [0]
        print(f'{n:28} n {q["n"]:5} tris {"/".join(map(str, t)):20} unseen {q["unseen"]:.0%} {q.get("error", "")}')
    if not a.no_photos:
        sheets(a, rows)
    broken += [n for n, q in rows.items() if q.get('error')]
    if broken:
        sys.exit('failed: ' + ', '.join(broken))


if __name__ == '__main__':
    main()
