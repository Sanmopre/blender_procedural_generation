"""Parked aircraft: an airliner, a turboprop, a business jet and a light aircraft. Origin on the ground under the nose wheel, which
is where the stop bar of a stand is; the nose towards +Y. No type of any maker is copied exactly, and the airlines are invented
(scripts/airport_textures.py paints the skins). Four levels of detail: mk.lod 0 to 3."""
import math
from vehicle_kits import loft

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def curve(pts):
    """smooth through the points, without overshoot"""
    from vehicle_kits import Shell
    return Shell.curve(pts)


class Tube:
    """a fuselage: top line, bottom line and half width along it; s metres from the nose, a degrees around it from the keel over
    the right side"""
    def __init__(self, L, nose, top, bottom, width):
        self.L, self.nose, self.top, self.bot, self.w = L, nose, curve(top), curve(bottom), curve(width)

    def at(self, s, a, o=0.0):
        t, b, w = self.top(s), self.bot(s), self.w(s); h = (t - b) / 2; q = math.radians(a)
        return ((w + o) * math.sin(q), self.nose - s, (t + b) / 2 - (h + o) * math.cos(q))

    def skin(self, mk, mat, stations, n):
        vs, uv, fs = [], [], []
        for s in stations:
            for k in range(n + 1): a = 360 * k / n; vs.append(self.at(s, a)); uv.append((s / self.L, 1 - k / n))
        r = n + 1
        fs = [(i * r + k, i * r + k + 1, (i + 1) * r + k + 1, (i + 1) * r + k) for i in range(len(stations) - 1) for k in range(n)]
        mk.add(vs, [f[::-1] for f in fs] if not self.out(vs, fs) else fs, mat, uvs=uv, smooth=True, closed=False)

    @staticmethod
    def out(vs, fs):
        """whether the faces look away from the axis"""
        a, b, c = (vs[fs[len(fs) // 2][i]] for i in range(3)); n = [(b[(i + 1) % 3] - a[(i + 1) % 3]) * (c[(i + 2) % 3] - a[(i + 2) % 3]) - (b[(i + 2) % 3] - a[(i + 2) % 3]) * (c[(i + 1) % 3] - a[(i + 1) % 3]) for i in range(3)]
        m = [sum(v[i] for v in vs) / len(vs) for i in range(3)]
        return n[0] * (a[0] - m[0]) + n[2] * (a[2] - m[2]) > 0

    def patch(self, mk, corners, mat, o=.012, n=3):
        """a pane that follows the skin; corners (s, a) in order"""
        g = [[None] * (n + 1) for _ in range(n + 1)]
        for i in range(n + 1):
            for j in range(n + 1):
                u, v = i / n, j / n; p = [(1 - u) * (1 - v) * c0 + u * (1 - v) * c1 + u * v * c2 + (1 - u) * v * c3 for c0, c1, c2, c3 in zip(*corners)]
                g[i][j] = self.at(p[0], p[1], o)
        vs = [p for r in g for p in r]; k = n + 1; fs = [(i * k + j, (i + 1) * k + j, (i + 1) * k + j + 1, i * k + j + 1) for i in range(n) for j in range(n)]
        a, b, c = (vs[i] for i in fs[0][:3]); nx = (b[1] - a[1]) * (c[2] - a[2]) - (b[2] - a[2]) * (c[1] - a[1]); nz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]); zc = (self.top(corners[0][0]) + self.bot(corners[0][0])) / 2
        mk.add(vs, fs if nx * a[0] + nz * (a[2] - zc) > 0 else [f[::-1] for f in fs], mat, smooth=True, closed=False)


def section(n, t=.12, camber=.02):
    """outline of a wing section, from the trailing edge over the top to the nose and back below: [(x from the nose, height)] of a chord 1"""
    q = lambda x: 5 * t * (.2969 * math.sqrt(x) - .126 * x - .3516 * x * x + .2843 * x ** 3 - .1036 * x ** 4); m = lambda x: 4 * camber * x * (1 - x)
    xs = [(1 + math.cos(math.pi * i / n)) / 2 for i in range(n + 1)]
    return [(x, m(x) + q(x)) for x in xs] + [(x, m(x) - q(x)) for x in xs[-2:0:-1]]


def blade(mk, M, stations, mats, n, side=1, upright=False, thin=.12, uv=None):
    """a wing or a fin. stations: [(span, s of the leading edge, chord, height, twist)], in the frame of the aircraft (y = -s); mats: skin, bare
    metal of the leading edge or None"""
    prof = section(n, thin); secs = []
    for p, y, c, z, tw in stations:
        ring = []
        for x, h in prof:
            hh = h * c - (x - .3) * c * math.sin(math.radians(tw))
            ring.append((hh, y - x * c, p + z) if upright else (side * p, y - x * c, z + hh))
        secs.append(ring)
    k = len(prof); lead = {i for i in range(k) if (prof[i][0] + prof[(i + 1) % k][0]) / 2 < .035}
    loft(mk, secs, (lambda i, a: mats[1] if a in lead else mats[0]) if mats[1] and mk.lod < 2 else mats[0])
    if uv:                                                              # one picture over the whole fin
        y0, y1, z0, z1 = uv; P = len(mk.f)
        for f in range(P):
            if mk.m[f] is mats[0] and mk.uv[f] is None: mk.uv[f] = [((y1 - mk.v[i][1]) / (y1 - y0), (mk.v[i][2] - z0) / (z1 - z0)) for i in mk.f[f]]


def tyres(mk, M, x, y, r, w, gap, n=2):
    """a pair of wheels on one axle across the aircraft"""
    for i in range(n):
        c = x + (i - (n - 1) / 2) * gap; seg = (24, 14, 8, 6)[mk.lod]
        ring = lambda q, o: [(c + o, y + q * math.cos(k * math.tau / seg), r + q * math.sin(k * math.tau / seg)) for k in range(seg)]
        loft(mk, [ring(r * .55, -w * .42), ring(r * .90, -w / 2), ring(r, -w * .30), ring(r, w * .30), ring(r * .90, w / 2), ring(r * .55, w * .42)], M['rubber'])
        if mk.lod < 2: loft(mk, [ring(r * .54, -w * .46), ring(r * .54, w * .46)], M['alu_light'], smooth=False)
        if mk.lod == 0: loft(mk, [ring(r * .20, -w * .52), ring(r * .20, w * .52)], M['steel'], smooth=False)
    mk.tube([(x - gap / 2, y, r), (x + gap / 2, y, r)], r * .13, M['steel'], 8)


def nacelle(mk, M, x, y, z, R, L, skin, lip):
    """a fan engine; y: its intake"""
    seg = (40, 22, 12, 8)[mk.lod]; ring = lambda q, d, dz=0: [(x + q * math.cos(k * math.tau / seg), y - d, z + dz + q * math.sin(k * math.tau / seg) * (.965 if math.sin(k * math.tau / seg) < 0 else 1)) for k in range(seg)]
    loft(mk, [ring(R * .80, .30), ring(R * .82, .10), ring(R * .87, .01), ring(R * .93, .0), ring(R * .975, .06), ring(R * 1.0, .22)], lip, caps=False)
    loft(mk, [ring(R * 1.0, .22), ring(R * 1.06, .7), ring(R * 1.08, L * .35), ring(R * 1.02, L * .60), ring(R * .86, L * .80), ring(R * .84, L * .80), ring(R * .80, L * .70)], skin, caps=False)
    loft(mk, [ring(R * .80, .30), ring(R * .80, .75)], M['plastic_dark'], caps=False)
    d = ring(R * .80, .78); mk.add(d, [tuple(range(seg)), tuple(reversed(range(seg)))], M['cont_hole'], closed=False)
    d = ring(R * .82, L * .68); mk.add(d, [tuple(range(seg)), tuple(reversed(range(seg)))], M['cont_hole'], closed=False)
    loft(mk, [ring(R * .60, L * .66), ring(R * .56, L * .86), ring(R * .40, L * 1.0), ring(R * .36, L * .98)], M['engine_metal'], caps=False)
    loft(mk, [ring(R * .33, L * .9), ring(R * .24, L * 1.04), ring(R * .03, L * 1.20)], M['engine_metal'])
    loft(mk, [ring(R * .26, .74), ring(R * .20, .56), ring(R * .10, .42), ring(R * .01, .36)], M['plastic_dark'])
    if mk.lod < 2:
        nb = 24 if mk.lod == 0 else 12
        for k in range(nb):                                              # twisted fan blades
            a = k * math.tau / nb; e = math.tau / nb * .62; P = [(R * .24, 0, .62), (R * .24, e * .5, .70), (R * .78, e, .74), (R * .78, .12 * e, .60)]
            v = [(x + r * math.cos(a + q), y - dd, z + r * math.sin(a + q)) for r, q, dd in P]; mk.add(v, [(0, 1, 2, 3), (3, 2, 1, 0)], M['engine_metal'], closed=False)
        if mk.lod == 0:                                                  # white spiral on the spinner
            mk.tube([(x + R * (.05 + .018 * i) * math.cos(i * .55), y - .40 - .030 * i, z + R * (.05 + .018 * i) * math.sin(i * .55)) for i in range(9)], .018, M['aero_white'], 4)


def lamp(mk, m, x, y, z, r=.06):
    if mk.lod < 2: mk.lathe([(r * .3, -r), (r, -r * .4), (r, r * .4), (r * .3, r)], x, y, m, 8, z=z)


@kit
def airliner(mk, M, c=0):
    """twin jet for 180 passengers: 37.6 m long, 35.8 m wide"""
    N, nw, R, zc = 37.57, 5.07, 1.975, 3.72
    F = Tube(N, nw, [(0, zc - .52), (.10, zc - .28), (.45, zc + .02), (1.0, zc + .32), (1.55, zc + .58), (2.35, zc + 1.20), (3.1, zc + 1.62), (4.2, zc + 1.90), (5.8, zc + 2.07), (28, zc + 2.07), (33, zc + 2.0), (36.6, zc + 1.62), (N, zc + 1.36)],
             [(0, zc - .52), (.10, zc - .78), (.45, zc - 1.10), (1.0, zc - 1.38), (2.0, zc - 1.72), (3.5, zc - 1.97), (5.5, zc - 2.07), (24.5, zc - 2.07), (27.5, zc - 1.82), (31.5, zc - .78), (35, zc + .32), (36.8, zc + .84), (N, zc + 1.04)],
             [(0, .0), (.10, .30), (.45, .68), (1.0, 1.04), (2.0, 1.46), (3.5, 1.80), (5.5, R), (25.5, R), (29, 1.72), (33, .98), (36.6, .38), (N, .17)])
    skin, W, fin = M['skin_jet'][c], M['aero_white'], M['fin'][c]; body = [W, M['aero_orange'], M['aero_wine'], M['aero_navy']][c]
    ns = (54, 26, 13, 9)[mk.lod]; st = [N * i / ns for i in range(ns + 1)]
    F.skin(mk, skin, sorted(set([0, .03, .10, .22, .45, .8, 1.25, 1.8, 2.5, 3.3, 4.4] + st if mk.lod < 2 else [0, .1, .45, 1.2, 2.3, 4] + st)), (56, 28, 14, 10)[mk.lod])
    for s in (-1, 1):                                                    # cockpit: six panes; the frames between them stay white
        q = lambda a: a if s > 0 else 360 - a
        for P in ([(1.62, 176), (1.70, 140), (2.42, 144), (2.48, 176)], [(1.72, 136), (2.16, 109), (2.82, 118), (2.46, 140)], [(2.24, 106), (2.88, 103), (3.10, 119), (2.92, 116)]): F.patch(mk, [(a, q(b)) for a, b in P], M['car_glass'])
        if mk.lod < 2: F.patch(mk, [(1.52, q(178)), (1.62, q(106)), (1.70, q(108)), (1.60, q(178))], M['plastic_dark'], .008, 5)
    # belly between the wings
    secs = [[(w * math.sin(k * math.tau / 20), nw - s, zc - .55 - h * math.cos(k * math.tau / 20)) for k in range(20)] for s, w, h in ((11.2, .9, 1.42), (12.4, 1.75, 1.66), (14.0, 2.10, 1.80), (18.5, 2.12, 1.82), (20.5, 1.75, 1.66), (22.2, .85, 1.45))]
    loft(mk, secs, M['aero_grey'])
    G, B, nf = M['aero_grey'], M['alu_light'], (14, 9, 5, 4)[mk.lod]
    LE = lambda p: 11.4 + p * .53 if p < 17 else 20.41 + (p - 17) * .9    # leading edge, dihedral, chord
    H = lambda p: zc - 1.22 + (p - 1.5) * math.tan(math.radians(5.1)) + .00065 * max(p - 4, 0) ** 2; C = lambda p: 7.05 - (p - 1.5) * .60 if p < 6.4 else 4.11 - (p - 6.4) * .236
    for s in (-1, 1):
        ps = [1.2, 3.0, 4.8, 6.4, 8.5, 10.6, 12.7, 14.8, 16.6] if mk.lod < 2 else [1.2, 6.4, 16.6]
        blade(mk, M, [(p, nw - LE(p), C(p), H(p), 3.5 - p * .28) for p in ps], (G, B), nf, s)
        tip = [(16.6, 0, 1.0), (17.05, .10, .95), (17.42, .45, .86), (17.66, 1.05, .74), (17.85, 1.85, .58), (17.98, 2.45, .36)]   # swept-up tips
        blade(mk, M, [(p, nw - LE(16.6) - (p - 16.6) * .9 - dz * .55, C(16.6) * q, H(16.6) + dz, -1.1) for p, dz, q in tip], (body, None), nf, s, thin=.10)
        nacelle(mk, M, s * 5.75, nw - 10.75, 1.98, 1.02, 4.5, body if c in (1, 3) else W, B)
        loft(mk, [[(s * 5.75 + a, nw - y, z) for a, z in ((-w, z0), (w, z0), (w * .8, z1), (-w * .8, z1))] for y, w, z0, z1 in ((11.5, .12, 2.9, 3.06), (13.0, .20, 2.8, 3.25), (15.2, .20, 2.5, 3.1), (17.4, .06, 2.55, 2.9))], W)
        if mk.lod < 3:
            for p, l in ((4.0, 3.6), (8.3, 3.2), (11.7, 2.7)):           # covers of the flap tracks
                y0 = nw - LE(p) - C(p) * .60; z = H(p) - .22; loft(mk, [[(s * p + w * math.cos(k * math.tau / 8), y0 - d * l, z - .08 * d + h * math.sin(k * math.tau / 8)) for k in range(8)] for d, w, h in ((0, .02, .02), (.25, .16, .20), (.6, .17, .24), (1, .015, .02))], G)
        if mk.lod == 0:                                                  # joints of slats, flaps and spoilers on top of the wing
            up = lambda p, f: (s * p, nw - LE(p) - C(p) * f, H(p) + C(p) * (.062 * math.sin(math.pi * min(1, f ** .55)) + .016 * (1 - f)) + .004 - (f - .3) * C(p) * math.sin(math.radians(3.5 - p * .28)))
            for a, b, f0, f1 in ((2.6, 16.2, .13, .13), (2.6, 12.4, .70, .72), (12.9, 16.2, .74, .74)):
                pts = [up(a + (b - a) * i / 14, f0 + (f1 - f0) * i / 14) for i in range(15)]; mk.tube(pts, .012, M['plastic_dark'], 4)
            for p in (6.4, 12.65, 16.2): mk.tube([up(p, .70 + .06 * i) for i in range(5)], .010, M['plastic_dark'], 4)
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 17.0, nw - LE(16.8) + .02, H(16.6) + .06)
        blade(mk, M, [(p, nw - 32.0 - (p - .3) * .62, 3.35 - (p - .3) * .335, zc + .80 + (p - .3) * .105, -1) for p in ((.3, 2.2, 4.2, 6.2) if mk.lod < 2 else (.3, 6.2))], (G, B), nf, s, thin=.10)
        tyres(mk, M, s * 3.8, nw - 17.71, .585, .42, .93)               # main gear
        mk.tube([(s * 3.8, nw - 17.71, .585), (s * 3.8, nw - 17.62, 2.75)], .13, M['alu_light'], 10); mk.tube([(s * 3.8, nw - 17.68, 1.6), (s * 2.2, nw - 17.6, 2.55)], .07, M['alu_light'], 6)
        if mk.lod < 2: mk.box(s * 4.12, s * 4.17, nw - 18.3, nw - 17.05, 1.05, 2.60, W, .01); mk.tube([(s * 3.8, nw - 17.85, .9), (s * 3.8, nw - 17.98, 1.25), (s * 3.8, nw - 17.84, 1.6)], .045, M['alu_light'], 6)
    y0 = nw - 29.0; zf = zc + 1.80
    blade(mk, M, [(p, y0 - q, c_, zf, 0) for p, q, c_ in (((-.2, 0, 6.3), (.7, 1.45, 5.35), (2.2, 2.75, 4.7), (4.2, 4.42, 3.45), (6.1, 6.0, 2.25)) if mk.lod < 2 else ((-.2, .2, 6.2), (6.1, 6.0, 2.25)))], (fin, B), nf, upright=True, thin=.10, uv=(y0 - 8.3, y0, zf, zf + 6.1))
    tyres(mk, M, 0, 0, .38, .22, .50)                                   # nose gear
    mk.tube([(0, 0, .38), (0, .10, 1.95)], .085, M['alu_light'], 10); mk.tube([(0, .02, .95), (0, -.95, 1.80)], .05, M['alu_light'], 6)
    if mk.lod < 2:
        for s in (-1, 1): mk.box(s * .42, s * .46, -.75, .80, 1.05, 1.72, W, .01); mk.lathe([(.10, 0), (.10, .05)], s * .17, .16, M['lamp_white'], 12, z=1.30, axis='y')
        for y, z, r in ((9.5, zc + 2.06, .34), (13.5, zc + 2.06, .30), (12.5, zc - 2.42, .30)):          # blade antennas
            q = 1 if z > zc else -1; mk.prism([(nw - y, z), (nw - y - .42, z), (nw - y - .38, z + q * r), (nw - y - .20, z + q * r)], -.015, .015, W, 'yz')
        for a in (62, 298): x, y, z = F.at(2.6, a); mk.tube([(x, y, z), (x * 1.06, y + .02, z - .03), (x * 1.06, y + .24, z - .03)], .016, M['steel'], 5)
        lamp(mk, M['nav_red'], 0, nw - 16.2, zc + 2.12, .09); lamp(mk, M['nav_red'], 0, nw - 16.2, zc - 2.42, .09); lamp(mk, M['aero_white'], 0, nw - N - .02, zc + 1.2, .05)


