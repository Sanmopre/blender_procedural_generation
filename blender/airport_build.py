"""One block of an airport: the ground with its paint, the buildings, the aircraft and machines that stand in it -> GLB.

usage: python blender/airport_build.py -- <block.json> <out without .glb> [--no-webp] [--shot cam tgt lens out.png ...] [--no-export]

The block comes from scripts/airport_plan.py by way of scripts/airport.py. The GLB follows the rules of scripts/district.py: x east, y up, z south from the
origin of the package; nodes with lod_group and lod; B_<ref> holds what has to be seen from afar (buildings, aircraft, bridges, masts)."""

from __future__ import annotations


import argparse, collections, json, math, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'blender'), os.path.join(ROOT, 'scripts')]
import bpy
import numpy as np
import runner

runner.packages('shapely')
import shapely
from mathutils import Matrix
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union
import aircraft_kits, airport_halls, airport_kits, airport_materials, kit_library, lod, materials, meshkit, people_kits, surfaces
from files import read_json
from runner import log

for m in (aircraft_kits, airport_kits, airport_halls):
    kit_library.KITS.update(m.KITS)
airport_halls.PEOPLE[:] = [
    k[:-5] for k in people_kits.figures() if k.endswith('_info') and not any(w in k for w in ('sit', 'seat'))
]


class Heights:
    def __init__(self, d: dict) -> None:
        self.x0, self.y0, self.s = d['x0'], d['y0'], d['step']
        self.h = np.array(d['h'])

    def at(self, x: float | np.ndarray, y: float | np.ndarray) -> float | np.ndarray:
        i, j = (
            np.clip((np.asarray(x) - self.x0) / self.s, 0, self.h.shape[1] - 1.001),
            np.clip((np.asarray(y) - self.y0) / self.s, 0, self.h.shape[0] - 1.001),
        )
        a, b = i.astype(int), j.astype(int)
        u, v = i - a, j - b
        h = self.h
        return (h[b, a] * (1 - u) + h[b, a + 1] * u) * (1 - v) + (h[b + 1, a] * (1 - u) + h[b + 1, a + 1] * u) * v


SURFACE = {'tarmac': 'tarmac', 'apron': 'apron', 'road': 'road_asphalt', 'paving': 'slabs', 'grass': 'meadow'}


