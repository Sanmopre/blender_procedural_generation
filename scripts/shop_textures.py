"""Draws the two pictures of the shops (scripts/shop_atlas.py says where everything goes): packets, labels, books, posters, menus, cloth,
meat, fish, bread, floors; flowers and stickers with alpha. All invented, CC0. Called by scripts/make_textures.py.
"""

import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import shop_atlas as A
from decor_textures import _noise

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS = os.path.join(ROOT, 'assets', 'fonts')
C = A.COLOURS
Q = 2  # drawn twice as large, then reduced
BRIGHT = [
    'red',
    'orange',
    'yellow',
    'green',
    'blue',
    'navy',
    'purple',
    'rose',
    'teal',
    'wine',
    'sky',
    'cream',
    'white',
    'olive',
    'brown',
    'pink',
    'mustard',
    'mint',
]


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name + '.ttf'), int(size))


def write(d, xy, text, f, size, fill, maxw=None, anchor='mm'):
    t = font(f, size)
    while maxw and d.textlength(text, t) > maxw and size > 5:
        size *= 0.92
        t = font(f, size)
    d.text(xy, text, font=t, fill=fill, anchor=anchor)


def mix(a, b, t):
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))


def shade(im, seed, amount=0.10, rows=5, cols=5):
    a = np.asarray(im.convert('RGB'), np.float32)
    n = _noise(a.shape[0], a.shape[1], (rows, cols), seed)[..., None] - 0.5
    return Image.fromarray(np.clip(a * (1 + amount * 2 * n), 0, 255).astype(np.uint8))


def rounded(im, k=0.35):
    """darker towards the left and right edges, like something round"""
    a = np.asarray(im, np.float32)
    x = np.linspace(-1, 1, a.shape[1])[None, :, None]
    return Image.fromarray((a * (1 - k * np.abs(x) ** 2.5)).astype(np.uint8))


# ------------------------------------------------------------------ one drawing per kind of cell: f(w, h, i, rnd) -> picture
def plain(w, h, name, rnd):
    return shade(Image.new('RGB', (w, h), C[name]), hash(name) % 1000 if False else sum(map(ord, name)), 0.04)


