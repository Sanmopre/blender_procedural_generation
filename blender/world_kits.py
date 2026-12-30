"""Facade and roof pieces of the building families in scripts/families.py, built with meshkit.
Origin on the wall plane, +X along the wall, +Y outwards, +Z up (roof pieces: on the roof, centred)."""
import math, random
from facade_kits import P3, outline, SQ

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def bars(mk, x0, x1, y0, y1, z0, z1, n, t, m, vertical=True):
    """n thin bars spread over a rectangle"""
    for i in range(n):
        if vertical:
            x = x0 + (x1 - x0) * i / max(n - 1, 1); mk.box(x - t / 2, x + t / 2, y0, y1, z0, z1, m)
        else:
            z = z0 + (z1 - z0) * i / max(n - 1, 1); mk.box(x0, x1, y0, y1, z - t / 2, z + t / 2, m)


# ======================================================================== city blocks
@kit
def fire_escape(mk, M, n=4, H=3.6, w=2.8):
    """iron platforms joined by stairs, z 0 = floor of the first upper storey"""
    ir = M['iron']; d = 1.15; a = w / 2
    for f in range(n):
        z = f * H - .06
        mk.box(-a, a, .02, d, z - .05, z, ir)
        if mk.lod == 0:
            bars(mk, -a, a, .02, d, z, z + .012, 24, .02, ir)
        for x in (-a, a):
            mk.box(x - .02, x + .02, .02, d, z - .02, z + .02, ir)
            mk.tube([(x, .04, z - .75), (x, d - .1, z - .06)], .018, ir, 4)
        for q in (.5, 1.0):
            mk.tube([(-a, .03, z + q), (-a, d, z + q), (a, d, z + q), (a, .03, z + q)], .014, ir, 4)
        if mk.lod < 2:
            k = 16 if mk.lod == 0 else 6
            for i in range(k + 1):
                x = -a + w * i / k; mk.box(x - .007, x + .007, d - .007, d + .007, z, z + 1.0, ir)
        if f < n - 1:                                                   # stair in front of the wall, between two platforms
            s = 1 if f % 2 else -1
            x0, x1 = -s * (a - .35), s * (a - .55)
            for y in (.42, .98):
                mk.tube([(x0, y, z), (x1, y, z + H)], .022, ir, 4)
            k = 13 if mk.lod == 0 else 6
            for i in range(1, k):
                x, zz = x0 + (x1 - x0) * i / k, z + H * i / k; mk.box(x - .10, x + .10, .42, .98, zz - .012, zz + .012, ir)
            mk.tube([(x0, .98, z + .9), (x1, .98, z + H + .9)], .012, ir, 4)
    x = a - .3
    for q in (-.2, .2):                                                 # drop ladder
        mk.box(x + q - .015, x + q + .015, d - .12, d - .09, -1.75, .0, ir)
    for i in range(6):
        mk.box(x - .2, x + .2, d - .115, d - .095, -1.6 + i * .3, -1.57 + i * .3, ir)


@kit
def canopy(mk, M, w=2.4, d=1.3, st=0):
    """entrance canopy: 0 steel and glass on rods, 1 flat slab, 2 big lobby canopy"""
    if st == 0:
        f = M['metal_trim']
        for x in (-w / 2, w / 2 - .06, -.03):
            mk.box(x, x + .06, .0, d, -.04, .04, f)
        mk.box(-w / 2, w / 2, d - .06, d, -.07, .07, f, .008); mk.box(-w / 2, w / 2, .02, d - .05, .035, .05, M['rail_glass'])
        for x in (-w / 2 + .03, w / 2 - .03):
            mk.tube([(x, .02, 1.0), (x, d - .15, .04)], .012, f, 5); mk.box(x - .06, x + .06, 0, .02, .92, 1.08, f)
    else:
        m = M['metal_trim'] if st == 1 else M['skin_metal'][1]; t = .16 if st == 1 else .34
        mk.box(-w / 2, w / 2, 0, d, 0, t, m, .015); mk.box(-w / 2 + .08, w / 2 - .08, .05, d - .08, -.012, 0, M['soffit'])
        k = max(2, round(w / 1.4))
        for i in range(k):
            mk.lathe([(.07, -.02), (.07, -.008)], -w / 2 + w * (i + .5) / k, d * .55, M['bulb'], 10)
        if st == 2:
            for x in (-w / 2 + .4, w / 2 - .4):
                mk.lathe([(.11, -3.7), (.11, 0)], x, d - .45, M['skin_metal'][1], 14)


@kit
def glass_rail(mk, M, L=1.5):
    if mk.lod < 2:
        mk.box(-L / 2 + .02, L / 2 - .02, -.008, .008, .06, .98, M['rail_glass'])
    mk.box(-L / 2, L / 2, -.025, .025, .98, 1.02, M['steel']); mk.box(-L / 2, L / 2, -.03, .03, 0, .06, M['alu_dark'])


@kit
def slat_panel(mk, M, w=.6, h=2.0):
    """wooden slats beside a window"""
    mk.box(-w / 2, w / 2, 0, .015, 0, h, M['plastic_dark'])
    n = max(3, round(w / .085)) if mk.lod < 2 else 1
    for i in range(n):
        x = -w / 2 + w * (i + .5) / n; q = .026 if n > 1 else w / 2
        mk.box(x - q, x + q, .015, .05, 0, h, M['deck'])


@kit
def wall_lamp(mk, M):
    f = M['metal_trim']
    mk.box(-.05, .05, 0, .03, -.10, .10, f, .006); mk.tube([(0, .03, .05), (0, .16, .10), (0, .22, .06)], .012, f, 6)
    mk.lathe([(.02, .06), (.10, -.02), (.105, -.04), (.09, -.04)], 0, .22, f, 14); mk.lathe([(.035, -.07), (.045, -.045), (.03, -.02)], 0, .22, M['bulb'], 10)


@kit
def wall_sign(mk, M, text='', h=1.0, w=8.0, frame=0):
    """company name in raised letters, optionally on a frame standing on the parapet"""
    q = M['letters']
    if frame:
        f = M['metal_trim']; W = min(w, h * .82 * len(text) * .72)
        for z in (.12, .12 + h * .9):
            mk.box(-W / 2 - .2, W / 2 + .2, -.03, .0, z - .03, z + .03, f)
        k = max(2, round(W / 1.6))
        for i in range(k + 1):
            x = -W / 2 + W * i / k; mk.box(x - .025, x + .025, -.05, -.01, 0, h + .1, f); mk.tube([(x, -.03, h * .9), (x, -.7, 0)], .02, f, 4)
        mk.text(text, h, q, 0, .02, .12 + h * .45, .07, w)
    else:
        mk.text(text, h, q, 0, 0, h / 2, .06, w)


