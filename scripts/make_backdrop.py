"""Surroundings ("backdrop") for a generated region, for the Godot demo project.

The generated GLB covers only the site box (a few hundred metres). To fly around it without the
world ending at its edge, this script makes a cheap far field from the same open data:

  * terrain: the DEM as a multi-resolution mesh (4 m near the site, 16 m, then 64 m out to the edge),
    with a hole where the site's own ground is, dropped a few cm below it; a far ring carries the
    ground on to the horizon, and a water plane fills the OSM water areas (carved into the DEM);
  * city: every Catastro building part around the site (outside the site box) extruded to
    floors x 3 m, in 500 m chunks (one node each, so Godot can frustum-cull them).
    UV0 = (metres along the wall, metres above the base) for a procedural facade shader,
    COLOR_0 = wall tint (rgb) + a per-building random value (a);
  * ortho.jpg: the PNOA orthophoto over the terrain extent (~1 m/px), the terrain's texture and,
    sampled by world position in the shader, the colour of the extruded roofs.

Coordinates are the generated GLB's: metres from the region centre (EPSG:25830) and the site's z0,
glTF axes (x = east, y = up, z = south).

Usage: python make_backdrop.py <site_input.json> <catastro_buildings.json> <dem.tif> <ortho.tif> <out_dir>
       [--half 4000] [--tex 8192] [--pbf region.osm.pbf] [--water 1.1]
"""

import sys, os, json, struct, math, random
import numpy as np
import tifffile
from PIL import Image
import shapely
import shapely.affinity
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

args = [a for a in sys.argv[1:] if not a.startswith('--')]
opts = {sys.argv[i][2:]: sys.argv[i + 1] for i in range(1, len(sys.argv) - 1) if sys.argv[i].startswith('--')}
args = [a for a in args if a not in opts.values()]
SITE, CAT, DEM, ORTHO, OUT = args[:5]
HALF = float(opts.get('half', 4000))
TEX = int(opts.get('tex', 8192))
os.makedirs(OUT, exist_ok=True)

site = json.load(open(SITE))
CX, CY = site['center_utm']
Z0 = site['z0']
SX0, SY0, SX1, SY1 = site['box']
SITE_BOX = box(SX0, SY0, SX1, SY1)
DROP = 0.12  # backdrop ground below the site ground (the site ground covers the seam)
SEA = -9999.0

# ------------------------------------------------------------------ DEM
tf = tifffile.TiffFile(DEM)
pg = tf.pages[0]
dsx, dsy = pg.tags['ModelPixelScaleTag'].value[:2]
tie = pg.tags['ModelTiepointTag'].value
DX0, DY0 = tie[3], tie[4]
dem = pg.asarray().astype(np.float64)
dem[dem < -1000] = -3.0  # nodata = open sea: a few metres under the water plane
WATER = float(opts.get('water', 1.1))  # water surface, orthometric metres (the DEM flattens water at ~1.2-1.5)


def osm_water(pbf):
    """natural=water areas (river, ponds, salt pans) around the site, as EPSG:25830 polygons"""
    import osmium
    from shapely import wkb

    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from utm import utm_to_latlon, latlon_to_utm

    la0, lo0 = utm_to_latlon(CX - HALF - 500, CY - HALF - 500)
    la1, lo1 = utm_to_latlon(CX + HALF + 500, CY + HALF + 500)
    bb = shapely.box(min(lo0, lo1), min(la0, la1), max(lo0, lo1), max(la0, la1))
    fab = osmium.geom.WKBFactory()
    out = []

    class H(osmium.SimpleHandler):
        def area(self, a):
            t = a.tags
            if (
                t.get('natural') == 'water'
                or t.get('waterway') == 'riverbank'
                or t.get('landuse') in ('basin', 'reservoir', 'salt_pond')
            ):
                try:
                    g = wkb.loads(fab.create_multipolygon(a), hex=True)
                except Exception:
                    return
                if g.intersects(bb):
                    out.append(
                        shapely.transform(
                            g.intersection(bb), lambda c: np.array([latlon_to_utm(la, lo) for lo, la in c])
                        )
                    )

    H().apply_file(pbf, locations=True)
    return out


