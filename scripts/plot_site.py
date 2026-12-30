"""Draws the plan of a site as a picture, to look at it: python scripts/plot_site.py <site.json> <out.png>"""

import math, os, sys

from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from files import read_json

SCALE = 6  # pixels per metre
GROUND = {  # in the order in which they are drawn
    'ground': (180, 160, 130),
    'grass': (90, 160, 70),
    'setts': (150, 140, 160),
    'slabs': (205, 200, 190),
    'mosaic': (90, 110, 150),
    'brickpave': (190, 110, 80),
    'lawn': (120, 190, 90),
    'plaza': (225, 210, 230),
    'concrete': (200, 200, 200),
    'sidewalk': (215, 215, 205),
    'curb': (60, 60, 60),
    'gutter': (240, 240, 120),
    'asphalt': (70, 70, 80),
}
PROPS = (  # colour of each kind of the planned props (scripts/furniture.py)
    (0, 140, 0),
    (150, 80, 20),
    (0, 90, 40),
    (0, 0, 0),
    (0, 160, 200),
    (255, 200, 0),
    (255, 120, 0),
    (0, 60, 220),
    (160, 160, 160),
    (220, 0, 0),
    (120, 200, 60),
    (60, 100, 30),
    (90, 0, 160),
)
RADIUS = {0: 9, 11: 9, 7: 5, 3: 2}  # of their dots
HANGING = {'sail': (255, 170, 0), 'bulbs': (255, 90, 160), 'garland': (255, 90, 160)}  # across the street
SQUARES = {'fountain_big': 18, 'bandstand': 20, 'kiosk': 9, 'parasol': 8}


class Plot:
    """the picture of one site"""

    def __init__(self, site):
        self.site = site
        self.x0, y0, x1, self.y1 = site['box']
        self.image = Image.new('RGB', (int((x1 - self.x0) * SCALE), int((self.y1 - y0) * SCALE)), 'white')
        self.draw = ImageDraw.Draw(self.image)

    def at(self, p):
        return (p[0] - self.x0) * SCALE, (self.y1 - p[1]) * SCALE

    def ring(self, pts):
        return [self.at(p) for p in pts]

    def ground(self):
        for name, colour in GROUND.items():
            mask = Image.new('L', self.image.size, 0)
            m = ImageDraw.Draw(mask)
            for outer, *holes in self.site['areas'].get(name, {'polys': []})['polys']:
                m.polygon(self.ring(outer), fill=255)
                for h in holes:
                    m.polygon(self.ring(h), fill=0)
            self.image.paste(colour, mask=mask)

    def lines(self):
        s, d = self.site, self.draw
        for c in s['context']:
            d.polygon(self.ring(c['poly']), outline=(120, 0, 0))
        for l in s['lines']:
            d.line(self.ring(l['pts']), fill=(255, 255, 255) if l['kind'] != 2 else (0, 200, 255), width=2)
        for c in s['crossings']:
            d.line([self.at(c['a']), self.at(c['b'])], fill=(255, 120, 0), width=10)
        for name, width in (('curb_lines', 1), ('walls', 4)):
            for l in s.get(name, []):
                d.line(self.ring(l), fill=(255, 0, 0), width=width)

    def props(self):
        """coloured dots by kind"""
        for p in self.site.get('props', []):
            x, y = self.at((p['x'], p['y']))
            r = RADIUS.get(p['k'], 4)
            self.draw.ellipse([x - r, y - r, x + r, y + r], fill=PROPS[p['k']], outline=(255, 255, 255))

    def street_life(self):
        """lines for what hangs across the street, squares for the rest (scripts/street_life.py)"""
        for r in self.site.get('street', []):
            kit = r['k'].partition('|')[0]
            x, y = self.at(r['p'])
            if kit in HANGING:
                a, b = math.cos(r['yaw']) * 3 * SCALE, -math.sin(r['yaw']) * 3 * SCALE
                self.draw.line([x - a, y - b, x + a, y + b], fill=HANGING[kit], width=4)
            elif kit not in ('spot', 'grate'):
                q = SQUARES.get(kit, 3)
                self.draw.rectangle([x - q, y - q, x + q, y + q], fill=(200, 30, 30) if q > 3 else (20, 90, 20))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    p = Plot(read_json(sys.argv[1]))
    p.ground()
    p.lines()
    p.props()
    p.street_life()
    p.image.save(sys.argv[2])


if __name__ == '__main__':
    main()