@kit
def tile_coping(mk, M):
    """short row of barrel tiles on a parapet, 0.5 m"""
    for i in range(2 if mk.lod < 2 else 1):
        x = -.125 + .25 * i if mk.lod < 2 else 0
        n = 6 if mk.lod == 0 else 3
        P = [(x + .125 * math.cos(math.pi * k / n), .02 + .085 * math.sin(math.pi * k / n)) for k in range(n + 1)] if mk.lod < 2 else [(.25, 0), (.25, .08), (-.25, .08), (-.25, 0)]
        mk.prism(P, -.36, .11, M['tile'][0])


@kit
def terrace(mk, M, w=3.7, d=1.75, H=3.0, glass=1, acc=0, last=0):
    """one bay of a hotel terrace: slab, partition walls, railing"""
    s = M['cornice']; t = .09
    mk.box(-w / 2, w / 2, 0, d, -.20, .0, s, .01); mk.box(-w / 2 + t, w / 2 - t, .02, d - .12, 0, .022, M['top'][0])
    for x in ([-w / 2 + t / 2] + ([w / 2 - t / 2] if last else [])):
        mk.prism([(0, 0), (d * .98, 0), (d * .98, 1.05), (d * .62, H - .22), (0, H - .22)], x - t / 2, x + t / 2, [M['wall'][30], M['wall'][33], M['wall'][35], M['wall'][30], M['wall'][34], M['wall'][30]][acc], 'yz')
    y = d - .08
    if glass:
        mk.box(-w / 2 + t, w / 2 - t, y - .008, y + .008, .08, .98, M['rail_glass']); mk.box(-w / 2 + t, w / 2 - t, y - .025, y + .025, .98, 1.02, M['steel'])
        mk.box(-w / 2 + t, w / 2 - t, y - .02, y + .02, .02, .07, M['steel'])
    else:
        f = M['frame'][0]; mk.box(-w / 2 + t, w / 2 - t, y - .025, y + .025, .97, 1.02, f)
        bars(mk, -w / 2 + t + .06, w / 2 - t - .06, y - .01, y + .01, .02, .98, round((w - .3) / (.12 if mk.lod == 0 else .4)), .018, f)


@kit
def terrace_set(mk, M, c=0):
    """a round metal table and two chairs, a cushion on one of them"""
    f = M['frame'][0]; n = 20 if mk.lod == 0 else 10
    if mk.lod == 2:
        mk.lathe([(.29, .68), (.29, .71)], 0, 0, f, 8, smooth=False); mk.box(-.03, .03, -.03, .03, 0, .68, f)
        for s in (-1, 1): mk.box(s * .42, s * .84, -.21, .21, .40, .45, f); mk.box(s * .80, s * .85, -.21, .21, .45, .84, f)
        return
    mk.lathe([(.28, .690), (.300, .692), (.304, .702), (.300, .712), (.28, .714)], 0, 0, f, n); mk.tube([(0, 0, .30), (0, 0, .69)], .018, f, 8)
    for k in range(3): a = k * math.tau / 3 + .5; ca, sa = math.cos(a), math.sin(a); mk.tube([(.0, .0, .34), (.05 * ca, .05 * sa, .22), (.16 * ca, .16 * sa, .10), (.24 * ca, .24 * sa, .012)], .011, f, 6)
    for s in (-1, 1): t = type(mk)(mk.lod); garden_chair(t, M, f, M['cloth'][c] if s > 0 else None); mk.merge(t, (s * .60, 0, 0), -s * math.pi / 2 + s * .12)


# ======================================================================== office towers
def garden_chair(mk, M, f, cushion=None, slats=None):
    """folding chair of bent tube with slats, looking to -Y (towards its table)... its back at +Y"""
    slats = slats or f; near = mk.lod == 0
    for s in (-1, 1):
        x = s * .20
        mk.tube([(x, -.23, .012), (x, -.19, .10), (x, .03, .43), (x, .17, .62), (x, .215, .72), (x, .235, .86)], .0105, f, 7); mk.tube([(x * .92, .25, .012), (x * .92, .20, .10), (x * .92, -.10, .425), (x * .92, -.205, .432)], .0105, f, 7)
    mk.tube([(-.20, .235, .86), (-.17, .24, .885), (.17, .24, .885), (.20, .235, .86)], .0105, f, 7); mk.tube([(-.20, -.21, .05), (.20, -.21, .05)], .008, f, 5); mk.tube([(-.185, .225, .05), (.185, .225, .05)], .008, f, 5)
    n = 8 if near else 4; mk.turned = True
    for i in range(n): y = -.205 + .40 * i / n; mk.box(-.215, .215, y, y + .40 / n - .010, .434, .446, slats, .003)
    for i in range(3 if near else 2): z = (.60, .69, .78)[i] if near else (.62, .76)[i]; y = .165 + (z - .60) * .30; g = .070 if near else .11; mk.prism([(y - .006, z), (y + .006, z - .002), (y + .006 + g * .28, z + g), (y - .006 + g * .28, z + g)], -.205, .205, slats, 'yz')
    mk.turned = False
    if cushion: mk.pad(-.20, .20, -.20, .18, .446, .490, .05, cushion, .018)


@kit
def curtain(mk, M, h=3.8, st='glass', i=0, tint=0, top=0):
    """3 m module of a curtain wall: vision glass with the office behind it, spandrel, mullions"""
    sp = M['spandrel'][tint % 4]; mt = M['skin_metal'][{'glass': 0, 'fins': 1, 'bands': 3, 'grid': 2}[st] if tint < 4 else tint - 4]
    sill, y = {'glass': .55, 'fins': .55, 'bands': 1.05, 'grid': .35}[st], .10
    if mk.lod == 2:
        mk.card((1.5, y, sill), (-1.5, y, sill), (-1.5, y, h), (1.5, y, h), M['office'][i]); mk.box(-1.5, 1.5, 0, y, 0, sill, sp if st != 'bands' else mt)
        return
    px = [(-1.5, 0), (0, 1.5)] if st in ('glass', 'fins') else [(-1.5, 1.5)]
    for a, b in px:
        u0, u1 = .5 - b / 3, .5 - a / 3
        mk.card((b, y - .02, sill), (a, y - .02, sill), (a, y - .02, h), (b, y - .02, h), M['office'][i], (u0, 0, u1, 1))
    if st == 'grid':                                                    # deep stone frame
        s = M['wall'][31] if tint % 2 else M['wall'][29]
        for x in (-1.5, 1.14):
            mk.box(x, x + .36, 0, .46, 0, h, s, .02)
        mk.box(-1.14, 1.14, 0, .42, 0, sill, s, .02)
        for x in (-.38, .38):
            mk.box(x - .025, x + .025, y - .02, y + .06, sill, h, mt)
        return
    if st == 'bands':                                                   # projecting light bands
        mk.box(-1.5, 1.5, 0, .34, 0, sill - .02, mt); mk.box(-1.5, 1.5, 0, .37, sill - .02, sill + .03, M['skin_metal'][1])
        for x in (-1.5, 0):
            mk.box(x - .02, x + .02, y - .02, y + .05, sill, h, M['skin_metal'][0])
        return
    mk.box(-1.5, 1.5, 0, y - .015, 0, sill, sp)
    for z in (0, sill):
        mk.box(-1.5, 1.5, y - .03, y + .03, z - .025 if z else 0, z + .025, mt)
    if mk.lod == 0 and st == 'glass':
        mk.box(-1.5, 1.5, y - .03, y + .02, 2.75, 2.785, mt)
    for x in (-1.5, 0):
        if st == 'fins':
            mk.box(x - .03, x + .03, y - .03, .52 if x else .34, 0, h, M['skin_metal'][1])
        else:
            mk.box(x - .03, x + .03, y - .03, y + .07, 0, h, mt)


