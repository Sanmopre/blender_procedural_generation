"""Things that stand around in the styles: streets, gardens, villages, yards, beach. Origin on the ground, +Y = front."""
import math, random
from facade_kits import SQ
from street_kits import _cloth
from vehicle_kits import loft

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def legs(mk, x, y, h, t, m):
    for a in (-x, x):
        for b in (-y, y): mk.box(a - t, a + t, b - t, b + t, 0, h, m)


# ======================================================================== street
@kit
def traffic_light(mk, M, arm=0):
    """signal post; the drivers' lamps look to +Y, the pedestrians' ones to -X. arm: metres of the mast arm over the road (+X)"""
    p = M['metal_trim']; mk.lathe([(.16, 0), (.16, .05), (.09, .10), (.075, 3.4 if not arm else 5.7)], 0, 0, p, 12)

    def head(x, y, z, ax, on, n=3):
        t = type(mk)(mk.lod); h = .30 * n
        t.box(-.15, .15, -.10, .08, 0, h + .04, M['plastic_dark'], .02)
        for i in range(n):
            q = .17 + .30 * (n - 1 - i); t.lathe([(.10, .08), (.105, .095)], 0, 0, M['signal'][(0, 1, 2)[i] if n == 3 else (0, 2)[i]] if i == on else M['cont_hole'], 14, z=q, axis='y', smooth=False)
            if mk.lod == 0: t.tube([(.115 * math.cos(a * math.pi / 8), .16, q + .115 * math.sin(a * math.pi / 8)) for a in range(9)], .012, M['plastic_dark'], 4)
        mk.merge(t, (x, y, z), ax)
    head(0, .20, 2.45, 0, 0); head(-.20, 0, 2.1, math.pi / 2, 1, 2)
    if arm:
        mk.tube([(0, 0, 5.4), (arm, 0, 5.75)], .055, p, 8); head(arm - .2, .16, 4.85, 0, 0)
    mk.box(-.06, .06, .075, .13, 1.0, 1.2, M['machine_yellow'], .01)


@kit
def street_light(mk, M, h=9, arm=1.5, c=0):
    """tall road light: a tapered steel post, the arm (metres) towards +Y over the lanes, a flat lamp that shines down"""
    f = M['steel'] if c == 0 else M['alu_dark']; n = (16, 10, 6)[mk.lod]
    mk.lathe([(.105, .02), (.105, 1.25), (.095, 1.3), (.05, h - .7)], 0, 0, f, n)
    bend = [(0, .7 * (1 - math.cos(a * math.pi / 8)), h - .7 + .7 * math.sin(a * math.pi / 8)) for a in range(4)]
    mk.tube(bend + [(0, max(arm - .5, .6), h + .06 * arm)], .04, f, (10, 7, 4)[mk.lod])
    z = h + .06 * arm
    mk.box(-.15, .15, arm - .55, arm + .2, z - .01, z + .07, M['alu_dark'], .025); mk.box(-.12, .12, arm - .32, arm + .17, z - .025, z - .008, M['bulb'])
    if mk.lod < 2:                                                      # base plate with its bolts, service door, cooling ribs
        mk.box(-.19, .19, -.19, .19, 0, .025, f, .004); mk.box(-.045, .045, -.112, -.098, .55, .95, M['alu_dark'], .004)
        for u in (-.14, .14):
            for v in (-.14, .14): mk.lathe([(.018, .025), (.018, .06), (.01, .065)], u, v, M['steel'], 6)
        for i in range(5): mk.box(-.12, .12, arm - .28 + i * .09, arm - .26 + i * .09, z + .07, z + .095, M['alu_dark'])


@kit
def bus_shelter(mk, M, k=0):
    f = M['metal_trim']; w = 1.9
    for x in (-w, w): mk.box(x - .04, x + .04, -.65, -.57, 0, 2.45, f); mk.box(x - .04, x + .04, .57, .65, 0, 2.45, f) if x > 0 else None
    mk.box(-w - .15, w + .15, -.75, .85, 2.45, 2.58, f, .02); mk.box(-w + .1, w - .1, -.62, -.60, .25, 2.3, M['rail_glass']); mk.box(w - .01, w + .01, -.5, .5, .25, 2.3, M['rail_glass'])
    mk.box(-w + .3, .8, -.45, -.10, .42, .47, M['deck'], .01); [mk.box(x - .03, x + .03, -.40, -.15, 0, .42, f) for x in (-w + .5, .6)]
    mk.box(-w - .10, -w + .10, -.55, .55, .25, 2.25, f, .02)
    for s in (-1, 1):
        x = -w + s * .104; P = [(x, s * .48, .4), (x, -s * .48, .4), (x, -s * .48, 2.1), (x, s * .48, 2.1)]; mk.card(*P, M['display'][(k + (s > 0)) % 6])


@kit
def park_bench(mk, M):
    w = M['bench_wood']; f = M['iron']
    for i in range(4): mk.box(-.85, .85, -.20 + i * .115, -.105 + i * .115, .43, .465, w, .006)
    for i in range(3): y = -.25 - i * .03; mk.box(-.85, .85, y - .03, y, .55 + i * .13, .65 + i * .13, w, .006)
    for x in (-.65, .65):
        mk.tube([(x, .22, 0), (x, .20, .43), (x, -.20, .43), (x, -.27, .55), (x, -.35, .95)], .022, f, 6); mk.tube([(x, -.20, .43), (x, -.28, 0)], .022, f, 6); mk.tube([(x, .20, .43), (x, .22, .66), (x, -.28, .68)], .018, f, 6)


@kit
def kerb_seat(mk, M, L=2.0):
    """low granite wall to sit on around a lawn"""
    mk.box(-L / 2, L / 2, -.22, .22, -.1, .42, M['dado'][5], .02); mk.box(-L / 2 + .15, L / 2 - .15, -.24, .24, .42, .47, M['deck'], .008)