def matter(w, h, n, rnd):
    """surface of a material: bread, wood, cloth, paper..."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    s = sum(map(ord, n))

    def nz(r, c, k=0):
        return _noise(h, w, (r, c), s + k)

    def col(*c):
        return np.array(c, np.float32) / 255

    if n in ('oak', 'walnut', 'pine', 'painted'):  # four boards
        b = np.floor(v * 4)
        f = (v * 4) % 1
        base = {
            'oak': col(176, 128, 78),
            'walnut': col(84, 52, 32),
            'pine': col(206, 164, 108),
            'painted': col(214, 212, 200),
        }[n]
        g = 0.5 * nz(90, 3) + 0.3 * nz(160, 5, 1) + 0.2 * nz(8, 3, 2)
        a = (
            base * (0.80 + 0.36 * g + 0.07 * np.sin(b * 2.3))[..., None]
            if n != 'painted'
            else base * (0.90 + 0.14 * g)[..., None]
        )
        a = a * np.where((f < 0.03), 0.45, 1)[..., None]
    elif n in ('metro', 'green_tile'):
        r = np.floor(v * 8)
        f = (v * 8) % 1
        q = (u * 4 + 0.5 * (r % 2)) % 1
        k = np.floor(u * 4 + 0.5 * (r % 2)) + r * 7
        base = col(232, 232, 226) if n == 'metro' else col(38, 92, 70)
        e = np.minimum(np.minimum(f, 1 - f) / 8, np.minimum(q, 1 - q) / 4)
        a = base * (0.93 + 0.09 * np.sin(k * 12.9))[..., None]
        a = np.where(
            (e < 0.0045)[..., None],
            col(150, 148, 140) if n == 'metro' else col(20, 44, 36),
            a * (1 + 0.10 * (e < 0.011))[..., None],
        )
    elif n in ('marble', 'slate'):
        m = np.abs(np.sin((u * 5 + v * 3 + 2.6 * nz(5, 5) + 1.2 * nz(12, 12, 1)) * 3.1)) ** 0.25
        a = (col(228, 226, 220) if n == 'marble' else col(52, 56, 60)) * (
            0.70 + 0.30 * m if n == 'marble' else 0.9 + 0.25 * nz(20, 20)
        )[..., None]
    elif n == 'terrazzo':
        im = Image.new('RGB', (w, h), (206, 198, 184))
        d = ImageDraw.Draw(im)
        for _ in range(900):
            px, py, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(2, 9)
            t = [
                (px + r * rnd.uniform(0.5, 1) * math.cos(q), py + r * rnd.uniform(0.5, 1) * math.sin(q))
                for q in (0, 1.2, 2.5, 3.8, 5)
            ]
            d.polygon(
                t, fill=rnd.choice([(150, 90, 70), (110, 108, 104), (238, 234, 226), (168, 140, 100), (80, 76, 74)])
            )
        return im
    elif n in ('checker', 'hydraulic'):
        k = (np.floor(u * 4) + np.floor(v * 4)) % 2
        fu, fv = (u * 4) % 1 - 0.5, (v * 4) % 1 - 0.5
        if n == 'checker':
            a = np.where(k[..., None] > 0, col(34, 34, 36), col(222, 218, 206)) * (0.92 + 0.14 * nz(6, 6))[..., None]
        else:
            r, t = np.hypot(fu, fv), np.arctan2(fv, fu)
            st = r < 0.24 + 0.12 * np.cos(4 * t)
            c = np.hypot(0.5 - np.abs(fu), 0.5 - np.abs(fv)) < 0.24
            a = (
                np.where(st[..., None], col(150, 62, 46), np.where(c[..., None], col(52, 76, 92), col(214, 200, 170)))
                * (0.88 + 0.18 * nz(7, 7))[..., None]
            )
        e = np.minimum(0.5 - np.abs(fu), 0.5 - np.abs(fv))
        a = np.where((e < 0.012)[..., None], a * 0.6, a)
    elif n == 'concrete':
        a = col(150, 146, 138) * (0.78 + 0.3 * nz(6, 6) + 0.14 * nz(60, 60, 1))[..., None]
    elif n == 'carpet':
        a = col(120, 40, 46) * (0.75 + 0.5 * np.random.default_rng(3).random((h, w)))[..., None]
    elif n == 'brick':
        r = np.floor(v * 7)
        f = (v * 7) % 1
        q = (u * 3 + 0.5 * (r % 2)) % 1
        k = np.floor(u * 3 + 0.5 * (r % 2)) + r * 5
        a = col(150, 76, 54) * (0.8 + 0.2 * np.sin(k * 7.7) + 0.25 * nz(40, 40))[..., None]
        a = np.where(((f < 0.08) | (q < 0.03))[..., None], col(168, 158, 142), a)
    elif n == 'paper':  # damask
        t = np.sin(u * 8 * math.pi) * np.sin(v * 8 * math.pi) + 0.5 * np.sin(u * 24 * math.pi) * np.sin(
            v * 16 * math.pi
        )
        a = np.where((t > 0.35)[..., None], col(70, 104, 92), col(48, 78, 70))
    else:  # stripes
        a = np.where((((u * 8) % 1) < 0.5)[..., None], col(228, 218, 196), col(196, 178, 146))
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


WORDS = [
    'MORAVIA',
    'ALBA',
    'TREBOL',
    'NIEVA',
    'ORO',
    'BRISA',
    'VERGEL',
    'SOLANA',
    'LUMBRE',
    'PINAR',
    'AZAHAR',
    'MONTE',
    'CIELO',
    'RIBERA',
    'AURA',
    'TILO',
    'NORTE',
    'DUNA',
]


def pack(w, h, i, rnd):
    """front of a packet"""
    a, b = C[BRIGHT[(i * 5) % 18]], C[BRIGHT[(i * 7 + 3) % 18]]
    im = Image.new('RGB', (w, h), a)
    d = ImageDraw.Draw(im)
    k = i % 6
    ink = (255, 255, 255) if sum(a) < 420 else (30, 26, 30)
    if k == 0:
        d.ellipse([w * 0.1, h * 0.42, w * 0.9, h * 0.95], fill=b)
        d.ellipse([w * 0.28, h * 0.56, w * 0.72, h * 0.84], fill=mix(b, (255, 255, 255), 0.5))
    elif k == 1:
        d.rectangle([0, h * 0.5, w, h], fill=b)
        d.polygon([(0, h * 0.5), (w, h * 0.38), (w, h * 0.52), (0, h * 0.62)], fill=(255, 255, 255))
    elif k == 2:
        for q in range(9):
            d.line([(q * w / 5 - w * 0.5, h), (q * w / 5, h * 0.45)], fill=b, width=int(w * 0.06))
    elif k == 3:
        d.rectangle([w * 0.12, h * 0.45, w * 0.88, h * 0.9], fill=(250, 246, 236))
        d.ellipse([w * 0.3, h * 0.52, w * 0.7, h * 0.8], fill=b)
    elif k == 4:
        for _ in range(26):
            x, y, r = rnd.uniform(0, w), rnd.uniform(h * 0.45, h), rnd.uniform(w * 0.05, w * 0.12)
            d.ellipse([x - r, y - r, x + r, y + r], fill=mix(b, (255, 255, 255), rnd.random() * 0.5))
    else:
        d.polygon([(w * 0.5, h * 0.42), (w * 0.92, h * 0.7), (w * 0.5, h * 0.95), (w * 0.08, h * 0.7)], fill=b)
    write(
        d,
        (w / 2, h * 0.19),
        WORDS[i % 18],
        ['alfa-slab-one', 'lobster', 'bebas-neue', 'fredoka', 'playfair-display'][i % 5],
        h * 0.2,
        ink,
        w * 0.88,
    )
    write(
        d,
        (w / 2, h * 0.33),
        rnd.choice(['100%', 'EXTRA', 'BIO', 'Nº 5', 'CLASSIC', '500 g', 'XXL']),
        'josefin-sans',
        h * 0.08,
        ink,
        w * 0.8,
    )
    d.rectangle([0, 0, w - 1, h - 1], outline=mix(a, (0, 0, 0), 0.3), width=2)
    return im


def label(w, h, i, rnd):
    """label of a bottle or jar"""
    a = C[['cream', 'white', 'wine', 'black', 'cream', 'gold', 'white', 'green'][i % 8]]
    dark = sum(a) < 380
    ink = C['gold'] if dark else C[['wine', 'navy', 'choc', 'green'][i % 4]]
    im = Image.new('RGB', (w, h), a)
    d = ImageDraw.Draw(im)
    d.rectangle([w * 0.04, h * 0.06, w * 0.96, h * 0.94], outline=ink, width=3)
    write(
        d,
        (w / 2, h * 0.36),
        ['Solera', 'Reserva', 'Casa Tilo', 'Monte Alba', 'Vermut', 'Anis', 'Gran Duna', 'La Ribera'][i % 8],
        ['great-vibes', 'playfair-display', 'cinzel', 'lobster'][i % 4],
        h * 0.32,
        ink,
        w * 0.84,
    )
    write(d, (w / 2, h * 0.68), str(1890 + i * 7), 'josefin-sans', h * 0.15, ink)
    d.line([w * 0.2, h * 0.82, w * 0.8, h * 0.82], fill=ink, width=2)
    return im


def spines(w, h, i, rnd):
    """a row of books"""
    im = Image.new('RGB', (w, h), (26, 18, 14))
    d = ImageDraw.Draw(im)
    x = 0
    while x < w - 12:
        t, k = rnd.uniform(0.022, 0.055) * w, rnd.uniform(0.74, 0.97)
        c = C[rnd.choice(BRIGHT if i < 3 else ['wine', 'brown', 'olive', 'navy', 'tan', 'choc', 'green'])]
        c = mix(c, (90, 80, 70), 0.25)
        d.rectangle([x, h * (1 - k), min(w, x + t), h], fill=c)
        d.rectangle([x, h * (1 - k), x + 2, h], fill=mix(c, (0, 0, 0), 0.5))
        d.rectangle([x + t * 0.3, h * (1 - k), x + t * 0.5, h], fill=mix(c, (255, 255, 255), 0.12))
        q = C['gold'] if rnd.random() < 0.5 else (240, 236, 226)
        for z in (0.12, 0.18, 0.82):
            d.rectangle([x + 3, h * (1 - k + k * z), x + t - 2, h * (1 - k + k * z) + 3], fill=q)
        if t > 22:
            s = Image.new('RGBA', (int(h * k * 0.5), int(t * 0.7)), (0, 0, 0, 0))
            write(
                ImageDraw.Draw(s), (s.width / 2, s.height / 2), rnd.choice(WORDS), 'oswald', s.height * 0.8, q, s.width
            )
            s = s.rotate(90, expand=True)
            im.paste(s, (int(x + t * 0.15), int(h * (1 - k + k * 0.26))), s)
        x += t + 1
    return im


def cover(w, h, i, rnd):
    """cover of a book"""
    a, b, c = (C[BRIGHT[(i * k + o) % 18]] for k, o in ((5, 1), (7, 4), (11, 9)))
    im = Image.new('RGB', (w, h), a)
    d = ImageDraw.Draw(im)
    k = i % 4
    ink = (255, 255, 255) if sum(a) < 420 else (24, 22, 26)
    if k == 0:
        d.ellipse([w * 0.2, h * 0.35, w * 0.8, h * 0.35 + w * 0.6], fill=b)
        d.rectangle([0, h * 0.72, w, h], fill=c)
    elif k == 1:
        [
            d.polygon(
                [(0, h * (0.5 + 0.1 * q)), (w * 0.5, h * (0.38 + 0.1 * q)), (w, h * (0.52 + 0.1 * q)), (w, h), (0, h)],
                fill=mix(b, c, q / 4),
            )
            for q in range(5)
        ]
    elif k == 2:
        d.rectangle([w * 0.12, h * 0.34, w * 0.88, h * 0.86], fill=b)
        d.ellipse([w * 0.32, h * 0.42, w * 0.68, h * 0.62], fill=c)
        d.polygon([(w * 0.2, h * 0.86), (w * 0.5, h * 0.58), (w * 0.8, h * 0.86)], fill=c)
    else:
        [
            d.line(
                [(rnd.uniform(0, w), h * 0.35), (rnd.uniform(0, w), h)],
                fill=rnd.choice([b, c]),
                width=int(rnd.uniform(3, 14)),
            )
            for _ in range(16)
        ]
    write(
        d,
        (w / 2, h * 0.13),
        ['La casa', 'Noche', 'Marea', 'El tilo', 'Luz', 'Norte', 'Azul', 'Ocho'][i % 8],
        ['playfair-display', 'bebas-neue', 'abril-fatface', 'special-elite'][i // 4 % 4],
        h * 0.17,
        ink,
        w * 0.86,
    )
    write(d, (w / 2, h * 0.26), 'A. ' + rnd.choice(['Vega', 'Soler', 'Roca', 'Luna']), 'josefin-sans', h * 0.07, ink)
    return im


def person_art(d, cx, y0, y1, skin, hair, cloth, w):
    r = w * 0.16
    d.ellipse([cx - r * 1.35, y0, cx + r * 1.35, y0 + r * 3.1], fill=hair)
    d.rectangle([cx - r * 0.4, y0 + r * 2.2, cx + r * 0.4, y0 + r * 3.4], fill=mix(skin, (0, 0, 0), 0.15))
    d.ellipse([cx - r, y0 + r * 0.5, cx + r, y0 + r * 2.9], fill=skin)
    d.pieslice([cx - w * 0.42, y0 + r * 3.1, cx + w * 0.42, y1 + (y1 - y0) * 0.8], 180, 360, fill=cloth)
    d.arc([cx - r * 0.4, y0 + r * 1.7, cx + r * 0.4, y0 + r * 2.4], 20, 160, fill=(150, 40, 50), width=3)


def magazine(w, h, i, rnd):
    """cover of a magazine"""
    a = C[BRIGHT[(i * 7) % 18]]
    im = Image.new('RGB', (w, h), mix(a, (255, 255, 255), 0.35))
    d = ImageDraw.Draw(im)
    k = i % 4
    if k < 2:
        person_art(
            d,
            w * 0.5,
            h * 0.24,
            h,
            C[['skin', 'tan', 'peach', 'brown'][i // 2 % 4]],
            C[['choc', 'black', 'gold', 'copper'][i % 4]],
            C[BRIGHT[(i * 5 + 2) % 18]],
            w,
        )
    elif k == 2:
        d.rectangle([0, h * 0.55, w, h], fill=C['green'])
        d.polygon([(w * 0.1, h * 0.6), (w * 0.5, h * 0.3), (w * 0.9, h * 0.6)], fill=C['wine'])
        d.rectangle([w * 0.2, h * 0.6, w * 0.8, h * 0.85], fill=C['cream'])
    else:
        d.ellipse([w * 0.15, h * 0.35, w * 0.85, h * 0.85], fill=C['white'])
        d.ellipse([w * 0.28, h * 0.45, w * 0.72, h * 0.75], fill=C['orange'])
    write(
        d,
        (w / 2, h * 0.12),
        ['MODA', 'HOGAR', 'MOTOR', 'VIAJES', 'COCINA', 'CINE', 'GENTE', 'JARDIN'][i % 8],
        ['abril-fatface', 'bebas-neue', 'montserrat'][i % 3],
        h * 0.2,
        (255, 255, 255) if i % 2 else (20, 20, 24),
        w * 0.92,
    )
    for q in range(4):
        d.rectangle(
            [w * 0.06, h * (0.62 + 0.08 * q), w * rnd.uniform(0.25, 0.4), h * (0.62 + 0.08 * q) + h * 0.035],
            fill=(255, 255, 255) if q % 2 else (250, 220, 60),
        )
    return im


def poster(w, h, i, rnd):
    """poster for a shop window"""
    if i < 6:
        return magazine(w, h, [0, 1, 4, 5, 8, 9][i], rnd)
    a, b, c = (C[BRIGHT[(i * k + o) % 18]] for k, o in ((5, 2), (11, 1), (7, 7)))
    im = Image.new('RGB', (w, h), mix(a, (240, 230, 210), 0.35))
    d = ImageDraw.Draw(im)
    if i < 9:  # landscape prints
        for q in range(6):
            d.polygon(
                [(0, h * (0.35 + 0.11 * q))]
                + [(w * k / 6, h * (0.35 + 0.11 * q + rnd.uniform(-0.06, 0.05))) for k in range(1, 6)]
                + [(w, h * (0.35 + 0.11 * q)), (w, h), (0, h)],
                fill=mix(b, c, q / 6),
            )
        d.ellipse([w * 0.6, h * 0.1, w * 0.82, h * 0.1 + w * 0.22], fill=C['yellow'])
    elif i < 12:  # abstract
        for _ in range(9):
            x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(w * 0.1, w * 0.35)
            d.pieslice(
                [x - r, y - r, x + r, y + r],
                rnd.choice([0, 90, 180]),
                rnd.choice([180, 270, 360]),
                fill=rnd.choice([b, c, C['black'], C['cream']]),
            )
    else:  # concert / drink
        d.rectangle([w * 0.06, h * 0.05, w * 0.94, h * 0.95], outline=b, width=6)
        d.polygon(
            [
                (w * 0.3, h * 0.3),
                (w * 0.7, h * 0.3),
                (w * 0.53, h * 0.55),
                (w * 0.53, h * 0.74),
                (w * 0.66, h * 0.78),
                (w * 0.34, h * 0.78),
                (w * 0.47, h * 0.74),
                (w * 0.47, h * 0.55),
            ],
            fill=c,
        )
        write(
            d,
            (w / 2, h * 0.17),
            ['VERMUT', 'JAZZ', 'CAFE', 'FIESTA'][i % 4],
            ['limelight', 'rye', 'alfa-slab-one', 'lobster'][i % 4],
            h * 0.16,
            b,
            w * 0.8,
        )
        write(d, (w / 2, h * 0.87), ['SABADO 21 H', '1928', 'ARABICA', '15 AGOSTO'][i % 4], 'oswald', h * 0.06, b)
    return im


MENU = {
    0: ('Tapas', ['Tortilla', 'Croquetas', 'Bravas', 'Boquerones', 'Queso', 'Ensaladilla', 'Jamón']),
    1: ('Today', ['Soup', 'Pie & mash', 'Fish', 'Salad', 'Cheese', 'Apple cake', 'Ale']),
    2: ('Heute', ['Suppe', 'Braten', 'Knödel', 'Salat', 'Käse', 'Strudel', 'Bier']),
    3: ('Coffee', ['Espresso', 'Flat white', 'Cortado', 'Mocha', 'Latte', 'Tea', 'Cake']),
}


def menu(w, h, i, rnd):
    """board with dishes and prices"""
    im = shade(Image.new('RGB', (w, h), (38, 42, 42)), i, 0.2, 8, 8)
    d = ImageDraw.Draw(im)
    t, rows = MENU[i]
    write(
        d,
        (w / 2, h * 0.13),
        t,
        ['lobster', 'im-fell-english-sc', 'unifrakturcook', 'pacifico'][i],
        h * 0.17,
        (250, 236, 190),
    )
    for q, r in enumerate(rows):
        write(d, (w * 0.08, h * (0.30 + 0.10 * q)), r, 'special-elite', h * 0.075, (236, 236, 228), anchor='lm')
        write(
            d,
            (w * 0.92, h * (0.30 + 0.10 * q)),
            f'{rnd.randint(2, 14)},{rnd.choice(["00", "50", "80"])}',
            'special-elite',
            h * 0.07,
            (250, 210, 120),
            anchor='rm',
        )
    return im


def food(kind):
    """draws food of this kind"""

    def f(w, h, i, rnd):
        """one picture of it"""
        if kind == 'meat':
            im = Image.new('RGB', (w, h), (238, 238, 234))
            d = ImageDraw.Draw(im)
            for q in range([5, 4, 7, 3, 12, 6][i]):
                n = [5, 4, 7, 3, 12, 6][i]
                x = w * (q + 0.5) / n
                c = [(168, 40, 40), (196, 96, 88), (150, 30, 34), (222, 150, 130), (176, 60, 40), (190, 70, 60)][i]
                r = w / n * 0.62
                d.ellipse([x - r, h * 0.1, x + r, h * 0.92], fill=mix(c, (255, 230, 220), 0.5))
                d.ellipse([x - r * 0.82, h * 0.15, x + r * 0.82, h * 0.87], fill=c)
                for _ in range(8):
                    a, b = x + rnd.uniform(-0.6, 0.6) * r, h * rnd.uniform(0.25, 0.75)
                    d.line(
                        [(a, b), (a + rnd.uniform(-r, r) * 0.4, b + h * 0.12)],
                        fill=mix(c, (255, 226, 214), 0.6),
                        width=3,
                    )
            return im
        if kind == 'fish':
            im = Image.new('RGB', (w, h), (214, 228, 234))
            d = ImageDraw.Draw(im)
            for _ in range(150):
                x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(4, 12)
                d.polygon(
                    [(x - r, y), (x, y - r * 0.7), (x + r, y + r * 0.3), (x, y + r)],
                    fill=mix((214, 228, 234), (255, 255, 255), rnd.random()),
                )
            c = [(120, 140, 156), (226, 120, 100), (86, 110, 126), (160, 150, 130), (206, 86, 60)][i]
            y = np.linspace(0, 1, 40)
            up = [(w * (0.04 + 0.8 * t), h * (0.5 - 0.34 * math.sin(math.pi * t**0.7))) for t in y]
            dn = [(x, h - q) for x, q in up]
            d.polygon(up + [(w * 0.97, h * 0.16), (w * 0.92, h * 0.5), (w * 0.97, h * 0.84)] + dn[::-1], fill=c)
            d.polygon(
                [(x, h * 0.5 + (q - h * 0.5) * -0.95) for x, q in up][:36] + [(x, h * 0.56) for x, _ in up[:36]][::-1],
                fill=mix(c, (250, 250, 250), 0.65),
            )
            for _ in range(120):
                x = w * rnd.uniform(0.2, 0.75)
                d.arc([x, h * rnd.uniform(0.25, 0.55), x + 12, h * 0.6], 90, 200, fill=mix(c, (0, 0, 0), 0.25), width=2)
            d.ellipse([w * 0.09, h * 0.38, w * 0.13, h * 0.38 + w * 0.04], fill=(250, 240, 200))
            d.ellipse([w * 0.102, h * 0.41, w * 0.122, h * 0.41 + w * 0.02], fill=(10, 10, 10))
            d.arc([w * 0.13, h * 0.24, w * 0.24, h * 0.76], 270, 90, fill=mix(c, (0, 0, 0), 0.4), width=4)
            return im
        base = {
            'ham': (150, 84, 40),
            'chorizo': (150, 38, 26),
            'salami': (190, 170, 160),
            'baguette': (206, 148, 78),
            'jamon_cut': (160, 44, 40),
        }.get(kind)
        if base:
            im = shade(Image.new('RGB', (w, h), base), len(kind), 0.28, 14, 5)
            d = ImageDraw.Draw(im)
            if kind == 'baguette':
                for q in range(6):
                    y = h * (0.08 + 0.155 * q)
                    d.polygon(
                        [(w * 0.25, y), (w * 0.7, y + h * 0.06), (w * 0.78, y + h * 0.11), (w * 0.3, y + h * 0.05)],
                        fill=(240, 206, 150),
                    )
            if kind == 'ham':
                d.rectangle([0, h * 0.55, w, h], fill=mix(base, (214, 170, 100), 0.4))
                im = shade(im, 9, 0.2, 9, 4)
                d = ImageDraw.Draw(im)
                d.rectangle([w * 0.3, h * 0.2, w * 0.7, h * 0.33], fill=(236, 226, 200))
                write(d, (w / 2, h * 0.265), 'ALBA', 'cinzel', h * 0.05, (130, 20, 20))
            if kind in ('chorizo', 'salami'):
                for q in range(7):
                    d.line([(0, h * (q + 0.5) / 7), (w, h * (q + 0.8) / 7)], fill=(232, 222, 200), width=3)
            return rounded(im, 0.5)
        if kind == 'loaf':
            im = Image.new('RGB', (w, h), (168, 104, 48))
            im = shade(im, i, 0.25, 7, 9)
            d = ImageDraw.Draw(im)
            c = (232, 196, 142)
            if i == 0:
                [
                    d.arc([w * (0.1 + 0.2 * q), h * 0.1, w * (0.35 + 0.2 * q), h * 0.9], 250, 110, fill=c, width=8)
                    for q in range(4)
                ]
            elif i == 1:
                d.line([w * 0.1, h * 0.5, w * 0.9, h * 0.5], fill=c, width=12)
                d.line([w * 0.5, h * 0.1, w * 0.5, h * 0.9], fill=c, width=12)
            elif i == 2:
                [
                    d.ellipse([x, y, x + 5, y + 3], fill=c)
                    for x, y in ((rnd.uniform(0, w), rnd.uniform(0, h)) for _ in range(240))
                ]
            else:
                im = shade(Image.new('RGB', (w, h), (98, 60, 34)), 5, 0.4, 12, 12)
            return im
        if kind == 'cheese':
            c = [(236, 196, 96), (244, 230, 190), (206, 150, 70), (190, 120, 50)][i]
            im = shade(Image.new('RGB', (w, h), c), i, 0.1)
            d = ImageDraw.Draw(im)
            if i == 0:
                [
                    d.ellipse([x, y, x + r, y + r * 0.8], fill=mix(c, (120, 80, 10), 0.35))
                    for x, y, r in ((rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(8, 26)) for _ in range(16))
                ]
            elif i > 1:
                [d.line([(q * 12, 0), (q * 12 + 20, h)], fill=mix(c, (0, 0, 0), 0.2), width=3) for q in range(-2, 24)]
            return im
        if kind == 'gelato':
            c = C[
                ['cream', 'pink', 'choc', 'mint', 'yellow', 'rose', 'white', 'tan', 'peach', 'lilac', 'sky', 'copper'][
                    i
                ]
            ]
            im = Image.new('RGB', (w, h), c)
            d = ImageDraw.Draw(im)
            for q in range(9):
                d.arc(
                    [-w * 0.3 + rnd.uniform(-6, 6), h * (0.13 * q - 0.3), w * 1.3, h * (0.13 * q + 0.5)],
                    200,
                    340,
                    fill=mix(c, (255, 255, 255) if q % 2 else (60, 30, 20), 0.3),
                    width=9,
                )
            [
                d.ellipse([x, y, x + 7, y + 6], fill=C[['choc', 'rose', 'green', 'choc'][i % 4]])
                for x, y in ((rnd.uniform(0, w), rnd.uniform(0, h)) for _ in range(22))
            ]
            return im.filter(ImageFilter.GaussianBlur(1.2))
        if kind == 'pastry':
            im = Image.new('RGB', (w, h), (222, 176, 110))
            d = ImageDraw.Draw(im)
            c = C[['rose', 'cream', 'choc', 'yellow', 'red', 'mint', 'gold', 'white'][i]]
            d.ellipse([w * 0.04, h * 0.04, w * 0.96, h * 0.96], fill=(190, 126, 64))
            d.ellipse([w * 0.13, h * 0.13, w * 0.87, h * 0.87], fill=c)
            for q in range(6):
                a = q * math.tau / 6
                x, y = w * (0.5 + 0.22 * math.cos(a)), h * (0.5 + 0.22 * math.sin(a))
                d.ellipse(
                    [x - w * 0.09, y - h * 0.09, x + w * 0.09, y + h * 0.09],
                    fill=C[['red', 'choc', 'white', 'rose', 'purple', 'wine', 'choc', 'red'][i]],
                )
            return im
        n = {'beans': 500, 'grain': 900, 'nuts': 260, 'sweets': 60}[kind]
        cs = {
            'beans': ['choc', 'brown'],
            'grain': ['sand', 'cream', 'tan'],
            'nuts': ['tan', 'copper', 'brown'],
            'sweets': [BRIGHT[(i * 3 + q) % 18] for q in range(3)],
        }[kind]
        im = Image.new('RGB', (w, h), mix(C[cs[0]], (0, 0, 0), 0.5))
        d = ImageDraw.Draw(im)
        r = math.sqrt(w * h / n) * 0.75
        for _ in range(n * 2):
            x, y, c = rnd.uniform(0, w), rnd.uniform(0, h), C[rnd.choice(cs)]
            k = rnd.uniform(0.7, 1.1)
            d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=tuple(min(255, int(v * k)) for v in c))
            d.ellipse([x - r * 0.5, y - r * 0.5, x, y - r * 0.2], fill=mix(c, (255, 255, 255), 0.5))
        return im

    return f


def cloth(w, h, i, rnd):
    """folded cloth with its pattern"""
    a, b = (
        C[['navy', 'white', 'wine', 'sand', 'olive', 'cream', 'black', 'sky', 'rose'][i % 9]],
        C[['white', 'blue', 'cream', 'brown', 'mustard', 'red', 'gold', 'navy', 'pink'][i % 9]],
    )
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    k = i % 6
    m = [
        (v * 9) % 1 < 0.5,
        ((u * 5) % 1 < 0.35).astype(float) * 0.5 + ((v * 5) % 1 < 0.35) * 0.5,
        np.hypot((u * 6) % 1 - 0.5, (v * 6) % 1 - 0.5) < 0.22,
        np.zeros_like(u),
        (np.sin(u * 30 + 4 * np.sin(v * 14)) * np.sin(v * 26)) > 0.45,
        ((u + v) * 7 % 1) < 0.18,
    ][k]
    fold = 0.78 + 0.22 * np.sin(u * 19 + 2.4 * _noise(h, w, (3, 5), i) * 3)
    weave = 1 + 0.06 * (np.random.default_rng(i).random((h, w)) - 0.5)
    c = (
        np.array(a, np.float32)
        + (np.array(b, np.float32) - np.array(a, np.float32)) * np.asarray(m, np.float32)[..., None]
    )
    return Image.fromarray(np.clip(c * (fold * weave)[..., None], 0, 255).astype(np.uint8))


def home(w, h, i, rnd):
    """picture of a house or a room for the window of an estate agent"""
    im = Image.new('RGB', (w, h), (250, 250, 250))
    d = ImageDraw.Draw(im)
    H = h * 0.66
    d.rectangle([0, 0, w, H], fill=C['sky'])
    if i % 3 == 2:
        d.rectangle([0, 0, w, H], fill=C['cream'])
        d.rectangle([w * 0.1, H * 0.15, w * 0.45, H * 0.6], fill=C['ice'])
        d.rectangle([w * 0.5, H * 0.6, w * 0.95, H * 0.95], fill=C['grey'])
        d.rectangle([0, H * 0.9, w, H], fill=C['tan'])
    else:
        d.rectangle([0, H * 0.75, w, H], fill=C['leaf'])
        d.rectangle(
            [w * 0.2, H * (0.4 if i % 2 else 0.1), w * 0.8, H * 0.85],
            fill=C[['cream', 'white', 'peach', 'sand'][i % 4]],
        )
        d.polygon(
            [(w * 0.14, H * 0.42), (w * 0.5, H * 0.12), (w * 0.86, H * 0.42)], fill=C['copper']
        ) if i % 2 else None
        for p in range(4):
            d.rectangle([w * (0.27 + 0.13 * p), H * 0.5, w * (0.34 + 0.13 * p), H * 0.66], fill=C['navy'])
    write(
        d,
        (w * 0.04, h * 0.76),
        f'{rnd.randint(2, 5)} hab.  {rnd.randint(55, 180)} m2',
        'montserrat',
        h * 0.1,
        (60, 60, 60),
        anchor='lm',
    )
    write(d, (w * 0.96, h * 0.9), f'{rnd.randint(110, 690)}.000 €', 'montserrat', h * 0.15, C['red'], anchor='rm')
    return im


def screen(w, h, i, rnd):
    """a lit screen"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    u, v = x / w, y / h
    a, b = (
        np.array(C[k], np.float32)
        for k in [
            ('blue', 'neon_p'),
            ('teal', 'yellow'),
            ('purple', 'orange'),
            ('navy', 'sky'),
            ('green', 'lamp'),
            ('red', 'lilac'),
        ][i]
    )
    t = 0.5 + 0.5 * np.sin(u * 5 + 3 * np.sin(v * 4 + i) + i)
    im = Image.fromarray((a + (b - a) * t[..., None]).clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], outline=(8, 8, 10), width=6)
    return im


