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
    rnd = random.Random(seed + 7); n, s = ((95, .42), (34, .66), (11, 1.05))[mk.lod]; sp = ['hedge', 'birch', 'hedge', 'olive'][seed % 4]
    r = (rnd.uniform(.5, .7), rnd.uniform(.5, .65), rnd.uniform(.45, .7))
    puff(mk, M['leaf'][sp], (0, 0, r[2] * .75), r, n, s, rnd, (0, 0, .1), .4)
    if flower and mk.lod < 2:
        m = M['petal'][seed % 5]
        for _ in range(46 if mk.lod == 0 else 14):
            z = rnd.uniform(.1, 1); t = rnd.uniform(0, 6.28); q = math.sqrt(1 - z * z); p = (r[0] * q * math.cos(t) * 1.08, r[1] * q * math.sin(t) * 1.08, r[2] * (.75 + z * 1.05))
            mk.lathe([(.015, -.02), (.05, .0), (.03, .03)], p[0], p[1], m, 6, z=p[2])


@kit
def hedge(mk, M, L=1.5, h=1.15):
    """clipped hedge, one module"""
    rnd = random.Random(5); w = .30; mk.box(-L / 2, L / 2, -w * .85, w * .85, 0, h - .06, M['hedge_core'])
    n, s = ((330, .30), (110, .48), (24, .9))[mk.lod]
    for i in range(n):
        f = rnd.random(); x = rnd.uniform(-L / 2, L / 2)
        p = (x, rnd.choice([-1, 1]) * w, rnd.uniform(.12, h)) if f < .72 else (x, rnd.uniform(-w, w), h - .02)
        leaf(mk, p, s, M['leaf']['hedge'], rnd, (x, 0, h * .4))


@kit
def flower_bed(mk, M, seed=0):
    """cottage border, 1.3 m long and .7 deep"""
    rnd = random.Random(seed + 30); mk.box(-.65, .65, -.34, .30, -.1, .05, M['soil'])
    for i in range(5): tuft(mk, M, -.5 + i * .25, rnd.uniform(-.12, .08), .04, rnd.uniform(.35, .55), rnd, 'hedge' if i % 2 else 'birch')
    if mk.lod == 2: return
    for i in range(40 if mk.lod == 0 else 12):
        x, y, h = rnd.uniform(-.6, .6), rnd.uniform(-.25, .22), rnd.uniform(.25, .75); m = M['petal'][(seed + i % 3) % 5]
        if mk.lod == 0: mk.tube([(x, y, .04), (x + rnd.uniform(-.03, .03), y, h)], .005, M['stem'], 3)
        mk.lathe([(.01, -.02), (.045, .01), (.05, .03), (.015, .05)], x, y, m, 7, z=h)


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
def rock(mk, M, seed=0):
    rnd = random.Random(seed); n = 9
    mk.lathe([(.55, -.15), (.62, .1), (.5, .34), (.28, .48), (.05, .5)], 0, 0, M['wall'][20], n, smooth=False)
    mk.v = [(x * (1 + .28 * math.sin(3 * x + seed)), y * (1 + .25 * math.cos(4 * y + seed)), z * rnd.uniform(.85, 1.15)) for x, y, z in mk.v]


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
