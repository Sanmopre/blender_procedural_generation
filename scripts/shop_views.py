"""Pictures of the shops' insides (assets/shops/views.jpg, taken by tests/take_shop_views.py out of the 3D rooms), seen from afar."""

from __future__ import annotations

from typing import Any

TRADES = [
    'pharmacy',
    'bakery',
    'pastry',
    'bar',
    'pub',
    'wine',
    'cafe',
    'gelato',
    'restaurant',
    'greengrocer',
    'butcher',
    'deli',
    'fishmonger',
    'grocery',
    'minimarket',
    'florist',
    'bookshop',
    'news',
    'tobacco',
    'clothes',
    'shoes',
    'haberdashery',
    'hairdresser',
    'barber',
    'jeweller',
    'hardware',
    'electronics',
    'toys',
    'optician',
    'furniture',
    'antiques',
    'laundry',
    'estate',
    'music',
    'spices',
    'souvenirs',
    'vacant',
]
VARIANTS = 6
W, H, COLS, WIDTH = 256, 224, 16, 4096
ROWS = -(-len(TRADES) * VARIANTS // COLS)


def cell(trade: str, v: int) -> tuple[int, int]:
    i = TRADES.index(trade) * VARIANTS + v % VARIANTS
    return i % COLS * W, i // COLS * H


def uv(trade: Any, v: int) -> tuple[float, ...]:
    x, y = cell(trade, v)
    t = ROWS * H
    return (x + 1) / WIDTH, 1 - (y + H - 1) / t, (x + W - 1) / WIDTH, 1 - (y + 1) / t