@kit
def sculpture(mk, M, h=5.2):
    """polished steel ribbon on a granite disc"""
    mk.lathe([(2.4, -.1), (2.4, .28), (2.3, .34)], 0, 0, M['dado'][5], 40, smooth=False)
    n = 46 if mk.lod == 0 else 22; S = []
    for i in range(n + 1):
        t = i / n; a = t * math.tau * 1.25; r = 1.35 * math.sin(math.pi * (.12 + .80 * t)); z = .3 + h * t; c, s = math.cos(a), math.sin(a); w = .42 * (1 - .75 * t) + .05; q = .07
        S.append([(c * (r - w) + s * q, s * (r - w) - c * q, z), (c * (r + w) + s * q, s * (r + w) - c * q, z + .15), (c * (r + w) - s * q, s * (r + w) + c * q, z + .15), (c * (r - w) - s * q, s * (r - w) + c * q, z)])
    loft(mk, S, M['chrome'], smooth=False)


@kit
def food_truck(mk, M, name='TACOS'):
    """an old van with a serving hatch on its right side (+X)"""
    from vehicle_kits import vehicle
    c = M['door_col'][5]; W = M['frame'][0]; D = M['plastic_dark']; S = M['steel']; q = .92; vehicle(mk, M, 'daily82', c, len(name), scale=(q, q, q)); x = .97 * q
    a, b, z0, z1 = -1.85, .35, 1.22, 2.02                                # the hatch
    mk.box(x - .06, x + .035, a - .06, b + .06, z0 - .06, z1 + .06, W, .01); mk.card((x + .037, a, z0), (x + .037, b, z0), (x + .037, b, z1), (x + .037, a, z1), M['display'][3])
    mk.box(x, x + .42, a - .02, b + .02, z0 - .05, z0 - .015, S, .008); mk.prism([(x + .02, z1 + .06), (x + 1.02, z1 + .30), (x + 1.02, z1 + .335), (x + .02, z1 + .095)], a - .04, b + .04, M['cloth'][3], 'xz')
    for y in (a + .06, b - .06):
        mk.tube([(x + .03, y, z0 + .25), (x + .92, y, z1 + .27)], .012, S, 6); mk.prism([(x, z0 - .05), (x + .36, z0 - .05), (x, z0 - .34)], y - .012, y + .012, S, 'xz')
    if mk.lod < 2:
        t = type(mk)(mk.lod); t.text(name, .26, W, 0, 0, 0, .015, 1.7); mk.merge(t, (x + .052, (a + b) / 2, z0 - .42), -math.pi / 2)
        mk.box(x + .035, x + .05, a - .5, b + .5, z0 - .64, z0 - .60, W); mk.box(-.30, .30, -1.6, -1.0, 2.50 * q, 2.50 * q + .16, S, .02); mk.lathe([(.11, 0), (.11, .22), (.17, .24), (.15, .32), (.02, .36)], .25, -.3, S, 12, z=2.49 * q)
    if mk.lod == 0:
        for i, h in enumerate((.17, .20, .15, .18)): mk.lathe([(.032, 0), (.034, h * .7), (.014, h * .85), (.014, h)], x + .16, a + .25 + i * .09, (M['lamp_red'], M['machine_yellow'], W, M['door_col'][2])[i], 10, z=z0 - .015)
        mk.box(x + .10, x + .28, b - .45, b - .20, z0 - .015, z0 + .10, D, .01)


# ======================================================================== gardens
@kit
def garden_table(mk, M, c=0):
    """table for four under a parasol"""
    w = M['deck']; mk.box(-.75, .75, -.42, .42, .70, .74, w, .01); legs(mk, .66, .34, .70, .03, w)
    for x in (-.4, .4):
        for s in (-1, 1):
            y = s * .72; mk.box(x - .22, x + .22, y - .20, y + .20, .42, .46, w, .008); mk.box(x - .22, x + .22, y + s * .18, y + s * .22, .46, .92, w, .008)
            for a in (-.19, .19):
                for b in (-.17, .17): mk.box(x + a - .018, x + a + .018, y + b - .018, y + b + .018, 0, .42, w)
    from street_kits import parasol
    t = type(mk)(mk.lod); parasol(t, M, r=1.35, c=c % 5, h=2.25); mk.merge(t)


@kit
def bbq(mk, M):
    D = M['plastic_dark']; mk.lathe([(.08, .55), (.27, .68), (.30, .82), (.27, .98), (.10, 1.10), (.03, 1.12)], 0, 0, D, 18); mk.box(-.31, .31, -.008, .008, .815, .83, M['chrome'])
    for a in (.5, 2.6, 4.7): mk.tube([(.15 * math.cos(a), .15 * math.sin(a), .62), (.34 * math.cos(a), .34 * math.sin(a), 0)], .015, M['steel'], 5)
    mk.box(.30, .72, -.18, .18, .78, .81, M['deck'])


@kit
def pool(mk, M, w=6.4, d=3.3):
    """sunk look without a hole: water a hand below a raised stone edge"""
    a, b = w / 2, d / 2; e = .38
    mk.box(-a - .9, a + .9, -b - .9, b + .9, -.1, .05, M['g_drive'])
    for q in ((-a - e, a + e, -b - e, -b), (-a - e, a + e, b, b + e), (-a - e, -a, -b, b), (a, a + e, -b, b)): mk.box(*q, 0, .26, M['stone'], .02)
    mk.box(-a, a, -b, b, .02, .16, M['pool_water'])
    for y in (-.25, .25): mk.tube([(a - .35, y, .1), (a - .35, y, .85), (a - .05, y, 1.0), (a + .3, y, .85), (a + .3, y, .26)], .02, M['chrome'], 6)
    lounger(mk, M, -a + .6, b + 1.0 + .35, 1, math.pi, .05); mk.tube([(.6 + .32 * math.cos(k * math.tau / 14), .3 + .32 * math.sin(k * math.tau / 14), .20) for k in range(14)], .09, M['petal'][1], 7, closed=True)