@kit
def turboprop(mk, M, c=0):
    """high-wing propeller aircraft for 70 passengers: 27.2 m long, 27 m wide"""
    N, nw, R, zc = 27.17, 1.72, 1.435, 2.28
    F = Tube(N, nw, [(0, zc - .42), (.10, zc - .20), (.5, zc + .08), (1.2, zc + .40), (1.7, zc + .72), (2.4, zc + 1.18), (3.4, zc + 1.38), (4.4, zc + R), (19, zc + R), (24, zc + 1.36), (N, zc + .95)],
             [(0, zc - .42), (.10, zc - .64), (.5, zc - .92), (1.2, zc - 1.14), (2.5, zc - 1.36), (4, zc - R), (16.5, zc - R), (19, zc - 1.18), (24, zc + .18), (N, zc + .70)], [(0, 0), (.10, .26), (.5, .56), (1.2, .88), (2.5, 1.24), (4.2, R), (17, R), (21, 1.12), (25, .46), (N, .12)])
    skin, W, G, B = M['skin_prop'][c % 2], M['aero_white'], M['aero_grey'], M['alu_light']; body = [M['aero_navy'], M['aero_orange']][c % 2]; ns = (42, 22, 12, 8)[mk.lod]; nf = (12, 8, 5, 4)[mk.lod]
    F.skin(mk, skin, sorted(set([0, .03, .10, .25, .5, .9, 1.4, 2.0, 2.8, 3.8] + [N * i / ns for i in range(ns + 1)])), (44, 24, 12, 8)[mk.lod])
    for s in (-1, 1):
        q = lambda a: a if s > 0 else 360 - a
        for P in ([(1.36, 176), (1.42, 142), (2.02, 145), (2.05, 176)], [(1.46, 138), (1.86, 110), (2.50, 116), (2.08, 141)]): F.patch(mk, [(a, q(b)) for a, b in P], M['car_glass'])
        zw = zc + R + .30; C = lambda p: 2.57 if p < 4.8 else 2.57 - (p - 4.8) * .113; y = lambda p: nw - 11.0 - max(p - 4.8, 0) * .055
        blade(mk, M, [(p, y(p), C(p), zw + max(p - 4.8, 0) * .043, 1.5) for p in ((0, 2.4, 4.8, 9, 13.5) if mk.lod < 2 else (0, 4.8, 13.5))], (G, M['rubber']), nf, s, thin=.17)
        x = s * 4.05; n = (24, 14, 8, 6)[mk.lod]; ring = lambda d, w, h, dz: [(x + w * math.cos(k * math.tau / n), nw - 9.0 - d, zw - .32 + dz + h * math.sin(k * math.tau / n)) for k in range(n)]
        loft(mk, [ring(0, .30, .34, 0), ring(.25, .42, .50, -.02), ring(1.2, .50, .64, -.08), ring(3.0, .50, .62, -.06), ring(4.8, .36, .40, .06), ring(6.0, .05, .08, .16)], body)
        loft(mk, [ring(0, .30, .33, 0), ring(-.25, .24, .26, 0), ring(-.52, .10, .10, 0), ring(-.62, .01, .01, 0)], M['plastic_dark']); mk.box(x - .22, x + .22, nw - 9.16, nw - 9.0, zw - 1.0, zw - .72, M['cont_hole'], .03)
        for k in range(6):                                               # curved propeller blades
            a = k * math.tau / 6 + .2; pts = []
            for r, w, tw, sw in ((.25, .10, .9, 0), (.7, .17, .8, .02), (1.2, .20, .62, .0), (1.65, .16, .50, -.08), (1.95, .05, .42, -.20)):
                for u in (-1, 1): t = u * w; e = sw + t * math.cos(tw); pts.append((x + r * math.cos(a) - e * math.sin(a), nw - 8.80 + t * math.sin(tw) * .6, zw - .32 + r * math.sin(a) + e * math.cos(a)))
            fs = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(4)]; mk.add(pts, fs + [f[::-1] for f in fs], M['plastic_dark'], closed=False)
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 13.52, y(13.4) - .1, zw + .38)
        loft(mk, [[(s * (1.0 + w * math.sin(k * math.tau / 12)), nw - d, 1.32 + h * math.cos(k * math.tau / 12)) for k in range(12)] for d, w, h in ((10.6, .15, .10), (11.6, .85, .52), (13.6, .88, .54), (15.4, .10, .10))], W)
        tyres(mk, M, s * 2.05, nw - 12.42, .43, .30, .52); mk.tube([(s * 2.05, nw - 12.42, .43), (s * 1.7, nw - 12.42, 1.15)], .10, B, 8)
        zt = zc + 1.15 + 4.55; blade(mk, M, [(p, nw - 25.0 - p * .10, 1.75 - p * .17, zt, 0) for p in (.0, 3.65)], (G, M['rubber']), nf, s, thin=.11)
    mk.box(-.75, .75, nw - 14.3, nw - 10.6, zc + R - .15, zc + R + .32, W, .16)
    y0 = nw - 20.6; blade(mk, M, [(p, y0 - q, c_, zc + 1.15, 0) for p, q, c_ in ((.0, 0, 5.4), (.9, 2.3, 3.7), (4.6, 4.3, 2.35))], ([M['fin'][0], M['fin'][1]][c % 2], B), nf, upright=True, thin=.12, uv=(y0 - 6.6, y0, zc + 1.15, zc + 5.75))
    tyres(mk, M, 0, 0, .23, .16, .30); mk.tube([(0, 0, .23), (0, .05, 1.0)], .055, B, 8); lamp(mk, M['nav_red'], 0, nw - 25.6, zc + 5.86, .08)


