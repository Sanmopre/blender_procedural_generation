"""Photos of a finished GLB, so of what engines get, closest level of detail only (tests/looks.py runs it with Blender's Python).

usage: python tests/glb_photos.py -- <model.glb> <out prefix> <views.json>       views: {name: [[camera], [target], lens]}
"""

import json, os, re, sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'blender'), os.path.join(ROOT, 'scripts')]
import render, runner


def level(o):
    """level of detail that an object belongs to: the name of a node above it tells"""
    while o:
        m = re.search(r'_LOD(\d)', o.name)
        if m:
            return int(m[1])
        o = o.parent
    return 0


def main():
    glb, out, views = runner.arguments()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.abspath(glb))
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


if __name__ == '__main__':
    runner.run(main)
