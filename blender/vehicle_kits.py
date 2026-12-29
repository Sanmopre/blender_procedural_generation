"""Cars, trucks, boats and yard machines. Origin on the ground (boats: waterline), length along Y, front towards +Y."""
import math

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def loft(mk, secs, mat, smooth=True, caps=True):
    """skin through closed cross-sections with the same number of points; mat: one material or f(section, side)"""
    k = len(secs[0]); vs = [p for s in secs for p in s]
    by = {}
    for i in range(len(secs) - 1):
        for a in range(k):
            m = mat(i, a) if callable(mat) else mat
            by.setdefault(m.name, (m, []))[1].append((i * k + a, i * k + (a + 1) % k, (i + 1) * k + (a + 1) % k, (i + 1) * k + a))
    if caps:
        m = mat(0, 0) if callable(mat) else mat
        by.setdefault(m.name, (m, []))[1].extend([tuple(reversed(range(k))), tuple((len(secs) - 1) * k + a for a in range(k))])
    c = [sum(p[i] for p in vs) / len(vs) for i in range(3)]
    allf = [f for _, fs in by.values() for f in fs]                     # outside out for the whole skin at once
    vol = 0.0
    for f in allf:
        a = [vs[f[0]][i] - c[i] for i in range(3)]
        for j in range(1, len(f) - 1):
            b, d = [vs[f[j]][i] - c[i] for i in range(3)], [vs[f[j + 1]][i] - c[i] for i in range(3)]
            vol += a[0] * (b[1] * d[2] - b[2] * d[1]) + a[1] * (b[2] * d[0] - b[0] * d[2]) + a[2] * (b[0] * d[1] - b[1] * d[0])
    for m, fs in by.values():
        mk.add(vs, [tuple(reversed(f)) for f in fs] if vol < 0 else fs, m, smooth=smooth, closed=False)


def wheel(mk, M, x, y, r=.33, w=.22, s=1):
    """s: side the rim looks at"""
    sg = 22 if mk.lod == 0 else 12
    ring = lambda q, o: [(x + s * o, y + q * math.cos(k * math.tau / sg), r + q * math.sin(k * math.tau / sg)) for k in range(sg)]
    loft(mk, [ring(r * .93, -w / 2), ring(r, -w * .3), ring(r, w * .3), ring(r * .93, w / 2), ring(r * .70, w / 2 + .004)], M['rubber'], caps=False)
    d = ring(r * .72, w / 2 - .055); mk.add(d, [tuple(range(sg)), tuple(reversed(range(sg)))], M['plastic_dark'], closed=False)
    loft(mk, [ring(r * .70, w / 2 - .02), ring(r * .66, w / 2 - .03), ring(r * .62, w / 2 - .05)], M['steel'], caps=False)
    if mk.lod < 2:
        for k in range(5):
            a = k * math.tau / 5; c, q = math.cos(a), math.sin(a); t = .045
            P = [(y + c * .05 - q * t, r + q * .05 + c * t), (y + c * r * .64 - q * t * .7, r + q * r * .64 + c * t * .7), (y + c * r * .64 + q * t * .7, r + q * r * .64 - c * t * .7), (y + c * .05 + q * t, r + q * .05 - c * t)]
            mk.prism(P, x + s * (w / 2 - .035), x + s * (w / 2 - .005), M['chrome'], 'yz')


CAR = {  # length, width, height, y of: windscreen foot, roof front, roof back, back window foot; bonnet and boot heights
    'hatch': (4.05, 1.76, 1.47, 1.02, .22, -1.30, -1.86, .93, 1.00), 'sedan': (4.65, 1.82, 1.44, 1.08, .22, -.92, -1.72, .90, 1.02), 'suv': (4.50, 1.86, 1.68, 1.16, .44, -1.55, -2.06, 1.08, 1.14),
    'estate': (4.70, 1.82, 1.48, 1.08, .24, -1.72, -2.18, .90, 1.02), 'van': (5.10, 1.94, 2.08, 1.82, 1.14, -2.36, -2.50, 1.10, 1.16)}


