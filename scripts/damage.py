"""Damaged and collapsed versions of the buildings of a block.

A client that simulates an explosion leaves a building out and shows one of these instead (scripts/district.py, "states").
They are made from the finished models of the block, without Blender: the same walls, windows and roofs, broken open.

  damaged     a hole from the roof down to a middle floor on the side of the street, a smaller one lower down: broken edges with the
              thickness of the wall, the floors and rooms behind, blown-out windows, soot, and rubble on the pavement
  collapsed   the remains of the outer walls, and between them a heap of masonry, slabs, beams and roof

usage: python scripts/damage.py <block.glb> <block plan .json> <site plan .json> <states.glb>
The output has a node B_<ref>_<state> (extras: state) for each building, with a child for each level of detail, like the nodes
of the block. The same building always breaks in the same way.
"""

import hashlib, json, math, os, sys, time, zlib

import numpy as np
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import share_textures

STATES = ('damaged', 'collapsed')
WALL = 0.34  # thickness of a broken wall, metres
EDGE = {0: 0.26, 1: 0.55, 2: 1.1}  # longest triangle edge where a surface breaks, by level of detail
# material: picture (textures/<name>_diff.jpg), metres per picture, tint, roughness
OWN = {
    'Damage_Brick': ('mixed_brick_wall', 2.0, (0.80, 0.74, 0.70), 0.95),
    'Damage_Concrete': ('brushed_concrete', 2.5, (0.90, 0.87, 0.82), 0.95),
    'Damage_Rubble_Concrete': ('gravel_floor_02', 2.2, (0.62, 0.56, 0.49), 1.0),
    'Damage_Wood': ('medieval_wood', 1.6, (0.62, 0.52, 0.44), 0.9),
    'Damage_Room_Plaster_A': ('grey_plaster_02', 3.0, (1.0, 0.95, 0.84), 0.9),
    'Damage_Room_Plaster_B': ('grey_plaster_02', 3.0, (0.78, 0.88, 0.92), 0.9),
    'Damage_Room_Plaster_C': ('grey_plaster_02', 3.0, (0.96, 0.80, 0.70), 0.9),
    'Damage_Roof_Tiles': ('clay_roof_tiles_02', 2.0, (0.48, 0.50, 0.50), 0.95),
}
ROOMS = ('Damage_Room_Plaster_A', 'Damage_Room_Plaster_B', 'Damage_Room_Plaster_C')
STEEL, SOOT = 'Damage_Steel_Bar', 'Damage_Soot_Stain'


# ---------------------------------------------------------------------------------------------------- noise
def _hash(i, seed):
    h = (i[..., 0] * 73856093) ^ (i[..., 1] * 19349663) ^ (i[..., 2] * 83492791) ^ (seed * 2654435761 & 0x7FFFFFFF)
    h = (h ^ (h >> 13)) * 1274126177 & 0x7FFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(p, size, seed):
    """smooth value noise, 0 to 1"""
    q = np.asarray(p, float) / size
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    out = 0.0
    for c in range(8):
        o = np.array([c & 1, c >> 1 & 1, c >> 2])
        w = np.prod(np.where(o, f, 1 - f), axis=-1)
        out = out + w * _hash(i + o, seed)
    return out


def steps(p, along, seed):
    """a number per masonry block (0 to 1), in courses: broken walls end in steps"""
    row = np.floor(p[..., 2] / 0.30).astype(np.int64)
    u = np.floor((p[..., 0] * along[0] + p[..., 1] * along[1]) / 0.52 + 0.5 * (row & 1)).astype(np.int64)
    v = np.floor((p[..., 1] * along[0] - p[..., 0] * along[1]) / 0.52).astype(np.int64)
    return _hash(np.stack([u, v, row], -1), seed)


# ---------------------------------------------------------------------------------------------------- triangles
class Soup:
    """triangles with a normal and texture coordinates per corner, and a material (a name) per piece; x east, y north, z up"""

    def __init__(self):
        self.parts = []

    def add(self, mat, p, n=None, uv=None, scale=2.0):
        p = np.asarray(p, float).reshape(-1, 3, 3)
        if not len(p):
            return
        g = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
        l = np.linalg.norm(g, axis=1)
        ok = l > 1e-8
        p, g = p[ok], g[ok] / l[ok, None]
        n = np.repeat(g[:, None], 3, 1) if n is None else np.asarray(n, float).reshape(-1, 3, 3)[ok]
        uv = box_uv(p, g, scale) if uv is None else np.asarray(uv, float).reshape(-1, 3, 2)[ok]
        self.parts.append((mat, p, n, uv))

    def quads(self, mat, q, scale=2.0):
        q = np.asarray(q, float).reshape(-1, 4, 3)
        self.add(mat, np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]), scale=scale)

    def by_material(self):
        out = {}
        for m, p, n, uv in self.parts:
            out.setdefault(m, []).append((p, n, uv))
        return {m: tuple(np.concatenate([r[k] for r in v]) for k in range(3)) for m, v in out.items()}

    def __len__(self):
        return sum(len(r[1]) for r in self.parts)


def box_uv(p, g, scale):
    a = np.abs(g)
    k = np.argmax(a, axis=1)
    u = np.where((k == 0)[:, None], p[..., 1], p[..., 0])
    v = np.where((k == 2)[:, None], p[..., 1], p[..., 2])
    return np.stack([u, -v], -1) / scale


def refine(P, N, U, M, near, edge, limit=600000):
    """splits the triangles until no edge near the break is longer than `edge`. An edge is judged by its two ends only, so the
    triangles on both of its sides are split at the same place and no gap opens"""
    done = []
    for _ in range(40):
        a, b = P, P[:, [1, 2, 0]]
        L = np.linalg.norm(b - a, axis=2)
        long = edge < L
        if long.any():
            i, k = np.nonzero(long)
            long[i, k] = near((a[i, k] + b[i, k]) / 2, L[i, k] / 2)
        todo = long.any(axis=1)
        done.append((P[~todo], N[~todo], U[~todo], M[~todo]))
        if not todo.any():
            break
        P, N, U, M, L, long = P[todo], N[todo], U[todo], M[todo], L[todo], long[todo]
        if sum(len(d[0]) for d in done) + 2 * len(P) > limit:
            done.append((P, N, U, M))
            break
        k = np.argmax(np.where(long, L, 0), axis=1)
        r = np.arange(len(P))
        i, j, l = k, (k + 1) % 3, (k + 2) % 3

        def halves(X, unit=False):
            m = (X[r, i] + X[r, j]) / 2
            if unit:
                m = m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
            return np.concatenate([np.stack([X[r, i], m, X[r, l]], 1), np.stack([m, X[r, j], X[r, l]], 1)])

        P, N, U, M = halves(P), halves(N, True), halves(U), np.concatenate([M, M])
    return tuple(np.concatenate([d[c] for d in done]) for c in range(4))


