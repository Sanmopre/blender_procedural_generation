"""Surfaces that would otherwise be one flat colour, and walls that show their age (venv python: numpy, pillow).

  textures/detail_<kind>_{diff,rough,nor}.jpg   1 x 1 m of a near-white surface with the marks that kind of thing has: brush
      strokes and chips on painted wood, pits and rust on iron, spangle on galvanised steel, weave on cloth ... The material
      multiplies it with its colour (blender/materials.py, flat()), so a few pictures serve all the colours.
  textures/aged_<scan>_{diff,rough,nor}.jpg     3 x 3 repeats of a Poly Haven wall scan as one picture: two shifted copies woven
      together so that the repeat does not show, then what years do to a wall: rain runs, faded and repainted areas, hairline
      cracks, soot. Bricks keep their bond and get only the stains.
  textures/generated/weather_<n>.png            RGBA decals: 0-2 runs below ledges, 3-4 rising damp, 5-7 plaster fallen off the bricks

Called by scripts/make_textures.py.
"""

import os
import numpy as np
from PIL import Image

KINDS = ('paint', 'lacquer', 'iron', 'steel', 'plastic', 'cloth', 'clay', 'rubber', 'road', 'render', 'hair')
MEAN = 0.90  # linear mean of every detail_*_diff (materials.py divides by it)
AGED = {
    'beige_wall_001': 'plaster',
    'plastered_wall_02': 'plaster',
    'painted_plaster_wall': 'plaster',
    'red_plaster_weathered': 'plaster',
    'grey_plaster_02': 'plaster',
    'white_stucco': 'plaster',
    'large_red_bricks': 'brick',
    'brick_wall_02': 'brick',
    'red_brick_03': 'brick',
}


# ---------------------------------------------------------------- tools
def noise(S, fx, fy, seed, octaves=3):
    """smooth tileable noise 0..1 with about fx x fy blobs across the picture"""
    rng = np.random.default_rng(seed)
    out = np.zeros((S, S), np.float32)
    amp = tot = 0.0
    for o in range(octaves):
        nx, ny = min(S, max(1, int(fx * 2**o))), min(S, max(1, int(fy * 2**o)))
        amp = 0.5**o
        tot += amp
        g = rng.random((ny, nx)).astype(np.float32)
        x, y = np.arange(S) * nx / S, np.arange(S) * ny / S
        xi, yi = x.astype(int), y.astype(int)
        u, v = (x - xi).astype(np.float32), (y - yi).astype(np.float32)
        u, v = u * u * (3 - 2 * u), (v * v * (3 - 2 * v))[:, None]
        rows = g[:, xi % nx] * (1 - u) + g[:, (xi + 1) % nx] * u
        out += amp * (rows[yi % ny] * (1 - v) + rows[(yi + 1) % ny] * v)
    return out / tot


