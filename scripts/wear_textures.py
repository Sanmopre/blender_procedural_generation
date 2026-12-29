"""Pictures of dirt and wear on the ground (CC0, drawn here; the leaves are cut from the Poly Haven leaf scans). Called by
scripts/make_textures.py; laid on the ground by blender/ground_wear.py where scripts/wear.py plans them.

Strips repeat along x and are used across the whole height:
  wear_track    8 m   polished, darkened path of the wheels        wear_drip    8 m   oil drops along the middle of a lane
  wear_seal     4 m   bitumen poured into a crack or a joint       wear_split   4 m   an open crack
  wear_gutter   4 m   silt, grit and butts; the kerb at the top    wear_drift   4 m   leaves blown against the kerb (top)
  wear_foot     4 m   dirt at the foot of a wall (top)             wear_moss    4 m   moss and tiny weeds in a joint
pave_asphalt    8 m of old road without the same crack every few metres
Once each:
  wear_skid     braking mark, starts faint        wear_net_<n>   crazed asphalt        wear_oil_<n>  drips under a parked car
  wear_gum      chewing gum trodden flat          wear_chip_<n>  cracked paving        wear_paint, wear_paint_old  4 m of road paint, scuffed and half gone (repeat both ways)
"""
import math, os, random
import numpy as np
from PIL import Image
from scipy import ndimage
from world_textures import quilt


def noise(h, w, cy, cx, seed):
    """soft noise 0..1 that repeats in both directions; cy, cx: cells"""
    g = np.random.default_rng(seed).random((cy, cx)).astype(np.float32)
    g = np.pad(g, 3, mode='wrap')
    y = (np.arange(h) + .5) * cy / h + 2.5; x = (np.arange(w) + .5) * cx / w + 2.5
    return np.clip(ndimage.map_coordinates(g, np.meshgrid(y, x, indexing='ij'), order=3, mode='nearest'), 0, 1)


def stretch(a, lo, hi):
    return np.clip((a - lo) / (hi - lo), 0, 1)


def blobs(h, w, n, size, seed, density=None, wrap_y=False):
    """round spots (px), as their coverage; they repeat along x"""
    rnd = random.Random(seed); a = np.zeros((h, w), np.float32)
    for _ in range(n):
        for _ in range(20):
            x, y = rnd.uniform(0, w), rnd.uniform(0, h)
            if density is None or rnd.random() < density(x / w, y / h):
                break
        r = size(rnd); k = int(r * 1.6 + 3); q, e = rnd.uniform(0, 3.14), rnd.uniform(.65, 1)
        ys = np.arange(int(y) - k, int(y) + k + 1); xs = np.arange(int(x) - k, int(x) + k + 1)
        ys = ys % h if wrap_y else ys[(ys >= 0) & (ys < h)]
        if not len(ys):
            continue
        dy, dx = (np.arange(len(ys)) - k if wrap_y else ys - y)[:, None], (xs - x)[None]
        u, v = dx * math.cos(q) + dy * math.sin(q), (dy * math.cos(q) - dx * math.sin(q)) / e
        t = np.arctan2(v, u)
        rr = r * (1 + .07 * np.sin(2 * t + 3 * q) + .06 * np.sin(3 * t + 5 * q) + .04 * np.sin(5 * t + 2 * q))
        c = np.clip((rr - np.hypot(u, v)) / 1.2 + .5, 0, 1)
        g = np.ix_(ys, xs % w); a[g] = np.maximum(a[g], c)
    return a


def wander(w, seed, terms=((1, .5), (2, .35), (5, .18), (11, .1), (29, .05), (67, .03))):
    """a line that repeats: offset for every x, about -1..1"""
    r = random.Random(seed); x = np.arange(w) / w * math.tau
    return sum(a * np.sin(k * x + r.uniform(0, 7)) for k, a in terms)