def edges_of(P):
    a, b = P.reshape(-1, 3), P[:, [1, 2, 0]].reshape(-1, 3)
    ka, kb = np.round(a * 2000).astype(np.int64), np.round(b * 2000).astype(np.int64)
    w = np.array([1, 1 << 21, 1 << 42], dtype=np.int64)
    ha, hb = (ka * w).sum(1), (kb * w).sum(1)
    return a, b, np.stack([np.minimum(ha, hb), np.maximum(ha, hb)], 1)


def torn(kept, gone):
    """the edges of the kept triangles along which the others were taken away: (index of the triangle, start, end)"""
    if not len(kept) or not len(gone):
        return np.zeros(0, int), np.zeros((0, 3)), np.zeros((0, 3))
    a, b, k = edges_of(kept)
    _, _, g = edges_of(gone)

    def pack(x):
        return x.view([('', x.dtype)] * 2).ravel()

    hit = np.isin(pack(np.ascontiguousarray(k)), pack(np.ascontiguousarray(g)))
    i = np.nonzero(hit)[0]
    return i // 3, a[i], b[i]


# ---------------------------------------------------------------------------------------------------- the model of the block
class Model:
    def __init__(self, path):
        self.g, self.blob = share_textures.read_glb(path)
        self.cache = {}
        self.names = [m['name'] for m in self.g['materials']]

    def accessor(self, i):
        """one array of the GLB"""
        a = self.g['accessors'][i]
        v = self.g['bufferViews'][a['bufferView']]
        kind = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a['componentType']]
        n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        start = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        size = np.dtype(kind).itemsize * n
        stride = v.get('byteStride', size)
        if stride == size:
            return np.frombuffer(self.blob, kind, a['count'] * n, start).reshape(a['count'], n)
        rows = np.lib.stride_tricks.as_strided(
            np.frombuffer(self.blob, np.uint8, (a['count'] - 1) * stride + size, start), (a['count'], size), (stride, 1)
        )
        return np.ascontiguousarray(rows).view(kind).reshape(a['count'], n)

    def mesh(self, i):
        """[(material, points, normals, uv)] as triangles, in the frame of the file"""
        if i not in self.cache:
            out = []
            for p in self.g['meshes'][i]['primitives']:
                at = p['attributes']
                P = self.accessor(at['POSITION']).astype(float)
                idx = self.accessor(p['indices']).ravel().astype(np.int64) if 'indices' in p else np.arange(len(P))
                idx = idx[: len(idx) // 3 * 3].reshape(-1, 3)
                uv = self.accessor(at['TEXCOORD_0']).astype(float) if 'TEXCOORD_0' in at else np.zeros((len(P), 2))
                out.append((p.get('material', 0), P[idx], self.accessor(at['NORMAL']).astype(float)[idx], uv[idx]))
            self.cache[i] = out
        return self.cache[i]

    def box(self, i):
        q = np.concatenate([p[1].reshape(-1, 3) for p in self.mesh(i)] or [np.zeros((1, 3))])
        return q.min(0), q.max(0)


def matrix(n):
    """the 4 x 4 matrix of a node"""
    if 'matrix' in n:
        return np.array(n['matrix'], float).reshape(4, 4).T
    m = np.eye(4)
    x, y, z, w = n.get('rotation', (0, 0, 0, 1))
    m[:3, :3] = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    ) * np.array(n.get('scale', (1, 1, 1)), float)
    m[:3, 3] = n.get('translation', (0, 0, 0))
    return m


UP = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # glTF (y up) -> x east, y north, z up


def buildings(model):
    """{ref: {level: (triangles of the walls and roofs, [(mesh, matrix)] of the pieces)}}"""
    nodes, out = model.g['nodes'], {}

    def walk(i, up, ref, lod):
        n = nodes[i]
        m = up @ matrix(n)
        lod = (n.get('extras') or {}).get('lod', lod)
        if 'mesh' in n:
            shell, pieces = out[ref].setdefault(lod, ([], []))
            (pieces if '_kits_' in walk.path else shell).append((n['mesh'], m))
        for c in n.get('children', ()):
            keep = walk.path
            walk.path = keep + '/' + nodes[c].get('name', '')
            walk(c, m, ref, lod)
            walk.path = keep

    for i in model.g['scenes'][model.g.get('scene', 0)]['nodes']:
        name = nodes[i].get('name', '')
        if name.startswith('B_'):
            out[name[2:]] = {}
            walk.path = name
            walk(i, np.eye(4), name[2:], 0)
    return out


def shell_of(model, rows):
    """all triangles of these meshes in one place: points, normals, texture coordinates, materials"""
    P, N, U, M = [], [], [], []
    for mesh, m in rows:
        R = np.linalg.inv(m[:3, :3]).T
        for mat, p, n, uv in model.mesh(mesh):
            P.append((p @ m[:3, :3].T + m[:3, 3]) @ UP.T)
            q = n @ R.T @ UP.T
            N.append(q / np.maximum(np.linalg.norm(q, axis=2, keepdims=True), 1e-9))
            U.append(uv)
            M.append(np.full(len(p), mat))
    if not P:
        return np.zeros((0, 3, 3)), np.zeros((0, 3, 3)), np.zeros((0, 3, 2)), np.zeros(0, int)
    return np.concatenate(P), np.concatenate(N), np.concatenate(U), np.concatenate(M)


# ---------------------------------------------------------------------------------------------------- pieces of rubble
_CORNERS = np.array([(x, y, z) for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)])
_SIDES = np.array([(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)])


def turned(rng, n, flat=0.0):
    """n rotations; flat 1: lying level, only turned about the vertical"""
    ax = rng.normal(size=(n, 3))
    ax /= np.linalg.norm(ax, axis=1, keepdims=True)
    t = rng.uniform(0, math.pi, n) * (1 - flat)
    K = np.zeros((n, 3, 3))
    K[:, 0, 1], K[:, 0, 2], K[:, 1, 0], K[:, 1, 2], K[:, 2, 0], K[:, 2, 1] = (
        -ax[:, 2],
        ax[:, 1],
        ax[:, 2],
        -ax[:, 0],
        -ax[:, 1],
        ax[:, 0],
    )
    R = np.eye(3) + np.sin(t)[:, None, None] * K + (1 - np.cos(t))[:, None, None] * (K @ K)
    y = rng.uniform(0, 2 * math.pi, n)
    Z = np.zeros((n, 3, 3))
    Z[:, 0, 0] = Z[:, 1, 1] = np.cos(y)
    Z[:, 0, 1] = -np.sin(y)
    Z[:, 1, 0] = np.sin(y)
    Z[:, 2, 2] = 1
    return Z @ R


