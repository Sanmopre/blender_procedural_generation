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

import argparse, json, math, os, random, struct, sys
import numpy as np
import shapely
import shapely.affinity
import tifffile
from PIL import Image, ImageDraw, ImageFilter
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from files import read_json, write_json

DROP = 0.12  # backdrop ground below the site ground (the site ground covers the seam)
CHUNK = 500.0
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


def osm_water(pbf, CX, CY, HALF):
    """natural=water areas (river, ponds, salt pans) around the site, as EPSG:25830 polygons"""
    import osmium
    from shapely import wkb

    from utm import utm_to_latlon, latlon_to_utm

    la0, lo0 = utm_to_latlon(CX - HALF - 500, CY - HALF - 500)
    la1, lo1 = utm_to_latlon(CX + HALF + 500, CY + HALF + 500)
    bb = shapely.box(min(lo0, lo1), min(la0, la1), max(lo0, lo1), max(la0, la1))
    fab = osmium.geom.WKBFactory()
    out = []

    class H(osmium.SimpleHandler):
        def area(self, a):
            """keeps the lakes and wide rivers"""
            t = a.tags
            if (
                t.get('natural') == 'water'
                or t.get('waterway') == 'riverbank'
                or t.get('landuse') in ('basin', 'reservoir', 'salt_pond')
            ):
                try:
                    g = wkb.loads(fab.create_multipolygon(a), hex=True)
                except (RuntimeError, shapely.GEOSException) as e:  # a ring of the map that does not close
                    print('water area left out:', e)
                    return
                if g.intersects(bb):
                    out.append(
                        shapely.transform(
                            g.intersection(bb), lambda c: np.array([latlon_to_utm(la, lo) for lo, la in c])
                        )
                    )

    H().apply_file(pbf, locations=True)
    return out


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
        """adds an array -> its number"""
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
        """adds a mesh with its own node"""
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


class Buffers:
    """the triangles of one chunk of the city"""

    def __init__(self):
        self.points, self.normals, self.uvs, self.colours, self.faces = [], [], [], [], []

    def count(self):
        return sum(len(p) for p in self.points)


def ring_walls(coords, z_lo, z_hi, buf, plain=False):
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
    base = buf.count()
    k = len(pts)
    v = np.zeros((k, 4, 3))
    v[:, 0, :2], v[:, 1, :2], v[:, 2, :2], v[:, 3, :2] = pts, q, q, pts
    v[:, 0, 2] = v[:, 1, 2] = z_lo
    v[:, 2, 2] = v[:, 3, 2] = z_hi
    buf.points.append(to_gl(v[..., 0], v[..., 1], v[..., 2]).reshape(-1, 3))
    n3 = to_gl(out[:, 0], out[:, 1], np.zeros(k))
    buf.normals.append(np.repeat(n3, 4, 0))
    uu = np.stack([u0, u0 + L, u0 + L, u0], -1)
    vv = np.stack([np.zeros(k), np.zeros(k), np.full(k, z_hi - z_lo), np.full(k, z_hi - z_lo)], -1)
    buf.uvs.append(np.stack([uu, vv - 9.0 if plain else vv], -1).reshape(-1, 2))
    o = base + np.arange(k)[:, None] * 4
    buf.faces.append(np.concatenate([o + [0, 1, 2], o + [0, 2, 3]]))


def flat(buf, g, z):
    """a roof: constrained triangulation keeps courtyards open"""
    tv = []
    for t in shapely.constrained_delaunay_triangles(g).geoms:
        c3 = np.asarray(t.exterior.coords)[:3]
        if (c3[1, 0] - c3[0, 0]) * (c3[2, 1] - c3[0, 1]) - (c3[1, 1] - c3[0, 1]) * (c3[2, 0] - c3[0, 0]) < 0:
            c3 = c3[::-1]
        tv.append(c3)
    if tv:
        tv = np.asarray(tv).reshape(-1, 2)
        base = buf.count()
        buf.points.append(to_gl(tv[:, 0], tv[:, 1], np.full(len(tv), z)))
        buf.normals.append(np.tile([0.0, 1.0, 0.0], (len(tv), 1)))
        buf.uvs.append(np.zeros((len(tv), 2)))
        buf.faces.append((base + np.arange(len(tv))).reshape(-1, 3))


