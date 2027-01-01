"""Pictures of a plant from all sides, for the one that is drawn far away as a single card turned to the camera: GRID x GRID views from
the half sphere above the ground, in two atlases of the same layout,

    colour   red, green, blue (sRGB), and how much of the texel the plant covers
    normal   which way the surface faces, in the axes of the model (x, y up, z), and how far it lies in front of the middle of the ball

The ball that every view shows has its middle on the stem. The view (i, j) is the one from hemi-octahedral direction (direction());
its picture has `right` to the right and `up` upwards (axes()). Iris draws them (addons/iris_world/ground/tree_views.gd there) and works
with the same formulas: change both or none.

What is drawn here are the quads of scripts/make_trees.py, as scripts/tree_pictures.py does for its cards. make() takes those of all trees
of the kit library (textures/generated/tree_views/, called by scripts/make_textures.py); put() adds them to the package of a district.
"""

from __future__ import annotations

from typing import Any

import json
import os
import shutil

import numpy as np

from tree_pictures import LIGHT, ORDER, paints, raster, spread, srgb, uv

GRID = 8  # views along a side of the atlas
PIXELS = 128  # of a view
RIM = 0.05  # of the ball's radius that stays empty around it
TURN = np.array([[1.0, 0, 0], [0, 0, 1], [0, -1, 0]])  # z up -> y up, as glTF files have it

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(ROOT, 'textures', 'generated', 'tree_views')


def direction(i: float, j: float, grid: int = GRID) -> np.ndarray:
    """towards the eye, y up; the views at the border of the atlas are those from the horizon"""
    a, b = (2 * np.array([i, j], float) / (grid - 1)) - 1
    x, z = (a + b) / 2, (a - b) / 2
    d = np.array([x, max(1 - abs(x) - abs(z), 0.0), z])
    return d / np.linalg.norm(d)


def axes(d: np.ndarray) -> np.ndarray:
    """rows: right, up and towards the eye"""
    right = np.cross([0, 1.0, 0], d) if d[1] < 0.999 else np.array([1.0, 0, 0])
    right /= np.linalg.norm(right)
    return np.stack([right, np.cross(d, right), d])


def ball(v: np.ndarray) -> tuple[np.ndarray, float]:
    """the middle (on the stem's axis) and the radius of what the views show; v: points, y up"""
    lo, hi = max(float(v[:, 1].min()), 0.0), float(v[:, 1].max())
    c = np.array([0, (lo + hi) / 2, 0])
    return c, float(np.linalg.norm(np.maximum(v, [-1e9, 0, -1e9]) - c, axis=1).max()) * (1 + RIM)


def view(D: dict, P: list, c: np.ndarray, r: float, d: np.ndarray, px: int = PIXELS) -> np.ndarray:
    """one picture: px x px x 8 (colour, linear; cover; normal in the axes of the model; height over the middle / radius)"""
    A = axes(d)
    mid = A @ c
    fine = 3 if px >= 96 else 5
    q = D['v'][D['q']] @ TURN.T @ A.T - mid
    col, cover, nor, depth = raster(q, D['uv'], D['no'] @ TURN.T, D['mat'], P, (-r, -r, r, r), px * fine, px * fine)
    w = cover.reshape(px, fine, px, fine).mean((1, 3))

    def pool(a):
        return (a * cover[..., None]).reshape(px, fine, px, fine, -1).mean((1, 3)) / np.maximum(w, 1e-3)[..., None]

    return np.concatenate(
        [pool(col), w[..., None], pool(nor), pool(np.where(cover, depth, 0)[..., None] / r)], 2
    ).astype(np.float32)


