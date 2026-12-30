"""Leaves out the faces of a kit piece that nobody can ever see: backs that lie on the wall, undersides on the ground, joints inside.
A face stays when a ray from any of its sample points gets away from the piece in a direction somebody can look from. Panes, nets and
leaves let the rays through and are never left out themselves. The answers are kept in textures/generated/seen/ (they are the same in
every block of a district)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import hashlib, math, os
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

if TYPE_CHECKING:
    import bpy


DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'textures', 'generated', 'seen')
VERSION = b'4'
# pieces with a wall behind them (y < 0): seen from in front of it only
WALL = {
    'pane',
    'frame',
    'sill',
    'surround',
    'curtain',
    'blind',
    'shutters',
    'reja',
    'balcony',
    'mirador',
    'door',
    'garage',
    'aircon',
    'awning',
    'plate',
    'lintel',
    'lantern',
    'shop_front',
    'shop_room',
    'shop_sign',
    'shop_blade',
    'shop_awning',
    'blade_sign',
    'wall_lamp',
    'wall_sign',
    'wall_fan',
    'louvre',
    'light_band',
    'steel_door',
    'dock',
    'canopy',
    'house_door',
    'plank_door',
    'church_door',
    'barn_door',
    'clock',
    'dish',
    'meterbox',
    'vent',
    'weather',
    'grime',
    'laundry',
    'wallpot',
    'hanging_basket',
    'porch',
    'door_hood',
    'fire_escape',
    'bills',
    'graffito',
    'notice',
    'medallion',
    'quoins',
    'pilaster',
    'gutter',
    'downpipe',
    'dentils',
    'modillion',
    'hood',
    'stained',
    'timber_bay',
    'gable_window',
    'ivy',
    'box_flowers',
    'lobby',
    'hall_window',
    'oculus',
    'church_portal',
    'joist_end',
    'giant_order',
    'entablature',
}
# pieces that hang in the air: seen from below as well
HANG = {
    'sail',
    'bulbs',
    'garland',
    'cable_span',
    'pole_wires',
    'clothesline',
    'bell',
    'eave',
    'rake',
    'gable_frame',
    'terrace',
    'corner_post',
    'jetbridge',
    'airliner',
    'bizjet',
    'turboprop',
    'light_plane',
}
_n = 96
_g = math.pi * (3 - 5**0.5)
DIRS = [
    Vector((math.cos(i * _g) * math.sqrt(1 - z * z), math.sin(i * _g) * math.sqrt(1 - z * z), z))
    for i in range(_n)
    for z in [1 - (2 * i + 1) / _n]
]
_clear: dict = {}


def clear(m: bpy.types.Material) -> bool:
    """does light get through this material?"""
    if m is None:
        return False
    if m.name not in _clear:
        b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
        _clear[m.name] = b is None or bool(b.inputs['Alpha'].links) or b.inputs['Alpha'].default_value < 0.99
    return _clear[m.name]


def keep(vs: list[tuple], fs: list[tuple[int, ...]], solid: list[bool], name: str) -> np.ndarray:
    """for every face: may somebody see it? solid: per face, False = lets light through"""
    h = hashlib.blake2b(VERSION + name.encode(), digest_size=16)
    h.update(np.round(np.asarray(vs, np.float32), 4).tobytes())
    h.update(np.fromiter((i for f in fs for i in (*f, -1)), np.int32).tobytes())
    h.update(np.asarray(solid, bool).tobytes())
    path = os.path.join(DIR, h.hexdigest() + '.npy')
    if os.path.exists(path):
        try:
            return np.unpackbits(np.load(path))[: len(fs)].astype(bool)
        except (ValueError, OSError):  # (another block is writing it)
            pass
    wall, hang = name in WALL, name in HANG
    dirs = [d for d in DIRS if d.y > 0.02 and (name != 'shop_room' or abs(d.z) < 0.75)] if wall else DIRS
    if name == 'shop_room':
        dirs = dirs[::2]
    low = [d for d in dirs if d.z > -0.12] if not wall and not hang else dirs
    V = [Vector(v) for v in vs]
    ok = np.ones(len(fs), bool)
    fs = list(fs)
    real = len(fs)
    own = list(range(real))  # faces of four points that are not flat: as two triangles, else they hide themselves
    for k in range(real):
        if len(fs[k]) == 4 and solid[k]:
            a, b, c, d = (V[i] for i in fs[k])
            n = (b - a).cross(c - a)
            if n.length > 1e-10 and abs((d - a).dot(n.normalized())) > 0.0003:
                i = fs[k]
                fs[k] = (i[0], i[1], i[2])
                fs.append((i[0], i[2], i[3]))
                own.append(k)
    solid = list(solid) + [True] * (len(fs) - real)
    ok = np.ones(len(fs), bool)
    walls = [f for f, s in zip(fs, solid) if s]
    if walls:
        cast = BVHTree.FromPolygons(V, walls).ray_cast
        last = None
        for k, (f, s) in enumerate(zip(fs, solid)):
            if not s:
                continue
            P = [V[i] for i in f]
            n = Vector()
            for i in range(1, len(P) - 1):
                n += (P[i] - P[0]).cross(P[i + 1] - P[0])
            if n.length < 1e-10:
                ok[k] = False
                continue  # no area at all
            n.normalize()
            c = sum(P, Vector()) / len(P)
            pts = [c] + [c.lerp(p, 0.88) for p in P[:12]]
            size = max((p - c).length for p in P)
            if size > 0.25:
                pts += [c.lerp(p, 0.45) for p in P[:12]] + [c.lerp((p + q) / 2, 0.9) for p, q in zip(P[:12], P[1:13])]
                e = 1 - 0.015 / size
                pts += [c.lerp(p, e) for p in P[:12]] + [
                    c.lerp((p + q) / 2, 1 - 0.015 / max((p + q - c * 2).length / 2, 0.03))
                    for p, q in zip(P[:12], P[1:12] + P[:1])
                ]  # a large one may look out at its rim only
            see = False
            for p in pts:
                D = low if p.z < 0.35 else dirs
                for d in [last, *D] if last is not None and (last.z > -0.12 or D is dirs) else D:
                    a = d.dot(n)
                    if abs(a) > 0.015 and cast(p + n * (0.0005 if a > 0 else -0.0005) + d * 0.0003, d)[0] is None:
                        see = True
                        last = d
                        break
                if see:
                    break
            ok[k] = see
    for k in range(real, len(fs)):
        ok[own[k]] |= ok[k]
    ok = ok[:real]
    os.makedirs(DIR, exist_ok=True)
    tmp = f'{path}.{os.getpid()}.npy'
    np.save(tmp, np.packbits(ok))
    os.replace(tmp, path)
    return ok