def chunks(soup, mat, rng, at, size, flat=0.0, rough=0.16, scale=1.0):
    """irregular blocks around the points `at`, of `size` (n, 3)"""
    n = len(at)
    if n:
        c = _CORNERS[None] * (1 + 0 * size[:, :1, None]) + rng.uniform(-rough, rough, (n, 8, 3))
        c = np.einsum('nij,nkj->nki', turned(rng, n, flat), c * size[:, None]) + at[:, None]
        q = c[:, _SIDES]
        up = (
            np.cross(q[:, :, 1] - q[:, :, 0], q[:, :, 3] - q[:, :, 0])[..., 2]
            / np.maximum(size.max(1), 0.01)[:, None] ** 2
        )
        soup.quads(mat, q[~((up < -0.12) & (size.max(1) < 0.8)[:, None])], scale)  # nobody sees what small ones lie on


def beam(soup, mat, a, b, w, h=None, scale=1.0):
    """a bar from a to b"""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    l = np.linalg.norm(d)
    if l < 1e-3:
        return
    d /= l
    s = np.cross(d, (0, 0, 1) if abs(d[2]) < 0.95 else (1, 0, 0))
    s /= np.linalg.norm(s)
    t = np.cross(s, d)
    c = [a + s * x * w / 2 + t * y * (h or w) / 2 + d * z * l for z in (0, 1) for y in (-1, 1) for x in (-1, 1)]
    soup.quads(mat, np.array(c)[_SIDES], scale)


def grid(poly, step):
    """triangles that cover a polygon, on a grid cut at its outline: (n, 3, 2)"""
    import shapely

    x0, y0, x1, y1 = poly.bounds
    out = []
    xs = np.arange(math.floor(x0 / step) * step, x1 + step, step)
    ys = np.arange(math.floor(y0 / step) * step, y1 + step, step)
    X, Y = np.meshgrid(xs[:-1], ys[:-1])
    X, Y = X.ravel(), Y.ravel()
    cells = shapely.box(X, Y, X + step, Y + step)
    shapely.prepare(poly)
    inside = shapely.contains(poly, cells)
    cut = shapely.intersects(poly, cells) & ~inside
    q = np.stack(
        [
            np.stack([X, Y], 1),
            np.stack([X + step, Y], 1),
            np.stack([X + step, Y + step], 1),
            np.stack([X, Y + step], 1),
        ],
        1,
    )[inside]
    out += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    rest = (
        shapely.get_parts(
            shapely.constrained_delaunay_triangles(shapely.get_parts(shapely.intersection(poly, cells[cut])))
        )
        if cut.any()
        else []
    )
    rest = [t for t in rest if t.geom_type == 'Polygon' and t.area > 1e-5]
    if rest:
        out.append(
            np.array(
                [
                    shapely.get_coordinates(t.exterior if shapely.is_ccw(t.exterior) else t.exterior.reverse())[:3]
                    for t in rest
                ]
            )
        )
    return np.concatenate(out)


# ---------------------------------------------------------------------------------------------------- one building
class Site:
    def __init__(self, plan, site):
        """heights of the ground and outlines of the houses, from the plans of the block"""
        self.t = site['terrain']
        self.h = np.array(self.t['h'], float)
        self.bases = {int(k): v for k, v in site['bases'].items()}
        self.shapes, self.of = [], []
        for p in plan['parts']:
            g = Polygon(p['poly']).buffer(0)
            if g.area > 1:
                self.shapes.append(g)
                self.of.append(p['bid'])
        for c in site.get('context', ()):
            pts = c.get('poly') if isinstance(c, dict) else None
            if pts and len(pts) > 2:
                self.shapes.append(Polygon(pts).buffer(0))
                self.of.append(None)
        self.tree = STRtree(self.shapes)

    def ground(self, xy):
        t = self.t
        q = (np.asarray(xy, float) - (t['x0'], t['y0'])) / t['step']
        i = np.clip(np.floor(q).astype(int), 0, (t['nx'] - 2, t['ny'] - 2))
        f = np.clip(q - i, 0, 1)

        def h(a, b):
            return self.h[i[..., 1] + b, i[..., 0] + a]

        return (h(0, 0) * (1 - f[..., 0]) + h(1, 0) * f[..., 0]) * (1 - f[..., 1]) + (
            h(0, 1) * (1 - f[..., 0]) + h(1, 1) * f[..., 0]
        ) * f[..., 1]

    def others(self, bid, around):
        """what other buildings stand on, near a shape"""
        return unary_union([self.shapes[i] for i in self.tree.query(around) if self.of[i] != bid])


class House:
    def __init__(self, plan, site, st):
        self.bid, self.st = st['bid'], st
        self.parts = [p for p in plan['parts'] if p['bid'] == st['bid']]
        self.shapes = [Polygon(p['poly']).buffer(0) for p in self.parts]
        self.area = unary_union([g.buffer(0.02) for g in self.shapes])
        self.base = site.bases.get(st['bid'], 0.0)
        self.top = self.base + max(p['height'] for p in self.parts)
        self.seed = zlib.crc32(str(st['ref']).encode()) & 0xFFFF
        self.others = site.others(st['bid'], self.area.buffer(12))
        self.fronts = self._fronts()
        self.concrete = st.get('year', 1900) >= 1955

    def floors(self, part):
        """heights of the storeys of a part above the base, from the ground floor up"""
        gh, H = self.st.get('ground_h', 3.8), self.st.get('upper_h', 3.1)
        z, out = 0.0, []
        while z < part['height'] - 1.6:
            out.append(z)
            z += gh if not out[1:] else H
        return out

    def _fronts(self):
        """free sides of the outline: (length, start, end, outwards, height), the longest first"""
        out = []
        for p, g in zip(self.parts, self.shapes):
            for q in getattr(g, 'geoms', [g]):
                r = np.array(q.exterior.coords)
                if not q.exterior.is_ccw:
                    r = r[::-1]
                for a, b in zip(r, r[1:]):
                    l = math.dist(a, b)
                    if l < 2.5:
                        continue
                    d = (b - a) / l
                    n = np.array([d[1], -d[0]])
                    m = LineString([a + d * 0.6 + n * 1.2, b - d * 0.6 + n * 1.2])
                    if self.others.intersects(m) or self.area.buffer(-0.3).intersects(m):
                        continue
                    out.append((l, a, b, n, p['height']))
        if not out:  # closed in on all sides: the longest side, whatever is there
            r = np.array(max(getattr(self.area, 'geoms', [self.area]), key=lambda g: g.area).exterior.coords)[::-1]
            r = r if Polygon(r).exterior.is_ccw else r[::-1]
            a, b = max(zip(r, r[1:]), key=lambda e: math.dist(*e))
            d = (b - a) / math.dist(a, b)
            out = [(math.dist(a, b), a, b, np.array([d[1], -d[0]]), max(p['height'] for p in self.parts))]
        return sorted(out, key=lambda f: -f[0] * f[4])

    def face_street(self, at):
        """puts the sides with most windows, balconies and shop signs first: `at` is where these pieces are (n, 3)"""

        def worth(f):
            l, a, b, n, h = f
            d = (b - a) / l
            q = at[:, :2] - a
            u, v = q @ d, q @ n
            here = np.sum((u > 0) & (u < l) & (v > -0.7) & (v < 1.6))
            return l * h * (0.08 + min(1.0, here / (l * h / 7)))

        self.fronts.sort(key=lambda f: -worth(f))


