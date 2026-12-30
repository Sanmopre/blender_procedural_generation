"""Lays what scripts/wear.py planned on the finished ground: markings, dirt, patches (flat pictures) and the kerb stones.

A flat picture is cut out of the triangles of the ground itself and lifted a few millimetres, so it follows every hollow and never
sinks in, however uneven the ground is; at the border of a block it ends with the ground.

Site_Wear               what is seen from far: paint, wheel tracks, patches and their joints
Ground_<x>_<y>_LOD0/1   the rest, in cells of CELL metres: LOD0 everything, LOD1 without the smallest things and with plain kerb stones
"""

from __future__ import annotations

from typing import Any
from collections.abc import Callable

import collections, math, random
import bpy
import numpy as np

import lod

CELL = 16.0
FAR = ('paint', 'track', 'patch', 'seal')
SMALL = ('gum', 'moss', 'split', 'chip')  # gone after the closest level
KERB = 0.18


class Soup:
    """triangles by material, with shared corners"""

    def __init__(self) -> None:
        self.v, self.n, self.uv, self.f, self.m, self.mats, self.known = [], [], [], [], [], [], {}

    def add(self, mat: bpy.types.Material, corners: list[tuple[float, ...]]) -> None:
        """corners: [(x, y, z, nx, ny, nz, u, v)] of a convex face"""
        if mat not in self.mats:
            self.mats.append(mat)
        k = self.mats.index(mat)
        ids = []
        for c in corners:
            key = (k, *(round(q, 4) for q in c[:3]), round(c[6], 4), round(c[7], 4), *(round(q, 2) for q in c[3:6]))
            i = self.known.get(key)
            if i is None:
                i = self.known[key] = len(self.v)
                self.v.append(c[:3])
                self.n.append(c[3:6])
                self.uv.append(c[6:])
            if i not in ids:
                ids.append(i)
        if len(ids) > 2:
            self.f.append(ids)
            self.m.append(k)

    def mesh(self, name: str) -> bpy.types.Mesh:
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        for m in self.mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index', self.m)
        me.polygons.foreach_set('use_smooth', [True] * len(self.f))
        at = [i for f in self.f for i in f]
        me.uv_layers.new(name='UVMap').data.foreach_set('uv', np.array(self.uv, np.float32)[at].ravel())
        me.update()
        me.normals_split_custom_set([self.n[i] for i in at])
        return me


def ground_triangles(ob: bpy.types.Object, road: set[str], other: set[str]) -> dict:
    """[(points, normals)] of the ground that looks up, in cells of a metre: {(on, i, j): [...]}"""
    me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    me.calc_loop_triangles()
    n = len(me.loop_triangles)

    def get(k, w, t):
        return (lambda a: (me.loop_triangles.foreach_get(k, a), a.reshape(n, w) if w > 1 else a)[1])(np.empty(n * w, t))

    loops, mi, nor = get('loops', 3, np.int32), get('material_index', 1, np.int32), get('normal', 3, np.float32)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get('co', co)
    lv = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get('vertex_index', lv)
    cn = np.empty(len(me.loops) * 3, np.float32)
    me.corner_normals.foreach_get('vector', cn)
    kind = np.array([1 if m and m.name in road else 2 if m and m.name in other else 0 for m in me.materials] or [0])[mi]
    keep = np.flatnonzero((nor[:, 2] > 0.6) & (kind > 0))
    P, N = co.reshape(-1, 3)[lv[loops[keep]]].astype(float), cn.reshape(-1, 3)[loops[keep]].astype(float)
    lo, hi = np.floor(P[..., :2].min(1)).astype(int), np.floor(P[..., :2].max(1)).astype(int)
    cells = collections.defaultdict(list)
    for t, (p, q, k, a, b) in enumerate(zip(P.tolist(), N.tolist(), kind[keep].tolist(), lo.tolist(), hi.tolist())):
        (x0, y0, _), (x1, y1, _), (x2, y2, _) = p
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if d < 1e-7:
            continue
        tri = (t, p, q, d)
        for i in range(a[0], b[0] + 1):
            for j in range(a[1], b[1] + 1):
                cells[k, i, j].append(tri)
    return cells


