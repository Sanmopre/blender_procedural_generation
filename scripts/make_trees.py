"""Grows the trees of scripts/tree_table.py: textures/generated/trees/<species>_<v>.npz, two levels of detail each, read by
blender/tree_kits.py (the third is a picture of the first: scripts/tree_pictures.py). Called by scripts/make_textures.py; by hand: python scripts/make_trees.py [species ...]

Broad-leaved trees and pines: the crown is filled with points, and the branches grow towards the ones next to them until all are
reached (space colonisation, Runions et al. 2007). So the branches share out the room as real ones do, fork unevenly and end
where the leaves are. A branch is as thick as the ones it carries need (Leonardo's rule). Sprays of leaves
(scripts/foliage.py) sit on the thin ends, at their real size, bent and folded. Firs and palms follow their own plan of growth.

A level: v (n, 3) points, q (m, 4) quads, uv (m, 4, 2), no (m, 4, 3) normals, mat (m) index into MATS
"""

import math, os, sys, zlib
import numpy as np
from scipy.spatial import cKDTree

from tree_table import SPECIES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'textures', 'generated', 'trees')
MATS = ('bark', 'leaf', 'leaf_in', 'fruit')  # leaf_in: leaves deep in the crown, in the shade of the others
UP = np.array([0.0, 0.0, 1.0])


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


class Quads:
    def __init__(self):
        self.v, self.q, self.uv, self.no, self.mat, self.n = [], [], [], [], [], 0

    def add(self, v, q, uv, no, mat):
        """uv, no: per point"""
        self.v.append(v)
        self.q.append(q + self.n)
        self.uv.append(uv[q])
        self.no.append(no[q])
        self.n += len(v)
        self.mat.append(np.full(len(q), mat) if np.isscalar(mat) else mat)

    def arrays(self):
        c = np.concatenate
        return dict(
            v=c(self.v).astype(np.float32),
            q=c(self.q).astype(np.int32),
            uv=c(self.uv).astype(np.float32),
            no=unit(c(self.no)).astype(np.float32),
            mat=c(self.mat).astype(np.uint8),
        )


# ------------------------------------------------------------------ crowns
def crown(kind, H, R, base, rng, n):
    """points in the crown, with bays between the boughs"""
    z0, h = base - 0.2, H - base + 0.2
    p = rng.uniform((-1, -1, 0), (1, 1, 1), (n * 14, 3))
    r = np.hypot(p[:, 0], p[:, 1])
    t = p[:, 2]
    with np.errstate(invalid='ignore'):
        if kind == 'dome':
            lim = np.where(
                t < 0.38,
                0.52 + 0.48 * np.sin(np.clip(t / 0.38, 0, 1) * math.pi / 2),
                np.sqrt(np.clip(1 - ((t - 0.38) / 0.62) ** 2.2, 0, 1)),
            )
        elif kind == 'egg':
            lim = np.where(
                t < 0.30,
                0.55 + 0.45 * np.sin(np.clip(t / 0.30, 0, 1) * math.pi / 2),
                np.clip(1 - ((t - 0.30) / 0.70) ** 1.7, 0, 1) ** 0.8,
            )
        elif kind == 'column':
            lim = np.where(
                t < 0.18,
                0.55 + 0.45 * np.sqrt(t / 0.18),
                np.where(t > 0.72, np.sqrt(np.clip(1 - ((t - 0.72) / 0.28) ** 2, 0, 1)), 1),
            )
        elif kind == 'vase':
            lim = np.where(
                t < 0.62,
                0.22 + 0.78 * np.clip(t / 0.62, 0, 1) ** 0.8,
                np.sqrt(np.clip(1 - ((t - 0.62) / 0.38) ** 2, 0, 1)),
            )
        elif kind == 'ball':
            lim = np.sqrt(np.clip(1 - (2 * t - 1) ** 2, 0, 1)) ** 0.8
        elif kind == 'weep':
            lim = np.where(t < 0.25, 0.55 + 0.45 * t / 0.25, np.clip(1 - ((t - 0.25) / 0.75) ** 1.35, 0, 1) ** 0.9)
        else:  # parasol
            lim = np.sqrt(np.clip(1 - np.clip(t, 0, 1) ** 1.8, 0, 1)) * np.where(t < 0.1, 0.8 + 2 * t, 1)
    a = np.arctan2(p[:, 1], p[:, 0])
    f = rng.uniform(0, 6.28, 6)
    bay = 0 if kind in ('ball',) else 1
    lump = 1 - (
        0.16
        + 0.10 * np.sin(3 * a + f[0] + 2.4 * t)
        + 0.10 * np.sin(5 * a + f[1] - 5 * t) * np.cos(6 * t + f[2])
        + 0.07 * np.sin(9 * a + f[3] + 11 * t)
        + 0.06 * np.sin(17 * t + f[4]) * np.cos(4 * a + f[5])
    ) * (1 if bay else 0.35)
    dense = (r / np.maximum(lim, 1e-3)) > rng.random(len(r)) ** 0.8 * (
        0.95 if kind != 'parasol' else 0.5
    )  # most leaves are outside
    p = p[(r < lim * lump) & dense][:n]
    q = np.stack([p[:, 0] * R, p[:, 1] * R, z0 + p[:, 2] * h], 1)
    if bay:  # holes that no bough fills
        for _ in range(9 if kind != 'parasol' else 6):
            b = rng.uniform(0, 6.28)
            c = np.array([math.cos(b) * R * 0.86, math.sin(b) * R * 0.86, z0 + h * rng.uniform(0.12, 0.9)])
            s = rng.uniform(0.10, 0.19) * min(2 * R, h)
            q = q[((q - c) ** 2 / (s * s * np.array([1, 1, 0.45]))).sum(1) > 1]
    return q


