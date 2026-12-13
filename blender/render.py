"""Preview renders (Cycles GPU) so the result can be checked without opening Blender."""
import bpy, math
from mathutils import Vector


def _look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def preview(scene, objs, out, views=None, samples=48, res=(1600, 1000), sun_energy=3.8):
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
        except Exception:
            continue
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'

    world = bpy.data.worlds.new('Sky'); sc.world = world
    world.use_nodes = True
    nt = world.node_tree
    bg = nt.nodes['Background']
    sky = nt.nodes.new('ShaderNodeTexSky')
    try:
        sky.sky_type = 'NISHITA'
    except Exception:
        pass
    try:
        sky.sun_elevation = math.radians(38)
        sky.sun_rotation = math.radians(215)
        sky.sun_disc = False          # the sun lamp provides the direct light (avoid double sun)
    except Exception:
        pass
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 0.55
    sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN'))
    sun.data.energy = sun_energy
    sun.data.angle = math.radians(1.5)
    sun.rotation_euler = (math.radians(52), 0, math.radians(215 - 180 + 90))
    sc.collection.objects.link(sun)

    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    sc.collection.objects.link(cam)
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


def make_validator(scene, data):
    """ray-cast check: the first thing seen from the camera towards the facade must be that building"""
    refs = {b['bid']: b['ref'] for b in data['buildings']}
    dg = bpy.context.evaluated_depsgraph_get()

    def ok(cam, tgt, bid):
        o = Vector(cam); d = Vector(tgt) - o
        dist = d.length
        hit, loc, nrm, idx, ob, mat = scene.ray_cast(dg, o, d.normalized(), distance=dist + 2.0)
        return bool(hit) and ob is not None and ob.name == f'B_{refs[bid]}' and (loc - o).length > dist * 0.6
    return ok


def street_views(data, n=4, validate=None):
    """cameras across the street from the longest street facades, kept outside all footprints"""
    def inside(pt, poly):
        x, y = pt; c = False
        for i in range(len(poly)):
            x0, y0 = poly[i]; x1, y1 = poly[(i + 1) % len(poly)]
            if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                c = not c
        return c
    polys = [p['poly'] for p in data['parts']]
    segs = sorted([s for s in data['segments'] if s['street'] and s['z0'] == 0], key=lambda s: -math.dist(s['start'], s['end']))
    views, used = {}, set()
    for s in segs:
        if s['bid'] in used:
            continue
        (x0, y0), (x1, y1) = s['start'], s['end']
        L = math.dist(s['start'], s['end'])
        dx, dy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -dy, dx                      # outward
        mx, my = (x0 + x1) / 2, (y0 + y1) / 2
        best = None
        tz = min(s['z1'] * 0.45, 9)
        for D in (16, 13, 10, 8, 6, 4.5):
            for side in (0.0, 0.25, -0.25):
                cx = mx + nx * D + dx * side * L
                cy = my + ny * D + dy * side * L
                if any(inside((cx, cy), p) for p in polys):
                    continue
                if validate and not validate((cx, cy, 1.7), (mx, my, tz), s['bid']):
                    continue
                best = (cx, cy, D)
                break
            if best:
                break
        if not best:
            continue
        used.add(s['bid'])
        views[f'street_{len(views)}'] = ((best[0], best[1], 1.7), (mx, my, tz), 18 if best[2] < 9 else 24)
        if len(views) >= n:
            break
    return views