def atlases(D: dict, P: list, grid: int = GRID, px: int = PIXELS) -> dict[str, Any]:
    """D: v, q (quads), uv, no, mat as scripts/make_trees.py writes them (z up); P: a picture per material (tree_pictures.picture).
    -> centre, radius, and the two atlases as bytes: colour and normal, each (grid * px)² x 4"""
    c, r = ball(D['v'] @ TURN.T)
    n = grid * px
    colour, normal = np.zeros((n, n, 4), np.uint8), np.zeros((n, n, 4), np.uint8)
    for j in range(grid):
        for i in range(grid):
            a = view(D, P, c, r, direction(i, j, grid), px)
            w = a[..., 3]
            full = spread(np.concatenate([a[..., :3], a[..., 4:]], 2) * w[..., None], w)
            no = full[..., 3:6] / np.maximum(np.linalg.norm(full[..., 3:6], axis=2, keepdims=True), 1e-6)
            at = np.s_[j * px : (j + 1) * px, i * px : (i + 1) * px]
            colour[at] = (
                np.concatenate([srgb(full[..., :3] * LIGHT), np.clip(w * 1.35, 0, 1)[..., None]], 2) * 255 + 0.5
            ).astype(np.uint8)
            normal[at] = (np.clip(np.concatenate([no, full[..., 6:]], 2) * 0.5 + 0.5, 0, 1) * 255 + 0.5).astype(
                np.uint8
            )
    return {'centre': c, 'radius': r, 'colour': colour, 'normal': normal}


def save(a: dict[str, Any], path: str) -> None:
    """the two atlases as four JPEGs, path_colour.jpg, _cover, _normal and _height: a tenth of two PNGs (the tiler joins them)"""
    from PIL import Image

    for what, key, part, quality in (
        ('colour', 'colour', np.s_[..., :3], 88),
        ('cover', 'colour', np.s_[..., 3], 84),
        ('normal', 'normal', np.s_[..., :3], 86),
        ('height', 'normal', np.s_[..., 3], 84),
    ):
        Image.fromarray(a[key][part]).save(f'{path}_{what}.jpg', quality=quality)


def one(i: int) -> dict[str, Any]:
    """takes the pictures of a tree of tree_pictures.ORDER -> its entry in views.json. `at`: the middle of its first picture in
    tree_far.png (v upwards), by which the tree on a card is known"""
    sp, v = ORDER[i]
    z = np.load(os.path.join(ROOT, 'textures', 'generated', 'trees', f'{sp}_{v}.npz'))
    D = {k: z[f'{k}_0'] for k in ('v', 'q', 'uv', 'no', 'mat')}
    D = {k: a if k == 'v' else a[D['v'][D['q']][..., 2].max(1) > 0.05] for k, a in D.items()}  # (not the roots)
    a = atlases(D, paints(sp))
    save(a, os.path.join(DIR, f'{sp}_{v}'))
    u0, v0, u1, v1 = uv(i, 0)
    return {
        'name': f'{sp}_{v}',
        'at': [round((u0 + u1) / 2, 5), round((v0 + v1) / 2, 5)],
        'centre': [round(float(x), 4) for x in a['centre']],
        'radius': round(float(a['radius']), 4),
    }


def make(force: bool = False) -> None:
    """the pictures of all trees from all sides"""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    out = os.path.join(DIR, 'views.json')
    names = ('tree_views.py', 'tree_pictures.py', 'make_trees.py', 'tree_table.py', 'foliage.py')
    newest = max(os.path.getmtime(os.path.join(ROOT, 'scripts', f)) for f in names)
    if not force and os.path.exists(out) and os.path.getmtime(out) >= newest:
        return
    os.makedirs(DIR, exist_ok=True)
    for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'):
        os.environ.setdefault(k, '1')
    with ProcessPoolExecutor(max(1, min(4, os.cpu_count() or 1)), mp_context=get_context('spawn')) as ex:
        trees = list(ex.map(one, range(len(ORDER))))
    with open(out, 'w', encoding='utf-8') as f:
        json.dump({'grid': GRID, 'trees': trees}, f, indent=1)
    print('trees from all sides:', len(trees))


def put(package: str) -> None:
    """a copy of them for a package: tree_views/"""
    shutil.copytree(DIR, os.path.join(package, 'tree_views'), dirs_exist_ok=True)