def grow(P, H, base, kind, rng, step, lift):
    """points P -> nodes (n, 3), parent of each"""
    lead = {'dome': 1.0, 'egg': 1.25, 'column': 1.5, 'vase': 0.95, 'ball': 1.0, 'weep': 2.6, 'parasol': 0.97}[kind]
    top = min(base * lead, H * 0.88)
    n = max(3, int(top / step))
    w = rng.uniform(0, 6.28, 4)
    k = 0.012 * top
    z = np.linspace(0, top, n + 1)
    t = z / top
    N = [
        np.array(
            [
                k * (np.sin(2.6 * u + w[0]) - np.sin(w[0])) * u * 3,
                k * (np.sin(3.1 * u + w[1]) - np.sin(w[1])) * u * 3,
                zz,
            ]
        )
        for u, zz in zip(t, z)
    ]
    par = list(range(-1, n))
    D = [UP.copy() for _ in N]
    reach, near = step * 9, step * 1.9
    alive = np.ones(len(P), bool)
    for it in range(260):
        A = P[alive]
        if len(A) < 4:
            break
        X = np.array(N)
        d, i = cKDTree(X[:]).query(A)
        ok = d < (reach if it > 14 else 1e9)
        if not ok.any():
            break
        S = np.zeros_like(X)
        np.add.at(S, i[ok], unit(A[ok] - X[i[ok]]))
        hit = np.unique(i[ok])
        g = unit(unit(S[hit]) + 0.35 * np.array(D)[hit] + rng.normal(0, 0.16, (len(hit), 3)) + UP * lift)
        new = X[hit] + g * step
        far = cKDTree(X).query(new)[0] > step * 0.55
        if not far.any():
            alive[np.nonzero(alive)[0][d < near * 1.3]] = False
            continue
        for h, x, y in zip(hit[far], new[far], g[far]):
            N.append(x)
            par.append(int(h))
            D.append(y)
        d2 = cKDTree(np.array(new[far])).query(A)[0]
        alive[np.nonzero(alive)[0][np.minimum(d, d2) < near]] = False
    return np.array(N), np.array(par)


def wood(N, par, r0, tip=0.0045, e=2.35):
    """thickness by what each piece carries -> radius, strands (lists of nodes from the thick end)"""
    n = len(N)
    kids = [[] for _ in range(n)]
    for i in range(1, n):
        kids[par[i]].append(i)
    a = np.zeros(n)
    for i in range(n - 1, -1, -1):
        a[i] = max(sum(a[k] for k in kids[i]), 1.0)
    r = tip + (r0 - tip) * ((a - 1) / max(a[0] - 1, 1)) ** (1 / e)
    strands, todo = [], [(None, 0)]
    while todo:
        p, i = todo.pop()
        s = [] if p is None else [p]
        while True:
            s.append(i)
            if not kids[i]:
                break
            k = sorted(kids[i], key=lambda j: -a[j])
            todo += [(i, j) for j in k[1:]]
            i = k[0]
        strands.append(s)
    return r, strands, a


def relax(N, par, times=3):
    """takes the kinks out of the branches"""
    n = len(N)
    kid = np.full(n, -1)
    cnt = np.bincount(par[1:], minlength=n)
    for i in range(1, n):
        kid[par[i]] = i
    m = (np.arange(n) > 0) & (cnt == 1)
    for _ in range(times):
        N = N.copy()
        N[m] = 0.5 * N[m] + 0.25 * (N[par[m]] + N[kid[m]])
    return N