if 'pbf' in opts:
    from PIL import ImageDraw, ImageFilter

    polys = osm_water(opts['pbf'])
    mask = Image.new('L', (dem.shape[1], dem.shape[0]), 0)
    dr = ImageDraw.Draw(mask)

    def pix(cs):
        return [((x - DX0) / dsx, (DY0 - y) / dsy) for x, y in cs]

    for g in polys:
        for p in getattr(g, 'geoms', [g]):
            if p.geom_type != 'Polygon':
                continue
            dr.polygon(pix(p.exterior.coords), fill=255)
            for h in p.interiors:
                dr.polygon(pix(h.coords), fill=0)
    hard = np.asarray(mask) > 127
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(2.0)), np.float64) / 255.0
    dem = np.where(hard | (m > 0.02), dem * (1 - m) + (WATER - 2.5) * m, np.maximum(dem, WATER + 0.3))
    print('water polygons', len(polys), 'water area km2', round(hard.sum() * dsx * dsy / 1e6, 2))


def height(x, y):
    """bilinear DEM height (local frame, z0 removed) at local x, y (arrays)"""
    c = (np.asarray(x) + CX - DX0) / dsx - 0.5
    r = (DY0 - (np.asarray(y) + CY)) / dsy - 0.5
    c = np.clip(c, 0, dem.shape[1] - 1.001)
    r = np.clip(r, 0, dem.shape[0] - 1.001)
    c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
    fc, fr = c - c0, r - r0
    h = (
        dem[r0, c0] * (1 - fc) * (1 - fr)
        + dem[r0, c0 + 1] * fc * (1 - fr)
        + dem[r0 + 1, c0] * (1 - fc) * fr
        + dem[r0 + 1, c0 + 1] * fc * fr
    )
    return h - Z0


# ------------------------------------------------------------------ glTF writer
class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.j = {
            'asset': {'version': '2.0', 'generator': 'procedural_buildings make_backdrop.py'},
            'scene': 0,
            'scenes': [{'nodes': []}],
            'nodes': [],
            'meshes': [],
            'accessors': [],
            'bufferViews': [],
            'buffers': [],
        }

    def _view(self, arr, target):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin += arr.tobytes()
        self.j['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': arr.nbytes, 'target': target})
        return len(self.j['bufferViews']) - 1

    def _acc(self, arr, typ, minmax=False):
        ct = {np.float32: 5126, np.uint32: 5125}[arr.dtype.type]
        a = {
            'bufferView': self._view(arr, 34963 if typ == 'SCALAR' else 34962),
            'componentType': ct,
            'count': len(arr),
            'type': typ,
        }
        if minmax:
            a['min'] = arr.min(0).tolist()
            a['max'] = arr.max(0).tolist()
        self.j['accessors'].append(a)
        return len(self.j['accessors']) - 1

    def mesh(self, name, pos, nrm, idx, uv=None, col=None):
        attr = {
            'POSITION': self._acc(pos.astype(np.float32), 'VEC3', True),
            'NORMAL': self._acc(nrm.astype(np.float32), 'VEC3'),
        }
        if uv is not None:
            attr['TEXCOORD_0'] = self._acc(uv.astype(np.float32), 'VEC2')
        if col is not None:
            attr['COLOR_0'] = self._acc(col.astype(np.float32), 'VEC4')
        self.j['meshes'].append(
            {
                'name': name,
                'primitives': [
                    {'attributes': attr, 'indices': self._acc(idx.astype(np.uint32).ravel(), 'SCALAR'), 'mode': 4}
                ],
            }
        )
        self.j['nodes'].append({'name': name, 'mesh': len(self.j['meshes']) - 1})
        self.j['scenes'][0]['nodes'].append(len(self.j['nodes']) - 1)

    def write(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        self.j['buffers'] = [{'byteLength': len(self.bin)}]
        js = json.dumps(self.j, separators=(',', ':')).encode()
        js += b' ' * (-len(js) % 4)
        with open(path, 'wb') as f:
            f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(self.bin)))
            f.write(struct.pack('<II', len(js), 0x4E4F534A) + js)
            f.write(struct.pack('<II', len(self.bin), 0x004E4942) + bytes(self.bin))


