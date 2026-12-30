"""Composed pavements (venv python). A scanned tile repeated every metre or two is what makes a street look
fake, so these are laid stone by stone instead: every stone gets its own random crop, rotation, tint, wear and
tilt from the Poly Haven granite / limestone scans, over a large tile (8 x 8 m at 4096 px, 2 mm/px).

  pave_fan      granite setts in segmental arcs (cola de pavo), worn lighter in the middle of each stone
  pave_slabs    big granite slabs in running bond with random lengths, a few replaced or cracked
  pave_mosaic   calcada: small limestone / basalt cubes drawing interlocking waves
  pave_brick    clay pavers in herringbone
  pave_tiles    20 cm hydraulic sidewalk tiles with studs, patched with newer ones
  leaves.png, stain_<n>.png   RGBA ground decals (fallen leaves, oil / gum stains, dust)

Each one writes textures/<name>_{diff,rough,nor}.jpg. Called by scripts/make_textures.py.
"""

import math, os, random
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

SIZE_M = 8.0


def _scan(root, name, S=2048):
    a = (
        np.asarray(
            Image.open(os.path.join(root, 'textures', f'{name}_diff.jpg')).convert('RGB').resize((S, S)), np.float32
        )
        / 255
    )
    a = a / a.mean((0, 1), keepdims=True)  # only the relief of the colour, the tint is ours
    return a * 0.35 + a.mean(-1, keepdims=True) * 0.65


def _lowfreq(S, cells, seed):
    g = np.random.default_rng(seed).random((cells, cells)).astype(np.float32)
    return ndimage.zoom(np.pad(g, 2, mode='wrap'), S / cells, order=3, mode='grid-wrap', grid_mode=True)[
        int(2 * S / cells) :, int(2 * S / cells) :
    ][:S, :S]