class Backdrop:
    """what lies around a site: ground, water, plain buildings"""

    def __init__(self, site, dem, half, water):
        """site: the plan of the streets, whose box is left out; half: metres to each side"""
        self.cx, self.cy = site['center_utm']
        self.z0, self.box, self.half = site['z0'], site['box'], half
        self.site_box = box(*self.box)
        self.inside = box(-half + 50, -half + 50, half - 50, half - 50)
        self.water = water  # its surface, orthometric metres (the DEM flattens water at ~1.2-1.5)
        self.generated = set(site.get('refs', []))  # already in the site GLB, some of them reach out of the site box
        self.levels = [
            (4.0, 640.0),
            (16.0, 1600.0),
            (64.0, half),
        ]  # (cell size, half extent); each is aligned to the next
        with tifffile.TiffFile(dem) as f:
            page = f.pages[0]
            self.dsx, self.dsy = page.tags['ModelPixelScaleTag'].value[:2]
            self.dx0, self.dy0 = page.tags['ModelTiepointTag'].value[3:5]
            self.dem = page.asarray().astype(np.float64)
        self.dem[self.dem < -1000] = -3.0  # nodata = open sea: a few metres under the water plane

    def carve(self, polys):
        """the beds of the water areas, in the ground"""
        mask = Image.new('L', (self.dem.shape[1], self.dem.shape[0]), 0)
        dr = ImageDraw.Draw(mask)

        def pix(cs):
            return [((x - self.dx0) / self.dsx, (self.dy0 - y) / self.dsy) for x, y in cs]

        for g in polys:
            for p in getattr(g, 'geoms', [g]):
                if p.geom_type != 'Polygon':
                    continue
                dr.polygon(pix(p.exterior.coords), fill=255)
                for h in p.interiors:
                    dr.polygon(pix(h.coords), fill=0)
        hard = np.asarray(mask) > 127
        m = np.asarray(mask.filter(ImageFilter.GaussianBlur(2.0)), np.float64) / 255.0
        self.dem = np.where(
            hard | (m > 0.02), self.dem * (1 - m) + (self.water - 2.5) * m, np.maximum(self.dem, self.water + 0.3)
        )
        print('water polygons', len(polys), 'water area km2', round(hard.sum() * self.dsx * self.dsy / 1e6, 2))

    def height(self, x, y):
        """bilinear DEM height (local frame, z0 removed) at local x, y (arrays)"""
        c = (np.asarray(x) + self.cx - self.dx0) / self.dsx - 0.5
        r = (self.dy0 - (np.asarray(y) + self.cy)) / self.dsy - 0.5
        c = np.clip(c, 0, self.dem.shape[1] - 1.001)
        r = np.clip(r, 0, self.dem.shape[0] - 1.001)
        c0, r0 = np.floor(c).astype(int), np.floor(r).astype(int)
        fc, fr = c - c0, r - r0
        h = (
            self.dem[r0, c0] * (1 - fc) * (1 - fr)
            + self.dem[r0, c0 + 1] * fc * (1 - fr)
            + self.dem[r0 + 1, c0] * (1 - fc) * fr
            + self.dem[r0 + 1, c0 + 1] * fc * fr
        )
        return h - self.z0

    def terrain_level(self, i):
        """points, normals, picture coordinates, triangles of one level"""
        s, R = self.levels[i]
        inner = self.levels[i - 1][1] if i > 0 else None
        n = int(round(2 * R / s)) + 1
        g = np.linspace(-R, R, n)
        X, Y = np.meshgrid(g, g[::-1])  # rows run north -> south
        H = self.height(X, Y)
        if i + 1 < len(self.levels):  # outer border: follow the coarser level's edges (no cracks)
            cs = self.levels[i + 1][0]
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
        uv = np.stack([(X + self.half) / (2 * self.half), (self.half - Y) / (2 * self.half)], -1).reshape(-1, 2)
        # cells
        r, c = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing='ij')
        cx0, cx1 = g[c], g[c + 1]
        cy1, cy0 = g[::-1][r], g[::-1][r + 1]
        keep = np.ones_like(r, bool)
        if inner is not None:  # the finer level covers the middle
            keep &= ~((cx0 >= -inner - 1e-6) & (cx1 <= inner + 1e-6) & (cy0 >= -inner - 1e-6) & (cy1 <= inner + 1e-6))
        else:  # the site's own ground covers the site box
            keep &= ~((cx0 >= self.box[0]) & (cx1 <= self.box[2]) & (cy0 >= self.box[1]) & (cy1 <= self.box[3]))
        a = (r * n + c)[keep]
        b, cc, d = a + 1, a + n, a + n + 1  # a=NW b=NE cc=SW d=SE ; glTF up-facing = CCW from above
        tri = np.concatenate([np.stack([a, cc, b], -1), np.stack([b, cc, d], -1)])
        return pos, nrm.reshape(-1, 3), uv, tri

    def terrain(self, glb):
        """the ground, its far ring, and the plane of the water"""
        for i in range(len(self.levels)):
            pos, nrm, uv, tri = self.terrain_level(i)
            glb.mesh(f'Terrain_L{i}', pos, nrm, tri, uv=uv)
            print('terrain level', i, 'tris', len(tri))
            if i == len(self.levels) - 1:
                self.horizon(glb, pos, uv)
        w = self.water - self.z0
        glb.mesh(
            'Water',
            np.array([[-60000, w, -60000], [60000, w, -60000], [60000, w, 60000], [-60000, w, 60000]], float),
            np.tile([0.0, 1.0, 0.0], (4, 1)),
            np.array([[0, 3, 2], [0, 2, 1]]),
            uv=np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float),
        )

    def horizon(self, glb, pos, uv):
        """far ring: edge loop -> 40 km, land to the north, sea to the south"""
        n = int(round(2 * self.half / self.levels[-1][0])) + 1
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
        rim[:, [0, 2]] *= (self.half + 600.0) / self.half
        rim[:, 1] = np.maximum(loop[:, 1], self.water - self.z0 + 0.8)
        outer = loop.copy()
        outer[:, [0, 2]] *= FAR / self.half
        outer[:, 1] = self.water - self.z0 + 5.0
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

    def block(self, p, fl, tint, seed, rnd, chunks):
        """one outline of a building with fl floors -> was it big enough?"""
        if p.geom_type != 'Polygon' or p.area < 4:
            return False
        p = orient(p, 1.0)
        ex = np.asarray(p.exterior.coords)
        zb = float(np.min(self.height(ex[:, 0], ex[:, 1]))) - 0.4
        zt = zb + 0.4 + fl * 3.05 + (0.6 if fl > 1 else 0.3)
        cent = p.representative_point()
        key = (int(math.floor(cent.x / CHUNK)), int(math.floor(cent.y / CHUNK)))
        buf = chunks.setdefault(key, Buffers())
        n0 = buf.count()
        for rg in [p.exterior] + list(p.interiors):
            ring_walls(rg.coords, zb, zt, buf)

        # roof (constrained triangulation keeps courtyards open), sunk behind a parapet near the site
        inner = p.buffer(-0.28, join_style='mitre')
        if fl > 1 and math.hypot(cent.x, cent.y) < 900 and inner.geom_type == 'Polygon' and inner.area > 12:
            flat(buf, p.difference(inner), zt)
            flat(buf, inner, zt - 0.55)
            for rg in [orient(inner, 1.0).exterior] + list(orient(inner, 1.0).interiors):
                ring_walls(rg.coords[::-1], zt - 0.55, zt, buf, plain=True)
            if inner.area > 60:  # stair house, sometimes a second box
                q = p.minimum_rotated_rectangle.exterior.coords
                yaw = math.degrees(math.atan2(q[1][1] - q[0][1], q[1][0] - q[0][0]))
                for w_, d_, h_ in ((1.6, 1.3, 2.5), (0.9, 0.7, 1.3))[: 1 + (rnd.random() < 0.6)]:
                    x_, y_ = cent.x + rnd.uniform(-3, 3), cent.y + rnd.uniform(-3, 3)
                    hut = shapely.affinity.rotate(box(x_ - w_, y_ - d_, x_ + w_, y_ + d_), yaw)
                    if inner.buffer(-0.4).contains(hut):
                        hut = orient(hut, 1.0)
                        ring_walls(hut.exterior.coords, zt - 0.55, zt - 0.55 + h_, buf, plain=True)
                        flat(buf, hut, zt - 0.55 + h_)
        else:
            flat(buf, p, zt)
        n1 = buf.count()
        buf.colours.append(np.tile([tint[0], tint[1], tint[2], seed], (n1 - n0, 1)))
        return True

    def city(self, glb, buildings):
        """every building that is not in the site's own model, as plain blocks"""
        chunks, nparts = {}, 0
        for b in buildings:
            if b['ref'] in self.generated:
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
                            [(x - self.cx, y - self.cy) for x, y in poly['exterior']],
                            [[(x - self.cx, y - self.cy) for x, y in h] for h in poly.get('holes', [])],
                        )
                        g = g.buffer(0).simplify(0.15)
                        g = g.difference(self.site_box.buffer(0.05)).intersection(self.inside)
                    except (ValueError, shapely.GEOSException) as e:  # an outline that is none
                        print('part of', b['ref'], 'left out:', e)
                        continue
                    nparts += sum(self.block(p, fl, tint, seed, rnd, chunks) for p in getattr(g, 'geoms', [g]))
        tot = 0
        for key in sorted(chunks):
            buf = chunks[key]
            if not buf.points:
                continue
            idx = np.concatenate(buf.faces)
            glb.mesh(
                f'City_{key[0]}_{key[1]}',
                np.concatenate(buf.points),
                np.concatenate(buf.normals),
                idx,
                uv=np.concatenate(buf.uvs),
                col=np.concatenate(buf.colours),
            )
            tot += len(idx)
        print('city parts', nparts, 'chunks', len(chunks), 'tris', tot)


