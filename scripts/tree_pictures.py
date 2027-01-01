"""Pictures of the trees for the ones far away: textures/generated/tree_far.png (colour, cut-out) and tree_far_nor.jpg (which way the
leaves face), taken of the closest level that scripts/make_trees.py has grown. All trees share the two pictures, so all of them
are one material. blender/tree_kits.py puts them on two upright cards that cross, and one that lies in the crown.

Called by scripts/make_textures.py; by hand: python scripts/tree_pictures.py
"""

from __future__ import annotations

from typing import Any

import os
import numpy as np

from tree_table import BARK, FRUIT, LEAF, SPECIES

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, 'textures', 'generated')
NAMES = ('tree_far.png', 'tree_far_nor.jpg')
SIZE = (2048, 1536)
UPRIGHT, FLAT, MARGIN = (128, 192), (128, 128), 3  # cells of the side views and of the view from above; empty rim
ORDER = [(s, v) for s, S in SPECIES.items() for v in range(len(S['forms']))]
# a view: the axes of the picture (right, up) and the one towards the eye
VIEWS = (
    np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]]),
    np.array([[0, 1.0, 0], [0, 0, 1], [1, 0, 0]]),
    np.array([[1.0, 0, 0], [0, 1, 0], [0, 0, 1]]),
)
FINE = 4  # points per pixel and direction
SHADE = 0.30  # how much light is lost deep in the crown
LIGHT = 1.15  # so that the crown is as bright as the leaves in front of it (compared in Iris)