def lounger(mk, M, x, y, seed=0, yaw=0.0, z=0.0):
    t = type(mk)(mk.lod); f = M['frame'][0] if seed % 2 else M['deck']; c = M['cloth'][[1, 4, 3, 0, 2][seed % 5]]
    for a in (-.30, .27): t.box(a, a + .03, -.95, .95, .26, .31, f)
    for b in (-.8, .6):
        for a in (-.29, .28): t.box(a - .015, a + .015, b - .02, b + .02, 0, .26, f)
    t.box(-.27, .27, -.95, .35, .31, .37, c, .015); t.prism([(.35, .31), (.95, .70), (.92, .75), (.33, .37)], -.27, .27, c, 'yz'); t.tube([(-.26, .9, .66), (-.26, .62, .28)], .012, f, 4); t.tube([(.26, .9, .66), (.26, .62, .28)], .012, f, 4)
    mk.merge(t, (x, y, z), yaw)


@kit
def trampoline(mk, M):
    n = 24 if mk.lod == 0 else 12; ring = lambda r, z: [(r * math.cos(k * math.tau / n), r * math.sin(k * math.tau / n), z) for k in range(n)]
    mk.lathe([(1.55, .70), (1.55, .72)], 0, 0, M['plastic_dark'], n, smooth=False); mk.lathe([(1.55, .69), (1.86, .69), (1.86, .76), (1.55, .76)], 0, 0, M['cloth'][1], n, smooth=False)
    for k in range(6):
        a = k * math.tau / 6; c, s = math.cos(a), math.sin(a); mk.tube([(1.84 * c, 1.84 * s, 0), (1.84 * c, 1.84 * s, 2.45)], .025, M['steel'], 6); mk.tube([(1.84 * c, 1.84 * s, .75), (1.84 * c, 1.84 * s, 2.45)], .045, M['cloth'][5], 6)
    mk.tube(ring(1.84, 2.45), .012, M['plastic_dark'], 4, closed=True)
    if mk.lod == 0:
        for z in (1.1, 1.45, 1.8, 2.15): mk.tube(ring(1.84, z), .004, M['plastic_dark'], 3, closed=True)


@kit
def swing(mk, M):
    w = M['timber']
    for x in (-1.5, 1.5):
        for y in (-.9, .9): mk.tube([(x + (.1 if x > 0 else -.1), y, 0), (x, 0, 2.2)], .05, w, 6)
    mk.tube([(-1.65, 0, 2.2), (1.65, 0, 2.2)], .055, w, 7)
    for x, c in ((-.7, 0), (.6, 1)):
        for a in (-.22, .22): mk.tube([(x + a, 0, 2.18), (x + a, .12 * (1 if c else -1), .5)], .008, M['steel'], 4)
        mk.box(x - .26, x + .26, .12 * (1 if c else -1) - .1, .12 * (1 if c else -1) + .1, .47, .50, M['door_col'][c], .008)


@kit
def garden_shed(mk, M, c=0):
    w = M['fence_wood'][c]; a, b = 1.35, 1.05
    mk.box(-a, a, -b, b, .08, 2.0, w); mk.box(-a - .05, a + .05, -b - .05, b + .05, 0, .1, M['concrete'])
    for y in (-b, b - .04): mk.prism([(-a, 2.0), (a, 2.0), (0, 2.75)], y, y + .04, w)
    for s in (-1, 1): mk.prism([(s * (a + .18), 1.90), (0, 2.76), (0, 2.84), (s * (a + .18), 1.98)], -b - .15, b + .18, M['top'][3])
    mk.box(-.45, .35, b, b + .035, .12, 1.88, M['fence_wood'][(c + 1) % 3], .008)
    for z in (.3, 1.6): mk.box(-.43, .15, b + .035, b + .045, z, z + .05, M['iron'])
    mk.box(.62, 1.12, b, b + .03, 1.05, 1.6, M['frame'][0]); mk.card((1.08, b + .034, 1.09), (.66, b + .034, 1.09), (.66, b + .034, 1.56), (1.08, b + .034, 1.56), M['pane'][4])


@kit
def board_fence(mk, M, L=2.0, c=0):
    w = M['fence_wood'][c]; mk.box(-L / 2 - .05, -L / 2 + .05, -.05, .05, -.4, 1.88, w, .008)
    n = round(L / .145) if mk.lod < 2 else 1; g = .006 if n > 1 else 0
    for i in range(n):
        x = -L / 2 + L * i / n; o = .035 if i % 2 else .015; mk.box(x + g, x + L / n - g, o - .02, o, .06, 1.78, w)
    for z in (.35, 1.45): mk.box(-L / 2, L / 2, -.045, -.005, z, z + .09, w)
    mk.box(-L / 2, L / 2, -.06, .06, 1.78, 1.82, w)


@kit
def picket(mk, M, L=2.0):
    w = M['frame'][0]; mk.box(-L / 2 - .05, -L / 2 + .05, -.05, .05, -.3, 1.05, w, .008); mk.box(-L / 2 - .065, -L / 2 + .065, -.065, .065, 1.05, 1.09, w)
    for z in (.25, .72): mk.box(-L / 2, L / 2, -.03, .01, z, z + .07, w)
    n = round(L / .135) if mk.lod < 2 else 7
    for i in range(n):
        x = -L / 2 + L * (i + .5) / n; mk.prism([(x - .038, .08), (x + .038, .08), (x + .038, .86), (x, .94), (x - .038, .86)], .01, .032, w)


