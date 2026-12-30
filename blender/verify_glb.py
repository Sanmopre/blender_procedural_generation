"""Imports an exported GLB into an empty scene and renders it (what Godot will get).

usage: blender -b --python blender/verify_glb.py -- <model.glb> <plan of the town.json> <out> [level of detail to show]
"""

import os, re, sys

import bpy

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.path.join(os.path.dirname(__file__), '..', 'scripts')]
import render, runner
from files import read_json


def shown(o, level):
    """is this object part of that level of detail? The name of a node above it may tell"""
    while o is not None:
        m = re.search(r'_LOD(\d)', o.name)
        if m:
            return int(m.group(1)) == level or (level > 0 and o.name.startswith('Props_Small'))
        o = o.parent
    return True


def main():
    args = runner.arguments()
    if len(args) not in (3, 4):
        sys.exit(__doc__)
    glb, plan, out = [os.path.abspath(a) for a in args[:3]]
    level = int(args[3]) if len(args) > 3 else 0
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=glb)
    objs = [o for o in bpy.data.objects if o.type == 'MESH']
    print('GLB objects', len(objs), 'materials', len(bpy.data.materials), 'images', len(bpy.data.images))
    for o in objs[:3]:
        print(' ', o.name, len(o.data.polygons), 'uv', [u.name for u in o.data.uv_layers], list(o.keys()))
    for o in objs:
        o.hide_render = not shown(o, level)
    objs = [o for o in objs if not o.hide_render]
    print(f'LOD{level} objects', len(objs), 'tris', sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons))
    if not objs:
        sys.exit(f'{glb}: nothing to see at level of detail {level}')
    views = {'overview': ((55, -70, 55), (0, 0, 4), 35)}
    if level == 0:
        views.update(list(render.street_views(read_json(plan)).items())[:2])  # GLB objects keep the B_<ref> names
    render.preview(bpy.context.scene, objs, out, views=views, samples=32, res=(1200, 750))


if __name__ == '__main__':
    runner.run(main)
