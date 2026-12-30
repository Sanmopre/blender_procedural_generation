"""Turn the GN kit instances of the building objects into ordinary linked-duplicate objects for the glTF export.

Why: the glTF exporter (Blender 5.3, export_gn_mesh) fails with "StructRNA of type Mesh has been removed" when
several objects that share one node group output instances. Converting them also lets identical kit meshes be
shared across buildings (GN instances are per object), so every kit is stored once in the whole GLB.

Each `B_<ref>_kits_LOD<n>` (and `Street_kits_LOD<n>`, `Props_<name>_LOD<n>`) GN object becomes an empty of the same name (parented like the original) with one
child object per instance; the children of one kit share one mesh datablock. Godot's import script
(godot/procedural_buildings_import.gd) then merges them into MultiMeshInstance3D nodes.
"""

from __future__ import annotations

from typing import Any

import hashlib
import bpy
import numpy as np

import materials


def _mesh_key(m: bpy.types.Mesh) -> str:
    """a number that is the same for meshes that look the same"""
    nv, nl, npo = len(m.vertices), len(m.loops), len(m.polygons)
    co = np.empty(nv * 3, np.float32)
    m.vertices.foreach_get('co', co)
    h = hashlib.blake2b(np.round(co, 4).tobytes(), digest_size=16)
    lv = np.empty(nl, np.int32)
    m.loops.foreach_get('vertex_index', lv)
    h.update(lv.tobytes())
    mi = np.empty(npo, np.int32)
    m.polygons.foreach_get('material_index', mi)
    h.update(mi.tobytes())
    if len(m.uv_layers):
        uv = np.empty(nl * 2, np.float32)
        m.uv_layers[0].data.foreach_get('uv', uv)
        h.update(np.round(uv, 4).tobytes())
    h.update('|'.join(mt.name if mt else '' for mt in m.materials).encode())
    return h.hexdigest()


def _grab(m: bpy.types.Mesh) -> dict:
    """raw arrays of an evaluated mesh (copied: the depsgraph owns m)"""
    nv, nl, npo = len(m.vertices), len(m.loops), len(m.polygons)
    d = {
        'co': np.empty(nv * 3, np.float32),
        'lv': np.empty(nl, np.int32),
        'ls': np.empty(npo, np.int32),
        'lt': np.empty(npo, np.int32),
        'mi': np.empty(npo, np.int32),
        'sm': np.empty(npo, bool),
        'mats': [mt and mt.original for mt in m.materials],
    }
    m.vertices.foreach_get('co', d['co'])
    m.loops.foreach_get('vertex_index', d['lv'])
    m.polygons.foreach_get('loop_start', d['ls'])
    m.polygons.foreach_get('loop_total', d['lt'])
    m.polygons.foreach_get('material_index', d['mi'])
    m.polygons.foreach_get('use_smooth', d['sm'])
    if len(m.uv_layers):  # GN meshes may have a UV map but no active one
        d['uv'] = np.empty(nl * 2, np.float32)
        m.uv_layers[0].data.foreach_get('uv', d['uv'])
    if m.has_custom_normals:  # tree crowns
        d['no'] = np.empty(nl * 3, np.float32)
        m.corner_normals.foreach_get('vector', d['no'])
    return d


def _box_uv(d):
    """texture coordinates from the side each face looks to, for kits that have none: their materials have pictures"""
    co = d['co'].reshape(-1, 3)[d['lv']]
    nl, npo = len(d['lv']), len(d['ls'])
    face = np.repeat(np.arange(npo), d['lt'])  # of each corner (faces are stored one after the other)
    after = np.arange(nl) + 1
    end = d['ls'] + d['lt'] - 1
    after[end] = d['ls']
    n = np.zeros((npo, 3), np.float64)
    np.add.at(n, face, np.cross(co, co[after]))  # Newell's normal
    side = np.abs(n).argmax(1)[face]
    size = np.array([max(materials.UV_SCALE.get(m.name, 1.0), 0.1) if m else 1.0 for m in d['mats']] or [1.0])[
        np.clip(d['mi'], 0, max(len(d['mats']) - 1, 0))
    ][face]
    u = np.where(side == 0, co[:, 1], co[:, 0])
    v = np.where(side == 2, co[:, 1], co[:, 2])
    return (np.stack([u, v], 1) / size[:, None]).astype(np.float32).ravel()


