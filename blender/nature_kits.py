"""Shrubs, hedges, crops, tree pits (the trees themselves: tree_kits.py): leaves as textured cards whose normals point out of the crown, so that the
light falls on the whole crown and not on every card. Origin on the ground."""
import math, random

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def cell(rnd):
    c = rnd.randrange(4)
    return (c % 2) * .5 + .005, (c // 2) * .5 + .005, (c % 2) * .5 + .495, (c // 2) * .5 + .495


def leaf(mk, p, s, m, rnd, centre, up=.35, uv=None, flat=False):
    """one square card at p, turned at random; centre: middle of the crown (for the normals)"""
    a, b = rnd.uniform(0, math.tau), rnd.uniform(-1.1, 1.1) if not flat else rnd.uniform(1.1, 1.5)
    x = (math.cos(a) * s / 2, math.sin(a) * s / 2, 0)
    y = (-math.sin(a) * math.sin(b) * s / 2, math.cos(a) * math.sin(b) * s / 2, math.cos(b) * s / 2)
    P = [tuple(p[i] + j * x[i] + k * y[i] for i in range(3)) for j, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    if min(q[2] for q in P) < .01:
        d = .01 - min(q[2] for q in P); P = [(q[0], q[1], q[2] + d) for q in P]
    u = uv or cell(rnd)
    g = (x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0])
    if g[0] * (p[0] - centre[0]) + g[1] * (p[1] - centre[1]) + g[2] * (p[2] - centre[2] + up * s) < 0:       # its front looks out of the crown
        P = [P[1], P[0], P[3], P[2]]; u = (u[2], u[1], u[0], u[3])
    N = []
    for q in P:
        n = (q[0] - centre[0], q[1] - centre[1], (q[2] - centre[2]) + up * s); l = math.sqrt(sum(v * v for v in n)) or 1
        N.append(tuple(v / l for v in n))
    mk.card(*P, m, u, n=N)


def puff(mk, m, c, r, n, s, rnd, centre, shell=.55):
    """leaf cards in the outer part of an ellipsoid. r: radii"""
    for _ in range(n):
        z = rnd.uniform(-.85, 1); t = rnd.uniform(0, math.tau); q = math.sqrt(1 - z * z); k = shell + (1 - shell) * rnd.random() ** .5
        leaf(mk, (c[0] + r[0] * q * math.cos(t) * k, c[1] + r[1] * q * math.sin(t) * k, c[2] + r[2] * z * k), s * rnd.uniform(.75, 1.2), m, rnd, centre)


def tuft(mk, M, x, y, z, s, rnd, sp='hedge'):
    for _ in range({0: 9, 1: 5, 2: 2}[mk.lod]):
        a = rnd.uniform(0, 6.28); leaf(mk, (x + .14 * s * math.cos(a), y + .14 * s * math.sin(a), z + s * rnd.uniform(.3, .55)), s * rnd.uniform(.6, .85), M['leaf'][sp], rnd, (x, y, z))


@kit
def tree_pit(mk, M):
    """alcorque: a square of soil in the pavement with a granite edge and an iron grate round the stem"""
    mk.box(-.62, .62, -.62, .62, -.06, .012, M['dirt'])
    for x0, x1, y0, y1 in ((-.70, .70, -.70, -.62), (-.70, .70, .62, .70), (-.70, -.62, -.62, .62), (.62, .70, -.62, .62)):
        mk.box(x0, x1, y0, y1, -.08, .022, M['road_curb'], .008)
    if mk.lod == 0:                                         # bars from the frame to a ring that leaves the stem its room
        for sx in (-1, 1):
            for k in range(13):
                y = -.56 + k * .0933; e = .34 if abs(y) >= .34 else math.sqrt(max(0, .34 ** 2 - y * y)); a = 0 if abs(y) >= .34 else e
                mk.box(sx * a, sx * .61, y - .016, y + .016, .012, .026, M['iron_grate'])
        for x in (-.46, .46): mk.box(x - .016, x + .016, -.60, .60, .010, .024, M['iron_grate'])
        mk.sweep([(.335 * math.cos(t), .335 * math.sin(t), .012) for t in (q * math.tau / 24 for q in range(24))], [(0, 0), (.03, 0), (.03, .016), (0, .016)], M['iron_grate'], normal=(0, 0, 1), ccw=True, closed=True)


@kit
def shrub(mk, M, seed=0, flower=False):
    """a round garden bush: a dark inside, a dense coat of small leaves, some shoots that stand out"""
    rnd = random.Random(seed + 7); near = mk.lod == 0; n, s = ((230, .27), (92, .44), (26, .74))[mk.lod]; sp = ['hedge', 'birch', 'hedge', 'olive'][seed % 4]
    r = (rnd.uniform(.5, .7), rnd.uniform(.5, .65), rnd.uniform(.42, .6)); z = r[2] * .92
    k, g = ((5, 12), (3, 7), (2, 5))[mk.lod]; e = .66
    mk.skin([[(e * r[0] * q * math.cos(a), e * r[1] * q * math.sin(a), max(0, z + e * r[2] * h)) for a in (i * math.tau / g for i in range(g))] for q, h in ((math.sin(t) + .02, -math.cos(t)) for t in (math.pi * (.15 + .8 * j / k) for j in range(k + 1)))], M['hedge_core'], crease=2.0)
    puff(mk, M['leaf'][sp], (0, 0, z), (r[0], r[1], r[2] * 1.05), n, s, rnd, (0, 0, .1), .74)
    if near: puff(mk, M['leaf'][sp], (0, 0, z + .06), (r[0] * 1.1, r[1] * 1.1, r[2] * 1.15), 26, s * .8, rnd, (0, 0, .1), .95)
    if flower and mk.lod < 2:
        m = M['petal'][seed % 5]
        for _ in range(64 if near else 18):
            q = rnd.uniform(.05, 1); t = rnd.uniform(0, 6.28); w = math.sqrt(1 - q * q); p = (r[0] * w * math.cos(t) * 1.06, r[1] * w * math.sin(t) * 1.06, z + r[2] * q * 1.08)
            mk.lathe([(.012, -.02), (.046, .0), (.040, .016), (.012, .026)], p[0], p[1], m, 6, z=p[2])


@kit
def hedge(mk, M, L=1.5, h=1.15):
    """clipped hedge, one module: two layers of leaves, the inner one darker, no bare block to be seen"""
    rnd = random.Random(5); w = .30; q = .10 if mk.lod < 2 else .04
    mk.box(-L / 2, L / 2, -w + q, w - q, 0, h - q - .02, M['hedge_core'])
    n, s = ((620, .20), (150, .38), (30, .80))[mk.lod]; A = 2 * L * h + 2 * w * L + 2 * (2 * w * h)
    for i in range(n):
        f = rnd.random() * A; e = rnd.uniform(-.055, .02); flat = False
        if f < 2 * L * h: x = rnd.uniform(-L / 2, L / 2); y = rnd.choice([-1, 1]); p = (x, y * (w + e), rnd.uniform(.06, h)); c = (x, 0, p[2] - .12)
        elif f < 2 * L * h + 2 * w * L: x, y = rnd.uniform(-L / 2, L / 2), rnd.uniform(-w, w); p = (x, y, h + e); c = (x, y, h * .4)
        else: x = rnd.choice([-1, 1]); y = rnd.uniform(-w, w); p = (x * (L / 2 + e * .5), y, rnd.uniform(.06, h)); c = (0, y, p[2] - .12)
        leaf(mk, p, s * rnd.uniform(.8, 1.2), M['leaf']['hedge'], rnd, c, .12)


@kit
def flower_bed(mk, M, seed=0):
    """cottage border, 1.3 m long and .7 deep: cushions of leaves close together, flowers of five petals on them, taller ones at the back"""
    rnd = random.Random(seed + 30); near = mk.lod == 0; mk.pad(-.66, .66, -.35, .31, -.1, .035, .10, M['soil'], .02)
    C = [(-.50 + i * .25, y + rnd.uniform(-.02, .02), h) for y, h in ((-.19, .46), (.02, .30), (.19, .18)) for i in range(5)]
    for i, (x, y, h) in enumerate(C):
        r = rnd.uniform(.13, .16); h *= rnd.uniform(.85, 1.15); C[i] = (x, y, h, r)
        puff(mk, M['leaf'][('hedge', 'birch', 'fruit', 'hedge')[(i * 7 + seed) % 4]], (x, y, .04 + h * .5), (r, r, h * .52), (20 if h > .3 else 14, 5, 2)[mk.lod], (.15, .25, .36)[mk.lod], rnd, (x, y, 0), .55)
    if mk.lod == 2: return
    for i in range(78 if near else 26):
        x, y, h, w = C[i % 15]; q, a = w * math.sqrt(rnd.random()), rnd.uniform(0, math.tau); x += q * math.cos(a); y += q * math.sin(a); z = .05 + h * (1.02 - .55 * (q / w) ** 2) + rnd.uniform(0, .05)
        m = M['petal'][(seed + i % 15 * 3) % 5]; r = rnd.uniform(.036, .056)
        if not near: mk.lathe([(.006, -.015), (r * 1.3, .004), (.006, .01)], x, y, m, 5, z=z); continue
        mk.tube([(x * .97, y * .97, z - .09), (x, y, z)], .003, M['stem'], 3); a0, t = rnd.uniform(0, 6.28), rnd.uniform(-.4, .4); vs, fs = [(x, y, z)], []
        for k in range(5):                                              # petals: open to the sky, a little bowed
            a = a0 + k * math.tau / 5
            for d, u in ((-.42, .72), (0, 1.05), (.42, .72)): vs.append((x + r * u * math.cos(a + d), y + r * u * math.sin(a + d), z + r * (.32 if d else .22) + t * r * math.cos(a)))
            fs.append((0, 1 + k * 3, 2 + k * 3, 3 + k * 3))
        mk.add(vs, fs, m, closed=False, smooth=True); mk.lathe([(.001, .001), (r * .26, .003), (.001, r * .22)], x, y, M['petal'][3 if m is not M['petal'][3] else 0], 6, z=z)


@kit
def crop_row(mk, M, seed=0):
    """1.2 m of vegetables"""
    rnd = random.Random(seed)
    for i in range(4):
        x = -.45 + i * .3
        if seed % 3 == 1:
            mk.tube([(x, 0, 0), (x, 0, 1.3)], .012, M['fence_wood'][0], 4); tuft(mk, M, x, 0, .25, .55, rnd, 'birch'); tuft(mk, M, x, 0, .65, .45, rnd, 'birch')
        else:
            tuft(mk, M, x, 0, 0, .42, rnd, 'hedge' if seed % 3 else 'fruit')


@kit
def pot_plant(mk, M, v=0):
    """a plant in a pot for balconies and roofs, about .4 m wide and .8 m tall: a few hundred triangles instead of a scan's 20,000"""
    rnd = random.Random(v + 50); r = (.17, .15, .19, .14)[v % 4]; h = (.30, .26, .34, .30)[v % 4]; g = 14 if mk.lod == 0 else 6
    pot = (M['clay'], M['clay'], M['concrete'], M['sign'][2])[(v // 2) % 4]
    if mk.lod == 2:
        mk.box(-r, r, -r, r, 0, h, pot); puff(mk, M['leaf']['hedge'], (0, 0, h + .2), (.2, .2, .2), 3, .5, rnd, (0, 0, h), .2); return
    mk.lathe([(r * .66, 0), (r * .92, h * .80), (r * 1.06, h * .80), (r * 1.08, h), (r * .94, h), (r * .92, h * .90)], 0, 0, pot, g)
    mk.lathe([(r * .925, h * .88), (r * .925, h * .904), (.01, h * .915)], 0, 0, M['soil'], g)
    near = mk.lod == 0; c = (0, 0, h)
    if v % 4 == 0:                                                      # geranium: a dome of leaves with umbels
        for i in range(26 if near else 9):
            a = i * 2.4; q = .19 * math.sqrt((i + .5) / (26 if near else 9)); leaf(mk, (q * math.cos(a), q * math.sin(a), h + .17 - q * .5), .24 if near else .38, M['geranium'], rnd, c)
    elif v % 4 == 1:                                                    # clipped bush
        puff(mk, M['leaf']['hedge'], (0, 0, h + .23), (.22, .22, .25), 76 if near else 14, .19 if near else .34, rnd, c, .4)
    elif v % 4 == 2:                                                    # young olive or lemon tree
        mk.tube([(0, 0, h * .8), (.02, .01, h + .3), (0, 0, h + .55)], .014, M['bark_world']['oak'], 6)
        puff(mk, M['leaf']['olive' if v < 4 else 'fruit'], (0, 0, h + .66), (.27, .27, .26), 52 if near else 15, .24 if near else .42, rnd, (0, 0, h + .4), .35)
        if v >= 4 and near:
            for i in range(5): a = i * 1.9; mk.lathe([(.008, -.03), (.03, -.01), (.03, .012), (.008, .03)], .22 * math.cos(a), .22 * math.sin(a), M['petal'][3], 7, z=h + .52 + .05 * (i % 3))
    else:                                                               # sword leaves
        n = 20 if near else 8
        for i in range(n):
            a = i * 2.39996; e = .45 + .95 * (i / n); L = rnd.uniform(.42, .62); w = .020 if near else .035; cs, sn = math.cos(a), math.sin(a); P = []
            for t in (0, .5, 1): q = e - t * .55; P.append((L * t * math.cos(q) + .015, h * .9 + L * t * math.sin(q)))
            row = [(cs * d - sn * o * w * k, sn * d + cs * o * w * k, z) for (d, z), k in zip(P, (.8, 1, .05)) for o in (-1, 1)]
            N = [(-cs * .5, -sn * .5, .7)] * 6; mk.add(row, [(0, 1, 3, 2), (2, 3, 5, 4)], M['stem'], closed=False, normals=N, smooth=True)
            mk.add(row, [(2, 3, 1, 0), (4, 5, 3, 2)], M['stem'], closed=False, normals=[(cs * .5, sn * .5, .7)] * 6, smooth=True)