@kit
def lobby(mk, M, h=7.6, door=0, i=0):
    """3 m module of a double-height ground floor"""
    f = M['skin_metal'][0]; y = .06
    if mk.lod == 2:
        mk.card((1.5, y, .1), (-1.5, y, .1), (-1.5, y, h - .5), (1.5, y, h - .5), M['display'][i % 6]); mk.box(-1.5, 1.5, 0, .3, h - .5, h, M['skin_metal'][1])
        return
    mk.card((1.5, y, .1), (-1.5, y, .1), (-1.5, y, 3.5), (1.5, y, 3.5), M['display'][i % 6]); mk.card((1.5, y, 3.5), (-1.5, y, 3.5), (-1.5, y, h - .5), (1.5, y, h - .5), M['office'][i % 6])
    mk.box(-1.5, 1.5, 0, .34, h - .5, h, M['skin_metal'][1], .01); mk.box(-1.5, 1.5, 0, .14, -.6, .12, M['dado'][5])
    mk.box(-1.72, -1.28, 0, .30, .0, h - .5, M['dado'][5], .02)
    for z in (2.6, 3.5, 5.3):
        mk.box(-1.28, 1.5, y, y + .07, z - .03, z + .03, f)
    mk.box(.07, .13, y, y + .09, .12, h - .5, f)
    if door:
        for x in (-.95, -.12, .3, 1.15):
            mk.box(x - .03, x + .03, y, y + .10, .12, 2.6, f)
        for x in (-.2, .38):
            mk.tube([(x, y + .15, .9), (x, y + .15, 1.7)], .016, M['steel'], 6)


@kit
def corner_post(mk, M, h=30.0, st='glass'):
    m = {'glass': M['skin_metal'][0], 'fins': M['skin_metal'][1], 'bands': M['skin_metal'][3], 'grid': M['wall'][29]}[st]
    q = {'glass': .14, 'fins': .22, 'bands': .36, 'grid': .46}[st]
    mk.box(-q, .04, -.04, q, 0, h, m, .015)


@kit
def crown(mk, M, st=0, tint=0):
    """3 m of the screen that hides the machines on top of a tower"""
    m = M['skin_metal'][[0, 1, 3, 2][st]]
    mk.box(-1.5, 1.5, -.32, .14, 1.55, 1.75, m)
    if st == 0:
        mk.box(-1.5, 1.5, .02, .06, 0, 1.55, M['spandrel'][tint % 4])
        for x in (-1.5, 0):
            mk.box(x - .03, x + .03, .0, .14, 0, 1.55, m)
    elif st == 1:
        n = 10 if mk.lod == 0 else 5 if mk.lod == 1 else 2
        for i in range(n):
            x = -1.5 + 3 * (i + .5) / n; mk.box(x - .03, x + .03, .0, .34, 0, 2.9, M['skin_metal'][1])
        mk.box(-1.5, 1.5, .02, .10, 2.75, 2.9, M['skin_metal'][1])
    else:
        n = 9 if mk.lod == 0 else 3
        for i in range(n):
            z = .1 + 1.4 * i / n; mk.prism([(.02, z), (.14, z + .02), (.14, z + .04), (.02, z + .10)], -1.5, 1.5, m, 'yz')