def ground(q, M, H):
    """every surface and every line of paint as faces of one net: nothing lies on top of anything, so nothing flickers"""
    B = box(*q['box'])
    G = [
        (n, unary_union([Polygon(p[0], p[1:]).buffer(0) for p in ps]).intersection(B), dz) for n, ps, dz in q['ground']
    ]
    x0, y0, x1, y1 = q['box']
    a = q['axis']
    c, s = math.cos(a), math.sin(a)
    step = 7.5
    cuts = []
    R = [(x * c + y * s, -x * s + y * c) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
    u0, u1 = min(p[0] for p in R), max(p[0] for p in R)
    v0, v1 = min(p[1] for p in R), max(p[1] for p in R)

    def at(u, v):
        return (u * c - v * s, u * s + v * c)

    cuts += [
        LineString([at(k * step, v0), at(k * step, v1)]) for k in range(math.floor(u0 / step), math.ceil(u1 / step) + 1)
    ] + [
        LineString([at(u0, k * step), at(u1, k * step)]) for k in range(math.floor(v0 / step), math.ceil(v1 / step) + 1)
    ]
    area = unary_union([g for _, g, _ in G])
    edge = [g.boundary for n, g, _ in G if not g.is_empty]
    net = shapely.set_precision(
        unary_union(
            [shapely.set_precision(e, 0.001) for e in edge]
            + [shapely.set_precision(l.intersection(area), 0.001) for l in cuts]
        ),
        0.001,
    )
    faces = [f for f in polygonize(net) if f.area > 1e-5]
    pts = shapely.points([f.representative_point().coords[0] for f in faces])
    kind = np.full(len(faces), -1)
    dz = np.zeros(len(faces))
    under = [(i, g, d) for i, (n, g, d) in enumerate(G) if d is not None and n != 'hole']
    for i, (n, g, d) in enumerate(G):
        todo = np.flatnonzero(kind < 0)
        shapely.prepare(g)
        hit = todo[shapely.contains_properly(g, pts[todo])]
        kind[hit] = i
        for k in hit if d is None else ():
            dz[k] = next((d2 for _, g2, d2 in under if g2.contains(pts[k])), 0)  # paint lies as high as what it is on
        if d is not None:
            dz[hit] = d
    soups = collections.defaultdict(lambda: ([], [], []))  # material -> vertices, faces, uvs
    size = 30.0

    def uv(x, y, mat, name):
        u, v = x * c + y * s, -x * s + y * c
        k = materials.UV_SCALE.get(mat.name, 1.0)
        return u / k, v / k

    walls = {}
    for f, k, d in zip(faces, kind, dz):
        if k < 0 or G[k][0] == 'hole':
            m = None
        else:
            n = G[k][0]
            m = M['mark'][n[5:]] if n.startswith('mark.') else M[SURFACE[n]]
        for r in (f.exterior, *f.interiors):
            r = list((r if (r is f.exterior) == r.is_ccw else shapely.LinearRing(list(r.coords)[::-1])).coords)
            for p, t in zip(r, r[1:]):
                walls[p, t] = d if m is not None else None
        if m is None:
            continue
        V, F, U = soups[m.name]
        big = n in ('apron', 'tarmac', 'road')
        gx = f.representative_point()
        tile = (math.floor((gx.x * c + gx.y * s) / size), math.floor((-gx.x * s + gx.y * c) / size))
        turn = (tile[0] * 73856093 ^ tile[1] * 19349663) % 4
        flip = (tile[0] * 83492791 ^ tile[1] * 297121507) % 2  # each square of the slabs turned another way
        for t in airport_halls.triangles(f):
            o = len(V)
            V += [(x, y, d) for x, y in t]
            F.append((o, o + 1, o + 2))
            for x, y in t:
                a_, b_ = uv(x, y, m, n)
                if big and materials.UV_SCALE.get(m.name) == 30.0:
                    a_, b_ = a_ - tile[0], b_ - tile[1]
                    if flip:
                        a_ = 1 - a_
                    for _ in range(turn):
                        a_, b_ = b_, 1 - a_
                U.append((a_, b_))
    kerb = soups[M['road_curb'].name]
    for (p, t), d in walls.items():  # kerbs, and a skirt at the edge of the airport
        if d is None:
            continue
        e = walls.get((t, p), 'edge')
        if e is None:
            continue

        def on_rim(x, y):
            return abs(x - x0) < 0.002 or abs(x - x1) < 0.002 or abs(y - y0) < 0.002 or abs(y - y1) < 0.002

        if e == 'edge':
            if on_rim(*p) and on_rim(*t) and (abs(p[0] - t[0]) < 0.002 or abs(p[1] - t[1]) < 0.002):
                continue  # the next block goes on here
            lo = d - 0.7
        elif e < d - 0.001:
            lo = e
        else:
            continue
        V, F, U = kerb
        o = len(V)
        L = math.dist(p, t)
        V += [(*p, lo), (*t, lo), (*t, d), (*p, d)]
        F.append((o, o + 1, o + 2, o + 3))
        w = (p[0] + p[1]) % 7
        U += [(w, 0), (w + L, 0), (w + L, d - lo), (w, d - lo)]
    byname = {m.name: m for m in bpy.data.materials}
    par = bpy.data.objects.new('Site_Ground', None)
    bpy.context.scene.collection.objects.link(par)
    n = 0
    for name, (V, F, U) in soups.items():
        if not F:
            continue
        v = np.array(V, float)
        v[:, 2] += H.at(v[:, 0], v[:, 1])
        key = np.round(v * 1000).astype(np.int64)
        _, first, back = np.unique(key, axis=0, return_index=True, return_inverse=True)
        v = v[first]
        F = [tuple(int(back.ravel()[i]) for i in f) for f in F]
        me = bpy.data.meshes.new('Ground_' + name)
        me.from_pydata(v.tolist(), [], F)
        me.materials.append(byname[name])
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array(U, np.float32).ravel())
        me.polygons.foreach_set('use_smooth', [name != M['road_curb'].name] * len(F))
        me.update(calc_edges=True)
        ob = bpy.data.objects.new('Ground_' + name, me)
        ob.parent = par
        bpy.context.scene.collection.objects.link(ob)
        n += sum(len(f) - 2 for f in F)
    log('ground', len(faces), 'faces', n, 'triangles')


