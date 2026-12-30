"""Makes the parked cars, vans and trucks: assets/vehicles/<name>.npz from free models of real ones, read by blender/vehicle_kits.py.

    python scripts/make_vehicles.py <openx-assets folder> <3dcity models folder> [name ...]

Needs meshoptimizer (pip install meshoptimizer) and scipy. The models themselves are not in the repository (see assets/vehicles/README.md for where they come from and who made them); what is
kept are three levels of detail, thinned out by meshoptimizer, without anything that cannot be seen from outside:

    0  up to 12 000 triangles, seats and dashboard behind clear windows
    1  up to 2 800, dark windows and nothing behind them
    2  up to 450

A file holds, per level i: p_i points (0.1 mm steps would be wasted: 16 bit over the size of the box), n_i their normals (8 bit), f_i
triangles, c_i the first triangle of each material of PARTS; and plates: two corners and the up and side directions of every number
plate. Origin on the ground in the middle, front towards +Y.
"""

import ctypes, json, os, struct, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'blender'))
OUT = os.path.join(ROOT, 'assets', 'vehicles')
PARTS = ['paint', 'glass', 'dark', 'chrome', 'steel', 'rubber', 'white', 'red', 'amber', 'inside', 'light', 'seat']
CARS = {
    'generic_hatchback_2007': 'golf',
    'generic_hatchback_2011': 'hatch',
    'mini_countryman_2017': 'countryman',
    'generic_compact_2007': 'compact',
    'toyota_corolla_2014': 'corolla',
    'tesla_model3_2017': 'model3',
    'generic_sedan_1994': 'sedan94',
    'generic_sedan_1999': 'sedan99',
    'dacia_duster_2010': 'duster',
    'hyundai_tucson_2015': 'tucson',
    'bmw_x4_2014': 'x4',
    'volvo_v60_polestar_2013': 'v60',
    'fiat_ducato_2014': 'ducato',
    'iveco_daily_1982': 'daily82',
    'mazda_titan_1992': 'titan',
    'shacman_x6000_2019': 'shacman',
}
CITY = {'buses/solo-bus-max': 'bus'}
CUT = {'titan_cab': 0.93}  # only what is further forward than this, without wheels
BUDGET = {'titan_cab': (7000, 1800, 320), 'bus': (9000, 3200, 600), 'shacman': (14000, 3600, 700)}
# material names of the sources -> PARTS (None: left out, such as the clear lens in front of a lamp or the letters of a number plate)
MAT = [
    (None, ('lens_clear', 'license_plate_', 'badge', 'body_mirror')),
    ('glass', ('body_glass', 'glass', 'screen', 'lens_smoked')),
    ('paint', ('body', 'paint')),
    ('red', ('lamp_red', 'lens_red', 'reflector_red', 'red', 'logo_red', 'brake_caliper')),
    ('amber', ('lamp_amber', 'lens_amber', 'amber', 'rail')),
    ('white', ('lamp_white', 'lamp', 'white', 'white_plastic', 'band', 'rim_white')),
    ('chrome', ('chrome', 'chrome_satin', 'mirror_glass', 'reflector')),
    ('rubber', ('tire', 'tyre', 'tire_side', 'tire_tread', 'black_rubber')),
    (
        'steel',
        (
            'metal',
            'steel',
            'aluminium',
            'rim',
            'rim_metal',
            'rim_steel',
            'steel_wheel',
            'wheel_rim',
            'brake_disc',
            'metal_dark',
            'roof',
            'light_grey_plastic',
            'grey',
        ),
    ),
    ('light', ('headliner', 'interior_grey')),
    ('seat', ('leather_black', 'seat_fabric', 'interior', 'interior_panel')),
]


def part(name):
    n = name.lower()
    if n in ('body_alt', 'body_alt_2', 'body_plastic'):
        return 'dark'
    for p, names in MAT:
        if any(n == q or (q.endswith('_') and n.startswith(q)) or (q == 'badge' and q in n) for q in names):
            return p
    return 'dark'


def quat(q):
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ]
    )