def cells_edge(h, w, n, seed, warp=0, wrap=True):
    """distance (px) to the borders of n random cells"""
    from scipy.spatial import cKDTree
    rng = np.random.default_rng(seed); p = rng.random((n, 2)) * (h, w)
    t = cKDTree(p, boxsize=(h, w) if wrap else None)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    if warp:
        k = max(4, h // int(warp * 2.6)); y = y + (noise(h, w, k, k, seed + 1) - .5) * warp + (noise(h, w, k * 5, k * 5, seed + 3) - .5) * warp * .18; x = x + (noise(h, w, k, k, seed + 2) - .5) * warp + (noise(h, w, k * 5, k * 5, seed + 4) - .5) * warp * .18
    d, i = t.query(np.stack([y.ravel() % h, x.ravel() % w], -1), k=2, workers=-1)
    a, b = p[i[:, 0]], p[i[:, 1]]
    ab = a - b; ab -= np.round(ab / (h, w)) * (h, w) * wrap
    return ((d[:, 1] ** 2 - d[:, 0] ** 2) / (2 * np.hypot(*ab.T) + 1e-3)).reshape(h, w).astype(np.float32)


def make_all(root, sprites=None):
    gen = os.path.join(root, 'textures', 'generated')

    def save(name, col, a):
        h, w = a.shape
        o = np.zeros((h, w, 4), np.float32); o[..., :3] = col; o[..., 3] = a
        Image.fromarray((np.clip(o, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(gen, f'wear_{name}.png'))

    # ------------------------------------------------------------ old asphalt, 8 m: grey stones that show where the bitumen is gone
    def aged(c, S):
        l = c.mean(-1); l = l / l.mean()
        l = 1 + (l - 1) * (.24 + .30 * noise(S, S, 9, 9, 200)); l = np.where(l > 1.12, 1.12 + (l - 1.12) * .45, l)
        return np.array([.392, .390, .382]) * (l * (.90 + .20 * noise(S, S, 4, 4, 201)))[..., None]
    quilt(root, 'pave_asphalt', 'worn_asphalt', seed=8, grade=aged, macro=.10)

    # ------------------------------------------------------------ strips
    H, W = 256, 2048
    v = (np.arange(H)[:, None] + .5) / H                                # 0 at the top
    streaks = noise(H, W, 40, 6, 1) * .5 + noise(H, W, 90, 14, 2) * .5
    grain = noise(H, W, 128, 1024, 3)
    side = np.exp(-(((v - .5) / .23) ** 2) * 1.1) * stretch(np.minimum(v, 1 - v), 0, .12)
    a = side * (.30 + .30 * noise(H, W, 2, 9, 4)) * (.65 + .7 * (streaks - .5)) * (.72 + .56 * grain)
    save('track', (.045, .045, .048), np.clip(a * .72, 0, .42))
    drops = blobs(H, W, 520, lambda r: r.choice([1.5, 2, 2, 3, 4, 6]), 5, lambda x, y: math.exp(-((y - .5) / .16) ** 2))
    a = np.exp(-(((v - .5) / .2) ** 2)) * (.10 + .22 * stretch(noise(H, W, 3, 13, 6), .3, .9)) * (.7 + .6 * grain) + drops * .38
    save('drip', (.035, .033, .032), np.clip(a * stretch(np.minimum(v, 1 - v), 0, .1), 0, .75))

    H, W = 128, 2048                                                    # 4 m by .25 m
    y = np.arange(H)[:, None] - H / 2
    mid = wander(W, 7) * 13
    half = 9.5 + 4 * wander(W, 8, ((3, .5), (9, .5), (31, .4), (77, .3)))
    a = np.clip((half - np.abs(y - mid)) / 5, 0, 1) * (.72 + .5 * noise(H, W, 40, 640, 109))
    save('seal', (np.array([.042, .042, .044]) * (.8 + .5 * noise(H, W, 12, 90, 9))[..., None]), np.clip(a, 0, .86))
    mid = wander(W, 10, ((1, .5), (3, .35), (7, .25), (17, .16), (41, .09), (97, .06), (223, .03))) * 26
    half = 2.1 + 1.9 * stretch(noise(1, W, 1, 40, 11)[0], .2, .9) - 2.2 * (noise(1, W, 1, 23, 12)[0] > .74)
    d = np.abs(y - mid)
    a = np.clip(half - d + .5, 0, 1) * .74 + np.clip(1 - d / 16, 0, 1) * .20 * (half > .6)
    save('split', (.048, .045, .041), np.clip(a, 0, 1))

    H, W = 320, 2048                                                    # 4 m by .625 m, the kerb at the top
    v = (np.arange(H)[:, None] + .5) / H
    reach = .30 + .30 * noise(1, W, 1, 9, 13) + .12 * (noise(1, W, 1, 37, 14) - .5)
    base = stretch(1 - v / reach, 0, 1) ** .8
    speck = noise(H, W, 150, 960, 15); mott = noise(H, W, 14, 90, 16)
    a = np.clip(base * (.50 + .55 * mott) * (.55 + .9 * speck), 0, .88)
    grit = blobs(H, W, 900, lambda r: r.choice([1, 1.3, 1.8, 2.6]), 17, lambda x, y: math.exp(-y * 4.2))
    col = np.array([.155, .130, .102]) * (.65 + .7 * mott)[..., None]
    k = noise(H, W, 160, 1000, 18)[..., None]
    col = col * (1 - grit[..., None]) + grit[..., None] * (np.array([.36, .33, .29]) * k + np.array([.10, .085, .07]) * (1 - k))
    butts = np.zeros((H, W, 4), np.float32); rnd = random.Random(19)
    for _ in range(26):                                                 # cigarette ends and scraps of paper
        q = rnd.uniform(0, 3.14); cx, cy = rnd.uniform(0, W), H * min(.8, abs(rnd.gauss(.12, .2))) + 5
        L, B = (rnd.uniform(11, 15), 3.6) if rnd.random() < .7 else (rnd.uniform(8, 26), rnd.uniform(6, 16))
        n = int(L + 3); ys = np.arange(int(cy) - n, int(cy) + n); ys = ys[(ys >= 0) & (ys < H)]; xs = np.arange(int(cx) - n, int(cx) + n)
        dx, dy = (xs - cx)[None], (ys - cy)[:, None]
        p, r_ = dx * math.cos(q) + dy * math.sin(q), dy * math.cos(q) - dx * math.sin(q)
        c = np.clip(L / 2 - np.abs(p) + .5, 0, 1) * np.clip(B / 2 - np.abs(r_) + .5, 0, 1)
        t = np.where((p < -L * .12)[..., None] & (B < 5), [.60, .36, .14], [.68, .66, .60] if B < 5 else rnd.choice([(.55, .53, .47), (.42, .10, .08), (.20, .30, .38)]))
        g = np.ix_(ys, xs % W); butts[g] = butts[g] * (1 - c[..., None]) + np.concatenate([t, np.ones_like(t[..., :1])], -1) * c[..., None]
    col = col * (1 - butts[..., 3:]) + butts[..., :3]
    save('gutter', col, np.maximum(np.maximum(a, grit * .85), butts[..., 3]))

    reach = .42 + .5 * noise(1, W, 1, 12, 20)
    a = stretch(1 - v / reach, 0, 1) ** 1.2 * (.50 + .6 * noise(H, W, 9, 60, 21)) * (.7 + .5 * speck)
    save('foot', np.array([.085, .076, .064]) * (.8 + .5 * mott)[..., None], np.clip(a, 0, .72))

    H, W = 128, 2048                                                    # 4 m by .25 m
    v = np.abs((np.arange(H)[:, None] + .5) / H - .5) * 2
    live = stretch(noise(1, W, 1, 19, 23), .35, .75)
    n1 = noise(H, W, 20, 330, 24) * .6 + noise(H, W, 60, 900, 25) * .4
    a = np.clip((n1 * 1.25 - v * 1.35 - .62 + live * .80) * 6, 0, 1)
    k = noise(H, W, 40, 640, 26)[..., None]
    save('moss', np.array([.075, .105, .030]) * k * 1.5 + np.array([.16, .17, .06]) * (1 - k) * .8, a * .95)

    # ------------------------------------------------------------ single marks
    H, W = 128, 2048
    v = (np.arange(H)[:, None] + .5) / H; u = (np.arange(W)[None] + .5) / W
    ribs = .5 + .5 * np.clip(np.sin(v * math.tau * 5) * 2.4 + 1.2, -1, 1)
    a = stretch(np.minimum(v, 1 - v), .03, .14) * stretch(u, 0, .55) ** 1.2 * stretch(1 - u, 0, .035) * (.30 + .7 * ribs) * (.45 + .8 * noise(H, W, 50, 520, 27)) * (.75 + .5 * noise(H, W, 4, 30, 28))
    save('skid', (.02, .02, .022), np.clip(a * .72, 0, .8))
    S = 1024
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32) / S - .5
    r = np.hypot(yy, xx)
    for i in range(3):
        d = np.minimum(cells_edge(S, S, 95 + 45 * i, 30 + i, 60), cells_edge(S, S, 14, 40 + i, 90) * .55)
        f = stretch(.47 - r + (noise(S, S, 6, 6, 50 + i) - .5) * .34, 0, .16)
        wide = .7 + 1.7 * noise(S, S, 30, 30, 53 + i)
        a = np.clip(wide * f - d + .4, 0, 1) * .62 * (f > .05) + f * .14 * (.5 + noise(S, S, 60, 60, 56 + i))
        save(f'net_{i}', (.048, .045, .042), np.clip(a, 0, .95))
        d = cells_edge(S, S, 5 + 2 * i, 60 + i, 130)                    # slabs: a few long cracks, broken corners
        f = stretch(.48 - r + (noise(S, S, 5, 5, 63 + i) - .5) * .3, 0, .1)
        a = np.clip(1.5 + 2.2 * noise(S, S, 40, 40, 66 + i) - d, 0, 1) * f * .85 + np.clip(1 - d / 22, 0, 1) * f * .16
        save(f'chip_{i}', (.05, .045, .038), np.clip(a, 0, .9))
        rnd = random.Random(70 + i); n = noise(S, S, 5, 5, 71 + i) * .5 + noise(S, S, 13, 13, 74 + i) * .27 + noise(S, S, 37, 37, 174 + i) * .15 + noise(S, S, 110, 110, 274 + i) * .08
        pool = stretch(n + .16 - r * [2.0, 2.6, 3.2][i], .12, .42) * (.62 + .2 * noise(S, S, 60, 60, 77 + i))
        halo = stretch(n + .30 - r * 1.8, .1, .7) * .28
        spots = blobs(S, S, 150, lambda q: q.choice([2, 3, 3, 5, 8, 13, 20]), 80 + i, lambda x, y: math.exp(-(math.hypot(x - .5, y - .5) / .24) ** 2))
        save(f'oil_{i}', (.022, .020, .020), np.clip(np.maximum(np.maximum(pool, halo), spots * .72) * stretch(.5 - r, 0, .06), 0, .86))
    rnd = random.Random(90)
    dark = blobs(S, S, 46, lambda q: q.uniform(4.5, 9.5), 91, wrap_y=True); pale = blobs(S, S, 14, lambda q: q.uniform(4, 8), 92, wrap_y=True)
    edge = stretch(.5 - np.maximum(np.abs(xx), np.abs(yy)), 0, .03)
    save('gum', np.where((pale > dark)[..., None], [.42, .40, .38], [.06, .057, .055]), np.maximum(dark * .78, pale * .7) * edge)

    # ------------------------------------------------------------ road paint: cracked, scuffed, gone in places
    S = 2048
    rub = noise(S, S, 5, 5, 100) * .4 + noise(S, S, 17, 17, 101) * .3 + noise(S, S, 60, 60, 102) * .3
    fine = noise(S, S, 520, 520, 103) * .6 + noise(S, S, 1000, 1000, 104) * .4
    crack = cells_edge(S, S, 700, 105, 40)
    dirt = (.80 + .22 * noise(S, S, 40, 40, 106)) * (1 - .30 * stretch(rub, .35, .75))
    for name, k in (('paint', 1.12), ('paint_old', .90)):
        left = np.clip((k - rub * .92 + (fine - .5) * .9) * 5, 0, 1) * np.clip(crack - .9 + 2.2 * (rub < .42), 0, 1)
        save(name, np.array([.80, .79, .755]) * dirt[..., None] * min(1, k), left)

    # ------------------------------------------------------------ leaves against the kerb
    if sprites:
        H, W = 320, 2048
        rnd = random.Random(110); im = Image.new('RGBA', (W, H), (92, 66, 36, 0))
        for i in range(620):
            s = rnd.choice(sprites); w0 = rnd.uniform(26, 50)
            q = s.resize((max(4, int(w0 * s.width / s.height)), int(w0)), Image.LANCZOS).rotate(rnd.uniform(0, 360), expand=True, resample=Image.BICUBIC)
            t = np.asarray(q).astype(np.float32); l = t[..., :3].mean(-1, keepdims=True) / max(1.0, t[..., :3][t[..., 3] > 128].mean() if (t[..., 3] > 128).any() else 1)
            t[..., :3] = np.clip(l * np.array(rnd.choice([(116, 86, 52), (96, 68, 42), (138, 110, 62), (80, 60, 42), (104, 62, 40), (118, 112, 62)])) * rnd.uniform(.75, 1.1), 0, 255)
            q = Image.fromarray(t.astype(np.uint8), 'RGBA')
            x = rnd.uniform(0, W); thick = .5 + .5 * math.sin(x / W * math.tau * 2 + 1) * math.sin(x / W * math.tau * 5)
            y = int(abs(rnd.gauss(0, .16 + .26 * thick)) * H) - q.height // 3
            if y + q.height > H - 2:
                continue
            for dx in (0, -W):
                im.alpha_composite(q, (int(x) + dx, max(0, y))) if int(x) + dx >= 0 else im.alpha_composite(q.crop((-(int(x) + dx), 0, q.width, q.height)), (0, max(0, y))) if int(x) + dx + q.width > 0 else None
        im.save(os.path.join(gen, 'wear_drift.png'))
    print('ground wear: drawn')