def spots(q: dict, M: dict, H: Heights) -> None:
    """tyre marks and oil: thin pictures that follow the ground, gone before they could flicker"""
    if not q['spots']:
        return
    for lv in (0, 1):
        mk = meshkit.Mesh(lv)
        for i, (k, j, x, y, yaw, w, l) in enumerate(q['spots']):
            n = max(1, round(l / 3))
            c, s = math.cos(yaw), math.sin(yaw)
            vs, uv = [], []
            up = 0.008 + (i % 4) * 0.002 + lv * 0.010
            for r in range(n + 1):
                for e in (0, 1):
                    u, v = (e - 0.5) * w, (r / n - 0.5) * l
                    X, Y = x + u * c - v * s, y + u * s + v * c
                    vs.append((X, Y, float(H.at(X, Y)) + up))
                    uv.append((e, r / n))
            mk.add(vs, [(2 * r, 2 * r + 1, 2 * r + 3, 2 * r + 2) for r in range(n)], M[k][j], uvs=uv, closed=False)
        ob = bpy.data.objects.new(f'Spots_LOD{lv}', mk.to_mesh(f'Spots_{lv}', materials.UV_SCALE))
        lod.tag(ob, 'Street', lv)
        bpy.context.scene.collection.objects.link(ob)


def letters(q: dict, M: dict, H: Heights) -> None:
    """numbers of the stands on the ground"""
    if not q['letters']:
        return
    for lv in (0, 1):
        mk = meshkit.Mesh(1)
        for t in q['letters']:
            m = meshkit.Mesh(1)
            m.text(t['s'], t['size'], M['mark'][t['c']], 0, 0, 0, 0)
            c, s = math.cos(t['yaw']), math.sin(t['yaw'])
            m.v = [(-x, z, 0) for x, y, z in m.v]
            m.v = [(t['x'] + x * c - y * s, t['y'] + x * s + y * c, 0) for x, y, _ in m.v]
            m.v = [(x, y, float(H.at(x, y)) + 0.008 + lv * 0.010) for x, y, _ in m.v]
            for i, f in enumerate(m.f):
                a, b, d = (m.v[k] for k in f[:3])
                if (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0]) < 0:
                    m.f[i] = f[::-1]
                    m.uv[i] = m.uv[i] and m.uv[i][::-1]
            mk.merge(m)
        ob = bpy.data.objects.new(f'Numbers_LOD{lv}', mk.to_mesh(f'Numbers_{lv}', materials.UV_SCALE))
        lod.tag(ob, 'Street', lv)
        bpy.context.scene.collection.objects.link(ob)