def tube(Q, P, r, sides, rng, root=False, tile=1.0):
    """bark round a line"""
    n = len(P)
    T = unit(np.gradient(P, axis=0))
    s = np.zeros((n, 3))
    u = np.cross(T[0], [1, 0, 0] if abs(T[0][0]) < 0.8 else [0, 1, 0])
    u /= np.linalg.norm(u)
    for i in range(n):
        u = u - T[i] * u.dot(T[i])
        u /= np.linalg.norm(u) or 1
        s[i] = u
    w = np.cross(T, s)
    a = np.linspace(0, math.tau, sides + 1)
    c, d = np.cos(a), np.sin(a)
    L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    rr = np.repeat(r[:, None], sides + 1, 1)
    if root:  # flared and ribbed at the foot, a little uneven all the way up
        f = rng.uniform(0, 6.28, 5)
        fl = np.exp(-np.maximum(P[:, 2], 0) * 3.6)[:, None]
        rr = rr * (
            1
            + 0.62 * fl
            + (0.03 + 0.20 * fl) * np.sin(5 * a + f[0])
            + (0.03 + 0.10 * fl) * np.sin(3 * a + f[1])
            + 0.045 * np.sin(2 * a + f[2] + P[:, 2:3] * 2.1)
            + 0.03 * np.sin(3 * a + f[3] - P[:, 2:3] * 4.3)
        )
        rr[:, -1] = rr[:, 0]
    dirs = s[:, None] * c[None, :, None] + w[:, None] * d[None, :, None]
    V = (P[:, None] + dirs * rr[..., None]).reshape(-1, 3)
    k = max(1, round(math.tau * float(r.max()) / tile * 1.6))
    UV = np.stack(np.broadcast_arrays(np.linspace(0, k, sides + 1)[None], (L / tile)[:, None]), -1).reshape(-1, 2)
    i, j = np.mgrid[0 : n - 1, 0:sides]
    b = i * (sides + 1) + j
    Q.add(V, np.stack([b, b + 1, b + sides + 2, b + sides + 1], -1).reshape(-1, 4), UV, dirs.reshape(-1, 3), 0)


def branches(Q, N, r, strands, lod, rng, tile=1.0):
    """bark around the strands of wood"""
    thin = (0.0, 0.017)[lod]
    for k, s in enumerate(strands):
        s = np.array(s)
        R = r[s].copy()
        if k:
            R[0] = min(R[0], R[1] * 1.25)  # a bough does not start as thick as what bears it
        if R.max() < thin or len(s) < 2:
            continue
        m = thin * 0.6 <= R
        s, R = s[m], R[m]
        big = R.max()
        sides = (
            (18 if k == 0 else 14, 9) if big > 0.07 else (8, 5) if big > 0.025 else (5, 3) if big > 0.010 else (3, 3)
        )[lod]
        P = N[s]
        every = (1 if big > 0.05 else 2, 3)[lod]
        if len(s) > every + 1:
            keep = np.unique(np.r_[np.arange(0, len(s) - 1, every), len(s) - 1])
            P, R = P[keep], R[keep]
        if len(P) < 2:
            continue
        if k == 0:
            P = np.concatenate([[P[0] - [0, 0, 0.15]], P])
            R = np.r_[R[0], R]
        if k == 0 and lod == 0:  # the foot has more rings
            z = np.r_[-0.15, 0, 0.05, 0.12, 0.22, 0.36, 0.55]
            z = z[z < P[-1, 2]]
            hi = P[:, 2] > 0.7
            P0 = np.stack([np.interp(z, P[:, 2], P[:, j]) for j in range(3)], 1)
            R0 = np.interp(z, P[:, 2], R)
            P, R = np.concatenate([P0, P[hi]]), np.r_[R0, R[hi]]
        tube(Q, P, R, sides, rng, root=k == 0, tile=tile)