def cell(i, view):
    """pixels x0, y0, w, h of a tree's picture"""
    if view < 2:
        w, h = UPRIGHT
        k = i * 2 + view
        n = SIZE[0] // w
        return k % n * w, k // n * h, w, h
    w, h = FLAT
    n = SIZE[0] // w
    return i % n * w, -(-len(ORDER) * 2 // (SIZE[0] // UPRIGHT[0])) * UPRIGHT[1] + i // n * h, w, h


def uv(i: Any, view: float) -> tuple[float, ...]:
    """u0, v0, u1, v1 of the part with the tree in it, v upwards"""
    x, y, w, h = cell(i, view)
    m = MARGIN
    return (x + m) / SIZE[0], 1 - (y + h - m) / SIZE[1], (x + w - m) / SIZE[0], 1 - (y + m) / SIZE[1]


def extent(V: np.ndarray, view: int) -> tuple[float, ...]:
    """the rectangle of the world that the picture shows: right0, up0, right1, up1. The upright ones stand on the ground"""
    p = V @ VIEWS[view][:2].T
    lo, hi = p.min(0), p.max(0)
    if view < 2:
        lo[1] = max(lo[1], 0)
    return lo[0], lo[1], hi[0], hi[1]


def cards(i: int, D: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """the tree far away: two upright cards that cross, both sides of each, and one that lies where the crown is widest
    -> points, quads, uv per corner"""
    V, Q, T = [], [], []
    V0 = D['v_0']
    leaf = V0[D['q_0'][D['mat_0'] > 0]].reshape(-1, 3)
    for view in range(3):
        r0, w0, r1, w1 = extent(V0, view)
        a = uv(i, view)
        right, up = VIEWS[view][:2]
        foot = np.array([0, 0, np.median(leaf[:, 2])]) if view == 2 else 0
        p = np.array([right * x + up * y + foot for x, y in ((r0, w0), (r1, w0), (r1, w1), (r0, w1))])
        t = np.array([[a[0], a[1]], [a[2], a[1]], [a[2], a[3]], [a[0], a[3]]])
        for o in ([0, 1, 2, 3], [3, 2, 1, 0])[
            : 1 if view == 2 else 2
        ]:  # (points of their own: Blender drops a second face on the same ones)
            Q.append(np.arange(4) + len(V) * 4)
            V.append(p[o])
            T.append(t[o])
    return np.concatenate(V).astype(np.float32), np.array(Q, np.int32), np.array(T, np.float32)


def linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def picture(path, tint, size=1024):
    from PIL import (
        Image,
    )  # (here, as blender/tree_kits.py imports this file: Blender's own Python has no PIL and no scipy)

    im = Image.open(path)
    im = im.convert('RGBA')
    im = im.reduce(max(1, im.width // size)) if im.width > size else im
    a = np.asarray(im, np.float32) / 255
    return np.concatenate([np.clip(linear(a[..., :3]) * np.array(tint), 0, 1), a[..., 3:]], 2).astype(np.float32)


def paints(sp):
    """pictures in the order of make_trees.MATS"""
    S = SPECIES[sp]
    bark, tint = BARK[S['bark']]
    leaf = LEAF[S['leaf']]
    f = os.path.join(GEN, f'leaf_{S["leaf"]}.png')
    deep = leaf.get('deep', 0.62)
    return [
        picture(os.path.join(ROOT, 'textures', bark + '_diff.jpg'), tint or (1, 1, 1)),
        picture(f, (1, 1, 1)),
        picture(f, (deep,) * 3),
        np.array([[[*FRUIT, 1]]], np.float32),
    ]


def raster(q, uv, no, mat, P, rect, W, H):
    """draws quads from the side they are turned to. q: their corners, right, up and towards the eye (n x 4 x 3); uv, no per corner; mat per
    quad; rect: what the picture shows -> colour (less light deep in the crown), cover, normals and distance per pixel of H x W"""
    u0, w0, u1, w1 = rect
    X = (q[..., 0] - u0) / (u1 - u0) * W
    Y = (w1 - q[..., 1]) / (w1 - w0) * H
    Z = q[..., 2]
    e = np.maximum(*(np.hypot(X - np.roll(X, 1, 1), Y - np.roll(Y, 1, 1))[:, k::2].max(1) for k in (0, 1)))
    n = np.clip(np.ceil(e * 1.25), 2, 384).astype(int)
    n = np.array([2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384])[
        np.searchsorted([2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384], n)
    ]
    depth = np.full(W * H, -1e9, np.float32)
    col = np.zeros((W * H, 3), np.float32)
    nor = np.zeros((W * H, 3), np.float32)
    N = no
    for k in np.unique(n):
        t = (np.arange(k) + 0.5) / k
        s, r = (a.ravel() for a in np.meshgrid(t, t))
        B = np.stack([(1 - s) * (1 - r), s * (1 - r), s * r, (1 - s) * r], 1)  # of the four corners
        for part in np.array_split(np.nonzero(n == k)[0], max(1, (n == k).sum() * k * k // 2_000_000)):
            if not len(part):
                continue
            x = (X[part] @ B.T).ravel().astype(int)
            y = (Y[part] @ B.T).ravel().astype(int)
            z = (Z[part] @ B.T).ravel()
            kind = np.repeat(mat[part], k * k)
            u = (uv[part, :, 0] @ B.T).ravel()
            v = (uv[part, :, 1] @ B.T).ravel()
            c = np.empty((len(x), 4), np.float32)
            for m, pic in enumerate(P):
                on = kind == m
                if on.any():
                    c[on] = pic[
                        ((1 - v[on]) % 1 * pic.shape[0]).astype(int) % pic.shape[0],
                        (u[on] % 1 * pic.shape[1]).astype(int) % pic.shape[1],
                    ]
            ok = np.nonzero((c[:, 3] > 0.5) & (x >= 0) & (x < W) & (y >= 0) & (y < H))[0]
            at = y[ok] * W + x[ok]
            o = np.lexsort((z[ok], at))
            ok, at = ok[o], at[o]
            last = np.r_[at[1:] != at[:-1], True]
            ok, at = ok[last], at[last]  # the nearest of each place
            near = z[ok] > depth[at]
            ok, at = ok[near], at[near]
            depth[at] = z[ok]
            col[at] = c[ok, :3]
            who = part[ok // (k * k)]
            nor[at] = (N[who] * B[ok % (k * k)][..., None]).sum(1)
    cover = depth > -1e8
    depth = depth.reshape(H, W)
    cover = cover.reshape(H, W)
    # leaves that lie behind their neighbours get less light: how far behind the nearest ones within about a metre
    from scipy.ndimage import gaussian_filter, maximum_filter

    r = max(1, int(0.5 / (w1 - w0) * H))
    front = maximum_filter(np.where(cover, depth, -1e9), 2 * r + 1)
    front = np.where(front > -1e8, front, 0)
    m = (front != 0).astype(np.float32)
    front = gaussian_filter(front, r) / np.maximum(gaussian_filter(m, r), 1e-3)
    shade = 1 - SHADE * np.clip((front - depth) / 1.6, 0, 1)
    col = col.reshape(H, W, 3) * (shade * cover)[..., None]
    return col, cover, nor.reshape(H, W, 3), depth


def take(D, P, view):
    """one view of the quads of a tree -> premultiplied colour, cover and normals, a FINE x FINE raster per pixel"""
    A = VIEWS[view]
    w, h = UPRIGHT if view < 2 else FLAT
    W, H = (w - 2 * MARGIN) * FINE, (h - 2 * MARGIN) * FINE
    q = D['v_0'][D['q_0']] @ A.T
    col, cover, nor, _ = raster(q, D['uv_0'], D['no_0'] @ A.T, D['mat_0'], P, extent(D['v_0'], view), W, H)

    def pool(a):
        return a.reshape(H // FINE, FINE, W // FINE, FINE, -1).mean((1, 3))

    return pool(col), pool(cover.astype(np.float32)[..., None])[..., 0], pool(nor)


def one(i):
    sp, v = ORDER[i]
    D = dict(np.load(os.path.join(GEN, 'trees', f'{sp}_{v}.npz')))
    P = paints(sp)
    return i, [take(D, P, k) for k in range(3)]


def spread(a, cover):
    """fills the empty parts with what is next to them, so that no rim shows when the picture is seen small"""
    a = a * (cover[..., None] > 0)
    w = (cover > 0).astype(np.float32)
    _out, _done = a / 1, w.copy()
    levels = [(a, w)]
    while min(levels[-1][1].shape) > 2:
        p, q = levels[-1]
        h, k = (n // 2 * 2 for n in q.shape)

        def f(e):
            return e[:h, :k].reshape(h // 2, 2, k // 2, 2, -1).sum((1, 3))

        levels.append((f(p), f(q[..., None])[..., 0]))
    back = None
    for p, q in reversed(levels):
        here = p / np.maximum(q, 1e-6)[..., None]
        if back is not None:
            b = np.repeat(np.repeat(back, 2, 0), 2, 1)
            b = np.pad(b, ((0, q.shape[0] - b.shape[0]), (0, q.shape[1] - b.shape[1]), (0, 0)), 'edge')
            here = np.where(q[..., None] > 0, here, b)
        back = here
    return back


def make(force=False):
    """pictures of all trees for the farthest level, taken with Blender"""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context
    from PIL import Image

    out = [os.path.join(GEN, n) for n in NAMES]
    src = [
        os.path.join(ROOT, 'scripts', f) for f in ('tree_pictures.py', 'make_trees.py', 'tree_table.py', 'foliage.py')
    ]
    if not force and all(os.path.exists(o) and os.path.getmtime(o) >= max(map(os.path.getmtime, src)) for o in out):
        return
    rgba = np.zeros((SIZE[1], SIZE[0], 4), np.float32)
    nor = np.zeros((SIZE[1], SIZE[0], 3), np.float32)
    nor[..., 2] = 1
    for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
        os.environ.setdefault(k, '1')  # the trees are shared out, not the sums of one tree
    with ProcessPoolExecutor(max(1, min(4, os.cpu_count() or 1)), mp_context=get_context('spawn')) as ex:
        for i, views in ex.map(one, range(len(ORDER))):
            for k, (c, a, n) in enumerate(views):
                x, y, w, h = cell(i, k)
                m = MARGIN
                c, a, n = np.pad(c, ((m, m), (m, m), (0, 0))), np.pad(a, m), np.pad(n, ((m, m), (m, m), (0, 0)))
                rgba[y : y + h, x : x + w, :3] = srgb(spread(c / np.maximum(a, 1e-3)[..., None], a) * LIGHT)
                rgba[y : y + h, x : x + w, 3] = np.clip(a * 1.35, 0, 1)
                n = spread(n / np.maximum(a, 1e-3)[..., None], a)
                n[..., 2] = np.maximum(n[..., 2], 0.15)
                nor[y : y + h, x : x + w] = n / np.linalg.norm(n, axis=2, keepdims=True)
    for a, o, how in ((rgba, out[0], {}), (nor * 0.5 + 0.5, out[1], dict(quality=95, subsampling=0))):
        t = os.path.splitext(o)
        Image.fromarray((a * 255 + 0.5).astype(np.uint8)).save(t[0] + '.tmp' + t[1], **how)
        os.replace(t[0] + '.tmp' + t[1], o)
    print('tree pictures:', len(ORDER), 'trees', flush=True)


if __name__ == '__main__':
    make(True)