@kit
def mailbox(mk, M, num=1):
    m = M['door_col'][num % 6]; mk.box(-.04, .04, -.04, .04, -.2, 1.05, M['frame'][0]); n = 8 if mk.lod == 0 else 4
    mk.prism([(-.10, 1.05), (.10, 1.05)] + [(.10 * math.cos(k * math.pi / n), 1.20 + .10 * math.sin(k * math.pi / n)) for k in range(n + 1)], -.22, .24, m); mk.box(.10, .115, .0, .16, 1.14, 1.17, M['sign'][0]); mk.box(.10, .115, .0, .03, 1.14, 1.36, M['sign'][0])


@kit
def wheelie(mk, M, c=0):
    m = [M['cont_body'], M['igloo'][1], M['cont_lid'][1]][c]
    loft(mk, [[(-.22 * k, -.26 * k, z), (.22 * k, -.26 * k, z), (.22 * k, .26 * k, z), (-.22 * k, .26 * k, z)] for k, z in ((.86, .06), (1.05, .95))], m, smooth=False)
    mk.prism([(-.32, .95), (.31, .95), (.29, 1.0), (-.30, 1.07)], -.26, .26, M['cont_lid'][[2, 0, 1][c]], 'yz'); mk.tube([(-.2, -.34, 1.0), (.2, -.34, 1.0)], .018, M['plastic_dark'], 5)
    for x in (-.21, .21): mk.tube([(x - .02, -.24, .10), (x + .02, -.24, .10)], .10, M['rubber'], 12)


# ======================================================================== village
@kit
def drystone(mk, M, L=1.0, st=0):
    """rubble wall, one metre"""
    rnd = random.Random(st * 7 + 3); w = M['wall'][20 if st == 0 else 19]; h = .95 if st == 0 else 1.15
    mk.prism([(-.24, -.3), (.24, -.3), (.17, h), (-.17, h)], -L / 2, L / 2, w, 'yz'); n = 6 if mk.lod == 0 else 3
    for i in range(n if mk.lod < 2 else 0):
        x = -L / 2 + L * i / n; q = rnd.uniform(.12, .22); mk.box(x + .008, x + L / n - .008, -.20, .20, h - .01, h + q, w, .03)


@kit
def post_rail(mk, M, L=2.0):
    w = M['fence_wood'][1]; mk.box(-L / 2 - .06, -L / 2 + .06, -.05, .05, -.4, 1.15, w, .01)
    for z in (.35, .68, 1.0): mk.box(-L / 2, L / 2, .03, .07, z - .05, z + .05, w)


@kit
def well(mk, M):
    s = M['wall'][20]; n = 20; mk.lathe([(1.0, -.2), (1.0, .72), (1.06, .74), (1.06, .86), (.70, .86), (.70, .15)], 0, 0, s, n, smooth=False); mk.lathe([(.70, .15), (.70, .2)], 0, 0, M['water'], n, smooth=False)
    t = M['timber']
    for x in (-.95, .95): mk.box(x - .07, x + .07, -.07, .07, .8, 2.35, t, .01); mk.tube([(x, 0, 1.75), (x, .55, 2.25)], .035, t, 5); mk.tube([(x, 0, 1.75), (x, -.55, 2.25)], .035, t, 5)
    for q in (-1, 1): mk.prism([(q * .95, 2.10), (0, 2.85), (0, 2.95), (q * .95, 2.20)], -1.25, 1.25, M['tile'][3], 'yz')
    mk.tube([(-1.1, 0, 1.45), (1.15, 0, 1.45)], .06, t, 8); mk.tube([(1.15, 0, 1.45), (1.18, .22, 1.45), (1.38, .22, 1.45)], .016, M['iron'], 5); mk.tube([(0, 0, 1.42), (0, 0, .98)], .01, M['rafter'], 4)
    mk.lathe([(.11, .72), (.14, .98), (.12, .98), (.10, .76)], 0, 0, M['steel'], 12)
    [mk.tube([(x - .0, .068 * math.cos(k), 1.45 + .068 * math.sin(k)) for x, k in ((-.2 + .4 * i / 40, i * 1.05) for i in range(41))], .010, M['rafter'], 4)] if mk.lod == 0 else None


@kit
def hand_cart(mk, M):
    w = M['fence_wood'][0]; mk.box(-.6, .6, -1.0, 1.0, .62, .68, w)
    for x in (-.6, .57): mk.box(x, x + .03, -1.0, 1.0, .68, 1.0, w)
    for y in (-1.0, .97): mk.box(-.6, .6, y, y + .03, .68, 1.0, w)
    for x in (-.45, .45): mk.tube([(x, -1.0, .64), (x, -2.1, .72)], .028, w, 5)
    for s in (-1, 1):
        x = s * .72; n = 20; mk.tube([(x, .48 * math.cos(k * math.tau / n), .50 + .48 * math.sin(k * math.tau / n)) for k in range(n)], .035, M['timber'], 6, closed=True)
        for k in range(8): a = k * math.pi / 4; mk.tube([(x, 0, .5), (x, .47 * math.cos(a), .5 + .47 * math.sin(a))], .018, M['timber'], 4)
    mk.tube([(-.78, 0, .5), (.78, 0, .5)], .035, M['iron'], 6); mk.tube([(0, .9, 0), (0, .85, .62)], .025, w, 5)
    from nature_kits import tuft
    rnd = random.Random(1)
    for i in range(5): tuft(mk, M, rnd.uniform(-.35, .35), -.7 + i * .35, .68, .6, rnd, 'birch')
    for i in range(26 if mk.lod == 0 else 8): mk.lathe([(.015, 0), (.055, .03), (.03, .05)], rnd.uniform(-.5, .5), rnd.uniform(-.9, .9), M['petal'][i % 5], 7, z=rnd.uniform(1.0, 1.22))


@kit
def trough(mk, M):
    s = M['wall'][20]; [mk.box(*q, 0, .55, s, .02) for q in ((-.9, .9, -.32, -.22), (-.9, .9, .22, .32), (-.9, -.78, -.22, .22), (.78, .9, -.22, .22))]; mk.box(-.78, .78, -.22, .22, 0, .46, M['water'])


