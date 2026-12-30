"""Preview renders (Cycles GPU) so the result can be checked without opening Blender."""

import bpy, math
import materials
from mathutils import Vector


def _look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def preview(scene, objs, out, views=None, samples=48, res=(1600, 1000), sun_energy=3.8, sky_power=0.55, sun_from=35):
    """sky, sun and cameras, and one picture for each view: name -> [from, to, focal length]"""
    sc = scene
    sc.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for dev in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = dev
            prefs.get_devices()
            for d in prefs.devices:
                d.use = True
            sc.cycles.device = 'GPU'
            break
        except TypeError:  # Blender was built without this kind of card
            continue
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.transparent_max_bounces = 48  # leaves behind leaves: too few and dense crowns turn black
    materials.lit_through()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'

    world = bpy.data.worlds.new('Sky')
    sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexSky')
    sky.sky_type = 'MULTIPLE_SCATTERING'  # (the Nishita sky, since Blender 5)
    sky.sun_elevation = math.radians(38)
    sky.sun_rotation = math.radians(90 - sun_from)
    sky.sun_disc = False  # the sun lamp provides the direct light (avoid double sun)
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = sky_power
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.energy = sun_energy
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(52), 0, math.radians(sun_from + 90))
    sc.collection.objects.link(sun)

    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    sc.collection.objects.link(cam)
    cam.data.clip_end = 20000
    sc.camera = cam
    if views is None:
        views = {
            'overview': ((55, -70, 55), (0, 0, 4), 35),
            'top_ne': ((60, 60, 45), (0, 0, 4), 35),
        }
    for name, (loc, tgt, lens) in views.items():
        cam.location = loc
        cam.data.lens = lens
        _look(cam, tgt)
        sc.render.filepath = f'{out}_{name}.png'
        bpy.ops.render.render(write_still=True)


def table(scene, mat):
    """plain surface under a sample of a style, so that it does not float in the sky"""
    me = bpy.data.meshes.new('Table')
    me.from_pydata([(x * 9000, y * 9000, -4.6) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    scene.collection.objects.link(bpy.data.objects.new('Table', me))


def make_validator(scene, data):
    """ray-cast check: the first thing seen from the camera towards the facade must be that building"""
    refs = {b['bid']: b['ref'] for b in data['buildings']}
    dg = bpy.context.evaluated_depsgraph_get()

    def ok(cam, tgt, bid):
        o = Vector(cam)
        d = Vector(tgt) - o
        dist = d.length
        hit, loc, _nrm, _idx, ob, _mat = scene.ray_cast(dg, o, d.normalized(), distance=dist + 2.0)
        return bool(hit) and ob is not None and ob.name.startswith(f'B_{refs[bid]}') and (loc - o).length > dist * 0.6

    return ok


def make_ground(scene):
    """terrain height under (x, y) from the Site_Ground surface; None if something else is hit first"""
    dg = bpy.context.evaluated_depsgraph_get()

    def gz(x, y):
        hit, loc, _nrm, _idx, ob, _mat = scene.ray_cast(dg, Vector((x, y, 300)), Vector((0, 0, -1)), distance=600)
        if not hit:
            return 0.0
        if ob is None or not ob.name.startswith(('Site_Ground', 'Ground')):
            return None
        return loc.z

    return gz


def street_views(data, n=4, validate=None, ground=None, bases=None):
    """cameras across the street from the longest street facades, kept outside all footprints"""

    def inside(pt, poly):
        x, y = pt
        c = False
        for i in range(len(poly)):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % len(poly)]
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                c = not c
        return c

    polys = [p['poly'] for p in data['parts']]
    segs = sorted(
        [s for s in data['segments'] if s['street'] and s['z0'] == 0], key=lambda s: -math.dist(s['start'], s['end'])
    )
    views, used = {}, set()
    for s in segs:
        if s['bid'] in used:
            continue
        (x0, y0), (x1, y1) = s['start'], s['end']
        L = math.dist(s['start'], s['end'])
        dx, dy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -dy, dx  # outward
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        best = None
        tz = min(s['z1'] * 0.45, 9) + (bases or {}).get(str(s['bid']), 0.0)
        for D in (16, 13, 10, 8, 6, 4.5):
            for side in (0.0, 0.25, -0.25):
                cx = mx + nx * D + dx * side * L
                cy = my + ny * D + dy * side * L
                if any(inside((cx, cy), p) for p in polys):
                    continue
                cz = 1.7
                if ground:
                    g = ground(cx, cy)
                    if g is None:
                        continue
                    cz = g + 1.7
                if validate and not validate((cx, cy, cz), (mx, my, tz), s['bid']):
                    continue
                best = (cx, cy, D, cz)
                break
            if best:
                break
        if not best:
            continue
        used.add(s['bid'])
        views[f'street_{len(views)}'] = ((best[0], best[1], best[3]), (mx, my, tz), 18 if best[2] < 9 else 24)
        if len(views) >= n:
            break
    return views


def road_views(site, ground, n=3):
    """cameras standing on the longest road axes, looking down the street"""
    views = {}
    axes = sorted(site['axes'], key=lambda a: -sum(math.dist(a[i], a[i + 1]) for i in range(len(a) - 1)))
    for a in axes:
        L = [0.0]
        for i in range(len(a) - 1):
            L.append(L[-1] + math.dist(a[i], a[i + 1]))
        if L[-1] < 25:
            continue

        def at(d):
            for i in range(len(a) - 1):
                if L[i + 1] >= d:
                    f = (d - L[i]) / max(L[i + 1] - L[i], 1e-6)
                    return a[i][0] + (a[i + 1][0] - a[i][0]) * f, a[i][1] + (a[i + 1][1] - a[i][1]) * f
            return tuple(a[-1])

        c = at(min(4.0, L[-1] * 0.1))
        tgt = at(min(L[-1] * 0.7, 45))
        gc, gt = ground(*c), ground(*tgt)
        if gc is None or gt is None:
            continue
        views[f'road_{len(views)}'] = ((c[0], c[1], gc + 1.6), (tgt[0], tgt[1], gt + 1.2), 22)
        if len(views) >= n:
            break
    return views


def prop_views(site, ground=None, kinds=(0, 7, 5, 6, 1, 8, 9, 11)):
    """close-ups of the planned street props: one per kind, eye-height camera on the open side of the prop
    (cameras that would sit inside a building - ground ray hits something else first - are skipped)"""
    views = {}
    P = site.get('props', [])
    for k in kinds:
        cand = [p for p in P if p['k'] == k]
        cand = cand[len(cand) // 2 :] + cand[: len(cand) // 2]
        d = {0: 8.0, 11: 10.0, 7: 7.5, 5: 7.0, 6: 6.0}.get(k, 5.0)
        for p in cand:
            for turn in (0.0, math.pi / 2) if k == 6 else (math.pi / 2, -math.pi / 2, 0.0, math.pi):
                yaw = p['yaw'] + turn
                cx, cy = p['x'] + math.cos(yaw) * d, p['y'] + math.sin(yaw) * d
                gz = ground(cx, cy) if ground else p['z']
                if gz is None:
                    continue
                tz = p['z'] + {0: 3.5, 11: 3.0, 5: 2.2, 6: 0.5, 7: 0.8}.get(k, 0.7)
                views[f'prop_{k}'] = ((cx, cy, gz + 1.7), (p['x'], p['y'], tz), 24)
                break
            if f'prop_{k}' in views:
                break
    return views
