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
    """steel frame with a thin round-edged roof, glass at the back and one end, a lit poster at the other, a slatted bench"""
    f, G, S = M['metal_trim'], M['rail_glass'], M['steel']; w = 1.9; near = mk.lod == 0
    for x, y in ((-w, -.61), (w, -.61), (0, -.61), (w, .61)): mk.pad(x - .035, x + .035, y - .035, y + .035, 0, 2.45, .012, f, res=2); mk.box(x - .08, x + .08, y - .08, y + .08, 0, .012, S) if near else None
    mk.pad(-w - .17, w + .17, -.80, .90, 2.45, 2.56, .16, f, .03, 6); mk.pad(-w - .10, w + .10, -.73, .83, 2.425, 2.452, .10, M['ac'], res=5)
    if near: [mk.pad(x - .55, x + .55, -.02, .10, 2.412, 2.427, .02, M['lamp_white'], res=2) for x in (-.9, .9)]
    mk.box(-w + .05, w - .05, -.80, -.72, 2.20, 2.43, M['sign'][2]) if 0 else None
    for a, b in ((-w + .05, -.05), (.05, w - .05)):                      # panes, held by clamps; dots so that nobody walks into them
        mk.box(a, b, -.616, -.604, .22, 2.32, G)
        if near:
            for x in (a - .01, b + .01):
                for z in (.45, 1.25, 2.1): mk.box(x - .035, x + .035, -.628, -.592, z - .03, z + .03, S, .005)
            mk.box(a + .04, b - .04, -.603, -.602, 1.28, 1.31, M['ac'])
    mk.box(w - .006, w + .006, -.56, .56, .22, 2.32, G)
    mk.turned = True
    for i in range(4): y = -.47 + i * .098; mk.box(-w + .35, .85, y, y + .085, .43, .458, M['bench_wood'], .006)
    mk.turned = False
    for x in (-w + .55, .65):
        mk.sweep([(x, -.60, .30), (x, -.45, .37), (x, -.10, .41)], [(-.012, -.025), (.012, -.025), (.012, .025), (-.012, .025)], f, normal=(1, 0, 0)); mk.box(x - .02, x + .02, -.46, -.10, .41, .43, f)
    mk.pad(-w - .12, -w + .12, -.60, .62, .22, 2.30, .05, f, .02, 3); mk.pad(-w - .06, -w + .06, -.40, .42, 0, .24, .02, f, res=2)
    for s in (-1, 1):
        x = -w + s * .123; P = [(x, s * .50 + .01, .34), (x, -s * .50 + .01, .34), (x, -s * .50 + .01, 2.18), (x, s * .50 + .01, 2.18)]; mk.card(*P, M['display'][(k + (s > 0)) % 6])
    if mk.lod < 2: mk.box(.95, 1.45, -.60, -.585, 1.0, 1.75, M['frame'][0], .004); mk.box(.99, 1.41, -.585, -.583, 1.60, 1.71, M['sign'][2])        # the timetable
    if near: [mk.box(1.0 + .21 * (i % 2), 1.18 + .21 * (i % 2), -.585, -.5835, 1.50 - .06 * (i // 2), 1.525 - .06 * (i // 2), M['metal_trim']) for i in range(14)]


@kit
def park_bench(mk, M):
    """the bench of the streets, turned to look towards +Y"""
    from props_kits import bench
    t = type(mk)(mk.lod); bench(t, M); mk.merge(t, (0, 0, 0), math.pi)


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
    """table for four with folding chairs under a parasol"""
    from world_kits import garden_chair
    from street_kits import parasol
    w = M['deck']; near = mk.lod == 0; mk.turned = True; n = 7 if near else 1
    for i in range(n): y = -.42 + .84 * i / n; mk.box(-.78, .78, y + (.004 if near else 0), y + .84 / n - (.004 if near else 0), .715, .74, w, .004)
    for s in (-1, 1): mk.box(-.62, .62, s * .33 - .012, s * .33 + .012, .64, .715, w); mk.turned = False; mk.box(s * .62 - .012, s * .62 + .012, -.33, .33, .64, .715, w); [mk.box(s * .64 - .032, s * .64 + .032, y - .032, y + .032, 0, .715, w, .006) for y in (-.35, .35)]; mk.turned = True
    mk.turned = False
    for i, (x, s) in enumerate(((-.38, -1), (.40, -1), (-.42, 1), (.36, 1))):
        if mk.lod == 2: mk.box(x - .2, x + .2, s * .52, s * .92, .40, .45, w); mk.box(x - .2, x + .2, s * .90, s * .94, .45, .88, w); continue
        t = type(mk)(mk.lod); garden_chair(t, M, M['frame'][3], M['cloth'][c % 5] if i % 2 else None, w); mk.merge(t, (x, s * .74, 0), (0 if s > 0 else math.pi) + (.12, -.1, .06, -.15)[i])
    t = type(mk)(mk.lod); parasol(t, M, r=1.35, c=c % 5, h=2.25); mk.merge(t)


@kit
def bbq(mk, M):
    """kettle barbecue on three legs with an ash pan, wheels and a side board"""
    D = M['plastic_dark']; S = M['chrome']; near = mk.lod == 0; arc = lambda a, b, n, z, k: [(.285 * math.cos(a + (b - a) * i / n), z + k * .285 * math.sin(a + (b - a) * i / n)) for i in range(n + 1)]
    mk.lathe([(.06, .565)] + arc(-1.36, 0, 7, .83, .93), 0, 0, D, 28); mk.lathe([(.292, .828), (.295, .838), (.292, .846)], 0, 0, S, 28); mk.lathe(arc(0, 1.5, 7, .846, .84) + [(.003, 1.086)], 0, 0, D, 28)
    mk.lathe([(.002, 1.115), (.014, 1.12), (.014, 1.084)][::-1], 0, 0, S, 8)
    for q in ([(-.055, 0, 1.075), (-.05, 0, 1.13), (.05, 0, 1.13), (.055, 0, 1.075)], [(.0, .28, .80), (0, .345, .795), (.0, .345, .775)]): mk.tube(q, .010, D, 6)
    for i, a in enumerate((.5, 2.6, 4.7)):
        c, s = math.cos(a), math.sin(a); mk.tube([(.17 * c, .17 * s, .62), (.33 * c, .33 * s, .035 if i else .012)], .012, S, 7)
        if i:
            t = type(mk)(mk.lod); t.tube([(-.016, 0, .075), (.016, 0, .075)], .075, M['rubber'], 16); t.tube([(-.018, 0, .075), (.018, 0, .075)], .035, M['steel'], 8); mk.merge(t, (.355 * c, .355 * s, 0), a)
    mk.lathe([(.13, .50), (.15, .515), (.152, .53), (.02, .505)], 0, 0, S, 18)
    if mk.lod < 2: mk.tube([(.33 * math.cos(2.6), .33 * math.sin(2.6), .075), (.33 * math.cos(4.7), .33 * math.sin(4.7), .075)], .007, S, 5)
    mk.turned = True; [mk.box(.30, .70, -.18 + i * .09, -.10 + i * .09, .80, .818, M['deck'], .004) for i in range(4 if near else 1)] if mk.lod == 0 else mk.box(.30, .70, -.18, .17, .80, .818, M['deck']); mk.turned = False
    for y in (-.13, .12): mk.tube([(.24, y, .74), (.32, y, .79), (.68, y, .79)], .008, S, 5)


@kit
def pool(mk, M, w=6.4, d=3.3):
    """sunk look without a hole: water a hand below a raised stone edge"""
    a, b = w / 2, d / 2; e = .38
    mk.box(-a - .9, a + .9, -b - .9, b + .9, -.1, .05, M['g_drive'])
    for q in ((-a - e, a + e, -b - e, -b), (-a - e, a + e, b, b + e), (-a - e, -a, -b, b), (a, a + e, -b, b)): mk.box(*q, 0, .26, M['stone'], .02)
    mk.box(-a, a, -b, b, .02, .16, M['pool_water'])
    for y in (-.25, .25): mk.tube([(a - .35, y, .1), (a - .35, y, .85), (a - .05, y, 1.0), (a + .3, y, .85), (a + .3, y, .26)], .02, M['chrome'], 6)
    lounger(mk, M, -a + .6, b + 1.0 + .35, 1, math.pi, .05); mk.tube([(.6 + .32 * math.cos(k * math.tau / 14), .3 + .32 * math.sin(k * math.tau / 14), .20) for k in range(14)], .09, M['petal'][1], 7, closed=True)


def cushion(mk, path, w, t, mat, seams=()):
    """soft pad, w wide and t thick, along a path [(y, z)] of its underside; seams: where along it (0..1) it is stitched down"""
    from meshkit import rounded
    near = mk.lod == 0; L = [0.0]
    for a, b in zip(path, path[1:]): L.append(L[-1] + math.dist(a, b))
    U = sorted({u / L[-1] for u in L} | ({0.02, .98} | {q + d for q in seams for d in (-.03, 0, .03)} if near else set())); R = []
    for u in U:
        d = u * L[-1]; i = min(max(sum(q <= d for q in L) - 1, 0), len(path) - 2); f = (d - L[i]) / (L[i + 1] - L[i]); a, b = path[i], path[i + 1]
        v = [0.0, 0.0]                                                   # at a bend: the mean of both directions
        for j in ({i - 1, i} if f < 1e-6 and i else {i, i + 1} if f > 1 - 1e-6 and i + 2 < len(path) else {i}): l = math.dist(path[j], path[j + 1]); v[0] += (path[j + 1][0] - path[j][0]) / l; v[1] += (path[j + 1][1] - path[j][1]) / l
        l = math.hypot(*v); c, s = v[0] / l, v[1] / l; h = t * (.62 if near and (u in (0, 1) or min((abs(u - q) for q in seams), default=1) < 1e-6) else 1); e = .012 if near and u in (0, 1) else 0
        y, z = a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f
        R.append([(x, y - s * (q + h / 2), z + c * (q + h / 2)) for x, q, _ in rounded(w / 2 - e, h / 2, h * .45, 0, 3 if near else 1)])
    mk.skin(R, mat, crease=1.1)


def lounger(mk, M, x, y, seed=0, yaw=0.0, z=0.0):
    """sun lounger with a raised back and a stitched pad"""
    t = type(mk)(mk.lod); f = M['frame'][0] if seed % 2 else M['deck']; c = M['cloth'][[1, 4, 3, 0, 2][seed % 5]]; near = mk.lod == 0
    if seed % 2:                                                         # white tube
        for a in (-.29, .29): t.tube([(a, -.96, .24), (a, -.90, .285), (a, .94, .285)], .018, f, 8)
        t.tube([(-.29, -.96, .24), (.29, -.96, .24)], .018, f, 8)
        for b in (-.72, .62): t.tube([(-.29, b, .285), (-.30, b, .03), (-.27, b, .012), (.27, b, .012), (.30, b, .03), (.29, b, .285)], .016, f, 8)
    else:                                                                # wood, wheels at the head
        for a in (-.305, .275): t.box(a, a + .03, -.96, .95, .235, .305, f, .005)
        for b in (-.82, .60): [t.box(a - .018, a + .018, b - .03, b + .03, 0, .24, f, .004) for a in (-.27, .27)]
        for i in range(12 if near else 0): t.box(-.275, .275, -.93 + i * .11, -.93 + i * .11 + .075, .285, .303, f, .003)
    e = [(.36, .325), (.93, .70)]
    for a in (-.24, .24): t.tube([(a, *e[0]), (a, *e[1])], .013, f, 6); t.tube([(a, .80, .60), (a, .68, .30)], .010, f, 5)
    t.tube([(-.24, *e[1]), (.24, *e[1])], .013, f, 6)
    cushion(t, [(-.95, .31), (.30, .31), (.38, .345), (.93, .72)], .54, .062, c, (.16, .32, .48, .80))
    if near: cushion(t, [(.735, .655), (.905, .772)], .40, .06, M['cloth'][0] if c is not M['cloth'][0] else M['cloth'][1])       # head rest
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
    """rural mailbox with a round top, its door and its flag, on a braced post"""
    m = M['door_col'][num % 6]; W = M['frame'][0]; n = (10, 5, 3)[mk.lod]; near = mk.lod == 0
    mk.box(-.045, .045, -.045, .045, -.2, 1.02, W, .008); mk.box(-.035, .035, -.24, .24, .985, 1.03, W, .006); mk.prism([(.045, .70), (.045, .77), (.19, .985), (.25, .985)], -.02, .02, W, 'yz')
    O = lambda k, y: [(a * k, y, 1.03 + .09 + (b - .09) * k) for a, b in [(-.095, 0), (.095, 0)] + [(.095 * math.cos(i * math.pi / n), .125 + .095 * math.sin(i * math.pi / n)) for i in range(n + 1)]]
    mk.skin([O(1, -.25), O(1, .24)], m, crease=.6); mk.skin([O(1.03, .235), O(1.04, .24), O(1.04, .252), O(.99, .26)], m, crease=.6)
    mk.box(.095, .108, .04, .056, 1.14, 1.33, M['sign'][0], .002); mk.box(.095, .108, .056, .13, 1.27, 1.33, M['sign'][0], .002); mk.tube([(.09, .048, 1.15), (.115, .048, 1.15)], .012, M['steel'], 8)
    if near:
        mk.tube([(-.018, .258, 1.19), (-.018, .282, 1.20), (.018, .282, 1.20), (.018, .258, 1.19)], .005, M['steel'], 5)
        for s in (-1, 1): t = type(mk)(0); t.text(str(num * 7 + 2), .085, M['letters'], 0, 0, 0, .002); mk.merge(t, (s * .0955, -.12, 1.13), -s * math.pi / 2)


@kit
def wheelie(mk, M, c=0):
    """240 l bin on two wheels, its handle at the back (-Y)"""
    from meshkit import rounded
    m = [M['cont_body'], M['igloo'][1], M['cont_lid'][1]][c]; l = M['cont_lid'][[2, 0, 1][c]]; n = (4, 2, 1)[mk.lod]; near = mk.lod == 0
    R = lambda a, b, z, y=0.0, r=.05: rounded(a, b, r, z, n, 0, y)
    mk.skin([R(.205, .215, .03, .03), R(.215, .23, .06, .025), R(.255, .30, .93, 0), R(.258, .303, .94, 0), R(.285, .33, .945, 0), R(.285, .33, .975, 0)], m, crease=.7)
    mk.skin([R(.292, .335, .972, .005), R(.292, .335, .992, .005), R(.270, .31, 1.03, 0), R(.21, .24, 1.052, -.01), R(.10, .12, 1.060, -.02)] if near else [R(.29, .335, .972, .005), R(.29, .335, .992, .005), R(.21, .24, 1.052, -.01)], l, crease=1.0)
    if mk.lod == 2: return
    mk.tube([(-.23, -.30, .955), (-.23, -.385, .985), (.23, -.385, .985), (.23, -.30, .955)], .017, m, 8); [mk.box(x - .035, x + .035, -.37, -.30, .965, 1.02, l, .008) for x in (-.13, .13)]; mk.box(-.12, .12, .325, .36, .985, 1.005, l, .006)
    mk.tube([(-.26, -.235, .10), (.26, -.235, .10)], .012, M['steel'], 6)
    for x in (-.245, .245): mk.tube([(x - .024, -.235, .10), (x + .024, -.235, .10)], .10, M['rubber'], 18); mk.tube([(x - .027, -.235, .10), (x + .027, -.235, .10)], .055, M['plastic_dark'], 10)
    if near:
        for s in (-1, 1): mk.prism([(s * .222 + s * .0, .10), (s * .247, .72), (s * .262, .72), (s * .240, .10)], -.10, -.06, m); mk.prism([(s * .222, .10), (s * .247, .72), (s * .262, .72), (s * .240, .10)], .10, .14, m)
        mk.card((.10, .288, .76), (-.10, .288, .76), (-.10, .296, .86), (.10, .296, .86), M['frame'][0])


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
    """st 0: round bale on its side, 1: small square one with its strings"""
    rnd = random.Random(st + 3); S = M['straw']; near = mk.lod == 0
    def wisps(n, on):
        for _ in range(n if near else 0):
            p, d = on(); a = [rnd.uniform(-1, 1) for _ in range(3)]; l = rnd.uniform(.05, .13); e = tuple(p[i] + d[i] * l * .45 + a[i] * l * .7 for i in range(3)); w = .004
            if e[2] > .005: mk.add([(p[0] - w, p[1], p[2]), (p[0] + w, p[1] + w, p[2]), e], [(0, 1, 2)], S, closed=False, normals=[d] * 3, smooth=True)
    if st:
        n = (5, 2, 1)[mk.lod]
        from meshkit import rounded
        J = [-.65, -.60, -.42, -.27, -.25, -.23, -.08, .08, .23, .25, .27, .42, .60, .65]; J = J if near else [-.65, -.6, .6, .65]
        def ring(x):
            g = .045 if abs(x) > .64 else .012 if abs(x) in (.25,) else 0.0; q = .012 * math.sin(x * 9)
            return [(x, y + rnd.uniform(-.006, .006) * near, .30 + z + rnd.uniform(-.006, .006) * near) for y, z, _ in rounded(.345 - g + q, .30 - g, .07, 0, n)]
        mk.skin([ring(x) for x in J], S, crease=1.1)
        for x in (-.25, .25) if mk.lod < 2 else (): mk.tube([(x, y, .30 + z) for y, z, _ in rounded(.338, .293, .06, 0, 3)], .004, M['clay'], 4, closed=True)
        def on():
            x = rnd.uniform(-.62, .62); k = rnd.randrange(3); return ((x, rnd.uniform(-.33, .33), .60), (0, 0, 1)) if k == 0 else ((x, (k * 2 - 3) * .345, rnd.uniform(.05, .55)), (0, k * 2 - 3, 0))
        wisps(170, on); return
    r = .72; n = (32, 14, 8)[mk.lod]; wob = [1 + rnd.uniform(-.012, .012) * near for _ in range(n)]
    O = lambda x, q: [(x, q * wob[i] * math.cos(i * math.tau / n), r * .985 + q * wob[i] * math.sin(i * math.tau / n)) for i in range(n)]
    mk.skin([O(-.58, .10), O(-.60, .40), O(-.61, .62), O(-.58, .70), O(-.52, r), O(0, r * 1.004), O(.52, r), O(.58, .70), O(.61, .62), O(.60, .40), O(.58, .10)] if mk.lod < 2 else [O(-.6, r), O(.6, r)], S, crease=1.0)
    if near:                                                            # rolled up: a spiral on both ends, net around it
        for s in (-1, 1): mk.tube([(s * (.604 + .010 * (q < .6)), q * math.cos(a), r * .985 + q * math.sin(a)) for a, q in ((i * .42, .06 + .60 * i / 75) for i in range(76))], .010, S, 4)
    def on():
        a = rnd.uniform(0, math.tau)
        if rnd.random() < .5: return (rnd.uniform(-.5, .5), r * math.cos(a), r * .985 + r * math.sin(a)), (0, math.cos(a), math.sin(a))
        q = rnd.uniform(.05, .66); s = rnd.choice([-1, 1]); return (s * .605, q * math.cos(a), r * .985 + q * math.sin(a)), (s, 0, 0)
    wisps(260, on)


@kit
def sheep(mk, M, seed=0):
    """a sheep that grazes or looks up"""
    rnd = random.Random(seed); g = seed % 2; f, W = M['hide'], M['wool']; near = mk.lod == 0; n = (22, 10, 6)[mk.lod]
    B = [(-.52, .60, .05, .06), (-.49, .61, .13, .15), (-.42, .62, .19, .22), (-.28, .625, .235, .255), (-.08, .61, .25, .27), (.12, .60, .245, .265), (.28, .62, .215, .24), (.38, .66, .165, .20), (.46, .72, .12, .145), (.50, .75, .07, .08)]      # y, z, half width, half height
    B = B if near else B[::3] + B[-1:] if mk.lod == 1 else [B[0], B[3], B[6], B[9]]; k = .055 if near else 0

    def ring(j, y, z, a, b):
        return [((a + k * bump(j, i) * min(1, a * 6)) * math.cos(t) * (1 + .06 * math.cos(2 * t)), y + k * .4 * bump(j + 9, i), z + (b + k * bump(j, i) * min(1, a * 6)) * math.sin(t)) for i in range(n) for t in [i * math.tau / n]]
    H = {}
    def bump(j, i): return H.setdefault((j, i % n), rnd.uniform(-.55, .55))
    if near: B = [tuple(p + (q - p) * t for p, q in zip(a, b)) for a, b in zip(B, B[1:]) for t in (0, .5)] + [B[-1]]
    mk.skin([ring(j, *b) for j, b in enumerate(B)], W, crease=2.0)
    A = (0, .44, .74); E = (0, .66, .25) if g else (0, .70, .93); d = [e - a for a, e in zip(A, E)]; m = (12, 8, 5)[mk.lod]      # neck and head
    mk.tube([A, tuple(a + .55 * q for a, q in zip(A, d))], .105 if near else .10, W, 12)
    pitch = -1.05 if g else -.42; c, s = math.cos(pitch), math.sin(pitch); hd = lambda u, v, x: (x, E[1] + u * c - v * s, E[2] + u * s + v * c)      # along the nose, up, across
    HEAD = [(-.13, .0, .055, .060), (-.09, .005, .073, .082), (-.02, .0, .074, .085), (.05, -.012, .058, .066), (.12, -.022, .043, .050), (.165, -.026, .038, .040), (.180, -.028, .020, .022)]
    HEAD = HEAD if near else HEAD[::2]; mk.skin([[hd(u, v + b * math.sin(i * math.tau / m), a * math.cos(i * math.tau / m)) for i in range(m)] for u, v, a, b in HEAD], f, crease=1.6)
    if mk.lod < 2:
        for q in (-1, 1): mk.skin([[hd(-.075 + e * w, .045 + o * .35 - o * o * .9, q * (.06 + o)) for e, w in ((-1, .016), (0, .026), (1, .016), (0, -.010))] for o in (0, .05, .10)] + [[hd(-.075, .045, q * .185)] * 4], f, crease=1.2)          # ears
        if near:
            mk.lathe([(.002, -.02), (.055, -.005), (.045, .03), (.002, .05)], hd(-.09, .09, 0)[0], hd(-.09, .09, 0)[1], W, 10, z=hd(-.09, .09, 0)[2])
            for q in (-1, 1): e = hd(-.005, .028, q * .069); mk.lathe([(.002, -.009), (.010, 0), (.002, .009)], *e[:2], M['petal'][3], 6, z=e[2])
    for i, (x, y) in enumerate(((-.115, -.30), (.115, -.27), (-.11, .25), (.11, .29))):
        b = -.03 if y < 0 else .0; P = [(x, y, .47), (x, y + b, .27), (x, y + b * .4, .07), (x, y + .01, .035)]; r = (.052, .027, .022, .030)
        if mk.lod == 2: mk.box(x - .025, x + .025, y - .025, y + .025, 0, .45, f); continue
        q = 8 if near else 5; mk.skin([[(p[0] + e * math.cos(t), p[1] + e * math.sin(t), p[2]) for t in (o * math.tau / q for o in range(q))] for p, e in zip(P + [(x, y + .015, 0)], r + (.034,))], f, crease=1.0)
        if near: mk.lathe([(.05, .34), (.085, .40), (.095, .50), (.07, .58)], x * .95, y, W, 10)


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
    """200 l steel drums"""
    m = [M['door_col'][1], M['door_col'][0], M['container_steel'] if 'container_steel' in M else M['machine_yellow'], M['frame'][3]]
    for i, (x, y) in enumerate(((-.32, -.3), (.32, -.28), (-.3, .32), (.33, .34))):
        c = m[(seed + i) % 4]; mk.lathe([(.278, 0), (.292, .004), (.292, .016), (.283, .026), (.283, .28), (.294, .295), (.294, .305), (.283, .32), (.283, .56), (.294, .575), (.294, .585), (.283, .60), (.283, .852), (.292, .862), (.292, .874), (.280, .876), (.274, .862), (.004, .860)], x, y, c, 28)
        if mk.lod == 0:
            a = seed + i * 1.7
            for q, r in ((a, .030), (a + math.pi, .018)): mk.lathe([(r * 1.3, .861), (r * 1.3, .866), (r, .868), (r, .878), (r * .3, .879)], x + .20 * math.cos(q), y + .20 * math.sin(q), M['steel'], 10)


@kit
def ibc(mk, M, seed=0):
    """1000 l tank in its cage on a pallet"""
    f = M['steel']; w = M['frame'][0]; near = mk.lod == 0; D = M['plastic_dark']; mk.pad(-.575, .575, -.475, .475, .17, 1.10, .10, w, .05)
    for x0, x1 in ((-.60, -.45), (-.075, .075), (.45, .60)): mk.box(x0, x1, -.5, .5, 0, .11, D)
    mk.box(-.6, .6, -.5, .5, .11, .15, D, .01); r = .010
    if mk.lod == 2: return
    from meshkit import rounded
    for z in (.19, .42, .65, .88, 1.13): mk.tube(rounded(.597, .497, .06, z, 3 if near else 1), r if z != 1.13 else .014, f, 6, closed=True)
    for i in range(8 if near else 4): x = -.50 + i * (1.0 / 7 if near else 1.0 / 3); [mk.tube([(x, s * .497, .15), (x, s * .497, 1.13)], r, f, 6) for s in (-1, 1)]
    for i in range(6 if near else 3): y = -.38 + i * (.76 / 5 if near else .38); [mk.tube([(s * .597, y, .15), (s * .597, y, 1.13)], r, f, 6) for s in (-1, 1)]
    for y in (-.2, .2): mk.tube([(-.59, y, 1.135), (.59, y, 1.135)], .010, f, 6)
    mk.lathe([(.115, 1.09), (.115, 1.12), (.105, 1.145), (.02, 1.15)], 0, 0, D, 18); mk.tube([(0, .46, .235), (0, .56, .235)], .040, D, 12); mk.tube([(0, .56, .235), (0, .60, .235)], .052, M['sign'][0] if 'sign' in M else D, 12)
    if near: mk.box(-.26, .26, .494, .506, .56, .86, M['frame'][0], .003); mk.box(.0, .012, .515, .55, .25, .33, M['door_col'][0], .002)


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
    near = mk.lod == 0
    if c % 3 == 0:
        rnd = random.Random(c); n = (28, 14, 8)[mk.lod]; S = M['straw']; mk.tube([(0, 0, -.3), (0, 0, 2.6)], .045, M['fence_wood'][0], 10)
        ring = lambda r, z, w=0.0: [(r * (1 + w * rnd.uniform(-.5, .5)) * math.cos(i * math.tau / n), r * (1 + w * rnd.uniform(-.5, .5)) * math.sin(i * math.tau / n), z + w * rnd.uniform(-.4, .4)) for i in range(n)]
        w = .06 if near else 0                                           # three coats of thatch, each hangs over the one below
        coats = ((1.46, 1.86, .84, 2.36), (.98, 2.16, .44, 2.66), (.56, 2.48, .06, 2.92)) if mk.lod < 2 else ((1.46, 1.86, .06, 2.92),)
        for r0, z0, r1, z1 in coats: mk.skin([ring(r0 - .10, z0 + .02), ring(r0, z0, w), ring(r0 + .01, z0 + .08, w * .5), ring((r0 + r1) / 2, (z0 + z1) / 2 + .07, w * .3), ring(r1, z1)], S, caps='last', crease=1.2, closed=False)
        if near:
            for k in range(8): a = k * math.tau / 8; mk.tube([(.05 * math.cos(a), .05 * math.sin(a), 2.62), (1.36 * math.cos(a), 1.36 * math.sin(a), 1.90)], .014, M['fence_wood'][0], 5)
            for k in range(150):                                         # loose ends along the rim
                a = k * math.tau / 150 + rnd.uniform(-.02, .02); q, l = 1.45 + rnd.uniform(-.03, .02), rnd.uniform(.06, .20); C, D = math.cos(a), math.sin(a); e = .016
                mk.add([(q * C - e * D, q * D + e * C, 1.90), (q * C + e * D, q * D - e * C, 1.90), ((q + .02) * C, (q + .02) * D, 1.90 - l)], [(0, 1, 2)], S, closed=False)
    else:
        mk.tube([(0, 0, -.3), (0, 0, 2.42)], .020, M['frame'][0], 8); mk.lathe([(.03, 2.40), (.022, 2.44), (.002, 2.48)], 0, 0, M['frame'][0], 8); n = 8; q = 3 if near else 1
        V = (0, .25, .5, .75, 1) if near else (0, .5, 1); P = lambda u, a, d: (1.25 * u * math.cos(a) * d, 1.25 * u * math.sin(a) * d, 2.42 - .46 * u ** 1.6 - (1 - d) * .55 * u)
        for k in range(n):                                               # one gore after the other, drawn in between the ribs
            m = M['cloth'][[0, 2, 1][c % 3] if k % 2 else 0]; A = [(k + j / q) * math.tau / n for j in range(q + 1)]; d = [1 - .055 * math.sin(math.pi * j / q) for j in range(q + 1)]
            row = [P(u, a, e) for u in V for a, e in zip(A, d)]; g = q + 1; fs = [(j * g + i, j * g + i + 1, (j + 1) * g + i + 1, (j + 1) * g + i)[::-1] for j in range(len(V) - 1) for i in range(q)]
            mk.add(row, fs, m, closed=False, crease=.9)
            if mk.lod < 2: rim = row[-g:]; mk.add(rim + [(x, y, z - .11) for x, y, z in rim], [(i, i + 1, g + i + 1, g + i)[::-1] for i in range(q)], m, closed=False)      # valance
            if near: a = k * math.tau / n; mk.tube([P(u, a, 1)[:2] + (P(u, a, 1)[2] - .008,) for u in V], .006, M['frame'][0], 4); mk.tube([(0, 0, 1.98), P(.55, a, 1)], .005, M['frame'][0], 4)
    for s in (-1, 1): lounger(mk, M, s * .75, .2, 1 + 2 * c)


@kit
def towel_spot(mk, M, c=0, seed=0):
    """a towel on the sand with a cool box or a ball"""
    from street_kits import _cloth
    near = mk.lod == 0; nx = (10, 2, 1)[mk.lod]; rnd = random.Random(seed + c * 7); ph = [rnd.uniform(0, 6.28) for _ in range(4)]
    h = lambda x, y: .016 + .010 * math.sin(3.1 * x + 2.2 * y + ph[0]) + .008 * math.sin(7 * y - 2 * x + ph[1]) + (.012 * math.sin(11 * x + ph[2]) if near else 0) * abs(y)
    V = [j / 20 for j in range(21)] if near else [0, .05, .1, .15, .2, .45, .55, .8, .85, .9, .95, 1] if mk.lod == 1 else [0, .5, 1]; ny = len(V) - 1; Y = [-.9 + 1.8 * v for v in V]; g = [[(-.45 + .9 * i / nx + .012 * math.sin(4 * y + ph[3]), y, max(.006, h(-.45 + .9 * i / nx, y))) for i in range(nx + 1)] for y in Y]
    a, b = M['cloth'][c % 6], M['cloth'][0] if c % 6 else M['cloth'][1]
    for j in range(ny): t = (V[j] + V[j + 1]) / 2; _cloth(mk, g[j:j + 2], b if mk.lod < 2 and int(t * 20) in (1, 3, 9, 10, 16, 18) else a)
    if seed % 2:
        m = M['cloth'][(c + 2) % 6]; mk.pad(.65, 1.05, .30, .60, 0, .27, .05, m, .0, 4, top=(-.015, -.015)); mk.pad(.625, 1.075, .275, .625, .272, .33, .06, M['frame'][0], .02, 4)
        mk.tube([(.655, .45, .24), (.625, .45, .36), (.66, .45, .42), (1.04, .45, .42), (1.075, .45, .36), (1.045, .45, .24)], .012, M['frame'][0], 6)
    else:                                                                # beach ball of six gores
        r, n, k = .17, (18, 12, 6)[mk.lod], (10, 6, 4)[mk.lod]
        for q in range(6):
            A = [(q + i / (n // 6)) * math.tau / 6 for i in range(n // 6 + 1)]; w = len(A)
            vs = [(.75 + r * math.sin(t) * math.cos(a), -.4 + r * math.sin(t) * math.sin(a), r - r * math.cos(t)) for t in (math.pi * j / k for j in range(k + 1)) for a in A]; N = [((x - .75) / r, (y + .4) / r, (z - r) / r) for x, y, z in vs]
            mk.add(vs, [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(k) for i in range(w - 1)], [M['cloth'][2], M['frame'][0], M['cloth'][1], M['frame'][0], M['cloth'][5], M['frame'][0]][q], closed=False, normals=N, smooth=True)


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
    """oak barrel with bowed staves, hoops and a bung"""
    w = M['fence_wood'][0]; n = (24, 12, 8)[mk.lod]; R = lambda z: .245 + .080 * (1 - ((z - .45) / .45) ** 2); near = mk.lod == 0
    Z = (0, .06, .16, .30, .45, .60, .74, .84, .90) if near else (0, .2, .45, .7, .90)
    ring = lambda q, z: [(q * math.cos(i * math.tau / n), q * math.sin(i * math.tau / n), z) for i in range(n)]
    mk.skin([ring(R(z), z) for z in Z] + [ring(.225, .90), ring(.222, .865)], w, crease=.5)
    for z in (.045, .16, .29, .61, .74, .855):
        h = .020 if abs(z - .45) < .3 else .024; mk.skin([ring(R(z - h) - .004, z - h), ring(R(z - h) + .005, z - h), ring(R(z + h) + .005, z + h), ring(R(z + h) - .004, z + h)], M['iron'], caps=False, closed=False)
    if near: mk.tube([(0, .315, .45), (0, .337, .45)], .025, M['bark_world']['oak'], 10)


@kit
def road_barrier(mk, M):
    """concrete barrier, 2 m, with its joints, lifting slots and a reflector"""
    c = M['wall'][29]; near = mk.lod == 0; e = .025 if near else 0
    P = lambda i: [(-.30 + i, .0), (.30 - i, 0), (.30 - i, .075), (.285 - i, .09), (.145 - i, .31), (.13 - i, .35), (.095 - i, .80 - i), (.08 - i, .82 - i), (-.08 + i, .82 - i), (-.095 + i, .80 - i), (-.13 + i, .35), (-.145 + i, .31), (-.285 + i, .09), (-.30 + i, .075)]
    X = [(-1.0, e), (-1.0 + e, 0), (1.0 - e, 0), (1.0, e)] if near else [(-1.0, 0), (1.0, 0)]
    mk.skin([[(x, y, z) for y, z in P(i)] for x, i in X], c, crease=.3)
    if mk.lod < 2:
        for x in (-.55, .55): mk.box(x - .13, x + .13, -.302, .302, .0, .055, M['cont_hole'])
        for s in (-1, 1): mk.box(-.04, .04, s * .10, s * .125, .66, .72, M['lamp_amber'], .006)
        for x in (-1.0, 1.0): mk.box(x - .004, x + .004, -.02, .02, .12, .70, M['steel'])
