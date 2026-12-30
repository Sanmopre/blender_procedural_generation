"""Extract catastro INSPIRE buildings + building parts inside a bbox (EPSG:25830)
straight from the raw zip, streaming (the Madrid file is ~2.6 GB uncompressed).
Provinces delivered in another UTM zone (e.g. Huelva, EPSG:25829) are reprojected to EPSG:25830,
the CRS of the tileset, the DEM and the OSM extraction.

Usage: python extract_catastro.py <zip> <cx> <cy> <half_size_m> <out.json>
"""

import argparse, io, os, re, sys, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from files import write_json
from utm import zone_to_zone

TARGET = 30  # UTM zone of what is written


RE_POS = re.compile(r'<gml:posList[^>]*>([^<]+)</gml:posList>')
RE_EXT = re.compile(r'<gml:exterior>(.*?)</gml:exterior>', re.DOTALL)
RE_INT = re.compile(r'<gml:interior>(.*?)</gml:interior>', re.DOTALL)
RE_PATCH = re.compile(r'<gml:PolygonPatch>(.*?)</gml:PolygonPatch>', re.DOTALL)
RE_ID = re.compile(r'<base:localId>\s*([^<]+?)\s*</base:localId>')


def tag(txt, name):
    m = re.search(r'<[^>]*' + name + r'[^>]*>([^<]*)<', txt)
    return m.group(1).strip() if m else None


def members(archive, name):
    """the XML text of each building, one after the other"""
    with archive.open(name) as fh:
        txt = io.TextIOWrapper(fh, encoding='iso-8859-1')
        buf = ''
        while chunk := txt.read(1 << 22):
            buf += chunk
            parts = buf.split('</gml:featureMember>')
            buf = parts.pop()
            yield from parts


class Extract:
    """the buildings of one square"""

    def __init__(self, cx, cy, half, zone=TARGET):
        """zone: the UTM zone of the source. Its own box is the wanted one there, with a margin"""
        self.zone = zone
        self.box = (cx - half, cy - half, cx + half, cy + half)
        if zone != TARGET:
            cs = [zone_to_zone(cx + i * half, cy + j * half, TARGET, zone) for i in (-1, 1) for j in (-1, 1)]
            e, n = [c[0] for c in cs], [c[1] for c in cs]
            self.box = (min(e) - 5, min(n) - 5, max(e) + 5, max(n) + 5)

    def ring(self, text):
        v = [float(t) for t in text.split()]
        pts = list(zip(v[0::2], v[1::2]))
        if self.zone != TARGET:
            pts = [tuple(round(c, 3) for c in zone_to_zone(x, y, self.zone, TARGET)) for x, y in pts]
        return pts[:-1] if len(pts) > 1 and pts[0] == pts[-1] else pts

    def inside(self, member):
        m = RE_POS.search(member)
        if not m:
            return False
        x, y = (float(v) for v in m.group(1).split()[:2])
        x0, y0, x1, y1 = self.box
        return x0 <= x <= x1 and y0 <= y <= y1

    def polys(self, member):
        out = []
        for patch in RE_PATCH.findall(member):
            if ext := RE_EXT.search(patch):
                holes = [self.ring(RE_POS.search(h).group(1)) for h in RE_INT.findall(patch)]
                out.append({'exterior': self.ring(RE_POS.search(ext.group(1)).group(1)), 'holes': holes})
        return out

    def buildings(self, texts):
        """{reference: building} without its parts"""
        out = {}
        for m in texts:
            if '<bu-ext2d:Building ' not in m or not self.inside(m):
                continue
            ref = RE_ID.search(m).group(1)
            out[ref] = {
                'ref': ref,
                'use': tag(m, 'currentUse'),
                'condition': tag(m, 'conditionOfConstruction'),
                'year': (tag(m, 'bu-core2d:end') or tag(m, 'timePosition') or '')[:4],
                'dwellings': tag(m, 'numberOfDwellings'),
                'units': tag(m, 'numberOfBuildingUnits'),
                'floors_above': tag(m, 'numberOfFloorsAboveGround'),
                'footprint': self.polys(m),
                'parts': [],
            }
        return out

    def add_parts(self, buildings, texts):
        """the parts of these buildings, into them -> how many"""
        n = 0
        for m in texts:
            if '<bu-ext2d:BuildingPart ' not in m:
                continue
            pid = RE_ID.search(m).group(1)
            b = buildings.get(pid.split('_part')[0])
            if b is None:
                continue
            b['parts'].append(
                {
                    'id': pid,
                    'floors_above': int(tag(m, 'numberOfFloorsAboveGround') or 0),
                    'floors_below': int(tag(m, 'numberOfFloorsBelowGround') or 0),
                    'polys': self.polys(m),
                }
            )
            n += 1
        return n


def member_name(archive, end):
    """the file of the zip with this end"""
    found = [n for n in archive.namelist() if n.endswith(end)]
    if not found:
        sys.exit(f'{archive.filename}: no {end} in it. Is it the zip of the buildings of a municipality?')
    return found[0]


def main():
    p = argparse.ArgumentParser(description='buildings of the Catastro in a square')
    p.add_argument('zip')
    p.add_argument('cx', type=float)
    p.add_argument('cy', type=float)
    p.add_argument('half', type=float, help='half the side of the square in metres')
    p.add_argument('out')
    a = p.parse_args()
    with zipfile.ZipFile(a.zip) as z:
        whole, parts = member_name(z, '.building.gml'), member_name(z, '.buildingpart.gml')
        with z.open(whole) as fh:
            m = re.search(rb'srsName="[^"]*?(\d{5})"', fh.read(200000))
        epsg = int(m.group(1)) if m else 25800 + TARGET
        print(f'source CRS EPSG:{epsg}', '(reprojected to EPSG:25830)' if epsg != 25830 else '', flush=True)
        e = Extract(a.cx, a.cy, a.half, epsg - 25800)
        print('scanning buildings...', flush=True)
        found = e.buildings(members(z, whole))
        print('buildings in bbox:', len(found), flush=True)
        print('scanning parts...', flush=True)
        print('parts:', e.add_parts(found, members(z, parts)), flush=True)
    write_json(a.out, {'crs': 'EPSG:25830', 'center': [a.cx, a.cy], 'buildings': list(found.values())}, indent=1)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