def load(path):
    """all triangles of a GLB: (points n x 3 x 3, normals, part, inside?, node name), turned to +Y"""
    with open(path, 'rb') as f:
        b = f.read()
    n = struct.unpack('<I', b[12:16])[0]
    g = json.loads(b[20 : 20 + n])
    raw = b[28 + n :]

    def acc(i):
        a = g['accessors'][i]
        v = g['bufferViews'][a['bufferView']]
        t = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}[
            a['componentType']
        ]
        k = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
        o = v.get('byteOffset', 0) + a.get('byteOffset', 0)
        s = v.get('byteStride') or k * np.dtype(t).itemsize
        return np.ndarray((a['count'], k), t, raw, o, (s, np.dtype(t).itemsize)).copy()

    P, N, C, I, W = [], [], [], [], []
    plates = []
    turn = np.array([[0, 0, 1], [1, 0, 0], [0, 1, 0]], float)  # front +X, up +Y -> front +Y, up +Z

    def walk(i, R, t, inside):
        """goes through the nodes of the model with their positions"""
        x = g['nodes'][i]
        name = x.get('name', '')
        r = quat(x.get('rotation', (0, 0, 0, 1))) * np.array(x.get('scale', (1, 1, 1)))
        t = t + R @ np.array(x.get('translation', (0, 0, 0)), float)
        R = R @ r
        inside = inside or 'nterior' in name
        if 'mesh' in x:
            plate = []
            for p in g['meshes'][x['mesh']]['primitives']:
                m = g['materials'][p['material']]['name']
                v = acc(p['attributes']['POSITION']).astype(float) @ R.T + t
                q = acc(p['attributes']['NORMAL']).astype(float) @ np.linalg.inv(R)
                f = acc(p['indices'])[:, 0].reshape(-1, 3)
                v, q = v @ turn.T, q @ turn.T
                q /= np.maximum(np.linalg.norm(q, axis=1), 1e-9)[:, None]
                if np.linalg.det(R) < 0:
                    f = f[:, ::-1]
                if m.startswith(('License_Plate_White', 'License_Plate_Backing')):
                    plate.append((v[f], q[f]))
                k = part(m)
                if k:
                    P.append(v[f])
                    N.append(q[f])
                    C.append(np.full(len(f), PARTS.index(k)))
                    I.append(np.full(len(f), inside))
                    W.append(np.full(len(f), name.startswith(('Wheel', 'wheel-'))))
            if plate:
                plates.append((np.concatenate([a for a, _ in plate]), np.concatenate([b for _, b in plate])))
        for c in x.get('children', ()):
            walk(c, R, t, inside)

    kids = {c for x in g['nodes'] for c in x.get('children', ())}
    for i in range(len(g['nodes'])):
        if i not in kids:
            walk(i, np.eye(3), np.zeros(3), False)
    return np.concatenate(P), np.concatenate(N), np.concatenate(C), np.concatenate(I), np.concatenate(W), plates


def plate(P, N):
    """a number plate: middle, half its width sideways, half its height up (only the front of it)"""
    c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    a = np.linalg.norm(c, axis=1)
    y = np.sign((N[..., 1].mean(1) * a).sum())
    ok = c[:, 1] * y > 0.5 * a
    n = (c[ok]).sum(0)
    n /= np.linalg.norm(n)
    s = np.cross([0, 0, 1], n)
    s /= np.linalg.norm(s)
    u = np.cross(n, s)
    q = P[ok].reshape(-1, 3)
    m = (q.min(0) + q.max(0)) / 2
    S, U, D = (q - m) @ s, (q - m) @ u, (q - m) @ n
    m = m + s * (S.max() + S.min()) / 2 + u * (U.max() + U.min()) / 2 + n * D.max()
    return np.stack([m, s * (S.max() - S.min()) / 2, u * (U.max() - U.min()) / 2])


