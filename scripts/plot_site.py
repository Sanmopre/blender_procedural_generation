"""debug plot of a site json: plot_site.py site.json out.png"""

import json, sys
from PIL import Image, ImageDraw

s = json.load(open(sys.argv[1]))
X0, Y0, X1, Y1 = s['box']
S = 6
img = Image.new('RGB', (int((X1 - X0) * S), int((Y1 - Y0) * S)), 'white')
d = ImageDraw.Draw(img)


def P(x, y):
    return ((x - X0) * S, (Y1 - y) * S)


COL = {
    'lawn': (120, 190, 90),
    'plaza': (225, 210, 230),
    'concrete': (200, 200, 200),
    'ground': (180, 160, 130),
    'grass': (90, 160, 70),
    'setts': (150, 140, 160),
    'slabs': (205, 200, 190),
    'mosaic': (90, 110, 150),
    'brickpave': (190, 110, 80),
    'sidewalk': (215, 215, 205),
    'curb': (60, 60, 60),
    'gutter': (240, 240, 120),
    'asphalt': (70, 70, 80),
}
for k in [
    'ground',
    'grass',
    'setts',
    'slabs',
    'mosaic',
    'brickpave',
    'lawn',
    'plaza',
    'concrete',
    'sidewalk',
    'curb',
    'gutter',
    'asphalt',
]:
    mask = Image.new('L', img.size, 0)
    m = ImageDraw.Draw(mask)
    for poly in s['areas'].get(k, {'polys': []})['polys']:
        m.polygon([P(*p) for p in poly[0]], fill=255)
        for h in poly[1:]:
            m.polygon([P(*p) for p in h], fill=0)
    img.paste(COL[k], mask=mask)
for c in s['context']:
    d.polygon([P(*p) for p in c['poly']], outline=(120, 0, 0))
for l in s['lines']:
    d.line([P(*p) for p in l['pts']], fill=(255, 255, 255) if l['kind'] != 2 else (0, 200, 255), width=2)
for c in s['crossings']:
    d.line([P(*c['a']), P(*c['b'])], fill=(255, 120, 0), width=10)
for l in s['curb_lines']:
    d.line([P(*p) for p in l], fill=(255, 0, 0), width=1)
for l in s.get('walls', []):
    d.line([P(*p) for p in l], fill=(255, 0, 0), width=4)
img.save(sys.argv[2])
# planned props (scripts/furniture.py): coloured dots by kind, wall lanterns as triangles
PCOL = {
    'lawn': (120, 190, 90),
    'plaza': (225, 210, 230),
    'concrete': (200, 200, 200),
    0: (0, 140, 0),
    1: (150, 80, 20),
    2: (0, 90, 40),
    3: (0, 0, 0),
    4: (0, 160, 200),
    5: (255, 200, 0),
    6: (255, 120, 0),
    7: (0, 60, 220),
    8: (160, 160, 160),
    9: (220, 0, 0),
    10: (120, 200, 60),
    11: (60, 100, 30),
    12: (90, 0, 160),
}
img = Image.open(sys.argv[2])
d = ImageDraw.Draw(img)
for p in s.get('props', []):
    x, y = P(p['x'], p['y'])
    r = {0: 9, 11: 9, 7: 5, 3: 2}.get(p['k'], 4)
    d.ellipse([x - r, y - r, x + r, y + r], fill=PCOL[p['k']], outline=(255, 255, 255))
# street life (scripts/street_life.py): lines for what hangs across the street, squares for the rest
import math

for r in s.get('street', []):
    k = r['k'].partition('|')[0]
    x, y = P(*r['p'][:2])
    if k in ('sail', 'bulbs', 'garland'):
        a, b = math.cos(r['yaw']) * 3 * S, -math.sin(r['yaw']) * 3 * S
        d.line([x - a, y - b, x + a, y + b], fill=(255, 170, 0) if k == 'sail' else (255, 90, 160), width=4)
    elif k not in ('spot', 'grate'):
        q = {'fountain_big': 18, 'bandstand': 20, 'kiosk': 9, 'parasol': 8}.get(k, 3)
        d.rectangle([x - q, y - q, x + q, y + q], fill=(200, 30, 30) if q > 3 else (20, 90, 20))
img.save(sys.argv[2])