@kit
def gravestone(mk, M, st=0):
    m = M['wall'][[19, 29, 20][st]]
    if st == 2: mk.box(-.09, .09, -.07, .07, 0, 1.25, m, .015); mk.box(-.36, .36, -.07, .07, .78, .96, m, .015); mk.box(-.28, .28, -.2, .2, -.1, .14, m, .02); return
    n = 10; P = [(-.30, -.1), (.30, -.1)] + ([(.30 * math.cos(k * math.pi / n), .72 + .30 * math.sin(k * math.pi / n)) for k in range(n + 1)] if st == 0 else [(.30, .80), (0, .98), (-.30, .80)])
    mk.prism(P, -.06, .06, m); mk.box(-.38, .38, -.14, .14, -.1, .08, m, .015)


@kit
def wood_pile(mk, M):
    """split logs against a wall (y 0), under a little roof"""
    rnd = random.Random(4); w = M['fence_wood'][1]
    for x in (-.9, .9): mk.box(x - .04, x + .04, .04, .12, 0, 1.45, w); mk.box(x - .04, x + .04, .44, .52, 0, 1.3, w)
    mk.prism([(.0, 1.5), (.68, 1.25), (.68, 1.30), (.0, 1.55)], -1.05, 1.05, M['top'][3], 'yz')
    if mk.lod == 2: mk.box(-.85, .85, .06, .50, .05, 1.1, M['bark_world']['oak']); return
    z = .12
    for j in range(9):
        for i in range(14):
            x = -.78 + i * .12 + (.06 if j % 2 else 0); r = rnd.uniform(.05, .062); y1 = .48 + rnd.uniform(0, .05); n = 7 if mk.lod == 0 else 4
            loft(mk, [[(x + r * math.cos(k * math.tau / n), y, z + r * math.sin(k * math.tau / n)) for k in range(n)] for y in (.08, y1)], M['bark_world']['oak'], caps=False); mk.add([(x + r * math.cos(k * math.tau / n), y1, z + r * math.sin(k * math.tau / n)) for k in range(n)], [tuple(reversed(range(n)))], M['rafter'], closed=False)
        z += .108


@kit
def hay_bale(mk, M, st=0):
    if st: mk.box(-.65, .65, -.35, .35, 0, .6, M['straw'], .06); [mk.box(x - .01, x + .01, -.355, .355, -.0, .606, M['clay']) for x in (-.25, .25)]; return
    mk.tube([(-.6, 0, .72), (.6, 0, .72)], .72, M['straw'], 26)


@kit
def sheep(mk, M, seed=0):
    rnd = random.Random(seed); g = seed % 2; f = M['hide']
    mk.tube([(0, -.42, .62), (0, -.28, .66), (0, .28, .66), (0, .40, .64)], .27, M['wool'], 12); mk.lathe([(.12, -.30), (.27, -.14), (.31, .1), (.24, .34), (.1, .42)], 0, 0, M['wool'], 12, z=.64, axis='y')
    q = (.26, .20) if g else (.82, .88); mk.tube([(0, .36, .72), (0, .52, q[1] + .0), (0, .72, q[0])], .085, f, 8)
    for s in (-1, 1): mk.box(s * .06, s * .18, .50, .55, q[1] + .03, q[1] + .08, f, .01); [mk.tube([(s * .13, y, .5), (s * .13, y, 0)], .032, f, 5) for y in (-.25, .27)]


# ======================================================================== industry
@kit
def container(mk, M, c=0, seed=0):
    """20-foot container, 6.06 x 2.44 x 2.59, length along X"""
    m = M['container'][c]; a, b, h = 3.03, 1.22, 2.59; t = .09
    for x in (-a, a - t):
        for y in (-b, b - t): mk.box(x, x + t, y, y + t, 0, h, m)
    for z in (0, h - t):
        for y in (-b, b - t): mk.box(-a, a, y, y + t, z, z + t, m)
        for x in (-a, a - t): mk.box(x, x + t, -b, b, z, z + t, m)
    n = 22 if mk.lod == 0 else 1
    for s in (-1, 1):
        if n == 1: mk.box(-a + t, a - t, s * (b - .05), s * (b - .02), t, h - t, m); continue
        P = []
        for i in range(n):                                              # corrugated sides
            x, q = -a + t + (2 * a - 2 * t) * i / n, (2 * a - 2 * t) / n; P += [(x, b - .015), (x + q * .35, b - .015), (x + q * .5, b - .055), (x + q * .85, b - .055)]
        P.append((a - t, b - .015)); vs = [(x, s * y, z) for z in (t, h - t) for x, y in P]; k = len(P)
        mk.add(vs, [(i, i + 1, k + i + 1, k + i) if s < 0 else (k + i, k + i + 1, i + 1, i) for i in range(k - 1)], m, closed=False)
    mk.box(-a + t, a - t, -b + t, b - t, h - .06, h - .03, m); mk.box(-a + .02, -a + .05, -b + t, b - t, t, h - t, m); mk.box(a - .06, a - .02, -b + t, b - t, t, h - t, m)
    for y in (-.85, -.35, .35, .85): mk.tube([(a + .015, y, .1), (a + .015, y, h - .1)], .02, M['steel'], 5); mk.box(a, a + .05, y - .12, y + .02, 1.0, 1.05, M['steel'])
    mk.box(a - .02, a + .0, -.008, .008, t, h - t, M['plastic_dark'])


