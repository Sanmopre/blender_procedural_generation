"""Everyday clutter: bicycles, scooters, deliveries, building work, overhead wires, posters and graffiti. scripts/clutter.py and
scripts/facade.py say where it goes. Origin on the ground (wires: at the fixing height; paint and paper: on the wall, bottom centre).
Two-wheelers point to +X; what leans on a wall or faces the street looks to +Y."""
import math, os, random, sys
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import clutter_atlas as atlas
from vehicle_kits import loft

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def lean(mk, start, a):
    """tips what was added since vertex `start` over by angle a around the X axis (to -Y)"""
    c, s = math.cos(a), math.sin(a)
    mk.v[start:] = [(x, y * c - z * s, y * s + z * c) for x, y, z in mk.v[start:]]


def ring(r, x, z, n, y=0.0):
    return [(x + r * math.cos(k * math.tau / n), y, z + r * math.sin(k * math.tau / n)) for k in range(n)]


def picture(mk, M, name, x=0.0, y=0.0, z=0.0, s=1.0, tilt=0.0):
    """a cell of the atlas, bottom centre at (x, z), seen from +Y"""
    w, h = atlas.size(name); w, h = w * s / 2, h * s; c, q = math.cos(tilt), math.sin(tilt)
    P = lambda u, v: (x + u * c - v * q, y, z + u * q + v * c)
    mk.card(P(w, 0), P(-w, 0), P(-w, h), P(w, h), M[atlas.CELL[name][0]], atlas.uv(name))