def to_gl(x, y, z):
    """local (east, north, up) -> glTF (x, y, z) = (east, up, -north)"""
    return np.stack([x, z, -y], -1)


# ------------------------------------------------------------------ terrain
LEVELS = [(4.0, 640.0), (16.0, 1600.0), (64.0, HALF)]  # (cell size, half extent); each level is aligned to the next


def terrain_level(i):
    s, R = LEVELS[i]
    inner = LEVELS[i - 1][1] if i > 0 else None
    n = int(round(2 * R / s)) + 1
    g = np.linspace(-R, R, n)
    X, Y = np.meshgrid(g, g[::-1])  # rows run north -> south
    H = height(X, Y)
    if i + 1 < len(LEVELS):  # outer border: follow the coarser level's edges (no cracks)
        cs = LEVELS[i + 1][0]
        k = int(round(cs / s))
        for border in (H[0, :], H[-1, :], H[:, 0], H[:, -1]):
            for j in range(0, n - 1, k):
                a, b = border[j], border[j + k]
                for t in range(1, k):
                    border[j + t] = a + (b - a) * t / k
    H = H - DROP
    # normals from the grid (central differences)
    gy, gx = np.gradient(H, s)
    nrm = np.stack([-gx, np.ones_like(H), -gy], -1)  # rows run south, so gy = dH/dz (glTF z = south)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    pos = to_gl(X, Y, H).reshape(-1, 3)
    uv = np.stack([(X + HALF) / (2 * HALF), (HALF - Y) / (2 * HALF)], -1).reshape(-1, 2)
    # cells
    r, c = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing='ij')
    cx0, cx1 = g[c], g[c + 1]
    cy1, cy0 = g[::-1][r], g[::-1][r + 1]
    keep = np.ones_like(r, bool)
    if inner is not None:  # the finer level covers the middle
        keep &= ~((cx0 >= -inner - 1e-6) & (cx1 <= inner + 1e-6) & (cy0 >= -inner - 1e-6) & (cy1 <= inner + 1e-6))
    else:  # the site's own ground covers the site box
        keep &= ~((cx0 >= SX0) & (cx1 <= SX1) & (cy0 >= SY0) & (cy1 <= SY1))
    a = (r * n + c)[keep]
    b, cc, d = a + 1, a + n, a + n + 1  # a=NW b=NE cc=SW d=SE ; glTF up-facing = CCW from above
    tri = np.concatenate([np.stack([a, cc, b], -1), np.stack([b, cc, d], -1)])
    return pos, nrm.reshape(-1, 3), uv, tri