@kit
def chimney_stack(mk, M, h=24.0):
    n = 28 if mk.lod == 0 else 14; b = M['wall'][26]
    mk.lathe([(1.75, -.2), (1.75, 1.6), (1.55, 1.9), (.95, h - 1.4), (1.08, h - 1.0), (1.12, h - .4), (1.0, h), (.75, h)], 0, 0, b, n)
    for z in (h * .3, h * .5, h * .7, h * .88): r = 1.55 + (.95 - 1.55) * (z - 1.9) / (h - 3.3) + .015; mk.lathe([(r + .015, z), (r + .02, z + .10)], 0, 0, M['iron'], n)
    if mk.lod < 2:
        for i in range(int((h - 4) / .5)): z = 2.6 + i * .5; r = 1.55 - .6 * (z - 1.9) / (h - 3.3); mk.box(-.18, .18, r, r + .16, z, z + .03, M['iron'])


@kit
def silo(mk, M, r=2.4, h=10.0, st=0):
    m = M['tank'] if st == 0 else M['frame'][0]; n = 30 if mk.lod == 0 else 14; f = M['steel']
    for k in range(6): a = k * math.tau / 6; mk.tube([(r * .9 * math.cos(a), r * .9 * math.sin(a), 0), (r * .9 * math.cos(a), r * .9 * math.sin(a), 2.6)], .10, f, 8)
    mk.lathe([(.35, 1.1), (r, 2.7), (r, h), (r * .55, h + r * .42), (.3, h + r * .52), (.3, h + r * .62)], 0, 0, m, n)
    for i in range(1, 5 if mk.lod < 2 else 0): z = 2.7 + (h - 2.7) * i / 5; mk.lathe([(r + .012, z - .03), (r + .03, z), (r + .012, z + .03)], 0, 0, m, n)
    mk.lathe([(.18, 0), (.18, 1.15)], 0, 0, f, 10); y = r + .22
    if mk.lod < 2:
        for x in (-.22, .22): mk.tube([(x, y, .3), (x, y, h + .9)], .022, M['machine_yellow'], 5)
        for i in range(int(h / .33)): mk.box(-.22, .22, y - .012, y + .012, .4 + i * .33, .425 + i * .33, M['machine_yellow'])
        mk.tube([(r * .8 * math.cos(k * math.tau / 16), r * .8 * math.sin(k * math.tau / 16), h + .95) for k in range(16)], .022, M['machine_yellow'], 5, closed=True); [mk.tube([(r * .8 * math.cos(a), r * .8 * math.sin(a), h + r * .1), (r * .8 * math.cos(a), r * .8 * math.sin(a), h + .95)], .018, M['machine_yellow'], 4) for a in (k * math.tau / 8 for k in range(8))]


@kit
def pallets(mk, M, seed=0):
    """stack of pallets, or a pallet with wrapped boxes"""
    rnd = random.Random(seed); w = M['fence_wood'][0]
    def pal(z):
        for i in range(5 if mk.lod < 2 else 1): y = -.4 + i * .2 if mk.lod < 2 else 0; q = .05 if mk.lod < 2 else .4; mk.box(-.6, .6, y - q, y + q, z + .12, z + .142, w)
        for x in (-.52, 0, .52): mk.box(x - .05, x + .05, -.4, .4, z, z + .12, w)
    if seed % 2: [pal(i * .145) for i in range(3 + seed * 2)]
    else:
        pal(0)
        for i in range(2):
            for j in range(2):
                for k in range(3): mk.box(-.57 + i * .58, -.02 + i * .58, -.38 + j * .39, -.01 + j * .39, .145 + k * .38, .515 + k * .38, M['rafter'], .008)


@kit
def drums(mk, M, seed=0):
    m = [M['cloth'][1], M['cloth'][2], M['container'][3], M['frame'][3]]
    for i, (x, y) in enumerate(((-.32, -.3), (.32, -.28), (-.3, .32), (.33, .34))): mk.lathe([(.28, 0), (.29, .02), (.28, .04), (.28, .29), (.295, .31), (.28, .33), (.28, .57), (.295, .59), (.28, .61), (.28, .86), (.29, .88), (.25, .87)], x, y, m[(seed + i) % 4], 18)


@kit
def ibc(mk, M, seed=0):
    f = M['steel']; mk.box(-.58, .58, -.48, .48, .16, 1.12, M['frame'][0], .06); mk.box(-.6, .6, -.5, .5, 0, .14, M['plastic_dark'])
    for z in (.16, .4, .65, .9, 1.14): mk.tube([(-.6, -.5, z), (.6, -.5, z), (.6, .5, z), (-.6, .5, z)], .012, f, 4, closed=True)
    for i in range(6): x = -.6 + i * .24; [mk.tube([(x, s * .5, .14), (x, s * .5, 1.14)], .012, f, 4) for s in (-1, 1)]
    mk.lathe([(.12, 1.12), (.12, 1.17)], 0, 0, M['plastic_dark'], 12)


@kit
def chainlink(mk, M, L=2.5):
    f = M['steel']; mk.tube([(-L / 2, 0, -.2), (-L / 2, 0, 2.05), (-L / 2, .28, 2.35)], .03, f, 6)
    for z in (.08, 2.0): mk.tube([(-L / 2, 0, z), (L / 2, 0, z)], .014, f, 4)
    for q in (.10, .19, .28): mk.tube([(-L / 2, q, 2.05 + q), (L / 2, q, 2.05 + q)], .006, f, 3)
    if mk.lod == 2: return
    n = 16 if mk.lod == 0 else 7; h = 1.92                              # diagonal wires
    for s in (-1, 1):
        for i in range(-int(n * h / L), n):
            a = i * L / n; b = a + h; z0, z1 = 0.0, h
            if a < 0: z0 = -a; a = 0
            if b > L: z1 = h - (b - L); b = L
            if z1 - z0 > .05: x = lambda u: s * (u - L / 2); mk.tube([(x(a), 0, .08 + z0), (x(b), 0, .08 + z1)], .004, f, 3)


@kit
def gate_post(mk, M):
    mk.box(-.12, .12, -.12, .12, -.2, 2.3, M['steel'], .01); mk.box(-.13, .13, -.13, .13, 1.7, 1.95, M['machine_yellow'])