def cut(poly: list[tuple[float, float]], x0: float, y0: float, x1: float, y1: float) -> list[tuple[float, float]]:
    """the part of a polygon on the left of a line"""
    r, side = [], [(x1 - x0) * (p[1] - y0) - (y1 - y0) * (p[0] - x0) for p in poly]
    for i, p in enumerate(poly):
        a, b, q = side[i - 1], side[i], poly[i - 1]
        if (a >= 0) != (b >= 0):
            t = a / (a - b)
            r.append((q[0] + (p[0] - q[0]) * t, q[1] + (p[1] - q[1]) * t))
        if b >= 0:
            r.append(p)
    return r


def lay(cells: dict, row: dict, emit: Callable) -> None:
    """the picture of a row on the ground: emit(corners) for every piece"""
    q, up = row['q'], row['z'] / 1000
    for T in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
        (x0, y0, u0, v0), (x1, y1, u1, v1), (x2, y2, u2, v2) = T
        d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if d < 0:
            T = (T[0], T[2], T[1])
            (x0, y0, u0, v0), (x1, y1, u1, v1), (x2, y2, u2, v2) = T
            d = -d
        if d < 1e-7:
            continue
        xs, ys, seen = (x0, x1, x2), (y0, y1, y2), set()
        for on in (1,) if row['on'] == 'r' else (2,) if row['on'] == 'w' else (1, 2):
            for i in range(math.floor(min(xs)), math.floor(max(xs)) + 1):
                for j in range(math.floor(min(ys)), math.floor(max(ys)) + 1):
                    for t, p, n, g in cells.get((on, i, j), ()):
                        if t in seen:
                            continue
                        seen.add(t)
                        poly = [(a[0], a[1]) for a in p]
                        for a, b in ((0, 1), (1, 2), (2, 0)):
                            poly = cut(poly, xs[a], ys[a], xs[b], ys[b])
                            if len(poly) < 3:
                                break
                        else:
                            out = []
                            for x, y in poly:
                                b1 = ((x - p[0][0]) * (p[2][1] - p[0][1]) - (p[2][0] - p[0][0]) * (y - p[0][1])) / g
                                b2 = ((p[1][0] - p[0][0]) * (y - p[0][1]) - (x - p[0][0]) * (p[1][1] - p[0][1])) / g
                                b0 = 1 - b1 - b2
                                s = ((x - x0) * (y2 - y0) - (x2 - x0) * (y - y0)) / d
                                w = ((x1 - x0) * (y - y0) - (x - x0) * (y1 - y0)) / d
                                out.append(
                                    (
                                        x,
                                        y,
                                        p[0][2] * b0 + p[1][2] * b1 + p[2][2] * b2 + up,
                                        *(n[0][k] * b0 + n[1][k] * b1 + n[2][k] * b2 for k in range(3)),
                                        u0 + (u1 - u0) * s + (u2 - u0) * w,
                                        v0 + (v1 - v0) * s + (v2 - v0) * w,
                                    )
                                )
                            emit(out)


