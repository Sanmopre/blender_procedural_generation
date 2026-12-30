"""Textures for the styles beyond the Spanish old town (CC0, made from the Poly Haven scans or drawn here). Called by
scripts/make_textures.py.

  pave_lawn / sand / wet / gravel / soil   8 m grounds: many crops of one scan blended without visible repeats
  pave_concrete / plaza / cobble                  8 m pavements laid stone by stone (see paving_textures.compose)
  office_<n>.jpg     what is seen through the curtain wall of an office floor (one image per 3 m module)
  stained_<n>.jpg    church windows; clock.png  clock face
  water_nor.jpg      small waves
"""

import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from paving_textures import _lowfreq, _scan, compose, grey


def _load(root, name, key, S=2048):
    p = os.path.join(root, 'textures', f'{name}_{key}.jpg')
    return np.asarray(Image.open(p).convert('RGB' if key != 'rough' else 'L').resize((S, S)), np.uint8)


def quilt(root, out, src, S=4096, crop=1536, seed=1, tint=(1, 1, 1), macro=0.16, grade=None):
    """lays random crops of a scan over each other with soft, noisy edges; the result tiles"""
    rng = np.random.default_rng(seed)
    n = 1 + S // (crop // 2)
    y, x = np.mgrid[0:crop, 0:crop].astype(np.float32) / crop - 0.5
    r = np.maximum(np.abs(x), np.abs(y))
    res = {}
    plan = [
        (
            int((i + rng.uniform(-0.3, 0.3)) * S / n) % S,
            int((j + rng.uniform(-0.3, 0.3)) * S / n) % S,
            rng.integers(0, 2048, 2),
            rng.integers(6),
        )
        for i in range(n)
        for j in range(n)
    ]
    masks = [
        np.clip((0.47 - r + (_lowfreq(crop, 9, seed + 40 + k) - 0.5) * 0.22) * 9, 0, 1)[..., None] for k in range(6)
    ]
    for key in ('diff', 'nor', 'rough'):
        a = _load(root, src, key)
        a = a if a.ndim == 3 else a[..., None]
        O = np.take(np.take(a, np.arange(S) % 2048, 0), np.arange(S) % 2048, 1).astype(np.float32)
        for py, px, (oy, ox), k in plan:
            iy, ix = (np.arange(crop) + py) % S, (np.arange(crop) + px) % S
            c = a[np.ix_((np.arange(crop) + oy) % 2048, (np.arange(crop) + ox) % 2048)].astype(np.float32)
            m = masks[k]
            g = np.ix_(iy, ix)
            O[g] = O[g] * (1 - m) + c * m
        res[key] = O
    c = res['diff'] / 255
    c *= (1 - macro / 2 + macro * (_lowfreq(S, 5, seed + 2) * 0.6 + _lowfreq(S, 17, seed + 3) * 0.4))[..., None]
    c = grade(c, S) if grade else c * np.array(tint, np.float32)
    d = os.path.join(root, 'textures')
    for key, a in (('diff', c * 255), ('nor', res['nor']), ('rough', res['rough'][..., 0])):
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(d, f'{out}_{key}.jpg'), quality=90)
    print(out)


def _lawn(c, S):
    """fresh grass: keeps the blades of the scan, replaces its autumn colours"""
    l = c.mean(-1)
    l = l / l.mean()
    f = _lowfreq(S, 6, 91) * 0.6 + _lowfreq(S, 40, 92) * 0.4
    a, b = np.array([0.215, 0.315, 0.095], np.float32), np.array([0.345, 0.40, 0.145], np.float32)
    return (a + (b - a) * f[..., None]) * (l**1.15)[..., None]


def ids_cobble(S, c=0.135, seed=8, squash=1.0):
    """fieldstones: a strongly jittered grid turned into rounded Voronoi cells"""
    from scipy.spatial import cKDTree

    n = int(round(8.0 / c))
    rng = np.random.default_rng(seed)
    gy, gx = np.mgrid[0:n, 0:n].astype(np.float32)
    px = S / n
    pts = (
        np.stack(
            [
                ((gy + 0.5 + rng.uniform(-0.27, 0.27, (n, n))) * px).ravel(),
                ((gx + 0.5 + (gy % 2) * 0.5 + rng.uniform(-0.3, 0.3, (n, n))) * px).ravel(),
            ],
            -1,
        )
        % S
    )
    y, x = np.mgrid[0:S, 0:S]
    _, i = cKDTree(pts, boxsize=S).query(
        np.stack([y.ravel() + 0.5, x.ravel() + 0.5], -1).astype(np.float32), workers=-1
    )
    return i.reshape(S, S).astype(np.int32)


def ids_grid(S, a, b):
    k, l = (
        np.minimum((np.arange(S) * 8 / S / a).astype(int), round(8 / a) - 1),
        np.minimum((np.arange(S) * 8 / S / b).astype(int), round(8 / b) - 1),
    )
    return (l[:, None] * (k.max() + 1) + k[None]).astype(np.int32)