# ======================================================================== two wheels
@kit
def bicycle(mk, M, st='city', c=0, basket=0, tip=0.0):
    """st: city (low frame, mudguards), sport (straight bars, no mudguards). tip: how far it leans over to -Y (radians)"""
    f = M['bike'][c % len(M['bike'])]; k, s, b = M['rubber'], M['steel'], M['plastic_dark']; start = len(mk.v)
    R = .335; A, F, B = (-.52, R), (.55, R), (-.07, .285); seat, top, low = (-.24, .74), (.345, .87), (.385, .73)
    T = lambda pts, r, m, n=8, y=0.0: mk.tube([(x, y, z) for x, z in pts], r, m, n)
    n = (30, 16, 9)[mk.lod]
    for x, z in (A, F):
        mk.tube(ring(R - .018, x, z, n), .018 if st == 'city' else .022, k, 7, closed=True)
        if mk.lod < 2:
            mk.tube(ring(R - .045, x, z, n), .010, s, 5, closed=True); mk.lathe([(.016, -.05), (.024, -.03), (.012, -.022), (.012, .022), (.024, .03), (.016, .05)], x, 0, s, 10, z=z, axis='y')
        for i in range((26, 9, 0)[mk.lod]):
            a = i * math.tau / (26 if mk.lod == 0 else 9); e = .022 if i % 2 else -.022; o = a + (.35 if i % 4 < 2 else -.35)
            mk.tube([(x + .02 * math.cos(o), e, z + .02 * math.sin(o)), (x + (R - .048) * math.cos(a), 0, z + (R - .048) * math.sin(a))], .0014, s, 3)
    # frame
    if st == 'city': T([(-.20, .52), (0, .47), (.2, .56), low], .017, f); T([B, (.05, .34), (.24, .52), (.375, .69)], .019, f)
    else: T([(-.225, .70), (.35, .83)], .017, f); T([B, low], .021, f)
    T([B, seat], .017, f); T([low, top], .021, f, 10); T([(-.24, .74), (-.275, .90)], .013, s)
    for y in (-.045, .045):
        mk.tube([(B[0], y * .6, B[1]), (A[0], y * 1.15, A[1])], .010, f, 6); mk.tube([(-.212, y * .4, .64), (A[0], y * 1.15, A[1])], .009, f, 6)
        mk.tube([(low[0], y * .5, low[1] - .01), (.43, y * 1.1, .60), (F[0], y * 1.2, F[1])], .011, f, 6)
    # saddle, bars
    loft(mk, [[(x, w * math.cos(q * math.tau / 8), .915 + h * math.sin(q * math.tau / 8)) for q in range(8)] for x, w, h in ((-.41, .05, .016), (-.38, .085, .028), (-.31, .080, .030), (-.22, .040, .026), (-.13, .024, .020), (-.10, .012, .012))], b)
    if st == 'city':
        T([top, (.325, .98)], .013, s); mk.tube([(.10, -.27, .98), (.22, -.27, 1.0), (.33, -.18, 1.0), (.34, 0, .985), (.33, .18, 1.0), (.22, .27, 1.0), (.10, .27, .98)], .011, s, 8)
        for y in (-.27, .27): mk.tube([(.08, y, .977), (.20, y, .997)], .016, b, 8)
    else:
        T([top, (.33, .93), (.40, .95)], .014, b); mk.tube([(.37, -.31, .955), (.40, -.10, .95), (.40, .10, .95), (.37, .31, .955)], .013, b, 8)
        for y in (-1, 1): mk.tube([(.367, y * .20, .953), (.37, y * .32, .957)], .017, b, 8)
    if mk.lod < 2:                                                      # cranks, chain, mudguards, rack, lights
        mk.lathe([(.088, -.006), (.092, 0), (.088, .006)], B[0], -.055, s, 18, z=B[1], axis='y'); mk.lathe([(.035, -.006), (.035, .006)], A[0], -.055, s, 10, z=A[1], axis='y')
        for sg, a in ((-1, .6), (1, .6 + math.pi)):
            e = (B[0] + .165 * math.cos(a), B[1] + .165 * math.sin(a)); mk.tube([(B[0], sg * .07, B[1]), (e[0], sg * .08, e[1])], .009, s, 5); mk.box(e[0] - .045, e[0] + .045, sg * .09, sg * .17, e[1] - .012, e[1] + .012, b)
        for q in (1, -1): mk.tube([(B[0], -.055, B[1] + q * .088), (A[0], -.055, A[1] + q * .035)], .004, M['alu_dark'], 3)
        if st == 'city':
            for (x, z), a0, a1 in ((A, .15, 2.9), (F, .75, 3.1)):
                P = [(x + (R + .02) * math.cos(a0 + (a1 - a0) * i / 9), z + (R + .02) * math.sin(a0 + (a1 - a0) * i / 9)) for i in range(10)]
                g = [(px, y, pz + dz) for px, pz in P for y, dz in ((-.026, -.008), (0, 0), (.026, -.008))]; fs = [(i * 3 + j, i * 3 + j + 1, i * 3 + j + 4, i * 3 + j + 3) for i in range(9) for j in range(2)]
                mk.add(g, fs + [tuple(reversed(q)) for q in fs], f, closed=False)
            for y in (-.055, .055): mk.tube([(-.24, y * .3, .69), (-.34, y, .72), (-.70, y, .72)], .006, s, 5); mk.tube([(-.62, y, .72), (A[0], y, A[1])], .005, s, 4)
            for x in (-.42, -.54, -.68): mk.tube([(x, -.055, .72), (x, .055, .72)], .005, s, 4)
            mk.tube([(-.10, -.03, .28), (-.17, -.17, .012)], .009, s, 5)
        mk.box(-.725, -.705, -.03, .03, .64, .69, M['lamp_red']) if st == 'city' else mk.box(-.285, -.265, -.02, .02, .80, .84, M['lamp_red'])
        mk.lathe([(.012, 0), (.030, .03), (.030, .05)], .405, 0, M['lamp_white'], 10, z=.80)
    if mk.lod == 0:
        for y in (-.1, .1): mk.tube([(.36, y, .99 if st == 'city' else .95), (.46, y * .8, .86), (.40, y * .3, .74), (.30, 0, .64)], .0028, M['cable'], 4)
        mk.tube([(.02, .035, .40), (-.16, .06, .44), (-.24, .05, .60), (-.20, -.05, .62), (-.05, -.05, .46), (.02, .035, .40)], .009, M['cloth'][(c + 1) % 6], 6)      # the lock, coiled on the frame
    if basket:
        x0, x1, w, z0, z1 = .42, .68, .17, .78, 1.0; m = M['rafter'] if basket == 1 else s
        for i in range((9, 4, 1)[mk.lod]):
            z = z0 + (z1 - z0) * i / 8 if mk.lod == 0 else z0 + (z1 - z0) * i / 3; q = .84 + .16 * (z - z0) / (z1 - z0); xm = (x0 + x1) / 2; hx = (x1 - x0) / 2
            mk.tube([(xm - hx * q, -w * q, z), (xm + hx * q, -w * q, z), (xm + hx * q, w * q, z), (xm - hx * q, w * q, z)], .008 if basket == 1 else .004, m, 4, closed=True)
        mk.box(x0 + .02, x1 - .02, -w * .84, w * .84, z0 - .01, z0 + .004, m)
        for i in range((14, 0, 0)[mk.lod]):
            u = -w + 2 * w * (i % 7) / 6; x = (x0 + .02, x1 - .02)[i // 7]; mk.tube([(x, u * .84, z0), (x + (.02 if i > 6 else -.02), u, z1)], .004, m, 4)
        if basket == 1 and mk.lod < 2: mk.box(x0 + .05, x1 - .06, -.10, .08, z0 + .01, z1 + .05, M['cloth'][c % 6], .03)
    lean(mk, start, tip)


@kit
def kick_scooter(mk, M, c=0):
    """electric scooter on its stand"""
    m = [M['cloth'][5], M['machine_yellow'], M['lamp_white'], M['cloth'][1]][c % 4]; b, s = M['plastic_dark'], M['alu_dark']; start = len(mk.v)
    for x in (-.46, .48): mk.lathe([(.075, -.028), (.108, -.018), (.112, 0), (.108, .018), (.075, .028)], x, 0, M['rubber'], 18, z=.112, axis='y'); mk.lathe([(.05, -.032), (.05, .032)], x, 0, s, 12, z=.112, axis='y')
    mk.box(-.38, .24, -.085, .085, .10, .155, b, .012); mk.box(-.36, .22, -.07, .07, .153, .160, M['rubber'], .003); mk.box(-.30, .16, -.088, .088, .115, .135, m, .003)
    mk.tube([(.22, 0, .13), (.36, 0, .17), (.42, 0, .30)], .034, m, 10); mk.tube([(.42, 0, .27), (.33, 0, 1.12)], .024, m, 10); mk.tube([(.425, 0, .24), (.49, 0, .20), (.48, 0, .112)], .02, b, 8)
    mk.tube([(.33, -.24, 1.12), (.33, .24, 1.12)], .013, b, 8); mk.box(.30, .37, -.05, .05, 1.10, 1.145, b, .01)
    for y in (-1, 1): mk.tube([(.33, y * .13, 1.12), (.33, y * .245, 1.12)], .018, M['rubber'], 8)
    if mk.lod < 2:
        mk.box(-.60, -.40, -.036, .036, .215, .228, b, .005); mk.box(-.605, -.59, -.03, .03, .19, .222, M['lamp_red']); mk.lathe([(.022, 0), (.028, .02), (.026, .035)], .375, 0, M['lamp_white'], 10, z=1.02)
        mk.tube([(-.05, .06, .11), (-.09, .17, .012)], .009, s, 5); mk.tube([(.31, .16, 1.12), (.40, .10, 1.0), (.43, .03, .80)], .004, M['cable'], 4)
        mk.box(.355, .362, -.03, .03, .62, .82, M['letters'])
    lean(mk, start, -.10)


@kit
def moped(mk, M, c=0, case=0, screen=0):
    """step-through motor scooter on its stand, 1.8 m long"""
    p, b, s = M['paint_car'][c], M['plastic_dark'], M['steel']; n = (14, 10, 6)[mk.lod]
    oval = lambda x, z, w, h, e=2.6: [(x, w * math.copysign(abs(math.cos(a)) ** (2 / e), math.cos(a)), z + h * math.copysign(abs(math.sin(a)) ** (2 / e), math.sin(a))) for a in ((k + .5) * math.tau / n for k in range(n))]
    for x in (-.60, .64):
        mk.lathe([(.13, -.05), (.215, -.048), (.236, -.022), (.236, .022), (.215, .048), (.13, .05)], x, 0, M['rubber'], 24, z=.236, axis='y'); mk.lathe([(.128, -.052), (.05, -.060), (.05, .060), (.128, .052)], x, 0, s, 14, z=.236, axis='y')
    # rear body, seat, floor
    loft(mk, [oval(x, z, w, h) for x, z, w, h in ((-.93, .66, .05, .035), (-.86, .64, .12, .075), (-.70, .60, .165, .125), (-.48, .55, .18, .19), (-.28, .50, .165, .23), (-.17, .46, .13, .20), (-.13, .44, .09, .16))], p)
    loft(mk, [oval(x, z, w, h, 2.2) for x, z, w, h in ((-.90, .775, .06, .02), (-.82, .785, .13, .045), (-.60, .775, .155, .055), (-.42, .745, .16, .055), (-.24, .735, .13, .05), (-.15, .715, .06, .03))], b)
    mk.box(-.22, .36, -.17, .17, .235, .30, p, .025); mk.box(-.16, .33, -.145, .145, .298, .308, M['rubber'], .004)
    # leg shield: a bent plate, then the steering head
    H = [(.34, .27, .17), (.385, .40, .20), (.40, .55, .215), (.385, .70, .20), (.35, .84, .15), (.325, .90, .09)]
    sec = lambda x, z, w: [(x + .075 * (1 - (q / 5) ** 2), w * q / 5, z) for q in range(-5, 6)] + [(x + .03 - .045 * (q / 5) ** 2, w * .96 * q / 5, z) for q in range(5, -6, -1)]
    loft(mk, [sec(*q) for q in H], p); mk.box(.30, .345, -.13, .13, .50, .74, b, .02)
    loft(mk, [oval(x, z, w, h) for x, z, w, h in ((.26, .955, .05, .04), (.31, .96, .11, .06), (.39, .955, .10, .062), (.44, .95, .07, .05))], p)
    mk.tube([(.60, 0, .30), (.40, 0, .86)], .03, s, 8)
    for y in (-1, 1): mk.tube([(.34, y * .08, .97), (.31, y * .20, .985), (.25, y * .32, .975)], .013, b, 7); mk.tube([(.285, y * .24, .982), (.235, y * .35, .972)], .019, M['rubber'], 8)
    loft(mk, [[(.64 + r * math.cos(a), y, .236 + r * math.sin(a)) for y, r in ((-.075, .20), (-.07, .265), (0, .285), (.07, .265), (.075, .20), (.06, .20), (.055, .25), (0, .268), (-.055, .25), (-.06, .20))] for a in (.35 + 2.3 * i / 8 for i in range(9))], p)      # front mudguard
    mk.lathe([(.052, 0), (.058, .012), (.05, .02)], .445, -.0, M['lamp_white'], 14, z=.95) if mk.lod == 2 else loft(mk, [[(.43 + d, r * math.cos(a), .952 + r * .8 * math.sin(a)) for a in (k * math.tau / 14 for k in range(14))] for d, r in ((0, .058), (.02, .056), (.034, .036))], M['lamp_white'])
    if mk.lod < 2:
        mk.box(-.955, -.90, -.075, .075, .645, .70, M['lamp_red'], .012); mk.box(-.93, -.915, -.10, .10, .36, .52, M['letters'], .003); mk.tube([(-.92, 0, .60), (-.92, 0, .50)], .012, b, 5)
        for y in (-1, 1):
            mk.tube([(.31, y * .15, .985), (.30, y * .20, 1.12), (.29, y * .25, 1.17)], .006, b, 5); mk.lathe([(.045, -.008), (.058, 0), (.05, .010)], .28, y * .27, b, 12, z=1.20, axis='y') if mk.lod else mk.box(.27, .29, y * .27 - .065, y * .27 + .065, 1.16, 1.25, b, .012)
            mk.box(.40, .425, y * .19 - .03, y * .19 + .03, .74, .775, M['cont_lid'][0], .006); mk.box(-.905, -.875, y * .12 - .025, y * .12 + .025, .655, .69, M['cont_lid'][0], .006)
        mk.tube([(-.20, -.12, .24), (-.40, -.15, .23), (-.52, -.16, .26)], .02, s, 7); mk.tube([(-.50, -.165, .26), (-.86, -.165, .33)], .048, M['alu_dark'], 10)
        mk.box(-.62, -.24, .08, .15, .17, .33, M['alu_dark'], .02); mk.tube([(-.82, .10, .56), (-.63, .12, .26)], .022, s, 7)
        for y in (-1, 1): mk.tube([(-.22, y * .06, .24), (-.28, y * .15, .012), (-.36, y * .15, .012)], .012, M['alu_dark'], 5)
        mk.tube([(-.80, -.10, .70), (-.92, -.10, .80), (-.98, 0, .81), (-.92, .10, .80), (-.80, .10, .70)], .011, s, 6)
    if case: mk.box(-1.08, -.76, -.20, .20, .822, 1.12, b if case == 1 else p, .05); mk.box(-1.085, -.755, -.205, .205, .99, 1.005, s)
    if screen and mk.lod < 2:
        g = [(.36 - .16 * v, (.20 - .05 * v) * u, .98 + .36 * v) for v in (0, .5, 1) for u in (-1, -.5, .5, 1)]; g = [(x + .05 * (1 - abs(y) * 4), y, z) for x, y, z in g]
        fs = [(j * 4 + i, j * 4 + i + 1, j * 4 + i + 5, j * 4 + i + 4) for j in range(2) for i in range(3)]; mk.add(g, fs + [tuple(reversed(q)) for q in fs], M['rail_glass'], closed=False)


# ======================================================================== deliveries
def cardbox(mk, M, x, y, z, a, b, h, yaw=0.0):
    t = type(mk)(mk.lod); t.box(-a / 2, a / 2, -b / 2, b / 2, 0, h, M['cardboard'], .006)
    if mk.lod < 2:
        for q in ((-a / 2 - .001, a / 2 + .001, -.026, .026, h - .09, h + .001), (-a / 2 - .001, a / 2 + .001, -.026, .026, -.0, .06)): t.box(*q, M['tape'])
        t.card((a * .38, b / 2 + .002, h * .3), (a * .05, b / 2 + .002, h * .3), (a * .05, b / 2 + .002, h * .62), (a * .38, b / 2 + .002, h * .62), M['letters'], (0, 0, .1, .1))
    mk.merge(t, (x, y, z), yaw)


@kit
def parcels(mk, M, seed=0):
    """boxes just unloaded: a stack with a few beside it. Back at y 0, about 1.3 x 0.8 m"""
    rnd = random.Random(seed); z = 0.0
    for i in range(3 + seed % 2):
        a, b, h = rnd.uniform(.42, .60) - .05 * i, rnd.uniform(.36, .46) - .03 * i, rnd.uniform(.24, .40); cardbox(mk, M, -.30 + rnd.uniform(-.02, .02), .30 + rnd.uniform(-.01, .02), z, a, b, h, rnd.uniform(-.09, .09)); z += h + .001
    a, h = rnd.uniform(.40, .50), rnd.uniform(.26, .38); cardbox(mk, M, .34, .32, 0, a, .38, h, rnd.uniform(-.25, .25)); cardbox(mk, M, .33, .31, h + .001, .34, .28, .2, rnd.uniform(-.5, .5))
    if seed % 3 == 0: cardbox(mk, M, .28, .72, 0, .36, .26, .16, rnd.uniform(-.6, .6))


@kit
def bottle_crates(mk, M, seed=0, c=0):
    """stacked drinks crates, bottles in the top ones. Back at y 0"""
    rnd = random.Random(seed); m = [M['cloth'][2], M['machine_yellow'], M['cloth'][1], M['cloth'][5]][c % 4]; g = M['bottle']
    a, b, h, t = .40, .30, .26, .014

    def crate(x, y, z, yaw, full):
        k = type(mk)(mk.lod)
        if mk.lod == 2: k.box(-a / 2, a / 2, -b / 2, b / 2, 0, h, m)
        else:
            k.box(-a / 2, a / 2, -b / 2, b / 2, 0, .015, m)
            for s in (-1, 1):
                for z0, z1 in ((0, .10), (.12, .165), (.215, h)):
                    k.box(-a / 2, a / 2, s * b / 2, s * (b / 2 - t), z0, z1, m); k.box(s * a / 2, s * (a / 2 - t), -b / 2, b / 2, z0, z1, m)
                for u in (-a / 2 + .03, 0, a / 2 - .03): k.box(u - .03, u + .03, s * b / 2, s * (b / 2 - t), 0, h, m)
                for v in (-b / 2 + .03, b / 2 - .03): k.box(s * a / 2, s * (a / 2 - t), v - .03, v + .03, 0, h, m)
            if full:
                for i in range(6):
                    for j in range(4):
                        if rnd.random() < .85 and (mk.lod == 0 or (i + j) % 2): k.lathe([(.028, .016), (.029, .15), (.022, .19), (.012, .215), (.012, .245), (.015, .25)], -a / 2 + .045 + i * .062, -b / 2 + .05 + j * .066, g, 8 if mk.lod == 0 else 4)
        mk.merge(k, (x, y, z), yaw)
    for i, n in enumerate((rnd.randint(3, 5), rnd.randint(1, 4), rnd.randint(0, 2))):
        for j in range(n): crate(-.44 + i * .44 + rnd.uniform(-.006, .006), .17 + rnd.uniform(0, .012), j * (h + .002), rnd.uniform(-.03, .03), j == n - 1)


@kit
def kegs(mk, M, seed=0):
    """beer kegs waiting for the lorry"""
    P = [(.205, 0), (.205, .05), (.19, .07), (.20, .10), (.205, .26), (.215, .275), (.205, .29), (.20, .45), (.19, .48), (.205, .50), (.205, .56), (.185, .56), (.185, .49), (.05, .49)]
    at = [(-.44, .22, 0), (0, .22, 0), (.44, .24, 0), (-.22, .22, .562), (.22, .23, .562)][:3 + seed % 3]
    for i, (x, y, z) in enumerate(at):
        mk.lathe(P, x, y, M['keg'], 20, z=z); mk.lathe([(.206, .33), (.2065, .335), (.2065, .42), (.206, .425)], x, y, [M['cloth'][2], M['cloth'][5]][seed % 2], 20, z=z)
        if mk.lod == 0: mk.lathe([(.035, .49), (.035, .52), (.02, .53)], x, y, M['alu_dark'], 10, z=z)


@kit
def gas_bottles(mk, M, seed=0):
    """orange butane bottles at a door"""
    for i, (x, y) in enumerate(((-.17, .17), (.16, .18), (.0, .47))[:2 + seed % 2]):
        mk.lathe([(.12, 0), (.14, .01), (.14, .05), (.152, .08), (.155, .36), (.13, .43), (.06, .465), (.05, .48)], x, y, M['butane'], 20)
        for k in range(3): a = k * math.tau / 3 + seed; mk.tube([(x + .10 * math.cos(a), y + .10 * math.sin(a), .44), (x + .10 * math.cos(a), y + .10 * math.sin(a), .55)], .009, M['butane'], 5)
        mk.tube([(x + .10 * math.cos(q * math.tau / 14), y + .10 * math.sin(q * math.tau / 14), .555) for q in range(14)], .010, M['butane'], 6, closed=True); mk.lathe([(.025, .47), (.025, .52), (.012, .53)], x, y, M['brass'], 8)


# ======================================================================== work in the street
def heap(mk, m, r, h, seed, sx=1.0, z=0.0, x=0.0, y=0.0):
    """mound of loose material"""
    rnd = random.Random(seed); n, k = ((26, 9), (14, 5), (8, 3))[mk.lod]; ph = [rnd.uniform(0, 6.28) for _ in range(6)]
    vs = []
    for j in range(k + 1):
        t = j / k
        for i in range(n):
            a = i * math.tau / n; q = r * t * (1 + .12 * math.sin(3 * a + ph[0]) + .07 * math.sin(5 * a + ph[1])); bump = .06 * h * math.sin(7 * a + ph[2] + 5 * t) * math.sin(3.1 * t * math.pi) + rnd.uniform(-.025, .025) * h * (0 < j < k)
            vs.append((x + q * math.cos(a) * sx, y + q * math.sin(a), z + h * (1 - t) ** 1.25 * (1 - .25 * (1 - t) ** 4) + bump if j < k else z - .02))
    mk.add(vs, [(j * n + i, (j + 1) * n + i, (j + 1) * n + (i + 1) % n, j * n + (i + 1) % n) for j in range(k) for i in range(n)], m, smooth=True, closed=False)


@kit
def sand_heap(mk, M, st=0, r=.75, seed=0):
    m = [M['g_sand'], M['g_gravel'], M['dirt']][st]; heap(mk, m, r, r * .62, seed)
    if mk.lod == 0 and st:
        rnd = random.Random(seed)
        for _ in range(26): a, d, s = rnd.uniform(0, 6.28), r * rnd.uniform(.75, 1.12), rnd.uniform(.015, .045); mk.box(d * math.cos(a) - s, d * math.cos(a) + s, d * math.sin(a) - s, d * math.sin(a) + s, 0, s * 1.3, M['concrete'], s * .4)


@kit
def works_fence(mk, M, L=2.0, st=0, lamp=0):
    """barrier around roadworks: 0 yellow steel, 1 red and white plastic boards"""
    a = L / 2 - .03
    if st == 0:
        m = M['machine_yellow']; mk.tube([(-a, 0, .16), (-a, 0, 1.0), (-a + .06, 0, 1.06), (a - .06, 0, 1.06), (a, 0, 1.0), (a, 0, .16)], .019, m, 8); mk.tube([(-a, 0, .20), (a, 0, .20)], .015, m, 6)
        n = round(L / (.115 if mk.lod == 0 else .23))
        for i in range(1, n) if mk.lod < 2 else (): x = -a + 2 * a * i / n; mk.tube([(x, 0, .20), (x, 0, 1.06)], .0065, m, 5)
        for x in (-a + .22, a - .22): mk.tube([(x, 0, .20), (x, -.02, .06), (x, -.24, .012)], .014, m, 5); mk.tube([(x, -.02, .06), (x, .24, .012)], .014, m, 5)
        if mk.lod == 0: mk.box(-.24, .24, -.024, -.018, .62, .86, M['letters'], .002)
    else:
        for x in (-a + .04, a - .04): mk.box(x - .02, x + .02, -.02, .02, .06, 1.06, M['letters']); mk.box(x - .11, x + .11, -.22, .22, 0, .09, M['rubber'], .02)
        for z in (.80, .42):
            n = 8
            for i in range(n): mk.box(-a + 2 * a * i / n, -a + 2 * a * (i + 1) / n, -.034, -.021, z, z + .20, M['works_red'] if i % 2 == 0 else M['letters'])
            for i in range(n): mk.box(-a + 2 * a * i / n, -a + 2 * a * (i + 1) / n, .021, .034, z, z + .20, M['works_red'] if i % 2 else M['letters'])
    if lamp:
        x = -a + .06; mk.box(x - .06, x + .06, -.03, .03, 1.07, 1.17, M['machine_yellow'], .01); mk.lathe([(.065, -.035), (.07, 0), (.065, .035)], x, 0, M['signal'][1], 14, z=1.23, axis='y')


@kit
def cone(mk, M, tip=0):
    b = len(mk.v); mk.box(-.19, .19, -.19, .19, 0, .035, M['rubber'], .012)
    r = lambda z: .13 - .105 * (z - .035) / .67
    for z0, z1, m in ((.035, .28, 'works_red'), (.28, .42, 'letters'), (.42, .54, 'works_red'), (.54, .62, 'letters'), (.62, .705, 'works_red')): mk.lathe([(r(z0), z0), (r(z1), z1)], 0, 0, M[m], 18)
    if tip:                                                             # knocked over
        mk.v[b:] = [(x, z + .02, .19 - y) for x, y, z in mk.v[b:]]


@kit
def works_sign(mk, M, n='works', h=.55):
    """sign on a folding stand, looking to +Y"""
    s = M['alu_dark']; w, q = atlas.size(n)
    for x in (-.26, .26): mk.tube([(x, .30, .012), (x * .8, .02, h + q * .5), (x, -.34, .012)], .013, s, 5)
    mk.tube([(-.26, .30, .02), (.26, .30, .02)], .010, s, 4); picture(mk, M, n, 0, .055, h - .12); b = type(mk)(mk.lod); picture(b, M, n, 0, 0, h - .12); mk.add([(x, .050, z) for x, y, z in b.v], [(3, 2, 1, 0)], M['signs_back'], uvs=[(u, v) for u, v in b.uv[0]], closed=False)
    mk.box(-.25, .25, -.27, -.05, .012, .10, M['cloth'][3], .04) if mk.lod < 2 else None        # sandbag


@kit
def trench(mk, M, L=2.4, w=.8, d=.75):
    """open pit in the pavement with a pipe at the bottom. prep_site.py cuts the hole in the ground"""
    a, b = L / 2, w / 2; rnd = random.Random(int(L * 100)); n = 14 if mk.lod == 0 else 5
    edge = [(-a + 2 * a * i / n, -b) for i in range(n)] + [(a, -b + 2 * b * i / 5) for i in range(5)] + [(a - 2 * a * i / n, b) for i in range(n)] + [(-a, b - 2 * b * i / 5) for i in range(5)]
    N = len(edge); wob = [[1 - (.02 + .10 * k * rnd.uniform(.4, 1)) * (k > 0) for _ in edge] for k in range(4)]
    for k, (z0, z1, m) in enumerate(((.0, -.09, M['concrete']), (-.09, -.24, M['g_gravel']), (-.24, -d, M['dirt']))):
        P = lambda k, z: [(x * (1 - (1 - wob[k][i]) * .35), y * wob[k][i], z + (rnd.uniform(-.02, .02) if 0 < k < 3 else 0)) for i, (x, y) in enumerate(edge)]
        r = random.Random(k); top = P(k, z0); bot = P(k + 1, z1)
        mk.add(top + bot, [(i, (i + 1) % N, N + (i + 1) % N, N + i) for i in range(N)], m, closed=False)
    f = [(x * .93, y * .74) for x, y in edge]; mk.add([(x, y, -d + .04) for x, y in f] + [(0, 0, -d)], [(i, (i + 1) % N, N) for i in range(N)], M['dirt'], closed=False)
    mk.tube([(-a * .93, .05, -d + .20), (a * .93, .05, -d + .20)], .10, M['works_red'], 14); mk.tube([(-a * .93, -.18, -d + .30), (0, -.17, -d + .26), (a * .93, -.19, -d + .32)], .03, M['cable'], 7)
    if mk.lod == 0:
        for x in (-.5, .55): mk.tube([(x, .05, -d + .20), (x + .12, .05, -d + .20)], .118, M['works_red'], 14)


@kit
def pit_edge(mk, M, L=2.4, w=.8, seed=0):
    """what lies around a pit: boards along the rim, lifted paving stones, crumbs"""
    rnd = random.Random(seed); a, b = L / 2, w / 2
    for y in (-b - .10, b + .10): mk.box(-a - .12, a + .12, y - .10, y + .10, 0, .032, M['rafter'], .004)
    for x in (-a - .09, a + .09): mk.box(x - .09, x + .09, -b + .002, b - .002, 0, .03, M['rafter'], .004)
    if mk.lod == 0:
        for _ in range(40): x, y, s = rnd.uniform(-a - .3, a + .3), rnd.choice((-1, 1)) * (b + rnd.uniform(.22, .36)), rnd.uniform(.008, .028); mk.box(x - s, x + s, y - s, y + s, 0, s * 1.2, M['concrete'], s * .3)


@kit
def stones(mk, M, seed=0, m='g_plaza'):
    """paving stones stacked on a pallet"""
    rnd = random.Random(seed); w = M['rafter']
    for y in (-.36, -.12, .12, .36): mk.box(-.5, .5, y - .05, y + .05, .10, .12, w)
    for x in (-.44, 0, .44): mk.box(x - .05, x + .05, -.41, .41, 0, .10, w)
    n = 4 + seed % 3
    for k in range(n):
        for i in range(3):
            for j in range(2):
                if k == n - 1 and rnd.random() < .45: continue
                e = rnd.uniform(-.008, .008); mk.box(-.48 + i * .325 + e, -.17 + i * .325 + e, -.39 + j * .40 + e, -.01 + j * .40 + e, .121 + k * .083, .200 + k * .083, M['concrete'], .008)


@kit
def pipes(mk, M, L=2.6, seed=0):
    """plastic pipes held by battens"""
    m = [M['works_red'], M['frame'][3], M['pipe']][seed % 3]; r = .08
    for j, n in enumerate((4, 3, 2)):
        for i in range(n):
            y, z = (i - (n - 1) / 2) * r * 2.04, .06 + r + j * r * 1.75; k = (14, 8, 5)[mk.lod]
            for q, o in ((r, 1), (r * .88, -1)):
                vs = [(x, y + q * math.cos(a * math.tau / k), z + q * math.sin(a * math.tau / k)) for x in (-L / 2, L / 2) for a in range(k)]; mk.add(vs, [(a, k + a, k + (a + 1) % k, (a + 1) % k)[::o] for a in range(k)], m, smooth=True, closed=False)
            for x, s in ((-L / 2, 1), (L / 2, -1)): vs = [(x, y + q * math.cos(a * math.tau / k), z + q * math.sin(a * math.tau / k)) for q in (r, r * .88) for a in range(k)]; mk.add(vs, [(a, (a + 1) % k, k + (a + 1) % k, k + a)[::s] for a in range(k)], m, closed=False)
    for x in (-L * .32, L * .32): mk.box(x - .04, x + .04, -.42, .42, 0, .058, M['rafter'], .004); [mk.box(x - .03, x + .03, y - .02, y + .02, .058, .42, M['rafter']) for y in (-.37, .37)]


@kit
def mixer(mk, M):
    """small concrete mixer"""
    m, s = M['works_red'], M['alu_dark']; t = type(mk)(mk.lod); t.lathe([(.10, -.36), (.26, -.32), (.33, -.12), (.33, .08), (.21, .36), (.225, .37), (.19, .36), (.29, .08), (.28, -.10), (.05, -.2)], 0, 0, m, 22); t.lathe([(.335, -.03), (.35, -.02), (.35, .02), (.335, .03)], 0, 0, s, 26)
    c, q = math.cos(.75), math.sin(.75); t.v = [(x * c + z * q, y, -x * q + z * c + .86) for x, y, z in t.v]; mk.merge(t)
    for y in (-.40, .40): mk.tube([(-.40, y, .03), (-.02, y * .95, .86), (.42, y, .03)], .022, s, 6); mk.lathe([(.05, -.03), (.05, .03)], -.02, y * .95, s, 8, z=.86, axis='y')
    mk.tube([(.42, -.40, .03), (.42, .40, .03)], .02, s, 6)
    for y in (-.44, .44): mk.lathe([(.05, -.03), (.16, -.03), (.17, 0), (.16, .03), (.05, .03)], -.40, y, M['rubber'], 16, z=.17, axis='y')
    mk.tube([(-.40, -.44, .17), (-.40, .44, .17)], .014, s, 5); mk.box(-.36, -.12, -.17, .17, .50, .80, M['machine_yellow'], .02); mk.tube([(-.02, .42, .86), (.12, .47, 1.05), (.05, .47, 1.18)], .013, s, 5)


@kit
def skip(mk, M, c=0, seed=0):
    """builders' skip full of rubble, 3.4 x 1.7 m, for a parking space"""
    rnd = random.Random(seed); m = [M['machine_yellow'], M['container'][1], M['container'][2], M['container'][4]][c % 4]; a, a0, h, b, t = 1.7, 1.08, 1.22, .84, .035
    for s in (-1, 1):
        mk.prism([(-a0, .08), (a0, .08), (a, h), (-a, h)], s * b, s * (b - t), m); mk.box(-a, a, s * (b + .035), s * (b - .045), h - .07, h, m, .01)
        P = [(s * a0, .08), (s * a, h), (s * (a - t), h), (s * (a0 - t), .08)]; mk.prism(P, -b, b, m); mk.box(s * (a + .02), s * (a - .06), -b, b, h - .07, h, m, .01)
        for x in (-.7, .0, .7) if mk.lod < 2 else (): mk.box(x - .035, x + .035, s * b, s * (b + .035), .10, h - .07, m)
        for x in (-.95, .95): mk.lathe([(.05, -.05), (.05, .05), (.075, .05), (.075, .065)], x, s * (b + .06), M['steel'], 10, z=.85, axis='y')
        mk.box(s * (a0 - .25), s * (a0 - .10), -b, b, 0, .08, m)
    mk.box(-a0, a0, -b, b, .07, .10, m); mk.box(-a + .10, a - .10, -b + t, b - t, h - .34, h - .26, M['concrete'])
    n = 14 if mk.lod == 0 else 7; q = n // 2; ph = rnd.uniform(0, 6)                                  # the load
    g = [((a - .08) * (2 * i / n - 1), (b - t) * (2 * j / q - 1), h - .26 + .40 * (1 - (2 * i / n - 1) ** 2) * (1 - (2 * j / q - 1) ** 2) + rnd.uniform(-.04, .06)) for j in range(q + 1) for i in range(n + 1)]
    mk.add(g, [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(q) for i in range(n)], M['g_gravel'], closed=False)
    for _ in range((60, 16, 0)[mk.lod]):                                # bricks, tiles, plaster
        x, y, s = rnd.uniform(-1.4, 1.4), rnd.uniform(-.6, .6), rnd.uniform(.05, .16); z = h - .28 + .40 * (1 - (x / 1.62) ** 2) * (1 - (y / .8) ** 2); k = type(mk)(mk.lod); k.box(-s, s, -s * .5, s * .5, -.03, .05, rnd.choice([M['wall'][4], M['wall'][10], M['concrete'], M['cornice'], M['roof_tile']]), .008)
        e = rnd.uniform(-.5, .5); k.v = [(p[0] * math.cos(e) - p[2] * math.sin(e), p[1], p[0] * math.sin(e) + p[2] * math.cos(e)) for p in k.v]; mk.merge(k, (x, y, z + .03), rnd.uniform(0, 6))
    for i in range(3 if mk.lod < 2 else 0): y = -.35 + .3 * i; mk.prism([(-.9 + .3 * i, h - .02), (.6 + .3 * i, h + .42), (.6 + .3 * i, h + .46), (-.9 + .3 * i, h + .02)], y, y + .11, M['fence_wood'][i % 3])
    if mk.lod == 0:
        for s in (-1, 1): mk.box(-.4, .4, s * (b + .036), s * (b + .042), .45, .80, M['letters'])


@kit
def toilet(mk, M, c=0):
    """site toilet, door to +Y"""
    m = [M['igloo'][1], M['igloo'][0], M['cloth'][4]][c % 3]; w = M['letters']; mk.box(-.58, .58, -.58, .58, 0, .10, M['plastic_dark'], .02); mk.box(-.54, .54, -.54, .54, .10, 2.12, m, .04)
    vs = [(-.57, -.57, 2.12), (.57, -.57, 2.12), (.57, .57, 2.12), (-.57, .57, 2.12), (-.42, -.42, 2.30), (.42, -.42, 2.30), (.42, .42, 2.30), (-.42, .42, 2.30)]; mk.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], w)
    if mk.lod < 2:
        mk.box(-.40, .40, .54, .565, .16, 2.02, w, .012); mk.box(-.33, .33, .565, .572, .24, 1.10, m, .003); mk.box(-.33, .33, .565, .572, 1.22, 1.72, m, .003); mk.box(.30, .36, .565, .60, 1.12, 1.18, M['works_red'], .004); mk.tube([(-.40, -.40, 2.2), (-.40, -.40, 2.62)], .05, M['plastic_dark'], 9)
        for x in (-.545, .545):
            for i in range(6): mk.box(x - .006, x + .006, -.35, .35, 1.75 + i * .05, 1.77 + i * .05, M['plastic_dark'])