class Damaged:
    """distance to the hole, in parts of its size: below 0 is gone"""

    def __init__(self, house):
        """chooses where the house was hit: on its largest front with windows and other pieces"""
        rng = np.random.default_rng(house.seed)
        self.house = house
        l, a, b, n, h = house.fronts[0]
        self.n, self.d = n, (b - a) / l
        s = rng.uniform(0.34, 0.66) if l > 9 else 0.5
        w = min(max(l * 0.32, 2.4), 6.5)
        v = min(max(h * 0.34, 2.6), 7.5)
        c = a + (b - a) * s
        self.holes = [(np.array([*(c - n * 0.6), house.base + h - v * 0.35]), (w, w * 1.05, v))]
        if h > 8:
            s2 = s + (0.27 if s < 0.5 else -0.27) if l > 9 else s
            c = a + (b - a) * s2
            w2 = min(max(l * 0.13, 1.5), 2.6)
            self.holes.append((np.array([*(c - n * 0.2), house.base + h * 0.36]), (w2, 1.7, w2 * 0.9)))
        self.size = min(min(r) for _, r in self.holes)
        self.seed = house.seed

    def raw(self, p):
        out = np.full(p.shape[:-1], 1e9)
        for c, r in self.holes:
            q = p - c
            u, v = (
                (q[..., 0] * self.d[0] + q[..., 1] * self.d[1]) / r[0],
                (q[..., 0] * self.n[0] + q[..., 1] * self.n[1]) / r[1],
            )
            up = q[..., 2] / r[2]
            up = np.where(up > 0, up * 0.35, up)  # what hung above the hole has come down too
            out = np.minimum(out, (np.abs(u) ** 2.4 + np.abs(v) ** 2.4 + np.abs(up) ** 2.4) ** (1 / 2.4) - 1)
        return out

    def __call__(self, p):
        return self.raw(p) + (noise(p, 1.9, self.seed) - 0.5) * 0.46 + (steps(p, self.d, self.seed + 5) - 0.5) * 0.17

    def near(self, mid, half):
        return np.abs(self.raw(mid)) < 0.36 + half / self.size


class Collapsed:
    """height above the remains of the walls, in metres: below 0 stands"""

    size = 1.0

    def __init__(self, house):
        rng = np.random.default_rng(house.seed + 1)
        self.house, self.seed = house, house.seed + 1
        l, a, b, n, _h = house.fronts[0]
        self.d, self.n = (b - a) / l, n
        _x0, _y0, _x1, _y1 = house.area.bounds
        rings = [np.array(q.exterior.simplify(1.0).coords)[:-1] for q in getattr(house.area, 'geoms', [house.area])]
        self.tall = [(c, rng.uniform(0.32, 0.72)) for c in np.concatenate(rings) if rng.random() < 0.55][
            :7
        ]  # corners stand longest
        self.h = house.top - house.base
        self.low = max(1.0, min(0.17 * self.h, 3.4))

    def left(self, p):
        """height of the walls that still stand"""
        q = np.concatenate([p[..., :2], np.zeros_like(p[..., :1])], -1)
        z = self.low * (0.1 + 2.1 * noise(q, 4.2, self.seed) ** 1.4) + (noise(q, 1.0, self.seed + 2) - 0.5) * 1.1
        for c, f in self.tall:
            d = np.hypot(p[..., 0] - c[0], p[..., 1] - c[1])
            z = np.maximum(z, self.h * f * np.clip(1.15 - d / 5.5, 0, 1) + (noise(q, 0.9, self.seed + 3) - 0.5) * 1.3)
        return z

    def __call__(self, p):
        return -(p[..., 2] - self.house.base - self.left(p) + (steps(p, self.d, self.seed) - 0.5) * 0.45)

    def near(self, mid, half):
        return np.abs(mid[..., 2] - self.house.base - self.left(mid)) < 1.0 + half


