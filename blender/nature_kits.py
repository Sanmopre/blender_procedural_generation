"""Trees, shrubs, hedges, crops: trunks from tubes, leaves as textured cards whose normals point out of the crown, so that the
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


CROWN = {  # height of the trunk, crown: puffs [(x, y, z, radius)], cards, size of a card, thickness of the trunk
    'oak': (2.9, [(0, 0, 6.2, 2.5), (1.9, .4, 5.0, 1.9), (-1.7, .9, 5.2, 1.9), (.2, -1.9, 4.9, 1.8), (-.6, 1.6, 6.3, 1.7), (.9, -.6, 7.4, 1.7)], 470, 1.35, .24),
    'birch': (2.6, [(0, 0, 4.6, 1.5), (.7, .3, 5.8, 1.3), (-.6, -.3, 6.4, 1.3), (.1, .3, 7.6, 1.1), (0, 0, 8.6, .75)], 380, 1.0, .12),
    'olive': (1.4, [(.7, .2, 2.9, 1.2), (-.7, .3, 2.8, 1.2), (0, -.6, 3.3, 1.2), (.1, .5, 3.7, 1.0)], 340, .85, .22),
    'fruit': (1.5, [(0, 0, 3.0, 1.45), (.8, .2, 2.7, 1.0), (-.6, .5, 2.8, 1.05), (0, -.7, 3.4, 1.0)], 300, .85, .12)}


@kit
def tree(mk, M, sp='oak', v=0):
    rnd = random.Random(f'{sp}{v}'); k = mk.lod
    if sp == 'palm':
        return palm(mk, M, rnd)
    if sp == 'fir':
        return fir(mk, M, rnd)
    if sp == 'cypress':
        mk.tube([(0, 0, 0), (0, 0, 1.2)], .11, M['bark_world']['oak'], 7)
        P = [(.02, .45), (.40, .9), (.58, 2.0), (.56, 3.4), (.42, 5.2), (.20, 6.9), (.02, 7.8)]
        mk.lathe([(r * .8, z) for r, z in P], 0, 0, M['hedge_core'], (14, 10, 6)[k])                                                         # dense inside
        n, s = ((1000, .62), (300, 1.0), (70, 1.7))[k]
        for i in range(n):
            z = .6 + 7.5 * rnd.random() ** 1.25; a = rnd.uniform(0, 6.28); q = next((i for i in range(1, len(P)) if P[i][1] >= z), len(P) - 1); t = min(1, (z - P[q - 1][1]) / (P[q][1] - P[q - 1][1]))
            r = (P[q - 1][0] * (1 - t) + P[q][0] * t) * rnd.uniform(.85, 1.12) + .03
            leaf(mk, (r * math.cos(a), r * math.sin(a), z), s * rnd.uniform(.6, 1) * (1 - .055 * z), M['leaf']['hedge'], rnd, (0, 0, z - .1))
        return
    th, puffs, n, s, r0 = CROWN[sp]
    bark = M['bark_world'].get(sp if sp == 'birch' else 'oak')
    puffs = [(x * rnd.uniform(.8, 1.25), y * rnd.uniform(.8, 1.25), z + rnd.uniform(-.3, .3), r * rnd.uniform(.9, 1.1)) for x, y, z, r in puffs]
    mk.lathe([(r0 * 1.7, -.15), (r0 * 1.15, .25), (r0, 1.0), (r0 * .82, th)], 0, 0, bark, 12)
    if k < 2:
        for x, y, z, r in puffs:                                        # limbs into the crown
            mk.tube([(0, 0, th - .25), (x * .35, y * .35, th + (z - th) * .45), (x * .8, y * .8, z - r * .1)], r0 * .42, bark, 7)
            for _ in range(3 if k == 0 else 1):
                a = rnd.uniform(0, 6.28); mk.tube([(x * .5, y * .5, th + (z - th) * .6), (x + r * .7 * math.cos(a), y + r * .7 * math.sin(a), z + r * rnd.uniform(-.2, .6))], r0 * .16, bark, 5)
    N, S = ((n, s), (int(n * .36), s * 1.5), (int(n * .1), s * 2.5))[k]
    tot = sum(p[3] ** 2 for p in puffs); zc = sum(p[2] for p in puffs) / len(puffs)
    for x, y, z, r in puffs:
        puff(mk, M['leaf'][sp], (x, y, z), (r, r, r * .82), max(3, int(N * r * r / tot)), S, rnd, (x * .4, y * .4, (z + zc) / 2 - .8))
    if sp == 'fruit' and k == 0:
        for _ in range(26):
            x, y, z, r = rnd.choice(puffs); a = rnd.uniform(0, 6.28); q = rnd.uniform(-.7, .3)
            mk.lathe([(.02, -.05), (.05, -.02), (.05, .02), (.02, .05)], x + r * .98 * math.cos(a), y + r * .98 * math.sin(a), M['petal'][4], 7, z=z + q * r)


def fir(mk, M, rnd):
    H = 9.6; k = mk.lod; bark = M['bark_world']['fir']
    mk.lathe([(.26, -.1), (.19, .5), (.03, H - .5)], 0, 0, bark, 10)
    tiers = (17, 11, 7)[k]
    for i in range(tiers):
        u = i / (tiers - 1); z = 1.1 + (H - 1.6) * u ** .92; R = 2.15 * (1 - u) ** .85 + .28; n = (max(5, int(11 * (1 - u) + 4)), max(4, int(7 * (1 - u) + 3)), 4)[k]; a0 = rnd.uniform(0, 6)
        for j in range(n):
            a = a0 + (j + rnd.uniform(-.2, .2)) * math.tau / n; r = R * rnd.uniform(.85, 1.1); w = max(.55, r * (.72 if k == 0 else 1.1)); c, s = math.cos(a), math.sin(a)
            dz = -r * .34; t = rnd.uniform(-.25, .25)
            P = [(-s * -w / 2, c * -w / 2, z + .1 - t * w / 2), (-s * w / 2, c * w / 2, z + .1 + t * w / 2), (c * r - s * w / 2, s * r + c * w / 2, z + dz + t * w / 2), (c * r + s * w / 2, s * r - c * w / 2, z + dz - t * w / 2)]
            N = [(c * .5, s * .5, .8)] * 2 + [(c * .8, s * .8, .55)] * 2
            u0, v0, u1, v1 = cell(rnd); P = [P[1], P[0], P[3], P[2]] if (P[1][0] - P[0][0]) * (P[2][1] - P[1][1]) - (P[1][1] - P[0][1]) * (P[2][0] - P[1][0]) < 0 else P
            mk.card(*P, M['leaf']['fir'], (u0, v0, u1, v1), n=N)


def palm(mk, M, rnd):
    H = rnd.uniform(6.2, 7.8); b = rnd.uniform(-.5, .5); k = mk.lod
    P = [(b * (i / 6) ** 2, 0, H * i / 6) for i in range(7)]
    mk.lathe([(.30, -.1), (.22, .3)], 0, 0, M['bark_world']['palm'], 10); mk.tube(P, .165, M['bark_world']['palm'], 12)
    top = P[-1]; mk.lathe([(.17, -.5), (.27, -.1), (.20, .25), (.05, .45)], top[0], top[1], M['bark_world']['palm'], 10, z=top[2])
    n = (30, 20, 11)[k]; seg = (6, 3, 2)[k]
    for i in range(n):
        a = i * 2.39996; e = 1.15 - 1.75 * (i / n) + rnd.uniform(-.1, .1); L = rnd.uniform(2.5, 3.1); c, s = math.cos(a), math.sin(a)
        r, z, el, pts = .1, .15, e, []
        for j in range(seg + 1):
            pts.append((r, z)); r += L / seg * math.cos(el); z += L / seg * math.sin(el); el -= (1.55 / seg) * (.6 + .8 * j / seg)
        w = .62
        for j in range(seg):
            (r0, z0), (r1, z1) = pts[j], pts[j + 1]
            for sd in (-1, 1):                                          # two halves folded along the rib
                q = lambda r, z, o: (top[0] + c * r - s * o * sd, top[1] + s * r + c * o * sd, top[2] + z - o * .38)
                V = [q(r0, z0, 0), q(r0, z0, w / 2), q(r1, z1, w / 2), q(r1, z1, 0)]
                N = [(c * .35 - s * sd * .3, s * .35 + c * sd * .3, .85)] * 4
                mk.add(V, [(0, 1, 2, 3) if sd < 0 else (3, 2, 1, 0)], M['leaf']['palm'], uvs=[(.5, j / seg), (.5 + sd * .5, j / seg), (.5 + sd * .5, (j + 1) / seg), (.5, (j + 1) / seg)], closed=False, normals=N)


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
