"""Turns kit specs ("name|{json parameters}", written by scripts/facade.py and scripts/furniture.py) into mesh
objects, one collection per level of detail. Children are named K0000, K0001... in the order of the spec list, so a
Collection Info node with 'Pick Instance' finds kit i at index i in every collection.
"""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

import json, math
import bpy, mathutils
import materials, meshkit, facade_kits, street_kits, world_kits, nature_kits, vehicle_kits, place_kits, landmark_kits, people_kits, tree_kits, clutter_kits, shop_kits, shop_rooms
from site_build import _import_model, _decimated

if TYPE_CHECKING:
    from meshkit import Mesh


KITS = {
    k: f
    for m in (
        facade_kits,
        street_kits,
        world_kits,
        nature_kits,
        vehicle_kits,
        place_kits,
        landmark_kits,
        people_kits,
        clutter_kits,
        shop_kits,
        shop_rooms,
    )
    for k, f in m.KITS.items()
}
_models: dict = {}


def _model(
    M: dict,
    lod: int,
    n: str,
    ratio: float = 1.0,
    yaw: float = 0.0,
    s: float = 1.0,
    wall: bool = False,
    far: bool = True,
    tris: int | None = None,
) -> bpy.types.Mesh:
    """imported CC0 model. ratio: share of the triangles kept in the closest level (or tris: how many); wall: back on y 0, facing +Y"""
    tmp = bpy.context.scene.collection
    if n not in _models:
        ob = _import_model(n, tmp)
        ob.data.transform(mathutils.Matrix.Rotation(math.pi if wall else 0.0, 4, 'Z'))
        co = [v.co for v in ob.data.vertices]
        lo = [min(c[a] for c in co) for a in range(3)]
        hi = [max(c[a] for c in co) for a in range(3)]
        t = (-(lo[0] + hi[0]) / 2, -lo[1] if wall else -(lo[1] + hi[1]) / 2, -lo[2])
        ob.data.transform(mathutils.Matrix.Translation(t))
        _models[n] = ob
    src = _models[n]
    if lod == 2 and not far:
        return bpy.data.meshes.new('empty')
    ntri = sum(len(p.vertices) - 2 for p in src.data.polygons)
    r = min(1.0, (tris / max(ntri, 1) if tris else ratio) * (1.0, 0.25, 0.05)[lod])
    r = min(1.0, max(r, 60 / max(ntri, 1)))
    ob = _decimated(src, 'tmp', r, tmp)
    me = ob.data
    bpy.data.objects.remove(ob)
    me.transform(mathutils.Matrix.Rotation(yaw, 4, 'Z') @ mathutils.Matrix.Scale(s, 4))
    return me


def make(spec: str, M: dict, lod: int, mid: bool = False) -> bpy.types.Mesh | Mesh:
    name, _, js = spec.partition('|')
    kw = json.loads(js) if js else {}
    if name == 'model':
        return _model(M, lod, **kw)
    if name in ('tree', 'street_tree'):
        return tree_kits.tree(M, lod, **kw)
    mk = meshkit.Mesh(lod, mid)
    KITS[name](mk, M, **kw)
    return mk if name in ('person', 'sitter', 'car') else mk.without_hidden(name)


def collection(
    cname: str, specs: list[str], M: dict, lod: int, parent: Any = None, mid: bool = False
) -> tuple[bpy.types.Collection, int]:
    """the pieces as objects of one collection, numbered in the order of the plan -> it, and its triangles"""
    c = bpy.data.collections.new(cname)
    (parent or bpy.context.scene.collection).children.link(c)
    tris = 0
    for i, spec in enumerate(specs):
        nm = f'K{i:04d}_L{lod}'
        r = make(spec, M, lod, mid)
        me = r if isinstance(r, bpy.types.Mesh) else r.to_mesh(nm, materials.UV_SCALE)
        me.name = nm + '_' + spec.partition('|')[0]
        ob = bpy.data.objects.new(f'{cname}_{i:04d}', me)
        c.objects.link(ob)
        tris += sum(len(p.vertices) - 2 for p in me.polygons)
    return c, tris


def finish() -> None:
    for o in _models.values():
        bpy.data.objects.remove(o)
    _models.clear()


def cutters(specs: list[str], mid: int) -> bpy.types.Collection:
    """one mesh per opening shape for the boolean; faces carry mid = -1 (wall material of the building)"""
    c = bpy.data.collections.new('SB_Cutters')
    bpy.context.scene.collection.children.link(c)
    for i, spec in enumerate(specs):
        mk = meshkit.Mesh(0)
        facade_kits.cutter(mk, None, **json.loads(spec))
        me = bpy.data.meshes.new(f'Cut{i:03d}')
        me.from_pydata(mk.v, [], mk.f)
        me.attributes.new('mid', 'FLOAT', 'FACE').data.foreach_set('value', [float(mid)] * len(mk.f))
        c.objects.link(bpy.data.objects.new(f'Cut_{i:03d}', me))
    return c