def welded(P, N, C):
    """one point per place, normal and material"""
    p = np.round(P.reshape(-1, 3), 4)
    n = np.round(N.reshape(-1, 3), 2)
    c = np.repeat(C, 3)
    _, first, inv = np.unique(np.column_stack([p, n, c]), axis=0, return_index=True, return_inverse=True)
    f = inv.reshape(-1, 3)
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    return p[first].astype(np.float32), N.reshape(-1, 3)[first].astype(np.float32), c[first], f.astype(np.uint32)


def thin(p, n, c, f, target, error, weight=0.25):
    """fewer triangles, but nowhere more than error metres off"""
    from meshoptimizer._loader import lib

    if len(f) <= target:
        return f
    att = np.ascontiguousarray(np.hstack([n, np.eye(len(PARTS), dtype=np.float32)[c]]))
    out = np.zeros(f.size, np.uint32)
    p, f = np.ascontiguousarray(p), np.ascontiguousarray(f)
    w = np.array([weight] * 3 + [0.01] * len(PARTS), np.float32)
    z, ptr = ctypes.c_size_t, lambda a: a.ctypes.data_as(ctypes.c_void_p)
    fn = lib.meshopt_simplifyWithAttributes
    fn.restype = z
    fn.argtypes = None
    k = fn(
        ptr(out),
        ptr(f),
        z(f.size),
        ptr(p),
        z(len(p)),
        z(12),
        ptr(att),
        z(att.shape[1] * 4),
        ptr(w),
        z(len(w)),
        None,
        z(target * 3),
        ctypes.c_float(error),
        ctypes.c_uint(4 | 8),
        None,
    )  # 4: error in metres, 8: loose crumbs go
    return out[:k].reshape(-1, 3).copy()