# ======================================================================== houses
@kit
def gutter(mk, M, L=2.0, p=.7, o=.45, st='frame:0'):
    """gutter and fascia under an eave (roof overhang o, slope p)"""
    k, _, i = st.partition(':'); m = M[k][int(i)] if i else M[k]
    z = -o * p
    if mk.lod == 2:
        mk.box(-L / 2, L / 2, o, o + .02, z - .12, z + .04, m); return
    mk.box(-L / 2, L / 2, o, o + .022, z - .13, z + .045, m)
    g = M['alu_dark'] if k == 'steel' else M['pipe'] if k == 'stone' else M['frame'][0] if st == 'frame:0' else M['alu_dark']
    n = 5 if mk.lod == 0 else 3; c = (o + .087, z + .02)
    out = [(c[0] - .062 * math.cos(math.pi * i / n), c[1] - .07 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    ins = [(c[0] + .052 * math.cos(math.pi * i / n), c[1] - .058 * math.sin(math.pi * i / n)) for i in range(n + 1)]
    mk.prism(out + ins, -L / 2, L / 2, g, 'yz')


@kit
def rake(mk, M, w=8.0, p=.7, o=.4, eo=.45, tile=2, board='frame:0'):
    """the roof carried over a gable: two sloping slabs with a barge board. z 0 = eaves height"""
    k, _, i = board.partition(':'); m = M[k][int(i)] if i else M[k]
    a, h = w / 2, w / 2 * p
    top = lambda x: .06 + (a - abs(x)) * p
    q = math.sqrt(1 + p * p); th = (.10 if tile != 5 else .26) * q
    for s in (-1, 1):
        e = s * (a + eo)
        mk.prism([(e, top(e) + .012), (0, h + .072), (0, h + .072 - th), (e, top(e) + .012 - th)], -.12, o, M['tile'][tile] if tile < 7 else M['tile'][0])
        if mk.lod < 2 and board != 'steel':
            b = .17 * q
            mk.prism([(e, top(e) - .03), (0, h + .03), (0, h + .03 - b), (e, top(e) - .03 - b)], o - .045, o + .012, m)
            if board in ('rafter', 'timber'):                           # purlin ends under the overhang
                for f in (.0, .5, .92):
                    x = s * a * f; z = top(x) - th - .02
                    mk.box(x - .06, x + .06, -.05, o - .05, z - .16, z, M['timber'], .008)


@kit
def gable_window(mk, M, st=0, fr=0):
    """0 round louvred vent, 1 small casement, 2 hatch or loft door"""
    f = M['frame'][fr if fr < 5 else 0]; w = M['frame'][0]
    if st == 0:
        mk.lathe([(.36, 0), (.36, .05), (.27, .05), (.27, .02)], 0, 0, w, 22, z=0, axis='y', smooth=False); mk.lathe([(.27, 0), (.27, .015)], 0, 0, M['plastic_dark'], 18, axis='y', smooth=False)
        if mk.lod == 0:
            for i in range(-3, 4):
                z = i * .075; a = math.sqrt(.27 ** 2 - z * z); mk.box(-a, a, .012, .04, z - .02, z + .02, w)
    elif st == 1:
        mk.card((.36, .02, -.5), (-.36, .02, -.5), (-.36, .02, .5), (.36, .02, .5), M['pane'][3])
        for a, b, c, d in ((-.44, -.36, -.58, .58), (.36, .44, -.58, .58), (-.36, .36, .5, .58), (-.36, .36, -.58, -.5), (-.02, .02, -.5, .5), (-.36, .36, .10, .13)):
            mk.box(a, b, 0, .055, c, d, f if a > -.1 and b < .1 or c == .10 else w if fr == 0 else f)
        mk.box(-.5, .5, 0, .10, -.63, -.58, w if fr == 0 else M['stone'])
    else:
        for a, b, c, d in ((-.48, -.40, -.6, .6), (.40, .48, -.6, .6), (-.48, .48, .6, .68), (-.48, .48, -.68, -.6)):
            mk.box(a, b, 0, .05, c, d, w)
        n = 6 if mk.lod == 0 else 2
        for i in range(n):
            x = -.40 + .8 * i / n; mk.box(x + .005, x + .8 / n - .005, 0, .03, -.6, .6, M['fence_wood'][2])
        mk.tube([(-.38, .038, -.55), (.38, .038, .55)], .022, w, 4)


@kit
def house_door(mk, M, w=1.1, h=2.15, c=0, num=1):
    """front door with side light, letter plate, number and a mat"""
    y = -.12; m, f = M['door_col'][c], M['frame'][0]
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-.06, 0), (-.06, .10), (0, .10)], f)
    for a, b, t in ((-w / 2 - .11, -w / 2, .03), (w / 2, w / 2 + .11, .03)):
        mk.box(a, b, 0, t, 0, h + .02, f)
    mk.box(-w / 2 - .16, w / 2 + .16, 0, .06, h, h + .15, f, .01); mk.box(-w / 2, w / 2, -.12, .10, -.10, .02, M['granite'])
    mk.box(-w / 2 + .06, w / 2 - .06, y + .02, y + .065, .02, h - .06, m)
    W = w - .12
    if mk.lod < 2:
        for x0, x1, z0, z1 in ((-.36, -.05, .22, .85), (.05, .36, .22, .85), (-.36, -.05, .98, 1.45), (.05, .36, .98, 1.45)):
            mk.box(x0 * W, x1 * W, y + .06, y + .078, z0, z1, m, .014)
        mk.card((.36 * W, y + .068, 1.58), (-.36 * W, y + .068, 1.58), (-.36 * W, y + .068, h - .2), (.36 * W, y + .068, h - .2), M['pane'][1])
        for x in (-.12 * W, .12 * W):
            mk.box(x - .01, x + .01, y + .06, y + .08, 1.58, h - .2, m)
        mk.box(-.13, .13, y + .066, y + .076, .90, .95, M['brass']); mk.lathe([(.012, 0), (.03, .03), (.026, .055), (.0, .06)], w / 2 - .14, y + .065, M['brass'], 10, z=1.04, axis='y')
    if mk.lod == 0:
        mk.text(str(num), .14, M['brass'], w / 2 + .28, 0, 1.75, .012)
        mk.box(-.38, .38, .14, .62, .0, .018, M['straw'])


@kit
def porch(mk, M, w=2.6, d=1.55, h=2.65, tile=2):
    """small gabled porch on two posts with a step"""
    f = M['frame'][0]; a = w / 2; t = M['tile'][tile] if tile < 7 else M['tile'][2]
    mk.box(-a, a, 0, d, -.45, -.02, M['g_drive'], .012)
    for x in (-a + .12, a - .12):
        mk.box(x - .08, x + .08, d - .22, d - .06, 0, .85, M['wall'][28]); mk.box(x - .06, x + .06, d - .20, d - .08, .85, h, f, .008); mk.box(x - .09, x + .09, d - .23, d - .05, h - .12, h, f)
    mk.box(-a, a, d - .24, d - .04, h, h + .18, f); mk.box(-a, -a + .12, 0, d - .1, h, h + .18, f); mk.box(a - .12, a, 0, d - .1, h, h + .18, f)
    p = .62; e = a + .20; R = h + .18 + a * p
    mk.prism([(-a, h + .18), (a, h + .18), (0, R)], d - .16, d - .10, f)
    for s in (-1, 1):
        mk.prism([(s * e, h + .18 - .20 * p), (0, R), (0, R + .10), (s * e, h + .28 - .20 * p)], 0, d + .14, t)
        mk.prism([(s * e, h + .10 - .20 * p), (0, R - .06), (0, R + .06), (s * e, h + .24 - .20 * p)], d + .10, d + .155, f)
    mk.lathe([(.05, h - .22), (.075, h - .10), (.03, h - .02)], 0, d * .5, M['bulb'], 10)


# ======================================================================== village, old town
@kit
def lintel(mk, M, w=1.0, st='wood'):
    if st == 'wood':
        mk.box(-w / 2 - .20, w / 2 + .20, -.06, .035, .0, .20, M['timber'], .012)
    else:
        n = 5; e = .16
        for i in range(n):
            a, b = -w / 2 - e + (w + 2 * e) * i / n, -w / 2 - e + (w + 2 * e) * (i + 1) / n; mk.box(a + .006, b - .006, -.06, .03 + (.02 if i == 2 else 0), 0, .25 + (.05 if i == 2 else 0), M['stone'], .010)


@kit
def plank_door(mk, M, w=1.0, h=2.0, c=0, num=1):
    """boarded cottage door with strap hinges, two-part like a stable door"""
    y = -.24; m = M['door_col'][c] if c != 3 else M['fence_wood'][0]
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-.08, 0), (-.08, .10), (0, .10)], M['timber'])
    mk.box(-w / 2 - .1, w / 2 + .1, -.24, .16, -.35, .015, M['granite'], .015)
    n = 6 if mk.lod == 0 else 1
    for z0, z1 in ((.02, 1.08), (1.10, h - .08)):
        for i in range(n):
            x = -w / 2 + .08 + (w - .16) * i / n; mk.box(x + .004, x + (w - .16) / n - .004, y + .03, y + .07, z0, z1, m, .006)
    if mk.lod < 2:
        for z in (.3, .85, 1.3, 1.75):
            mk.box(-w / 2 + .08, w / 2 - .28, y + .07, y + .08, z, z + .045, M['iron'])
        mk.lathe([(.05, 0), (.05, .008)], w / 2 - .17, y + .07, M['iron'], 10, z=1.02, axis='y'); mk.tube([(w / 2 - .17, y + .10, .96), (w / 2 - .17, y + .10, 1.08)], .012, M['iron'], 5)
    if mk.lod == 0:
        mk.box(w / 2 + .20, w / 2 + .42, 0, .02, 1.6, 1.76, M['letters'], .003); mk.text(str(num), .11, M['iron'], w / 2 + .31, .02, 1.68, .004)