@kit
def scaffold(mk, M, n=3, bay=2.4, k=4, net=1, firm=0, seed=0):
    """facade scaffolding: n bays, k lifts of 2 m over a passage of 2.35 m. The inner posts stand at y 0, the outer ones at y 0.75"""
    rnd = random.Random(seed); L = n * bay; D = .75; z0, H = 2.35, 2.0; X = [-L / 2 + bay * i for i in range(n + 1)]; Z = [z0 + H * i for i in range(k)]; top = Z[-1] + 1.05; s = M['steel']; r = 8 if mk.lod == 0 else 6
    T = lambda a, b, q=.024, m=s: mk.tube([a, b], q, m, r)
    for x in X:
        for y in (0, D):
            T((x, y, .06), (x, y, top if y else Z[-1] + .05)); mk.box(x - .075, x + .075, y - .075, y + .075, 0, .012, s) if mk.lod < 2 else None
            if mk.lod < 2: mk.box(x - .12, x + .12, y - .12, y + .12, -.0, .035, M['rafter'], .004); mk.tube([(x, y, .10), (x, y, .20)], .034, s, 6); [mk.lathe([(.040, .35 + .34 * i), (.040, .52 + .34 * i)], x, y, M['machine_yellow'] if i % 2 == 0 else M['rubber'], 10) for i in range(5)] if y else None
        for z in Z: T((x, 0, z - .04), (x, D, z - .04)); T((x, 0, z + 1.0), (x, D, z + 1.0)) if x in (X[0], X[-1]) else None
    for i, z in enumerate(Z):
        for y in (0, D): T((X[0], y, z - .06), (X[-1], y, z - .06))
        for q in (.50, 1.0): T((X[0], D, z + q), (X[-1], D, z + q), .020)
        for j in range(n):
            a, b = X[j] + .03, X[j + 1] - .03
            for p in range(3 if mk.lod < 2 else 1): y0 = .04 + p * .225; mk.box(a, b, y0, y0 + (.21 if mk.lod < 2 else .67), z - .035, z + .005, M['deck_steel'] if (seed + i) % 3 else M['rafter'], .003)
            mk.box(a, b, D - .035, D - .015, z, z + .15, M['rafter'])
            if (i + j) % 2 == 0: T((X[j], D + .03, z), (X[j + 1], D + .03, z + H), .018) if i < k - 1 else None
        if mk.lod < 2 and i < k - 1:                                    # ladder through the decks, at alternating ends
            e = 1 if i % 2 else -1; x = X[0] + bay * .5; q = [(x + e * (.75 - 1.5 * t), z + 2.05 * t) for t in (0, 1)]
            for y in (.16, .50): mk.tube([(q[0][0], y, q[0][1]), (q[1][0], y, q[1][1])], .016, M['alu_dark'], 5)
            for u in range(7): t = (u + .5) / 7; x_, z_ = q[0][0] + (q[1][0] - q[0][0]) * t, q[0][1] + (q[1][1] - q[0][1]) * t; mk.tube([(x_, .16, z_), (x_, .50, z_)], .012, M['alu_dark'], 4)
    T((X[0], D + .03, .1), (X[1], D + .03, z0), .018); T((X[-1], D + .03, .1), (X[-2], D + .03, z0), .018)
    if net:                                                             # debris netting over part of the front, a little slack
        lo = 0 if net == 1 else max(0, k - 2)
        for j in range(n):
            if net == 2 and j == n - 1 and n > 2: continue
            g, u = (8 if mk.lod == 0 else 3), []; f = 6 * (k - lo) if mk.lod == 0 else k - lo; za, zb = Z[lo] - .1, top - .02; ph = rnd.uniform(0, 6)
            vs = [(X[j] + bay * p / g, D + .055 + .045 * math.sin(math.pi * p / g) * (1 + .7 * math.sin(3.3 * q + ph)), za + (zb - za) * q / f) for q in range(f + 1) for p in range(g + 1)]
            uv = [(bay * p / g / .6, (zb - za) * q / f / .6) for q in range(f + 1) for p in range(g + 1)]
            fs = [(q * (g + 1) + p, q * (g + 1) + p + 1, (q + 1) * (g + 1) + p + 1, (q + 1) * (g + 1) + p) for q in range(f) for p in range(g)]
            mk.add(vs, fs + [tuple(reversed(q)) for q in fs], M['net'], uvs=uv, smooth=True, closed=False)
    if firm >= 0: picture(mk, M, f'firm_{firm}', X[0] + bay * .5, D + .13, z0 + .28, 1.1)
    if mk.lod == 0:                                                     # work going on
        for _ in range(2): x, z = rnd.uniform(X[0] + .4, X[-1] - .4), rnd.choice(Z[1:] or Z); mk.lathe([(.11, .005), (.14, .26), (.145, .265), (.12, .25), (.10, .02)], x, .24, M['rubber'], 12, z=z)


