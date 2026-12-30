"""Where every graffito, poster and sign lies in the pictures of assets/clutter (drawn by scripts/clutter_textures.py), and how
wide it is in the street. Used by the painter, by the planners and by blender/clutter_kits.py."""

from __future__ import annotations

from typing import Any

SIZE = {'graffiti': (2048, 2048), 'posters': (2048, 2048), 'signs': (1024, 1024)}
CELL: dict[str, tuple[str, int, int, int, int]] = {}  # name: (picture, x, y, w, h) in pixels from the top left
WIDTH: dict[str, float] = {}  # metres


def _row(pic: Any, names: list[str], x: Any, y: Any, w: Any, h: Any, metres: float) -> None:
    for i, n in enumerate(names):
        CELL[n] = (pic, x + i * w, y, w, h)
        WIDTH[n] = metres


PIECES = ['piece_0', 'piece_1']  # large coloured lettering
THROWS = [f'throw_{i}' for i in range(4)]  # bubble letters in two colours
TAGS = [f'tag_{i}' for i in range(8)]  # signatures in one line
STENCILS = [f'stencil_{i}' for i in range(4)]
SCRAWLS = [f'scrawl_{i}' for i in range(8)]  # small ones, for cabinets, shutters and doors
POSTERS = [f'poster_{i}' for i in range(15)]  # the last five: torn down, scraps of paper
NOTICES = {'es': ['sale_es', 'let_es'], 'en': ['sale_en', 'let_en'], 'de': ['sale_de', 'let_de']}
_row('graffiti', PIECES, 0, 0, 1024, 512, 3.4)
_row('graffiti', THROWS, 0, 512, 512, 384, 1.75)
_row('graffiti', TAGS[:4], 0, 896, 512, 256, 1.05)
_row('graffiti', TAGS[4:], 0, 1152, 512, 256, 1.05)
_row('graffiti', STENCILS, 0, 1408, 512, 512, 0.8)
_row('graffiti', SCRAWLS, 0, 1920, 256, 128, 0.42)
for _r in range(3):
    _row('posters', POSTERS[_r * 5 : _r * 5 + 5], 0, _r * 566, 400, 566, 0.50)
_row('posters', [n for q in NOTICES.values() for n in q], 0, 1698, 341, 341, 0.7)
_row('signs', ['works', 'narrow'], 0, 0, 512, 512, 0.72)
_row('signs', ['walk_left', 'walk_right'], 0, 512, 512, 256, 0.8)
_row('signs', ['firm_0', 'firm_1'], 0, 768, 512, 192, 1.8)


def uv(name: Any) -> tuple[float, ...]:
    """(u0, v0, u1, v1) for meshkit's card, half a pixel inside"""
    p, x, y, w, h = CELL[name]
    W, H = SIZE[p]
    return (x + 0.5) / W, 1 - (y + h - 0.5) / H, (x + w - 0.5) / W, 1 - (y + 0.5) / H


def size(name: Any) -> tuple[float, float]:
    """metres"""
    _, _, _, w, h = CELL[name]
    return WIDTH[name], WIDTH[name] * h / w