def loose(P, keep, field):
    """scraps that hang in the air: small pieces of the kept triangles that nothing holds"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    k = np.nonzero(keep)[0]
    if not len(k):
        return k
    q = P[k].reshape(-1, 3)
    _, v = np.unique(np.round(q * 50).astype(np.int64), axis=0, return_inverse=True)
    v = v.reshape(-1, 3)
    n = int(v.max()) + 1
    a, b = v[:, [0, 1]].ravel(), v[:, [1, 2]].ravel()
    of = connected_components(coo_matrix((np.ones(len(a), bool), (a, b)), (n, n)), directed=False)[1][v[:, 0]]
    area = np.linalg.norm(np.cross(P[k][:, 1] - P[k][:, 0], P[k][:, 2] - P[k][:, 0]), axis=1) / 2
    size = np.bincount(of, area)
    close = np.ones(len(size))
    np.minimum.at(close, of, field.near(P[k].mean(1), 0).astype(float))
    return k[(size[of] < 7) & (close[of] > 0)]


def broken(soup, model, shell, field, level, inner):
    """the walls and roofs without what the field takes away; the broken edges get a thickness and a back"""
    P, N, U, M = shell
    if not len(P):
        return
    P, N, U, M = refine(P, N, U, M, field.near, EDGE.get(level, 0.9))
    keep = field(P.mean(1)) > 0
    keep[loose(P, keep, field)] = False
    for m in np.unique(M[keep]):
        k = keep & (m == M)
        soup.add(int(m), P[k], N[k], U[k])
    if level > 1:
        return
    K, G = P[keep], P[~keep]
    normal = np.cross(K[:, 1] - K[:, 0], K[:, 2] - K[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-12)
    import shapely

    c = K.mean(1)
    behind = c - normal * WALL
    outer = np.where(
        np.abs(normal[:, 2]) > 0.35, normal[:, 2] > 0, shapely.contains_xy(field.house.area, behind[:, 0], behind[:, 1])
    )  # it faces out: the wall lies behind it
    i, a, b = torn(K, G)
    if len(i):
        big = (np.linalg.norm(b - a, axis=1) > 0.02) & outer[i]
        i, a, b = i[big], a[big], b[big]
        t = np.where(np.abs(normal[i][:, 2:]) > 0.35, 0.16, WALL) * (0.75 + 0.5 * noise((a + b) / 2, 0.4, 7)[:, None])
        back = normal[i] * t
        flat = np.abs(normal[i][:, 2]) > 0.35
        q = np.stack([b, a, a - back, b - back], 1)
        soup.quads('Damage_Brick', q[~flat], 1.6)
        soup.quads('Damage_Wood', q[flat], 1.2)
    # the inside of the walls and roofs, where the hole lets one look at it
    see = (field(c) < inner) & outer
    if see.any():
        flat = np.abs(normal[see][:, 2]) > 0.35
        Q = K[see] - N[keep][see] * np.where(flat, 0.16, WALL)[:, None, None]
        soup.add('Damage_Wood', Q[flat][:, ::-1], scale=1.6)
        soup.add('Damage_Room_Plaster_A', Q[~flat][:, ::-1], scale=3.0)


def rooms(soup, house, field, level):
    """floors and inner walls behind the hole"""
    step = {0: 0.45, 1: 0.8}[level]
    for k, (part, g) in enumerate(zip(house.parts, house.shapes)):
        g = g.buffer(-WALL)
        if g.is_empty or g.area < 6:
            continue
        zs = house.floors(part)
        T = grid(g, step)

        def sheet(z, mat, up, bias=0.0):
            p = np.concatenate([T, np.full(T.shape[:2] + (1,), z)], -1)
            on = field(p.mean(1)) > bias
            soup.add(mat, p[on] if up else p[on][:, ::-1], scale=2.4)
            return p[on], p[~on]

        for j, z in enumerate(zs[1:] + [part['height'] - 0.35], 1):
            z += house.base
            K, G = sheet(z, 'Damage_Concrete' if house.concrete else 'Damage_Wood', True, -0.13)
            sheet(z - 0.26, 'Damage_Room_Plaster_A', False, -0.13)
            i, a, b = torn(K, G)
            if len(i):
                d = np.array([0, 0, -0.26])
                soup.quads(
                    'Damage_Concrete' if house.concrete else 'Damage_Brick', np.stack([b, a, a + d, b + d], 1), 1.6
                )
                rng = np.random.default_rng(house.seed + j)
                out = (b - a) / np.maximum(np.linalg.norm(b - a, axis=1, keepdims=True), 1e-9)
                out = np.stack([out[:, 1], -out[:, 0], out[:, 2]], 1)
                for r in np.nonzero(rng.random(len(i)) < (0.5 if house.concrete else 0.22))[
                    0
                ]:  # bars, or the ends of the wooden beams
                    m = (a[r] + b[r]) / 2 + (0, 0, -0.13)
                    l = rng.uniform(0.25, 0.8)
                    if house.concrete:
                        beam(
                            soup,
                            STEEL,
                            m,
                            m
                            + out[r] * l
                            + (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), -rng.uniform(0, 0.35) * l),
                            0.018,
                        )
                    else:
                        beam(soup, 'Damage_Wood', m, m + out[r] * l + (0, 0, -rng.uniform(0, 0.25) * l), 0.14, 0.20)
        # walls: a ring some metres behind the facades, and others across it
        deep = min(4.6, math.sqrt(g.area) * 0.36)
        core = g.buffer(-deep, join_style='mitre')
        lines = [
            r for q in getattr(core, 'geoms', [core]) if not q.is_empty for r in _runs(np.array(q.exterior.coords))
        ]
        rng = np.random.default_rng(house.seed + 91 + k)
        for q in getattr(g, 'geoms', [g]):
            for a, b in _runs(np.array(q.exterior.simplify(0.4).coords)):
                l = math.dist(a, b)
                d = (b - a) / max(l, 1e-6)
                n = np.array([-d[1], d[0]]) * (1 if q.exterior.is_ccw else -1)
                for s in np.arange(rng.uniform(1.6, 3.2), l - 1.0, rng.uniform(3.4, 4.4)):
                    w = LineString([a + d * s, a + d * s + n * (deep + 0.05)]).intersection(g)
                    if w.geom_type == 'LineString' and w.length > 1.2:
                        lines.append(tuple(np.array(w.coords)[[0, -1]]))
        for a, b in lines:
            l = math.dist(a, b)
            d = (b - a) / max(l, 1e-6)
            n = np.array([-d[1], d[0]])
            if l < 0.5:
                continue
            for j, z in enumerate(zs):
                hi = (zs + [part['height'] - 0.35])[j + 1] - 0.26
                us, vs = (
                    np.linspace(0, l, max(2, int(l / step) + 2)),
                    np.linspace(z, hi, max(2, int((hi - z) / step) + 2)),
                )
                A, B = np.meshgrid(us, vs, indexing='ij')
                q = np.stack(
                    [A[:-1, :-1], B[:-1, :-1], A[1:, :-1], B[1:, :-1], A[1:, 1:], B[1:, 1:], A[:-1, 1:], B[:-1, 1:]], -1
                ).reshape(-1, 4, 2)
                m = q.mean(1)
                door = l * rng.uniform(0.25, 0.7)

                def p3(e, o):
                    return np.stack(
                        [
                            a[0] + d[0] * e[..., 0] + n[0] * o,
                            a[1] + d[1] * e[..., 0] + n[1] * o,
                            house.base + e[..., 1],
                        ],
                        -1,
                    )

                on = (field(p3(m, 0)) > -0.04) & ~((np.abs(m[:, 0] - door) < 0.45) & (m[:, 1] < z + 2.05) & (l > 2.4))
                paint = ROOMS[int(rng.integers(3))], ROOMS[int(rng.integers(3))]
                soup.quads(paint[0], p3(q[on], 0.05)[:, ::-1], 3.0)
                soup.quads(paint[1], p3(q[on], -0.05), 3.0)


def _runs(r):
    return [(a, b) for a, b in zip(r, r[1:]) if math.dist(a, b) > 0.3]


def heap(soup, house, site, level, height, where, rng, dense):
    """a hill of debris: height(points) over the shape `where`, with blocks, slabs and beams on it"""
    where = where.difference(house.others.buffer(0.12))
    if where.is_empty or where.area < 0.5:
        return
    T = np.concatenate(
        [grid(q, {0: 0.42, 1: 0.8}.get(level, 1.5)) for q in getattr(where, 'geoms', [where]) if q.area > 0.3]
    )

    def z_of(xy):
        q = np.concatenate([xy, np.zeros(xy.shape[:-1] + (1,))], -1)
        h = height(xy)
        return h, site.ground(xy) - 0.04 + h * (0.72 + 0.56 * noise(q, 1.7, house.seed)) + np.minimum(h, 0.5) * (
            (noise(q, 0.5, house.seed + 3) - 0.5) * 0.8 + (noise(q, 0.95, house.seed + 4) - 0.5) * 0.9
        )

    P = np.concatenate([T, z_of(T)[1][..., None]], -1)
    soup.add('Damage_Rubble_Concrete', P, scale=2.2)
    x0, y0, x1, y1 = where.bounds
    n = int((x1 - x0) * (y1 - y0) * dense)
    xy = np.stack([rng.uniform(x0, x1, n), rng.uniform(y0, y1, n)], 1)
    import shapely

    inside = where.buffer(-0.25)
    xy = xy[shapely.contains_xy(inside, xy[:, 0], xy[:, 1])]
    h, z = z_of(xy)
    on = rng.random(len(xy)) < np.clip(h * 1.4 + 0.10, 0, 1)
    xy, z, h = xy[on], z[on], h[on]
    s = 0.14 + 0.74 * rng.random(len(xy)) ** 6.0 * np.clip(0.4 + h, 0.4, 1)
    kind = rng.random(len(xy))
    s = s * np.where(s > {0: 0, 1: 0.3}.get(level, 0.5), 1, 0)
    on = s > 0
    xy, z, h, s, kind = xy[on], z[on], h[on], s[on], kind[on]
    at = np.concatenate([xy, (z + s * 0.12)[:, None]], 1)
    shape = s[:, None] * rng.uniform((0.8, 0.5, 0.35), (1.5, 1.0, 0.75), (len(s), 3))
    wall = house.name_of_wall
    for lo, hi, mat in (
        (0, 0.46, 'Damage_Brick'),
        (0.46, 0.72, 'Damage_Concrete'),
        (0.72, 0.86, wall),
        (0.86, 1, 'Damage_Roof_Tiles'),
    ):
        k = (kind >= lo) & (kind < hi)
        chunks(soup, mat, rng, at[k], shape[k], rough=0.17, scale=1.4)
    if level == 2:
        return
    tall = np.nonzero(h > 0.55)[0]  # larger pieces only where there is a hill to lie on
    for r in rng.permutation(tall)[: int(len(tall) * 0.032) + 2 if len(tall) else 0]:
        lift = np.array([[*xy[r], z[r] + 0.15]])
        if kind[r] < 0.45:  # part of a floor
            chunks(
                soup,
                'Damage_Concrete' if house.concrete else 'Damage_Brick',
                rng,
                lift,
                np.array([[rng.uniform(1.2, 2.6), rng.uniform(0.9, 1.9), 0.24]]),
                flat=0.82,
                rough=0.10,
                scale=1.6,
            )
        elif kind[r] < 0.60:
            chunks(
                soup,
                'Damage_Roof_Tiles',
                rng,
                lift,
                np.array([[rng.uniform(1.0, 2.0), rng.uniform(0.8, 1.5), 0.10]]),
                flat=0.80,
                rough=0.10,
                scale=1.6,
            )
        else:  # a beam, one end up
            t, l = rng.uniform(0, 2 * math.pi), rng.uniform(1.6, 3.6)
            d = np.array([math.cos(t), math.sin(t), rng.uniform(-0.05, 0.5)]) * l / 2
            ends = [Point(lift[0, 0] + e * d[0], lift[0, 1] + e * d[1]) for e in (-1, 1)]
            if all(inside.contains(e) for e in ends):
                beam(soup, 'Damage_Wood', lift[0] - d, lift[0] + d, 0.16, 0.22, 1.2)


def soot(soup, shell, field, house, rng, level):
    """smoke stains on the walls above and around the holes: a picture laid over the wall"""
    P, _N = shell[0], shell[1]
    if not len(P) or not isinstance(field, Damaged):
        return
    g = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    g /= np.maximum(np.linalg.norm(g, axis=1, keepdims=True), 1e-12)
    front = g[:, 0] * field.n[0] + g[:, 1] * field.n[1] > 0.8
    F, G = P[front], g[front]
    for c, r in field.holes:
        for _ in range(3):
            size = r[0] * rng.uniform(1.5, 2.1)
            o = c + np.array([*(field.d * rng.uniform(-0.5, 0.5) * r[0]), rng.uniform(0.0, 0.7) * r[2]])
            u = (F[..., 0] - o[0]) * field.d[0] + (F[..., 1] - o[1]) * field.d[1]
            v = F[..., 2] - o[2]
            hit = (u.min(1) < size) & (u.max(1) > -size) & (v.min(1) < size) & (v.max(1) > -size)
            T, n = F[hit], G[hit]
            if not len(T):
                continue
            X = (T, np.repeat(n[:, None], 3, 1), np.zeros(T.shape[:2] + (2,)), np.zeros(len(T), int))
            T, n, _, _ = refine(*X, lambda m, half: field.near(m, half), (0.42, 0.85)[level])
            on = field(T.mean(1)) > 0
            T, n = T[on], n[on]
            uv = np.stack(
                [
                    0.5 + ((T[..., 0] - o[0]) * field.d[0] + (T[..., 1] - o[1]) * field.d[1]) / (2 * size),
                    0.5 - (T[..., 2] - o[2]) / (2 * size),
                ],
                -1,
            )
            soup.add(SOOT, T + n * 0.012, n, uv)


def make(model, house, site, levels, state):
    """{level: (Soup, [(mesh, matrix)] of the pieces that are still in place)}"""
    out = {}
    names = [model.names[int(m)] for m in shell_of(model, levels[min(levels)][0])[3]]
    plain = [n for n in names if 'laster' in n or 'rick' in n or 'tucco' in n]
    house.name_of_wall = max(set(plain), key=plain.count) if plain else 'Damage_Brick'
    house.name_of_wall = (
        model.names.index(house.name_of_wall) if house.name_of_wall in model.names else house.name_of_wall
    )
    for level in sorted(levels):
        if level > 2:
            continue
        rng = np.random.default_rng(house.seed + 17)
        soup, shell = Soup(), shell_of(model, levels[level][0])
        if state == 'damaged':
            field = Damaged(house)
            broken(soup, model, shell, field, level, 1.3)
            if level < 2:
                rooms(soup, house, field, level)
                soot(soup, shell, field, house, rng, level)
            else:  # far away: something dark behind the hole
                for g, p in zip(house.shapes, house.parts):
                    core(soup, g.buffer(-1.2), house.base, house.base + p['height'] - 3.2)
            _l, a, b, n, h = house.fronts[0]
            c = field.holes[0][0][:2]
            w = field.holes[0][1][0]
            front = LineString([a, b])

            def height(xy):
                u = (xy[..., 0] - c[0]) * field.d[0] + (xy[..., 1] - c[1]) * field.d[1]
                v = (xy[..., 0] - a[0]) * n[0] + (xy[..., 1] - a[1]) * n[1]
                return min(1.5, 0.13 * h) * np.clip(1.25 - np.abs(u) / (w * 1.15), 0, 1) * np.clip(1.1 - v / 2.6, 0, 1)

            pile = front.buffer(2.7, cap_style='flat').intersection(Point(*c).buffer(w * 1.5)).difference(house.area)
            heap(soup, house, site, level, height, pile, rng, 11)
        else:
            field = Collapsed(house)
            broken(soup, model, shell, field, level, 1e9)
            full = max(1.1, min(0.25 * field.h, 5.0))
            wide = min(2.4, 0.16 * field.h)
            import shapely

            def height(xy):
                pts = shapely.points(xy[..., 0], xy[..., 1])
                d = shapely.distance(pts, house.area)
                e = shapely.distance(pts, house.area.boundary)
                swell = 0.45 + 1.1 * noise(
                    np.concatenate([xy, np.zeros(xy.shape[:-1] + (1,))], -1), 6.5, house.seed + 8
                )
                return swell * np.where(
                    d > 0, 0.34 * full * np.clip(1 - d / wide, 0, 1) ** 1.5, full * np.clip(0.34 + e / 6.0, 0, 1)
                )

            heap(soup, house, site, level, height, house.area.buffer(wide), rng, 9)
        pieces = []
        for mesh, m in levels[level][1]:
            lo, hi = model.box(mesh)
            q = (np.append((lo + hi) / 2, 1) @ m.T)[:3] @ UP.T
            if state == 'damaged':
                ok = field(q[None])[0] > 0.42  # (closer to the hole the windows are blown out)
            else:
                top = max((np.append(np.where([i & 1, i >> 1 & 1, i >> 2], hi, lo), 1) @ m.T)[1] for i in range(8))
                ok = field(np.array([[q[0], q[1], top]]))[0] > 0.3
            if ok:
                pieces.append((mesh, m))
        out[level] = soup, pieces
    return out


def core(soup, g, z0, z1):
    """the closed inside, so that nobody looks through the house"""
    for q in getattr(g, 'geoms', [g]):
        if q.is_empty or q.area < 2 or z1 < z0 + 1:
            continue
        r = np.array(q.exterior.coords)
        r = r if q.exterior.is_ccw else r[::-1]
        a, b = r[:-1], r[1:]

        def e(p, z):
            return np.concatenate([p, np.full((len(p), 1), z)], 1)

        soup.quads('Damage_Rubble_Concrete', np.stack([e(a, z0), e(b, z0), e(b, z1), e(a, z1)], 1), 4)
        T = grid(q, 4.0)
        soup.add('Damage_Rubble_Concrete', np.concatenate([T, np.full(T.shape[:2] + (1,), z1)], -1), scale=4)


# ---------------------------------------------------------------------------------------------------- the file
def soot_picture(path):
    from PIL import Image

    n = 512
    y, x = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
    r = np.hypot(x, y * np.where(y < 0, 0.82, 1.15))
    p = np.stack([x * 3, y * 1.6, x * 0], -1)
    f = np.clip(1.15 - r * 1.25, 0, 1) * (0.45 + 0.75 * noise(p, 0.7, 3)) * (0.7 + 0.5 * noise(p, 0.16, 4))
    f = np.clip(f, 0, 0.93) * np.clip((1 - r) * 5, 0, 1)
    rgb = 16 + 16 * noise(p, 0.3, 9)
    Image.fromarray(np.stack([rgb * 1.08, rgb, rgb * 0.94, f * 255], -1).astype(np.uint8), 'RGBA').save(path)


class Writer:
    """a GLB with the materials of the block and those of the damage; the pictures lie in textures/ next to it"""

    def __init__(self, model, path):
        """a new GLB that takes its materials from the model of the block"""
        self.src, self.path, self.blob = model, path, bytearray()
        self.g = {
            'asset': {'version': '2.0', 'generator': 'scripts/damage.py'},
            'scene': 0,
            'scenes': [{'nodes': []}],
            'nodes': [],
            'meshes': [],
            'materials': [],
            'accessors': [],
            'bufferViews': [],
            'images': [],
            'textures': [],
            'samplers': [],
        }
        self.mats, self.meshes, self.pictures = {}, {}, {}

    def data(self, a, kind, target):
        """adds an array -> its accessor"""
        a = np.ascontiguousarray(a)
        self.blob += b'\0' * (-len(self.blob) % 4)
        self.g['bufferViews'].append(
            {'buffer': 0, 'byteOffset': len(self.blob), 'byteLength': a.nbytes, 'target': target}
        )
        self.blob += a.tobytes()
        acc = {
            'bufferView': len(self.g['bufferViews']) - 1,
            'componentType': 5126 if a.dtype == np.float32 else 5125,
            'count': len(a),
            'type': kind,
        }
        if kind == 'VEC3':
            acc['min'], acc['max'] = a.min(0).tolist(), a.max(0).tolist()
        self.g['accessors'].append(acc)
        return len(self.g['accessors']) - 1

    def picture(self, file):
        """adds a picture next to the GLB, named after its content"""
        if file not in self.pictures:
            with open(file, 'rb') as f:
                b = f.read()
            uri = f'textures/{hashlib.blake2b(b, digest_size=12).hexdigest()}{os.path.splitext(file)[1]}'
            to = os.path.join(os.path.dirname(self.path), uri)
            if not os.path.exists(to):
                with open(f'{to}.{os.getpid()}.part', 'wb') as f:
                    f.write(b)
                os.replace(f'{to}.{os.getpid()}.part', to)
            wrap = 33071 if 'soot' in file else 10497
            self.pictures[file] = self.texture({'uri': uri}, {'wrapS': wrap, 'wrapT': wrap})
        return {'index': self.pictures[file]}

    def texture(self, image, sampler):
        self.g['images'].append(image)
        self.g['samplers'].append(sampler)
        self.g['textures'].append({'source': len(self.g['images']) - 1, 'sampler': len(self.g['samplers']) - 1})
        return len(self.g['textures']) - 1

    def material(self, m):
        """the number of a material in the new file, copied when it is not there yet"""
        if m in self.mats:
            return self.mats[m]
        if not isinstance(m, str):  # one of the block's
            out, known = json.loads(json.dumps(self.src.g['materials'][m])), self.pictures

            def walk(x):
                """copies the pictures that the material names"""
                for k, v in x.items():
                    if isinstance(v, dict):
                        if k.endswith('Texture') and 'index' in v:
                            t = self.src.g['textures'][v['index']]
                            key = 'block', v['index']
                            if key not in known:
                                i = t.get(
                                    'source', (t.get('extensions', {}).get('EXT_texture_webp') or {}).get('source')
                                )
                                known[key] = self.texture(
                                    self.src.g['images'][i],
                                    self.src.g['samplers'][t['sampler']] if 'sampler' in t else {},
                                )
                            v['index'] = known[key]
                        elif k != 'extras':
                            walk(v)

            walk(out)
        elif m == STEEL:
            out = {
                'name': m,
                'pbrMetallicRoughness': {
                    'baseColorFactor': [0.22, 0.13, 0.09, 1],
                    'metallicFactor': 0.6,
                    'roughnessFactor': 0.8,
                },
            }
        elif m == SOOT:
            file = os.path.join(ROOT, 'textures', 'generated', 'damage_soot.png')
            if not os.path.exists(file):
                os.makedirs(os.path.dirname(file), exist_ok=True)
                part = f'{file[:-4]}.{os.getpid()}.png'
                soot_picture(part)
                os.replace(part, file)
            out = {
                'name': m,
                'alphaMode': 'BLEND',
                'pbrMetallicRoughness': {
                    'baseColorTexture': self.picture(file),
                    'metallicFactor': 0,
                    'roughnessFactor': 1,
                },
                'extras': {'cast_shadows': False},
            }
        else:
            tex, _, tint, rough = OWN[m]

            def at(k):
                return os.path.join(ROOT, 'textures', f'{tex}_{k}.jpg')

            out = {
                'name': m,
                'pbrMetallicRoughness': {
                    'baseColorTexture': self.picture(at('diff')),
                    'baseColorFactor': [*tint, 1],
                    'metallicFactor': 0,
                    'roughnessFactor': rough,
                },
            }
            if os.path.exists(at('nor')):
                out['normalTexture'] = self.picture(at('nor'))
        self.g['materials'].append(out)
        self.mats[m] = len(self.g['materials']) - 1
        return self.mats[m]

    def primitive(self, mat, p, n, uv):
        """p, n in the frame of the file"""
        v = np.concatenate([p.reshape(-1, 3), n.reshape(-1, 3), uv.reshape(-1, 2)], 1).astype(np.float32)
        v = np.round(v * 4096) / 4096 + 0.0
        u, idx = np.unique(v.view([('', np.float32)] * 8).ravel(), return_inverse=True)
        u = u.view(np.float32).reshape(-1, 8)
        return {
            'attributes': {
                'POSITION': self.data(u[:, :3], 'VEC3', 34962),
                'NORMAL': self.data(u[:, 3:6], 'VEC3', 34962),
                'TEXCOORD_0': self.data(u[:, 6:], 'VEC2', 34962),
            },
            'indices': self.data(idx.astype(np.uint32).ravel(), 'SCALAR', 34963),
            'material': self.material(mat),
        }

    def piece(self, mesh):
        if mesh not in self.meshes:
            self.g['meshes'].append(
                {'primitives': [self.primitive(m, p, n, uv) for m, p, n, uv in self.src.mesh(mesh)]}
            )
            self.meshes[mesh] = len(self.g['meshes']) - 1
        return self.meshes[mesh]

    def node(self, **n):
        self.g['nodes'].append(n)
        return len(self.g['nodes']) - 1

    def building(self, ref, state, levels):
        kids = []
        for lod, (soup, pieces) in levels.items():
            ex = {'lod_group': 'Buildings', 'lod': lod}
            prims = [self.primitive(m, p @ UP, n @ UP, uv) for m, (p, n, uv) in soup.by_material().items()]
            if prims:
                self.g['meshes'].append({'primitives': prims})
                kids.append(self.node(name=f'B_{ref}_{state}_LOD{lod}', mesh=len(self.g['meshes']) - 1, extras=ex))
            if pieces:
                own = [self.node(mesh=self.piece(i), matrix=m.T.ravel().round(6).tolist()) for i, m in pieces]
                kids.append(self.node(name=f'B_{ref}_{state}_kits_LOD{lod}', children=own, extras=ex))
        self.g['scenes'][0]['nodes'].append(self.node(name=f'B_{ref}_{state}', children=kids, extras={'state': state}))

    def save(self):
        self.g['buffers'] = [{'byteLength': len(self.blob) + -len(self.blob) % 4}]
        g = {k: v for k, v in self.g.items() if v != []}
        share_textures.write_glb(self.path, g, bytes(self.blob))


def run(glb, plan, site, out, only=None, states=STATES):
    """the damaged and collapsed versions of the houses of one block"""
    with open(plan, encoding='utf-8') as f:
        plan = json.load(f)
    with open(site, encoding='utf-8') as f:
        site = Site(plan, json.load(f))
    model = Model(glb)
    there = buildings(model)
    w = Writer(model, out)
    n = 0
    os.makedirs(os.path.join(os.path.dirname(out) or '.', 'textures'), exist_ok=True)
    for st in sorted(plan['buildings'], key=lambda b: b['ref']):
        ref = str(st['ref'])
        if not there.get(ref) or (only and ref not in only):
            continue
        house = House(plan, site, st)
        levels = there[ref]
        first = levels[min(levels)][1]
        if first:
            house.face_street(
                np.array([(np.append(sum(model.box(mesh)) / 2, 1) @ m.T)[:3] @ UP.T for mesh, m in first])
            )
        for state in states:
            w.building(ref, state, make(model, house, site, there[ref], state))
            n += 1
    if n:
        w.save()
    return n


def main():
    if len(sys.argv) not in (5, 6):
        sys.exit(__doc__)
    t0 = time.time()
    model, plan, site, out = sys.argv[1:5]
    only = sys.argv[5].split(',') if len(sys.argv) > 5 else None
    print(run(model, plan, site, out, only=only), 'versions', f'{time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
