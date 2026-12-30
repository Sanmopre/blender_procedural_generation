"""The trees that scripts/make_trees.py has grown (textures/generated/trees/), as meshes for the kit library: tree|{"sp": "plane", "v": 0}.
Origin at the foot of the stem, on the ground. From 170 m on they
are pictures on cards (scripts/tree_pictures.py). Species, sizes and room needed: scripts/tree_table.py."""

from __future__ import annotations

from typing import Any

import sys
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / 'textures' / 'generated' / 'trees'
sys.path.insert(0, str(ROOT / 'scripts'))
from tree_pictures import ORDER, cards
from tree_table import SPECIES


def slots(M: dict, sp: str) -> list[bpy.types.Material]:
    """materials in the order of make_trees.MATS"""
    S = SPECIES[sp]
    return [M['bark_tree'][S['bark']], *M['leaf_tree'][S['leaf']], M['orange_fruit']]


def tree(M: dict, lod: int, sp: str = 'oak', v: int = 0) -> bpy.types.Mesh:
    """a tree from the leaves and branches that make_trees.py grew; the farthest level is a picture on cards"""
    v %= len(SPECIES[sp]['forms'])
    z = np.load(DIR / f'{sp}_{v}.npz')
    if lod == 2:
        return far(M, z, sp, v)
    V, F, uv, no, mat = (z[f'{k}_{lod}'] for k in ('v', 'q', 'uv', 'no', 'mat'))
    me = bpy.data.meshes.new(f'tree_{sp}')
    n = len(F)
    me.vertices.add(len(V))
    me.vertices.foreach_set('co', V.ravel())
    me.loops.add(n * 4)
    me.loops.foreach_set('vertex_index', F.ravel())
    me.polygons.add(n)
    me.polygons.foreach_set('loop_start', np.arange(n, dtype=np.int32) * 4)
    me.polygons.foreach_set('loop_total', np.full(n, 4, np.int32))
    used = np.unique(mat)
    S = slots(M, sp)
    for i in used:
        me.materials.append(S[i])
    me.polygons.foreach_set('material_index', np.searchsorted(used, mat).astype(np.int32))
    me.polygons.foreach_set('use_smooth', np.ones(n, bool))
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
    me.update(calc_edges=True)
    me.normals_split_custom_set(no.reshape(-1, 3))
    return me


def far(M: dict, z: Any, sp: str, v: int) -> bpy.types.Mesh:
    """ten triangles with a picture of the tree. The picture of the normals counts from the plain ones of the cards"""
    V, F, uv = cards(ORDER.index((sp, v)), z)
    me = bpy.data.meshes.new(f'tree_{sp}_far')
    me.from_pydata(V.tolist(), [], F.tolist())
    me.materials.append(M['tree_far'])
    me.uv_layers.new(name='UVMap').data.foreach_set('uv', uv.ravel())
    me.update()
    return me


def hull(sp: str = 'oak', v: int = 0) -> bpy.types.Mesh:
    """what blender/collisions.py tests: the boughs, and the leaves without the empty corners of their pictures"""
    z = np.load(DIR / f'{sp}_{v % len(SPECIES[sp]["forms"])}.npz')
    V, F, mat = z['v_1'], z['q_1'], z['mat_1']
    wood, leaf = F[mat == 0], V[F[mat > 0]]
    c = leaf.mean(1, keepdims=True)
    leaf = (c + (leaf - c) * 0.55).reshape(-1, 3)
    me = bpy.data.meshes.new(f'hull_{sp}')
    me.from_pydata(
        np.concatenate([V, leaf]).tolist(),
        [],
        np.concatenate([wood, np.arange(len(leaf)).reshape(-1, 4) + len(V)]).tolist(),
    )
    return me
