"""Import the exported GLB into an empty scene and render it (checks what Godot will get)."""
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render
argv = sys.argv[sys.argv.index('--') + 1:]
glb, inp, out = [os.path.abspath(a) for a in argv[:3]]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs = [o for o in bpy.data.objects if o.type == 'MESH']
print('GLB objects', len(objs), 'materials', len(bpy.data.materials), 'images', len(bpy.data.images))
for o in objs[:3]:
    print(' ', o.name, len(o.data.polygons), 'uv', [u.name for u in o.data.uv_layers], dict(o.items()).keys())
data = json.load(open(inp))
views = {'overview': ((55, -70, 55), (0, 0, 4), 35)}
views.update(dict(list(render.street_views(data).items())[:2]))  # GLB objects keep the B_<ref> names
render.preview(bpy.context.scene, objs, out, views=views, samples=32, res=(1200, 750))