glb = GLB()
for i in range(len(LEVELS)):
    pos, nrm, uv, tri = terrain_level(i)
    glb.mesh('Terrain_L%d' % i, pos, nrm, tri, uv=uv)
    print('terrain level', i, 'tris', len(tri))
    if i == len(LEVELS) - 1:  # far ring: edge loop -> 40 km, land to the north, sea to the south
        n = int(round(2 * HALF / LEVELS[i][0])) + 1
        grid = pos.reshape(n, n, 3)
        loop = np.concatenate([grid[0, :-1], grid[:-1, -1], grid[-1, ::-1][:-1], grid[::-1, 0][:-1]])
        luv = np.concatenate(
            [
                uv.reshape(n, n, 2)[0, :-1],
                uv.reshape(n, n, 2)[:-1, -1],
                uv.reshape(n, n, 2)[-1, ::-1][:-1],
                uv.reshape(n, n, 2)[::-1, 0][:-1],
            ]
        )
        # three loops: the data edge, a land rim 600 m out (water channels end there instead of
        # turning into long radial stripes where a slope crosses the water plane), the horizon
        FAR = 40000.0
        rim = loop.copy()
        rim[:, [0, 2]] *= (HALF + 600.0) / HALF
        rim[:, 1] = np.maximum(loop[:, 1], WATER - Z0 + 0.8)
        outer = loop.copy()
        outer[:, [0, 2]] *= FAR / HALF
        outer[:, 1] = WATER - Z0 + 5.0
        k = len(loop)
        fp = np.concatenate([loop, rim, outer])
        a = np.arange(k)
        b = (a + 1) % k
        # the loops run clockwise seen from above, so (inner a, inner b, outer b) turns counter-clockwise: up-facing
        ftri = np.concatenate(
            [
                np.stack([a, b, b + k], -1),
                np.stack([a, b + k, a + k], -1),
                np.stack([a + k, b + k, b + 2 * k], -1),
                np.stack([a + k, b + 2 * k, a + 2 * k], -1),
            ]
        )
        glb.mesh('Terrain_Far', fp, np.tile([0.0, 1.0, 0.0], (3 * k, 1)), ftri, uv=np.concatenate([luv, luv, luv]))
w = WATER - Z0
glb.mesh(
    'Water',
    np.array([[-60000, w, -60000], [60000, w, -60000], [60000, w, 60000], [-60000, w, 60000]], float),
    np.tile([0.0, 1.0, 0.0], (4, 1)),
    np.array([[0, 3, 2], [0, 2, 1]]),
    uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float),
)

# ------------------------------------------------------------------ city
PALETTE = [
    (0.90, 0.88, 0.82),
    (0.94, 0.93, 0.90),
    (0.88, 0.80, 0.62),
    (0.90, 0.72, 0.42),
    (0.80, 0.62, 0.42),
    (0.94, 0.87, 0.68),
    (0.76, 0.75, 0.72),
    (0.84, 0.58, 0.42),
    (0.62, 0.32, 0.22),
    (0.68, 0.42, 0.30),
    (0.72, 0.80, 0.84),
    (0.93, 0.80, 0.72),
]
cat = json.load(open(CAT))
CHUNK = 500.0
chunks = {}
lim = box(-HALF + 50, -HALF + 50, HALF - 50, HALF - 50)
nparts = 0


def ring_walls(coords, z_lo, z_hi, P, N, U, I, plain=False):
    """plain: no windows (parapets, stair houses): the shader paints none where UV.y < 0"""
    pts = np.asarray(coords)[:-1]
    q = np.roll(pts, -1, 0)
    L = np.linalg.norm(q - pts, axis=1)
    m = L > 0.05
    pts, q, L = pts[m], q[m], L[m]
    if len(pts) < 3:
        return
    u0 = np.concatenate([[0], np.cumsum(L)[:-1]])
    out = np.stack([q[:, 1] - pts[:, 1], -(q[:, 0] - pts[:, 0])], -1) / L[:, None]
    base = len(P) and sum(len(p) for p in P)
    k = len(pts)
    v = np.zeros((k, 4, 3))
    v[:, 0, :2], v[:, 1, :2], v[:, 2, :2], v[:, 3, :2] = pts, q, q, pts
    v[:, 0, 2] = v[:, 1, 2] = z_lo
    v[:, 2, 2] = v[:, 3, 2] = z_hi
    P.append(to_gl(v[..., 0], v[..., 1], v[..., 2]).reshape(-1, 3))
    n3 = to_gl(out[:, 0], out[:, 1], np.zeros(k))
    N.append(np.repeat(n3, 4, 0))
    uu = np.stack([u0, u0 + L, u0 + L, u0], -1)
    vv = np.stack([np.zeros(k), np.zeros(k), np.full(k, z_hi - z_lo), np.full(k, z_hi - z_lo)], -1)
    U.append(np.stack([uu, vv - 9.0 if plain else vv], -1).reshape(-1, 2))
    o = base + np.arange(k)[:, None] * 4
    I.append(np.concatenate([o + [0, 1, 2], o + [0, 2, 3]]))


