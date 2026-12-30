"""Where everything is in the two pictures of the shops (drawn by shop_textures.py, used by blender/shop_kits.py):

shop_goods.jpg   4096 x 4096: above the colours of the scanned goods (assets/shops/goods.jpg), below what is drawn: plain colours, floors,
                 books, packets, labels, posters, menus, cloth, meat, fish, bread...
shop_cut.png     2048 x 2048 with alpha: flowers, leaves, stickers on the glass
"""

from __future__ import annotations

from typing import Any

SIZE, SCANNED = 4096, 2432
COLOURS = {
    'white': (236, 234, 228),
    'cream': (226, 212, 182),
    'sand': (196, 172, 134),
    'grey': (150, 150, 150),
    'dark': (58, 58, 62),
    'black': (24, 24, 26),
    'red': (178, 34, 32),
    'wine': (98, 22, 34),
    'orange': (218, 112, 28),
    'yellow': (232, 190, 44),
    'mustard': (190, 140, 36),
    'olive': (96, 102, 48),
    'green': (34, 110, 58),
    'mint': (150, 200, 176),
    'teal': (22, 104, 112),
    'sky': (120, 172, 212),
    'blue': (34, 74, 150),
    'navy': (24, 34, 72),
    'purple': (96, 52, 122),
    'lilac': (180, 156, 206),
    'pink': (228, 150, 170),
    'rose': (206, 74, 108),
    'peach': (238, 184, 148),
    'brown': (92, 58, 36),
    'tan': (166, 118, 74),
    'choc': (56, 32, 22),
    'steel': (168, 172, 178),
    'gold': (206, 164, 80),
    'copper': (184, 104, 66),
    'skin': (214, 172, 142),
    'ice': (206, 226, 236),
    'leaf': (62, 104, 40),
    'lamp': (255, 244, 214),
    'lampw': (255, 226, 164),
    'neon_r': (255, 70, 60),
    'neon_b': (90, 190, 255),
    'neon_g': (90, 255, 140),
    'neon_p': (255, 110, 220),
    'coal': (12, 12, 13),
    'bone': (222, 206, 188),
}
_drawn = [(f'c_{k}', 32, 32) for k in COLOURS]
_drawn += [
    (f'm_{k}', 256, 256)
    for k in (
        'oak',
        'walnut',
        'pine',
        'painted',
        'metro',
        'green_tile',
        'marble',
        'terrazzo',
        'checker',
        'hydraulic',
        'concrete',
        'carpet',
        'brick',
        'paper',
        'stripes',
        'slate',
    )
]
_drawn += [(f'poster_{i}', 192, 256) for i in range(16)] + [(f'menu_{i}', 256, 256) for i in range(4)]
_drawn += [('ham', 128, 256), ('chorizo', 64, 256), ('salami', 64, 256), ('baguette', 64, 256), ('jamon_cut', 128, 256)]
_drawn += [(f'spines_{i}', 512, 160) for i in range(5)]
_drawn += [(f'cover_{i}', 104, 152) for i in range(16)] + [(f'mag_{i}', 112, 144) for i in range(16)]
_drawn += [(f'pack_{i}', 96, 144) for i in range(36)] + [(f'cloth_{i}', 128, 128) for i in range(18)]
_drawn += (
    [(f'meat_{i}', 160, 112) for i in range(6)]
    + [(f'fish_{i}', 256, 96) for i in range(5)]
    + [(f'home_{i}', 160, 112) for i in range(10)]
    + [(f'screen_{i}', 160, 96) for i in range(6)]
)
_drawn += (
    [(f'label_{i}', 128, 96) for i in range(16)]
    + [(f'loaf_{i}', 128, 96) for i in range(4)]
    + [(f'cheese_{i}', 128, 96) for i in range(4)]
    + [(f'gelato_{i}', 96, 96) for i in range(12)]
    + [(f'pastry_{i}', 96, 96) for i in range(8)]
)
_drawn += (
    [(f'pill_{i}', 96, 56) for i in range(24)]
    + [(f'sweets_{i}', 96, 96) for i in range(6)]
    + [
        ('drum', 128, 128),
        ('dial', 128, 128),
        ('vinyl', 128, 128),
        ('eyes', 96, 144),
        ('beans', 128, 96),
        ('grain', 128, 96),
        ('nuts', 128, 96),
    ]
)
CUT = 2048
_cut = (
    [(f'rose_{i}', 256, 256) for i in range(8)]
    + [(f'sunflower_{i}', 256, 256) for i in range(2)]
    + [(f'tulip_{i}', 256, 256) for i in range(4)]
    + [(f'daisy_{i}', 256, 256) for i in range(4)]
    + [(f'lily_{i}', 256, 256) for i in range(2)]
    + [(f'lavender_{i}', 256, 256) for i in range(2)]
    + [(f'green_{i}', 256, 256) for i in range(6)]
    + [(f'glass_{l}_{i}', 384, 192) for l in ('es', 'en', 'de') for i in range(6)]
    + [(f'hours_{l}', 128, 192) for l in ('es', 'en', 'de')]
    + [(f'band_{i}', 512, 64) for i in range(4)]
)


def _pack(items, width, height, y0=0):
    """rows, the highest pieces first. -> {name: (x, y, w, h)} in pixels from the top left"""
    out, x, y, row = {}, 0, y0, 0
    for n, w, h in sorted(items, key=lambda t: -t[2]):
        if x + w > width:
            x, y, row = 0, y + row, 0
        assert y + h <= height, f'the atlas is full at {n}'
        out[n] = (x, y, w, h)
        x += w
        row = max(row, h)
    return out


DRAWN = _pack(_drawn, SIZE, SIZE, SCANNED)
STICKERS = _pack(_cut, CUT, CUT)


def uv(name: Any, cut: bool = False, inset: float = 1.0) -> tuple[float, ...]:
    """(u0, v0, u1, v1), v upwards"""
    x, y, w, h = (STICKERS if cut else DRAWN)[name]
    s = CUT if cut else SIZE
    return (x + inset) / s, 1 - (y + h - inset) / s, (x + w - inset) / s, 1 - (y + inset) / s


def count(prefix: str) -> int:
    return sum(k.startswith(prefix + '_') and k[len(prefix) + 1 :].isdigit() for k in (*DRAWN, *STICKERS))


if __name__ == '__main__':
    print(
        max(y + h for _, y, _, h in DRAWN.values()),
        'of',
        SIZE,
        'rows,',
        max(y + h for _, y, _, h in STICKERS.values()),
        'of',
        CUT,
    )