@kit
def flood_mast(mk, M, h=9.0):
    f = M['steel']; mk.lathe([(.16, 0), (.15, .2), (.07, h)], 0, 0, f, 10); mk.box(-.8, .8, -.05, .05, h - .05, h + .05, f)
    for x in (-.6, 0, .6): mk.prism([(.05, h + .05), (.35, h - .1), (.4, h + .1), (.08, h + .28)], x - .2, x + .2, M['alu_dark'], 'yz'); mk.card((x + .17, .362, h - .07), (x - .17, .362, h - .07), (x - .17, .405, h + .09), (x + .17, .405, h + .09), M['bulb'])


@kit
def pipe_rack(mk, M, L=10.0):
    f = M['steel']; n = max(2, round(L / 3.5))
    for i in range(n + 1):
        x = -L / 2 + L * i / n
        for y in (-.7, .7): mk.box(x - .08, x + .08, y - .08, y + .08, 0, 4.0, f)
        for z in (3.2, 3.95): mk.box(x - .07, x + .07, -.8, .8, z, z + .12, f)
    for y, z, r, m in ((-.5, 3.47, .15, 'tank'), (-.1, 3.43, .11, 'machine_yellow'), (.25, 3.42, .10, 'pipe'), (.55, 3.45, .13, 'tank'), (-.4, 4.24, .17, 'pipe'), (.2, 4.2, .13, 'tank')): mk.tube([(-L / 2 - .3, y, z), (L / 2 + .3, y, z)], r, M[m], 12)


# ======================================================================== seaside
@kit
def sea(mk, M, w=60.0, d=20.0, z=0):
    """gently swelling water with a line of foam at the +Y edge"""
    nx, ny = (60, 26) if mk.lod == 0 else (24, 10); H = lambda x, y: .06 * math.sin(x * .7 + y * .9) + .05 * math.sin(y * 1.7 - x * .25) + .025 * math.sin(x * 2.3)
    vs = [(-w / 2 + w * i / nx, -d / 2 + d * j / ny, z + H(-w / 2 + w * i / nx, -d / 2 + d * j / ny) * min(1, (ny - j) / 4 + .2)) for j in range(ny + 1) for i in range(nx + 1)]
    q = nx + 1; mk.add(vs, [(j * q + i, j * q + i + 1, (j + 1) * q + i + 1, (j + 1) * q + i) for j in range(ny) for i in range(nx)], M['sea'], smooth=True, closed=False)


@kit
def surf(mk, M, w=60.0, amp=1.2, seed=0, z=0.0):
    """ragged band of foam"""
    rnd = random.Random(seed); n = 150 if mk.lod == 0 else 50; f = lambda x: amp * (math.sin(x * .21 + seed) + .4 * math.sin(x * .77 + 2 * seed)); a, b = [], []
    for i in range(n + 1): x = -w / 2 + w * i / n; y = f(x); a.append((x, y - rnd.uniform(.05, .26), z)); b.append((x, y + rnd.uniform(.05, .22), z + .015))
    mk.add(a + b, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], M['foam'], smooth=True, closed=False)


@kit
def sea_wall(mk, M, L=2.0):
    s = M['stone']; mk.box(-L / 2, L / 2, -.22, .22, -1.6, .46, M['wall'][31]); mk.box(-L / 2, L / 2, -.27, .27, .46, .56, s, .012)
    w = M['frame'][0]
    for x in (-L / 2, 0): mk.lathe([(.05, .56), (.03, .62), (.03, 1.05), (.045, 1.1), (.02, 1.15)], x, 0, w, 8)
    for z in (.80, 1.05): mk.tube([(-L / 2, 0, z), (L / 2, 0, z)], .018, w, 5)


@kit
def beach_steps(mk, M, w=3.0, n=7):
    for i in range(n): mk.box(-w / 2, w / 2, .32 * i, .32 * (i + 1), -1.8, -.15 * (i + 1), M['stone'], .01)
    for x in (-w / 2 - .12, w / 2 + .12): mk.box(x - .12, x + .12, 0, .32 * n, -1.8, .1, M['wall'][31])


@kit
def promenade_lamp(mk, M):
    f = M['frame'][0]; mk.lathe([(.16, 0), (.16, .3), (.08, .45), (.05, 3.8), (.07, 3.9)], 0, 0, f, 12)
    for s in (-1, 1): mk.tube([(0, 0, 3.7), (s * .3, 0, 4.0), (s * .55, 0, 3.95)], .025, f, 6); mk.lathe([(.05, -.28), (.17, -.12), (.17, .02), (.05, .12), (.02, .2)], s * .55, 0, M['lamp_glass'], 14, z=3.9)