def grounds(root, S=4096):
    """lawn, sand, gravel, earth and field, without visible repetition"""
    quilt(root, 'pave_lawn', 'leafy_grass', seed=3, grade=_lawn, macro=0.22)
    quilt(root, 'pave_sand', 'dense_sand', seed=5, tint=(1.62, 1.48, 1.22), macro=0.10)
    quilt(root, 'pave_wet', 'damp_beach_sand', seed=6, tint=(1.12, 1.05, 0.92), macro=0.18)
    quilt(root, 'pave_gravel', 'gravel_floor_02', seed=7, tint=(0.86, 0.80, 0.70), macro=0.26)
    quilt(root, 'pave_soil', 'farm_soil', seed=9, macro=0.25)
    con = [_scan(root, 'brushed_concrete')]

    def yard(rng, n):
        t = grey(0.50, 0.57, (1.02, 1.0, 0.95), 0.008)(rng, n)
        t[rng.random(n) < 0.12] *= 0.86
        return t

    compose(
        root,
        'pave_concrete',
        ids_grid(S, 4.0, 2.6667),
        yard,
        con,
        3.0,
        (0.16, 0.15, 0.14),
        61,
        relief=1.4,
        round_px=6,
        rough=(0.7, 0.9),
        tilt=0.3,
        wear=0.5,
    )

    def plaza(rng, n):
        t = grey(0.55, 0.68, (1.0, 1.0, 0.985), 0.008)(rng, n)
        d = rng.random(n) < 0.22
        t[d] *= 0.74
        return t

    compose(
        root,
        'pave_plaza',
        ids_grid(S, 1.0, 0.5),
        plaza,
        [_scan(root, 'granite_tile')],
        1.6,
        (0.24, 0.24, 0.23),
        62,
        relief=1.4,
        round_px=5,
        rough=(0.34, 0.55),
        tilt=0.4,
        wear=0.2,
    )

    def field(rng, n):
        t = grey(0.34, 0.62, (1.04, 1.0, 0.92), 0.035)(rng, n)
        q = rng.random(n) < 0.2
        t[q] *= np.array([1.12, 0.96, 0.82])
        return t

    compose(
        root,
        'pave_cobble',
        ids_cobble(S),
        field,
        [_scan(root, 'granite_wall'), _scan(root, 'granite_tile')],
        4.2,
        (0.22, 0.21, 0.13),
        63,
        relief=8.0,
        round_px=26,
        rough=(0.6, 0.85),
        tilt=2.5,
        wear=0.35,
    )