def stone(soup: Soup, mat: bpy.types.Material, r: dict, near: bool) -> None:
    """one kerb stone: rounded towards the road, a little out of line with its neighbours, some with chipped edges"""
    rnd = random.Random(r['c'])
    old = r['c'] > 0
    (ax, ay, anx, any_, az), (bx, by, bnx, bny, bz) = r['a'], r['b']
    L = math.hypot(bx - ax, by - ay)

    def tip(s):
        return rnd.gauss(0, s) if old else 0.0

    dz, turn, roll, out = tip(0.0035), tip(0.003), tip(0.004), tip(0.003)
    PROFILE = (
        [(0, -0.10), (0, 0.128), (0.006, 0.147), (0.022, 0.158), (KERB, 0.160), (KERB, 0.08)]
        if near
        else [(0, -0.10), (0, 0.152), (0.012, 0.160), (KERB, 0.160)]
    )
    k = max(2, round(L / 0.13)) if near and old else 1
    gap = 0.005 / max(L, 0.1)
    chip = [0.0] * (k + 1)
    if near and old and rnd.random() < 0.30:
        for _ in range(rnd.choice([1, 1, 2])):
            chip[rnd.choice([0, k, rnd.randrange(k + 1)])] = rnd.uniform(0.010, 0.034)
    rows = []
    for i in range(k + 1):
        t = gap + (1 - 2 * gap) * i / k
        nx, ny = anx + (bnx - anx) * t, any_ + (bny - any_) * t
        x, y, z = ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t
        c = chip[i]
        e = tip(0.0012)
        sec = []
        for j, (o, h) in enumerate(PROFILE):
            if near and j in (1, 2, 3):  # the edge that wheels hit
                h -= c * (1.5, 1.0, 0.35)[j - 1]
                o += c * (0.0, 0.75, 1.0)[j - 1] + (e if j == 2 else 0)
            o += min(out + turn * (2 * t - 1), 0.005) - 0.007  # always in front of the paving's own edge
            sec.append((x + nx * o, y + ny * o, z + h + dz + roll * (o / KERB - 0.5) * 2))
        rows.append(sec)
    u0, v0 = (rnd.random(), rnd.random()) if old else (0, 0)
    run = [0.0]
    for (a, b), (c, d) in zip(PROFILE, PROFILE[1:]):
        run.append(run[-1] + math.hypot(c - a, d - b))

    def face(ps, uv):
        a, b, c = ps[0], ps[1], ps[2]
        p, q = [b[i] - a[i] for i in range(3)], [c[i] - a[i] for i in range(3)]
        n = (p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0])
        l = math.sqrt(sum(v * v for v in n))
        if l > 1e-9:
            soup.add(mat, [(*v, n[0] / l, n[1] / l, n[2] / l, *w) for v, w in zip(ps, uv)])

    for i in range(k):
        for j in range(len(PROFILE) - 1):
            u, w = u0 + L * i / k / 0.9, u0 + L * (i + 1) / k / 0.9
            a, b = v0 + run[j] / 0.9, v0 + run[j + 1] / 0.9
            A, B, C, D = rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]
            if near and chip[i] + chip[i + 1] and 0 < j < 4:  # (chipped faces are not flat)
                face([A, C, B], [(u, a), (w, b), (w, a)])
                face([A, D, C], [(u, a), (u, b), (w, b)])
            else:
                face([A, D, C, B], [(u, a), (u, b), (w, b), (w, a)])
    if near:
        uv = [(u0 + o / 0.9, v0 + h / 0.9) for o, h in PROFILE]
        for s in ([*rows[0]][::-1], [*rows[-1]]):
            w = uv[::-1] if s[0] == rows[0][-1] else uv
            for i in range(1, len(s) - 1):
                face([s[0], s[i], s[i + 1]], [w[0], w[i], w[i + 1]])


def build(
    site: dict,
    ground: bpy.types.Object,
    M: dict,
    road: set[str],
    other: set[str],
    curb: bpy.types.Material,
    coll: bpy.types.Collection,
    log: Any = print,
    closest: int = 0,
) -> list[bpy.types.Object]:
    """road, other: names of the materials of the carriageway and of everything else that lies open"""
    cells = ground_triangles(ground, road, other)
    far, near = Soup(), collections.defaultdict(lambda: (Soup(), Soup()))

    def at(x, y):
        return near[math.floor(x / CELL), math.floor(y / CELL)]

    for r in site.get('wear', []):
        kind = r['m'].split('_')[0]
        m = M['ground_wear'][r['m']]
        if kind in FAR:
            lay(cells, r, lambda c: far.add(m, c))
            continue
        a, b = at(sum(p[0] for p in r['q']) / 4, sum(p[1] for p in r['q']) / 4)
        lay(cells, r, (lambda c: a.add(m, c)) if kind in SMALL else (lambda c: (a.add(m, c), b.add(m, c))))
    for r in site.get('kerbs', []):
        a, b = at(*r['p'])
        stone(a, curb, r, True)
        stone(b, curb, r, False)
    obs, tris = [], [0, 0, 0]

    def put(name, soup, level=None):
        if not soup.f:
            return
        ob = bpy.data.objects.new(name, soup.mesh(name))
        coll.objects.link(ob)
        obs.append(ob)
        tris[2 if level is None else level] += sum(len(f) - 2 for f in soup.f)
        if level is not None:
            lod.tag(ob, 'Street', level)

    put('Site_Wear', far)
    for (i, j), pair in sorted(near.items()):
        for level in range(closest, 2):
            put(f'Ground_{i}_{j}_LOD{level}'.replace('-', 'm'), pair[level], level)
    log(
        f'ground wear: {len(site.get("wear", []))} pictures, {len(site.get("kerbs", []))} kerb stones; tris {tris[2]} always, {tris[0]} near, {tris[1]} up to 140 m'
    )
    return obs