# ======================================================================== overhead
def curve(L, sag, dz=0.0, n=14, y=0.0, z=0.0):
    return [(-L / 2 + L * i / n, y, z + dz * i / n - 4 * sag * (i / n) * (1 - i / n)) for i in range(n + 1)]


@kit
def cable_span(mk, M, L=8.0, n=2, dz=0.0, seed=0, shoes=0):
    """wires from front to front along X, z 0 = where they are fixed on the wall at -L/2, dz higher on the other one"""
    rnd = random.Random(seed); c, s = M['cable'], M['steel']; k = (16, 8, 4)[mk.lod]
    for e, z in ((-1, 0), (1, dz)):                                     # bracket with an insulator and a junction box
        x = e * L / 2; mk.box(x - e * .0, x - e * .012, -.05, .05, z - .16, z + .06, s); mk.tube([(x, 0, z), (x - e * .10, 0, z)], .009, s, 5)
        if mk.lod < 2: mk.lathe([(.018, -.03), (.03, -.015), (.018, 0), (.03, .015), (.018, .03)], x - e * .12, 0, M['roof_tile3'], 8, z=z); mk.tube([(x - e * .16, 0, z), (x - e * .10, .03, z - .12), (x - e * .02, .05, z - .22), (x - e * .02, .05, z - .5)], .008, c, 4)
    a = L - .28
    for i in range(n):
        g = a * rnd.uniform(.018, .045); w = rnd.uniform(-.03, .03)
        if i == 0:                                                      # two strands wound around each other
            P = curve(a, g, dz, (48, 12, 4)[mk.lod])
            for q in range(2 if mk.lod == 0 else 1): mk.tube([(x, y + .010 * math.cos(j * 1.3 + q * math.pi), z + .010 * math.sin(j * 1.3 + q * math.pi)) for j, (x, y, z) in enumerate(P)], .010 if mk.lod == 0 else .016, c, 5)
        else: mk.tube(curve(a, g, dz, k, w, -.02 * i), .0065, c, 4)
    if shoes and mk.lod < 2:                                            # a pair of trainers somebody threw up there
        x = a * .12; z = dz * .62 - 4 * a * .03 * .62 * .38
        for e in (-1, 1):
            mk.tube([(x, 0, z), (x + .02 * e, .03 * e, z - .16), (x + .03 * e, .04 * e, z - .30 - .05 * e)], .003, M['letters'], 3); t = type(mk)(mk.lod); h = M['wear']['shoe_white']
            loft(t, [[(w * math.cos(q * math.tau / 8), y, .045 + o + v * math.sin(q * math.tau / 8)) for q in range(8)] for y, w, v, o in ((-.13, .02, .02, 0), (-.11, .036, .04, .01), (-.04, .038, .05, .02), (.04, .040, .035, 0), (.10, .042, .028, -.008), (.14, .024, .018, -.012))], h); t.box(-.038, .038, -.12, .13, -.004, .014, M['wear']['navy'], .005)
            mk.merge(t, (x + .03 * e, .04 * e, z - .42 - .05 * e), e * .7 + .3)


