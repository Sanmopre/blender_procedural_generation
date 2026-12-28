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
    loft(mk, [ring(r * .93, -w / 2), ring(r, -w * .3), ring(r, w * .3), ring(r * .93, w / 2), ring(r * .70, w / 2 + .004)], M['rubber'])
    loft(mk, [ring(r * .70, w / 2 - .02), ring(r * .66, w / 2 - .03), ring(r * .62, w / 2 - .05)], M['steel'])
    if mk.lod == 0:
        for k in range(5):
            a = k * math.tau / 5; c, q = math.cos(a), math.sin(a); t = .045
            P = [(y + c * .05 - q * t, r + q * .05 + c * t), (y + c * r * .64 - q * t * .7, r + q * r * .64 + c * t * .7), (y + c * r * .64 + q * t * .7, r + q * r * .64 - c * t * .7), (y + c * .05 + q * t, r + q * .05 - c * t)]
            mk.prism(P, x + s * (w / 2 - .035), x + s * (w / 2 - .005), M['chrome'], 'yz')


CAR = {  # length, width, height, y of: windscreen foot, roof front, roof back, back window foot; bonnet and boot heights
    'hatch': (4.05, 1.74, 1.47, .95, .28, -1.38, -1.80, .93, 1.00), 'sedan': (4.65, 1.80, 1.44, 1.05, .32, -.95, -1.68, .90, 1.02), 'suv': (4.50, 1.86, 1.68, 1.10, .50, -1.60, -2.02, 1.08, 1.14),
    'estate': (4.70, 1.80, 1.48, 1.05, .32, -1.78, -2.12, .90, 1.02), 'van': (5.10, 1.94, 2.08, 1.75, 1.20, -2.40, -2.50, 1.10, 1.16)}


@kit
def car(mk, M, st='hatch', c=0):
    L, W, H, ya, yb, yc, yd, zb, zt = CAR[st]; P, G, D = M['paint_car'][c], M['car_glass'], M['plastic_dark']; a = L / 2; w = W / 2
    clear, r = (.17, .32) if st not in ('suv', 'van') else (.22, .36); ax0, ax1 = a - .82, -a + .80
    # lower body: sections along the length with a rounded shoulder
    def sec(y, k, z0, z1):
        x = w * k
        return [(-x * .90, y, z0), (-x, y, z0 + .10), (-x * 1.0, y, z0 + (z1 - z0) * .62), (-x * .965, y, z1 - .05), (-x * .86, y, z1), (x * .86, y, z1), (x * .965, y, z1 - .05), (x, y, z0 + (z1 - z0) * .62), (x, y, z0 + .10), (x * .90, y, z0)]
    ys = [(a, .80, .30, zb - .26), (a - .06, .90, clear + .02, zb - .20), (a - .30, .97, clear, zb - .12), (ax0, 1.0, clear, zb - .06), (ya, 1.0, clear, zb + .02), (0, 1.0, clear, zb + .05), (yd + .2, 1.0, clear, zt), (yd if yd > -a + .25 else -a + .25, .985, clear, zt), (-a + .10, .94, clear + .04, zt - .06), (-a, .86, .34, zt - .20)]
    loft(mk, [sec(*q) for q in ys], P)
    # cabin: glass below, roof on top
    z0 = zb + .02; tx = .74 if st != 'van' else .88
    ins = lambda y, k, z: [(-w * k, y, z), (w * k, y, z)]
    f0, f1, b1, b0 = ins(ya + .02, .90, z0 - .03), ins(yb, tx, H - .05), ins(yc, tx, H - .06), ins(yd - .0, .90, zt - .03)
    V = f0 + f1 + b1 + b0                                               # 0,1 foot of the screen, 2,3 roof front, 4,5 roof back, 6,7 back foot
    side = G if st != 'van' else P
    mk.add(V, [(0, 1, 3, 2), (6, 4, 5, 7)], G, closed=False)
    mk.add(V, [(0, 2, 4, 6), (1, 7, 5, 3)], side, closed=False)
    R = [[(-w * (tx + .015) * q, y, z) for q, z in ((1, H - .07), (.86, H - .01 + d), (0, H + .015 + d), (-.86, H - .01 + d), (-1, H - .07))] for y, d in ((yb + .06, -.035), (yb - .25, 0), ((yb + yc) / 2, .012), (yc + .2, -.005), (yc - .05, -.05))]
    loft(mk, [q + [(w * tx * .9, q[0][1], H - .12), (-w * tx * .9, q[0][1], H - .12)] for q in R], P)
    for s in (-1, 1):                                                   # pillars, door lines, mirrors, handles
        lerp = lambda p, q, t: tuple(p[i] + (q[i] - p[i]) * t for i in range(3))
        A0, A1, B1, B0 = V[0 if s < 0 else 1], V[2 if s < 0 else 3], V[4 if s < 0 else 5], V[6 if s < 0 else 7]
        mk.tube([A0, A1], .036, P, 5); mk.tube([B0, B1], .055 if st != 'van' else .04, P, 5); mk.tube([A1, B1], .034, P, 5)
        if mk.lod < 2:
            for t in ((.46,) if st == 'hatch' else (.40, .80) if st in ('estate', 'suv') else (.46,)):
                mk.tube([lerp(A0, B0, t), lerp(A1, B1, t)], .030, D, 4)
            mk.box(s * (w + .02), s * (w + .20), ya - .32, ya - .20, zb + .06, zb + .20, P, .03)
            mk.box(s * (w - .01), s * (w + .004), ax1 + .42, ax0 - .42, clear + .02, clear + .12, D)
        if mk.lod == 0:
            for y in (ya - .25, (ya + yd) / 2 - .05): mk.box(s * (w - .005), s * (w + .003), y - .006, y + .006, clear + .14, zb, D); mk.box(s * w, s * (w + .022), y - .30, y - .14, zb - .13, zb - .10, P, .006)
        for y in (ax0, ax1):
            sg = 14 if mk.lod == 0 else 8; q = r + .055                 # dark wheel arch, wheel
            mk.add([(s * (w + .004), y + q * math.cos(t * math.pi / sg), r + q * math.sin(t * math.pi / sg)) for t in range(sg + 1)], [tuple(range(sg + 1)), tuple(reversed(range(sg + 1)))], D, closed=False)
            mk.box(s * (w + .004), s * (w - .25), y - q * .98, y + q * .98, clear - .02, r, D)
            wheel(mk, M, s * (w - .085), y, r, .21, s)
        mk.box(s * w * .50, s * w * .86, a - .10, a + .012, zb - .36, zb - .22, M['lamp_white'], .02); mk.box(s * w * .56, s * w * .84, -a + .02, -a - .012, zt - .36, zt - .20, M['lamp_red'], .02)
    mk.box(-w * .44, w * .44, a - .05, a + .012, zb - .36, zb - .25, D, .01); mk.box(-w * .82, w * .82, a - .10, a + .02, .24, .40, D, .02); mk.box(-w * .80, w * .80, -a - .02, -a + .08, .26, .42, D, .02)
    if mk.lod < 2:
        mk.box(-.26, .26, a + .012, a + .024, .43, .54, M['letters'], .003); mk.box(-.26, .26, -a - .026, -a - .012, .55, .66, M['letters'], .003)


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