def offices(gen, h=640, w=512):
    """rooms of offices behind glass"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    _u, v = x / w, y / h
    for i in range(6):
        rnd = random.Random(500 + i)
        im = Image.new('RGB', (w, h), (20, 26, 32))
        d = ImageDraw.Draw(im)
        hz = int(h * 0.40)  # ceiling with rows of light panels, floor, back wall
        d.polygon([(0, 0), (w, 0), (int(w * 0.8), hz), (int(w * 0.2), hz)], fill=(52, 58, 62))
        d.rectangle([int(w * 0.2), hz, int(w * 0.8), int(h * 0.68)], fill=(38, 45, 50))
        d.polygon([(0, h), (w, h), (int(w * 0.8), int(h * 0.68)), (int(w * 0.2), int(h * 0.68))], fill=(24, 26, 28))
        lit = i in (1, 3, 4)
        for r in range(4):
            q = 1 - 0.24 * (r + 1) + 0.10
            for k in (-1, 0, 1):
                cx = w / 2 + k * w * 0.30 * q
                yy = hz * (1 - q)
                d.polygon(
                    [(cx - 42 * q, yy), (cx + 42 * q, yy), (cx + 37 * q, yy + 18 * q), (cx - 37 * q, yy + 18 * q)],
                    fill=(236, 232, 214) if lit else (78, 84, 88),
                )
        for _ in range(5):  # desks, screens, people
            cx = rnd.randint(40, w - 40)
            b = rnd.randint(int(h * 0.72), int(h * 0.86))
            s = (b - h * 0.5) / (h * 0.36)
            d.rectangle([cx - 70 * s, b - 46 * s, cx + 70 * s, b - 38 * s], fill=(70, 64, 56))
            d.rectangle(
                [cx - 18 * s, b - 84 * s, cx + 22 * s, b - 52 * s],
                fill=(64, 92, 120) if rnd.random() < 0.6 else (14, 16, 18),
            )
            if rnd.random() < 0.6:
                d.ellipse([cx + 34 * s, b - 104 * s, cx + 56 * s, b - 78 * s], fill=(74, 56, 46))
                d.rectangle(
                    [cx + 26 * s, b - 80 * s, cx + 64 * s, b - 36 * s],
                    fill=rnd.choice([(40, 48, 66), (80, 82, 86), (60, 40, 40)]),
                )
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
        if i in (2, 5):  # roller blind, partly down
            k = 0.42 if i == 2 else 0.72
            a = np.where(
                (v < k)[..., None],
                np.array([0.46, 0.47, 0.46], np.float32) * (0.92 + 0.08 * np.sin(v * 300))[..., None],
                a * 0.8,
            )
        a = a * (0.62 + 0.3 * (1 - v))[..., None] + np.array([0.03, 0.055, 0.075], np.float32)
        Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(
            os.path.join(gen, f'office_{i}.jpg'), quality=90
        )
    for i in range(3):  # leaded church windows
        rnd = random.Random(700 + i)
        im = Image.new('RGB', (384, 1024), (18, 18, 20))
        d = ImageDraw.Draw(im)
        pal = [
            [(120, 24, 30), (28, 60, 130), (190, 140, 40), (36, 96, 70)],
            [(26, 50, 118), (60, 110, 160), (200, 170, 90), (110, 30, 50)],
            [(40, 90, 60), (180, 120, 40), (120, 30, 36), (50, 70, 130)],
        ][i]
        for r in range(26):
            for c in range(8):
                x0, y0 = c * 48 + (r % 2) * 24 - 24, r * 40
                col = rnd.choice(pal)
                f = rnd.uniform(0.5, 1.05)
                d.polygon(
                    [(x0 + 24, y0 - 18), (x0 + 45, y0 + 20), (x0 + 24, y0 + 58), (x0 + 3, y0 + 20)],
                    fill=tuple(int(q * f) for q in col),
                )
        for cy in (250, 560, 840):
            d.ellipse([192 - 92, cy - 92, 192 + 92, cy + 92], fill=(16, 16, 18))
            d.ellipse([192 - 80, cy - 80, 192 + 80, cy + 80], fill=pal[1])
            for k in range(8):
                q = k * math.pi / 4
                d.ellipse(
                    [
                        192 + 48 * math.cos(q) - 22,
                        cy + 48 * math.sin(q) - 22,
                        192 + 48 * math.cos(q) + 22,
                        cy + 48 * math.sin(q) + 22,
                    ],
                    fill=pal[k % 2 * 2],
                )
            d.ellipse([170, cy - 22, 214, cy + 22], fill=(214, 180, 84))
        im.save(os.path.join(gen, f'stained_{i}.jpg'), quality=90)
    im = Image.new('RGB', (512, 512), (232, 226, 208))
    d = ImageDraw.Draw(im)
    d.ellipse([6, 6, 506, 506], outline=(20, 20, 24), width=16)
    for k in range(60):
        a = k * math.tau / 60
        r0 = 190 if k % 5 == 0 else 214
        d.line(
            [(256 + r0 * math.cos(a), 256 + r0 * math.sin(a)), (256 + 226 * math.cos(a), 256 + 226 * math.sin(a))],
            fill=(20, 20, 24),
            width=16 if k % 5 == 0 else 4,
        )
    for a, l, q in ((-math.pi / 2 - 0.9, 130, 18), (-math.pi / 2 + 0.95, 190, 11)):
        d.line([(256, 256), (256 + l * math.cos(a), 256 + l * math.sin(a))], fill=(20, 20, 24), width=q)
    im.save(os.path.join(gen, 'clock.jpg'), quality=92)


def sea(gen):
    """waves of the sea as bumps"""
    S = 1024
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S * math.tau
    h = np.zeros((S, S), np.float32)
    rng = np.random.default_rng(4)
    for _ in range(46):  # sea: a sum of tiling waves, most of them running ashore
        ky = rng.integers(2, 22)
        kx = int(round(rng.normal(0, ky * 0.45)))
        k = math.hypot(kx, ky)
        h += np.sin(kx * x + ky * y + rng.uniform(0, 6.3)) / k**1.15
    gy, gx = np.gradient(h)
    N = np.stack([-gx * 26, gy * 26, np.ones_like(h)], -1)
    N /= np.linalg.norm(N, axis=-1, keepdims=True)
    Image.fromarray(((N * 0.5 + 0.5) * 255).astype(np.uint8)).save(
        os.path.join(os.path.dirname(gen), 'water_nor.jpg'), quality=93
    )


def slate(root):
    """the slate scan has a ridge along its top edge, which would show as a stripe on every repeat: keep 26 whole courses"""
    d = os.path.join(root, 'textures')
    for key in ('diff', 'nor', 'rough'):
        im = Image.open(os.path.join(d, f'roof_slates_03_{key}.jpg'))
        q = im.size[1] / 2048
        im.crop((0, round(138 * q), im.size[0], round(1977 * q))).resize(im.size, Image.LANCZOS).save(
            os.path.join(d, f'slate_clean_{key}.jpg'), quality=92
        )
    print('slate_clean')


def make_all(root, force=False):
    gen = os.path.join(root, 'textures', 'generated')
    if force or not os.path.exists(os.path.join(gen, 'office_5.jpg')):
        offices(gen)
    if force or not os.path.exists(os.path.join(root, 'textures', 'water_nor.jpg')):
        sea(gen)
    if force or not os.path.exists(os.path.join(root, 'textures', 'pave_cobble_nor.jpg')):
        grounds(root)
    if force or not os.path.exists(os.path.join(root, 'textures', 'slate_clean_rough.jpg')):
        slate(root)