def build(q: dict, M: dict) -> None:
    """everything on the block: ground, markings, letters, buildings, aircraft, things"""
    sc = bpy.context.scene
    H = Heights(q['heights'])
    ground(q, M, H)
    spots(q, M, H)
    letters(q, M, H)

    def tri(me):
        return sum(len(p.vertices) - 2 for p in me.polygons)

    for s in q['houses']:  # ---- buildings
        root = bpy.data.objects.new('B_' + s['id'], None)
        root.location.z = s['z']
        sc.collection.objects.link(root)
        n = []
        for lv in range(4):
            me = airport_halls.house(s, M, lv).to_mesh(f'{s["id"]}_{lv}', materials.UV_SCALE)
            me.validate()
            n.append(tri(me))
            if n[-1]:
                ob = bpy.data.objects.new(f'B_{s["id"]}_LOD{lv}', me)
                ob.parent = root
                lod.tag(ob, 'Buildings', lv)
                sc.collection.objects.link(ob)
        log(s['kind'], s['id'], n)
    made = {}

    def mesh(kit, k, lv):
        key = kit + json.dumps(k, sort_keys=True), lv
        if key not in made:
            if kit in ('tree', 'street_tree'):  # (these are meshes already)
                made[key] = kit_library.make(f'{kit}|{json.dumps(k)}', M, lv)
            else:
                mk = meshkit.Mesh(lv)
                kit_library.KITS[kit](mk, M, **k)
                made[key] = mk.to_mesh(f'{kit}_{len(made)}', materials.UV_SCALE)
            made[key].validate()
        return made[key]

    for t in q['tall']:  # ---- what must be seen from afar
        root = bpy.data.objects.new('B_' + t['ref'], None)
        root.location = (t['x'], t['y'], t['z'])
        root.rotation_euler = (0, 0, t['yaw'])
        sc.collection.objects.link(root)
        for lv in range(4):
            me = mesh(t['kit'], t.get('k') or {}, lv)
            if len(me.polygons):
                ob = bpy.data.objects.new(f'B_{t["ref"]}_LOD{lv}', me)
                ob.parent = root
                lod.tag(ob, 'Buildings', lv)
                sc.collection.objects.link(ob)
    log(len(q['tall']), 'aircraft, bridges, masts')
    single = collections.Counter(t['k'] for t in q['things'])
    for g in sorted({t['g'] for t in q['things']}):  # ---- machines, cars, trees, fences
        for lv in range(len(lod.RANGES[g])):
            root = bpy.data.objects.new(f'{g}_kits_LOD{lv}', None)
            lod.tag(root, g, lv)
            sc.collection.objects.link(root)
            for i, t in enumerate(t for t in q['things'] if t['g'] == g):
                kit, _, js = t['k'].partition('|')
                me = mesh(kit, json.loads(js) if js else {}, lv)
                if not len(me.polygons):
                    continue
                ob = bpy.data.objects.new(f'{g}{lv}_{i}', me)
                ob.matrix_world = Matrix.Translation((t['x'], t['y'], t['z'])) @ Matrix.Rotation(t['yaw'], 4, 'Z')
                ob.parent = root
                lod.tag(ob, g, lv)
                sc.collection.objects.link(ob)
    log(len(q['things']), 'things of', len(single), 'kinds,', sum(tri(m) for m in made.values()), 'triangles of kits')


def export(path: str, webp: bool) -> None:
    """the scene as a GLB, with what every material is made of"""
    for m in bpy.data.materials:
        if 'surface_material' not in m:
            m['surface_material'] = surfaces.of(m.name)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format='GLB',
        use_selection=True,
        export_extras=True,
        export_yup=True,
        export_apply=False,
        export_animations=False,
        **({'export_image_format': 'WEBP'} if webp else {}),
    )
    import share_textures

    share_textures.share(path)
    log('written', path, f'{os.path.getsize(path) / 1e6:.1f} MB')


def photos(out, views):
    """views: camera x,y,z, target x,y,z, lens and name, one after the other"""
    import render

    def v(t):
        return tuple(float(x) for x in t.split(','))

    if len(views) % 4:
        sys.exit('--shot: camera, target, lens and name for every photo')
    for o in bpy.data.objects:
        if o.get('lod', 0) != 0:
            o.hide_render = True
    for cam, target, lens, name in zip(*[iter(views)] * 4, strict=True):
        render.preview(
            bpy.context.scene,
            [],
            out,
            views={name: (v(cam), v(target), float(lens))},
            samples=int(os.environ.get('S', '24')),
            res=(1600, 900),
            sun_energy=3,
            sky_power=0.12,
            sun_from=float(os.environ.get('SUN', '-40')),
        )
    log('photos')


def main() -> None:
    p = argparse.ArgumentParser(prog='airport_build.py --')
    p.add_argument('block', help='plan of one block')
    p.add_argument('out', help='the model without .glb')
    p.add_argument('--no-webp', action='store_true', help='the pictures as they are')
    p.add_argument('--no-export', action='store_true')
    p.add_argument('--shot', nargs='+', default=[], help='x,y,z of the camera, x,y,z of its target, lens, name; ...')
    a = p.parse_args(runner.arguments())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    q = read_json(a.block)
    build(q, airport_materials.extend(materials.build(), q.get('code', 'airport')))
    if not a.no_export:
        export(a.out + '.glb', not a.no_webp)
    if a.shot:
        photos(a.out, a.shot)


if __name__ == '__main__':
    runner.run(main)
