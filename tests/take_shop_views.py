"""Takes the pictures of the shops' insides for scripts/shop_views.py (assets/shops/views.jpg), out of the 3D rooms of blender/shop_rooms.py.
Needed again only when the rooms change:   python tests/take_shop_views.py            [trade ...]    (all of them or the named ones, on every core; all take about 7 minutes)
"""

import math, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'blender'), os.path.join(ROOT, 'scripts')]
import shop_views as V

JOBS = [(t, v) for t in V.TRADES for v in range(V.VARIANTS)]


def shoot(out, part, parts, only):
    import bpy, materials, meshkit, shop_rooms

    bpy.ops.wm.read_factory_settings(use_empty=True)
    M, sc = materials.build(), bpy.context.scene
    W, H, D, far = 3.2, 2.75, 2.4, 7.0
    cam = bpy.data.cameras.new('c')
    co = bpy.data.objects.new('c', cam)
    sc.collection.objects.link(co)
    sc.camera = co
    co.location = (0, far, 1.45)
    co.rotation_euler = (math.pi / 2, 0, math.pi)
    cam.sensor_width = 36
    cam.lens = 36 * (far + 0.2) / (W - 0.10)
    cam.shift_y = -(1.45 - H / 2) / (W - 0.10)
    w = bpy.data.worlds.new('w')
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.8, 0.88, 1, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = 0.35
    sc.render.engine = 'CYCLES'
    sc.cycles.samples = 16
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2
    sc.view_settings.view_transform = 'Standard'
    sc.render.use_persistent_data = True
    sc.render.resolution_x, sc.render.resolution_y, sc.render.threads_mode, sc.render.threads = V.W, V.H, 'FIXED', 1
    sc.render.pixel_aspect_y = (H - 0.08) * V.W / V.H / (W - 0.10)
    for t, v in [j for j in JOBS if j[0] in only or not only][part::parts]:
        mk = meshkit.Mesh(0)
        shop_rooms.shop_room(
            mk, M, t, W, H, D, v, (W / 2 - 1.1, W / 2 - 0.06) if v % 2 else (-W / 2 + 0.06, -W / 2 + 1.1)
        )
        ob = bpy.data.objects.new('room', mk.to_mesh('room', materials.UV_SCALE))
        sc.collection.objects.link(ob)
        sc.render.filepath = f'{out}/{t}_{v}.png'
        bpy.ops.render.render(write_still=True)
        me = ob.data
        bpy.data.objects.remove(ob)
        bpy.data.meshes.remove(me)


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == '-part':
        shoot(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5:])
        sys.exit()
    from PIL import Image

    only, path = sys.argv[1:], os.path.join(ROOT, 'assets', 'shops', 'views.jpg')
    with tempfile.TemporaryDirectory() as tmp:
        n = os.cpu_count()
        ps = [
            subprocess.Popen([sys.executable, __file__, '-part', tmp, str(i), str(n), *only], stdout=subprocess.DEVNULL)
            for i in range(n)
        ]
        assert not any(p.wait() for p in ps)
        im = Image.open(path).convert('RGB') if only else Image.new('RGB', (V.WIDTH, V.ROWS * V.H))
        for t, v in [j for j in JOBS if j[0] in only or not only]:
            im.paste(Image.open(f'{tmp}/{t}_{v}.png').convert('RGB'), V.cell(t, v))
    im.save(path, quality=88, subsampling=0)