@kit
def door_hood(mk, M, w=1.6, tile=3):
    t = M['tile'][tile] if tile < 7 else M['tile'][3]
    mk.prism([(0, .42), (.72, .0), (.72, .07), (0, .50)], -w / 2, w / 2, t, 'yz'); mk.prism([(0, .40), (.70, -.02), (.70, -.07), (0, .33)], -w / 2 + .05, w / 2 - .05, M['timber'], 'yz')
    for x in (-w / 2 + .12, w / 2 - .18):
        mk.box(x, x + .06, 0, .06, -.38, .33, M['timber']); mk.prism([(.06, -.34), (.55, .0), (.55, .06), (.45, .06), (.06, -.20)], x, x + .06, M['timber'], 'yz')


@kit
def ivy(mk, M, w=1.7, h=3.4, seed=0, flower=0):
    """climber on a wall: branching stems, and a thick coat of leaves that thins out towards its edge"""
    from nature_kits import cell
    rnd = random.Random(seed + 91); top = [rnd.uniform(.62, 1.0) for _ in range(9)]; near = mk.lod == 0
    edge = lambda u: (lambda q: top[int(q)] * (1 - q % 1) + top[min(int(q) + 1, 8)] * (q % 1))((u + .5) * 7.99) * h
    if mk.lod < 2:
        for i in range(6 if near else 3):
            u = 0.0; g = (i + .5) / (6 if near else 3) - .5; P = [(rnd.uniform(-.08, .08), .025, 0)]
            for k in range(1, 7): u = g * k / 6 + rnd.uniform(-.03, .03); P.append((max(-.47, min(.47, u)) * w, .025, edge(u) * .92 * k / 6))
            mk.tube(P, .020 - .002 * i, M['bark_world']['oak'], 5)
    n = int({0: 400, 1: 84, 2: 17}[mk.lod] * w * h / 3); s0 = {0: .21, 1: .42, 2: .90}[mk.lod]
    for i in range(n):
        u = rnd.uniform(-.5, .5); t = edge(u); z = .04 + (t - .06) * rnd.random() ** .85; x = u * w * (.62 + .38 * min(1, z / h * 1.6))
        thin = min(1, (t - z) / .35 + .35); y = rnd.uniform(.035, .05 + .11 * thin); s = s0 * rnd.uniform(.75, 1.25) * (.7 + .3 * thin); a = rnd.uniform(-1.6, 1.6); k = rnd.uniform(-.5, .5); c, q = math.cos(a) * s / 2, math.sin(a) * s / 2
        P = lambda p, r: (max(-w / 2, min(w / 2, x + p * c - r * q)), max(.012, y + k * s * r * .5 + p * .2 * s), max(.01, z + p * q + r * c)); f = flower and rnd.random() < .30
        m = lambda p, r: (lambda v: tuple(o / math.sqrt(sum(e * e for e in v)) for o in v))((p * .45 + rnd.uniform(-.25, .25), 1.0, .35 + r * .35))
        mk.card(P(1, -1), P(-1, -1), P(-1, 1), P(1, 1), M['geranium'] if f else M['leaf']['hedge'], cell(rnd), n=[m(1, -1), m(-1, -1), m(-1, 1), m(1, 1)])


@kit
def joist_end(mk, M):
    mk.box(-.07, .07, .10, .22, .02, .17, M['timber'], .015)


@kit
def timber_bay(mk, M, w=2.5, h=2.6, win=None, st=0):
    """one bay of half-timbering laid on the render: posts, rails, braces. win: [width, height of the sill, height]"""
    m = M['timber']; d = .055; q = .09
    B = lambda x0, x1, z0, z1: mk.box(x0, x1, -.02, d, z0, z1, m, .008)
    B(-w / 2, -w / 2 + q, 0, h); B(w / 2 - q, w / 2, 0, h); B(-w / 2 + q, w / 2 - q, 0, .13); B(-w / 2 + q, w / 2 - q, h - .14, h)

    def brace(x0, z0, x1, z1, t=.13):
        L = math.hypot(x1 - x0, z1 - z0); nx, nz = -(z1 - z0) / L * t / 2, (x1 - x0) / L * t / 2
        mk.prism([(x0 + nx, z0 + nz), (x1 + nx, z1 + nz), (x1 - nx, z1 - nz), (x0 - nx, z0 - nz)], -.02, d - .008, m)
    a = w / 2 - q
    if win:
        ww, s, wh = win; e = ww / 2
        B(-e - .12, -e, .13, h - .14); B(e, e + .12, .13, h - .14); B(-a, a, s - .15, s - .035) if st != 1 else (B(-a, -e - .12, s - .15, s - .035), B(e + .12, a, s - .15, s - .035), B(-e, e, s - .15, s - .035))
        if s + wh < h - .2: B(-e, e, s + wh, s + wh + .10)
        if a - e - .12 > .22:
            for k in (-1, 1):
                if st == 0: brace(k * (a - .04), .16, k * (e + .16), s - .18) if s > .6 else None
                elif st == 1: brace(k * (e + .16), .16, k * (a - .04), s - .18) if s > .6 else None
                if st != 2: brace(k * (a - .04), s + .05, k * (e + .16), h - .20)
        if s > .5 and st != 0:                                          # St Andrew's cross under the window
            brace(-e + .04, .16, e - .04, s - .18, .09); brace(e - .04, .16, -e + .04, s - .18, .09)
    else:
        B(-a, a, h * .45, h * .45 + .11); brace(-a + .05, .16, a - .05, h * .44, .13); brace(-a + .05, h - .18, a - .05, h * .45 + .14, .13)


@kit
def gable_frame(mk, M, w=8.0, p=1.2):
    """half-timbering of a gable"""
    m = M['timber']; H = w / 2 * p; d = .055
    y = lambda z: w / 2 * (1 - z / H)
    for f in (.0, .20, .42, .66):
        z = H * f; a = y(z + .16) - .05
        if a > .3: mk.box(-a, a, -.02, d, z, z + .14, m, .008)
    n = max(3, round(w / 1.15))
    for i in range(1, n):
        x = -w / 2 + w * i / n; top = H * (1 - abs(x) * 2 / w) - .16
        if top > .4:
            for z0, z1 in ((.14, H * .20), (H * .20 + .14, H * .42), (H * .42 + .14, H * .66), (H * .66 + .14, H)):
                if min(z1, top) - z0 > .15 and not (abs(x) < .6 and z0 > .1 and z0 < H * .6): mk.box(x - .055, x + .055, -.02, d - .008, z0, min(z1, top), m)
    for s in (-1, 1):
        mk.prism([(s * w * .40, .14), (s * (w * .40 - .16), .14), (s * w * .27, H * .20), (s * (w * .27 + .13), H * .20)], -.02, d - .012, m)