@kit
def pole_wires(mk, M, L=28.0, n=3, tel=1, dz=0.0):
    """conductors between two utility poles, z 0 = the insulators"""
    k = (20, 10, 5)[mk.lod]
    for i in range(n): mk.tube(curve(L, L * .014, dz, k, (i - (n - 1) / 2) * .62, .0), .007 if mk.lod < 2 else .012, M['cable'], 5)
    if tel:
        for y, z, r in ((.0, -1.25, .017), (.05, -1.42, .010)): mk.tube(curve(L, L * .018, dz, k, y + .14, z), r, M['cable'], 5)


@kit
def utility_pole(mk, M, h=8.4, st=0, tr=0, n=3):
    """wooden or concrete pole, the wires along X at height h"""
    m = M['pole_wood'] if st == 0 else M['concrete']; s = M['alu_dark']; g = M['roof_tile3']
    if st == 0: mk.lathe([(.155, -.1), (.15, .4), (.105, h + .25), (.09, h + .30)], 0, 0, m, 14)
    else: mk.prism([(-.17, -.1), (.17, -.1), (.09, h + .25), (-.09, h + .25)], -.11, .11, m)
    a = (n - 1) * .31 + .18; mk.box(-.05, .05, -a, a, h - .22, h - .10, M['timber'] if st == 0 else s, .01)
    for i in range(n): y = (i - (n - 1) / 2) * .62; y += .0 if abs(y) > .1 else 0; mk.lathe([(.012, -.10), (.045, -.09), (.03, -.06), (.05, -.05), (.03, -.02), (.02, .0)], 0, y, g, 10, z=h - .012) if abs(y) > .1 or n % 2 == 0 else mk.lathe([(.012, .25), (.045, .26), (.03, .29), (.02, .30)], 0, y, g, 10, z=h)
    if mk.lod < 2:
        for y in (-1, 1): mk.tube([(.05, y * a * .75, h - .2), (.05, 0, h - .75)], .014, s, 5)
        mk.box(-.03, .03, .10, .16, h - 1.5, h - 1.2, s); mk.box(-.10, .10, .11, .20, 1.45, 1.85, M['jbox'], .01); mk.tube([(0, .13, 1.85), (0, .13, 2.6), (0, .115, h - 1.5)], .016, s, 6)
        for i in range(8): e = 1 if i % 2 else -1; mk.tube([(0, 0, 2.7 + i * .42), (e * .27, 0, 2.7 + i * .42)], .009, s, 4)
    if tr:                                                              # transformer
        z = h - 2.35; mk.lathe([(.24, 0), (.27, .03), (.27, .72), (.24, .78), (.10, .82)], 0, -.45, M['jbox'], 18, z=z); mk.box(-.05, .05, -.22, -.09, z + .15, z + .60, s)
        for x in (-.12, .12): mk.lathe([(.03, 0), (.045, .04), (.025, .07), (.04, .11), (.02, .16)], x, -.45, g, 8, z=z + .80); mk.tube([(x, -.45, z + .96), (x * .5, -.40, h - .5), (0, -.5 if x < 0 else .5, h - .10)], .006, M['cable'], 4)


