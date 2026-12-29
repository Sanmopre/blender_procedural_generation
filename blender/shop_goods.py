"""What shops sell and are furnished with. A Room collects faces that all use one picture (scripts/shop_atlas.py) in four strengths of
glow: whatever looks up or towards the street and is close to the lamps gets the bright one, so that the light of the shop has a
direction although no engine computes it. +Y points to the street, the shop lies at negative y.
"""
import json, math, os, random, sys
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import shop_atlas as A
import people_kits

_goods = {}


def scanned(name, lod):
    if not _goods:
        z = np.load(os.path.join(ROOT, 'assets', 'shops', 'goods.npz')); _goods.update({k: z[k] for k in z.files})
        with open(os.path.join(ROOT, 'assets', 'shops', 'goods.json')) as f:
            _goods['size'] = {k: v[1] for k, v in json.load(f).items()}
    return [_goods[f'{name}_{lod}_{k}'] for k in ('v', 'f', 'uv', 'n')]


def size(name):
    scanned('apple', 0)
    return _goods['size'][name]


class Room:
    def __init__(self, mk, M, h=2.8, depth=2.4, seed=0, outside=False):
        self.mk, self.M, self.h, self.depth, self.outside = mk, M, h, depth, outside
        self.rnd = random.Random(seed); self.boxes = []

    # ------------------------------------------------------------ faces
    def light(self, n, y, z):
        """0 bright ... 3 dim"""
        if self.outside:
            return 4                                                    # in the open the sun does it
        l = max(0.0, n[1] * .42 + n[2] * .90) * .72 + .30
        l *= 1.0 - .22 * min(1, max(0, -y) / 2.4); l *= .80 + .22 * min(1, z / self.h)
        return 0 if l > .62 else 1 if l > .47 else 2 if l > .31 else 3

    def quad(self, a, b, c, d, cell, level=None, uv=None):
        """a b c d counter-clockwise, a is the lower left corner of the picture"""
        n = np.cross(np.subtract(b, a), np.subtract(d, a)); n = n / (np.linalg.norm(n) or 1)
        u0, v0, u1, v1 = uv or A.uv(cell)
        self.mk.add([a, b, c, d], [(0, 1, 2, 3)], self.M['shop'][self.light(n, (a[1] + c[1]) / 2, (a[2] + c[2]) / 2) if level is None else level], uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)], closed=False)

    def front(self, x0, x1, y, z0, z1, cell, **k): self.quad((x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1), cell, **k)

    def box(self, x0, x1, y0, y1, z0, z1, cell, front=None, top=None, faces='flrt'):
        if 'f' in faces: self.front(x0, x1, y1, z0, z1, front or cell)
        if 'l' in faces: self.quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), cell)
        if 'r' in faces: self.quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), cell)
        if 't' in faces: self.quad((x1, y1, z1), (x0, y1, z1), (x0, y0, z1), (x1, y0, z1), top or cell)
        if 'b' in faces: self.quad((x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0), cell)
        if 'k' in faces: self.quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), cell)

    def tiled(self, x0, x1, y0, y1, z0, z1, cell, side, size=.9, level=None):
        """a wall ('back', 'left' = at x1, 'right') or a 'floor' / 'ceiling' covered with a picture that covers `size` metres"""
        a0, a1, b0, b1 = {'back': (x0, x1, z0, z1), 'left': (y0, y1, z0, z1), 'right': (y0, y1, z0, z1)}.get(side, (x0, x1, y0, y1))
        na, nb = max(1, math.ceil((a1 - a0) / size - .15)), max(1, math.ceil((b1 - b0) / size - .15)); u0, v0, u1, v1 = A.uv(cell)
        for i in range(na):
            for j in range(nb):
                p, q, r, s = a0 + (a1 - a0) * i / na, a0 + (a1 - a0) * (i + 1) / na, b0 + (b1 - b0) * j / nb, b0 + (b1 - b0) * (j + 1) / nb
                if side == 'back': self.quad((q, y0, r), (p, y0, r), (p, y0, s), (q, y0, s), cell, level)
                elif side == 'left': self.quad((x1, q, r), (x1, p, r), (x1, p, s), (x1, q, s), cell, level)
                elif side == 'right': self.quad((x0, p, r), (x0, q, r), (x0, q, s), (x0, p, s), cell, level)
                elif side == 'floor': self.quad((q, s, z0), (p, s, z0), (p, r, z0), (q, r, z0), cell, level)
                else: self.quad((q, r, z1), (p, r, z1), (p, s, z1), (q, s, z1), cell, level)

    def turned(self, prof, x, y, z, cell, seg=8, cap=None, band=None, squash=1.0):
        """a body of revolution, prof = [(radius, height)]; band = (from ring, to ring, cell): the label around it"""
        U = A.uv(cell); L = A.uv(band[2]) if band else U; P = lambda r, h, k: (x + r * math.cos(k * math.tau / seg), y + r * squash * math.sin(k * math.tau / seg), z + h)
        for i in range(len(prof) - 1):
            (r0, h0), (r1, h1) = prof[i], prof[i + 1]; lab = band and band[0] <= i < band[1]; u = L if lab else U
            for k in range(seg):
                if math.sin((k + .5) * math.tau / seg) < -.75: continue                                # (nobody sees the back)
                g, e = (.5 - .5 * math.cos((k + j) * math.tau / seg) for j in (0, 1)) if lab else (.2, .8)
                a, b, c, d = P(r0, h0, k), P(r0, h0, k + 1), P(r1, h1, k + 1), P(r1, h1, k); q = lambda t, s: (u[0] + (u[2] - u[0]) * t, u[1] + (u[3] - u[1]) * s)
                n = (math.cos((k + .5) * math.tau / seg) * (h1 - h0), math.sin((k + .5) * math.tau / seg) * (h1 - h0), r0 - r1); l = math.sqrt(sum(v * v for v in n)) or 1
                fs = [(0, 1, 2, 3)] if r0 > 1e-4 and r1 > 1e-4 else [(0, 1, 2)] if r1 <= 1e-4 else [(0, 2, 3)]
                self.mk.add([a, b, c, d], fs, self.M['shop'][self.light([v / l for v in n], y, z + h0)], uvs=[q(g, .1), q(e, .1), q(e, .9), q(g, .9)], closed=False, smooth=True)
        if cap:
            r, h = prof[-1]; u0, v0, u1, v1 = A.uv(cap); a = [k * math.tau / seg for k in range(seg)]
            self.mk.add([P(r, h, k) for k in range(seg)], [tuple(range(seg))], self.M['shop'][self.light((0, 0, 1), y, z + h)], uvs=[((u0 + u1) / 2 + (u1 - u0) * .5 * math.cos(q), (v0 + v1) / 2 + (v1 - v0) * .5 * math.sin(q)) for q in a], closed=False)

    def lump(self, x, y, z, a, b, c, cell, yaw=0.0, rings=3, seg=8):
        """half an ellipsoid lying on z: loaves, cakes, cushions, fruit. The picture lies on it from above"""
        u0, v0, u1, v1 = A.uv(cell); ca, sa = math.cos(yaw), math.sin(yaw); vs, uv, fs = [], [], []
        for i in range(rings + 1):
            t = math.pi / 2 * i / rings
            for k in range(seg):
                p, q, r = math.cos(t) ** .7 * math.cos(k * math.tau / seg), math.cos(t) ** .7 * math.sin(k * math.tau / seg), math.sin(t)
                vs.append((x + a * p * ca - b * q * sa, y + a * p * sa + b * q * ca, z + c * r)); uv.append((u0 + (u1 - u0) * (.5 + .48 * p), v0 + (v1 - v0) * (.5 + .48 * q)))
        for i in range(rings):
            for k in range(seg):
                e = (k + 1) % seg; f = (i * seg + k, i * seg + e, (i + 1) * seg + e, (i + 1) * seg + k)
                n = np.cross(np.subtract(vs[f[1]], vs[f[0]]), np.subtract(vs[f[3]], vs[f[0]])) if i < rings - 1 else (0, 0, 1); fs.append((f, self.light(n / (np.linalg.norm(n) or 1), y, z)))
        for l in range(5):
            g = [f for f, m in fs if m == l]
            if g: self.mk.add(vs, g, self.M['shop'][l], uvs=uv, smooth=True, closed=False)

    def good(self, name, x, y, z, yaw=0.0, s=1.0, far=False, tilt=0.0, lay=False):
        """a scanned thing, standing on z. lay: on its side (along x before yaw); tilt: towards the street"""
        V, F, U, N = scanned(name, 1 if far or self.mk.lod or y < -1.0 and size(name)[2] * s < .6 else 0); V, N = V.astype(float), N.astype(float) / 127
        if lay:
            r = lambda q: np.stack([q[:, 2], q[:, 1], -q[:, 0]], -1); V = r(V) - [size(name)[2] / 2, 0, 0]; V[:, 2] -= V[:, 2].min(); N = r(N.reshape(-1, 3)).reshape(-1, 3, 3)
        if tilt:
            c, q = math.cos(tilt), math.sin(tilt); R = np.array([[1, 0, 0], [0, c, q], [0, -q, c]]); V, N = V @ R.T, N @ R.T
        c, q = math.cos(yaw), math.sin(yaw); R = np.array([[c, -q, 0], [q, c, 0], [0, 0, 1]])
        V = V @ R.T * s + [x, y, z]; N = N @ R.T; b = len(self.mk.v); self.mk.v += [tuple(p) for p in V.tolist()]
        for f, u, n, p in zip((F.astype(int) + b).tolist(), U.astype(float).tolist(), N.tolist(), V[F].mean(1).tolist()):
            m = [sum(k) / 3 for k in zip(*n)]
            self.mk.f.append(tuple(f)); self.mk.m.append(self.M['shop'][self.light(m, p[1], p[2])]); self.mk.s.append(True); self.mk.uv.append([tuple(k) for k in u]); self.mk.n.append([tuple(k) for k in n])

    def flowers(self, x, y, z, w, h, cell, yaw=0.0, n=2):
        """crossed cards with alpha"""
        uv = A.uv(cell, True); m = self.M['shop_cut'][1 if self.outside else 0]
        for k in range(n):
            a = yaw + k * math.pi / n + .35; dx, dy = math.cos(a) * w / 2, math.sin(a) * w / 2
            up = [(0.0, .25, 1.0)] * 4                                  # soft light, whichever way the card stands
            self.mk.card((x + dx, y + dy, z), (x - dx, y - dy, z), (x - dx, y - dy, z + h), (x + dx, y + dy, z + h), m, uv, up)

    def figure(self, v, x, y, z, yaw, colours, cloth=None, far=False):
        """a person or a mannequin out of assets/people in the plain colours of the picture: skin, hair, top, legs, shoes"""
        F = people_kits.figures(); vs, f, m = (F[f'{v}_{2 if far else 1}_{k}'] for k in 'vfm'); c, s = math.cos(yaw), math.sin(yaw); b = len(self.mk.v); vs = vs.astype(float)
        P = np.stack([vs[:, 0] * c - vs[:, 1] * s + x, vs[:, 0] * s + vs[:, 1] * c + y, vs[:, 2] + z], -1); self.mk.v += [tuple(p) for p in P.tolist()]
        cols = [*colours, colours[4], colours[4], colours[3], colours[4]]; cells = [A.uv(k if k in A.DRAWN else 'c_' + k) for k in cols]; tri = P[f.astype(int)]; N = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
        for t, k, n, p, q in zip((f.astype(int) + b).tolist(), m.tolist(), N.tolist(), tri.tolist(), vs[f.astype(int)].tolist()):
            u0, v0, u1, v1 = cells[k]
            self.mk.f.append(tuple(t)); self.mk.m.append(self.M['shop'][self.light(n, y, p[0][2])]); self.mk.s.append(True); self.mk.n.append(None)
            self.mk.uv.append([(u0 + (u1 - u0) * min(1, max(0, a / .9 + .5)), v0 + (v1 - v0) * min(1, max(0, d / 1.8))) for a, _, d in q])

    def shoe(self, x, y, z, cell, yaw=0.0, heel=.0, s=1.0, sole='c_dark'):
        L = [(-.135, .030, .075 + heel), (-.12, .036, .095 + heel), (-.06, .036, .085 + heel * .8), (0, .036, .060 + heel * .3), (.06, .044, .045), (.11, .040, .035), (.14, .022, .022)]; c, q = math.cos(yaw), math.sin(yaw); u0, v0, u1, v1 = A.uv(cell); w = A.uv(sole)
        for i in range(len(L) - 1):
            (a, r, h), (b, t, k) = L[i], L[i + 1]; za, zb = heel * max(0, -a / .135) ** .8, heel * max(0, -b / .135) ** .8; p = lambda l, o, g: (x + s * (l * c - o * q), y + s * (l * q + o * c), z + s * g)
            for o0, h0, o1, h1, o2, h2, o3, h3 in ((r, za, t, zb, t * .55, k, r * .55, h), (r * .55, h, t * .55, k, -t * .55, k, -r * .55, h), (-r * .55, h, -t * .55, k, -t, zb, -r, za)):
                P = [p(a, o0, h0), p(b, o1, h1), p(b, o2, h2), p(a, o3, h3)]; n = np.cross(np.subtract(P[3], P[0]), np.subtract(P[1], P[0])); n = n / (np.linalg.norm(n) or 1)
                self.mk.add(P, [(3, 2, 1, 0)] if n[2] >= -.2 else [(0, 1, 2, 3)], self.M['shop'][self.light(np.abs(n), y, z)], uvs=[(u0 + (u1 - u0) * (.1 + .13 * i), v0 + (v1 - v0) * .5)] * 4, smooth=True, closed=False)
        if heel > .03:
            X, Y, Z = x - .115 * c * s, y - .115 * q * s, z; self.box(X - .012, X + .012, Y - .012, Y + .012, Z, Z + heel * s, sole)

    def bag(self, x, y, z, cell, w=.26, h=.20, d=.11):
        self.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, z, z + h, cell); p = [(x + w * .28 * math.cos(t), y, z + h + h * .55 * math.sin(t)) for t in np.linspace(0, math.pi, 7)]
        self.rod(p, .007, cell)

    def rod(self, path, r, cell, seg=4):
        self.mk.tube(path, r, self.M['shop'][4 if self.outside else 1], seg)
        u0, v0, u1, v1 = A.uv(cell if cell in A.DRAWN else 'c_' + cell); k = 0
        for i in range(len(self.mk.uv) - 1, -1, -1):                    # the tube has no picture coordinates of its own
            if self.mk.uv[i] is not None or k > 400: break
            self.mk.uv[i] = [((u0 + u1) / 2, (v0 + v1) / 2)] * len(self.mk.f[i]); k += 1

    def globe(self, x, y, z, r, cell='c_lamp'):
        self.mk.lathe([(r * math.sin(t), -r * math.cos(t)) for t in np.linspace(.15, math.pi - .15, 6)], x, y, self.M['shop_lamp'], 8, z=z)

    # ------------------------------------------------------------ what lies in a row on a shelf. kind(room, height available) -> (width, depth, height, draw(x, y of its front, z))
    def item(self, kind, hmax):
        r = self.rnd; name, _, arg = kind.partition(':')
        if name == 'pack':
            c = r.randrange(36); w = r.uniform(.10, .16); h = min(hmax, w * 1.45); n = r.choice([1, 2, 2, 3]); d = .10
            return w * n + .008 * (n - 1), d, h, lambda x, y, z: [self.box(x - (w * n + .008 * (n - 1)) / 2 + i * (w + .008), x - (w * n + .008 * (n - 1)) / 2 + i * (w + .008) + w, y - d, y, z, z + h, f'pack_{c}') for i in range(n)]
        if name == 'pill':
            c, w, h = r.randrange(24), r.uniform(.09, .13), r.uniform(.05, .065); k = max(1, min(int(hmax / h), r.randint(1, 4)))
            return w, .08, h * k, lambda x, y, z: self.box(x - w / 2, x + w / 2, y - .08, y, z, z + h * k, 'c_white', front=None) or [self.front(x - w / 2, x + w / 2, y + .001, z + h * i + .001, z + h * (i + 1) - .001, f'pill_{c}') for i in range(k)]
        if name == 'books':
            w, h, c = r.uniform(.28, .62), min(hmax - .01, r.uniform(.20, .27)), r.randrange(3) if arg != 'old' else r.choice([3, 4]); a = r.uniform(0, .5); u0, v0, u1, v1 = A.uv(f'spines_{c}'); U = lambda t: u0 + (u1 - u0) * t
            k = min(1, a + w / 1.3)

            def draw(x, y, z):
                for q, (p, e) in enumerate(((0, .5), (.5, 1))):         # two pieces, one a little further back
                    X0, X1 = x + w / 2 - w * e, x + w / 2 - w * p; self.quad((X1, y - .015 * q, z), (X0, y - .015 * q, z), (X0, y - .015 * q, z + h), (X1, y - .015 * q, z + h), '', uv=(U(a + (k - a) * p), v0, U(a + (k - a) * e), v1 - (v1 - v0) * .03))
                self.box(x - w / 2, x + w / 2, y - .16, y - .02, z, z + h * .74, 'c_cream', faces='lrt')
            return w, .17, h, draw
        if name in ('cover', 'mag', 'home', 'poster', 'vinyl'):         # standing with their face to the street
            n = A.count(name) or 1; c = f'{name}_{r.randrange(n)}' if name != 'vinyl' else 'vinyl' if r.random() < .4 else f'cloth_{r.randrange(18)}'; W, H = A.DRAWN[c][2:]; h = min(hmax, {'cover': .23, 'mag': .28, 'home': .21, 'poster': .5, 'vinyl': .31}[name]); w = h * W / H
            return w, .07, h * .97, lambda x, y, z: (self.quad((x + w / 2, y, z), (x - w / 2, y, z), (x - w / 2, y - .06, z + h * .97), (x + w / 2, y - .06, z + h * .97), c), self.box(x - w / 2 + .002, x + w / 2 - .002, y - .07, y - .062, z, z + h * .9, 'c_cream', faces='lrt'))
        if name in ('bottle', 'liquor', 'oil', 'perfume', 'shampoo'):
            g = {'bottle': ['green', 'coal', 'olive', 'choc', 'wine'], 'liquor': ['tan', 'copper', 'ice', 'green', 'mustard', 'coal', 'rose'], 'oil': ['mustard', 'olive', 'yellow'], 'perfume': ['ice', 'pink', 'gold', 'lilac', 'coal'], 'shampoo': ['white', 'mint', 'rose', 'orange', 'teal', 'black']}[name]
            H = min(hmax, {'bottle': .31, 'liquor': .29, 'oil': .27, 'perfume': .13, 'shampoo': .21}[name] * r.uniform(.92, 1.06)); R = {'bottle': .038, 'liquor': .042, 'oil': .036, 'perfume': .034, 'shampoo': .034}[name]; c, l, cap = 'c_' + r.choice(g), f'label_{r.randrange(16)}', 'c_' + r.choice(['gold', 'red', 'black', 'white'])
            sh = [(R, 0), (R, .16), (R, .50), (R, .62), (R * .38, .78), (R * .36, 1)] if name in ('bottle', 'liquor', 'oil') else [(R, 0), (R, .15), (R, .62), (R, .72), (R * .5, .78), (R * .5, 1)]
            n = int(arg or r.choice([1, 2, 3, 4])); W = 2 * R + .012
            return W * n, 2 * R, H, lambda x, y, z: [(self.turned([(a, b * H) for a, b in sh], x - W * (n - 1) / 2 + W * i, y - R, z, c, 7, band=(1, 2, l)), self.turned([(sh[-1][0] * 1.12, .88 * H), (sh[-1][0] * 1.12, H + .003)], x - W * (n - 1) / 2 + W * i, y - R, z, cap, 6, cap)) for i in range(n)]
        if name == 'glasses_row':                                       # stemmed glasses
            n = int(arg or r.randint(3, 6)); H = min(hmax, .20)
            return .085 * n, .08, H, lambda x, y, z: [self.turned([(.032, 0), (.006, .008), (.005, H * .45), (.030, H * .62), (.034, H * .8), (.027, H)], x - .085 * (n - 1) / 2 + .085 * i, y - .04, z, 'c_ice', 7) for i in range(n)]
        if name == 'crate_wine':                                        # bottles lying in a wooden case
            return .36, .30, .20, lambda x, y, z: (self.box(x - .17, x + .17, y - .28, y, z, z + .19, 'm_pine', front='c_choc'), [self.front(x - .16 + .108 * i, x - .16 + .108 * i + .095, y + .002, z + .012 + .088 * j, z + .092 + .088 * j, 'c_' + ['wine', 'olive', 'gold'][(i + j) % 3]) for i in range(3) for j in range(2)])
        if name == 'jar':
            R, H = r.uniform(.05, .075), min(hmax, r.uniform(.15, .24)); c = arg if arg in ('beans', 'grain', 'nuts') else f'sweets_{r.randrange(6)}' if arg == 'sweets' else r.choice(['beans', 'grain', 'nuts', 'sweets_1', 'sweets_3']); cap = r.choice(['c_red', 'c_gold', 'c_steel', 'c_choc'])
            return 2 * R + .01, 2 * R, H, lambda x, y, z: (self.turned([(R * .94, 0), (R, .02), (R, H * .74), (R * .75, H * .85)], x, y - R, z, c, 9, band=(1, 2, c)), self.turned([(R * .8, H * .85), (R * .8, H)], x, y - R, z, cap, 9, cap))
        if name == 'tin':
            R, H, l = r.uniform(.045, .065), min(hmax, r.uniform(.12, .19)), r.choice([f'label_{r.randrange(16)}', f'cloth_{r.randrange(18)}'])
            return 2 * R + .01, 2 * R, H, lambda x, y, z: self.turned([(R, 0), (R, H * .86), (R * 1.03, H * .86), (R * 1.03, H)], x, y - R, z, 'c_gold', 10, 'c_gold', (0, 1, l))
        if name == 'loaf':
            a, b, c, k = r.uniform(.10, .16), r.uniform(.07, .10), min(hmax, r.uniform(.07, .11)), r.randrange(4)
            return 2 * a + .01, 2 * b, c, lambda x, y, z: self.lump(x, y - b, z, a, b, c, f'loaf_{k}')
        if name == 'baguette':                                          # upright in a basket
            w, n = .30, 9; H = min(hmax, .62)
            def draw(x, y, z):
                self.turned([(.13, 0), (.15, H * .45)], x, y - .15, z, 'm_pine', 10)
                for i in range(n): self.turned([(.022, .02), (.030, .1), (.030, H * .9), (.012, H * (.93 + .07 * r.random()))], x + .09 * math.cos(i * 2.4) * (i / n) ** .5, y - .15 + .09 * math.sin(i * 2.4) * (i / n) ** .5, z, 'baguette', 6, band=(0, 3, 'baguette'))
            return w, .30, H, draw
        if name in ('pastry', 'pie'):
            R, H = (.042, .035) if name == 'pastry' else (.12, .06); n = r.choice([3, 4, 5]) if name == 'pastry' else 1; m = r.choice([2, 3]) if name == 'pastry' else 1; c = f'pastry_{r.randrange(8)}'; W = 2 * R + .014
            def draw(x, y, z):
                self.box(x - W * n / 2, x + W * n / 2, y - W * m, y, z, z + .008, 'c_white')
                for i in range(n):
                    for j in range(m): self.turned([(R * .8, .008), (R, .008 + H)], x - W * (n - 1) / 2 + W * i, y - W * (j + .5), z, 'c_tan', 9, c)
            return W * n, W * m, H + .01, draw
        if name == 'cheese':
            R, H, c = r.uniform(.09, .14), min(hmax, r.uniform(.07, .11)), r.randrange(4); k = r.choice([1, 1, 2]) if hmax > .24 else 1
            return 2 * R + .01, 2 * R, H * k, lambda x, y, z: [self.turned([(R * .97, H * i), (R, H * i + .015), (R, H * (i + 1) - .015), (R * .97, H * (i + 1))], x, y - R, z, f'cheese_{c}', 12, f'cheese_{c}') for i in range(k)]
        if name in ('meat', 'gelato'):
            w, d, n = (.30, .22, 1) if name == 'meat' else (.17, .30, 1); c = f'{name}_{r.randrange(6 if name == "meat" else 12)}'
            def draw(x, y, z):
                self.box(x - w / 2, x + w / 2, y - d, y, z, z + .035, 'c_steel' if name == 'gelato' else 'c_white')
                self.lump(x, y - d / 2, z + .03, w * .46, d * .46, .045 if name == 'meat' else .075, c)
            return w + .012, d, .08, draw
        if name == 'shoes':
            cells = ['c_' + r.choice(['black', 'brown', 'tan', 'red', 'navy', 'white', 'choc', 'wine', 'rose', 'olive'])]; heel = r.choice([0, 0, .02, .07]) if arg != 'sport' else 0; so = 'c_white' if arg == 'sport' or r.random() < .2 else 'c_coal'; t = r.choice([1.2, 1.57, 1.9])
            return .23, .28, .13, lambda x, y, z: [self.shoe(x + o, y - .14, z, cells[0], t, heel, sole=so) for o in (-.055, .055)]
        if name == 'shoebox':
            c, k = r.choice(['c_orange', 'c_white', 'c_navy', 'c_red', 'c_tan', 'c_mint']), max(1, min(int(hmax / .125), r.randint(1, 3)))
            return .33, .20, .125 * k, lambda x, y, z: [self.box(x - .16, x + .16, y - .20, y, z + .125 * i, z + .125 * i + .12, c) or self.front(x - .05, x + .05, y + .001, z + .125 * i + .03, z + .125 * i + .09, 'label_1') for i in range(k)]
        if name == 'folded':
            k = max(1, min(int(hmax / .045), r.randint(2, 6))); cs = [r.choice([f'cloth_{r.randrange(18)}', 'c_' + r.choice(['white', 'navy', 'wine', 'sand', 'olive', 'sky', 'grey'])]) for _ in range(k)]
            return .29, .24, .045 * k, lambda x, y, z: [self.box(x - .135 + .004 * (i % 2), x + .135 - .004 * (i % 3), y - .24, y - .003 * (i % 3), z + .045 * i, z + .045 * i + .041, c) for i, c in enumerate(cs)]
        if name == 'rolls':                                             # bolts of cloth
            k = max(1, int(hmax / .11)); cs = [f'cloth_{r.randrange(18)}' for _ in range(k)]
            return .42, .16, .11 * k, lambda x, y, z: [self.box(x - .20, x + .20, y - .15, y - .004 * (i % 3), z + .11 * i, z + .11 * i + .10, c) for i, c in enumerate(cs)]
        if name == 'bag':
            c, w, h = r.choice(['c_tan', 'c_black', 'c_wine', 'c_navy', 'c_sand', 'c_red', 'c_mint', 'cloth_6']), r.uniform(.2, .32), min(hmax * .62, r.uniform(.15, .23))
            return w + .02, .12, h * 1.6, lambda x, y, z: self.bag(x, y - .07, z, c, w, h)
        if name == 'watch':                                             # a velvet stand
            c = r.choice(['c_navy', 'c_wine', 'c_black', 'c_cream', 'c_teal'])
            def draw(x, y, z):
                self.quad((x + .11, y, z), (x - .11, y, z), (x - .11, y - .09, z + .10), (x + .11, y - .09, z + .10), c); self.box(x - .11, x + .11, y - .10, y - .091, z, z + .10, c, faces='lrt')
                for i in range(4): self.quad(*[(x - .08 + .053 * i + a, y - .09 * b + .004, z + .10 * b + .004) for a, b in ((.016, .3), (-.016, .3), (-.016, .72), (.016, .72))], 'dial' if r.random() < .5 else 'c_gold')
            return .23, .10, .10, draw
        if name == 'neck':                                              # bust with a necklace
            c = r.choice(['c_navy', 'c_black', 'c_cream', 'c_wine'])
            return .20, .12, .26, lambda x, y, z: (self.turned([(.05, 0), (.085, .02), (.09, .12), (.045, .19), (.036, .25)], x, y - .06, z, c, 10, c, squash=.6), self.rod([(x + .062 * math.cos(t), y + .003 - .012 * abs(math.cos(t)), z + .165 + .075 * math.sin(t)) for t in np.linspace(math.pi * 1.05, math.pi * 1.95, 9)], .0045, 'gold'))
        if name == 'glasses':
            c, l = 'c_' + r.choice(['black', 'choc', 'red', 'gold', 'navy', 'teal']), 'c_' + r.choice(['ice', 'dark', 'coal', 'brown'])
            return .17, .06, .06, lambda x, y, z: [self.box(x + s * .035 - .03, x + s * .035 + .03, y - .012, y, z + .012, z + .055, c, front=l) or self.box(x + s * .066 - .002, x + s * .066 + .002, y - .06, y, z + .045, z + .05, c) for s in (-1, 1)] and self.box(x - .008, x + .008, y - .01, y, z + .04, z + .048, c)
        if name in ('phone', 'screen'):
            w, h = (.075, .15) if name == 'phone' else (r.choice([.34, .5]), r.choice([.22, .30])); h = min(h, hmax); c = f'screen_{r.randrange(6)}'
            return w + .03, .05, h, lambda x, y, z: (self.quad((x + w / 2, y, z), (x - w / 2, y, z), (x - w / 2, y - .03, z + h * .98), (x + w / 2, y - .03, z + h * .98), c), self.box(x - w / 2 - .003, x + w / 2 + .003, y - .045, y - .032, z, z + h, 'c_coal'))
        if name == 'plush':
            c, d = 'c_' + r.choice(['tan', 'brown', 'pink', 'white', 'sky', 'yellow', 'grey']), 'c_cream'; q = r.uniform(.8, 1.3) * min(1, hmax / .34)
            def draw(x, y, z):
                b = lambda X, Y, Z, R, col: self.turned([(R * .3, 0), (R * .85, R * .4), (R, R), (R * .8, R * 1.6), (0, R * 2)], x + X * q, y - .10 * q + Y * q, z + Z * q, col, 8)
                b(0, 0, 0, .085, c); b(0, .02, .13, .065, c); [b(s * .055, .02, .23, .026, c) for s in (-1, 1)]; [b(s * .07, .05, 0, .035, c) for s in (-1, 1)]; [b(s * .09, .03, .08, .028, c) for s in (-1, 1)]; b(0, .065, .15, .028, d)
            return .24 * q, .2 * q, .29 * q, draw
        if name == 'blocks':
            n = r.randint(2, 4); cs = ['c_' + r.choice(['red', 'yellow', 'blue', 'green', 'orange', 'rose']) for _ in range(n)]
            return .09, .08, .075 * n, lambda x, y, z: [self.box(x - .036, x + .036, y - .072, y, z + .075 * i, z + .075 * i + .072, c) for i, c in enumerate(cs) if .075 * (i + 1) <= hmax]
        if name == 'paint':
            c, R, H = 'c_' + r.choice(['red', 'blue', 'green', 'yellow', 'teal', 'white', 'orange', 'lilac']), .075, min(hmax, .17)
            return 2 * R + .01, 2 * R, H, lambda x, y, z: self.turned([(R, 0), (R, H * .2), (R, H * .8), (R, H)], x, y - R, z, 'c_steel', 10, c, (1, 2, c))
        if name == 'thread':
            c = ['c_' + r.choice(list(A.COLOURS)[:20]) for _ in range(5)]
            return .20, .04, min(hmax, .06), lambda x, y, z: [self.turned([(.017, 0), (.017, .055)], x - .08 + .04 * i, y - .02, z, q, 6, q) for i, q in enumerate(c)]
        if name == 'cups':
            n = r.randint(1, 3)
            return .11, .13, .07 * n, lambda x, y, z: [self.turned([(.025, 0), (.040, .06)], x, y - .05, z + .066 * i, 'c_white', 8, 'c_cream') for i in range(n) if .07 * (i + 1) <= hmax]
        if name == 'globe':
            return .26, .24, .34, lambda x, y, z: (self.turned([(.08, 0), (.08, .015), (.015, .02), (.015, .07)], x, y - .12, z, 'c_choc', 8), self.turned([(.12 * math.sin(t), .19 - .12 * math.cos(t)) for t in np.linspace(.2, 3, 7)], x, y - .12, z, 'c_blue', 10, band=(2, 4, 'cloth_4')))
        if name == 'plant':
            c, p, q = f'green_{r.randrange(6)}', 'c_' + r.choice(['copper', 'white', 'grey', 'mint', 'mustard']), min(1, hmax / .4)
            return .22 * q, .2 * q, .38 * q, lambda x, y, z: (self.turned([(.06 * q, 0), (.085 * q, .12 * q)], x, y - .1 * q, z, p, 9, 'c_choc'), self.flowers(x, y - .1 * q, z + .10 * q, .26 * q, .28 * q, c, x, 3))
        if name == 'bouquet':
            c, p, q = r.choice([k for k in A.STICKERS if k.split('_')[0] in ('rose', 'sunflower', 'tulip', 'daisy', 'lily', 'lavender')]) if not arg else f'{arg}_{r.randrange(A.count(arg))}', 'c_' + r.choice(['steel', 'ice', 'white', 'tan', 'black']), min(1, hmax / .52)
            return .27 * q, .25 * q, .5 * q, lambda x, y, z: (self.turned([(.07 * q, 0), (.095 * q, .20 * q)], x, y - .125 * q, z, p, 9, 'c_leaf'), self.flowers(x, y - .125 * q, z + .14 * q, .34 * q, .36 * q, c, x * 7, 3))
        if name == 'fruit':
            return self.crate(r.choice(['apple', 'lemon', 'lime', 'pear', 'kiwi', 'avocado', 'pomegranate', 'onion', 'sweet_potato', 'lychee', 'orange', 'tomato']) if not arg else arg)
        if name == 'good':
            g, _, k = arg.partition('*'); k = float(k or 1); a, b, c = size(g); k *= min(1, hmax / (c * k)); w, d = a * k, b * k; t = 0
            if d > .30 and d > w: w, d, t = d, w, math.pi / 2
            return w + .015, d, c * k, lambda x, y, z: self.good(g, x, y - d / 2, z, t + math.pi, k)
        raise KeyError(kind)

    def crate(self, what):
        """a flat box of fruit, seen from above at an angle"""
        colour = {'orange': ('apple', 'c_orange'), 'tomato': ('apple', 'c_red')}.get(what); w, d = .40, .30; r = self.rnd; g = colour[0] if colour else what; a, b, c = size(g); q = max(a, b) * .96

        def draw(x, y, z):
            for x0, x1, y0, y1 in ((-w / 2, w / 2, -.012, 0), (-w / 2, w / 2, -d, -d + .012), (-w / 2, -w / 2 + .012, -d, 0), (w / 2 - .012, w / 2, -d, 0)): self.box(x + x0, x + x1, y + y0, y + y1, z, z + .10, 'm_pine', faces='flrtk')
            self.quad((x + w / 2, y, z + .05), (x - w / 2, y, z + .05), (x - w / 2, y - d, z + .05), (x + w / 2, y - d, z + .05), 'c_choc')
            nx, ny = max(1, int((w - .03) / q)), max(1, int((d - .03) / q)); sx, sy = (w - .03) / nx, (d - .03) / ny
            for i in range(nx):
                for j in range(ny):
                    X, Y, Z = x - w / 2 + .015 + sx * (i + .5), y - .015 - sy * (j + .5), z + .055 + r.uniform(0, .015)
                    if colour: self.turned([(q * .22, 0), (q * .5, q * .35), (q * .46, q * .7), (q * .16, q * .92)], X, Y, Z, colour[1], 7, colour[1])
                    else: self.good(g, X, Y, Z, r.uniform(0, 6.28), 1, far=True)
        return w + .01, d, .16, draw

    def fill(self, x0, x1, y, z, hmax, dmax, kinds, gap=.02, dense=1.0):
        """things of these kinds side by side between x0 and x1, their fronts at y"""
        x = x0 + .01; miss = 0; row = []
        while miss < 6 and x < x1:
            k = self.rnd.choice(kinds); state = self.rnd.getstate(); w, d, h, draw = self.item(k, hmax)
            if x + w > x1 or d > dmax + .001 or h > hmax + .002:
                miss += 1; continue
            row.append((x, w, d, h, draw)); x += w + gap * self.rnd.uniform(.4, 1.6) + (self.rnd.uniform(.05, .3) if self.rnd.random() > dense else 0)
        free = max(0, x1 - (row[-1][0] + row[-1][1])) / (len(row) + 1) if row else 0      # what is left goes between them
        for i, (x, w, d, h, draw) in enumerate(row):
            c = x + w / 2 + free * (i + 1); self.keep(c - w / 2, c + w / 2, y - d, y, z, z + h); draw(c, y, z)
        return bool(row)

    def keep(self, *b):
        self.boxes.append(b)

    # ------------------------------------------------------------ furniture
    def shelves(self, x0, x1, y0, y1, zs, top, kinds, mat='m_oak', back=None, dense=1.0, foot=True):
        """boards at the heights zs between two sides, filled; y1 is the front. kinds: one list for all or one per board"""
        t = .022
        for x in (x0, x1 - t): self.box(x, x + t, y0, y1, 0 if foot else zs[0] - .03, top, mat, faces='flrt')
        if back: self.front(x0, x1, y0 + .004, 0 if foot else zs[0] - .03, top, back)
        n = max(1, round((x1 - x0) / 1.3))
        for i in range(1, n): self.box(x0 + (x1 - x0) * i / n - t / 2, x0 + (x1 - x0) * i / n + t / 2, y0, y1 - .01, 0 if foot else zs[0] - .03, top - .001, mat, faces='flr')
        for j, z in enumerate(zs):
            up = (zs[j + 1] if j + 1 < len(zs) else top + .22) - z - .035; k = kinds[j % len(kinds)] if isinstance(kinds[0], (list, tuple)) else kinds
            for i in range(n):
                a, b = x0 + (x1 - x0) * i / n + t, x0 + (x1 - x0) * (i + 1) / n - t; self.box(a, b, y0, y1 - .004, z - t, z, mat, faces='ftb'); self.fill(a, b, y1 - .02, z, up, y1 - y0 - .03, k, dense=dense)

    def counter(self, x0, x1, y0, y1, h=1.0, front='m_oak', top='m_marble', case=None, things=None):
        """case: what lies behind the glass of a display counter; things: what stands on top"""
        foot = .12
        self.box(x0 + .03, x1 - .03, y0, y1 - .05, 0, foot, 'c_coal')
        if case:
            z = .42; self.box(x0, x1, y0, y1, foot, z, front, top='c_white'); self.box(x0, x1, y0, y0 + .30, z, h, 'c_white', faces='lrf')
            for q in ((z,), (z + (h - z) * .52,)): self.fill(x0 + .04, x1 - .04, y1 - .05, q[0] + .012, (h - z) * .44, y1 - y0 - .38, case); self.box(x0 + .02, x1 - .02, y0 + .30, y1 - .03, q[0], q[0] + .010, 'c_white', faces='ft')
            for x in (x0, x1 - .02): self.box(x, x + .02, y1 - .02, y1, z, h, 'c_steel')
            self.mk.add([(x1, y1, z), (x0, y1, z), (x0, y1, h), (x1, y1, h)], [(0, 1, 2, 3)], self.M['shop_pane'], closed=False)
        else:
            self.tiled(x0, x1, y1, y1, foot, h, front, 'back', .8); self.box(x0, x1, y0, y1, foot, h, front, faces='lr')
        self.box(x0 - .02, x1 + .02, y0 - .02, y1 + .03, h, h + .04, top, faces='flrtb')
        if things: self.fill(x0 + .05, x1 - .05, y1 - .08, h + .04, .6, y1 - y0 - .1, things, gap=.12, dense=.5)

    def steps(self, x0, x1, y1, kinds, zs=(.45, .72, .98), run=.20, mat='c_white'):
        """a stepped stand behind the window, the lowest step at the front (y1)"""
        for i, z in enumerate(zs):
            a, b = y1 - run * (i + 1), y1 - run * i; self.box(x0, x1, a if i < len(zs) - 1 else a, b, 0 if i == 0 else zs[i - 1], z, mat); self.fill(x0 + .02, x1 - .02, b - .012, z, (zs[i + 1] - z + .30) if i + 1 < len(zs) else .75, run - .015, kinds[i % len(kinds)] if isinstance(kinds[0], (list, tuple)) else kinds)

    def rail(self, x0, x1, y, z, seed=0):
        """clothes on hangers"""
        self.rod([(x0, y, z), (x1, y, z)], .012, 'steel'); r = self.rnd
        for x in (x0, x1): self.rod([(x, y, 0), (x, y, z)], .012, 'steel')
        x = x0 + .06
        while x < x1 - .05:
            c = r.choice([f'cloth_{r.randrange(18)}'] * 2 + ['c_' + r.choice(['white', 'navy', 'black', 'wine', 'sand', 'olive', 'rose', 'teal'])]); l, t = r.uniform(.62, 1.05), r.uniform(.022, .04); z1 = z - .05
            self.quad((x + t, y - .20, z1 - l), (x + t, y + .20, z1 - l), (x + t, y + .18, z1 - .09), (x + t, y - .18, z1 - .09), c); self.quad((x + t, y - .18, z1 - .09), (x + t, y + .18, z1 - .09), (x + t, y + .03, z1), (x + t, y - .03, z1), c)
            self.quad((x, y + .20, z1 - l), (x, y - .20, z1 - l), (x, y - .18, z1 - .09), (x, y + .18, z1 - .09), c); self.quad((x + t, y + .20, z1 - l), (x, y + .20, z1 - l), (x, y + .18, z1 - .09), (x + t, y + .18, z1 - .09), c); self.quad((x + t, y + .18, z1 - .09), (x, y + .18, z1 - .09), (x, y + .03, z1), (x + t, y + .03, z1), c)
            self.rod([(x + t / 2, y, z1), (x + t / 2, y, z + .012)], .003, 'steel', 3); x += t + r.uniform(.02, .07)

    def picture(self, x, y, z, w, h, cell, frame='c_choc'):
        self.box(x - w / 2 - .025, x + w / 2 + .025, y, y + .02, z - .025, z + h + .025, frame); self.front(x - w / 2, x + w / 2, y + .023, z, z + h, cell)

    def hang(self, x, y, z, cell, l=.45, r=.05, squash=.5):
        """a sausage or a ham on a string, z = the rail"""
        self.rod([(x, y, z), (x, y, z - .08)], .004, 'cream', 3)
        p = [(r * .25, -.08 - l), (r * .8, -.08 - l * .86), (r, -.08 - l * .55), (r * .7, -.08 - l * .2), (r * .2, -.08)] if r < .08 else [(r * .5, -.08 - l), (r, -.08 - l * .82), (r * .9, -.08 - l * .55), (r * .34, -.08 - l * .22), (r * .22, -.08)]
        self.turned(p, x, y, z, cell, 8, band=(0, 4, cell), squash=squash)