class Shell:
    """outer skin of a car: a side view (bonnet, roof, belt line), a top view and a cross-section that leans in above the belt"""
    def __init__(self, st):
        L, W, H, ya, yb, yc, yd, zb, zt = CAR[st]; self.k = CAR[st]; a, w = L / 2, W / 2; self.a, self.w, self.H = a, w, H
        self.lean = .74 if st != 'van' else .88; self.clear = .17 if st not in ('suv', 'van') else .23; tail = min(yd, -a + .10)
        self.top = self.curve([(-a, zt - .30), (-a + .03, zt - .10), (tail + .02, zt - .01), (yd + .06, zt + .02), (yc, H - .075), (yc + .30, H - .022), ((yb + yc) / 2 + .1, H), (yb + .02, H - .045), (ya, zb + .055), (ya + .25, zb + .02), (a - .32, zb - .075), (a - .10, zb - .15), (a, zb - .27)])
        self.belt = self.curve([(-a, zt - .34), (-a + .04, zt - .14), (-a + .22, zt - .05), (yd + .3, zt - .035), (ya - .1, zb + .0), (ya + .3, zb - .035), (a - .32, zb - .13), (a - .10, zb - .21), (a, zb - .32)])
        self.plan = self.curve([(-a, .84), (-a + .06, .92), (-a + .35, .985), (-a + .7, 1), (a - .8, 1), (a - .45, .975), (a - .16, .90), (a - .05, .82), (a, .74)])
        self.foot = self.curve([(-a, .40), (-a + .12, self.clear + .06), (-a + .4, self.clear), (a - .5, self.clear), (a - .12, self.clear + .02), (a, .28)])

    @staticmethod
    def curve(pts):
        """smooth, without overshoot (monotone cubic)"""
        n = len(pts); X, Y = [p[0] for p in pts], [p[1] for p in pts]; d = [(Y[i + 1] - Y[i]) / (X[i + 1] - X[i]) for i in range(n - 1)]
        m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]

        def f(x):
            x = min(max(x, X[0]), X[-1]); i = min(max(sum(q <= x for q in X) - 1, 0), n - 2); h = X[i + 1] - X[i]; t = (x - X[i]) / h
            return Y[i] * (1 + 2 * t) * (1 - t) ** 2 + h * m[i] * t * (1 - t) ** 2 + Y[i + 1] * t * t * (3 - 2 * t) + h * m[i + 1] * t * t * (t - 1)
        return f

    def half(self, y, o=0.0):
        """right half of the section, from the sill to the middle of the roof; o: pushed out"""
        w, T, B, z0 = self.w * self.plan(y), self.top(y), self.belt(y), self.foot(y); hc = max(T - B, .01); up = min(1.0, hc / (self.H - B)); h = B - z0
        xr = w * .95 + (self.w * self.lean - w * .95) * up; edge = min(.10, hc * .45)
        return [(w * .88 + o, z0 - o), (w * .965 + o, z0 + .05), (w * .99 + o, z0 + h * .30), (w * 1.0 + o, z0 + h * .58), (w * .992 + o, z0 + h * .80), (w * .972 + o, B - .035), (w * .95 + o, B + o),
                (xr + o, B + hc - edge + o * .3), (xr - .05 + o * .5, B + hc - edge * .32 + o), (xr * .55, T - .006 + o), (0, T + o)]

    def ring(self, y): h = self.half(y); return [(x, y, z) for x, z in h] + [(-x, y, z) for x, z in h[-2::-1]]