@kit
def louvre(mk, M, w=1.1, h=2.9, z=0.0):
    """sound louvres of a bell opening"""
    mk.prism(outline(w, h, z, 'round', seg=10 if mk.lod == 0 else 6), -.46, -.44, M['plastic_dark'])
    n = 11 if mk.lod == 0 else 5
    for i in range(n):
        q = z + .1 + (h - w / 2 - .1) * i / n; mk.prism([(-.40, q + .20), (-.14, q), (-.11, q + .02), (-.37, q + .22)], -w / 2, w / 2, M['timber'], 'yz')
    mk.box(-.05, .05, -.24, -.10, z, z + h - .05, M['stone'])


@kit
def clock(mk, M, r=.8):
    mk.lathe([(r + .1, 0), (r + .1, .06), (r, .09), (r, .05)], 0, 0, M['brass'], 32 if mk.lod == 0 else 16, axis='y')
    mk.card((r * .98, .06, -r * .98), (-r * .98, .06, -r * .98), (-r * .98, .06, r * .98), (r * .98, .06, r * .98), M['clockface']) if mk.lod == 2 else \
        mk.add([(r * math.cos(k * math.tau / 32), .06, r * math.sin(k * math.tau / 32)) for k in range(32)], [tuple(reversed(range(32)))], M['clockface'],
               uvs=[(.5 - .5 * math.cos(k * math.tau / 32), .5 + .5 * math.sin(k * math.tau / 32)) for k in range(32)], closed=False)
    for a, l, t in ((.9, .5, .05), (2.6, .74, .035)):
        mk.prism([(-math.sin(a) * t * r, math.cos(a) * t * r), (math.cos(a) * l * r, math.sin(a) * l * r), (math.sin(a) * t * r, -math.cos(a) * t * r)], .068, .08, M['iron'])


@kit
def stained(mk, M, w=1.2, h=4.4, z=2.6, rec=.35, i=0):
    """church window: stained glass, stone mullion and tracery"""
    y = -rec + .04 if mk.lod < 2 else .012
    o = outline(w, h, z, 'round', seg=14 if mk.lod == 0 else 8)
    mk.add(P3(o, y), [tuple(reversed(range(len(o))))], M['stained'][i], uvs=[(.5 - a / w, (q - z) / h) for a, q in o], closed=False)
    if mk.lod == 2: return
    s = M['stone']; k = 1 if w < 1.5 else 2; sp = z + h - w / 2
    if w > .7:
        for j in range(1, k + 1):
            x = -w / 2 + w * j / (k + 1); mk.box(x - .035, x + .035, y, y + .10, z, sp + .02, s)
        r = w / (k + 1) / 2
        for j in range(k + 1):
            cx = -w / 2 + r * (2 * j + 1); mk.tube([(cx + r * math.cos(q * math.pi / 8), y + .05, sp - .02 + r * math.sin(q * math.pi / 8)) for q in range(9)], .035, s, 5)
        mk.tube([(.21 * w * math.cos(q * math.tau / 14), y + .05, sp + w * .23 + .2 * w * math.sin(q * math.tau / 14)) for q in range(14)], .03, s, 5, closed=True)
    mk.prism([(-rec, z), (.10, z - .10), (.10, z - .16), (-rec, z - .16)], -w / 2 - .06, w / 2 + .06, s, 'yz')


@kit
def church_door(mk, M, w=1.7, h=3.0):
    y = -.5; o = outline(w, h, 0, 'round', seg=14 if mk.lod == 0 else 8)
    mk.turned = True; mk.prism(o, y, y + .06, M['fence_wood'][2]); mk.turned = False; mk.box(-w / 2 - .1, w / 2 + .1, -.5, .35, -.5, .02, M['granite'], .015)
    if mk.lod < 2:
        for s in (-1, 1):
            for z in (.45, 1.25, 2.0):
                mk.box(s * .06, s * (w / 2 - .06), y + .06, y + .075, z, z + .06, M['iron'])
                if mk.lod == 0:
                    for k in (.35, .6):
                        x = s * (w / 2) * k; mk.tube([(x, y + .07, z + .03), (x - s * .10, y + .07, z + .16), (x - s * .02, y + .07, z + .20)], .014, M['iron'], 5); mk.tube([(x, y + .07, z + .03), (x - s * .10, y + .07, z - .10), (x - s * .02, y + .07, z - .14)], .014, M['iron'], 5)
        mk.box(-.012, .012, y + .06, y + .075, 0, h - .05, M['plastic_dark']); mk.tube([(.14 + .06 * math.cos(q * math.tau / 12), y + .09, 1.1 + .06 * math.sin(q * math.tau / 12)) for q in range(12)], .012, M['iron'], 5, closed=True)


@kit
def buttress(mk, M, h=7.0):
    m = M['wall'][19]; s = M['stone']
    mk.prism([(0, -1), (1.15, -1), (1.15, h * .5), (.70, h * .5 + .55), (.70, h * .86), (0, h)], -.32, .32, m, 'yz')
    mk.prism([(.70, h * .5 + .50), (1.22, h * .5 - .10), (1.22, h * .5 - .01), (.70, h * .5 + .61)], -.36, .36, s, 'yz')
    mk.prism([(0, h - .02), (.77, h * .86 - .10), (.77, h * .86), (0, h + .09)], -.36, .36, s, 'yz')


@kit
def barn_door(mk, M, w=3.4, h=3.6, c=0):
    """double doors with Z braces"""
    y = -.2; m = M['fence_wood'][2] if c == 0 else M['door_col'][2]; e = M['frame'][0] if c == 0 else m
    for s in (-1, 1):
        a, b = sorted((s * .01, s * (w / 2 - .02)))
        n = 8 if mk.lod == 0 else 2
        for i in range(n):
            x = a + (b - a) * i / n; mk.box(x + .004, x + (b - a) / n - .004, y, y + .05, .04, h - .03, m)
        for z in (.05, h / 2 - .08, h - .20):
            mk.box(a, b, y + .05, y + .085, z, z + .16, e)
        for x in (a, b - .14):
            mk.box(x, x + .14, y + .05, y + .085, .05, h - .04, e)
        if mk.lod < 2:
            for z0, z1 in ((.21, h / 2 - .08), (h / 2 + .08, h - .20)):
                x0, x1 = (a + .14, b - .14) if s > 0 else (b - .14, a + .14); d = .10 * (1 if x1 > x0 else -1)
                mk.prism([(x0, z0), (x0 + d, z0), (x1, z1), (x1 - d, z1)], y + .05, y + .08, e)