@kit
def bizjet(mk, M, c=0):
    """business jet with its engines at the tail: 15.9 m long, 16 m wide"""
    N, nw, R, zc = 15.9, 2.35, .92, 1.62; W, B = [M['aero_white'], M['aero_navy']][c % 2], M['chrome']; nf = (12, 8, 5, 4)[mk.lod]; ns = (34, 18, 10, 7)[mk.lod]
    F = Tube(N, nw, [(0, zc - .30), (.10, zc - .16), (.6, zc + .10), (1.5, zc + .30), (1.9, zc + .44), (2.6, zc + .84), (3.4, zc + R), (11, zc + R), (14, zc + .80), (N, zc + .52)], [(0, zc - .30), (.10, zc - .44), (.6, zc - .62), (1.8, zc - .80), (3.4, zc - R), (9.5, zc - R), (12.5, zc - .45), (N, zc + .30)], [(0, 0), (.10, .17), (.6, .42), (1.8, .72), (3.4, R), (10, R), (13, .60), (N, .10)])
    F.skin(mk, M['skin_biz'], sorted(set([0, .03, .10, .25, .5, 1.0, 1.6, 2.2, 3.0] + [N * i / ns for i in range(ns + 1)])), (36, 20, 10, 8)[mk.lod])
    for s in (-1, 1):
        q = lambda a: a if s > 0 else 360 - a
        for P in ([(1.78, 177), (1.92, 132), (2.52, 138), (2.52, 177)], [(1.98, 128), (2.40, 104), (3.00, 112), (2.62, 134)]): F.patch(mk, [(a, q(b)) for a, b in P], M['car_glass'])
        y = lambda p: nw - 6.6 - p * .52; C = lambda p: 2.9 - p * .235; z = lambda p: zc - .66 + p * .055
        blade(mk, M, [(p, y(p), C(p), z(p), 1) for p in ((.4, 2, 4, 6, 7.7) if mk.lod < 2 else (.4, 7.7))], (M['aero_white'], B), nf, s, thin=.10)
        blade(mk, M, [(p, y(7.7) - (p - 7.7) * .8 - d * .8, C(7.7) * k, z(7.7) + d, 0) for p, d, k in ((7.7, 0, 1), (7.95, .12, .9), (8.15, .55, .7), (8.28, 1.0, .5))], (W, None), nf, s, thin=.09)
        nacelle(mk, M, s * 1.62, nw - 9.7, zc + .62, .46, 2.7, W, B); mk.box(s * .75, s * 1.35, nw - 11.8, nw - 10.4, zc + .50, zc + .64, M['aero_white'], .05)
        blade(mk, M, [(p, nw - 14.0 - p * .55, 1.6 - p * .22, zc + 3.02, 0) for p in (0, 2.9)], (M['aero_white'], B), nf, s, thin=.09); tyres(mk, M, s * 1.35, nw - 8.9, .30, .17, .24); mk.tube([(s * 1.35, nw - 8.9, .3), (s * 1.35, nw - 8.8, 1.0)], .06, M['alu_light'], 7)
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 8.0, y(8), z(8) + .1, .04)
    blade(mk, M, [(p, nw - 11.4 - q, k, zc + .7, 0) for p, q, k in ((0, 0, 3.6), (2.4, 2.35, 1.9))], (W, B), nf, upright=True, thin=.10); tyres(mk, M, 0, 0, .20, .12, .22); mk.tube([(0, 0, .2), (0, .05, .9)], .045, M['alu_light'], 7)


