"""Extract catastro INSPIRE buildings + building parts inside a bbox (EPSG:25830)
straight from the raw zip, streaming (the Madrid file is ~2.6 GB uncompressed).
Provinces delivered in another UTM zone (e.g. Huelva, EPSG:25829) are reprojected to EPSG:25830,
the CRS of the tileset, the DEM and the OSM extraction.

Usage: python extract_catastro.py <zip> <cx> <cy> <half_size_m> <out.json>
"""

import sys, os, re, json, zipfile, io

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from utm import zone_to_zone

ZIP, CX, CY, HALF, OUT = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
ZONE = 30  # source UTM zone, from the GML srsName (EPSG:258zz)
X0, X1, Y0, Y1 = CX - HALF, CX + HALF, CY - HALF, CY + HALF


def set_source_zone(zone):
    """bbox test in the source CRS: the target box (25830) mapped to the source zone, with a margin"""
    global ZONE, X0, X1, Y0, Y1
    ZONE = zone
    if zone == 30:
        return
    cs = [zone_to_zone(CX + sx * HALF, CY + sy * HALF, 30, zone) for sx in (-1, 1) for sy in (-1, 1)]
    X0, X1 = min(c[0] for c in cs) - 5, max(c[0] for c in cs) + 5
    Y0, Y1 = min(c[1] for c in cs) - 5, max(c[1] for c in cs) + 5


RE_POS = re.compile(r'<gml:posList[^>]*>([^<]+)</gml:posList>')
RE_EXT = re.compile(r'<gml:exterior>(.*?)</gml:exterior>', re.S)
RE_INT = re.compile(r'<gml:interior>(.*?)</gml:interior>', re.S)
RE_PATCH = re.compile(r'<gml:PolygonPatch>(.*?)</gml:PolygonPatch>', re.S)
RE_ID = re.compile(r'<base:localId>\s*([^<]+?)\s*</base:localId>')


def tag(txt, name):
    m = re.search(r'<[^>]*' + name + r'[^>]*>([^<]*)<', txt)
    return m.group(1).strip() if m else None


def parse_ring(s):
    v = [float(t) for t in s.split()]
    pts = list(zip(v[0::2], v[1::2]))
    if ZONE != 30:
        pts = [tuple(round(c, 3) for c in zone_to_zone(x, y, ZONE, 30)) for x, y in pts]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


def iter_members(zf, name):
    with zf.open(name) as fh:
        txt = io.TextIOWrapper(fh, encoding='iso-8859-1')
        buf = ''
        while True:
            chunk = txt.read(1 << 22)
            if not chunk:
                break
            buf += chunk
            parts = buf.split('</gml:featureMember>')
            buf = parts.pop()
            for p in parts:
                yield p


def in_bbox(member):
    m = RE_POS.search(member)
    if not m:
        return False
    v = m.group(1).split()
    x, y = float(v[0]), float(v[1])
    return X0 <= x <= X1 and Y0 <= y <= Y1


def polys(member):
    out = []
    for patch in RE_PATCH.findall(member):
        ext = RE_EXT.search(patch)
        if not ext:
            continue
        e = parse_ring(RE_POS.search(ext.group(1)).group(1))
        holes = [parse_ring(RE_POS.search(h).group(1)) for h in RE_INT.findall(patch)]
        out.append({'exterior': e, 'holes': holes})
    return out


zf = zipfile.ZipFile(ZIP)
names = zf.namelist()
bname = [n for n in names if n.endswith('.building.gml')][0]
pname = [n for n in names if n.endswith('.buildingpart.gml')][0]

with zf.open(bname) as fh:
    m = re.search(rb'srsName="[^"]*?(\d{5})"', fh.read(200000))
epsg = int(m.group(1)) if m else 25830
set_source_zone(epsg - 25800)
print('source CRS EPSG:%d' % epsg, '(reprojected to EPSG:25830)' if epsg != 25830 else '', flush=True)

buildings = {}
print('scanning buildings...', flush=True)
for m in iter_members(zf, bname):
    if '<bu-ext2d:Building ' not in m or not in_bbox(m):
        continue
    ref = RE_ID.search(m).group(1)
    buildings[ref] = {
        'ref': ref,
        'use': tag(m, 'currentUse'),
        'condition': tag(m, 'conditionOfConstruction'),
        'year': (tag(m, 'bu-core2d:end') or tag(m, 'timePosition') or '')[:4],
        'dwellings': tag(m, 'numberOfDwellings'),
        'units': tag(m, 'numberOfBuildingUnits'),
        'floors_above': tag(m, 'numberOfFloorsAboveGround'),
        'footprint': polys(m),
        'parts': [],
    }
print('buildings in bbox:', len(buildings), flush=True)

print('scanning parts...', flush=True)
n = 0
for m in iter_members(zf, pname):
    if '<bu-ext2d:BuildingPart ' not in m:
        continue
    pid = RE_ID.search(m).group(1)
    ref = pid.split('_part')[0]
    if ref not in buildings:
        continue
    buildings[ref]['parts'].append(
        {
            'id': pid,
            'floors_above': int(tag(m, 'numberOfFloorsAboveGround') or 0),
            'floors_below': int(tag(m, 'numberOfFloorsBelowGround') or 0),
            'polys': polys(m),
        }
    )
    n += 1
print('parts:', n, flush=True)

json.dump({'crs': 'EPSG:25830', 'center': [CX, CY], 'buildings': list(buildings.values())}, open(OUT, 'w'), indent=1)
print('wrote', OUT)