# ======================================================================== industry
@kit
def dock(mk, M, w=2.4, h=2.7, n=1, open=0):
    """loading dock: sectional door, rubber shelter, bumpers, number. The floor is 1 m above the yard"""
    y = -.15; r = M['rubber']
    if open:
        mk.card((w / 2, y - .0, 1.0), (-w / 2, y, 1.0), (-w / 2, y, 1.0 + h), (w / 2, y, 1.0 + h), M['cont_hole']); mk.box(-w / 2, w / 2, y, y + .05, 1.0 + h - .5, 1.0 + h, M['frame'][0])
    else:
        for i in range(5):
            z = 1.0 + h * i / 5; mk.box(-w / 2, w / 2, y, y + .05, z + .008, z + h / 5 - .008, M['frame'][0], .006)
        for x in (-.55, .55): mk.box(x - .28, x + .28, y + .05, y + .06, 1.0 + h * .64, 1.0 + h * .76, M['shop_glass'])
    for a, b in ((-w / 2 - .42, -w / 2 + .02), (w / 2 - .02, w / 2 + .42)):
        mk.box(a, b, 0, .55, .92, 1.0 + h + .1, r, .03)
        x = a if a < 0 else b - .10; mk.box(x, x + .10, .55, .556, 1.1, 1.0 + h, M['machine_yellow'])
    mk.box(-w / 2 - .42, w / 2 + .42, 0, .58, 1.0 + h, 1.0 + h + .55, r, .03)
    mk.box(-w / 2 - .5, w / 2 + .5, 0, .16, -.6, .92, M['concrete'], .01); mk.box(-w / 2 + .15, w / 2 - .15, .10, .62, .90, .98, M['steel'])
    for x in (-w / 2 + .05, w / 2 - .05): mk.box(x - .13, x + .13, .16, .32, .45, .90, r, .02)
    if mk.lod == 0: mk.text(str(n), .55, M['letters'], 0, .59, 1.0 + h + .28, .01)


@kit
def steel_door(mk, M, w=1.0, h=2.1, c=0):
    y = -.12; mk.sweep(P3(outline(w, h), y), [(0, 0), (-.05, 0), (-.05, .12), (0, .12)], M['frame'][3]); mk.box(-w / 2 + .05, w / 2 - .05, y + .02, y + .06, 0, h - .05, M['door_col'][c], .004)
    mk.box(-.12, .12, y + .06, y + .065, 1.35, 1.75, M['shop_glass']); mk.box(w / 2 - .22, w / 2 - .10, y + .06, y + .11, 1.0, 1.03, M['steel']); mk.box(-w / 2 - .1, w / 2 + .1, 0, .9, -.4, -.0, M['concrete'], .01)


@kit
def light_band(mk, M, L=3.0, h=1.1):
    mk.card((L / 2 - .05, .035, .05), (-L / 2 + .05, .035, .05), (-L / 2 + .05, .035, h - .05), (L / 2 - .05, .035, h - .05), M['pane'][2])
    for z in (0, h): mk.box(-L / 2, L / 2, 0, .07, z - .05, z + .05, M['metal_trim'])
    for x in (-L / 2, 0, L / 2 - .05): mk.box(x, x + .05, 0, .06, .05, h - .05, M['metal_trim'])


@kit
def wall_fan(mk, M):
    m = M['steel']; mk.box(-.45, .45, 0, .22, -.45, .45, m, .02); mk.lathe([(.38, .22), (.38, .225)], 0, 0, M['cont_hole'], 20, axis='y', smooth=False)
    if mk.lod == 0:
        for k in range(5):
            a = k * math.tau / 5; mk.prism([(0, 0), (.36 * math.cos(a), .36 * math.sin(a)), (.36 * math.cos(a + .6), .36 * math.sin(a + .6))], .228, .238, M['alu_dark'])
        for r in (.12, .24, .36): mk.tube([(r * math.cos(k * math.tau / 18), .26, r * math.sin(k * math.tau / 18)) for k in range(18)], .006, m, 4, closed=True)


@kit
def sawtooth(mk, M, L=20.0, w=5.2):
    """one tooth of a north-light roof, along Y; the glazed side looks to -X"""
    h = 2.5; a = w / 2; b = L / 2
    for y in (-b, b - .25): mk.prism([(-a, -.02), (a, -.02), (a, .15), (-a, h)], y, y + .25, M['wall'][26])
    vs = [(-a, -b + .1, h - .12), (a, -b + .1, .05), (a, b - .1, .05), (-a, b - .1, h - .12)]
    mk.add(vs + [(x, y, z + .14) for x, y, z in vs], [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], M['tile'][6])
    n = max(2, round((L - .5) / 1.6)); q = (L - .5) / n
    mk.box(-a - .06, -a + .06, -b, b, 0, .32, M['wall'][26]); mk.box(-a - .08, -a + .06, -b, b, h - .12, h + .03, M['metal_trim'])
    for i in range(n):
        y = -b + .25 + q * i; mk.card((-a - .01, y + q, .32), (-a - .01, y, .32), (-a - .01, y, h - .12), (-a - .01, y + q, h - .12), M['pane'][i % 8])
        if mk.lod < 2:
            mk.box(-a - .05, -a + .03, y - .04, y + .04, .32, h - .12, M['metal_trim']); mk.box(-a - .04, -a + .02, y, y + q, 1.25, 1.30, M['metal_trim'])


# ======================================================================== on the roofs
@kit
def water_tower(mk, M):
    """timber tank on a steel frame, New York style"""
    ir = M['iron']; w = M['fence_wood'][1]
    for x in (-1.0, 1.0):
        for y in (-1.0, 1.0):
            mk.box(x - .07, x + .07, y - .07, y + .07, 0, 2.6, ir)
        mk.tube([(x, -1, .2), (x, 1, 2.4)], .025, ir, 4); mk.tube([(-1, x, .2), (1, x, 2.4)], .025, ir, 4); mk.tube([(x, 1, .2), (x, -1, 2.4)], .025, ir, 4); mk.tube([(1, x, .2), (-1, x, 2.4)], .025, ir, 4)
    for i in range(5): mk.box(-1.35, 1.35, -1.2 + i * .6 - .06, -1.2 + i * .6 + .06, 2.6, 2.78, ir)
    n = 20 if mk.lod == 0 else 10
    mk.prism([(1.45 * math.cos(k * math.tau / n), 1.45 * math.sin(k * math.tau / n)) for k in range(n)], 2.78, 5.6, w, 'xy')
    if mk.lod < 2:
        for z in (3.0, 3.35, 3.75, 4.25, 4.8, 5.35): mk.tube([(1.465 * math.cos(k * math.tau / n), 1.465 * math.sin(k * math.tau / n), z) for k in range(n)], .018, ir, 4, closed=True)
    mk.lathe([(1.62, 5.58), (1.62, 5.64), (.06, 6.75), (.02, 6.9)], 0, 0, M['tile'][4], n, smooth=False)
    mk.tube([(0, 0, 0), (0, 0, 2.8)], .10, M['pipe'], 8); mk.box(1.45, 1.55, -.18, .18, 0, 5.6, ir) if mk.lod == 2 else [mk.box(1.47, 1.51, y - .02, y + .02, 0, 5.9, ir) for y in (-.18, .18)] + [mk.box(1.475, 1.505, -.18, .18, .3 + i * .32, .33 + i * .32, ir) for i in range(17)]