def pill(w, h, i, rnd):
    """packet of medicine"""
    a = C[['blue', 'green', 'red', 'teal', 'orange', 'purple', 'sky', 'rose'][i % 8]]
    im = Image.new('RGB', (w, h), (246, 247, 248))
    d = ImageDraw.Draw(im)
    [
        d.rectangle([0, h * 0.7, w, h], fill=a),
        d.polygon([(w * 0.6, 0), (w, 0), (w, h), (w * 0.75, h)], fill=a),
        d.rectangle([0, 0, w * 0.16, h], fill=a),
        d.ellipse([w * 0.7, h * 0.15, w * 0.95, h * 0.7], fill=a),
    ][i % 4]
    write(
        d,
        (w * 0.42, h * 0.36),
        ['Dolofin', 'Tosival', 'Vitaluz', 'Calmina', 'Dermaz', 'Rinoval', 'Gastrel', 'Omegal'][i // 3 % 8],
        'montserrat',
        h * 0.3,
        mix(a, (0, 0, 0), 0.4),
        w * 0.62,
    )
    d.rectangle([0, 0, w - 1, h - 1], outline=(190, 194, 198), width=2)
    return im


def odd(name):
    """draws one of the things that no other function draws"""

    def f(w, h, i, rnd):
        """one picture of it"""
        im = Image.new('RGB', (w, h), (214, 216, 218))
        d = ImageDraw.Draw(im)

        def box(r):
            return [w / 2 - w * r, h / 2 - w * r, w / 2 + w * r, h / 2 + w * r]

        if name == 'drum':
            d.ellipse(box(0.48), fill=(150, 154, 160))
            d.ellipse(box(0.40), fill=(40, 46, 54))
            [
                d.ellipse(
                    [
                        w * (0.5 + r * math.cos(a)) - 14,
                        h * (0.56 + r * math.sin(a)) - 14,
                        w * (0.5 + r * math.cos(a)) + 14,
                        h * (0.56 + r * math.sin(a)) + 14,
                    ],
                    fill=C[c],
                )
                for r, a, c in zip(
                    [0.1, 0.2, 0.22, 0.15, 0.25, 0.05] * 3,
                    range(18),
                    ['sky', 'white', 'rose', 'navy', 'cream', 'teal'] * 3,
                )
            ]
            d.arc(box(0.33), 200, 280, fill=(230, 240, 250), width=8)
        elif name == 'dial':
            d.rectangle([0, 0, w, h], fill=(30, 28, 26))
            d.ellipse(box(0.48), fill=C['gold'])
            d.ellipse(box(0.43), fill=(248, 244, 232))
            [
                d.line(
                    [
                        w * (0.5 + 0.34 * math.cos(q * math.tau / 12)),
                        h * (0.5 + 0.34 * math.sin(q * math.tau / 12)),
                        w * (0.5 + 0.4 * math.cos(q * math.tau / 12)),
                        h * (0.5 + 0.4 * math.sin(q * math.tau / 12)),
                    ],
                    fill=(20, 20, 20),
                    width=5,
                )
                for q in range(12)
            ]
            d.line([w / 2, h / 2, w * 0.5, h * 0.2], fill=(20, 20, 20), width=5)
            d.line([w / 2, h / 2, w * 0.3, h * 0.4], fill=(20, 20, 20), width=7)
        elif name == 'vinyl':
            d.rectangle([0, 0, w, h], fill=C['mustard'])
            d.ellipse(box(0.47), fill=(16, 16, 18))
            [d.ellipse(box(r), outline=(44, 44, 48), width=1) for r in np.arange(0.2, 0.46, 0.02)]
            d.ellipse(box(0.16), fill=C['red'])
            d.ellipse(box(0.02), fill=(0, 0, 0))
        else:
            d.rectangle([0, 0, w, h], fill=(250, 250, 250))
            [
                write(d, (w / 2, h * (0.12 + 0.17 * q**0.85)), t, 'montserrat', h * 0.17 / (1 + 0.45 * q), (20, 20, 20))
                for q, t in enumerate(['E', 'FP', 'TOZ', 'LPED', 'PECFD', 'EDFCZP'])
            ]
        return im

    return f


DRAW = {
    'poster': poster,
    'menu': menu,
    'spines': spines,
    'cover': cover,
    'mag': magazine,
    'pack': pack,
    'cloth': cloth,
    'home': home,
    'screen': screen,
    'label': label,
    'pill': pill,
    **{
        k: food(k)
        for k in (
            'meat',
            'fish',
            'ham',
            'chorizo',
            'salami',
            'baguette',
            'jamon_cut',
            'loaf',
            'cheese',
            'gelato',
            'pastry',
            'sweets',
            'beans',
            'grain',
            'nuts',
        )
    },
    **{k: odd(k) for k in ('drum', 'dial', 'vinyl', 'eyes')},
}


# ------------------------------------------------------------------ with alpha
def petals(d, cx, cy, r0, r1, n, wide, c, rnd, ph=0.0):
    for k in range(n):
        a = ph + k * math.tau / n + rnd.uniform(-0.08, 0.08)
        g = rnd.uniform(0.8, 1.08)
        q = [(r0, 0)] + [
            (r0 + (r1 - r0) * t, wide * r1 * math.sin(math.pi * t**0.8) * s)
            for s, ts in ((1, (0.25, 0.5, 0.75, 0.93)), (0, (1,)), (-1, (0.93, 0.75, 0.5, 0.25)))
            for t in ts
        ]
        P = [(cx + u * math.cos(a) - v * math.sin(a), cy + u * math.sin(a) + v * math.cos(a)) for u, v in q]
        d.polygon(P, fill=tuple(min(255, int(v * g)) for v in c) + (255,))
        d.line(P + P[:1], fill=mix(c, (0, 0, 0), 0.28) + (255,), width=2)


def leaves(d, w, h, rnd, n, c=(52, 96, 40), y0=0.55):
    """n leaves that rise from the lower edge"""
    for _ in range(n):
        x, y, a, l = (
            w * rnd.gauss(0.5, 0.15),
            h * rnd.uniform(y0, 0.95),
            rnd.uniform(-2.6, -0.5),
            w * rnd.uniform(0.14, 0.26),
        )
        g = rnd.uniform(0.6, 1.2)
        k = tuple(int(v * g) for v in c)
        ca, sa = math.cos(a), math.sin(a)
        P = [
            (
                x + l * t * ca - l * 0.24 * math.sin(math.pi * t) * s * sa,
                y + l * t * sa + l * 0.24 * math.sin(math.pi * t) * s * ca,
            )
            for s, ts in ((1, (0, 0.25, 0.5, 0.75, 1)), (-1, (0.75, 0.5, 0.25)))
            for t in ts
        ]
        d.polygon(P, fill=k + (255,))
        d.line([P[0], P[4]], fill=mix(k, (200, 220, 160), 0.4) + (255,), width=2)


def flower(kind, w, h, i, rnd):
    """a bunch of flowers"""
    im = Image.new('RGBA', (w, h), (52, 84, 36, 0))
    d = ImageDraw.Draw(im)
    if kind == 'green':
        c = [(52, 96, 40), (110, 140, 112), (36, 78, 34), (120, 150, 60), (70, 110, 60), (150, 176, 140)][i]
        for _ in range(7):
            x1, y1 = w * rnd.uniform(0.08, 0.92), h * rnd.uniform(0.04, 0.4)
            d.line([w * 0.5, h, x1, y1], fill=mix(c, (60, 40, 20), 0.4) + (255,), width=5)
            for t in np.linspace(0.2, 1, 10):
                for s in (-1, 1):
                    a = math.atan2(y1 - h, x1 - w * 0.5) + s * 0.9
                    x, y = w * 0.5 + (x1 - w * 0.5) * t, h + (y1 - h) * t
                    l = w * 0.1
                    g = rnd.uniform(0.75, 1.15)
                    q = [
                        (x + l * u * math.cos(a) - v * l * math.sin(a), y + l * u * math.sin(a) + v * l * math.cos(a))
                        for u, v in ((0, 0), (0.35, 0.28), (0.75, 0.2), (1, 0), (0.75, -0.2), (0.35, -0.28))
                    ]
                    d.polygon(q, fill=tuple(min(255, int(v * g)) for v in c) + (255,))
        return im
    if kind == 'lavender':
        for _ in range(16):
            x = w * rnd.uniform(0.12, 0.88)
            t = h * rnd.uniform(0.04, 0.3)
            d.line([w * 0.5 + (x - w * 0.5) * 0.3, h, x, t], fill=(96, 122, 84, 255), width=4)
            for q in range(9):
                a = rnd.uniform(-7, 7)
                y = t + q * h * 0.03
                d.ellipse(
                    [x + a - 9, y - 7, x + a + 9, y + 7],
                    fill=mix(C['purple'] if i == 0 else C['rose'], (255, 255, 255), rnd.uniform(0.05, 0.4)) + (255,),
                )
        return im
    c = {
        'rose': [C['red'], C['pink'], C['white'], C['yellow'], C['rose'], C['peach'], C['wine'], C['orange']],
        'sunflower': [C['yellow'], C['orange']],
        'tulip': [C['red'], C['yellow'], C['purple'], C['pink']],
        'daisy': [C['white'], C['rose'], C['yellow'], C['lilac']],
        'lily': [C['white'], C['pink']],
    }[kind][i]
    spots = {'rose': 9, 'sunflower': 3, 'tulip': 8, 'daisy': 12, 'lily': 5}[kind]
    leaves(d, w, h, rnd, 22)
    P = []
    for _ in range(400):
        r = w * {'rose': 0.125, 'sunflower': 0.23, 'tulip': 0.10, 'daisy': 0.11, 'lily': 0.19}[kind]
        x, y = rnd.uniform(r, w - r), rnd.uniform(r, h * 0.72)
        if len(P) < spots and all(math.hypot(x - a, y - b) > r * 1.45 for a, b in P):
            P.append((x, y))
    for x, y in P:
        d.line([w * 0.5 + (x - w * 0.5) * 0.25, h, x, y], fill=(70, 104, 46, 255), width=6)
    for x, y in P:
        ph = rnd.uniform(0, 6)
        if kind == 'rose':
            for q, k in ((1, 0), (0.78, 0.1), (0.56, 0.22), (0.36, 0.32)):
                petals(d, x, y, 0, r * q, 6 if q > 0.5 else 4, 0.42, mix(c, (40, 0, 0), k), rnd, ph + q * 3)
        elif kind == 'sunflower':
            petals(d, x, y, r * 0.3, r, 22, 0.11, c, rnd, ph)
            petals(d, x, y, r * 0.3, r * 0.85, 18, 0.11, mix(c, C['orange'], 0.35), rnd, ph + 0.1)
            d.ellipse([x - r * 0.4, y - r * 0.4, x + r * 0.4, y + r * 0.4], fill=(58, 34, 18, 255))
            d.ellipse([x - r * 0.2, y - r * 0.2, x + r * 0.2, y + r * 0.2], fill=(92, 62, 26, 255))
        elif kind == 'tulip':
            [
                d.ellipse(
                    [x + o * r - r * 0.55, y - r * 1.1, x + o * r + r * 0.55, y + r], fill=mix(c, k, 0.22) + (255,)
                )
                for o, k in ((-0.4, (0, 0, 0)), (0.4, (0, 0, 0)), (0, (255, 255, 255)))
            ]
        elif kind == 'daisy':
            petals(d, x, y, r * 0.1, r, 16, 0.13, c, rnd, ph)
            d.ellipse([x - r * 0.28, y - r * 0.28, x + r * 0.28, y + r * 0.28], fill=(228, 170, 40, 255))
        else:
            petals(d, x, y, 0, r, 6, 0.22, c, rnd, ph)
            [
                d.line([x, y, x + r * 0.5 * math.cos(q), y + r * 0.5 * math.sin(q)], fill=(180, 110, 30, 255), width=4)
                for q in range(6)
            ]
    return im


GLASS = {
    'es': ['OFERTA', 'HAY PAN CALIENTE', 'REBAJAS -50%', 'SE HACEN ENCARGOS', 'DESDE 1954', 'NOVEDADES'],
    'en': ['SPECIAL OFFER', 'FRESH EVERY DAY', 'SALE -50%', 'ORDERS WELCOME', 'SINCE 1954', 'NEW IN'],
    'de': ['ANGEBOT', 'TÄGLICH FRISCH', 'SALE -50%', 'BESTELLUNGEN', 'SEIT 1954', 'NEU'],
}
HOURS = {
    'es': ('HORARIO', ['L-V', 'SAB', 'DOM'], ['9:30-14 17-20:30', '10-14', 'CERRADO']),
    'en': ('HOURS', ['Mon-Fri', 'Sat', 'Sun'], ['9 - 18', '10 - 16', 'closed']),
    'de': ('GEÖFFNET', ['Mo-Fr', 'Sa', 'So'], ['9 - 18', '9 - 13', 'zu']),
}


def sticker(name, w, h, rnd):
    """sign or sticker on the glass, without background"""
    im = Image.new('RGBA', (w, h), (240, 238, 230, 0))
    d = ImageDraw.Draw(im)
    kind, *rest = name.split('_')
    if kind == 'glass':
        l, i = rest[0], int(rest[1])
        t = GLASS[l][i]
        if i == 0:
            d.ellipse([w * 0.25, 2, w * 0.25 + h * 0.97, h * 0.97], fill=C['red'] + (255,))
            write(d, (w * 0.25 + h * 0.49, h * 0.5), t, 'alfa-slab-one', h * 0.3, (255, 255, 255, 255), h * 0.9)
        elif i == 2:
            d.rectangle([w * 0.02, h * 0.2, w * 0.98, h * 0.8], fill=C['red'] + (255,))
            write(d, (w / 2, h / 2), t, 'bebas-neue', h * 0.5, (255, 255, 255, 255), w * 0.9)
        elif i == 5:
            write(d, (w / 2, h / 2), t, 'montserrat', h * 0.42, (250, 250, 250, 255), w * 0.94)
        else:
            write(
                d,
                (w / 2, h / 2),
                t,
                {1: 'pacifico', 3: 'josefin-sans', 4: 'playfair-display'}[i],
                h * 0.4,
                {1: (252, 250, 240, 255), 3: (252, 250, 240, 255), 4: C['gold'] + (255,)}[i],
                w * 0.94,
            )
    elif kind == 'hours':
        t, a, b = HOURS[rest[0]]
        d.rectangle([4, 4, w - 5, h - 5], fill=(248, 246, 238, 255), outline=(40, 40, 44, 255), width=5)
        write(d, (w / 2, h * 0.16), t, 'oswald', h * 0.13, (30, 30, 34, 255), w * 0.84)
        for q in range(3):
            write(d, (w / 2, h * (0.36 + 0.2 * q)), a[q], 'montserrat', h * 0.075, (150, 30, 30, 255))
            write(d, (w / 2, h * (0.44 + 0.2 * q)), b[q], 'montserrat', h * 0.075, (30, 30, 34, 255), w * 0.84)
    else:
        i = int(rest[0])
        c = [(250, 250, 250, 255), C['gold'] + (255,), C['red'] + (255,), (250, 250, 250, 255)][i]
        if i == 0:
            [d.rectangle([q * w / 24, h * 0.3, (q + 0.6) * w / 24, h * 0.7], fill=c) for q in range(24)]
        elif i == 1:
            d.rectangle([0, h * 0.1, w, h * 0.18], fill=c)
            d.rectangle([0, h * 0.82, w, h * 0.9], fill=c)
            [
                d.ellipse([(q + 0.3) * w / 16, h * 0.36, (q + 0.3) * w / 16 + h * 0.28, h * 0.64], fill=c)
                for q in range(16)
            ]
        elif i == 2:
            d.rectangle([0, h * 0.25, w, h * 0.75], fill=c)
        else:
            [
                d.polygon(
                    [((q + a) * w / 12, h * b) for a, b in ((0.1, 0.5), (0.5, 0.1), (0.9, 0.5), (0.5, 0.9))], fill=c
                )
                for q in range(12)
            ]
    return im


def solid(a, steps=24):
    """colour spread into the transparent part, so that no edge of another colour shows from afar"""
    c, k = a[..., :3].astype(np.float32), (a[..., 3:] > 100).astype(np.float32)
    c = c * k
    for _ in range(steps):
        s = sum(np.roll(c, q, x) for x in (0, 1) for q in (1, -1))
        m = sum(np.roll(k, q, x) for x in (0, 1) for q in (1, -1))
        n = (k == 0) & (m > 0)
        c = np.where(n, s / np.maximum(m, 1), c)
        k = np.where(n, 1, k)
    a = a.copy()
    a[..., :3] = np.where(k > 0, c, a[..., :3]).astype(np.uint8)
    return a


def make_all():
    """the picture with everything in the shops, and its list of places"""
    gen = os.path.join(ROOT, 'textures', 'generated')
    os.makedirs(gen, exist_ok=True)
    big = Image.new('RGB', (A.SIZE, A.SIZE), (110, 104, 98))
    big.paste(Image.open(os.path.join(ROOT, 'assets', 'shops', 'goods.jpg')), (0, 0))
    for n, (x, y, w, h) in A.DRAWN.items():
        k, _, i = n.rpartition('_')
        rnd = random.Random(n)
        if n.startswith('c_'):
            im = plain(w * Q, h * Q, n[2:], rnd)
        elif n.startswith('m_'):
            im = matter(w * Q, h * Q, n[2:], rnd)
        else:
            im = DRAW[k if i.isdigit() else n](w * Q, h * Q, int(i) if i.isdigit() else 0, rnd)
        big.paste(im.resize((w, h), Image.LANCZOS), (x, y))
    big.save(os.path.join(gen, 'shop_goods.jpg'), quality=92)
    cut = Image.new('RGBA', (A.CUT, A.CUT), (80, 96, 60, 0))
    for n, (x, y, w, h) in A.STICKERS.items():
        k, _, i = n.rpartition('_')
        rnd = random.Random(n)
        im = (
            sticker(n, w * Q, h * Q, rnd)
            if n.startswith(('glass', 'hours', 'band'))
            else flower(k, w * Q, h * Q, int(i), rnd)
        )
        cut.paste(Image.fromarray(solid(np.asarray(im.resize((w, h), Image.LANCZOS)))), (x, y))
    cut.save(os.path.join(gen, 'shop_cut.png'))
    print('shops:', len(A.DRAWN), 'pictures of goods,', len(A.STICKERS), 'with alpha')


if __name__ == '__main__':
    make_all()