def step(a, lo, hi):
    t = np.clip((a - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def big(a, S):
    return a if a.shape[0] == S else np.asarray(Image.fromarray(a).resize((S, S), Image.BICUBIC))


def normal(h, k):
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * k, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * k
    n = np.stack([-gx, gy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True) * 0.5 + 0.5


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)


def linear(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4).astype(np.float32)


def save(a, path, q=92):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(path, quality=q)


def lines(S, n, seed, long=0.2, steep=0.0, wander=0.15):
    """thin scratches or cracks: mask 0..1 (steep: 0 any direction, 1 upright)"""
    rng = np.random.default_rng(seed)
    m = np.zeros((S, S), np.float32)
    for _ in range(n):
        x, y = rng.random(2) * S
        a = np.pi / 2 + rng.normal(0, 0.25) if rng.random() < steep else rng.uniform(0, np.pi)
        w = rng.uniform(0.3, 1)
        for _ in range(int(S * long * rng.uniform(0.3, 1))):
            m[int(y) % S, int(x) % S] = w
            a += rng.normal(0, wander)
            x += np.cos(a)
            y += np.sin(a)
    return m


# ---------------------------------------------------------------- small things
def detail(kind, S=1024):
    """(colour factor S x S x 3 linear, roughness around .5, height)"""
    s = KINDS.index(kind) * 100

    def N(fx, fy, k, o=3):
        return noise(S, fx, fy, s + k, o)

    fine = np.random.default_rng(s).random((S, S)).astype(np.float32)
    dust = N(5, 5, 1, 4)
    warm = np.array([1.0, 0.93, 0.82], np.float32)
    if kind == 'paint':  # brushed on wood: strokes along V, chips down to the primer
        stroke = N(170, 5, 2, 2)
        runs = N(28, 2, 3)
        chip = step(N(36, 22, 4, 4), 0.70, 0.73) * step(dust, 0.42, 0.62)
        crack = step(N(120, 6, 5, 2), 0.80, 0.86) * step(N(6, 4, 6), 0.5, 0.7)
        v = 0.97 - 0.10 * (stroke - 0.5) - 0.16 * step(runs, 0.55, 0.9) - 0.10 * dust - 0.45 * crack
        c = v[..., None] * (1 - chip[..., None]) + chip[..., None] * np.array([0.50, 0.43, 0.35], np.float32)
        return (
            c,
            0.5 + 0.22 * (stroke - 0.5) + 0.25 * chip + 0.18 * (dust - 0.5),
            stroke * 0.9 - 2.2 * chip - 1.6 * crack,
        )
    if kind == 'lacquer':  # car paint: road dust, a trace of orange peel
        v = 1 - 0.07 * dust - 0.05 * step(N(60, 60, 2), 0.6, 0.9)
        return (
            v[..., None] * (1 - 0.05 * dust[..., None] * (1 - warm)),
            0.5 + 0.55 * (dust - 0.45),
            N(130, 130, 3, 1) * 0.10,
        )
    if kind == 'iron':  # forged and painted many times, rust where the paint is gone
        pit = N(110, 110, 2, 3)
        rust = step(N(16, 16, 3, 5), 0.60, 0.70)
        v = 1 - 0.25 * pit - 0.15 * dust
        c = v[..., None] * (1 - rust[..., None] * 0.75) + (rust * 0.75 * (0.7 + 0.6 * pit))[..., None] * np.array(
            [1.0, 0.50, 0.24], np.float32
        )
        return c, 0.5 + 0.30 * rust + 0.25 * (pit - 0.5), pit * 2.0 + rust * 1.0
    if kind == 'steel':  # zinc spangle: flat grey crystals, streaks from the rain
        rng = np.random.default_rng(s + 5)
        n = 2600
        p = rng.random((n, 2)) * S
        t = rng.random(n).astype(np.float32)
        from scipy.spatial import cKDTree

        y, x = np.mgrid[0:S, 0:S]
        _, i = cKDTree(p, boxsize=S).query(np.stack([x.ravel(), y.ravel()], -1), workers=-1)
        cell = t[i].reshape(S, S)
        run = step(N(60, 2, 6), 0.55, 0.85)
        v = 0.90 + 0.07 * (cell - 0.5) - 0.12 * run - 0.10 * dust
        return (
            v[..., None] * (1 - run[..., None] * 0.5 * (1 - warm)),
            0.5 + 0.10 * (cell - 0.5) + 0.20 * run,
            N(220, 220, 7, 1) * 0.2,
        )
    if kind == 'plastic':  # bleached by the sun, scuffed, fine grain
        scuff = lines(S, 90, s + 3, 0.15, 0.3, 0.02)
        v = 0.96 - 0.10 * dust - 0.10 * step(N(40, 3, 4), 0.6, 0.9) + 0.10 * scuff
        return (
            np.repeat(v[..., None], 3, -1) * (1 - 0.10 * dust[..., None] * (1 - warm)),
            0.5 + 0.18 * (dust - 0.5) + 0.25 * scuff,
            fine * 0.5 + N(200, 200, 5, 1) * 0.6 - scuff * 0.8,
        )
    if kind == 'cloth':  # plain weave (4 px threads) and soft creases
        y, x = np.mgrid[0:S, 0:S].astype(np.float32)
        over = ((x // 4 + y // 4) % 2).astype(np.float32)
        th = np.where(over > 0, np.sin(np.pi * (x % 4 + 0.5) / 4), np.sin(np.pi * (y % 4 + 0.5) / 4)).astype(np.float32)
        fold = N(7, 3, 4, 3)
        v = 0.80 + 0.20 * th - 0.14 * dust + 0.16 * (fold - 0.5)
        return np.repeat(v[..., None], 3, -1), 0.5 + 0.10 * (1 - th), th * 1.2 + fold * 9
    if kind == 'clay':  # rings from the wheel, lime bloom, splashes of earth
        y = np.mgrid[0:S, 0:S][0].astype(np.float32)
        ring = 0.5 + 0.5 * np.sin(y / S * 2 * np.pi * 90 + 5 * N(4, 9, 2))
        lime = step(N(9, 14, 3, 5), 0.52, 0.72)
        v = 0.92 - 0.12 * ring - 0.22 * dust
        return (
            v[..., None] * (1 - lime[..., None] * 0.45)
            + lime[..., None] * 0.45 * np.array([1.0, 1.25, 1.5], np.float32) * 0.85,
            0.5 + 0.12 * lime + 0.10 * (fine - 0.5),
            ring * 1.2 + fine * 0.4,
        )
    if kind == 'rubber':
        v = 1 + 0.8 * step(dust, 0.45, 0.8) + 0.15 * (fine - 0.5)  # (dust is lighter than the rubber)
        return v[..., None] * (1 - 0.25 * dust[..., None] * (1 - warm)), 0.5 + 0.15 * dust, fine * 1.0
    if kind == 'hair':  # strands along V, in locks
        strand = N(256, 4, 2, 2)
        lock = N(26, 3, 3, 2)
        v = 0.55 + 0.75 * strand * (0.55 + 0.9 * lock)
        return np.repeat(v[..., None], 3, -1), 0.5 + 0.2 * (0.5 - strand), strand * 2.5 + lock * 5
    if kind == 'road':  # traffic paint: worn through on the high grains of the asphalt
        grain = N(190, 190, 2, 2)
        worn = step(grain * 0.6 + N(9, 9, 3, 4) * 0.7, 0.70, 0.80)
        crack = lines(S, 26, s + 4, 0.5, 0, 0.25)
        crack = np.maximum(crack, np.maximum(np.roll(crack, 1, 0), np.roll(crack, 1, 1)))
        v = (0.98 - 0.18 * dust) * (1 - worn * 0.78) * (1 - crack * 0.7)
        return np.repeat(v[..., None], 3, -1), 0.5 + 0.15 * worn, grain * 3.0 - crack * 3
    grain = N(150, 150, 2, 3)
    stain = step(N(5, 9, 3, 4), 0.55, 0.8)  # 'render': fine plaster of soffits and trims
    v = 0.97 - 0.10 * grain - 0.22 * stain - 0.30 * lines(S, 10, s + 4, 0.6, 0.2, 0.2)
    return v[..., None] * (1 - 0.4 * stain[..., None] * (1 - warm)), 0.5 + 0.1 * grain, grain * 2.4


def make_details(tex):
    for k in KINDS:
        c, r, h = detail(k)
        c = np.broadcast_to(c, c.shape[:2] + (3,))
        c = c * (MEAN / c.mean())
        save(srgb(c), os.path.join(tex, f'detail_{k}_diff.jpg'))
        save(r, os.path.join(tex, f'detail_{k}_rough.jpg'))
        save(normal(h, 0.35), os.path.join(tex, f'detail_{k}_nor.jpg'), 94)
    print('detail surfaces:', len(KINDS))


# ---------------------------------------------------------------- walls
def age(tex, name, kind, S=4096, n=3):
    """a wall three times as wide as its scan, with stains, repairs and cracks that do not repeat"""
    s = sum(map(ord, name))
    T = S // n + 1

    def read(key, Z):
        return np.asarray(
            Image.open(os.path.join(tex, f'{name}_{key}.jpg')).convert('RGB').resize((Z, Z), Image.LANCZOS)
        )

    s2 = 1024

    def N(fx, fy, k, o=4):
        return noise(s2, fx, fy, s + k, o)

    weave = big(step(N(7, 7, 1), 0.44, 0.56), S)[..., None] if kind == 'plaster' else None

    def laid(key):
        """n x n repeats at exactly S pixels; plaster: a second copy, shifted, shows through in half of the places"""
        t = read(key, T)
        ix = (np.arange(S) * n * T // S) % T
        a = t[ix][:, ix].astype(np.float32) / 255
        if weave is None:
            return a
        jx, jy = (ix + int(T * 0.37)) % T, (ix + int(T * 0.59)) % T
        return a * (1 - weave) + t[jy][:, jx].astype(np.float32) / 255 * weave

    tone, blot = N(3, 3, 2, 3), N(9, 7, 3)
    run = step(N(70, 2, 4, 3), 0.50, 0.82) * step(N(6, 3, 5, 2), 0.35, 0.75)  # rain, top to bottom
    soot = step(N(4, 5, 6, 4), 0.50, 0.80)
    if kind == 'plaster':
        redo = step(N(4, 5, 7, 5), 0.60, 0.608)  # repaired and painted over
        k = 1 + 0.20 * (tone - 0.5) + 0.14 * (blot - 0.5) - 0.15 * run - 0.15 * soot + 0.07 * redo
        crack = np.zeros((S, S), np.float32)
        c = lines(S, 26, s, 0.22, 0.55, 0.16)
        for dx, dy, w in ((0, 0, 1), (1, 0, 0.7), (0, 1, 0.7)):
            crack = np.maximum(crack, np.roll(c, (dy, dx), (0, 1)) * w)
        crack *= big(step(N(5, 5, 8), 0.40, 0.60), S)
    else:
        lime = step(N(8, 6, 7), 0.62, 0.82)
        crack = None
        k = 1 + 0.30 * (tone - 0.5) + 0.18 * (blot - 0.5) - 0.22 * run - 0.22 * soot + 0.30 * lime
    d = linear(laid('diff'))
    d *= big(k.astype(np.float32), S)[..., None]
    d *= 1 - big((0.22 * run + 0.25 * soot).astype(np.float32), S)[..., None] * (
        1 - np.array([1.0, 0.95, 0.86], np.float32)
    )
    if crack is not None:
        d *= (1 - 0.55 * crack)[..., None]
    save(srgb(d), os.path.join(tex, f'aged_{name}_diff.jpg'), 91)
    del d
    r = laid('rough')[..., :1][::2, ::2, 0] if weave is None else laid('rough')[::2, ::2, 0]
    save(
        r + big((0.10 * run - 0.05 * soot).astype(np.float32), S // 2), os.path.join(tex, f'aged_{name}_rough.jpg'), 90
    )
    del r
    m = laid('nor')
    if crack is not None:
        m[..., 0] += (np.roll(crack, 1, 1) - np.roll(crack, -1, 1)) * 0.22
        m[..., 1] += (np.roll(crack, -1, 0) - np.roll(crack, 1, 0)) * 0.22
    save(m, os.path.join(tex, f'aged_{name}_nor.jpg'), 92)
    print('aged', name)


# ---------------------------------------------------------------- decals
def make_weather(gen, tex, S=512):
    """stains for walls: rising damp, rain marks, rust"""
    y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    side = np.clip(np.minimum(x, 1 - x) * 7, 0, 1)

    def out(i, rgb, a):
        return Image.fromarray((np.clip(np.dstack([rgb, a]), 0, 1) * 255).astype(np.uint8), 'RGBA').save(
            os.path.join(gen, f'weather_{i}.png')
        )

    def flat(c):
        return np.broadcast_to(np.array(c, np.float32), (S, S, 3))

    for i in range(3):  # runs: start at a ledge, thin out downwards
        reach = 0.25 + 0.75 * noise(S, 13, 1, 40 + i, 2)[:1]
        st = step(noise(S, 46, 2, 50 + i, 2), 0.42, 0.75)
        out(
            i,
            flat((0.13, 0.115, 0.095) if i < 2 else (0.17, 0.19, 0.10)),
            0.62 * st * np.clip(1 - y / reach, 0, 1) ** 1.2 * side * np.clip(y * 40, 0, 1),
        )
    for i in (3, 4):  # damp from the ground: dark, with a pale salt line on top
        top = 0.30 + 0.45 * noise(S, 5, 1, 60 + i, 4)[:1]
        wet = step(y, top, top + 0.10)
        salt = np.exp(-(((y - top) / 0.035) ** 2)) * noise(S, 40, 40, 70 + i)
        a = 0.42 * wet * (0.6 + 0.6 * noise(S, 9, 9, 80 + i))
        t = salt / (salt + a + 1e-3)
        out(
            i,
            flat((0.17, 0.15, 0.12)) * (1 - t[..., None]) + flat((0.88, 0.86, 0.80)) * t[..., None],
            np.maximum(a, salt * 0.8) * side,
        )
    brick = (
        np.asarray(
            Image.open(os.path.join(tex, 'red_brick_03_diff.jpg')).convert('RGB').resize((1024, 1024)), np.float32
        )
        / 255
    )
    for i in (5, 6, 7):  # plaster gone: bricks inside, a broken edge with its shadow on top
        d = np.hypot((x - 0.5) * 1.05, (y - 0.5) * 1.25) + (noise(S, 6, 6, 90 + i, 4) - 0.5) * 0.42
        hole = step(d, 0.335, 0.325)
        rim = step(d, 0.365, 0.355) - hole
        under = step(np.roll(d, 7, 0), 0.325, 0.345) * hole  # shadow below the upper edge
        c = (
            brick[100 * (i - 5) :][:S, :S]
            * (0.80 - 0.50 * under[..., None])
            * (0.75 + 0.5 * noise(S, 12, 12, 99 + i)[..., None])
        )
        out(
            i,
            c * hole[..., None] + flat((0.62, 0.57, 0.49)) * (1 - hole[..., None]),
            np.clip(hole + rim * 0.9, 0, 1) * (np.minimum(np.minimum(x, 1 - x), np.minimum(y, 1 - y)) > 0.01),
        )
    print('weather decals: 8')


def make_all(root, force=False):
    tex, gen = os.path.join(root, 'textures'), os.path.join(root, 'textures', 'generated')
    if force or not os.path.exists(os.path.join(tex, f'detail_{KINDS[-1]}_nor.jpg')):
        make_details(tex)
    for name, kind in AGED.items():
        if force or not os.path.exists(os.path.join(tex, f'aged_{name}_nor.jpg')):
            age(tex, name, kind)
    if force or not os.path.exists(os.path.join(gen, 'weather_7.png')):
        make_weather(gen, tex)
