"""Which style applies where: zones drawn on a map, with a transition across every border.

The file is GeoJSON (the building zones of the tileset pipeline, regions/<country>/zones/zones.geojson, or any other):

  {"type": "FeatureCollection",
   "style_defaults": {"style": "urban", "transition_m": 80, "mix": 1.0, "heights": "data", "lang": "es"},
   "features": [{"type": "Feature", "geometry": Polygon or MultiPolygon in lon/lat,
                 "properties": {"name": "...", "style": "business", "transition_m": 120, "mix": 0.8, "heights": "style"}}]}

  style         a file of styles/, without .json. A feature without a style is no style zone (it is skipped)
  transition_m  width of the band, half on each side of the border, where both types of building stand side by side
  mix           how much of that band takes part: 0 a hard border, 1 half and half at the border
  heights       "data": floors of the source; "style": floors of the style, evened out inside the transition
  lang          language of the signs, one for the whole map ("" = the one of each style)

Later features lie on top of earlier ones, and a border belongs to the zone on top. A file with "crs": "local" is in metres.

A building is looked up a little away from where it stands: a displacement that comes from its reference (so it is the same in every
run and in every tile), up to half the transition. Far from a border that changes nothing; close to one, some buildings take the
type of the other side, more of them the closer they are. The same rule is written in the map tool (tools/atlas/style_zones.js) and
in the tiler (building_profiles.cpp) of spain_tileset_generator; data/style_map_vectors.json keeps the three equal.
"""

import json, math, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from files import write_json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R_EARTH = 6378137.0
DEFAULTS = {'style': None, 'transition_m': 80.0, 'mix': 1.0, 'heights': 'data', 'lang': ''}
M32 = 0xFFFFFFFF


def hash32(s, salt=0):
    """FNV-1a over the UTF-8 bytes, then the finalizer of MurmurHash3"""
    h = 2166136261 ^ salt
    for c in str(s).encode('utf-8'):
        h = (h ^ c) * 16777619 & M32
    h ^= h >> 16
    h = h * 0x85EBCA6B & M32
    h ^= h >> 13
    h = h * 0xC2B2AE35 & M32
    return h ^ h >> 16


def unit(s, salt=0):
    return hash32(s, salt) / 4294967296.0


def in_rings(rings, x, y):
    c = False
    for r in rings:
        j = len(r) - 1
        for i in range(len(r)):
            (x0, y0), (x1, y1) = r[i][:2], r[j][:2]
            if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
                c = not c
            j = i
    return c


class Zone:
    def __init__(self, geom, props, defaults):
        self.polys = (
            [geom['coordinates']]
            if geom['type'] == 'Polygon'
            else geom['coordinates']
            if geom['type'] == 'MultiPolygon'
            else []
        )
        self.style, self.name = props['style'], props.get('name') or props['style']
        self.w = max(0.0, float(props.get('transition_m', defaults['transition_m'])))
        self.mix = min(1.0, max(0.0, float(props.get('mix', defaults['mix']))))
        self.heights = props.get('heights', defaults['heights'])

    def contains(self, x, y):
        return any(in_rings(p, x, y) for p in self.polys)


class StyleMap:
    def __init__(self, doc, fallback=None):
        """fallback: style outside the zones, if the file does not name one"""
        self.local = doc.get('crs') == 'local'
        d = self.defaults = {
            **DEFAULTS,
            **{k: v for k, v in (doc.get('style_defaults') or {}).items() if v is not None},
        }
        d['style'] = d['style'] or fallback
        self.lang = d['lang']
        self.zones = [
            Zone(f['geometry'], f['properties'], d)
            for f in doc['features']
            if (f.get('properties') or {}).get('style') and f.get('geometry')
        ]

    @classmethod
    def load(cls, path, fallback=None):
        with open(path, encoding='utf-8') as f:
            return cls(json.load(f), fallback)

    # everything below takes map coordinates: lon, lat (or metres, in a local file)
    def shift(self, x, y, e, n):
        """the point e metres east and n metres north"""
        if self.local:
            return x + e, y + n
        k = 180 / math.pi / R_EARTH
        return x + e * k / math.cos(math.radians(y)), y + n * k

    def hard(self, x, y):
        """number of the zone on top at a point, -1 outside all of them"""
        for i in range(len(self.zones) - 1, -1, -1):
            if self.zones[i].contains(x, y):
                return i
        return -1

    def pick(self, x, y, u_dir, u_rad, u_mix):
        """number of the zone that a thing standing at x, y belongs to; the three u in [0, 1) are its own"""
        a, r = 2 * math.pi * u_dir, 0.5 * math.sqrt(u_rad)
        e, n = r * math.cos(a), r * math.sin(a)
        for i in range(len(self.zones) - 1, -1, -1):
            z = self.zones[i]
            here = z.contains(x, y)
            if z.w <= 0 or u_mix >= z.mix:
                if here:
                    return i
                continue
            q = self.shift(x, y, e * z.w, n * z.w)
            if z.contains(*q):
                return i
            if here:  # pushed out: what lies there, unless that is the business of a higher zone
                h = self.hard(*q)
                return min(h, i)
        return -1

    def zone_of(self, ref, x, y):
        return self.pick(x, y, unit(ref, 1), unit(ref, 2), unit(ref, 3))

    def name(self, i):
        return self.zones[i].style if i >= 0 else self.defaults['style']

    def style_of(self, ref, x, y):
        return self.name(self.zone_of(ref, x, y))

    def heights_of(self, i):
        return self.zones[i].heights if i >= 0 else self.defaults['heights']

    def shares(self, x, y, n=48):
        """{style: share of the buildings around x, y}"""
        out = {}
        for k in range(n):  # R3 low-discrepancy sequence
            s = self.name(
                self.pick(
                    x, y, (0.5 + k * 0.8191725134) % 1, (0.5 + k * 0.6710436067) % 1, (0.5 + k * 0.5497004779) % 1
                )
            )
            out[s] = out.get(s, 0) + 1 / n
        return out

    def styles(self):
        return [s for s in dict.fromkeys([self.defaults['style']] + [z.style for z in self.zones]) if s]


