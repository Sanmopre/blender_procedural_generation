"""Import the exported GLB into an empty scene and render it (checks what Godot will get)."""
import bpy, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render
argv = sys.argv[sys.argv.index('--') + 1:]
glb, inp, out = [os.path.abspath(a) for a in argv[:3]]
SHOW = int(argv[3]) if len(argv) > 3 else 0     # level of detail to preview
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs = [o for o in bpy.data.objects if o.type == 'MESH']
print('GLB objects', len(objs), 'materials', len(bpy.data.materials), 'images', len(bpy.data.images))
for o in objs[:3]:
    print(' ', o.name, len(o.data.polygons), 'uv', [u.name for u in o.data.uv_layers], dict(o.items()).keys())
import re
def far(o):           # LOD1/LOD2 nodes and everything under them: preview the closest level only
    while o is not None:
        m = re.search(r'_LOD(\d)', o.name)
        if m:
            return int(m.group(1)) != SHOW and not (SHOW > 0 and o.name.startswith('Props_Small'))
        o = o.parent
    return False
for o in objs:
    o.hide_render = far(o)
objs = [o for o in objs if not o.hide_render]
print(f'LOD{SHOW} objects', len(objs), 'tris', sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in objs))
data = json.load(open(inp))
views = {'overview': ((55, -70, 55), (0, 0, 4), 35)}
if SHOW == 0:
    views.update(dict(list(render.street_views(data).items())[:2]))  # GLB objects keep the B_<ref> names
render.preview(bpy.context.scene, objs, out, views=views, samples=32, res=(1200, 750))
