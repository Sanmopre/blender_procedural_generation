"""Draws the graffiti, posters and roadworks signs of assets/clutter. The pictures are kept in the repository: run this only to change them.

usage: python scripts/clutter_textures.py <folder with the fonts> [--sheet preview.jpg]
Fonts, all from github.com/google/fonts: Permanent Marker, Rock Salt (Apache 2.0), Sedgwick Ave Display, Bungee, Anton, Bangers, Oswald (OFL 1.1).
Every name, firm and event is invented.
"""

import math, os, random, sys
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
import clutter_atlas as atlas

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = sys.argv[1] if len(sys.argv) > 1 else '.'
OUT = os.path.join(ROOT, 'assets', 'clutter')


def font(n, s):
    """the font n in size s"""
    return ImageFont.truetype(
        os.path.join(
            FONTS,
            {
                'marker': 'PermanentMarker-Regular.ttf',
                'salt': 'RockSalt-Regular.ttf',
                'ave': 'SedgwickAveDisplay-Regular.ttf',
                'bungee': 'Bungee-Regular.ttf',
                'anton': 'Anton-Regular.ttf',
                'bangers': 'Bangers-Regular.ttf',
                'oswald': 'Oswald%5Bwght%5D.ttf',
            }[n],
        ),
        s,
    )