@kit
def beach_set(mk, M, c=0):
    """thatched or cloth parasol with two sun loungers"""
    if c % 3 == 0:
        mk.tube([(0, 0, -.3), (0, 0, 2.5)], .045, M['fence_wood'][0], 8); n = 18 if mk.lod == 0 else 9
        mk.lathe([(1.45, 1.92), (1.42, 2.02), (.8, 2.42), (.12, 2.78), (.05, 2.9), (.05, 2.7), (.7, 2.3)], 0, 0, M['straw'], n)
        if mk.lod == 0:
            rnd = random.Random(c)
            for k in range(60): a = k * math.tau / 60; r = 1.44; mk.box(r * math.cos(a) - .02, r * math.cos(a) + .02, r * math.sin(a) - .02, r * math.sin(a) + .02, 1.76 + rnd.uniform(-.05, .05), 2.0, M['straw'])
    else:
        mk.tube([(0, 0, -.3), (0, 0, 2.35)], .022, M['frame'][0], 6); n = 16
        for k in range(n): a, b = k * math.tau / n, (k + 1) * math.tau / n; m = M['cloth'][[0, 2, 1][c % 3] if (k // 2) % 2 else 0]; t = [(0, 0, 2.4), (.7 * math.cos(a), .7 * math.sin(a), 2.28), (.7 * math.cos(b), .7 * math.sin(b), 2.28), (1.25 * math.cos(a), 1.25 * math.sin(a), 1.98), (1.25 * math.cos(b), 1.25 * math.sin(b), 1.98)]; mk.add(t, [(0, 1, 2), (1, 3, 4, 2), (2, 1, 0), (2, 4, 3, 1)], m, closed=False)
    for s in (-1, 1): lounger(mk, M, s * .75, .2, 1 + 2 * c)


@kit
def towel_spot(mk, M, c=0, seed=0):
    m = M['cloth'][c % 6]; mk.box(-.45, .45, -.9, .9, 0, .022, m)
    for y in (-.55, 0, .55): mk.box(-.45, .45, y - .07, y + .07, .022, .026, M['cloth'][0] if c % 6 else M['cloth'][1])
    if seed % 2: mk.box(.65, 1.05, .3, .6, 0, .32, M['cloth'][(c + 2) % 6], .04); mk.tube([(.7, .45, .3), (.72, .45, .55), (.98, .45, .55), (1.0, .45, .3)], .014, M['rafter'], 4)
    else: mk.lathe([(.02, .0), (.14, .06), (.19, .17), (.16, .28), (.02, .36)], .75, -.4, M['cloth'][2], 14)


@kit
def lifeguard(mk, M):
    w = M['frame'][0]; r = M['sign'][0]
    for x in (-.8, .8):
        for y in (-.7, .7): mk.tube([(x * 1.25, y * 1.25, -.2), (x, y, 2.2)], .055, w, 6)
    mk.box(-1.0, 1.0, -.9, .9, 2.2, 2.3, M['deck']); [mk.box(x - .04, x + .04, y - .04, y + .04, 2.3, 4.1, w) for x in (-.9, .9) for y in (-.8, .8)]
    for z in (2.75, 3.15): mk.tube([(-.9, .8, z), (-.9, -.8, z), (.9, -.8, z), (.9, .8, z)], .022, w, 5)
    for s in (-1, 1): mk.prism([(s * 1.2, 4.0), (0, 4.6), (0, 4.68), (s * 1.2, 4.08)], -1.1, 1.1, r)
    for x in (-.3, .3): mk.tube([(x, 1.75, 0), (x, .9, 2.3)], .03, w, 5)
    for i in range(6): t = (i + .5) / 6; mk.box(-.3, .3, 1.75 - .85 * t - .03, 1.75 - .85 * t + .03, 2.3 * t - .015, 2.3 * t + .015, w)
    mk.box(-.3, .3, -.5, -.05, 2.72, 2.78, r); mk.box(-.3, .3, -.55, -.5, 2.78, 3.4, r); mk.tube([(.9, -.8, 4.1), (.9, -.8, 5.7)], .02, w, 5); g = [[(.92 + .8 * i / 4, -.8 + .06 * math.sin(i), z) for i in range(5)] for z in (5.1, 5.65)]; _cloth(mk, g, M['cloth'][5])
    n = 16; mk.tube([(-.55 + .26 * math.cos(k * math.tau / n), .86, 2.95 + .26 * math.sin(k * math.tau / n)) for k in range(n)], .055, r, 6, closed=True)


@kit
def beach_bar(mk, M, name='LA OLA'):
    w = M['deck']; t = M['fence_wood'][0]
    mk.box(-3.4, 3.4, -2.6, 2.6, -.4, .16, w); a, b = 2.3, 1.5
    for x in (-a, a):
        for y in (-b, b): mk.tube([(x, y, .1), (x, y, 2.75)], .07, t, 8)
    for q in ((-a, a, b - .1, b + .05), (-a, -a + .1, -b, b), (a - .1, a, -b, b)): mk.box(*q, .16, 1.15, w)
    mk.box(-a - .12, a + .12, b - .2, b + .25, 1.15, 1.21, t, .01); mk.box(-a, a, -b - .05, -b + .05, .16, 2.6, w); mk.card((a - .3, -b + .06, 1.2), (-a + .3, -b + .06, 1.2), (-a + .3, -b + .06, 2.2), (a - .3, -b + .06, 2.2), M['display'][4])
    R = lambda k, z: [(-(a + k), -(b + k), z), (a + k, -(b + k), z), (a + k, b + k, z), (-(a + k), b + k, z)]
    loft(mk, [R(.75, 2.35), R(.78, 2.62), R(-.4, 3.6), R(-1.2, 3.95)], M['straw'], smooth=False)
    mk.box(-1.3, 1.3, b + .62, b + .68, 2.45, 2.95, t, .01); mk.text(name, .36, M['letters'], 0, b + .68, 2.7, .03, 2.3)
    for x in (-1.6, -.55, .55, 1.6): mk.lathe([(.19, .84), (.20, .88), (.17, .90)], x, b + .7, t, 12); mk.tube([(x, b + .7, .16), (x, b + .7, .85)], .028, M['steel'], 6); mk.lathe([(.18, .16), (.17, .185)], x, b + .7, M['steel'], 12)


@kit
def barrel(mk, M):
    w = M['fence_wood'][0]; mk.lathe([(.24, 0), (.31, .25), (.33, .45), (.31, .65), (.24, .90), (.22, .90), (.22, .86)], 0, 0, w, 18)
    for z, r in ((.08, .272), (.27, .322), (.63, .322), (.82, .272)): mk.lathe([(r, z - .02), (r + .004, z + .02)], 0, 0, M['iron'], 18)


@kit
def road_barrier(mk, M):
    """concrete barrier, 2 m"""
    mk.prism([(-.30, 0), (.30, 0), (.30, .08), (.13, .33), (.09, .82), (-.09, .82), (-.13, .33), (-.30, .08)], -1.0, 1.0, M['wall'][29], 'yz')