@kit
def car(mk, M, st='hatch', c=0):
    S = Shell(st); L, W, H, ya, yb, yc, yd, zb, zt = S.k; a, w = S.a, S.w; P, G, D = M['paint_car'][c], M['car_glass'], M['plastic_dark']
    r = .32 if st not in ('suv', 'van') else .36; ax0, ax1 = a - .82, -a + .80; van = st == 'van'
    doors = {'hatch': (-.26,), 'sedan': (-.10,), 'van': (.55,)}.get(st, (-.02,)); last = {'hatch': yc + .22, 'sedan': yc + .10, 'suv': yc + .55, 'estate': yc + .62}.get(st, 0)
    marks = [-a, -a + .03, -a + .10, -a + .24, yd, yc, yb, ya, a - .24, a - .10, a - .03, a] + [q + e for q in doors for e in (-.05, .05)] + ([last - .05, last + .05] if last else [])
    n = (46, 18, 9)[mk.lod]; ys = sorted(set(round(q, 3) for q in (marks if mk.lod < 2 else [-a, -a + .10, yd, yc, yb, ya, a - .10, a]) + [-a + L * i / n for i in range(n + 1)])); ys = [q for i, q in enumerate(ys) if i == 0 or q - ys[i - 1] > .012]
    k = 11

    def skin(i, j):
        j = min(j, 2 * k - 2 - 1 - j) if j < 2 * k - 2 else -1; y = (ys[i] + ys[i + 1]) / 2
        if j <= 0: return D
        if j == 6:                                                      # side windows, with pillars
            if S.top(y) - S.belt(y) < .16 or y > ya - .16 or y < yc - .28 or (van and y < doors[0]) or any(abs(y - q) < .05 for q in doors) or (last and abs(y - last) < .05): return P if not any(abs(y - q) < .05 for q in doors) else D
            return G
        if j in (8, 9): return G if yb + .02 < y < ya - .02 or (yd + .06 < y < yc - .02 and not van) else P
        if j in (3, 4) and y > a - (.24 if j == 3 else .30): return M['lamp_white']
        if j in (3, 4, 5) and y < -a + (.10 if j < 5 else .05): return M['lamp_red']
        return P
    loft(mk, [S.ring(y) for y in ys], skin, caps=False)
    for y, sg in ((ys[0], -1), (ys[-1], 1)):                            # nose and tail
        R = S.ring(y); mk.add(R, [tuple(range(len(R)))[::-sg]], P, closed=False)

    def line(pts, t=.005):                                              # a joint in the bodywork: a narrow dark strip lying on the skin
        for (y0, z0, x0), (y1, z1, x1) in zip(pts, pts[1:]):
            dy, dz = y1 - y0, z1 - z0; l = math.hypot(dy, dz) or 1; u, v = -dz / l * t, dy / l * t
            for s in (-1, 1): q = [(s * x0, y0 - u, z0 - v), (s * x1, y1 - u, z1 - v), (s * x1, y1 + u, z1 + v), (s * x0, y0 + u, z0 + v)]; mk.add(q, [(0, 1, 2, 3), (3, 2, 1, 0)], D, closed=False)
    at = lambda y, j: (y, S.half(y, .003)[j][1], S.half(y, .003)[j][0])
    if mk.lod == 0:
        front, back = ya - .22, {'hatch': last, 'sedan': yc - .15, 'van': doors[0] - .02}.get(st, last)
        for y in (front, doors[0], back): line([at(y, j) for j in range(1, 7)])
        line([at(front + (back - front) * t / 8, 1) for t in range(9)])
        line([at(ya + .12 + (a - .34 - ya - .12) * t / 6, 5) for t in range(7)])                                   # bonnet
        for y in (front - .72, back + .16) if not van else (doors[0] + .14,):                               # handles
            q = S.half(y)[4]; [mk.box(s * (q[0] - .005), s * (q[0] + .022), y, y + .17, q[1] - .012, q[1] + .014, P, .008) for s in (-1, 1)]
        for x in (-.10, .42): mk.tube([(x, ya + .02, S.top(ya) + .012), (x - .44, ya - .20, S.top(ya - .20) + .018)], .007, D, 4)      # wipers
        mk.tube([(0, yc + .16, H - .03), (0, yc + .02, H + .13)], .006, D, 4)
        if st in ('estate', 'suv'):
            for s in (-1, 1): mk.tube([(s * w * S.lean * .93, yb - .10, H - .045), (s * w * S.lean * .93, yb - .22, H + .025), (s * w * S.lean * .93, yc + .22, H + .02), (s * w * S.lean * .93, yc + .10, H - .05)], .014, M['steel'], 6)
        mk.tube([(-w * .55, -a + .1, .24), (-w * .55, -a - .015, .24)], .028, M['steel'], 8)
    for s in (-1, 1):
        if mk.lod < 2:                                                  # mirrors
            q = S.half(ya - .30)[6]; y = ya - .30; X = lambda u: s * (q[0] + u)
            loft(mk, [[(X(u), y + dy * e, q[1] + .10 + dz * e) for dy, dz in ((-.05, -.055), (.03, -.065), (.075, -.02), (.06, .045), (-.02, .065), (-.05, .055))] for u, e in ((.03, .55), (.06, .95), (.15, 1.0), (.205, .72))], P)
            mk.box(X(-.02), X(.06), y - .02, y + .03, q[1] + .02, q[1] + .07, D); mk.box(X(.065), X(.185), y - .054, y - .046, q[1] + .055, q[1] + .148, M['chrome'])
        for y in (ax0, ax1):
            sg = (18, 10, 6)[mk.lod]; q = r + .055; x = w * S.plan(y) + .004      # dark wheel arch with its lip, wheel
            arc = [(s * x, y + q * math.cos(t * math.pi / sg), r + q * math.sin(t * math.pi / sg)) for t in range(sg + 1)]
            mk.add(arc + [(s * x, y - q, S.clear - .01), (s * x, y + q, S.clear - .01)], [tuple(range(sg + 3)), tuple(reversed(range(sg + 3)))], D, closed=False)
            if mk.lod == 0: mk.tube(arc, .016, D if st in ('suv', 'van') else P, 6)
            wheel(mk, M, s * (w - .085), y, r, .21, s)
    f = lambda z: a + .006                                              # face: grille, intake, badge, plates
    mk.box(-w * .40, w * .40, a - .05, f(0), zb - .40, zb - .335, D, .008); mk.box(-w * .62, w * .62, a - .08, f(0), .30, .42, D, .015)
    if mk.lod == 0:
        for z in (zb - .385, zb - .367, zb - .350): mk.box(-w * .38, w * .38, a, a + .010, z - .003, z + .003, M['chrome'])
        mk.lathe([(.001, 0), (.045, .0), (.045, .008), (.001, .010)], 0, a + .006, M['chrome'], 14, z=zb - .367, axis='y'); mk.lathe([(.001, -.010), (.042, -.008), (.042, 0), (.001, 0)], 0, -a, M['chrome'], 14, z=zt - .36, axis='y')
        for s in (-1, 1): mk.box(s * w * .50, s * w * .62, a - .02, a + .008, .33, .39, M['lamp_white'], .004)
    if mk.lod < 2:
        mk.box(-w * .70, w * .70, -a - .012, -a + .05, .28, .40, D, .01)
        mk.box(-.26, .26, a + .008, a + .018, .44, .55, M['letters'], .003); mk.box(-.26, .26, -a - .018, -a - .004, .55, .66, M['letters'], .003)
        if not van: mk.box(-w * .50, w * .50, yc - .02, yc + .10, H - .062, H - .040, D if st == 'sedan' else P, .008)