def sprays(Q, X, D, S, cell, dark, centre, lod, rng, droop=0.25, vol=0.70):
    """leaf cards: foot X, direction D, length S. Their normals lie between the ones of the crown, of its bough and of the card"""
    n = len(X)
    D = unit(D)
    side = unit(np.cross(D, rng.normal(0, 1, (n, 3))))
    F = np.cross(side, D)
    out = unit(X + D * S[:, None] * 0.5 - centre)
    flip = np.sign((F * (out + UP * 0.25)).sum(1))
    flip[flip == 0] = 1
    F *= flip[:, None]
    side *= flip[:, None]  # its face looks out of the crown
    nv, nu = ((3, 3), (2, 2))[lod]
    t = np.linspace(0, 1, nv)
    u = np.linspace(-0.5, 0.5, nu)
    bend = rng.uniform(0.4, 1.3, n) * droop
    cup = rng.uniform(-0.10, 0.28, n)
    P, UV, NO = [], [], []
    u0, v0 = (cell % 2) * 0.5, (cell // 2) * 0.5
    for a in t:
        for b in u:
            off = (
                -F * (bend * a * a * S)[:, None] * 0.5
                - UP * (bend * a * a * S)[:, None] * 0.5
                + F * (cup * abs(b) * 2 * S * (0.4 if nu == 3 else 0))[:, None]
            )
            P.append(X + D * (a * S)[:, None] + side * (b * S)[:, None] + off)
            UV.append(np.stack([u0 + (b + 0.5) * 0.5, v0 + a * 0.5], 1))
            card = F + side * (b * 1.1 * np.sign(cup) * 0.35)[:, None] + D * (a - 0.4) * 0.5
            NO.append(out * vol + card * (1 - vol) + UP * 0.10)
    P, UV, NO = (np.stack(e, 1) for e in (P, UV, NO))
    m = nu * nv
    q = np.array(
        [
            [i * nu + j, i * nu + j + 1, (i + 1) * nu + j + 1, (i + 1) * nu + j]
            for i in range(nv - 1)
            for j in range(nu - 1)
        ]
    )
    # winding: side x D has to point along F
    s = np.sign((np.cross(side[0], D[0]) * F[0]).sum())
    q = q if s > 0 else q[:, ::-1]
    idx = (np.arange(n)[:, None, None] * m + q[None]).reshape(-1, 4)
    Q.add(P.reshape(-1, 3), idx, UV.reshape(-1, 2), NO.reshape(-1, 3), np.repeat(np.where(dark, 2, 1), len(q)))


def shaded(X, r=1.3):
    """how many leaves lie above and around each one, 0 .. 1"""
    T = cKDTree(X)
    c = np.zeros(len(X))
    for w, d in (
        (1.0, (0, 0, 1.0)),
        (0.7, (0.6, 0, 0.5)),
        (0.7, (-0.6, 0, 0.5)),
        (0.7, (0, 0.6, 0.5)),
        (0.7, (0, -0.6, 0.5)),
    ):
        c += w * np.array([len(e) for e in T.query_ball_point(X + np.array(d) * r, r * 0.8)])
    return np.argsort(np.argsort(c)) / len(X)


def broad(sp, S, form, rng):
    """a broad-leaved tree: crown first, then the wood that carries it"""
    kind, H, R, base, r0 = form
    spr = S['spray']
    big = H > 6
    P = crown(kind, H - spr * 0.45, R - spr * 0.40, base, rng, 2600 if big else 1300)
    step = 0.20 if big else 0.11
    lift = {'column': 0.28, 'vase': 0.22, 'weep': 0.12, 'parasol': 0.20}.get(kind, 0.12)
    N, par = grow(P, H, base, kind, rng, step, lift)
    N = relax(N, par)
    r, strands, a = wood(N, par, r0)
    if kind == 'weep':  # thin twigs hang
        out = np.hypot(N[:, 0], N[:, 1])
        N[:, 2] -= 0.10 * out**1.5 * (1 - np.clip(r / 0.03, 0, 1))
    T = unit(np.where((par >= 0)[:, None], N - N[np.maximum(par, 0)], UP))
    c = np.array([0, 0, base + (H - base) * 0.42])
    ends = np.nonzero((a <= (5 if big else 6)) & (N[:, 2] > base * 0.8))[0]
    w = 1 / a[ends]
    n0 = int(S['sprays'] * (R / S['forms'][0][2]) ** 1.5 * (H - base) / (S['forms'][0][1] - S['forms'][0][3]))
    pick = np.concatenate(
        [ends[a[ends] == 1], rng.choice(ends, max(0, n0 - int((a[ends] == 1).sum())), p=w / w.sum())]
    )[: max(n0, 1)]
    X = N[pick] - T[pick] * rng.uniform(0, step, len(pick))[:, None]
    hang = {'weep': -1.05, 'column': 0.30, 'parasol': 0.8, 'vase': 0.15}.get(kind, 0.12)
    if sp == 'olive':
        hang = -0.05
    D = T[pick] * 0.55 + unit(X - c) * 0.60 + rng.normal(0, 0.42, (len(pick), 3)) + UP * hang
    size = spr * rng.uniform(0.74, 1.26, len(pick))
    sh = shaded(X + unit(D) * size[:, None] * 0.5, 0.42 * R if R > 1 else 0.5)
    dark = sh > 0.58
    # each bough shades as a body of its own
    k = max(5, int(R * R * 1.4))
    seeds = X[rng.choice(len(X), k, replace=False)]
    for _ in range(6):
        lab = cKDTree(seeds).query(X)[1]
        seeds = np.array([X[lab == i].mean(0) if (lab == i).any() else seeds[i] for i in range(k)])
    centre = 0.5 * (seeds[lab] - unit(seeds[lab] - c) * 0.7) + 0.5 * (c + (X - c) * [0, 0, 0.35])
    cell = rng.integers(0, 4, len(X))
    if sp == 'jacaranda':  # in flower at the tips, one tree more than the other
        cell = np.where(
            (sh < 0.60) & (rng.random(len(X)) < 0.85) & (X[:, 2] > base + 0.38 * (H - base)), 2, 0
        ) + rng.integers(0, 2, len(X))
        size = np.where(cell > 1, size * 0.72, size)
    levels = []
    for lod in range(2):
        Q = Quads()
        branches(Q, N, r, strands, lod, rng, tile=1.0)
        m = len(X) if lod == 0 else int(len(X) * 0.34)
        g = (1, 1.55)[lod]
        order = np.argsort(sh + rng.normal(0, 0.35, len(X)))[:m] if lod else np.arange(m)
        d = unit(D[order])
        s = size[order]
        sprays(
            Q,
            X[order] - d * (s * (g - 1) * 0.5)[:, None],
            d,
            s * g,
            cell[order],
            dark[order],
            centre[order],
            lod,
            rng,
            droop=0.45 if kind == 'weep' else 0.25,
        )
        if S.get('fruit'):
            f = rng.choice(np.nonzero(sh < 0.5)[0], S['fruit'] if lod == 0 else S['fruit'] // 2, replace=False)
            for x in X[f] + unit(X[f] - c) * spr * 0.62 - UP * 0.05:
                ball(Q, x, 0.040 if lod == 0 else 0.045, (8, 5) if lod == 0 else (4, 3))
        levels.append(Q.arrays())
    return levels


def spindle(S, form, rng):
    """cypress: a closed flame of upright sprays round a stem that does not show"""
    _, H, R, base, r0 = form
    n = S['sprays']
    f = rng.uniform(0, 6.28, 5)
    t = rng.random(n * 3)

    def lim(t, a):
        return (
            R
            * np.minimum(1, (t / 0.16 + 0.25)) ** 0.5
            * (1 - np.clip((t - 0.30) / 0.70, 0, 1) ** 1.7) ** 0.85
            * (1 + 0.09 * np.sin(4 * a + f[0] + 5 * t) + 0.08 * np.sin(7 * a + f[1] - 13 * t))
        )

    a = rng.uniform(0, math.tau, n * 3)
    keep = rng.random(n * 3) < (lim(t, a) / R * 0.9 + 0.1)
    t, a = t[keep][:n], a[keep][:n]
    q = rng.random(len(t))
    rr = lim(t, a) * (0.55 + 0.40 * q**0.6)
    d = np.stack([np.cos(a), np.sin(a), 0 * a], 1)
    size = S['spray'] * rng.uniform(0.8, 1.25, len(t)) * (1 - 0.35 * t)
    X = d * rr[:, None] + UP * (base + t * (H - base - S['spray'] * 0.8))[:, None] - UP * (size * 0.25)[:, None]
    X[:, 2] = np.maximum(X[:, 2], base * 0.6)
    D = d * rng.uniform(0.05, 0.40, len(t))[:, None] + UP + rng.normal(0, 0.12, X.shape)
    dark = q < 0.42
    C = np.stack([X[:, 0] * 0.1, X[:, 1] * 0.1, X[:, 2] - 0.25], 1)
    cell = rng.integers(0, 4, len(t))
    levels = []
    zz = np.linspace(-0.15, H * 0.9, 14)
    stem = np.stack([0 * zz, 0 * zz, zz], 1)
    for lod in range(2):
        Q = Quads()
        k = slice(None, None, (1, 2)[lod])
        tube(Q, stem[k], (r0 * np.clip(1 - zz / H, 0.1, 1))[k], (12, 7)[lod], rng, root=True)
        o = np.arange(len(t)) if lod == 0 else np.argsort(-q + rng.normal(0, 0.3, len(q)))[: int(len(t) * 0.30)]
        g = (1, 1.6)[lod]
        e = unit(D[o])
        sprays(
            Q,
            X[o] - e * (size[o] * (g - 1) * 0.5)[:, None],
            e,
            size[o] * g,
            cell[o],
            dark[o],
            C[o],
            lod,
            rng,
            droop=0.05,
            vol=0.6,
        )
        levels.append(Q.arrays())
    return levels


def ball(Q, x, r, res):
    """a round fruit or bush as faces"""
    u, v = res
    a = np.linspace(0, math.tau, u + 1)
    b = np.linspace(-1.35, 1.35, v)
    d = np.stack(
        [
            np.cos(b)[:, None] * np.cos(a),
            np.cos(b)[:, None] * np.sin(a),
            np.broadcast_to(np.sin(b)[:, None], (v, u + 1)),
        ],
        -1,
    ).reshape(-1, 3)
    i, j = np.mgrid[0 : v - 1, 0:u]
    k = i * (u + 1) + j
    Q.add(
        x + d * r,
        np.stack([k, k + 1, k + u + 2, k + u + 1], -1).reshape(-1, 4),
        np.stack(np.broadcast_arrays(a[None] / 6.28, (b[:, None] + 1.4) / 2.8), -1).reshape(-1, 2),
        d,
        3,
    )


def fir(S, form, rng):
    """whorls of boughs on a straight stem, side twigs left and right of each"""
    _, H, R, base, r0 = form
    X, D, L, dk, C = [], [], [], [], []
    boughs = []
    z = base
    while z < H - 0.35:
        u = (z - base) / (H - base)
        n = 6 if u < 0.8 else 4
        ln = R * (1 - u) ** 0.82 * rng.uniform(0.88, 1.08) + 0.18
        a0 = rng.uniform(0, 6.28)
        for i in range(n):
            a = a0 + i * math.tau / n + rng.normal(0, 0.14)
            l = ln * rng.uniform(0.78, 1.1)
            d = np.array([math.cos(a), math.sin(a), 0])
            m = 8
            t = np.linspace(0, 1, m)
            p = (
                np.array([0, 0, z + rng.normal(0, 0.06)])
                + d * (l * t)[:, None]
                + UP
                * (l * (0.22 * t * (1 - u * 0.3) * (1 if u > 0.7 else 0.2) - 0.34 * t * t * (1 - u) + 0.12 * t**4))[
                    :, None
                ]
            )
            boughs.append((p, (0.006 + 0.010 * l) * (1 - 0.8 * t) + 0.002))
            side = np.cross(UP, d)
            k = max(2, int(l / 0.19))
            for j in range(k):
                f = 0.16 + 0.84 * j / k
                q = np.array([np.interp(f, t, p[:, e]) for e in range(3)])
                sg = 1 if j % 2 else -1
                X.append(q)
                D.append(d * 0.75 + side * sg * rng.uniform(0.5, 0.9) - UP * rng.uniform(0.05, 0.3))
                L.append(S['spray'] * min(1.0, 0.42 + 0.30 * l) * (1.05 - 0.35 * f))
                dk.append(f < 0.52)
                C.append([q[0] * 0.25, q[1] * 0.25, z - 0.9])
            X.append(p[-2])
            D.append(d + UP * 0.1)
            L.append(S['spray'] * min(0.8, 0.4 + 0.2 * l))
            dk.append(False)
            C.append([p[-1][0] * 0.3, p[-1][1] * 0.3, z - 0.9])
        z += 0.30 + 0.10 * (1 - u) + rng.uniform(-0.03, 0.03)
    for i in range(5):
        X.append([0, 0, H - 0.75 + 0.05 * i])
        a = i * 1.3
        D.append([0.25 * math.cos(a), 0.25 * math.sin(a), 1])
        L.append(0.72)
        dk.append(False)
        C.append([0, 0, H - 2])
    X, D, L, dk, C = np.array(X, float), np.array(D, float), np.array(L), np.array(dk), np.array(C, float)
    cell = rng.integers(0, 4, len(X))
    levels = []
    zz = np.linspace(-0.15, H, 16)
    stem = np.stack([0.03 * np.sin(zz * 0.9), 0.03 * np.cos(zz * 0.7) - 0.03, zz], 1)
    for lod in range(2):
        Q = Quads()
        tube(
            Q,
            stem[:: (1, 2)[lod]],
            (r0 * np.clip(1 - zz / H, 0.04, 1) ** 0.9)[:: (1, 2)[lod]],
            (14, 8)[lod],
            rng,
            root=True,
        )
        for p, r in boughs[:: lod + 1]:
            tube(Q, p[:: 1 + 2 * lod], r[:: 1 + 2 * lod], 4 if lod == 0 else 3, rng)
        o = np.arange(len(X)) if lod == 0 else np.sort(rng.choice(len(X), int(len(X) * 0.40), replace=False))
        g = (1, 1.5)[lod]
        d = unit(D[o])
        sprays(
            Q,
            X[o] - d * (L[o] * (g - 1) * 0.4)[:, None],
            d,
            L[o] * g,
            cell[o],
            dk[o],
            C[o],
            lod,
            rng,
            droop=0.30,
            vol=0.55,
        )
        levels.append(Q.arrays())
    return levels


def palm(S, form, rng):
    """date: feather leaves, every leaflet a blade of its own close by; fan: round pleated leaves over a skirt of dead ones"""
    kind, _H, R, base, r0 = form
    levels = []
    b = rng.uniform(-0.25, 0.25)
    top = base
    zz = np.linspace(-0.15, top, 26)
    stem = np.stack([b * np.clip(zz / top, 0, 1) ** 2, 0 * zz, zz], 1)
    seed = rng.integers(1 << 30)
    for lod in range(2):
        rng = np.random.default_rng(seed)
        Q = Quads()
        every = (1, 3)[lod]
        k = np.unique(np.r_[np.arange(0, 26, every), 25])
        r = r0 * (1 + 0.25 * np.exp(-np.maximum(zz, 0) * 2.5) + 0.10 * (zz / top) ** 4) * (1 + 0.025 * np.sin(zz * 9))
        tube(Q, stem[k], r[k], (20, 10)[lod], rng, tile=1.0)
        c = stem[-1]
        zb = np.array([-0.45, -0.1, 0.25, 0.5, 0.62])
        tube(
            Q,
            c + UP * zb[:, None],
            r0 * np.array([1.05, 1.45, 1.35, 0.7, 0.05])
            if kind == 'date'
            else r0 * np.array([1.0, 1.3, 1.2, 0.6, 0.05]),
            (16, 8)[lod],
            rng,
            tile=0.6,
        )
        n = {'date': 74, 'fan': 60}[kind] * (1, 0.75)[lod]
        n = int(n)
        for i in range(n):
            f = (i + 0.5) / n
            a = i * 2.39996 + rng.normal(0, 0.08)
            e = 1.42 - (1.95 if kind == 'date' else 2.35) * f**0.85 + rng.normal(0, 0.06)
            d = np.array([math.cos(a), math.sin(a), 0])
            sd = np.array([-math.sin(a), math.cos(a), 0])
            if kind == 'date':
                l = R * rng.uniform(0.98, 1.18)
                m = (15, 7)[lod]
                t = np.linspace(0, 1, m)
                el = e - 1.15 * t**1.5 * (0.75 + 0.35 * f)
                x = np.r_[0, np.cumsum(np.cos((el[1:] + el[:-1]) / 2)) * l / (m - 1)]
                z = np.r_[0, np.cumsum(np.sin((el[1:] + el[:-1]) / 2)) * l / (m - 1)]
                p = c + UP * 0.22 + d * (x + r0 * 0.7)[:, None] + UP * z[:, None]
                up = d * -np.sin(el)[:, None] + UP * np.cos(el)[:, None]
                tw = rng.normal(0, 0.25)
                tube(Q, p, 0.030 * (1 - 0.9 * t) + 0.003, 4 if lod == 0 else 3, rng, tile=0.6)
                if lod == 0:
                    g = 52
                    ff = np.repeat(np.linspace(0.13, 0.995, g), 2)
                    sg = np.tile([-1.0, 1.0], g)
                    ff = np.clip(ff + rng.normal(0, 0.003, 2 * g), 0, 1)

                    def at(A):
                        return np.stack([np.interp(ff, t, A[:, q]) for q in range(3)], 1)

                    o, uu = at(p), unit(at(up))
                    tt = unit(at(np.gradient(p, axis=0)))
                    ln = l * 0.150 * np.sin(np.clip(ff * 1.02 + 0.10, 0, 1) ** 0.75 * math.pi) ** 0.55 + 0.05
                    w = 0.021 + 0.006 * np.sin(ff * 3)
                    dr = unit(
                        sd * sg[:, None]
                        + tt * (0.55 + 0.5 * ff)[:, None]
                        + uu * (0.38 - 0.10 * np.abs(sg * 0.5 + tw))[:, None]
                        + rng.normal(0, 0.07, (2 * g, 3))
                    )
                    wd = unit(np.cross(uu, dr))
                    no = unit(np.cross(dr, wd))
                    no *= np.sign((no * uu).sum(1))[:, None]
                    P = np.stack(
                        [
                            o + wd * w[:, None] * 0.7,
                            o - wd * w[:, None] * 0.7,
                            o + dr * ln[:, None] * 0.55 - UP * (ln * 0.05)[:, None] - wd * w[:, None],
                            o + dr * ln[:, None] * 0.55 - UP * (ln * 0.05)[:, None] + wd * w[:, None],
                            o + dr * ln[:, None] - UP * (ln * 0.20)[:, None] - wd * 0.003,
                            o + dr * ln[:, None] - UP * (ln * 0.20)[:, None] + wd * 0.003,
                        ],
                        1,
                    ).reshape(-1, 3)
                    k6 = np.arange(2 * g)[:, None, None] * 6
                    q = (k6 + np.array([[0, 1, 2, 3], [3, 2, 4, 5]])).reshape(-1, 4)
                    v0 = rng.uniform(0, 0.9, 2 * g)
                    fn = np.cross(P[q[0, 1]] - P[q[0, 0]], P[q[0, 2]] - P[q[0, 0]])
                    q = q if fn.dot(no[0]) > 0 else q[:, ::-1]
                    # a narrow strip of the leaf picture's green for each blade
                    UV = np.stack(
                        [
                            np.tile([0.02, 0.06, 0.06, 0.02, 0.035, 0.045], 2 * g),
                            np.repeat(v0, 6) * 0.9 + np.tile([0, 0, 0.05, 0.05, 0.1, 0.1], 2 * g),
                        ],
                        1,
                    )
                    Q.add(
                        P,
                        q,
                        UV,
                        np.repeat(no * 0.6 + unit(o - c + UP * 1.0) * 0.4, 6, 0),
                        np.full(len(q), 2 if f > 0.74 else 1),
                    )
                else:
                    w = l * 0.17
                    for sg in (-1, 1):
                        A = np.stack([p, p + sd * sg * w + up * w * 0.35 - UP * w * 0.15], 1).reshape(-1, 3)
                        j = np.arange(m - 1)[:, None] * 2
                        q = j + (np.array([[0, 1, 3, 2]]) if sg < 0 else np.array([[1, 0, 2, 3]]))
                        UV = np.stack([np.tile([0.56, 0.56 + sg * 0.43], m), np.repeat(t, 2)], 1)
                        Q.add(
                            A,
                            q,
                            UV,
                            np.repeat(up * 0.7 + unit(p - c + UP) * 0.3, 2, 0),
                            np.full(m - 1, 2 if f > 0.74 else 1),
                        )
            else:
                dead = f > 0.74
                l = R * (0.50 if not dead else 0.42) * rng.uniform(0.9, 1.1)
                st = l * (1.0 if not dead else 0.5)
                dd = d * math.cos(e) + UP * math.sin(e)
                o = c + UP * (0.15 - (1.0 * (f - 0.74) / 0.26 if dead else 0)) + d * r0 * 0.8
                h = o + dd * st
                tube(Q, np.stack([o, (o + h) / 2 + UP * 0.02, h]), np.array([0.014, 0.010, 0.007]), 3, rng, tile=0.6)
                g = (22, 11)[lod]
                wd = unit(np.cross(dd, UP + d * 0.01))
                nn = np.cross(wd, dd)
                aa = np.linspace(-1.95, 1.95, g + 1)
                for j in range(g):
                    q0, q1 = aa[j], aa[j + 1]
                    mid = (q0 + q1) / 2
                    r1 = l * (0.62 + 0.05 * (j % 2))
                    r2 = l * rng.uniform(0.92, 1.08)

                    def ray(q, r, u=0):
                        return (
                            h
                            + (dd * math.cos(q) + wd * math.sin(q)) * r
                            + nn * u
                            - UP * (r * r / l * (0.28 if not dead else 0.75))
                        )

                    pl = 0.05 * l * (1 if j % 2 else -1)
                    P = np.array(
                        [h, ray(q0, r1, -pl * 0.3), ray(mid, r2 if lod == 0 else r1 * 1.4, 0), ray(q1, r1, pl * 0.3)]
                    )
                    q = np.array([[0, 1, 2, 3]])
                    fn = np.cross(P[1] - P[0], P[2] - P[0])
                    nn1 = nn + wd * (0.35 if j % 2 else -0.35)
                    if fn.dot(nn) < 0:
                        q = q[:, ::-1]
                    v = rng.uniform(0, 0.8)
                    Q.add(
                        P,
                        q,
                        np.array([[0.03, v], [0.02, v + 0.1], [0.04, v + 0.14], [0.06, v + 0.1]])
                        + ([0.055, 0] if dead else [0, 0]),
                        np.repeat((unit(nn1) * 0.7 + unit(h - c + UP) * 0.3)[None], 4, 0),
                        2 if dead else 1,
                    )
        levels.append(Q.arrays())
    return levels


def one(a):
    """grows one tree and saves it"""
    sp, v = a
    S = SPECIES[sp]
    form = S['forms'][v]
    rng = np.random.default_rng(zlib.crc32(f'{sp}{v}'.encode()))
    L = (
        palm(S, form, rng)
        if sp == 'palm'
        else fir(S, form, rng)
        if sp == 'fir'
        else spindle(S, form, rng)
        if sp == 'cypress'
        else broad(sp, S, form, rng)
    )
    os.makedirs(OUT, exist_ok=True)
    f = os.path.join(OUT, f'{sp}_{v}.npz')
    np.savez_compressed(f + '.tmp.npz', **{f'{k}_{i}': x for i, d in enumerate(L) for k, x in d.items()})
    os.replace(f + '.tmp.npz', f)
    P = L[0]['v']
    print(
        f'tree {sp} {v}: triangles {[len(d["q"]) * 2 for d in L]}, {P[:, 2].max():.1f} m tall, {np.percentile(np.hypot(P[:, 0], P[:, 1]), 98):.1f} m radius',
        flush=True,
    )


def make(force=False, only=()):
    """grows all trees that are older than their recipe"""
    from concurrent.futures import ProcessPoolExecutor

    here = max(os.path.getmtime(os.path.join(ROOT, 'scripts', f)) for f in ('make_trees.py', 'tree_table.py'))

    def p(s, v):
        return os.path.join(OUT, f'{s}_{v}.npz')

    todo = [
        (s, v)
        for s, S in SPECIES.items()
        for v in range(len(S['forms']))
        if (not only or s in only)
        and (force or only or not os.path.exists(p(s, v)) or os.path.getmtime(p(s, v)) < here)
    ]
    if todo:
        with ProcessPoolExecutor(max(1, min(4, os.cpu_count() or 1))) as ex:
            list(ex.map(one, todo))


if __name__ == '__main__':
    make(only=sys.argv[1:])