@kit
def hvac(mk, M, n=2):
    """rooftop air handling units"""
    for i in range(n):
        x = (i - (n - 1) / 2) * 1.75; m = M['ac']
        mk.box(x - .75, x + .75, -.85, .85, .22, 1.55, m, .02); mk.box(x - .7, x + .7, -.8, .8, 0, .22, M['alu_dark'])
        mk.lathe([(.55, 1.55), (.55, 1.68), (.50, 1.68), (.50, 1.60)], x, 0, M['alu_dark'], 20, smooth=False); mk.lathe([(.5, 1.56), (.5, 1.585)], x, 0, M['cont_hole'], 16, smooth=False)
        if mk.lod == 0:
            for k in range(4):
                a = k * math.pi / 2; mk.prism([(x, 0), (x + .47 * math.cos(a), .47 * math.sin(a)), (x + .47 * math.cos(a + .7), .47 * math.sin(a + .7))], 1.60, 1.615, M['steel'], 'xy')
            for s in (-1, 1): bars(mk, x - .65, x + .65, s * .85, s * .862, .4, 1.4, 12, .025, M['ac_dark'], False)
    mk.tube([(-.6, .85, .5), (-.6, 1.25, .5), (-.6, 1.25, .12), (-.6 + n * .9, 1.25, .12)], .06, M['pipe'], 6)


@kit
def cooling_tower(mk, M):
    m = M['tank']; mk.box(-1.7, 1.7, -1.4, 1.4, .3, 2.5, m, .03)
    for x in (-1.5, 1.5): mk.box(x - .1, x + .1, -1.3, 1.3, 0, .3, M['iron'])
    for s in (-1, 1): bars(mk, -1.6, 1.6, s * 1.4, s * 1.43, .5, 1.7, 11 if mk.lod == 0 else 5, .06, M['ac_dark'], False)
    for x in (-.85, .85): mk.lathe([(.72, 2.5), (.66, 2.8), (.72, 3.15), (.66, 3.15), (.62, 2.8), (.62, 2.62)], x, 0, m, 20); mk.lathe([(.62, 2.55), (.62, 2.6)], x, 0, M['cont_hole'], 14, smooth=False)


@kit
def mast(mk, M, h=14.0):
    r = M['sign'][0]; w = M['frame'][0]; a = .45
    for k in range(3):
        q = k * math.tau / 3; mk.tube([(a * math.cos(q), a * math.sin(q), 0), (.05 * math.cos(q), .05 * math.sin(q), h)], .035, w, 5)
    n = 14 if mk.lod < 2 else 4
    for i in range(n):
        z = h * i / n; f = a + (.05 - a) * i / n; g = a + (.05 - a) * (i + 1) / n
        for k in range(3):
            q, p = k * math.tau / 3, (k + 1) * math.tau / 3; mk.tube([(f * math.cos(q), f * math.sin(q), z), (g * math.cos(p), g * math.sin(p), z + h / n)], .014, r if i % 4 < 2 else w, 3)
    mk.tube([(0, 0, h - .3), (0, 0, h + 2.4)], .025, w, 5); mk.lathe([(.07, h + 2.4), (.09, h + 2.5), (.05, h + 2.62)], 0, 0, M['lamp_red'], 8)
    for z, q in ((h * .5, 0), (h * .62, 2.2)): mk.lathe([(.05, 0), (.42, .12), (.42, .16), (.05, .1)], .3 * math.cos(q), .35 + .1 * math.sin(q), w, 14, z=z, axis='y')


@kit
def bmu(mk, M):
    """window cleaning crane"""
    m = M['machine_yellow']; mk.box(-1.2, 1.2, -.6, .6, .15, 1.2, M['ac'], .03)
    for x in (-1.0, 1.0): mk.box(x - .1, x + .1, -1.8, 1.8, 0, .12, M['steel'])
    mk.box(-.2, .2, -.2, .2, 1.2, 2.1, m, .02); mk.tube([(0, -1.2, 1.9), (0, 0, 2.1), (0, 2.4, 2.9)], .11, m, 6); mk.box(-.9, .9, 2.3, 2.45, 2.75, 2.9, m)


@kit
def roof_garden(mk, M, seed=0):
    """planter box with grasses and a seat"""
    from nature_kits import tuft
    rnd = random.Random(seed); w = M['deck']
    for x0, x1, y0, y1 in ((-1.4, 1.4, -.5, -.44), (-1.4, 1.4, .44, .5), (-1.4, -1.34, -.5, .5), (1.34, 1.4, -.5, .5)): mk.box(x0, x1, y0, y1, 0, .55, w)
    mk.box(-1.34, 1.34, -.44, .44, 0, .48, M['soil'])
    for i in range(7): tuft(mk, M, -1.1 + i * .37, rnd.uniform(-.15, .15), .48, rnd.uniform(.55, 1.0), rnd, 'hedge')
    mk.box(-1.4, 1.4, .5, .95, .38, .44, w); [mk.box(x - .04, x + .04, .55, .9, 0, .38, M['steel']) for x in (-1.2, 1.2)]


@kit
def sunbeds(mk, M, seed=0):
    from place_kits import lounger
    for s in (-1, 1): lounger(mk, M, s * .55, 0, seed + (s > 0))


@kit
def roof_pool(mk, M):
    w, d = 3.2, 1.9; t = M['pool_tile']
    mk.box(-w - .55, w + .55, -d - .55, d + .55, 0, .10, M['deck'])
    for a, b, c, e in ((-w - .25, w + .25, -d - .25, -d), (-w - .25, w + .25, d, d + .25), (-w - .25, -w, -d, d), (w, w + .25, -d, d)): mk.box(a, b, c, e, .1, .75, t, .02)
    mk.box(-w, w, -d, d, .1, .66, M['pool_water'])
    for y in (-.25, .25): mk.tube([(w - .3, y, .5), (w - .3, y, 1.25), (w + .1, y, 1.35), (w + .45, y, 1.2), (w + .45, y, .1)], .022, M['steel'], 6)