def ortho(source, target, cx, cy, half, size):
    """the aerial photo over the terrain as one picture -> level of the source, its metres per pixel"""
    of = tifffile.TiffFile(source)
    o0 = of.pages[0]
    osx = o0.tags['ModelPixelScaleTag'].value[0]
    otie = o0.tags['ModelTiepointTag'].value
    OX0, OY0 = otie[3], otie[4]
    lvl = 0
    while lvl + 1 < len(of.pages) and osx * (o0.shape[1] / of.pages[lvl + 1].shape[1]) <= 2 * half / size * 1.1:
        lvl += 1
    pg = of.pages[lvl]
    res = osx * o0.shape[1] / pg.shape[1]
    c0 = int(round((cx - half - OX0) / res))
    r0 = int(round((OY0 - (cy + half)) / res))
    npx = int(round(2 * half / res))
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
    if npx != size:
        im = im.resize((size, size), Image.LANCZOS)
    im.save(target, quality=90)
    print('ortho level', lvl, 'res', res, 'px', npx, '->', size)
    return lvl, res


def main():
    p = argparse.ArgumentParser(description='the surroundings of a generated region, for the Godot demo')
    p.add_argument('site')
    p.add_argument('buildings')
    p.add_argument('dem')
    p.add_argument('ortho')
    p.add_argument('out')
    p.add_argument('--half', type=float, default=4000, help='metres from the centre to the edge')
    p.add_argument('--tex', type=int, default=8192, help='size of the aerial photo in pixels')
    p.add_argument('--pbf', help='OpenStreetMap extract, for the water')
    p.add_argument('--water', type=float, default=1.1, help='height of the water in metres')
    a = p.parse_args()
    site = read_json(a.site)
    os.makedirs(a.out, exist_ok=True)
    back = Backdrop(site, a.dem, a.half, a.water)
    if a.pbf:
        back.carve(osm_water(a.pbf, back.cx, back.cy, a.half))
    glb = GLB()
    back.terrain(glb)
    back.city(glb, read_json(a.buildings)['buildings'])
    glb.write(os.path.join(a.out, 'backdrop.glb'))
    level, res = ortho(a.ortho, os.path.join(a.out, 'ortho.jpg'), back.cx, back.cy, a.half, a.tex)
    write_json(
        os.path.join(a.out, 'backdrop.json'),
        {
            'half': a.half,
            'center_utm': [back.cx, back.cy],
            'z0': back.z0,
            'site_box': site['box'],
            'ortho_level': level,
            'ortho_res_m': res,
            'tex': a.tex,
            'credits': 'Orthophoto: PNOA (c) IGN/CNIG, CC BY 4.0. Terrain: MDT05 (c) IGN/CNIG, CC BY 4.0. '
            'Buildings: Direccion General del Catastro.',
        },
        indent=1,
    )


if __name__ == '__main__':
    main()