# ======================================================================== paint and paper on walls
@kit
def graffito(mk, M, n='tag_0', s=1.0):
    if mk.lod < 2 or getattr(mk, 'mid', False): picture(mk, M, n, 0, .02 if getattr(mk, 'mid', False) else 0, 0, s)


@kit
def bills(mk, M, seed=0, cols=3, rows=1):
    """posters pasted next to and over each other; the top layer is the newest"""
    if mk.lod == 2 and not getattr(mk, 'mid', False): return
    rnd = random.Random(seed); y0 = .02 if mk.lod == 2 else 0; k = 0; good, torn = atlas.POSTERS[:10], atlas.POSTERS[10:]; w, h = atlas.size('poster_0')
    run = rnd.choice(good)
    for r in range(rows):
        for c in range(cols):
            x, z = (c - (cols - 1) / 2) * (w - .01), r * (h - .02)
            for name in ([rnd.choice(torn)] if rnd.random() < .6 else []) + ([run if rnd.random() < .5 else rnd.choice(good)] if rnd.random() < .86 else []): picture(mk, M, name, x + rnd.uniform(-.03, .03), y0 + .0012 * k, z + rnd.uniform(-.03, .03), 1, rnd.uniform(-.035, .035)); k += 1


@kit
def notice(mk, M, n='sale_es'):
    if mk.lod < 2: picture(mk, M, n)


