"""SB_Props_<Category>_L<lod>: instance the planned street props (data/site_*.json 'props', made by
scripts/furniture.py) with the kit of their kind / variant at one level of detail.

Input Points: one vertex per prop at its final position (z already on the street surface), attributes
k (kind), v (variant), yaw, s (scale). The output stays INSTANCES (not realized): the glTF exporter
(export_gn_mesh) then writes every kit once as a mesh and one node per prop, and Godot shares the mesh.
"""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

import props_kits as PK
from gn import Tree

if TYPE_CHECKING:
    import bpy


def build(
    K: dict[tuple[int, ...], bpy.types.Object], models: dict[int, list[bpy.types.Object]], cat: str, lod: int
) -> Any:
    """K: {(kind, variant, lod): object}; models: {kind: [object per lod]} for the imported kinds (5 lamp post, 6 wall lantern)"""
    t = Tree(f'SB_Props_{cat}_L{lod}', ins=[('Geometry', 'GEO'), ('Points', 'OBJ')], outs=[('Geometry', 'GEO')])
    A = t.attr
    pts = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Points')}, transform_space='ORIGINAL')['Geometry']
    rot = t.euler(0, 0, A('yaw'))
    scl = A('s')
    outs = []
    for kind, (c, nv, nl) in PK.KINDS.items():
        if c != cat or lod >= nl:
            continue
        for v in range(nv):
            ob = models[kind][lod] if kind in models else K.get((kind, v, lod))
            if ob is None:
                continue
            oi = t.n('GeometryNodeObjectInfo', None, transform_space='ORIGINAL')
            oi.node.inputs['Object'].default_value = ob
            geo = oi['Geometry']
            sel = A('k').eq(float(kind)) & A('v').eq(float(v))
            outs.append(t.instance(pts, geo, sel=sel, rot=rot, scale=scl))
    if not outs:
        return None
    t.out(Geometry=t.join(*outs))
    return t.tree
