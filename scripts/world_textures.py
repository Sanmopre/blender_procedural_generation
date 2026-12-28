"""Textures for the styles beyond the Spanish old town (CC0, made from the Poly Haven scans or drawn here). Called by
scripts/make_textures.py.

  pave_lawn / sand / wet / gravel / road / soil   8 m grounds: many crops of one scan blended without visible repeats
  pave_concrete / plaza / cobble                  8 m pavements laid stone by stone (see paving_textures.compose)
  office_<n>.jpg     what is seen through the curtain wall of an office floor (one image per 3 m module)
  stained_<n>.jpg    church windows; clock.png  clock face
  foliage_oak / birch / fir / palm / olive .png   leaf clusters; water_nor.jpg  small waves
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage
from paving_textures import _lowfreq, _relabel, _scan, compose, grey, ids_slabs


def _load(root, name, key, S=2048):
    p = os.path.join(root, 'textures', f'{name}_{key}.jpg')
    return np.asarray(Image.open(p).convert('RGB' if key != 'rough' else 'L').resize((S, S)), np.uint8)


def quilt(root, out, src, S=4096, crop=1536, seed=1, tint=(1, 1, 1), macro=.16, grade=None):
    """lays random crops of a scan over each other with soft, noisy edges; the result tiles"""
    rng = np.random.default_rng(seed)
    n = 1 + S // (crop // 2)
    y, x = np.mgrid[0:crop, 0:crop].astype(np.float32) / crop - .5
    r = np.maximum(np.abs(x), np.abs(y))
    res = {}
    plan = [(int((i + rng.uniform(-.3, .3)) * S / n) % S, int((j + rng.uniform(-.3, .3)) * S / n) % S, rng.integers(0, 2048, 2), rng.integers(6)) for i in range(n) for j in range(n)]
    masks = [np.clip((.47 - r + (_lowfreq(crop, 9, seed + 40 + k) - .5) * .22) * 9, 0, 1)[..., None] for k in range(6)]
    for key in ('diff', 'nor', 'rough'):
        a = _load(root, src, key); a = a if a.ndim == 3 else a[..., None]
        O = np.take(np.take(a, np.arange(S) % 2048, 0), np.arange(S) % 2048, 1).astype(np.float32)
        for py, px, (oy, ox), k in plan:
            iy, ix = (np.arange(crop) + py) % S, (np.arange(crop) + px) % S
            c = a[np.ix_((np.arange(crop) + oy) % 2048, (np.arange(crop) + ox) % 2048)].astype(np.float32)
            m = masks[k]; g = np.ix_(iy, ix)
            O[g] = O[g] * (1 - m) + c * m
        res[key] = O
    c = res['diff'] / 255
    c *= (1 - macro / 2 + macro * (_lowfreq(S, 5, seed + 2) * .6 + _lowfreq(S, 17, seed + 3) * .4))[..., None]
    c = grade(c, S) if grade else c * np.array(tint, np.float32)
    d = os.path.join(root, 'textures')
    for key, a in (('diff', c * 255), ('nor', res['nor']), ('rough', res['rough'][..., 0])):
        Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(os.path.join(d, f'{out}_{key}.jpg'), quality=90)
    print(out)


def _lawn(c, S):
    """fresh grass: keeps the blades of the scan, replaces its autumn colours"""
    l = c.mean(-1); l = l / l.mean()
    f = _lowfreq(S, 6, 91) * .6 + _lowfreq(S, 40, 92) * .4
    a, b = np.array([.215, .315, .095], np.float32), np.array([.345, .40, .145], np.float32)
    return (a + (b - a) * f[..., None]) * (l ** 1.15)[..., None]


def ids_cobble(S, c=.135, seed=8, squash=1.0):
    """fieldstones: a strongly jittered grid turned into rounded Voronoi cells"""
    from scipy.spatial import cKDTree
    n = int(round(8.0 / c)); rng = np.random.default_rng(seed)
    gy, gx = np.mgrid[0:n, 0:n].astype(np.float32); px = S / n
    pts = np.stack([((gy + .5 + rng.uniform(-.27, .27, (n, n))) * px).ravel(), ((gx + .5 + (gy % 2) * .5 + rng.uniform(-.3, .3, (n, n))) * px).ravel()], -1) % S
    y, x = np.mgrid[0:S, 0:S]
    _, i = cKDTree(pts, boxsize=S).query(np.stack([y.ravel() + .5, x.ravel() + .5], -1).astype(np.float32), workers=-1)
    return i.reshape(S, S).astype(np.int32)


def ids_grid(S, a, b):
    k, l = np.minimum((np.arange(S) * 8 / S / a).astype(int), round(8 / a) - 1), np.minimum((np.arange(S) * 8 / S / b).astype(int), round(8 / b) - 1)
    return (l[:, None] * (k.max() + 1) + k[None]).astype(np.int32)


def grounds(root, S=4096):
    quilt(root, 'pave_lawn', 'leafy_grass', seed=3, grade=_lawn, macro=.22)
    quilt(root, 'pave_sand', 'dense_sand', seed=5, tint=(1.62, 1.48, 1.22), macro=.10)
    quilt(root, 'pave_wet', 'damp_beach_sand', seed=6, tint=(1.12, 1.05, .92), macro=.18)
    quilt(root, 'pave_gravel', 'gravel_floor_02', seed=7, tint=(.86, .80, .70), macro=.26)
    quilt(root, 'pave_road', 'asphalt_02', seed=8, tint=(.62, .62, .64), macro=.34)
    quilt(root, 'pave_soil', 'farm_soil', seed=9, macro=.25)
    con = [_scan(root, 'brushed_concrete')]; slab = [_scan(root, 'large_grey_tiles'), _scan(root, 'granite_tile')]

    def yard(rng, n):
        t = grey(.50, .57, (1.02, 1.0, .95), .008)(rng, n); t[rng.random(n) < .12] *= .86
        return t
    compose(root, 'pave_concrete', ids_grid(S, 4.0, 2.6667), yard, con, 3.0, (.16, .15, .14), 61, relief=1.4, round_px=6, rough=(.7, .9), tilt=.3, wear=.5)

    def plaza(rng, n):
        t = grey(.55, .68, (1.0, 1.0, .985), .008)(rng, n); d = rng.random(n) < .22; t[d] *= .74
        return t
    compose(root, 'pave_plaza', ids_grid(S, 1.0, .5), plaza, [_scan(root, 'granite_tile')], 1.6, (.24, .24, .23), 62, relief=1.4, round_px=5, rough=(.34, .55), tilt=.4, wear=.2)

    def field(rng, n):
        t = grey(.34, .62, (1.04, 1.0, .92), .035)(rng, n); q = rng.random(n) < .2; t[q] *= np.array([1.12, .96, .82])
        return t
    compose(root, 'pave_cobble', ids_cobble(S), field, [_scan(root, 'granite_wall'), _scan(root, 'granite_tile')], 4.2, (.22, .21, .13), 63, relief=8.0, round_px=26, rough=(.6, .85), tilt=2.5, wear=.35)


def offices(gen, h=640, w=512):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); u, v = x / w, y / h
    for i in range(6):
        rnd = random.Random(500 + i)
        im = Image.new('RGB', (w, h), (20, 26, 32)); d = ImageDraw.Draw(im)
        hz = int(h * .40)                                               # ceiling with rows of light panels, floor, back wall
        d.polygon([(0, 0), (w, 0), (int(w * .8), hz), (int(w * .2), hz)], fill=(52, 58, 62))
        d.rectangle([int(w * .2), hz, int(w * .8), int(h * .68)], fill=(38, 45, 50))
        d.polygon([(0, h), (w, h), (int(w * .8), int(h * .68)), (int(w * .2), int(h * .68))], fill=(24, 26, 28))
        lit = i in (1, 3, 4)
        for r in range(4):
            q = 1 - .24 * (r + 1) + .10
            for k in (-1, 0, 1):
                cx = w / 2 + k * w * .30 * q; yy = hz * (1 - q)
                d.polygon([(cx - 42 * q, yy), (cx + 42 * q, yy), (cx + 37 * q, yy + 18 * q), (cx - 37 * q, yy + 18 * q)], fill=(236, 232, 214) if lit else (78, 84, 88))
        for _ in range(5):                                              # desks, screens, people
            cx = rnd.randint(40, w - 40); b = rnd.randint(int(h * .72), int(h * .86)); s = (b - h * .5) / (h * .36)
            d.rectangle([cx - 70 * s, b - 46 * s, cx + 70 * s, b - 38 * s], fill=(70, 64, 56)); d.rectangle([cx - 18 * s, b - 84 * s, cx + 22 * s, b - 52 * s], fill=(64, 92, 120) if rnd.random() < .6 else (14, 16, 18))
            if rnd.random() < .6:
                d.ellipse([cx + 34 * s, b - 104 * s, cx + 56 * s, b - 78 * s], fill=(74, 56, 46)); d.rectangle([cx + 26 * s, b - 80 * s, cx + 64 * s, b - 36 * s], fill=rnd.choice([(40, 48, 66), (80, 82, 86), (60, 40, 40)]))
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.6)), np.float32) / 255
        if i in (2, 5):                                                 # roller blind, partly down
            k = .42 if i == 2 else .72
            a = np.where((v < k)[..., None], np.array([.46, .47, .46], np.float32) * (.92 + .08 * np.sin(v * 300))[..., None], a * .8)
        a = a * (.62 + .3 * (1 - v))[..., None] + np.array([.03, .055, .075], np.float32)
        Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(gen, f'office_{i}.jpg'), quality=90)
    for i in range(3):                                                  # leaded church windows
        rnd = random.Random(700 + i); im = Image.new('RGB', (384, 1024), (18, 18, 20)); d = ImageDraw.Draw(im)
        pal = [[(120, 24, 30), (28, 60, 130), (190, 140, 40), (36, 96, 70)], [(26, 50, 118), (60, 110, 160), (200, 170, 90), (110, 30, 50)], [(40, 90, 60), (180, 120, 40), (120, 30, 36), (50, 70, 130)]][i]
        for r in range(26):
            for c in range(8):
                x0, y0 = c * 48 + (r % 2) * 24 - 24, r * 40
                col = rnd.choice(pal); f = rnd.uniform(.5, 1.05)
                d.polygon([(x0 + 24, y0 - 18), (x0 + 45, y0 + 20), (x0 + 24, y0 + 58), (x0 + 3, y0 + 20)], fill=tuple(int(q * f) for q in col))
        for cy in (250, 560, 840):
            d.ellipse([192 - 92, cy - 92, 192 + 92, cy + 92], fill=(16, 16, 18)); d.ellipse([192 - 80, cy - 80, 192 + 80, cy + 80], fill=pal[1])
            for k in range(8):
                q = k * math.pi / 4; d.ellipse([192 + 48 * math.cos(q) - 22, cy + 48 * math.sin(q) - 22, 192 + 48 * math.cos(q) + 22, cy + 48 * math.sin(q) + 22], fill=pal[k % 2 * 2])
            d.ellipse([170, cy - 22, 214, cy + 22], fill=(214, 180, 84))
        im.save(os.path.join(gen, f'stained_{i}.jpg'), quality=90)
    im = Image.new('RGB', (512, 512), (232, 226, 208)); d = ImageDraw.Draw(im); d.ellipse([6, 6, 506, 506], outline=(20, 20, 24), width=16)
    for k in range(60):
        a = k * math.tau / 60; r0 = 190 if k % 5 == 0 else 214
        d.line([(256 + r0 * math.cos(a), 256 + r0 * math.sin(a)), (256 + 226 * math.cos(a), 256 + 226 * math.sin(a))], fill=(20, 20, 24), width=16 if k % 5 == 0 else 4)
    for a, l, q in ((-math.pi / 2 - .9, 130, 18), (-math.pi / 2 + .95, 190, 11)):
        d.line([(256, 256), (256 + l * math.cos(a), 256 + l * math.sin(a))], fill=(20, 20, 24), width=q)
    im.save(os.path.join(gen, 'clock.jpg'), quality=92)


def foliage(gen, twig_cluster, sprites, bleed):
    br = sprites('island_tree_02', min_frac=0.004)

    def atlas(name, cells):
        A = Image.new('RGBA', (2048, 2048), (0, 0, 0, 0))
        for i, c in enumerate(cells):
            A.alpha_composite(c, ((i % 2) * 1024, (i // 2) * 1024))
        bleed(A).resize((1024, 1024), Image.LANCZOS).save(os.path.join(gen, f'foliage_{name}.png'))
    for name, seed, kw in (('oak', 21, dict(n=(20, 26), scale=(.12, .17), spread=(35, 80), side_twigs=6, dense=True, twig_col=(74, 62, 46), bias=(.80, .98, .60))),
                           ('birch', 22, dict(n=(20, 26), scale=(.075, .10), spread=(30, 70), side_twigs=6, dense=True, twig_col=(90, 80, 66), bias=(1.05, 1.22, .62))),
                           ('olive', 23, dict(n=(18, 24), scale=(.075, .10), spread=(25, 60), side_twigs=5, dense=True, twig_col=(110, 104, 92), bias=(1.12, 1.12, 1.25)))):
        rnd = random.Random(seed); atlas(name, [twig_cluster(br, rnd, **kw) for _ in range(4)])
    cells = []
    for i in range(4):                                                  # fir: flat sprays of needles
        rnd = random.Random(40 + i); im = Image.new('RGBA', (1024, 1024), (0, 0, 0, 0)); d = ImageDraw.Draw(im)

        def spray(x, y, a, l, w):
            n = int(l / 5)
            for k in range(n):
                t = k / n; px, py = x + math.cos(a) * l * t, y + math.sin(a) * l * t
                for s in (-1, 1):
                    q = a + s * rnd.uniform(.75, 1.05); nl = w * (1 - .55 * t) * rnd.uniform(.8, 1.1)
                    g = rnd.uniform(.7, 1.25); d.line([(px, py), (px + math.cos(q) * nl, py + math.sin(q) * nl)], fill=(int(38 * g), int(68 * g), int(40 * g), 255), width=5)
            d.line([(x, y), (x + math.cos(a) * l, y + math.sin(a) * l)], fill=(74, 56, 38, 255), width=7)
        spray(512, 1018, -math.pi / 2, 900, 46)
        for k in range(9):
            for s in (-1, 1):
                spray(512, 940 - k * 88, -math.pi / 2 + s * rnd.uniform(.72, .95), (430 - k * 34) * rnd.uniform(.85, 1.05), 44)
        cells.append(im)
    atlas('fir', cells)
    im = Image.new('RGBA', (512, 2048), (0, 0, 0, 0)); d = ImageDraw.Draw(im); rnd = random.Random(60)   # palm frond, base at the bottom
    for k in range(120):
        t = k / 120; y = 1960 - 1850 * t; l = 250 * math.sin(math.pi * (.12 + .84 * t)) ** .7
        for s in (-1, 1):
            q = rnd.uniform(.50, .62) + .25 * t; g = rnd.uniform(.72, 1.18)
            ex, ey = 256 + s * l * math.cos(q), y - l * math.sin(q) * rnd.uniform(.9, 1.1)
            d.polygon([(256, y + 7), (256, y - 7), (256 + s * l * .5 * math.cos(q), y - l * .5 * math.sin(q) - 9), (ex, ey), (256 + s * l * .5 * math.cos(q), y - l * .5 * math.sin(q) + 7)], fill=(int(72 * g), int(102 * g), int(40 * g), 255))
    d.polygon([(244, 2048), (268, 2048), (259, 120), (253, 120)], fill=(136, 128, 70, 255))
    bleed(im).save(os.path.join(gen, 'foliage_palm.png'))
    S = 1024; y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S * math.tau; h = np.zeros((S, S), np.float32); rng = np.random.default_rng(4)
    for _ in range(46):                                                 # sea: a sum of tiling waves, most of them running ashore
        ky = rng.integers(2, 22); kx = int(round(rng.normal(0, ky * .45))); k = math.hypot(kx, ky)
        h += np.sin(kx * x + ky * y + rng.uniform(0, 6.3)) / k ** 1.15
    gy, gx = np.gradient(h); N = np.stack([-gx * 26, gy * 26, np.ones_like(h)], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    Image.fromarray(((N * .5 + .5) * 255).astype(np.uint8)).save(os.path.join(os.path.dirname(gen), 'water_nor.jpg'), quality=93)


def slate(root):
    """the slate scan has a ridge along its top edge, which would show as a stripe on every repeat: keep 26 whole courses"""
    d = os.path.join(root, 'textures')
    for key in ('diff', 'nor', 'rough'):
        im = Image.open(os.path.join(d, f'roof_slates_03_{key}.jpg')); q = im.size[1] / 2048
        im.crop((0, round(138 * q), im.size[0], round(1977 * q))).resize(im.size, Image.LANCZOS).save(os.path.join(d, f'slate_clean_{key}.jpg'), quality=92)
    print('slate_clean')


def make_all(root, twig_cluster, sprites, bleed, force=False):
    gen = os.path.join(root, 'textures', 'generated')
    if force or not os.path.exists(os.path.join(gen, 'office_5.jpg')):
        offices(gen)
    if force or not os.path.exists(os.path.join(gen, 'foliage_palm.png')):
        foliage(gen, twig_cluster, sprites, bleed)
    if force or not os.path.exists(os.path.join(root, 'textures', 'pave_cobble_nor.jpg')):
        grounds(root)
    if force or not os.path.exists(os.path.join(root, 'textures', 'slate_clean_rough.jpg')):
        slate(root)