@kit
def poster_column(mk, M, seed=0):
    """advertising column with posters all around"""
    rnd = random.Random(seed); R = .60; f = M['frame'][2]; n = 32
    mk.lathe([(.70, 0), (.70, .10), (.64, .16), (R, .22), (R, 2.72), (.66, 2.78), (.74, 2.84), (.74, 2.92), (.66, 2.98), (.50, 3.16), (.24, 3.32), (.09, 3.38), (.05, 3.50), (.075, 3.56), (.05, 3.62), (.01, 3.72)], 0, 0, f, n)
    mk.lathe([(R + .004, .30), (R + .004, 2.64)], 0, 0, M['cornice'], n)
    w, h = atlas.size('poster_0'); per = 7; q = (w * 1.03) / R; names = atlas.POSTERS[:10]
    for r in range(3):
        for i in range(per):
            a0 = i * math.tau / per + r * .4 + rnd.uniform(-.02, .02); z = .34 + r * (h + .04) + rnd.uniform(-.01, .02); name = rnd.choice(names); u0, v0, u1, v1 = atlas.uv(name); g = 4 if mk.lod == 0 else 2
            vs = [((R + .012) * math.cos(a0 + q * j / g), (R + .012) * math.sin(a0 + q * j / g), z + e * h) for e in (0, 1) for j in range(g + 1)]
            mk.add(vs, [(j, j + 1, g + 2 + j, g + 1 + j) for j in range(g)], M['posters'], uvs=[(u0 + (u1 - u0) * j / g, (v0, v1)[e]) for e in (0, 1) for j in range(g + 1)], smooth=True, closed=False)
