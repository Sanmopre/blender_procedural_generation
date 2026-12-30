"""The street furniture that scripts/furniture.py plans: benches, bins, bollards, fountains, waste containers, bicycle racks, traffic
signs, parking meters, planters. Each in up to 3 levels of detail (LOD0 close, LOD1 mid, LOD2 far), instanced by blender/props_tree.py.

Origin at ground level, +Z up, +X along the curb (direction of the curb line), +Y towards the road. They must stay inside
collisions.PROP_BOX.
"""
import math
import bpy
import materials
from meshkit import Mesh, rounded


def arc(cx, cy, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cy + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def bollard(mk, M, v=0):
    """cast-iron Madrid bollard: foot, tapered shaft with rings, domed head"""
    mk.lathe([(.088, -.05), (.088, .035), (.080, .055), (.078, .10), (.070, .12), (.060, .60), (.059, .625), (.070, .635), (.072, .650), (.070, .665), (.060, .675), (.058, .72), (.071, .735), (.074, .75), (.071, .765), (.066, .775),
              (.063, .795), (.052, .818), (.032, .834), (.004, .840)], 0, 0, M['bollard'], 20)


def bench(mk, M, v=0):
    """wooden slats on two cast-iron frames that curl up at the arms; the sitter faces -Y (away from the road)"""
    w, ir = M['bench_wood'], M['bollard']; near = mk.lod == 0
    seat = [(-.225, .425), (-.13, .440), (-.035, .437), (.06, .430), (.155, .427)]; back = [(.225, .505), (.258, .615), (.288, .725), (.315, .835)]      # middle of every slat (y, z)
    slats = [(y, z, a) for (y, z), a in zip(seat, (.28, .06, -.05, -.04, .03))] + [(y, z, 1.31) for y, z in back]
    def board(y, z, a, b, t=.032):
        c, s = math.cos(a), math.sin(a); e = .007 if near else 0; P = [(u, q) for u, q in ((-b + e, -t / 2), (b - e, -t / 2), (b, -t / 2 + e), (b, t / 2 - e), (b - e, t / 2), (-b + e, t / 2), (-b, t / 2 - e), (-b, -t / 2 + e))] if near else [(-b, -t / 2), (b, -t / 2), (b, t / 2), (-b, t / 2)]
        mk.prism([(y + u * c - q * s, z + u * s + q * c) for u, q in P], -.90, .90, w, 'yz')
    mk.turned = True; [board(y, z, a, .042) for y, z, a in slats]; mk.turned = False
    bar = [(-.007, -.020), (.007, -.020), (.007, .020), (-.007, .020)]
    if mk.lod == 0: bar = [(-.006, -.022), (.006, -.022), (.010, -.014), (.010, .014), (.006, .022), (-.006, .022), (-.010, .014), (-.010, -.014)]
    k = 10 if near else 4
    legs = [[(-.27, .0), (-.255, .06), (-.215, .20), (-.225, .33), (-.25, .405), (-.13, .418), (.06, .408), (.17, .405), (.215, .46), (.245, .56), (.30, .74), (.335, .875)],      # front foot, under the seat, up the back
            [(.32, 0), (.30, .07), (.235, .22), (.19, .33), (.17, .405)],
            [(-.225, .33)] + [(-.245, .45), (-.262, .55), (-.25, .625), (-.20, .655), (-.08, .655), (.06, .645), (.18, .640), (.268, .640)]]
    for x in (-.70, 0, .70) if near else (-.70, .70):
        for i, p in enumerate(legs if x else legs[:2]): mk.sweep([(x, y, z) for y, z in (p if near else p[::2] + [p[-1]] if len(p) % 2 == 0 else p[::2])], bar, ir, normal=(1, 0, 0))
        if near:
            mk.tube([(x, -.09 + .055 * math.cos(q), .335 + .055 * math.sin(q)) for q in (j * math.tau / 14 for j in range(14))], .010, ir, 6, closed=True); mk.box(x - .02, x + .02, -.31, -.23, 0, .018, ir, .005); mk.box(x - .02, x + .02, .28, .36, 0, .018, ir, .005)
            mk.sweep([(x, -.215, .20), (x, -.05, .27), (x, .10, .275), (x, .235, .22)], bar, ir, normal=(1, 0, 0))
            for y, z, a in slats: s, c = math.sin(a), math.cos(a); mk.tube([(x, y - s * .0155, z + c * .0155), (x, y - s * .0195, z + c * .0195)], .008, M['steel'], 6)


def bin_(mk, M, v=0):
    """papelera: a round bin with vertical ribs, a hood and an ash tray, hanging from a post"""
    m, d = M['bin'], M['bollard']; y = .15
    mk.lathe([(.055, -.02), (.055, .012), (.030, .025), (.028, 1.09), (.020, 1.11), (.003, 1.115)], 0, -.055, d, 14)
    mk.lathe([(.120, .375), (.150, .385), (.160, .40), (.172, .80), (.180, .806), (.180, .826), (.172, .832), (.160, .832), (.158, .66), (.004, .655)], 0, y, m, 28)
    if mk.lod == 0:
        for i in range(20):
            a = i * math.tau / 20; c, s = math.cos(a), math.sin(a)
            mk.tube([(.163 * c, y + .163 * s, .43), (.1725 * c, y + .1725 * s, .775)], .0055, m, 5)
        for z in (.50, .74): mk.box(-.035, .035, -.052, y - .15, z, z + .03, d, .004)
    for x in (-.155, .155): mk.box(x - .008, x + .008, y - .035, y + .035, .80, .955, m, .003)
    n = (24, 10, 6)[mk.lod]                                              # the hood
    ring = lambda q, z: [(q * math.cos(i * math.tau / n), y + q * math.sin(i * math.tau / n), z) for i in range(n)]
    mk.skin([ring(.182, .945), ring(.184, .960), ring(.165, .992), ring(.115, 1.018), ring(.055, 1.028)], m)
    if mk.lod == 0: mk.lathe([(.05, 0), (.052, .018), (.044, .018), (.042, .006), (.002, .005)], 0, y, M['steel'], 16, z=1.026); mk.pad(-.055, .055, y + .168, y + .1765, .55, .66, .012, M['frame'][0])


def fountain(mk, M, v=0):
    """fuente de agua: fluted cast-iron column with a grated basin and a brass push tap towards the road"""
    m = M['fountain']; n = 16
    mk.lathe([(.21, -.05), (.21, .03), (.195, .05), (.17, .06), (.165, .11), (.145, .13)], 0, 0, m, 28)
    if mk.lod == 0:                                                      # the shaft with its flutes
        ring = lambda q, z: [((q - (.010 if k % 2 else 0)) * math.cos(k * math.pi / n), (q - (.010 if k % 2 else 0)) * math.sin(k * math.pi / n), z) for k in range(2 * n)]
        mk.skin([ring(.128, .12), ring(.122, .16), ring(.105, .80), ring(.108, .82)], m, crease=.5)
    else: mk.lathe([(.128, .12), (.105, .82)], 0, 0, m, 14)
    mk.lathe([(.108, .81), (.135, .825), (.142, .845), (.135, .865), (.118, .875), (.118, .95), (.140, .965), (.145, .98), (.125, 1.0), (.105, 1.03), (.060, 1.075), (.030, 1.09), (.036, 1.11), (.030, 1.135), (.006, 1.145)], 0, 0, m, 28)
    mk.lathe([(.05, .36), (.10, .42), (.165, .475), (.172, .50), (.165, .51), (.150, .505), (.145, .485), (.02, .47)], 0, .20, m, 24)       # basin
    if mk.lod == 0:
        for i in range(7): x = -.12 + i * .04; q = math.sqrt(.147 ** 2 - x * x); mk.box(x - .006, x + .006, .20 - q, .20 + q, .488, .498, M['bollard'])
    if mk.lod < 2: mk.tube([(0, .09, .905), (0, .165, .905), (0, .19, .893), (0, .198, .865)], .013, M['brass'], 8); mk.lathe([(.024, .112), (.024, .122), (.012, .126), (.012, .15), (.016, .152), (.014, .158)], 0, 0, M['brass'], 12, z=.935, axis='y')


def container(mk, M, v=0):
    """v: 0 glass igloo (green), 1 paper igloo (blue), 2 packaging (yellow lid), 3 organic (brown lid), 4 rest (grey-green lid). Long side along X"""
    near = mk.lod == 0
    if v <= 1:                                                           # a bell with round corners, in two halves bolted together
        m = M['igloo'][v]; n = (7, 3, 2)[mk.lod]
        R = lambda q, z, r=.30: rounded(.75 * q, .68 * q, r * q, z, n)
        mk.skin([R(.93, .0), R(.93, .10)], M['cont_base'])
        prof = [(1.0, .10), (1.0, .16), (.985, .60), (.965, 1.02), (.94, 1.12), (.88, 1.24), (.76, 1.36), (.58, 1.45), (.36, 1.505), (.20, 1.52)]
        mk.skin([R(q, z, .30 + .3 * max(0, z - 1.0)) for q, z in (prof if mk.lod < 2 else prof[::3])], m, crease=1.2)
        if mk.lod == 2: return
        s = lambda z: next(a[0] + (b[0] - a[0]) * (z - a[1]) / (b[1] - a[1]) for a, b in zip(prof, prof[1:]) if a[1] <= z <= b[1])
        for sx in (-1, 1):                                               # openings under a small roof, on both sides
            x = sx * .75 * s(1.02); r = .105 if v == 0 else .0
            if v == 0:
                mk.tube([(x + sx * .012, r * math.cos(a), 1.06 + r * math.sin(a)) for a in (k * math.tau / 16 for k in range(16))], .020, M['rubber'], 6, closed=True)
                mk.prism([(r * math.cos(k * math.tau / 16), 1.06 + r * math.sin(k * math.tau / 16)) for k in range(16)], x - sx * .02, x + sx * .008, M['cont_hole'], 'yz')
            else: mk.box(x - sx * .02, x + sx * .008, -.24, .24, 1.00, 1.09, M['cont_hole']); mk.prism([(x - sx * .06, 1.10), (x + sx * .075, 1.085), (x + sx * .075, 1.10), (x - sx * .06, 1.15)], -.29, .29, m, 'xz')
        if near:
            for y in (-1, 1):
                for x in (-.36, .36):                                    # ribs that keep the walls straight
                    mk.prism([(y * .68 * s(z) * .995, z) for z in (.18, .6, .98)] + [(y * (.68 * s(z) + .014), z) for z in (.96, .6, .20)], x - .022, x + .022, m, 'yz')
                mk.card(*[(a * -y, y * (.68 * s(z) + .003), z) for a, z in ((-.24, .42), (.24, .42), (.24, .80), (-.24, .80))], M['frame'][0])
                t = Mesh(0); t.text('VIDRIO' if v == 0 else 'PAPEL', .125, m, 0, 0, 0, .004, .42); mk.merge(t, (0, y * (.68 * s(.61) + .005), .61), 0 if y > 0 else math.pi)
            mk.tube([(.755 * s(z), 0, z) for z in (.12, .5, .80)], .010, m, 5); mk.tube([(-.755 * s(z), 0, z) for z in (.12, .5, .80)], .010, m, 5)
        mk.lathe([(.085, 1.50), (.085, 1.535), (.030, 1.55), (.022, 1.60)], 0, 0, M['steel'], 12)
        mk.tube([(.055 * math.cos(a), 0, 1.645 + .050 * math.sin(a)) for a in (k * math.tau / 12 for k in range(12))], .012, M['steel'], 6, closed=True)
        return
    lid, body = M['cont_lid'][v - 2], M['cont_body']; n = (4, 2, 1)[mk.lod]; q = lambda z: (.585 + .075 * (z - .20) / .92, .43 + .085 * (z - .20) / .92)
    R = lambda z, o=0.0, r=.07: rounded(q(z)[0] + o, q(z)[1] + o, r, z, n)
    mk.skin([R(.16, -.05), R(.20), R(1.06), R(1.07, .035), R(1.12, .035)], body, caps='first' if mk.lod < 2 else True)
    L = [(1.115, .045, 0), (1.135, .050, 0), (1.17, .045, 0), (1.215, -.02, 0), (1.255, -.14, 0), (1.275, -.28, 0)]                          # domed lid
    mk.skin([rounded(q(1.1)[0] + o, q(1.1)[1] + o, .08, z, n) for z, o, _ in (L if near else L[::2] + L[-1:])], lid, crease=1.0)
    if mk.lod == 2: return
    for s in (-1, 1):
        mk.tube([(s * q(.98)[0], 0, .98), (s * (q(.98)[0] + .075), 0, .98)], .025, M['steel'], 10)                                            # pins for the lorry
        mk.box(s * .30 - .10, s * .30 + .10, .57, .60, 1.13, 1.155, lid, .006); mk.tube([(s * .30 - .10, .60, 1.142), (s * .30 + .10, .60, 1.142)], .010, lid, 6)          # grips of the lid
    mk.tube([(-.60, -.575, 1.12), (.60, -.575, 1.12)], .018, body, 8); [mk.box(x - .03, x + .03, -.60, -.53, 1.07, 1.145, body, .006) for x in (-.55, -.18, .18, .55)]          # hinge
    for x in (-.47, .47):
        for y in (-.33, .33):                                            # castors
            mk.tube([(x - .022, y + .03, .085), (x + .022, y + .03, .085)], .085, M['rubber'], 14); mk.tube([(x - .026, y + .03, .085), (x + .026, y + .03, .085)], .045, M['steel'], 8)
            if near:
                for u in (-.032, .032): mk.prism([(y + .02, .07), (y + .05, .07), (y + .045, .17), (y - .045, .17)], x + u - .004, x + u + .004, M['steel'], 'yz')
                mk.box(x - .055, x + .055, y - .055, y + .055, .162, .176, M['steel'])
    if near:
        for x in (-.38, -.13, .13, .38):                                 # ribs pressed into the walls
            for s in (-1, 1): mk.prism([(s * (q(z)[1] - .004), z) for z in (.24, .72)] + [(s * (q(z)[1] + .014), z) for z in (.70, .26)], x - .028, x + .028, body, 'yz')
        for s in (-1, 1): mk.prism([(s * (q(z)[0] - .004), z) for z in (.24, .80)] + [(s * (q(z)[0] + .014), z) for z in (.78, .26)], -.03, .03, body, 'xz')
        o = .003; mk.card(*[(a, q(z)[1] + o, z) for a, z in ((.22, .80), (-.22, .80), (-.22, 1.0), (.22, 1.0))], M['cont_label'][v - 2])
        for s in (-1, 1): mk.card(*[(s * .52 + a, q(z)[1] + o, z) for a, z in ((.045, .80), (-.045, .80), (-.045, 1.0), (.045, 1.0))], M['frame'][0])
        mk.tube([(-.24, .44, .20), (-.24, .56, .13), (.24, .56, .13), (.24, .44, .20)], .011, M['steel'], 6)                                   # pedal


def bike_rack(mk, M, v=0):
    """aparcabicis: four galvanised hoops in a row along X, across the curb"""
    n = (9, 5, 3)[mk.lod]
    for x in (-1.35, -.45, .45, 1.35):
        P = [(x, -.36, -.03)] + [(x, a, b) for a, b in arc(-.20, .62, .16, math.pi, math.pi / 2, n)] + [(x, a, b) for a, b in arc(.20, .62, .16, math.pi / 2, 0, n)] + [(x, .36, -.03)]
        mk.tube(P, .024, M['steel'], 12)
        if mk.lod < 2: mk.tube([(x, -.36, .40), (x, .36, .40)], .012, M['steel'], 6)
        if mk.lod == 0:
            for y in (-.36, .36):
                mk.lathe([(.062, 0), (.062, .008), (.030, .010), (.028, .022)], x, y, M['steel'], 14)


def sign(mk, M, v=0):
    """traffic sign on a galvanised pole; the face looks along -X (towards traffic moving in +X).
    v: 0 S-13 paso de peatones (square), 1 R-308 estacionamiento prohibido (round)"""
    S, B = M['steel'], M['sign_back']; z = 2.45; x = -.050
    mk.lathe([(.032, -.05), (.032, 2.84), (.026, 2.855), (.003, 2.86)], 0, 0, S, 16)
    if mk.lod == 0: mk.lathe([(.075, 0), (.075, .006), (.042, .010), (.036, .05)], 0, 0, S, 14)
    n = 32 if mk.lod == 0 else 14
    P = [(.30 * math.cos(k * math.tau / n), z + .30 * math.sin(k * math.tau / n)) for k in range(n)] if v == 1 else [(a, z + b) for a, b, _ in rounded(.30, .30, .035, 0, 4 if mk.lod == 0 else 1)]
    mk.add([(x, a, b) for a, b in P], [tuple(range(len(P)))[::-1]], M['sign_face'][v], uvs=[(.5 - a / .6, .5 + (b - z) / .6) for a, b in P], closed=False)
    mk.add([(x + .003, a, b) for a, b in P], [tuple(range(len(P)))], B, closed=False)
    if mk.lod == 0:                                                      # turned edge, two rails with clamps
        k = len(P); Q = [(x + .022, a, b) for a, b in P]; mk.add([(x, a, b) for a, b in P] + Q, [(i, (i + 1) % k, k + (i + 1) % k, k + i) for i in range(k)], B, closed=False, crease=.6)
        for h in (z - .15, z + .15):
            w = .22 if v else .26; mk.box(x + .003, x + .018, -w, w, h - .018, h + .018, S, .003); mk.tube([(.037 * math.cos(a), .037 * math.sin(a), h) for a in (i * math.tau / 14 for i in range(14))], .007, S, 5, closed=True)
            for y in (-.045, .045): mk.tube([(x + .012, y, h), (.004, y, h)], .006, S, 6)


def meter(mk, M, v=0):
    """parquimetro (SER regulated parking): ticket machine with a sloping panel, a solar roof and its blue P"""
    b, t, S = M['meter'], M['meter_top'], M['steel']; near = mk.lod == 0
    mk.pad(-.15, .15, -.13, .13, 0, .04, .03, M['cont_base'], .01); n = (4, 2, 1)[mk.lod]
    mk.skin([rounded(.115, .095, .035, .03, n), rounded(.115, .095, .035, .80, n), rounded(.165, .125, .04, .88, n), rounded(.165, .125, .04, 1.20, n)], b, caps=True, crease=.7)
    side = [(-.125, 1.20), (.125, 1.20), (.065, 1.50), (.045, 1.56), (-.125, 1.56)]
    mk.prism(side, -.165, .165, b, 'yz'); mk.pad(-.185, .185, -.15, .10, 1.555, 1.59, .03, t, .010)                            # head with the sloping panel
    k = (math.cos(math.atan2(.30, -.06)), math.sin(math.atan2(.30, -.06)))
    on = lambda u, w, o=.0: (u, .125 + k[0] * w * .306 + k[1] * o, 1.20 + k[1] * w * .306 - k[0] * o)                             # a place on the panel: across, 0 to 1 up, out
    def plate(u0, u1, w0, w1, m, h=.006):
        vs = [on(u, w, o) for o in (-.002, h) for u, w in ((u0, w0), (u1, w0), (u1, w1), (u0, w1))]; mk.add(vs, [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)], m)
    if mk.lod < 2:
        plate(-.145, .145, .04, .97, M['cont_base'], .003); plate(-.115, .045, .56, .92, M['glass'], .006)
        mk.tube([(0, -.09, 1.58), (0, -.09, 1.62)], .02, S, 8); mk.box(-.17, .17, -.15, .09, 1.598, 1.606, M['solar'] if 'solar' in M and not isinstance(M['solar'], list) else M['glass'])
        mk.box(-.075, .075, .122, .130, .98, 1.10, M['cont_hole']); mk.pad(-.085, .085, .11, .150, .955, .985, .02, S)                    # where the ticket falls
    if near:
        for i in range(12): plate(.070 + (i % 3) * .024, .088 + (i % 3) * .024, .88 - .085 * (i // 3), .88 - .085 * (i // 3) + .06, S, .007)
        for i, c in enumerate((M['door_col'][2], M['door_col'][0], M['door_col'][3])): plate(-.115 + i * .056, -.075 + i * .056, .30, .42, c, .009)
        plate(.075, .125, .22, .28, M['cont_hole'], .0045); plate(-.115, .045, .12, .20, S, .005)
        for s in (-1, 1):
            q = Mesh(0); q.pad(-.075, .075, -.004, .004, -.10, .10, .003, t); q.text('P', .15, M['frame'][0], 0, .005, 0, .002); mk.merge(q, (s * .170, -.01, 1.36), -s * math.pi / 2)
        mk.box(-.10, .10, -.099, -.094, .12, .72, M['cont_base'], .002); mk.lathe([(.012, 0), (.012, .006)], .07, .0935, S, 10, z=.45, axis='y')


def planter(mk, M, v=0):
    """jardinera: concrete trough on two feet with a clipped shrub and a few flowers"""
    import random
    from nature_kits import puff
    c = M['concrete']; n = (4, 2, 1)[mk.lod]; near = mk.lod == 0; R = lambda q, z, d=0.0: rounded(.60 * q - d, .30 * q - d, .04, z, n)
    mk.skin([R(.90, .05), R(.92, .07), R(1.0, .47), R(1.0, .50)], c, caps='first'); mk.skin([R(1.0, .50), R(1.0, .50, .05), R(1.0, .42, .055)], c, caps=False, closed=False)
    [mk.box(x - .05, x + .05, -.24, .24, 0, .06, c) for x in (-.40, .40)]
    mk.add(R(1.0, .455, .05), [tuple(range(4 * (n + 1)))], M['soil'], closed=False); rnd = random.Random(4)
    puff(mk, M['leaf']['hedge'], (0, 0, .62), (.50, .21, .28), (120, 36, 10)[mk.lod], (.20, .34, .62)[mk.lod], rnd, (0, 0, .42), .35)
    for _ in range(16 if near else 0):
        a, q = rnd.uniform(0, 6.28), rnd.uniform(.4, .95); x, y = .52 * q * math.cos(a), .24 * q * math.sin(a); mk.lathe([(.004, -.012), (.022, .004), (.012, .014)], x, y, M['petal'][0], 6, z=.64 + .27 * math.sqrt(1 - q * q))


# ======================================================================== registry
# kind -> (category, number of variants, LOD levels available)
KINDS = {1: ('Medium', 1, 2), 2: ('Small', 1, 2), 3: ('Small', 1, 2), 4: ('Medium', 1, 2),
         5: ('Lamps', 1, 3), 6: ('Lamps', 1, 3), 7: ('Medium', 5, 3), 8: ('Medium', 1, 2), 9: ('Small', 2, 2),
         10: ('Medium', 1, 3), 12: ('Small', 1, 2)}
CATEGORIES = ['Lamps', 'Medium', 'Small']
MAKE = {1: bench, 2: bin_, 3: bollard, 4: fountain, 7: container, 8: bike_rack, 9: sign, 10: planter, 12: meter}


def build_all(M, coll):
    """K[(kind, variant, lod)] -> mesh object in the collection (kinds 5/6 are imported models, handled by props_tree)"""
    K = {}
    for kind, f in MAKE.items():
        _, nv, nl = KINDS[kind]
        for v in range(nv):
            for lod in range(nl):
                mk = Mesh(lod); f(mk, M, v); name = f'Prop_{f.__name__.strip("_").capitalize()}{v if nv > 1 else ""}_L{lod}'
                ob = K[kind, v, lod] = bpy.data.objects.new(name, mk.without_hidden('prop').to_mesh(name, materials.UV_SCALE)); coll.objects.link(ob)
    return K
