"""Kit pieces made of nodes, instanced by main_tree.py on the tiled roofs. Origin at roof level, +Z up."""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from gn import Tree

if TYPE_CHECKING:
    import bpy


def bars(t, axis, a0, a1, fixed, z0, z1, spacing, th, mat, skip_ends=True):
    """vertical square bars every `spacing` along X ('x') or Y ('y') between a0..a1."""
    L = a1 - a0
    n = max(1, int(round(L / spacing)))
    step = L / n
    cnt = n - 1 if skip_ends else n + 1
    start = a0 + step if skip_ends else a0
    if cnt <= 0:
        return None
    if axis == 'x':
        s, off = (start, fixed, (z0 + z1) / 2), (step, 0, 0)
    else:
        s, off = (fixed, start, (z0 + z1) / 2), (0, step, 0)
    pts = t.line_points(cnt, s, off)
    bar = t.n('GeometryNodeMeshCube', {'Size': (th, th, z1 - z0)})[0]
    return t.setmat(t.realize(t.instance(pts, bar)), mat)


def kit_chimney(name: str, M: dict, wall: bpy.types.Material) -> Any:
    """chimney; origin at roof level, extends 1.2 m below to sit on sloped roofs"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [
        t.box(-0.3, 0.3, -0.3, 0.3, -1.2, 1.1, wall),
        t.box(-0.36, 0.36, -0.36, 0.36, 1.1, 1.18, M['stone']),
        t.box(-0.1, 0.1, -0.1, 0.1, 1.18, 1.4, M['roof_flat']),
        t.box(-0.25, 0.25, -0.25, 0.25, 1.4, 1.45, M['roof_tile']),
        t.box(-0.08, 0.08, -0.08, 0.08, 1.45, 1.455, M['flue_home']),
    ]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_antenna(name: str, M: dict) -> Any:
    """television aerial of the flat roofs"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    iron = M['alu_dark']
    parts = [t.box(-0.02, 0.02, -0.02, 0.02, 0, 3.2, iron)]
    for k, z in enumerate((2.4, 2.75, 3.05)):
        w = 0.9 - 0.2 * k
        parts.append(t.box(-0.012, 0.012, -w / 2, w / 2, z - 0.01, z + 0.01, iron))
        parts.append(bars(t, 'y', -w / 2, w / 2, 0.0, z - 0.01, z + 0.012, 0.09, 0.008, iron, skip_ends=False))
    dish = t.n('GeometryNodeMeshCone', {'Vertices': 20, 'Radius Top': 0.4, 'Radius Bottom': 0.05, 'Depth': 0.15})[
        'Mesh'
    ]
    parts.append(t.setmat(t.xform(dish, t=(0, 0.12, 1.5), r=t.euler(-3.14159265 / 2 + 0.6, 0, 0)), M['ac']))
    parts.append(t.box(-0.15, 0.15, -0.15, 0.15, 0, 0.08, M['roof_flat']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def build_all(M: dict) -> dict:
    """what is still made of nodes: the roof antenna and the chimneys that main_tree scatters on tiled roofs (the
    facade pieces are in facade_kits.py)"""
    return {
        'roof_props': [kit_antenna('K_Antenna', M)],
        'chimneys': [kit_chimney(f'K_Chimney_{w}', M, M['wall'][w]) for w in range(len(M['wall']))],
    }