def noise(w, h, cell, seed):
    r = np.random.default_rng(seed)
    a = r.random((h // cell + 3, w // cell + 3)).astype(np.float32)
    return np.asarray(Image.fromarray(a).resize((w + 2 * cell, h + 2 * cell), Image.BICUBIC))[:h, :w]


def grow(m, r):
    """mask widened (r > 0) or thinned by r pixels, with round corners"""
    a = np.asarray(m.filter(ImageFilter.GaussianBlur(abs(r))), np.float32) / 255
    return Image.fromarray((np.clip((a - (0.16 if r > 0 else 0.84)) * 6 + 0.5, 0, 1) * 255).astype(np.uint8))


def word(w, h, text, fnt, size, tilt=0, jitter=0.0, squeeze=1.0, rnd=None):
    """mask with the word filling the cell. jitter: every letter with its own angle and height"""
    f = font(fnt, size)
    L = Image.new('L', (w * 3, h * 3))
    x = w * 0.6
    for ch in text:
        g = Image.new('L', (size * 3, size * 3))
        ImageDraw.Draw(g).text((size * 1.5, size * 1.5), ch, fill=255, font=f, anchor='mm')
        if jitter:
            g = g.rotate(rnd.uniform(-14, 14) * jitter, Image.BICUBIC).resize(
                (int(g.width * rnd.uniform(1, 1 + 0.18 * jitter)), int(g.height * rnd.uniform(1, 1 + 0.3 * jitter))),
                Image.BICUBIC,
            )
        b = f.getlength(ch) * squeeze
        L.paste(
            ImageChops.lighter(
                L.crop(
                    (
                        int(x + b / 2 - g.width / 2),
                        int(h * 1.5 - g.height / 2),
                        int(x + b / 2 - g.width / 2) + g.width,
                        int(h * 1.5 - g.height / 2) + g.height,
                    )
                ),
                g,
            ),
            (
                int(x + b / 2 - g.width / 2),
                int(h * 1.5 - g.height / 2 + (rnd.uniform(-0.06, 0.06) * size * jitter if rnd else 0)),
            ),
        )
        x += b
    L = L.rotate(tilt, Image.BICUBIC)
    L = L.crop(L.getbbox())
    return L


def fitted(m, w, h, pad):
    q = min((w - 2 * pad) / m.width, (h - 2 * pad) / m.height)
    m = m.resize((int(m.width * q), int(m.height * q)), Image.LANCZOS)
    o = Image.new('L', (w, h))
    o.paste(m, ((w - m.width) // 2, (h - m.height) // 2))
    return o


def drips(m, rnd, n, longest):
    """paint that ran down from the lower edges"""
    a = np.asarray(m) > 128
    d = ImageDraw.Draw(m)
    h, w = a.shape
    for _ in range(n):
        x = rnd.randrange(w)
        ys = np.nonzero(a[:, x])[0]
        if len(ys):
            y = int(rnd.choice(ys))
            y = next((k for k in range(y, h) if not a[k, x]), h)
            q = rnd.uniform(0.25, 1) * longest
            r = rnd.uniform(1.2, 2.8)
            y1 = min(y + q, h - 6)
            d.line([(x, y - 6), (x, y1)], fill=255, width=max(1, int(r * 1.4)))
            d.ellipse([x - r, y1 - r, x + r, y1 + r * 1.6], fill=255)
    return m


def layer(im, mask, col, opacity=1.0):
    im.alpha_composite(
        Image.merge('RGBA', [Image.new('L', im.size, c) for c in col] + [mask.point(lambda v: int(v * opacity))])
    )


def spray(mask, soft, seed, speck=0.5):
    """soft edge with a dust of droplets around it"""
    w, h = mask.size
    r = np.random.default_rng(seed)
    a = np.asarray(mask.filter(ImageFilter.GaussianBlur(soft)), np.float32) / 255
    halo = np.asarray(mask.filter(ImageFilter.GaussianBlur(soft * 6 + 4)), np.float32) / 255
    a = np.maximum(a, (r.random((h, w)) < halo**1.5 * 0.16 * speck) * 0.7)
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.5))


def worn(im, seed, strength=0.35):
    """washed out in blotches, with the grain of the wall showing through"""
    w, h = im.size
    a = np.asarray(im, np.float32).copy()
    n = noise(w, h, 90, seed) * 0.6 + noise(w, h, 24, seed + 1) * 0.4
    g = noise(w, h, 3, seed + 2)
    a[..., 3] *= np.clip(1 - strength * np.clip(n * 2 - 0.55, 0, 1) - 0.22 * (g > 0.8), 0, 1)
    a[..., :3] *= (0.93 + 0.10 * noise(w, h, 40, seed + 3))[..., None]
    m = np.minimum(
        np.minimum(np.arange(w), np.arange(w)[::-1])[None], np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
    )  # nothing up to the border of the cell
    a[..., 3] *= np.clip(m / 6, 0, 1)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA')


INK = [
    (18, 18, 20),
    (24, 40, 120),
    (150, 20, 26),
    (16, 80, 58),
    (232, 232, 226),
    (92, 34, 120),
    (18, 18, 20),
    (196, 74, 18),
]


def tag(w, h, i, text, fnt, scrawl=False):
    """one graffiti signature"""
    rnd = random.Random(40 + i)
    im = Image.new('RGBA', (w, h), (*INK[i % 8], 0))
    m = word(w, h, text, fnt, int(h * 0.8), rnd.uniform(2, 11), 0.25, rnd.uniform(0.80, 0.94), rnd)
    m = fitted(m, w, h, int(h * 0.14))
    if not scrawl:
        m = grow(m, 1.6)
        d = ImageDraw.Draw(m)
        k = rnd.randrange(4)
        y = h * rnd.uniform(0.80, 0.86)
        if k == 0:
            d.line([(w * 0.16, y), (w * 0.5, y - 12), (w * 0.86, y - 30)], fill=255, width=9, joint='curve')
        elif k == 1:
            d.arc([w * 0.08, h * 0.5, w * 0.92, h * 0.9], 20, 160, fill=255, width=8)
        elif k == 2:
            d.line(
                [
                    (w * 0.84, h * 0.14),
                    (w * 0.90, h * 0.24),
                    (w * 0.81, h * 0.20),
                    (w * 0.90, h * 0.14),
                    (w * 0.84, h * 0.25),
                ],
                fill=255,
                width=6,
            )
        m = drips(m, rnd, 9, h * 0.3)
    layer(im, spray(m, 1.7 if not scrawl else 0.6, i, 1 if not scrawl else 0.1), INK[i % 8], 0.94)
    return worn(im, i, 0.4)


FILL = [
    ((236, 236, 230), (22, 22, 26)),
    ((228, 186, 40), (150, 26, 30)),
    ((120, 196, 214), (20, 40, 110)),
    ((188, 192, 196), (22, 22, 26)),
]


def throw(w, h, i, text):
    """two-colour bubble letters: a quick fill that misses the edges, then the outline"""
    rnd = random.Random(70 + i)
    im = Image.new('RGBA', (w, h))
    fill, line = FILL[i]
    m = fitted(word(w, h, text, 'bangers', 260, rnd.uniform(-3, 6), 1.0, 0.80, rnd), w, h, 46)
    fat = grow(m, 13)
    body = ImageChops.offset(grow(fat, 2), rnd.randint(-5, 5), rnd.randint(-4, 5))
    n = noise(w, h, 26, i + 5)
    b = np.asarray(body, np.float32) * np.clip(0.72 + n * 0.5, 0, 1)
    layer(im, spray(Image.fromarray(np.clip(b, 0, 255).astype(np.uint8)), 3.5, i), fill)
    # outline of every letter: the edges of the fat word and of the letters inside it
    e = ImageChops.subtract(grow(fat, 3.5), grow(fat, -3.0))
    q = ImageChops.subtract(grow(m, 5), grow(m, 0.8)).point(lambda v: v if v > 90 else 0)
    layer(im, spray(drips(ImageChops.lighter(e, ImageChops.multiply(q, grow(fat, -6))), rnd, 5, 50), 1.6, i + 9), line)
    return worn(im, i + 20, 0.32)


def piece(w, h, i, text):
    """coloured lettering with a cloud behind it, a block shadow, a fading fill and highlights"""
    rnd = random.Random(90 + i)
    im = Image.new('RGBA', (w, h))
    A, B, sh, cloud, glow = [
        ((250, 208, 40), (222, 46, 60), (26, 22, 60), (70, 176, 200), (250, 250, 246)),
        ((110, 226, 190), (52, 72, 190), (24, 20, 34), (238, 126, 160), (252, 250, 236)),
    ][i]
    m = fitted(word(w, h, text, 'bangers', 380, rnd.uniform(-2, 3), 0.9, 0.86, rnd), w, h, 74)
    fat = grow(m, 9)
    c = Image.new('L', (w, h))
    d = ImageDraw.Draw(c)
    for _ in range(34):
        r = rnd.uniform(46, 92)
        x, y = rnd.uniform(90, w - 90), h / 2 + rnd.gauss(0, h * 0.15)
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    layer(im, spray(c, 5, i), cloud, 0.95)
    layer(im, spray(ImageChops.subtract(c, grow(c, -9)), 1.5, i), sh, 0.8)
    s = Image.new('L', (w, h))
    for k in range(26):
        s = ImageChops.lighter(s, ImageChops.offset(grow(fat, 4), -k, k))
    layer(im, s, sh)
    layer(im, grow(fat, 5), glow)
    y = np.linspace(0, 1, h)[:, None]
    n = noise(w, h, 60, i) * 0.35 - 0.17
    t = np.clip((y + n - 0.25) / 0.5, 0, 1)[..., None]
    g = np.array(A, np.float32) * (1 - t) + np.array(B, np.float32) * t
    drops = Image.new('L', (w, h))
    d = ImageDraw.Draw(drops)
    for _ in range(70):
        r = rnd.uniform(3, 15)
        x, yy = rnd.uniform(60, w - 60), rnd.uniform(60, h - 60)
        d.ellipse([x - r, yy - r, x + r, yy + r], fill=255)
    f = Image.fromarray(np.uint8(g)).convert('RGBA')
    f.putalpha(fat)
    im.alpha_composite(f)
    layer(im, ImageChops.multiply(drops, grow(fat, -5)), tuple(min(255, v + 34) for v in A), 0.55)
    q = ImageChops.subtract(grow(m, 5), m)
    layer(im, ImageChops.subtract(grow(fat, 1.2), grow(fat, -3.4)), sh)
    layer(im, ImageChops.multiply(q, grow(fat, -6)), sh, 0.8)
    hi = ImageChops.subtract(grow(m, -4), ImageChops.offset(grow(m, -4), 5, 7))
    layer(
        im,
        ImageChops.multiply(
            hi, Image.fromarray(np.uint8((np.linspace(1, 0, h)[:, None] > 0.5) * np.ones((1, w)) * 255))
        ),
        (255, 255, 255),
        0.85,
    )
    return worn(im, i + 30, 0.16)


def stencil(w, h, i):
    """one figure sprayed through a stencil"""
    m = Image.new('L', (w, h))
    d = ImageDraw.Draw(m)
    c = w / 2

    def P(pts):
        return [(c + x * w, h * 0.5 + y * h) for x, y in pts]

    if i == 0:  # a sitting cat
        d.ellipse([c - 95, 190, c + 95, 420], fill=255)
        d.ellipse([c - 66, 92, c + 66, 214], fill=255)
        d.polygon([(c - 64, 140), (c - 58, 58), (c - 14, 104)], fill=255)
        d.polygon([(c + 64, 140), (c + 58, 58), (c + 14, 104)], fill=255)
        d.arc([c + 30, 290, c + 190, 430], 200, 100, fill=255, width=24)
        for s in (-1, 1):
            d.ellipse([c + s * 28 - 13, 140, c + s * 28 + 13, 160], fill=0)
        d.rectangle([c - 5, 330, c + 5, 420], fill=0)
        d.rectangle([c - 70, 214, c + 70, 222], fill=0)
    elif i == 1:  # a paper boat on waves
        d.polygon(P([(-0.34, 0.02), (0.34, 0.02), (0.22, 0.18), (-0.22, 0.18)]), fill=255)
        d.polygon(P([(-0.02, -0.02), (-0.02, -0.32), (-0.24, -0.02)]), fill=255)
        d.polygon(P([(0.02, -0.02), (0.02, -0.32), (0.24, -0.02)]), fill=255)
        for k in range(3):
            d.line(
                [(60 + x, h * 0.74 + k * 26 + 8 * math.sin(x / 22 + k)) for x in range(0, w - 120, 4)],
                fill=255,
                width=9,
            )
    elif i == 2:  # a swallow
        d.polygon(
            P(
                [
                    (-0.36, -0.24),
                    (-0.06, -0.04),
                    (0.02, -0.30),
                    (0.12, -0.02),
                    (0.36, 0.00),
                    (0.28, 0.05),
                    (0.12, 0.10),
                    (-0.02, 0.16),
                    (-0.30, 0.34),
                    (-0.14, 0.14),
                    (-0.36, 0.24),
                    (-0.12, 0.04),
                ]
            ),
            fill=255,
        )
        d.rectangle([c + 40, h * 0.44, c + 48, h * 0.62], fill=0)
    else:
        for k, t in enumerate(('MENOS', 'PRISA')):
            q = fitted(word(w, 200, t, 'anton', 180), w, 190, 16)
            m.paste(q, (0, 70 + k * 180))
        for x in range(0, w, 128):
            d.rectangle([x + 60, 0, x + 66, h], fill=0)
        d.text((c, 462), 'más calle', fill=255, font=font('anton', 54), anchor='mm')
    im = Image.new('RGBA', (w, h))
    col = [(20, 20, 22), (24, 62, 120), (20, 20, 22), (160, 26, 28)][i]
    layer(im, spray(m, 1.4, i, 0.9), col, 0.9)
    return worn(im, i + 50, 0.35)


# ------------------------------------------------------------------ paper
def paper(im, seed, torn=0.0, ragged=1.0):
    """wrinkles from the paste, sun, corners that came off"""
    w, h = im.size
    a = np.asarray(im.convert('RGB'), np.float32) / 255
    n = noise(w, h, 34, seed) * 0.6 + noise(w, h, 11, seed + 1) * 0.4
    gx = np.gradient(n, axis=1) * 5 + np.gradient(n, axis=0) * 4
    a = a * (1 + np.clip(gx * 0.5, -0.08, 0.08))[..., None]
    f = 0.10 + 0.16 * noise(w, h, 150, seed + 2)[..., None]
    a = a * (1 - f) + np.array([0.80, 0.77, 0.68], np.float32) * f
    e = np.minimum(
        np.minimum(np.arange(w), np.arange(w)[::-1])[None], np.minimum(np.arange(h), np.arange(h)[::-1])[:, None]
    ).astype(np.float32)
    mask = e > 5 + ragged * 5 * noise(w, h, 7, seed + 3)
    r = random.Random(seed)
    for _ in range(int(1 + torn * 3)):  # corners and edges
        cx, cy = r.choice([0, w]), r.choice([0, h])
        q = r.uniform(0.10, 0.22 + 0.5 * torn) * w
        yy, xx = np.mgrid[0:h, 0:w]
        mask &= np.hypot((xx - cx) * r.uniform(0.7, 1.4), (yy - cy) * r.uniform(0.6, 1.2)) > q * (
            0.7 + 0.6 * noise(w, h, 18, seed + 4)
        )
    if torn > 0.5:
        big = noise(w, h, 95, seed + 6) * 0.7 + noise(w, h, 22, seed + 7) * 0.3
        gone = big > np.quantile(big, 1 - torn * 0.62)
        core = Image.fromarray(np.uint8(gone * 255)).filter(ImageFilter.MaxFilter(15))
        lip = (np.asarray(core) > 0) & ~gone
        mask &= ~gone
        a = np.where(
            lip[..., None], np.array([0.84, 0.82, 0.76]) * (1 + gx[..., None] * 0.8), a
        )  # the white of the paper at the tear
    o = np.dstack([np.clip(a, 0, 1), mask]) * 255
    return Image.fromarray(o.astype(np.uint8), 'RGBA')


def poster(w, h, i):
    """one poster for an invented event"""
    im = Image.new('RGB', (w, h), (236, 230, 214))
    d = ImageDraw.Draw(im)
    c = w / 2

    def T(t, y, f, s, col, an='mm', x=None):
        return d.text((c if x is None else x, y), t, fill=col, font=fit(t, f, s), anchor=an)

    def fit(t, f, s):
        while font(f, s).getlength(t) > w - 40:
            s -= 2
        return font(f, s)

    k = i % 10
    if k == 0:
        d.rectangle([0, 0, w, h], fill=(20, 30, 62))
        d.ellipse([60, 120, 340, 400], fill=(232, 92, 44))
        for q in range(7):
            d.rectangle([40 + q * 48, 250 - 14 * q % 60, 62 + q * 48, 430], fill=(246, 214, 90))
        T('JAZZ', 70, 'anton', 110, (246, 236, 214))
        T('NOCHES DEL PATIO', 470, 'oswald', 40, (246, 214, 90))
        T('12 - 15 JUNIO', 522, 'oswald', 34, (246, 236, 214))
    elif k == 1:
        d.rectangle([0, 0, w, h], fill=(214, 30, 40))
        for q in range(12):
            a = q * math.tau / 12
            d.polygon(
                [
                    (c, 270),
                    (c + 420 * math.cos(a), 270 + 420 * math.sin(a)),
                    (c + 420 * math.cos(a + 0.26), 270 + 420 * math.sin(a + 0.26)),
                ],
                fill=(248, 206, 60),
            )
        d.ellipse([90, 160, 310, 380], fill=(250, 244, 226))
        T('CIRCO', 255, 'bangers', 96, (214, 30, 40))
        T('ALBA', 320, 'bangers', 58, (30, 30, 34))
        d.rectangle([0, 455, w, h], fill=(30, 30, 34))
        T('GRAN CARPA', 492, 'anton', 46, (248, 206, 60))
        T('todos los días', 535, 'oswald', 26, (250, 244, 226))
    elif k == 2:
        d.rectangle([0, 0, w, h], fill=(244, 240, 228))
        for q in range(9):
            d.arc(
                [40 + q * 14, 60 + q * 14, 360 - q * 14, 380 - q * 14],
                q * 40,
                q * 40 + 250,
                fill=[(16, 16, 18), (226, 60, 110), (30, 120, 180)][q % 3],
                width=9,
            )
        T('SONIDO', 430, 'bungee', 66, (16, 16, 18))
        T('ELECTRÓNICA / 23 H', 482, 'oswald', 34, (226, 60, 110))
        T('NAVE 9', 526, 'oswald', 34, (16, 16, 18))
    elif k == 3:  # the lost cat, photocopied
        d.rectangle([0, 0, w, h], fill=(240, 240, 236))
        T('PERDIDO', 48, 'anton', 74, (20, 20, 20))
        d.rectangle([60, 100, 340, 350], fill=(120, 120, 118))
        d.ellipse([140, 170, 260, 290], fill=(44, 44, 44))
        d.polygon([(148, 200), (150, 130), (196, 176)], fill=(44, 44, 44))
        d.polygon([(252, 200), (250, 130), (204, 176)], fill=(44, 44, 44))
        d.ellipse([110, 270, 290, 420], fill=(44, 44, 44))
        d.rectangle([60, 350, 340, 425], fill=(240, 240, 236))
        for s in (-1, 1):
            d.ellipse([c + s * 28 - 10, 216, c + s * 28 + 10, 234], fill=(216, 216, 206))
        T('Se llama MISTO', 385, 'oswald', 42, (20, 20, 20))
        T('muy bueno, collar rojo', 430, 'oswald', 30, (20, 20, 20))
        for q in range(9):
            if q not in (2, 5, 6):
                d.rectangle([8 + q * 43, 470, 46 + q * 43, h], outline=(120, 120, 120), width=2)
            else:
                d.rectangle([8 + q * 43, 470, 48 + q * 43, h], fill=(150, 144, 130))
    elif k == 4:
        d.rectangle([0, 0, w, h], fill=(18, 110, 104))
        d.polygon([(0, 330), (130, 180), (220, 300), (300, 210), (w, 330), (w, h), (0, h)], fill=(240, 176, 70))
        d.ellipse([250, 60, 340, 150], fill=(246, 236, 210))
        T('CINE DE', 60, 'anton', 62, (246, 236, 210), 'lm', 24)
        T('VERANO', 126, 'anton', 74, (246, 236, 210), 'lm', 24)
        T('PLAZA NUEVA · 22 H', 440, 'oswald', 38, (18, 60, 60))
        T('ENTRADA LIBRE', 496, 'anton', 50, (150, 40, 30))
    elif k == 5:
        d.rectangle([0, 0, w, h], fill=(250, 214, 0))
        T('PORTES', 120, 'anton', 118, (16, 16, 18))
        T('Y MUDANZAS', 210, 'anton', 62, (200, 20, 30))
        d.rectangle([90, 280, 270, 370], fill=(16, 16, 18))
        d.polygon([(275, 310), (315, 310), (340, 340), (340, 370), (275, 370)], fill=(16, 16, 18))
        for x in (135, 300):
            d.ellipse([x - 20, 352, x + 20, 392], fill=(250, 214, 0), outline=(16, 16, 18), width=9)
        T('600 000 000', 470, 'anton', 72, (16, 16, 18))
        T('económico y rápido', 528, 'oswald', 32, (16, 16, 18))
    elif k == 6:
        d.rectangle([0, 0, w, h], fill=(238, 226, 204))
        d.rectangle([24, 24, w - 24, h - 24], outline=(130, 24, 34), width=5)
        d.polygon([(200, 90), (270, 330), (330, 430), (90, 430), (150, 320)], fill=(150, 24, 34))
        d.ellipse([170, 70, 226, 130], fill=(40, 24, 20))
        d.arc([190, 60, 330, 240], 170, 300, fill=(60, 34, 26), width=14)
        T('FLAMENCO', 470, 'anton', 72, (130, 24, 34))
        T('PEÑA LA ZARZA', 520, 'oswald', 28, (40, 24, 20))
    elif k == 7:
        for q in range(12):
            d.rectangle(
                [0, q * 48, w, q * 48 + 48],
                fill=[(24, 24, 28), (238, 86, 60), (244, 238, 224), (60, 150, 170)][(q * 7 + q // 3) % 4],
            )
        d.rectangle([40, 170, 360, 390], fill=(244, 238, 224))
        T('LIVE', 235, 'bungee', 90, (24, 24, 28))
        T('LOS IMANES', 305, 'oswald', 46, (238, 86, 60))
        T('+ GRAVA', 354, 'oswald', 36, (24, 24, 28))
    elif k == 8:
        d.rectangle([0, 0, w, h], fill=(232, 236, 240))
        d.ellipse([-60, -40, 260, 280], fill=(66, 110, 190))
        d.ellipse([170, 170, 460, 460], fill=(240, 170, 180))
        T('EXPO', 330, 'anton', 120, (20, 24, 40))
        T('LUZ Y BARRO', 430, 'oswald', 46, (20, 24, 40))
        T('MUSEO DEL BARRIO', 500, 'oswald', 30, (20, 24, 40))
    else:
        d.rectangle([0, 0, w, h], fill=(120, 40, 130))
        T('SALSA', 110, 'bangers', 120, (252, 220, 80))
        T('BACHATA', 210, 'bangers', 80, (252, 246, 236))
        T('CLASES', 330, 'anton', 84, (120, 230, 210))
        T('martes y jueves', 400, 'oswald', 36, (252, 246, 236))
        T('1ª GRATIS', 490, 'anton', 62, (252, 220, 80))
    return paper(im, 500 + i, torn=0 if i < 6 else 0.35 if i < 10 else 0.7 + 0.06 * (i % 5))


def notice(w, h, top, col):
    """a notice with a title and lines of text"""
    im = Image.new('RGB', (w, h), col)
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, w - 11, h - 11], outline=(250, 250, 246), width=6)
    q = top.split(' ')
    lines = q if len(q) > 1 else [top]
    for i, t in enumerate(lines):
        s = 110
        while font('anton', s).getlength(t) > w - 50:
            s -= 2
        d.text(
            (w / 2, 78 + 92 * i + (46 if len(lines) == 1 else 0)),
            t,
            fill=(250, 250, 246),
            font=font('anton', s),
            anchor='mm',
        )
    d.rectangle([28, h - 102, w - 28, h - 30], fill=(250, 250, 246))
    d.text((w / 2, h - 66), '600 000 000', fill=col, font=font('anton', 50), anchor='mm')
    return paper(im, w + len(top), 0, 0.1)


def sign(name, w, h):
    """one traffic sign of the roadworks"""
    im = Image.new('RGBA', (w, h))
    d = ImageDraw.Draw(im)
    c = w / 2
    K = (18, 18, 20)
    if name in ('works', 'narrow'):  # red triangle on yellow

        def P(q):
            return [(c, 26 + q * 1.7), (w - 14 - q * 1.5, h - 60 - q * 0.85), (14 + q * 1.5, h - 60 - q * 0.85)]

        d.polygon(P(0), fill=(196, 18, 24))
        d.polygon(P(38), fill=(246, 190, 20))
        if name == 'works':  # a digger with a shovel and a heap
            d.ellipse([232, 176, 276, 220], fill=K)
            d.line([(250, 224), (224, 300)], fill=K, width=36)
            d.line([(224, 300), (260, 340), (250, 400)], fill=K, width=22)
            d.line([(222, 300), (190, 350), (176, 400)], fill=K, width=22)
            d.line([(246, 236), (292, 280)], fill=K, width=17)
            d.line([(238, 268), (330, 352)], fill=K, width=10)
            d.pieslice([300, 344, 400, 456], 180, 360, fill=K)
        else:
            for s in (-1, 1):
                d.line(
                    [(c + s * 52, 396), (c + s * 52, 330), (c + s * 24, 280), (c + s * 24, 210)],
                    fill=K,
                    width=20,
                    joint='curve',
                )
    elif name.startswith('walk'):
        d.rounded_rectangle([4, 4, w - 5, h - 5], 18, fill=(246, 190, 20), outline=K, width=9)
        s = -1 if name.endswith('left') else 1
        x = c - s * 130
        d.ellipse([x - 18, 34, x + 18, 70], fill=K)
        d.line([(x, 76), (x, 140)], fill=K, width=34)
        d.line([(x, 136), (x + 26, 212)], fill=K, width=18)
        d.line([(x, 136), (x - 26, 212)], fill=K, width=18)
        d.line([(x - 34, 118), (x, 88), (x + 34, 118)], fill=K, width=13)
        a = c + s * 40
        d.rectangle([min(a, a + s * 100), 108, max(a, a + s * 100), 146], fill=K)
        d.polygon([(a + s * 170, 127), (a + s * 92, 66), (a + s * 92, 188)], fill=K)
    else:
        i = int(name[-1])
        a, b = [((22, 70, 140), (250, 250, 248)), ((226, 96, 20), (250, 250, 248))][i]
        d.rectangle([0, 0, w, h], fill=a)
        d.text((c, 74), ['ANDAMIOS NORTE', 'OBRAS & VIAL'][i], fill=b, font=font('anton', 74), anchor='mm')
        d.text(
            (c, 144),
            ['rehabilitación de fachadas', 'pavimentos y zanjas'][i],
            fill=b,
            font=font('oswald', 38),
            anchor='mm',
        )
    return im


def net(n=512):
    """debris netting, one picture = 0.6 m: a fine weave with stronger threads, half see-through"""
    y, x = np.mgrid[0:n, 0:n]

    def t(v, p, w):
        return (np.minimum(v % p, p - v % p) < w).astype(np.float32)

    a = 0.52 + 0.26 * np.maximum(t(x, 8, 1.5), t(y, 8, 1.5)) + 0.16 * np.maximum(t(x, 128, 3), t(y, 128, 3))
    c = np.array([34, 116, 84], np.float32) * (0.86 + 0.2 * np.maximum(t(x, 8, 2), t(y, 16, 2)))[..., None]
    return Image.fromarray(np.dstack([np.clip(c, 0, 255), a * 255]).astype(np.uint8), 'RGBA')


def main():
    os.makedirs(OUT, exist_ok=True)
    sheets = {k: Image.new('RGBA', s) for k, s in atlas.SIZE.items()}

    def put(name, im):
        p, x, y, w, h = atlas.CELL[name]
        assert im.size == (w, h), (name, im.size, (w, h))
        sheets[p].paste(im, (x, y))

    for i, n in enumerate(atlas.PIECES):
        put(n, piece(1024, 512, i, ['TRAZO', 'OLEAJE'][i]))
    for i, n in enumerate(atlas.THROWS):
        put(n, throw(512, 384, i, ['NUBA', 'MIRLO', 'SURO', 'OKA'][i]))
    for i, n in enumerate(atlas.TAGS):
        put(
            n,
            tag(
                512,
                256,
                i,
                ['Zeko7', 'nuba', 'Mirlo', 'OKA13', 'trazo', 'Lune*', 'SURO', 'pikko'][i],
                ['ave', 'marker', 'ave', 'salt', 'ave', 'marker', 'ave', 'marker'][i],
            ),
        )
    for i, n in enumerate(atlas.STENCILS):
        put(n, stencil(512, 512, i))
    for i, n in enumerate(atlas.SCRAWLS):
        put(
            n,
            tag(
                256,
                128,
                i + 11,
                ['Leo+Ana', 'zk7', 'nuba', 'oka', 'hola', 'M13', 'suro', '*lu*'][i],
                ['marker', 'ave', 'salt', 'marker', 'salt', 'ave', 'ave', 'marker'][i],
                True,
            ),
        )
    for i, n in enumerate(atlas.POSTERS):
        put(n, poster(400, 566, i))
    for n, t, c in (
        ('sale_es', 'SE VENDE', (204, 40, 26)),
        ('let_es', 'SE ALQUILA', (24, 84, 150)),
        ('sale_en', 'FOR SALE', (204, 40, 26)),
        ('let_en', 'TO LET', (24, 84, 150)),
        ('sale_de', 'ZU VERKAUFEN', (204, 40, 26)),
        ('let_de', 'ZU VERMIETEN', (24, 84, 150)),
    ):
        put(n, notice(341, 341, t, c))
    for n, (p, _, _, w, h) in atlas.CELL.items():
        if p == 'signs':
            put(n, sign(n, w, h))
    for k, im in sheets.items():
        a = np.asarray(im).copy()  # colour under the transparent parts: no dark seams in the smaller sizes
        blur = np.zeros(a.shape[:2] + (3,), np.float32)
        tot = np.zeros(a.shape[:2], np.float32) + 1e-4
        al = a[..., 3].astype(np.float32) / 255
        for r in (2, 8, 30):

            def f(q):
                return np.asarray(Image.fromarray(q).filter(ImageFilter.GaussianBlur(r)))

            blur += np.dstack([f((a[..., c] * al).astype(np.uint8)) for c in range(3)]) / r
            tot += f((al * 255).astype(np.uint8)) / 255 / r
        soft = np.clip(blur / tot[..., None], 0, 255)
        a[..., :3] = np.where((a[..., 3] < 8)[..., None], soft, a[..., :3]).astype(np.uint8)
        Image.fromarray(a, 'RGBA').save(os.path.join(OUT, f'{k}.png'), optimize=True)
        print(k, os.path.getsize(os.path.join(OUT, f'{k}.png')) // 1024, 'KB')
    net().save(os.path.join(OUT, 'net.png'), optimize=True)
    if '--sheet' in sys.argv:
        s = Image.new('RGB', (3072, 2048), (176, 160, 136))
        for i, k in enumerate(('graffiti', 'posters', 'signs')):
            q = sheets[k].resize((1024, 1024)) if k != 'signs' else sheets[k]
            s.paste(q, (1024 * i, 0), q)
        s.crop((0, 0, 3072, 1024)).save(sys.argv[sys.argv.index('--sheet') + 1])


if __name__ == '__main__':
    main()