GENERATED = set(site.get('refs', []))  # already in the site GLB, some of them reach out of the site box
for b in cat['buildings']:
    if b['ref'] in GENERATED:
        continue
    rnd = random.Random(b['ref'])
    tint = rnd.choice(PALETTE)
    seed = rnd.random()
    for part in b.get('parts', []):
        fl = int(part.get('floors_above') or 0)
        if fl <= 0:
            continue
        for poly in part['polys']:
            try:
                g = Polygon(
                    [(x - CX, y - CY) for x, y in poly['exterior']],
                    [[(x - CX, y - CY) for x, y in h] for h in poly.get('holes', [])],
                )
                g = g.buffer(0).simplify(0.15)
                g = g.difference(SITE_BOX.buffer(0.05)).intersection(lim)
            except Exception:
                continue
            for p in getattr(g, 'geoms', [g]):
                if p.geom_type != 'Polygon' or p.area < 4:
                    continue
                p = orient(p, 1.0)
                ex = np.asarray(p.exterior.coords)
                zb = float(np.min(height(ex[:, 0], ex[:, 1]))) - 0.4
                zt = zb + 0.4 + fl * 3.05 + (0.6 if fl > 1 else 0.3)
                cent = p.representative_point()
                key = (int(math.floor(cent.x / CHUNK)), int(math.floor(cent.y / CHUNK)))
                P, N, U, C, I = chunks.setdefault(key, ([], [], [], [], []))
                n0 = sum(len(x) for x in P)
                for rg in [p.exterior] + list(p.interiors):
                    ring_walls(rg.coords, zb, zt, P, N, U, I)

                # roof (constrained triangulation keeps courtyards open), sunk behind a parapet near the site
                def flat(g, z):
                    tv = []
                    for t in shapely.constrained_delaunay_triangles(g).geoms:
                        c3 = np.asarray(t.exterior.coords)[:3]
                        if (c3[1, 0] - c3[0, 0]) * (c3[2, 1] - c3[0, 1]) - (c3[1, 1] - c3[0, 1]) * (
                            c3[2, 0] - c3[0, 0]
                        ) < 0:
                            c3 = c3[::-1]
                        tv.append(c3)
                    if tv:
                        tv = np.asarray(tv).reshape(-1, 2)
                        base = sum(len(x) for x in P)
                        P.append(to_gl(tv[:, 0], tv[:, 1], np.full(len(tv), z)))
                        N.append(np.tile([0.0, 1.0, 0.0], (len(tv), 1)))
                        U.append(np.zeros((len(tv), 2)))
                        I.append((base + np.arange(len(tv))).reshape(-1, 3))

                inner = p.buffer(-0.28, join_style='mitre')
                if fl > 1 and math.hypot(cent.x, cent.y) < 900 and inner.geom_type == 'Polygon' and inner.area > 12:
                    flat(p.difference(inner), zt)
                    flat(inner, zt - 0.55)
                    for rg in [orient(inner, 1.0).exterior] + list(orient(inner, 1.0).interiors):
                        ring_walls(rg.coords[::-1], zt - 0.55, zt, P, N, U, I, plain=True)
                    if inner.area > 60:  # stair house, sometimes a second box
                        q = p.minimum_rotated_rectangle.exterior.coords
                        yaw = math.degrees(math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]))
                        for w_, d_, h_ in ((1.6, 1.3, 2.5), (0.9, 0.7, 1.3))[: 1 + (rnd.random() < 0.6)]:
                            x_, y_ = cent.x + rnd.uniform(-3, 3), cent.y + rnd.uniform(-3, 3)
                            hut = shapely.affinity.rotate(box(x_ - w_, y_ - d_, x_ + w_, y_ + d_), yaw)
                            if inner.buffer(-0.4).contains(hut):
                                hut = orient(hut, 1.0)
                                ring_walls(hut.exterior.coords, zt - 0.55, zt - 0.55 + h_, P, N, U, I, plain=True)
                                flat(hut, zt - 0.55 + h_)
                else:
                    flat(p, zt)
                n1 = sum(len(x) for x in P)
                C.append(np.tile([tint[0], tint[1], tint[2], seed], (n1 - n0, 1)))
                nparts += 1

