"""Photos of a finished GLB, so of what engines get, closest level of detail only (tests/looks.py runs it with Blender's Python).

usage: python tests/glb_photos.py -- <model.glb> <out prefix> <views.json>       views: {name: [[camera], [target], lens]}
"""

import json, os, re, sys

import bpy

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'blender'))
import render

glb, out, views = sys.argv[sys.argv.index('--') + 1 :]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.abspath(glb))


def level(o):
    while o:
        m = re.search(r'_LOD(\d)', o.name)
        if m:
            return int(m[1])
        o = o.parent
    return 0


for o in bpy.data.objects:
    o.hide_render = level(o) > 0
render.preview(
    bpy.context.scene,
    None,
    os.path.abspath(out),
    views=json.loads(views),
    sun_energy=5.0,
    sky_power=0.22,
    sun_from=-110,
    samples=10,
    res=(1000, 625),
)