def _build(name: str, d: dict) -> bpy.types.Mesh:
    """a mesh from its arrays"""
    me = bpy.data.meshes.new(name)
    nv, nl, npo = len(d['co']) // 3, len(d['lv']), len(d['ls'])
    me.vertices.add(nv)
    me.vertices.foreach_set('co', d['co'])
    me.loops.add(nl)
    me.loops.foreach_set('vertex_index', d['lv'])
    me.polygons.add(npo)
    me.polygons.foreach_set('loop_start', d['ls'])
    me.polygons.foreach_set('loop_total', d['lt'])
    for mt in d['mats']:
        me.materials.append(mt)
    me.polygons.foreach_set('material_index', d['mi'])
    me.polygons.foreach_set('use_smooth', d['sm'])
    if npo:
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', d['uv'] if 'uv' in d else _box_uv(d))
    me.update(calc_edges=True)
    me.validate(clean_customdata=False)
    if 'no' in d and len(me.loops) == nl:
        me.normals_split_custom_set(d['no'].reshape(-1, 3))
    return me


def instances_to_objects(
    kit_objs: list, coll: bpy.types.Collection, log: Any = print
) -> tuple[dict[str, bpy.types.Object], list[bpy.types.Object]]:
    """returns (holders, created objects); kit_objs are hidden from the export selection by the caller"""
    names = {o.name for o in kit_objs}
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    data, inst = {}, []  # key -> arrays ; (src name, key, matrix)
    seen_ptr = {}
    for di in dg.object_instances:
        if not di.is_instance or di.parent is None or di.parent.original.name not in names:
            continue
        if di.object.type != 'MESH':
            continue
        m = di.object.data
        p = m.as_pointer()
        key = seen_ptr.get(p)
        if key is None:
            key = seen_ptr[p] = _mesh_key(m)
            if key not in data:
                data[key] = _grab(m)
        inst.append((di.parent.original.name, key, di.matrix_world.copy()))
    meshes = {k: _build(f'Kit_{i:03d}', d) for i, (k, d) in enumerate(data.items())}
    holders, created, hw_inv = {}, [], {}
    for src in kit_objs:
        e = bpy.data.objects.new(src.name + '_tmp', None)
        coll.objects.link(e)
        e.parent = src.parent
        e.matrix_parent_inverse = src.matrix_parent_inverse.copy()
        e.matrix_basis = src.matrix_basis.copy()
        for k in src.keys():  # (an object of Blender has no iterator)
            e[k] = src[k]
        holders[src.name] = e
        hw_inv[src.name] = src.matrix_world.inverted()  # holder world == GN object world
    for sname, key, mw in inst:
        o = bpy.data.objects.new(f'{sname}_{meshes[key].name}', meshes[key])
        coll.objects.link(o)
        o.parent = holders[sname]
        o.matrix_basis = hw_inv[sname] @ mw
        created.append(o)
    log(
        'kit instances -> objects:',
        len(created),
        'unique kit meshes:',
        len(meshes),
        'tris',
        sum(sum(len(p.vertices) - 2 for p in me.polygons) for me in meshes.values()),
    )
    return holders, created


def swap_names(kit_objs: list[bpy.types.Object], holders: dict[str, bpy.types.Object]) -> None:
    """give the export holders the GN objects' names (and back afterwards)"""
    for src in kit_objs:
        h = holders[src.name]
        n = src.name
        src.name = n + '_gn'
        h.name = n


def bake(obs: list[bpy.types.Object], coll: bpy.types.Collection) -> dict[str, bpy.types.Object]:
    """plain copies of the generated objects. The exporter evaluates the whole scene again for every object that has a
    modifier, so nothing it sees may have one"""
    dg = bpy.context.evaluated_depsgraph_get()
    made = {}
    for src in obs:
        o = bpy.data.objects.new(
            src.name + '_tmp',
            bpy.data.meshes.new_from_object(src.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg),
        )
        coll.objects.link(o)
        o.parent = src.parent
        o.matrix_parent_inverse = src.matrix_parent_inverse.copy()
        o.matrix_basis = src.matrix_basis.copy()
        for k in src.keys():  # (an object of Blender has no iterator)
            o[k] = src[k]
        made[src.name] = o
    return made