@kit
def truck(mk, M, c=0, L=13.0):
    """tractor and box trailer, front towards +Y"""
    P, D, G = M['paint_car'][[0, 4, 3, 6, 5][c]], M['plastic_dark'], M['car_glass']; w = 1.24; f = L / 2
    mk.box(-w, w, -f, f - 3.0, 1.15, 3.95, M['tarp'][c], .02); mk.box(-w + .1, w - .1, -f + .1, f - 3.1, .95, 1.15, D)
    mk.box(-w - .01, w + .01, -f - .02, -f + .03, 1.1, 4.0, M['steel']); [mk.box(x - .02, x + .02, -f - .05, -f - .02, 1.2, 3.9, M['steel']) for x in (-.6, -.05, .05, .6)]
    s = [(-w, f - 2.3, .55), (-w, f - .25, .55), (-w, f, .75), (-w, f, 1.75), (-w, f - .28, 2.9), (-w, f - .55, 3.12), (-w, f - 2.3, 3.45)]
    vs = s + [(-x, y, z) for x, y, z in s]; n = len(s)
    mk.add(vs, [tuple(range(n)), tuple(reversed(range(n, 2 * n)))] + [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], P)
    mk.card((w * .92, f + .012, 1.78), (-w * .92, f + .012, 1.78), (-w * .92, f - .262, 2.85), (w * .92, f - .262, 2.85), G)
    for q in (-1, 1):
        x = q * (w + .008); P4 = [(x, f - .28, 1.78), (x, f - 1.25, 1.78), (x, f - 1.25, 2.72), (x, f - .45, 2.72)]; mk.card(*(P4 if q < 0 else P4[::-1]), G)
        mk.box(q * (w + .02), q * (w + .25), f - .15, f - .02, 1.75, 2.55, D, .03); mk.box(q * .75, q * 1.12, f - .02, f + .03, .85, 1.08, M['lamp_white'], .02)
        for y in (f - .85, f - 3.3, -f + 1.3, -f + 2.5, -f + 3.7): wheel(mk, M, q * (w - .16), y, .50, .34, q)
        mk.box(q * (w - .03), q * w, -f + 4.6, f - 4.2, .5, .95, D)
        mk.box(q * .8, q * 1.1, -f - .03, -f + .02, .85, 1.0, M['lamp_red'])
    mk.box(-w + .05, w - .05, f - .02, f + .02, 1.18, 1.6, D, .01); mk.box(-w, w, f - 2.4, f - .1, .50, .75, D); mk.box(-.5, .5, -f + .5, f - 2.4, .7, .95, D)