def big(p, f, size):
    """without the loose pieces smaller than size metres"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    _, at = np.unique(np.round(p, 3), axis=0, return_inverse=True)
    at = at.ravel()
    g = at[f]
    m = at.max() + 1
    e = np.vstack([g[:, :2], g[:, 1:]])
    _, lab = connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (m, m)), directed=False)
    k = lab.max() + 1
    lo, hi = np.full((k, 3), 1e9), np.full((k, 3), -1e9)
    np.minimum.at(lo, lab[at], p)
    np.maximum.at(hi, lab[at], p)
    return f[np.linalg.norm(hi - lo, axis=1)[lab[g[:, 0]]] >= size]


def shaded(p, c, f, crease=0.72):
    """points of their own where the shape has an edge, and normals"""
    q = p[f].astype(float)
    g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    a = np.linalg.norm(g, axis=1)
    ok = a > 1e-9
    f, g, a = f[ok], g[ok], a[ok]
    u = g / a[:, None]
    _, at = np.unique(np.round(p, 4), axis=0, return_inverse=True)
    at = at.ravel()[f]
    near = {}
    for i, t in enumerate(at.tolist()):
        for k in t:
            near.setdefault(k, []).append(i)
    N = np.zeros((len(f), 3, 3))
    for i, t in enumerate(at.tolist()):
        for j, k in enumerate(t):
            o = near[k]
            o = [m for m in o if u[m] @ u[i] > crease]
            v = g[o].sum(0)
            N[i, j] = v / max(np.linalg.norm(v), 1e-9)
    return welded(p[f], N, c[f[:, 0]])


def rough(p, c, f, target, error):
    """for the levels far away: every material thinned out by itself with the same error, the smallest one that gives target triangles"""

    def run(e):
        return [thin(p, np.zeros_like(p), c, f[c[f[:, 0]] == k], 0, e, 0) for k in np.unique(c[f[:, 0]])]

    lo, hi = 0, error
    for _ in range(9):
        e = (lo + hi) / 2
        lo, hi = (lo, e) if sum(map(len, run(e))) <= target else (e, hi)
    return shaded(p, c, np.vstack(run(hi)))


def wrapped(P, C, h=0.055):
    """one closed skin around everything, for the level far away: cells of h metres, those the outside reaches are out, and the border
    between the two drawn onto the model. Returns points, their material and triangles"""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from scipy.ndimage import label

    lo = P.reshape(-1, 3).min(0) - 2.5 * h
    dim = np.ceil((P.reshape(-1, 3).max(0) - lo) / h).astype(int) + 3
    G = np.zeros(dim, bool)
    n = np.maximum(np.ceil(np.linalg.norm(P - np.roll(P, 1, 1), axis=2).max(1) / (h * 0.45)).astype(int), 1)
    for k in np.unique(n):  # points on every triangle, close enough to leave no gap
        i, j = (t.ravel() for t in np.meshgrid(np.arange(k + 1), np.arange(k + 1)))
        o = i + j <= k
        w = np.stack([i[o], j[o], k - i[o] - j[o]], 1) / k
        q = np.einsum('wk,fkd->fwd', w, P[n == k]).reshape(-1, 3)
        G[tuple(((q - lo) / h).astype(int).T)] = True
    x, y, z = (lo[a] + (np.arange(dim[a]) + 0.5) * h for a in range(3))
    r = np.abs(P.reshape(-1, 3)).max(0)
    G[np.ix_(np.abs(x) < r[0] - 0.30, np.abs(y) < r[1] - 0.22, (z > 0.30) & (z < 0.30 + 2 * h))] = (
        True  # a floor, or the outside gets in from below
    )
    out, _ = label(~G)
    S = out != out[0, 0, 0]  # everything the outside does not reach
    T = S[:-1, :-1, :-1].astype(int)
    T = sum(
        S[a : dim[0] - 1 + a, b : dim[1] - 1 + b, c : dim[2] - 1 + c].astype(int)
        for a in (0, 1)
        for b in (0, 1)
        for c in (0, 1)
    )
    on = (T > 0) & (T < 8)
    ix = np.full(T.shape, -1)
    ix[on] = np.arange(on.sum())
    V = lo + (np.argwhere(on) + 1) * h
    F = []
    for ax in range(3):  # a square between every two cells that differ
        A = np.moveaxis(S, ax, 0)
        D = A[1:].astype(int) - A[:-1]
        at = np.argwhere(D != 0)
        sg = D[tuple(at.T)]
        J = np.moveaxis(ix, ax, 0)
        ok = (at[:, 1:] > 0).all(1) & (at[:, 1] < J.shape[1]) & (at[:, 2] < J.shape[2])
        at, sg = at[ok], sg[ok]
        i, a, b = at.T
        q = np.stack([J[i, a - 1, b - 1], J[i, a, b - 1], J[i, a, b], J[i, a - 1, b]], 1)
        turn = (sg > 0) ^ (ax == 1)
        q[turn] = q[turn][:, ::-1]
        F.append(q[(q >= 0).all(1)])
    F = np.vstack(F)
    F = np.vstack([F[:, [0, 1, 2]], F[:, [0, 2, 3]]])
    tree = BVHTree.FromPolygons([Vector(p) for p in P.reshape(-1, 3)], np.arange(len(P) * 3).reshape(-1, 3).tolist())
    for _ in range(3):  # smooth away the steps, then onto the model
        s, m = np.zeros_like(V), np.zeros(len(V))
        [(np.add.at(s, F[:, a], V[F[:, b]]), np.add.at(m, F[:, a], 1)) for a, b in ((0, 1), (1, 2), (2, 0))]
        V = V * 0.4 + s / np.maximum(m, 1)[:, None] * 0.6
    near = [tree.find_nearest(Vector(v), 3 * h) for v in V]
    V = np.array([v if q[0] is None else tuple(q[0]) for v, q in zip(V, near)])
    mid = [tree.find_nearest(Vector(v), 4 * h)[2] for v in V[F].mean(1)]
    K = np.array([PARTS.index('dark') if m is None else C[m] for m in mid])
    _, first, inv = np.unique(
        np.column_stack([F.ravel(), np.repeat(K, 3)]), axis=0, return_index=True, return_inverse=True
    )
    return V[F.ravel()[first]].astype(np.float32), np.repeat(K, 3)[first], inv.reshape(-1, 3).astype(np.uint32)


def wheels(P, W):
    """plain eight-sided wheels in the places of the real ones: points, material, triangles"""
    q = P[W].reshape(-1, 3)
    vs, cs, fs = [], [], []
    done = np.zeros(len(q), bool)
    while not done.all():
        s = q[np.argmin(np.where(done, 1e9, q[:, 1]))]
        near = (
            ~done
            & (np.sign(q[:, 0]) == np.sign(s[0]))
            & (q[:, 1] < s[1] + 1.25)
            & (
                abs(q[:, 1] - s[1])
                < 2 * q[(np.sign(q[:, 0]) == np.sign(s[0])) & (q[:, 1] < s[1] + 0.5), 2].max() * 1.02
            )
        )
        w = q[near]
        done |= near
        lo, hi = w.min(0), w.max(0)
        r = (hi[2] - lo[2]) / 2
        if r < 0.2:
            continue
        x0, x1 = (lo[0], hi[0]) if s[0] < 0 else (hi[0], lo[0])
        c = (lo + hi) / 2
        a = (np.arange(8) + 0.5) * np.pi / 4
        for x, k, part in ((x0, r, 'dark'), (x1, r, 'dark'), (x0 + np.sign(x0) * 0.004, r * 0.66, 'steel')):
            o = sum(map(len, vs))
            vs.append(np.stack([np.full(8, x), c[1] + k * np.cos(a), c[2] + k * np.sin(a)], 1))
            cs.append(np.full(8, PARTS.index(part)))
            if x != x1:
                t = np.array([(o, o + i, o + i + 1) for i in range(1, 7)])
                fs.append(t if x > 0 else t[:, ::-1])
        o -= 16
        t = np.array(
            [
                v
                for i in range(8)
                for v in ((o + i, o + 8 + i, o + 8 + (i + 1) % 8), (o + i, o + 8 + (i + 1) % 8, o + (i + 1) % 8))
            ]
        )
        fs.append(t if x0 > 0 else t[:, ::-1])
    return np.vstack(vs).astype(np.float32), np.concatenate(cs), np.vstack(fs).astype(np.uint32)


def make(path, name):
    """one vehicle at its levels of detail -> assets/vehicles/<name>.npz"""
    import seen  # (bpy brings mathutils)

    P, N, C, I, W, plates = load(path)
    i = PARTS.index
    lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0)
    mid = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    P = P - mid
    out = {
        'plates': np.array([plate(a - mid, b) for a, b in plates]).astype(np.float32)
        if plates
        else np.zeros((0, 3, 3), np.float32),
        'size': (hi - lo).astype(np.float32),
    }
    if name in CUT:
        keep = (P[..., 1].min(1) > CUT[name]) & ~W
        P, N, C, I, W = P[keep], N[keep], C[keep], I[keep], W[keep]
        out['plates'] = out['plates'][out['plates'][:, 0, 1] > 0]
    I = I | np.isin(C, (i('light'), i('seat')))
    C = np.where(I & (i('dark') == C), i('inside'), C)

    def see(p, f, solid):
        return seen.keep(p.astype(float).tolist(), f.tolist(), solid.tolist(), 'car')

    text = []
    for lod, (want, err, small) in enumerate(
        zip(BUDGET.get(name, (9500, 2800, 450)), (0.012, 0.10, 0.15), (0.012, 0.07, 0.22))
    ):
        use = np.ones(len(P), bool) if lod == 0 else ~I
        p, n, c, f = welded(P[use], N[use], C[use])
        f = big(p, f, small)
        if lod == 0:
            _p0, _n0, _c0, _f0 = p, n, c, f
            f = f[see(p, f, c[f[:, 0]] != i('glass'))]
        elif lod == 2:
            far = np.arange(len(PARTS))
            far[[i('rubber'), i('inside'), i('seat'), i('light'), i('amber')]] = i('dark')
            far[i('chrome')] = i('steel')  # fewer materials, fewer seams to keep
            p, c, f = wrapped(P[use & ~W], far[C[use & ~W]])
            if name == 'bus':
                c = np.where((c == i('dark')) & (p[:, 2] > 1), i('glass'), c)
            f = thin(p, np.zeros_like(p), c, f, want, err, 0)
            if W.any():
                a, b, t = wheels(P, W)
                f = np.vstack([f, t + len(p)])
                p, c = np.vstack([p, a]), np.concatenate([c, b])
            f = f[see(p, f, np.ones(len(f), bool))]
            p, n, c, f = shaded(p, c, f)
        else:
            f = f[see(p, f, np.ones(len(f), bool))]
            v, at = np.unique(np.column_stack([p, c]), axis=0, return_inverse=True)
            p, c, f = v[:, :3].astype(np.float32), v[:, 3].astype(int), at.ravel()[f].astype(np.uint32)
            f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
            p, n, c, f = rough(p, c, f, want, err)
        within = np.isin(c[f[:, 0]], (i('inside'), i('light'), i('seat')))
        if lod == 0:
            f = np.vstack([thin(p, n, c, f[~within], want, err), thin(p, n, c, f[within], 2500, 0.04)])
        f = f[np.argsort(c[f[:, 0]], kind='stable')]
        used, inv = np.unique(f, return_inverse=True)
        f = inv.reshape(-1, 3)
        p, n, c = p[used], n[used], c[used]
        box = np.abs(p).max(0)
        out[f'b_{lod}'] = box.astype(np.float32)
        out[f'p_{lod}'] = np.round(p / box * 32767).astype(np.int16)
        out[f'n_{lod}'] = np.round(n * 127).astype(np.int8)
        out[f'f_{lod}'] = f.astype(np.uint16 if len(p) < 65536 else np.uint32)
        out[f'c_{lod}'] = np.searchsorted(c[f[:, 0]], np.arange(len(PARTS) + 1)).astype(np.int32)
        text.append(str(len(f)))
    np.savez_compressed(os.path.join(OUT, name + '.npz'), **out)
    print(
        f'{name:12} {len(P):6} -> {" / ".join(text):20} {out["size"].round(2).tolist()} plates {len(out["plates"])}, {os.path.getsize(os.path.join(OUT, name + ".npz")) // 1024} KB',
        flush=True,
    )


def plate_picture():
    """eight number plates in one picture, from top to bottom"""
    import random
    from PIL import Image, ImageDraw, ImageFont

    rnd = random.Random(4)
    W, H = 512, 112
    im = Image.new('RGB', (W, H * 8))
    d = ImageDraw.Draw(im)
    F = ImageFont.truetype(os.path.join(ROOT, 'assets', 'fonts', 'oswald.ttf'), 82)
    for k in range(8):
        y = k * H
        d.rectangle((0, y, W, y + H), fill=(18, 18, 18))
        d.rounded_rectangle((4, y + 4, W - 5, y + H - 5), 10, fill=(232, 232, 226))
        d.rounded_rectangle((4, y + 4, 50, y + H - 5), 10, fill=(16, 52, 140))
        for i in range(12):
            a = i * np.pi / 6
            d.ellipse(
                (
                    27 + 14 * np.cos(a) - 2,
                    y + 40 + 14 * np.sin(a) - 2,
                    27 + 14 * np.cos(a) + 2,
                    y + 40 + 14 * np.sin(a) + 2,
                ),
                fill=(240, 205, 40),
            )
        t = f'{rnd.randrange(1000, 10000)} {"".join(rnd.choice("BCDFGHJKLMNPRSTVWXYZ") for _ in range(3))}'
        d.text(((W + 50) / 2, y + H / 2 - 2), t, font=F, fill=(20, 20, 22), anchor='mm')
    im.save(os.path.join(OUT, 'plates.png'))


if __name__ == '__main__':
    ox, city, *only = sys.argv[1:]
    os.makedirs(OUT, exist_ok=True)
    plate_picture()
    from multiprocessing import Pool

    jobs = [
        (os.path.join(ox, src, src + '.glb'), n) for src, n in [*CARS.items(), ('mazda_titan_1992', 'titan_cab')]
    ] + [(os.path.join(city, src + '.glb'), n) for src, n in CITY.items()]
    with Pool(os.cpu_count()) as pool:
        pool.starmap(make, [j for j in jobs if not only or j[1] in only], 1)