tot = 0
for key in sorted(chunks):
    P, N, U, C, I = chunks[key]
    if not P:
        continue
    idx = np.concatenate(I)
    glb.mesh(
        'City_%d_%d' % (key[0], key[1]),
        np.concatenate(P),
        np.concatenate(N),
        idx,
        uv=np.concatenate(U),
        col=np.concatenate(C),
    )
    tot += len(idx)
print('city parts', nparts, 'chunks', len(chunks), 'tris', tot)
glb.write(os.path.join(OUT, 'backdrop.glb'))

# ------------------------------------------------------------------ ortho texture
of = tifffile.TiffFile(ORTHO)
o0 = of.pages[0]
osx = o0.tags['ModelPixelScaleTag'].value[0]
otie = o0.tags['ModelTiepointTag'].value
OX0, OY0 = otie[3], otie[4]
lvl = 0
while lvl + 1 < len(of.pages) and osx * (o0.shape[1] / of.pages[lvl + 1].shape[1]) <= 2 * HALF / TEX * 1.1:
    lvl += 1
pg = of.pages[lvl]
res = osx * o0.shape[1] / pg.shape[1]
c0 = int(round((CX - HALF - OX0) / res))
r0 = int(round((OY0 - (CY + HALF)) / res))
npx = int(round(2 * HALF / res))
tw, th = pg.tilewidth, pg.tilelength
ntx = math.ceil(pg.shape[1] / tw)
img = np.zeros((npx, npx, 3), np.uint8)
fh = of.filehandle
for tr in range(max(0, r0 // th), min(math.ceil(pg.shape[0] / th), (r0 + npx) // th + 1)):
    for tc in range(max(0, c0 // tw), min(ntx, (c0 + npx) // tw + 1)):
        i = tr * ntx + tc
        fh.seek(pg.dataoffsets[i])
        data = fh.read(pg.databytecounts[i])
        tile = pg.decode(data, i, jpegtables=pg.jpegtables)[0]
        tile = np.asarray(tile).reshape(th, tw, -1)[..., :3]
        y0, x0 = tr * th - r0, tc * tw - c0
        ys, xs = max(0, y0), max(0, x0)
        ye, xe = min(npx, y0 + th), min(npx, x0 + tw)
        if ye > ys and xe > xs:
            img[ys:ye, xs:xe] = tile[ys - y0 : ye - y0, xs - x0 : xe - x0]
im = Image.fromarray(img)
if npx != TEX:
    im = im.resize((TEX, TEX), Image.LANCZOS)
im.save(os.path.join(OUT, 'ortho.jpg'), quality=90)
json.dump(
    {
        'half': HALF,
        'center_utm': [CX, CY],
        'z0': Z0,
        'site_box': site['box'],
        'ortho_level': lvl,
        'ortho_res_m': res,
        'tex': TEX,
        'credits': 'Orthophoto: PNOA (c) IGN/CNIG, CC BY 4.0. Terrain: MDT05 (c) IGN/CNIG, CC BY 4.0. '
        'Buildings: Direccion General del Catastro.',
    },
    open(os.path.join(OUT, 'backdrop.json'), 'w'),
    indent=1,
)
print('ortho level', lvl, 'res', res, 'px', npx, '->', TEX)