@kit
def forklift(mk, M):
    Y, D = M['machine_yellow'], M['plastic_dark']
    mk.box(-.52, .52, -1.05, .55, .28, .95, Y, .06); mk.box(-.50, .50, -1.15, -.75, .30, 1.10, Y, .08); mk.box(-.26, .26, -.55, -.05, .95, 1.1, D, .03); mk.box(-.26, .26, -.62, -.50, 1.05, 1.55, D, .03)
    for x in (-.46, .46): mk.tube([(x, -.85, 1.0), (x, -.65, 2.12), (x, .30, 2.12), (x, .50, .95)], .028, D, 6)
    for i in range(5): mk.box(-.46, .46, -.6 + i * .2, -.55 + i * .2, 2.10, 2.14, D)
    for x in (-.32, .32): mk.box(x - .05, x + .05, .62, .74, .08, 2.25, D); mk.box(x - .06, x + .06, .78, 1.85, .10, .15, M['steel']); mk.box(x - .06, x + .06, .74, .80, .10, .75, M['steel'])
    mk.box(-.45, .45, .72, .76, .35, .43, D); mk.box(-.45, .45, .72, .76, .68, .76, D); mk.tube([(0, .25, .95), (0, .12, 1.3)], .02, D, 5)
    for q in (-1, 1): wheel(mk, M, q * .45, .32, .30, .2, q); wheel(mk, M, q * .43, -.80, .24, .18, q)


@kit
def boat(mk, M, c=0, sand=0, z=0):
    """wooden fishing boat, 4.6 m; sand: drawn up on the beach"""
    col = [M['cloth'][1], M['door_col'][5], M['cloth'][3], M['door_col'][0]][c % 4]; W = M['frame'][0]; up = z + (.02 if sand else -.22)
    S = []
    for y, b, k, h in ((-2.2, .62, .02, .72), (-1.4, .84, 0, .68), (0, .92, 0, .66), (1.2, .74, .02, .74), (1.95, .38, .10, .90), (2.35, .03, .30, 1.05)):
        S.append((y, b, k, h))
    out = [[(-b, y, up + h), (-b * .94, y, up + h * .5), (-b * .55, y, up + k + .06), (0, y, up + k), (b * .55, y, up + k + .06), (b * .94, y, up + h * .5), (b, y, up + h), (b * .90, y, up + h), (b * .5, y, up + k + .16), (-b * .5, y, up + k + .16), (-b * .90, y, up + h)] for y, b, k, h in S]
    loft(mk, out, lambda i, a: col if a in (0, 5) else W if a in (1, 2, 3, 4) else M['deck'])
    for y, b, h in ((-1.3, .76, .5), (.1, .84, .48), (1.2, .64, .56)): mk.box(-b, b, y - .13, y + .13, up + h - .04, up + h, M['deck'], .01)
    for s in (-1, 1): mk.tube([(s * b, y, up + h + .01) for y, b, k, h in S], .035, M['deck'], 5); mk.tube([(s * .35, -1.6, up + .56), (s * .45, 1.5, up + .66)], .022, M['deck'], 5)
