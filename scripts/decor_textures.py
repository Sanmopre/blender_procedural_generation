"""Textures drawn from scratch for the facades (CC0): what is seen behind the glass, shop displays, Andalusian
azulejo dados, rain streaks and splash grime, geraniums. Called by scripts/make_textures.py.

  pane_<n>.jpg      window interiors (curtains, blinds, rooms); one image spans one whole window opening
  pane_<n>_lit.jpg  the same window at night with the light on (emission; dark where a blind or a curtain is thick)
  display_<n>.jpg   shop windows: 0 pharmacy, 1 bakery, 2 clothes, 3 cafe, 4 grocery, 5 books / general store
  azulejo_<n>_*.jpg glazed tile dados (diff / rough / nor), one image = 4 x 4 tiles = 0.56 m
  grime_*.png       RGBA stains (sill: streaks under a sill, base: splash zone above the pavement)
  geranium.png      RGBA 2 x 2 atlas of flowering geranium sprigs
"""

import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PANES, DISPLAYS, AZULEJOS = 8, 6, 3


def _noise(h, w, cells, seed, tile_x=False):
    """smooth value noise 0..1; cells = (rows, cols) of the random lattice"""
    r = np.random.default_rng(seed).random((cells[0] + 1, cells[1] + 1)).astype(np.float32)
    if tile_x:
        r[:, -1] = r[:, 0]
    y, x = np.linspace(0, cells[0] - 1e-3, h), np.linspace(0, cells[1] - 1e-3, w)
    yi, xi = y.astype(int), x.astype(int)
    fy, fx = (y - yi)[:, None], (x - xi)[None]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = r[yi][:, xi], r[yi][:, xi + 1]
    c, d = r[yi + 1][:, xi], r[yi + 1][:, xi + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _save(a, path):
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(path, quality=92)


# ------------------------------------------------------------------ window interiors
def _room(h, w, rnd, warm=0.5):
    """dim room: back wall, ceiling, side walls, a picture and a lamp glow (sRGB 0..1)"""
    im = Image.new('RGB', (w, h), (34, 31, 28))
    d = ImageDraw.Draw(im)
    x0, x1, y0, y1 = int(w * 0.2), int(w * 0.82), int(h * 0.2), int(h * 0.84)
    tone = rnd.choice([(62, 56, 48), (54, 58, 60), (70, 58, 44), (58, 62, 52)])
    d.polygon([(0, 0), (w, 0), (x1, y0), (x0, y0)], fill=tuple(int(c * 1.15) for c in tone))
    d.polygon([(0, h), (w, h), (x1, y1), (x0, y1)], fill=(38, 27, 19))
    d.rectangle([x0, y0, x1, y1], fill=tone)
    fx = rnd.randint(x0 + 10, x1 - 150)
    d.rectangle([fx, int(h * 0.36), fx + 100, int(h * 0.36) + 74], fill=(26, 20, 16))
    d.rectangle(
        [fx + 8, int(h * 0.36) + 8, fx + 92, int(h * 0.36) + 66],
        fill=rnd.choice([(92, 96, 84), (110, 84, 60), (74, 88, 104)]),
    )
    sx = rnd.randint(x0, x1 - 180)
    d.rectangle([sx, int(h * 0.66), sx + 190, y1], fill=(30, 24, 20))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    lx, ly = rnd.uniform(0.3, 0.7) * w, 0.3 * h
    glow = np.exp(-(((x - lx) / (w * 0.22)) ** 2 + ((y - ly) / (h * 0.18)) ** 2))
    return a * 0.75 + glow[..., None] * np.array([1.0, 0.74, 0.42], np.float32) * 0.30 * warm


def _curtain(h, w, seed, col, folds=11, dens=1.0):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    n = _noise(h, w, (3, 14), seed)
    ph = x / w * folds * 2 * math.pi + n * 4.0
    f = 0.5 + 0.5 * np.sin(ph)
    f = 0.45 + 0.4 * f**1.4 + 0.15 * (0.5 + 0.5 * np.sin(ph * 2.3 + 1))
    return f[..., None] * np.array(col, np.float32) * dens * (1.0 - 0.18 * y / h)[..., None]


def make_panes(gen, h=640, w=512):
    """pictures of rooms behind glass, by day"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    for i in range(PANES):
        rnd = random.Random(100 + i)
        room = _room(h, w, rnd, warm=[0.0, 0.6, 1.0, 0.3, 0.5, 0.2, 0.8, 0.0][i])
        m = np.zeros((h, w, 1), bool)
        if i == 0:  # sheer curtain (visillo) over the whole window
            a = room * 0.25 + _curtain(h, w, i, (0.62, 0.61, 0.57), 13)
        elif i in (1, 5):  # curtains parted to the sides
            edge = (0.24 if i == 1 else 0.36) + 0.07 * np.sin(v * 3.0) + 0.10 * v**2
            m = np.clip((edge - np.minimum(u, 1 - u)) * 60, 0, 1)[..., None]
            a = room * (1 - m) + _curtain(h, w, i, (0.66, 0.62, 0.54) if i == 1 else (0.50, 0.33, 0.22), 17) * m
        elif i == 2:  # lived-in room
            a = room
        elif i == 3:  # venetian blind, half lowered
            s = (v * 46) % 1.0
            sl = np.where(s < 0.78, 0.42 + 0.22 * (s / 0.78), 0.10)[..., None] * np.array(
                [0.95, 0.93, 0.86], np.float32
            )
            m = (v < 0.62)[..., None]
            a = np.where(m, sl, room)
        elif i == 4:  # cafe curtain and a plant on the sill
            m = ((v > 0.52) & (v < 0.985))[..., None]
            a = np.where(m, _curtain(h, w, i, (0.72, 0.71, 0.66), 15), room)
            im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
            d = ImageDraw.Draw(im)
            for _ in range(70):
                px, py = rnd.gauss(w * 0.7, 34), rnd.gauss(h * 0.43, 30)
                d.ellipse(
                    [px - 11, py - 6, px + 11, py + 6],
                    fill=(rnd.randint(22, 46), rnd.randint(52, 86), rnd.randint(20, 36)),
                )
            a = np.asarray(im, np.float32) / 255
        elif i == 6:  # cream roller shade
            m = (v < 0.45)[..., None]
            shade = (0.56 + 0.05 * _noise(h, w, (4, 4), 9))[..., None] * np.array([1.0, 0.93, 0.78], np.float32)
            a = np.where(m, shade, room)
            a = np.where(((v >= 0.45) & (v < 0.462))[..., None], 0.28, a)
        else:  # dark, unlit flat
            a = room * 0.45
        # lit from inside: the room by its lamp, curtains and shades glow through
        lamp = np.array([1.0, 0.80, 0.54] if i not in (3, 7) else [0.92, 0.95, 1.0], np.float32)
        lx, ly = (0.38, 0.24) if i % 2 else (0.62, 0.28)
        pool = 0.30 + 0.95 * np.exp(-(((u - lx) / 0.45) ** 2 + ((v - ly) / 0.42) ** 2))
        room_c = room / max(room.max(), 0.01)
        glow = np.clip(a / np.maximum(a.max(), 0.01), 0, 1) ** 0.8 if i != 7 else np.clip(room_c, 0, 1) ** 0.7
        lit = (0.20 + 0.80 * glow) * pool[..., None] * lamp
        if i in (0, 4, 6):  # cloth in front of the lamp: brighter and flatter than the room
            soft = (
                np.array([1.0, 0.86, 0.62], np.float32)
                * (0.55 + 0.30 * np.exp(-(((u - lx) / 0.5) ** 2 + ((v - ly) / 0.5) ** 2)))[..., None]
            )
            m = np.ones_like(m) if i == 0 else m
            lit = np.where(m, soft * (0.70 + 0.30 * glow), lit)
        _save(lit, os.path.join(gen, f'pane_{i}_lit.jpg'))
        a = a * (1 - 0.35 * np.exp(-v * 9))[..., None]  # shadow of the lintel
        _save(a, os.path.join(gen, f'pane_{i}.jpg'))
    print('window interiors:', PANES)


# ------------------------------------------------------------------ shop displays
def make_displays(gen, h=800, w=1024):
    """pictures of shop windows"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    for i in range(DISPLAYS):
        rnd = random.Random(300 + i)
        bg = [(206, 214, 210), (150, 116, 78), (178, 170, 160), (88, 62, 44), (136, 128, 100), (112, 92, 70)][i]
        im = Image.new('RGB', (w, h), bg)
        d = ImageDraw.Draw(im)
        d.rectangle([0, int(h * 0.86), w, h], fill=tuple(int(c * 0.6) for c in bg))
        if i in (0, 1, 4, 5):  # shelves with goods
            rows = [5, 4, 4, 6][(0, 1, 4, 5).index(i)]
            for r in range(rows):
                yb = int(h * (0.14 + (r + 1) * 0.72 / rows))
                rh = int(h * 0.72 / rows)
                d.rectangle([20, yb, w - 20, yb + 9], fill=tuple(int(c * 0.7) for c in bg))
                px = 32
                while px < w - 60:
                    if i == 0:
                        ww, hh = rnd.randint(18, 44), rnd.randint(rh // 3, int(rh * 0.8))
                        c = rnd.choice([(236, 238, 240), (70, 130, 190), (60, 160, 110), (222, 90, 80), (240, 190, 90)])
                        d.rectangle([px, yb - hh, px + ww, yb], fill=c)
                        d.rectangle([px, yb - hh // 2, px + ww, yb - hh // 2 + 7], fill=(250, 250, 250))
                    elif i == 1:
                        ww, hh = rnd.randint(56, 110), rnd.randint(28, 52)
                        c = rnd.choice([(196, 132, 66), (172, 104, 48), (214, 160, 92), (150, 86, 40)])
                        d.ellipse([px, yb - hh, px + ww, yb + 4], fill=c)
                        for k in range(3):
                            q = px + ww * (k + 1) / 4
                            d.line(
                                [q - 6, yb - hh + 8, q + 6, yb - 12], fill=tuple(min(255, v + 34) for v in c), width=4
                            )
                    elif i == 4:
                        ww = rnd.randint(110, 170)
                        c = rnd.choice([(196, 40, 32), (232, 132, 28), (120, 160, 44), (236, 200, 60), (96, 40, 84)])
                        for _ in range(46):
                            qx, qy, q = (
                                rnd.uniform(px + 12, px + ww - 12),
                                yb - rnd.uniform(6, rh * 0.45),
                                rnd.uniform(10, 15),
                            )
                            k = rnd.uniform(0.75, 1.1)
                            d.ellipse([qx - q, qy - q, qx + q, qy + q], fill=tuple(min(255, int(v * k)) for v in c))
                        d.rectangle([px, yb - 24, px + ww, yb], fill=(128, 92, 54))
                    else:
                        ww, hh = rnd.randint(10, 26), rnd.randint(rh // 2, int(rh * 0.85))
                        c = tuple(rnd.randint(40, 190) for _ in range(3))
                        d.rectangle([px, yb - hh, px + ww, yb], fill=c)
                    px += ww + rnd.randint(2, 14)
        elif i == 2:  # mannequins
            for k in range(4):
                cx = int(w * (0.14 + 0.24 * k))
                c = rnd.choice([(150, 36, 46), (36, 56, 96), (222, 214, 196), (44, 44, 48), (190, 142, 70)])
                d.ellipse([cx - 22, 170, cx + 22, 226], fill=(222, 206, 188))
                d.rectangle([cx - 9, 220, cx + 9, 252], fill=(222, 206, 188))
                d.polygon(
                    [(cx - 62, 254), (cx + 62, 254), (cx + 44, 430), (cx + 84, 640), (cx - 84, 640), (cx - 44, 430)],
                    fill=c,
                )
                d.line([cx, 640, cx, 720], fill=(90, 90, 92), width=8)
                d.ellipse([cx - 46, 704, cx + 46, 726], fill=(90, 90, 92))
        else:  # cafe: bar counter, bottles, pendant lamps, tables
            for q in range(26):
                bx = 60 + q * 35
                d.rectangle(
                    [bx, 236 - rnd.randint(0, 26), bx + 15, 300],
                    fill=rnd.choice([(40, 74, 44), (112, 60, 26), (176, 150, 96), (52, 44, 40)]),
                )
            d.rectangle([40, 300, w - 40, 312], fill=(150, 104, 62))
            d.rectangle([0, 470, w, 690], fill=(64, 40, 26))
            d.rectangle([0, 456, w, 476], fill=(170, 160, 148))
            for k in range(3):
                cx = int(w * (0.2 + 0.3 * k))
                d.line([cx, 0, cx, 116], fill=(20, 18, 16), width=5)
                d.pieslice([cx - 46, 96, cx + 46, 190], 180, 360, fill=(30, 28, 26))
                d.ellipse([cx - 20, 134, cx + 20, 168], fill=(255, 226, 164))
        a = np.asarray(im.filter(ImageFilter.GaussianBlur(1.4)), np.float32) / 255
        lamps = sum(
            np.exp(-(((x - w * c) / (w * 0.17)) ** 2 + ((y - h * 0.2) / (h * 0.42)) ** 2)) for c in (0.2, 0.5, 0.8)
        )
        a = a * (0.34 + 0.55 * lamps[..., None] * np.array([1.0, 0.93, 0.82], np.float32))
        a = (a * 0.62 + a.mean(-1, keepdims=True) * 0.38) * 0.85  # seen through glass: dimmer and greyer
        _save(a, os.path.join(gen, f'display_{i}.jpg'))
    print('shop displays:', DISPLAYS)


# ------------------------------------------------------------------ azulejos
def make_azulejos(tex, S=1024, n=4):
    """four painted tiles, with bumps"""
    t = S // n
    y, x = np.mgrid[0:t, 0:t].astype(np.float32)
    u, v = (x + 0.5) / t - 0.5, (y + 0.5) / t - 0.5
    r, a = np.hypot(u, v), np.arctan2(v, u)
    au, av = np.abs(u), np.abs(v)
    corner = np.hypot(0.5 - au, 0.5 - av)
    white, blue, sky = (0.90, 0.89, 0.84), (0.07, 0.16, 0.42), (0.28, 0.47, 0.68)
    yel, green, ochre = (0.86, 0.62, 0.14), (0.10, 0.36, 0.24), (0.62, 0.30, 0.10)

    def paint(layers):
        out = np.broadcast_to(np.array(layers[0], np.float32), (t, t, 3)).copy()
        for m, c in layers[1:]:
            k = np.clip(m * t * 0.5, 0, 1)[..., None]  # m: signed distance (tile units), positive inside
            out = out * (1 - k) + np.array(c, np.float32) * k
        return out

    star8 = 0.36 - np.minimum(np.maximum(au, av) * 1.0, (au + av) * 0.7071) * 1.18
    petal = 0.30 * np.abs(np.cos(2 * a)) + 0.06 - r
    pats = [
        paint(
            [
                white,
                (star8, blue),
                (star8 - 0.055, white),
                (petal * 0.8 - 0.03, yel),
                (0.075 - r, blue),
                (0.21 - corner, blue),
                (0.17 - corner, sky),
                (0.08 - corner, yel),
            ]
        ),
        paint(
            [
                white,
                (0.02 - np.abs(au - av), green),
                (petal, green),
                (petal - 0.05, white),
                (0.11 - r, ochre),
                (0.06 - r, yel),
                (0.25 - corner, ochre),
                (0.21 - corner, white),
                (0.13 - corner, green),
            ]
        ),
        paint(
            [
                blue,
                (0.46 - (au + av), white),
                (0.41 - (au + av), sky),
                (petal * 0.7, white),
                (0.09 - r, yel),
                (0.05 - r, blue),
                (0.16 - corner, yel),
                (0.11 - corner, blue),
            ]
        ),
    ]
    edge = np.minimum(0.5 - au, 0.5 - av) * t  # px to the joint
    joint = np.clip((edge - 2.0) / 2.0, 0, 1)
    dome = np.clip(edge / 9.0, 0, 1) ** 0.5
    for i, p in enumerate(pats):
        rng = np.random.default_rng(40 + i)
        D, Rr, H = np.zeros((S, S, 3), np.float32), np.zeros((S, S), np.float32), np.zeros((S, S), np.float32)
        for j in range(n):
            for k in range(n):
                sl = np.s_[j * t : (j + 1) * t, k * t : (k + 1) * t]
                D[sl] = (p * rng.uniform(0.86, 1.05)) * joint[..., None] + 0.50 * (1 - joint)[..., None]
                Rr[sl] = (0.10 + rng.uniform(0, 0.10)) * joint + 0.85 * (1 - joint)
                H[sl] = dome * 3.0 + (u * rng.normal(0, 3) + v * rng.normal(0, 3))
        D *= (0.93 + 0.12 * _noise(S, S, (9, 9), i))[..., None]
        gx, gy = np.roll(H, -1, 1) - np.roll(H, 1, 1), np.roll(H, -1, 0) - np.roll(H, 1, 0)
        N = np.stack([-gx * 0.5, gy * 0.5, np.ones_like(H)], -1)
        N /= np.linalg.norm(N, axis=-1, keepdims=True)
        _save(D, os.path.join(tex, f'azulejo_{i}_diff.jpg'))
        _save(Rr, os.path.join(tex, f'azulejo_{i}_rough.jpg'))
        _save(N * 0.5 + 0.5, os.path.join(tex, f'azulejo_{i}_nor.jpg'))
    print('azulejos:', len(pats))


# ------------------------------------------------------------------ grime
def make_grime(gen, S=512):
    """dirt that runs down below sills and ledges"""
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    u, v = x / S, y / S
    st = 0.6 * _noise(S, S, (2, 46), 1) + 0.4 * _noise(S, S, (4, 110), 2)
    reach = 0.25 + 0.75 * _noise(S, S, (1, 17), 3)
    ends = np.exp(-(((u - 0.08) / 0.05) ** 2)) + np.exp(-(((u - 0.92) / 0.05) ** 2))  # water runs off the sill ends
    a = np.clip(st * 1.6 - 0.55, 0, 1) * np.clip(1 - v / reach, 0, 1) ** 1.3 * (0.55 + 0.8 * ends)
    a *= np.clip(np.minimum(u, 1 - u) * 25, 0, 1)
    b = (
        np.clip((v - 0.30) / 0.7, 0, 1) ** 1.8 * (0.45 + 0.75 * _noise(S, S, (6, 12), 5, True))
        + np.clip(_noise(S, S, (26, 40), 6, True) - 0.62, 0, 1) * v * 1.3
    )
    b *= np.clip(v * 6, 0, 1)
    for name, al, col in (('sill', a * 0.62, (0.17, 0.14, 0.11)), ('base', b * 0.55, (0.20, 0.17, 0.13))):
        im = np.zeros((S, S, 4), np.float32)
        im[..., :3] = col
        im[..., 3] = np.clip(al, 0, 0.8)
        Image.fromarray((im * 255).astype(np.uint8)).save(os.path.join(gen, f'grime_{name}.png'))
    print('grime: 2')


# ------------------------------------------------------------------ geraniums
def make_geranium(gen, S=512):
    """four bunches of geraniums for the balconies"""
    out = Image.new('RGBA', (S * 2, S * 2), (52, 78, 30, 0))
    for k in range(4):
        rnd = random.Random(70 + k)
        im = Image.new('RGBA', (S, S), (52, 78, 30, 0))
        d = ImageDraw.Draw(im)
        for _ in range(46):  # round, lobed leaves
            cx, cy = rnd.gauss(S * 0.5, S * 0.17), rnd.gauss(S * 0.62, S * 0.14)
            r = rnd.uniform(26, 48)
            g = rnd.uniform(0.7, 1.2)
            ph = rnd.uniform(0, 6.28)
            pts = [
                (
                    cx + r * (0.86 + 0.14 * math.cos(7 * q)) * math.cos(q + ph),
                    cy + r * 0.8 * (0.86 + 0.14 * math.cos(7 * q)) * math.sin(q + ph),
                )
                for q in [i * math.tau / 42 for i in range(42)]
            ]
            d.polygon(pts, fill=(int(58 * g), int(92 * g), int(36 * g), 255))
            pts = [(cx + (px - cx) * 0.62, cy + (py - cy) * 0.62) for px, py in pts]
            d.line(pts + pts[:1], fill=(int(74 * g), int(70 * g), int(34 * g), 255), width=4)
        col = [(196, 22, 28), (214, 40, 70), (226, 96, 130), (206, 30, 26)][k]
        for _ in range(7):  # umbels
            cx, cy = rnd.gauss(S * 0.5, S * 0.2), rnd.uniform(S * 0.14, S * 0.5)
            d.line([cx, cy, S * 0.5 + (cx - S * 0.5) * 0.5, S * 0.72], fill=(86, 108, 50, 255), width=5)
            for _ in range(30):
                q, r = rnd.uniform(0, 6.28), 40 * math.sqrt(rnd.random())
                px, py, s, g = (
                    cx + r * math.cos(q),
                    cy + r * 0.8 * math.sin(q),
                    rnd.uniform(8, 14),
                    rnd.uniform(0.72, 1.12),
                )
                d.ellipse([px - s, py - s, px + s, py + s], fill=tuple(min(255, int(c * g)) for c in col) + (255,))
        out.paste(im, ((k % 2) * S, (k // 2) * S))
    out.save(os.path.join(gen, 'geranium.png'))
    print('geranium: 4')


def make_all(root):
    tex, gen = os.path.join(root, 'textures'), os.path.join(root, 'textures', 'generated')
    make_panes(gen)
    make_displays(gen)
    make_azulejos(tex)
    make_grime(gen)
    make_geranium(gen)


if __name__ == '__main__':
    make_all(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