class Placed:
    """a StyleMap seen from the local metres of one run (origin center_utm in crs)"""

    def __init__(self, smap, center, crs):
        """smap in the coordinates of a place whose middle is `center`"""
        self.map, self.c = smap, center
        if smap.local:
            self.to_map = lambda x, y: (x + center[0], y + center[1])
        elif crs == 'local':
            raise SystemExit(
                'zones in lon/lat need a real place: this layout is "local" (give the zones "crs": "local" too)'
            )
        else:
            code = int(str(crs).split(':')[-1])
            try:
                from pyproj import Transformer

                t = Transformer.from_crs(code, 4326, always_xy=True)
                self.to_map = lambda x, y: t.transform(x + center[0], y + center[1])
            except ImportError:  # ETRS89 or WGS84 / UTM north
                import utm

                if not (25828 <= code <= 25838 or 32601 <= code <= 32660):
                    raise SystemExit(f'{crs}: install pyproj to use zones with this coordinate system')
                self.to_map = lambda x, y: utm.utm_to_latlon(x + center[0], y + center[1], code % 100)[::-1]

    def zone_of(self, ref, x, y):
        return self.map.zone_of(ref, *self.to_map(x, y))

    def style_of(self, ref, x, y):
        return self.map.style_of(ref, *self.to_map(x, y))

    def shares(self, x, y):
        return self.map.shares(*self.to_map(x, y))


# ---------------------------------------------------------------- test vectors shared with the two other implementations
def vectors():
    """places and their expected styles, which the two other implementations are tested with as well"""

    def sq(x, y, w, h):
        return [[[x, y], [x + w, y], [x + w, y + h], [x, y + h], [x, y]]]

    def f(style, geom, **p):
        return {
            'type': 'Feature',
            'properties': {'style': style, **p},
            'geometry': {'type': 'Polygon', 'coordinates': geom},
        }

    doc = {
        'type': 'FeatureCollection',
        'style_defaults': {'style': 'urban', 'transition_m': 90, 'mix': 0.9},
        'features': [
            f('business', sq(-3.702, 40.41, 0.004, 0.004), transition_m=160),
            f('suburb', sq(-3.698, 40.41, 0.004, 0.004)),  # shares a border with the first
            {
                'type': 'Feature',
                'properties': {'profile': 'metropolis'},
                'geometry': {'type': 'Polygon', 'coordinates': sq(-3.71, 40.4, 0.02, 0.02)},
            },
            f('village', sq(-3.7005, 40.412, 0.004, 0.003), transition_m=60, mix=0.5),
            f('medieval', sq(-3.6965, 40.4105, 0.001, 0.001), transition_m=0),
        ],
    }
    m = StyleMap(doc)
    rows = []
    for i in range(400):
        x, y = -3.7035 + 0.011 * unit(f'p{i}', 7), 40.4085 + 0.008 * unit(f'p{i}', 8)
        rows.append([f'ñ{i}', round(x, 7), round(y, 7)])
    return {
        'zones': doc,
        'hashes': [[s, k, hash32(s, k)] for s in ('', 'a', '1653101PB8215S', 'calle ñ') for k in (0, 1, 3)],
        'picks': [r + [m.zone_of(*r)] for r in rows],
    }


if __name__ == '__main__':
    write_json(os.path.join(ROOT, 'data', 'style_map_vectors.json'), vectors(), ensure_ascii=False)