def compose(
    root,
    name,
    ids,
    tint_of,
    scans,
    joint_px,
    joint_col,
    seed,
    relief=3.0,
    round_px=14,
    rough=(0.55, 0.8),
    wear=0.25,
    tilt=1.6,
    extra=None,
):
    """ids: S x S int map of stones (tileable). tint_of(rng, n) -> (n, 3) linear-ish sRGB tint of every stone"""
    S = ids.shape[0]
    n = int(ids.max()) + 1
    rng = np.random.default_rng(seed)
    # distance to the joints, wrapped
    edge = np.zeros((S, S), bool)
    for ax in (0, 1):
        edge |= ids != np.roll(ids, 1, ax)
        edge |= ids != np.roll(ids, -1, ax)
    P = 64
    dist = ndimage.distance_transform_edt(~np.pad(edge, P, mode='wrap'))[P:-P, P:-P].astype(np.float32)
    dist += (_lowfreq(S, 256, seed + 1) - 0.5) * joint_px * 1.1  # chipped edges
    # random crop of a scan for every stone
    yy, xx = np.mgrid[0:S, 0:S]
    ox, oy = rng.integers(0, 2048, n), rng.integers(0, 2048, n)
    flip = rng.random(n) < 0.5
    which = rng.integers(0, len(scans), n)
    fx, wid = flip[ids], which[ids]
    sx = np.where(fx, yy, xx) + ox[ids]
    sy = np.where(fx, xx, yy) + oy[ids]
    col = np.zeros((S, S, 3), np.float32)
    for k, sc in enumerate(scans):
        m = wid == k
        col[m] = sc[sy[m] % 2048, sx[m] % 2048]
    col = 1 + (col - 1) * 0.8
    col *= tint_of(rng, n).astype(np.float32)[ids]
    stone = np.clip((dist - joint_px) / 2.0, 0, 1)
    dome = np.clip((dist - joint_px) / round_px, 0, 1)
    dome = 1 - (1 - dome) ** 2
    macro = _lowfreq(S, 7, seed + 2) * 0.6 + _lowfreq(S, 23, seed + 3) * 0.4  # traffic wear and dirt, metres wide
    col *= (1 - wear * 0.5 + wear * macro)[..., None]
    col *= (0.80 + 0.20 * dome)[..., None]  # dirt collects at the edges
    jc = np.array(joint_col, np.float32) * (0.8 + 0.4 * _lowfreq(S, 300, seed + 4))[..., None]
    col = jc * (1 - stone[..., None]) + col * stone[..., None]
    lum = col.mean(-1)
    H = dome * relief + (lum - ndimage.gaussian_filter(lum, 4, mode='wrap')) * 5.0 * stone
    if extra is not None:
        H = H + extra * stone
        col *= (0.93 + 0.07 * extra / extra.max())[..., None]
    tx, ty = rng.normal(0, tilt / 100, n)[ids], rng.normal(0, tilt / 100, n)[ids]
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 + tx * stone
    gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5 + ty * stone
    N = np.stack([-gx, gy, np.ones_like(gx)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    R = rough[0] + (rough[1] - rough[0]) * (1 - macro) + rng.normal(0, 0.05, n)[ids]
    R = R * stone + 0.95 * (1 - stone)
    d = os.path.join(root, 'textures')
    for key, a in (('diff', col), ('rough', R), ('nor', N * 0.5 + 0.5)):
        Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(
            os.path.join(d, f'{name}_{key}.jpg'), quality=91
        )
    print(name, n, 'stones')


def _relabel(ids):
    _u, inv = np.unique(ids, return_inverse=True)
    return inv.reshape(ids.shape).astype(np.int32)


def ids_fan(S):
    """segmental arcs: columns 1 m wide, the arcs of neighbouring columns interlock"""
    px = S / SIZE_M
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / px
    W = 1.0
    col = np.floor(x / W)
    u = x / W - col - 0.5
    R = 0.72
    arc = y + np.sqrt(np.maximum(R * R - (u * W) ** 2, 0)) - R  # rows bent into arcs
    row = np.floor(arc / 0.1 + 1e-4)
    th = np.arcsin(np.clip(u * W / R, -1, 1))
    k = 11
    s = (th / (2 * math.asin(0.5 * W / R)) + 0.5) * k + (row % 2) * 0.5
    row = row % int(round(SIZE_M / 0.1))
    return _relabel((col * 2000 + row) * 40 + np.floor(s))


def ids_slabs(S, seed=3):
    """which slab each pixel belongs to"""
    rnd = random.Random(seed)
    px = S / SIZE_M
    ids = np.zeros((S, S), np.int32)
    n = 0
    y = 0.0
    hs = []
    while y < SIZE_M - 0.3:
        h = rnd.choice((0.4, 0.4, 0.5, 0.6))
        h = min(h, SIZE_M - y)
        if SIZE_M - y - h < 0.3:
            h = SIZE_M - y
        hs.append(h)
        y += h
    y = 0.0
    for h in hs:
        x, off, cuts = 0.0, rnd.uniform(0, 0.9), []
        while x < SIZE_M - 0.45:
            cuts.append(x)
            x += rnd.choice((0.6, 0.8, 0.9, 1.0, 1.2))
        if SIZE_M - cuts[-1] < 0.4:
            cuts.pop()
        y0, y1 = int(round(y * px)), int(round((y + h) * px))
        xs = (np.arange(S) / px - off) % SIZE_M
        ids[y0:y1] = n + np.searchsorted(np.array(cuts), xs, side='right') - 1
        n += len(cuts)
        y += h
    return ids


def ids_cubes(S, c=0.0625):
    """hand-cut cubes: a jittered grid turned into Voronoi cells"""
    n = int(round(SIZE_M / c))
    rng = np.random.default_rng(8)
    gy, gx = np.mgrid[0:n, 0:n].astype(np.float32)
    px = S / n
    py = (gy + 0.5 + rng.uniform(-0.17, 0.17, (n, n))) * px
    pxx = (gx + 0.5 + (gy % 2) * 0.5 + rng.uniform(-0.17, 0.17, (n, n))) * px
    pts = np.stack([py.ravel(), pxx.ravel()], -1)
    from scipy.spatial import cKDTree

    tree = cKDTree(pts % S, boxsize=S)
    y, x = np.mgrid[0:S, 0:S]
    _, i = tree.query(np.stack([y.ravel() + 0.5, x.ravel() + 0.5], -1).astype(np.float32), workers=-1)
    return i.reshape(S, S).astype(np.int32), pts % S / S * SIZE_M


def ids_herringbone(S, a=0.1):
    """2:1 pavers (a x 2a), 90 degree herringbone, period 4a"""
    px = S / SIZE_M
    n = int(round(SIZE_M / a))
    y, x = np.mgrid[0:S, 0:S]
    i, j = np.minimum((x / px / a).astype(int), n - 1), np.minimum((y / px / a).astype(int), n - 1)
    k = (i - j) % 4
    hi = np.where(k == 1, (i - 1) % n, i)
    hj = np.where(k == 2, (j - 1) % n, j)  # k 0 + 1: horizontal pair, 3 + 2: vertical pair
    return _relabel(hj * n + hi)


def ids_tiles(S, a=0.2):
    """square hydraulic tiles"""
    k = np.minimum((np.arange(S) * SIZE_M / S / a).astype(int), int(round(SIZE_M / a)) - 1)
    return (k[:, None] * (k.max() + 1) + k[None]).astype(np.int32)


def grey(lo, hi, warm=(1.02, 1.0, 0.96), var=0.02):
    def f(rng, n):
        b = rng.uniform(lo, hi, n)[:, None]
        return b * np.array(warm) * (1 + rng.normal(0, var, (n, 3)))

    return f


def make_paving(root, S=4096):
    """the pavements: setts, slabs, mosaic, brick, granite"""
    gran = [_scan(root, 'granite_tile'), _scan(root, 'granite_wall')]
    lime = [_scan(root, 'concrete_floor_02')]
    slab = lime

    def fan_tint(rng, n):
        t = grey(0.42, 0.64)(rng, n)
        pink = rng.random(n) < 0.16
        t[pink] *= np.array([1.10, 0.96, 0.88])
        dark = rng.random(n) < 0.10
        t[dark] *= 0.72
        return t

    compose(root, 'pave_fan', ids_fan(S), fan_tint, gran, 2.6, (0.25, 0.22, 0.18), 11, relief=5.0, round_px=17)

    def slab_tint(rng, n):
        t = grey(0.50, 0.62, (1.02, 1.0, 0.95), 0.012)(rng, n)
        new = rng.random(n) < 0.07
        t[new] *= 1.15
        old = rng.random(n) < 0.10
        t[old] *= np.array([0.80, 0.80, 0.82])
        return t

    compose(
        root,
        'pave_slabs',
        ids_slabs(S),
        slab_tint,
        slab,
        2.0,
        (0.27, 0.25, 0.22),
        21,
        relief=2.2,
        round_px=7,
        rough=(0.42, 0.72),
        tilt=0.9,
    )

    ids, c = ids_cubes(S)
    phase = c[:, 1] / 2.0 * 2 * math.pi
    wave = (c[:, 0] / 1.0 + 0.30 * np.sin(phase)) % 1.0
    black = wave < 0.36
    black |= np.abs((c[:, 1] % 1.0) - 0.5) + np.abs(wave - 0.68) < 0.11  # diamonds between the waves

    def mos(rng, n):
        t = grey(0.62, 0.80, (1.02, 1.0, 0.94))(rng, n)
        t[black] = grey(0.15, 0.25, (0.98, 1.0, 1.04))(rng, n)[black]
        return t

    compose(
        root,
        'pave_mosaic',
        ids,
        mos,
        lime,
        1.6,
        (0.34, 0.31, 0.26),
        31,
        relief=3.0,
        round_px=9,
        rough=(0.38, 0.66),
        tilt=2.2,
    )

    def clay(rng, n):
        b = rng.uniform(0.72, 1.1, n)[:, None]
        k = rng.random((n, 1))
        return b * (np.array([0.47, 0.30, 0.23]) * k + np.array([0.56, 0.42, 0.32]) * (1 - k))

    compose(
        root,
        'pave_brick',
        ids_herringbone(S),
        clay,
        lime,
        1.8,
        (0.36, 0.30, 0.24),
        41,
        relief=2.6,
        round_px=8,
        tilt=1.6,
    )

    def panot(rng, n):  # sidewalk tiles, with patches of newer ones
        k = int(round(math.sqrt(n)))
        t = grey(0.47, 0.55, (1.03, 1.0, 0.94), 0.010)(rng, n)
        for _ in range(9):
            i, j, a, b = rng.integers(0, k), rng.integers(0, k), rng.integers(2, 8), rng.integers(2, 8)
            m = np.zeros((k, k), bool)
            m[np.ix_(np.arange(i, i + a) % k, np.arange(j, j + b) % k)] = True
            t[m.ravel()] *= rng.choice([0.86, 1.10, 1.14])
        t[rng.random(n) < 0.03] *= 0.80
        return t

    q = (np.arange(S) * SIZE_M / S / 0.2 % 1.0) * 2 % 1.0 - 0.5  # four round studs on every tile
    stud = np.clip((0.30 - np.hypot(q[:, None], q[None])) / 0.06, 0, 1)
    compose(
        root,
        'pave_tiles',
        ids_tiles(S),
        panot,
        lime,
        1.4,
        (0.30, 0.28, 0.25),
        51,
        relief=1.8,
        round_px=5,
        tilt=0.8,
        extra=stud * 2.2,
    )


def make_ground_decals(root, S=1024):
    """leaves, stains and other loose things on the ground"""
    gen = os.path.join(root, 'textures', 'generated')
    rnd = random.Random(5)
    im = Image.new('RGBA', (S, S), (110, 78, 36, 0))
    d = ImageDraw.Draw(im)
    for _ in range(170):  # plane-tree leaves, denser towards the middle
        r = abs(rnd.gauss(0, 0.21)) * S
        q = rnd.uniform(0, 6.28)
        cx, cy, s, ph = S / 2 + r * math.cos(q), S / 2 + r * math.sin(q), rnd.uniform(11, 24), rnd.uniform(0, 6.28)
        c = rnd.choice([(142, 96, 40), (116, 72, 34), (164, 124, 52), (92, 84, 40), (128, 62, 30)])
        pts = []
        for i in range(30):
            t = i * math.tau / 30
            rr = s * (0.55 + 0.45 * abs(math.cos(2.5 * t)) ** 0.8)
            pts.append((cx + rr * math.cos(t + ph), cy + rr * math.sin(t + ph) * 0.85))
        d.polygon(pts, fill=c + (255,))
        d.line([(cx, cy), pts[0]], fill=tuple(int(v * 0.65) for v in c) + (255,), width=2)
    im.save(os.path.join(gen, 'leaves.png'))
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S - 0.5
    r = np.hypot(x, y)
    for i in range(3):
        n = _lowfreq(S, 6, 50 + i) * 0.6 + _lowfreq(S, 19, 60 + i) * 0.4
        a = np.clip((n - 0.36 - (r * 1.75) ** 2 * 0.9) * 3.2, 0, 1) * [0.42, 0.5, 0.34][i]
        if i == 1:  # drops and chewing gum around the stain
            for _ in range(60):
                cx, cy, q = rnd.uniform(-0.44, 0.44), rnd.uniform(-0.44, 0.44), rnd.uniform(0.004, 0.013)
                a = np.maximum(a, np.clip((q - np.hypot(x - cx, y - cy)) * 260, 0, 1) * 0.6)
        o = np.zeros((S, S, 4), np.float32)
        o[..., :3] = [(0.10, 0.09, 0.08), (0.08, 0.075, 0.07), (0.22, 0.17, 0.11)][i]
        o[..., 3] = a
        Image.fromarray((o * 255).astype(np.uint8)).save(os.path.join(gen, f'stain_{i}.png'))
    print('ground decals: 4')


def make_all(root):
    make_paving(root)
    make_ground_decals(root)


if __name__ == '__main__':
    make_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