@kit
def light_plane(mk, M, c=0):
    """four-seat high-wing propeller aircraft: 8.3 m long, 11 m wide"""
    W = M['aero_white']; K = [M['aero_navy'], M['aero_wine'], M['aero_orange'], M['aero_teal']][c % 4]; nw = 1.35; nf = (10, 7, 4, 4)[mk.lod]; n = (20, 14, 8, 8)[mk.lod]
    def ring(s, w, z0, z1, e=.62):
        out = []
        for k in range(n): a = k * math.tau / n; u, v = math.sin(a), -math.cos(a); out.append((w * math.copysign(abs(u) ** e, u), nw - s, (z0 + z1) / 2 + (z1 - z0) / 2 * math.copysign(abs(v) ** e, v)))
        return out
    S = [(.0, .36, .92, 1.42), (.12, .44, .84, 1.50), (.9, .52, .74, 1.60), (1.75, .56, .70, 1.66), (2.35, .57, .69, 2.12), (2.55, .57, .69, 2.18), (4.1, .55, .70, 2.18), (4.9, .44, .78, 1.92), (6.4, .24, .96, 1.62), (7.9, .07, 1.12, 1.44)]
    G = M['car_glass']
    def skin(i, a):
        t = (a + .5) / n * 360; t = min(t, 360 - t); s = (S[i][0] + S[i + 1][0]) / 2
        if 1.75 < s < 2.35 and t > 96: return G
        if 2.3 < s < 4.9 and 104 < t < 150 and abs(s - 3.3) > .1: return G
        return K if 62 < t < 90 else W
    loft(mk, [ring(*q) for q in S], skin)
    mk.lathe([(.02, .34), (.12, .22), (.17, .02), (.17, 0)], 0, nw, K, 14, z=1.17, axis='y')
    for a in (.4, .4 + math.pi): mk.prism([(math.cos(a + q) * r, 1.17 + math.sin(a + q) * r) for r, q in ((.1, -.5), (.55, -.14), (.95, -.03), (.95, .03), (.55, .12), (.1, .5))], nw + .10, nw + .13, M['plastic_dark'], 'xz')
    for s in (-1, 1):
        blade(mk, M, [(p, nw - 2.25 - max(p - 2.8, 0) * .05, 1.62 - max(p - 2.8, 0) * .19, 2.17 + p * .03, 1.5) for p in (0, 2.8, 5.5)], (W, None), nf, s, thin=.12); mk.tube([(s * .55, nw - 2.75, .85), (s * 2.7, nw - 2.75, 2.15)], .035, W, 6)
        blade(mk, M, [(p, nw - 7.0 - p * .12, 1.05 - p * .16, 1.38, 0) for p in (0, 1.7)], (W, None), nf, s, thin=.08); mk.box(s * 5.3, s * 5.52, nw - 3.6, nw - 2.35, 2.30, 2.36, K, .02)
        tyres(mk, M, s * 1.27, nw - 3.35, .20, .15, 0, 1); mk.tube([(s * .4, nw - 3.2, .78), (s * 1.18, nw - 3.35, .26)], .035, W, 6); mk.lathe([(.05, -.30), (.13, -.1), (.13, .1), (.04, .34)], s * 1.27, nw - 3.35, W, 10, z=.24, axis='y')
        lamp(mk, M['nav_red'] if s < 0 else M['nav_green'], s * 5.55, nw - 2.6, 2.33, .03)
    blade(mk, M, [(p, nw - 5.9 - q, k, 1.4, 0) for p, q, k in ((0, 0, 2.2), (.35, .75, 1.45), (1.35, 1.35, .85))], (K, None), nf, upright=True, thin=.09); tyres(mk, M, 0, 0, .18, .13, 0, 1); mk.tube([(0, 0, .18), (0, -.10, .8)], .035, M['alu_light'], 6)
    mk.tube([(.0, nw - 3.2, 2.2), (.0, nw - 3.35, 2.55)], .008, M['steel'], 4)


SIZE = {'airliner': (35.8, 37.57, 5.07), 'turboprop': (27.05, 27.17, 1.72), 'bizjet': (16.6, 15.9, 2.35), 'light_plane': (11.1, 8.3, 1.35)}      # width, length, nose wheel behind the nose
