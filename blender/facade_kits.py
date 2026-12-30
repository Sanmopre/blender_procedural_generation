"""Facade kit pieces (see scripts/facade.py for where they go). Every function gets a Mesh, the materials and its
own parameters; the planner refers to a piece by name + parameters, so only the variants in use are built.

Local frame: origin on the wall plane at floor level, centred on the opening; +X along the wall (to the LEFT when
looking at the facade), +Y outward, +Z up. mk.lod: 0 close, 1 lighter, 2 flat shapes on the
wall; mk.mid marks the richer version of 2, for middle distances: frames, surrounds, sills and hoods without depth in the wall.
"""
import math, random

R = 0.20          # window reveal
SQ = lambda r: [(-r, -r), (r, -r), (r, r), (-r, r)]


# small print on the pieces, in the language of the style (build.py)
WORDS = {'garage': 'VADO', 'garage2': 'PERMANENTE'}
LANGUAGES = {'en': {'garage': 'GARAGE', 'garage2': 'NO PARKING'}, 'de': {'garage': 'AUSFAHRT', 'garage2': 'FREIHALTEN'}}


def outline(w, h, z=0.0, arch='flat', grow=0.0, seg=14):
    """opening outline, bottom right -> up -> over -> bottom left (open at the bottom)"""
    a, t = w / 2 + grow, z + h
    if arch == 'round':
        c = t - w / 2
        return [(a, z)] + [(a * math.cos(q * math.pi / seg), c + a * math.sin(q * math.pi / seg)) for q in range(seg + 1)] + [(-a, z)]
    if arch == 'segment':
        s = w * .13; r = (w * w / 4 + s * s) / (2 * s); c = t - r
        half = math.asin(w / 2 / r); rr = r + grow
        k = seg // 2
        return [(a, z)] + [(rr * math.sin(half * (1 - 2 * q / k)), c + rr * math.cos(half * (1 - 2 * q / k))) for q in range(k + 1)] + [(-a, z)]
    return [(a, z), (a, t + grow), (-a, t + grow), (-a, z)]


def P3(pts, y):
    return [(x, y, z) for x, z in pts]


def band(mk, inner, outer, y, m):
    """flat strip between two outlines with the same number of points"""
    n = len(inner)
    mk.add(P3(inner, y) + P3(outer, y), [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], m, closed=False)


def cutter(mk, M, w, h, z=0.0, arch='flat', rec=R):
    mk.prism(outline(w, h, z, arch), -rec, 0.6, None)


# ======================================================================== windows
def pane(mk, M, w, h, z=0.0, arch='flat', i=0, rec=R, disp=False, lit=False):
    """what is seen through the glass: one picture over the whole opening. lit: one of the windows that light up at night"""
    y = .015 if mk.lod == 2 else -rec + .035
    o = outline(w, h, z, arch, seg=14 if mk.lod == 0 else 6)
    m = M['display' if disp else 'pane_lit' if lit else 'pane'][i]
    mk.add(P3(o, y), [tuple(reversed(range(len(o))))], m, uvs=[(.5 - x / w, (q - z) / h) for x, q in o], closed=False)


def frame(mk, M, w, h, z=0.0, arch='flat', leaves=2, bars=0, vbars=0, transom=0.0, panel=0.0, fr=0, rec=R, th=.055, handle=True):
    m = M['frame'][fr]
    if mk.lod == 2:
        if mk.mid:
            t = th + .03                                                # (a little wider: the reveal is missing)
            band(mk, outline(w, h, z, arch, -t, 6), outline(w, h, z, arch, 0, 6), .03, m)
            put = lambda x0, x1, z0, z1: mk.add(P3([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], .03), [(3, 2, 1, 0)], m, closed=False)
            put(-w / 2 + t, w / 2 - t, z, z + t)
            spring = z + h - (w / 2 if arch == 'round' else w * .13 if arch == 'segment' else 0)
            top = spring if arch == 'round' else z + h - max(transom, t)
            if transom or arch == 'round':
                put(-w / 2 + t, w / 2 - t, top - .03, top + .03)
            for k in range(1, leaves):
                x = -w / 2 + w * k / leaves
                put(x - .05, x + .05, z + t, top)
            if panel:
                put(-w / 2 + t, w / 2 - t, z + t, z + t + panel)
        return
    y0, y1 = -rec, -rec + .08
    o = outline(w, h, z, arch, seg=14 if mk.lod == 0 else 8)
    mk.sweep(P3(o, y0), [(0, 0), (-th, 0), (-th, .065), (-th * .55, .08), (0, .08)] if mk.lod == 0 else [(0, 0), (-th, 0), (-th, .08), (0, .08)], m)
    mk.box(-w / 2, w / 2, y0, y1, z, z + th * 1.15, m)
    spring = z + h - (w / 2 if arch == 'round' else w * .13 if arch == 'segment' else 0)
    top = z + h - th
    if transom > 0 or arch == 'round':
        top = spring if arch == 'round' else z + h - transom
        mk.box(-w / 2, w / 2, y0, y1 + .01, top - .03, top + .03, m)
        if arch == 'round':                                             # fanlight
            for q in ((60, 120) if w < 1.3 else (45, 90, 135)):
                a = math.radians(q)
                mk.tube([(0, y0 + .05, top), ((w / 2 - .03) * math.cos(a), y0 + .05, top + (w / 2 - .03) * math.sin(a))], .014, m, 4)
            mk.tube([(w * .2 * math.cos(a * math.pi / 8), y0 + .05, top + w * .2 * math.sin(a * math.pi / 8)) for a in range(9)], .014, m, 4)
        elif leaves > 1:
            mk.box(-.022, .022, y0, y1, top, z + h - th, m)
    lw = (w - 2 * th) / leaves
    st = .05                                                            # leaf stiles
    for k in range(leaves):
        a, b = -w / 2 + th + k * lw, -w / 2 + th + (k + 1) * lw
        y = y1 + .002 if k % 2 == 0 else y1 - .012
        e = .003
        mk.box(a + e, a + st, y0 + .02, y, z + th, top - .02, m, .006); mk.box(b - st, b - e, y0 + .02, y, z + th, top - .02, m, .006)
        mk.box(a + st, b - st, y0 + .02, y, z + th, z + th + .07, m); mk.box(a + st, b - st, y0 + .02, y, top - .08, top - .02, m)
        lo = z + th + .07
        if panel:
            mk.box(a + st, b - st, y0 + .02, y - .02, lo, lo + panel, m)
            mk.box(a + st + .04, b - st - .04, y0 + .03, y - .004, lo + .05, lo + panel - .05, m, .012)
            mk.box(a + st, b - st, y0 + .02, y, lo + panel, lo + panel + .05, m)
            lo += panel + .05
        hi = top - .08
        for q in range(1, bars + 1):
            c = lo + (hi - lo) * q / (bars + 1)
            mk.box(a + st, b - st, y0 + .03, y - .015, c - .012, c + .012, m)
        for q in range(1, vbars + 1):
            c = a + st + (b - a - 2 * st) * q / (vbars + 1)
            mk.box(c - .012, c + .012, y0 + .03, y - .015, lo, hi, m)
        if handle and mk.lod == 0 and k == leaves // 2:
            c = z + min(h * .45, 1.0)
            mk.box(a + .012, a + .034, y, y + .03, c - .06, c + .06, M['brass'] if fr in (1, 2, 4) else M['steel'], .004)


def sill(mk, M, w, z, stone=True, grime=True):
    m = M['stone'] if stone else M['dado'][5]
    a = w / 2 + .1
    if mk.lod == 2:
        if mk.mid:
            mk.box(-a, a, 0, .085, z - .07, z + .006, m)
        return
    prof = [(-R, -.07), (.045, -.07), (.045, -.055), (.085, -.045), (.085, -.005), (.07, .006), (-R, .022)]
    mk.prism([(y, z + q) for y, q in prof], -a, a, m, 'yz')
    if grime and mk.lod == 0:
        mk.card((a + .12, .006, z - 1.0), (-a - .12, .006, z - 1.0), (-a - .12, .006, z - .06), (a + .12, .006, z - .06), M['grime_sill'])


def surround(mk, M, w, h, z=0.0, arch='flat', st='mould', mat='cornice'):
    m = M[mat]
    if st == 'azul':
        m = M['dado'][1 + (int(w * 10) % 3)]
    if mk.lod == 2:
        if mk.mid and st == 'brick':
            mk.box(-w / 2 - .12, w / 2 + .12, 0, .022, z + h, z + h + .24, M['wall'][10])
        elif mk.mid:
            band(mk, outline(w, h, z, arch, 0, 6), outline(w, h, z, arch, {'quoin': .24, 'flat': .13, 'azul': .16}.get(st, .17), 6), .045, m)
        return
    seg = 14 if mk.lod == 0 else 8
    o = outline(w, h, z, arch, seg=seg)
    if st == 'quoin':                                                   # long and short stones up the jambs, voussoirs above
        spring = z + h - (w / 2 if arch == 'round' else 0)
        n = max(2, round((spring - z) / .3)); q = (spring - z) / n
        for i in range(n):
            e = .30 if i % 2 else .18
            for s in (-1, 1):
                mk.box(s * w / 2, s * (w / 2 + e), -.02, .05, z + i * q + .004, z + (i + 1) * q - .004, m, .012)
        if arch == 'round':
            k = 11
            for i in range(k):
                a0, a1 = math.pi * (i + .02) / k, math.pi * (i + .98) / k
                r0, r1 = w / 2, w / 2 + (.36 if i == k // 2 else .26)
                y = .085 if i == k // 2 else .05
                mk.prism([(r * math.cos(a), spring + r * math.sin(a)) for r, a in ((r0, a0), (r1, a0), (r1, (a0 + a1) / 2), (r1, a1), (r0, a1), (r0, (a0 + a1) / 2))], -.02, y, m)
        else:
            k = 5
            for i in range(k):
                x0, x1 = -w / 2 - .18 + (w + .36) * i / k, -w / 2 - .18 + (w + .36) * (i + 1) / k
                l = (x0 + x1) / w * .06; c = i == k // 2
                mk.prism([(x0 + .004, z + h), (x1 - .004, z + h), (x1 + l * .5 - .004, z + h + (.36 if c else .28)), (x0 + l * .5 + .004, z + h + (.36 if c else .28))], -.02, .09 if c else .05, m)
        return
    if st == 'brick':                                                   # soldier course
        n = int((w + .24) / .075)
        for i in range(n):
            x = -w / 2 - .12 + (w + .24) * i / n
            mk.box(x + .003, x + (w + .24) / n - .003, -.02, .022, z + h, z + h + .24, M['wall'][10])
        return
    prof = {'flat': [(0, -.02), (.13, -.02), (.13, .03), (0, .03)],
            'azul': [(0, -.02), (.14, -.02), (.14, .012), (0, .012)],
            'mould': [(0, -.02), (.17, -.02), (.17, .035), (.15, .055), (.12, .055), (.105, .035), (.05, .035), (.04, .02), (0, .02)]}[st]
    if mk.lod and st == 'mould':
        prof = [(0, -.02), (.17, -.02), (.17, .05), (0, .03)]
    mk.sweep(P3(o, 0), prof, m)
    if st == 'mould' and arch == 'flat':                                # ears + drops
        for s in (-1, 1):
            mk.box(s * (w / 2 + .16), s * (w / 2 + .23), -.02, .035, z + h - .22, z + h + .17, m, .01)
            if z > .2:
                mk.box(s * (w / 2 + .02), s * (w / 2 + .15), -.02, .06, z - .24, z - .07, m, .02)
    if st == 'azul':
        mk.sweep(P3(outline(w, h, z, arch, .14, seg), 0), [(0, -.02), (.025, -.02), (.025, .025), (0, .025)], M['dado'][1])
    if arch != 'flat':
        t = z + h
        mk.prism([(-.07, t - .03), (.07, t - .03), (.11, t + .26), (-.11, t + .26)], -.02, .10, m)


def hood(mk, M, w, z, st='cornice', mat='cornice'):
    """moulded cornice / pediment over an opening; z = top of the surround"""
    m = M[mat]
    a = w / 2 + .26
    if mk.lod == 2:
        if mk.mid:
            mk.box(-a, a, 0, .16, z + .02, z + .15, m)
            if st == 'pediment':
                mk.prism([(-a, z + .15), (a, z + .15), (0, z + .2 + w * .20)], 0, .09, m)
            elif st == 'arc':
                mk.prism([(a * math.cos(math.pi * i / 6), z + .15 + w * .22 * math.sin(math.pi * i / 6)) for i in range(7)], 0, .09, m)
        return
    prof = [(0, 0), (.05, 0), (.06, .03), (.10, .045), (.13, .08), (.17, .09), (.17, .125), (.03, .15), (0, .15)]
    if mk.lod:
        prof = [(0, 0), (.06, 0), (.17, .09), (.17, .125), (0, .15)]
    mk.prism([(y, z + q) for y, q in prof], -a, a, m, 'yz')
    for s in (-1, 1):                                                   # scrolled brackets
        x = s * (w / 2 + .14)
        mk.prism([(-.01, z - .30), (.035, z - .28), (.04, z - .17), (.075, z - .12), (.12, z - .05), (.12, z), (-.01, z)], x - .05, x + .05, m, 'yz')
    if st == 'pediment':
        t = .16 + w * .20
        mk.prism([(-a + .06, z + .14), (a - .06, z + .14), (0, z + t)], -.01, .05, m)
        mk.sweep([(a, 0, z + .13), (0, 0, z + t + .04), (-a, 0, z + .13)], [(0, 0), (.09, 0), (.09, .16), (.06, .17), (.03, .11), (0, .10)], m)
    elif st == 'arc':
        n = 12 if mk.lod == 0 else 6; t = w * .22
        arc = [(a * math.cos(math.pi * i / n), z + .14 + t * math.sin(math.pi * i / n)) for i in range(n + 1)]
        mk.prism(arc, -.01, .045, m)
        mk.sweep(P3(arc, 0), [(0, 0), (.08, 0), (.08, .15), (.05, .16), (.02, .10), (0, .09)], m)
        if mk.lod == 0:                                                 # shell
            for i in range(7):
                q = math.pi * (i + .5) / 7
                mk.tube([(.03 * math.cos(q), .05, z + .17), (a * .42 * math.cos(q), .06, z + .17 + t * .62 * math.sin(q))], .018, m, 6)


# ======================================================================== wrought iron
def _arc(cx, cz, r, a0, a1, n):
    return [(cx + r * math.cos(a0 + (a1 - a0) * i / n), cz + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def scroll(mk, put, cx, cz, r, m, flip=1, th=.006):
    """C-scroll: put(a, z) -> 3D point on the railing plane"""
    pts = []
    for i in range(19):
        q = i / 18
        a = -math.pi * .5 + math.tau * 1.15 * q
        rr = r * (1 - .72 * q)
        pts.append(put(cx + flip * rr * math.cos(a), cz + rr * math.sin(a)))
    mk.tube(pts, th, m, 5)


def iron_run(mk, M, put, a0, a1, z0, z1, m, st='classic', step=.115, belly=None):
    """bars between z0 and z1 along the railing; put(a, z, out) -> 3D point"""
    L = a1 - a0
    n = max(2, round(L / (step if mk.lod == 0 else step * 2)))
    band = .17 if st != 'plain' else 0.0
    zt = z1 - band
    for i in range(n + 1):
        a = a0 + L * i / n
        if belly:
            pts = [put(a, z0 + (zt - z0) * q / 8, belly * math.sin(math.pi * min(1, (1 - q / 8) * 1.15)) if q else belly * .35) for q in range(9)]
        else:
            pts = [put(a, z0, 0), put(a, zt, 0)]
        mk.tube(pts, .0085 if mk.lod == 0 else .012, m, 6)
        if mk.lod == 0 and not belly and st == 'classic' and i % 2 == 0:            # forged collars
            c = (z0 + zt) / 2; p = put(a, c, 0)
            mk.lathe([(.009, -.05), (.02, -.02), (.02, .02), (.009, .05)], p[0], p[1], m, 6, z=p[2])
    if band:
        p, q = put(a0, zt, 0), put(a1, zt, 0)
        mk.tube([p, q], .010, m, 4)
        if mk.lod == 0:
            k = max(1, round(L / .16)); s = L / k
            for i in range(k):
                c = a0 + (i + .5) * s
                if st == 'scroll':
                    scroll(mk, lambda a, z: put(a, z, 0), c, (zt + z1) / 2, band * .43, m, 1 if i % 2 else -1)
                else:
                    r = min(s, band) / 2 - .008
                    mk.tube([put(x, z, 0) for x, z in _arc(c, (zt + z1) / 2, r, 0, math.tau * 11 / 12, 11)], .0055, m, 5, closed=True)


def reja(mk, M, w, h, z, st='flat'):
    """window grille; 'bulge' = Andalusian pot-bellied one"""
    if mk.lod == 2:
        return
    m = M['iron']
    a, y = w / 2 + .09, .12
    z0, z1 = z - .05, z + h + .08
    put = lambda x, q, o=0: (x, y + o, q)
    if st == 'bulge':
        mk.box(-a - .03, a + .03, -.02, y + .22, z0 - .06, z0, M['stone'], .015)
        mk.box(-a - .05, a + .05, -.02, y + .16, z1, z1 + .07, M['stone'], .015)
        iron_run(mk, M, put, -a, a, z0, z1, m, 'scroll', belly=.13)
    else:
        iron_run(mk, M, put, -a, a, z0, z1, m, 'scroll' if st == 'scroll' else 'classic')
        if mk.lod == 0:
            for i in range(9):                                          # spear heads on top
                x = -a + 2 * a * i / 8
                mk.lathe([(.007, 0), (.018, .03), (.004, .09)], x, y, m, 5, z=z1)
    for q in (z0 + .02, z0 + (z1 - z0) * .33, z1 - .01):
        o = .13 * math.sin(math.pi * .77) if st == 'bulge' and z0 + .1 < q < z1 - .1 else 0
        mk.tube([(-a, 0, q), (-a, y + o, q), (a, y + o, q), (a, 0, q)], .011, m, 4)


def balcony(mk, M, w, st='classic', d=.62, box=None):
    """balcony; w = width of the platform. box: random seed for flower boxes on the rail (None = none)"""
    a = w / 2
    iron, stone = M['iron'], M['stone']
    if mk.lod == 2:
        mk.box(-a, a, 0, d, -.16, 0, stone)
        mk.box(-a, a, d - .06, d - .03, 0, 1.0, M['rail_glass'] if st == 'glass' else stone if st == 'stone' else iron) if st in ('glass', 'stone') else \
            mk.box(-a, a, d - .05, d - .03, .92, 1.0, iron)
        if mk.mid:
            rail_boxes(mk, M, w, st, d - .06, box)
        return
    y = d - .06
    path = [(a - .05, 0), (a - .05, y), (-a + .05, y), (-a + .05, 0)]
    if st in ('classic', 'scroll', 'belly', 'stone'):
        prof = [(-.4, -.17), (-.10, -.17), (-.085, -.13), (-.05, -.115), (-.03, -.07), (0, -.06), (0, 0), (-.012, .012), (-.4, .012)]
        mk.box(-a + .05, a - .05, -R + .01, d - .05, -.165, .010, stone)
        mk.sweep([(a, -.02, 0), (a, d, 0), (-a, d, 0), (-a, -.02, 0)], [(p if p > -.3 else -.06, q) for p, q in prof], stone, normal=(0, 0, 1), ccw=True) if mk.lod == 0 else \
            mk.box(-a, a, -.02, d, -.12, .012, stone)
        n = 2 if w < 2.6 else round(w / 1.3) + 1
        for i in range(n):                                              # scrolled corbels
            x = (-a + .22) + (w - .44) * i / (n - 1)
            pts = [(-.02, -.62), (.05, -.60), (.09, -.52), (.08, -.44), (.13, -.38), (.24, -.34), (.34, -.27), (.42, -.22), (.44, -.17), (-.02, -.17)]
            mk.prism(pts if mk.lod == 0 else [pts[0], pts[3], pts[7], pts[8], pts[9]], x - .075, x + .075, stone, 'yz')
    elif st == 'glass':
        mk.box(-a, a, -R + .01, d, -.18, .012, M['cornice'], .008)
        mk.box(-a, a, -.02, d + .005, -.19, -.15, M['steel'])
        for s in (-1, 1):
            mk.box(s * (a - .03), s * (a - .045), .02, y, .06, 1.02, M['rail_glass'])
        k = max(1, round(w / 1.2))
        for i in range(k):
            x0, x1 = -a + .03 + (w - .06) * i / k, -a + .03 + (w - .06) * (i + 1) / k
            mk.box(x0 + .012, x1 - .012, y - .008, y + .008, .06, 1.02, M['rail_glass'])
            for x in (x0 + .15, x1 - .15):
                mk.box(x - .02, x + .02, y - .02, y + .02, 0, .16, M['steel'], .004)
        mk.sweep([(x, q, 1.03) for x, q in path], [(-.02, -.02), (.02, -.02), (.02, .02), (-.02, .02)], M['steel'], normal=(0, 0, 1), ccw=True)
    else:                                                               # 'bars': plain slab, flat steel bars
        mk.box(-a, a, -R + .01, d, -.18, .012, M['cornice'], .008)
    if st == 'stone':
        baluster_row(mk, M, -a + .16, a - .16, y - .04, 0.0)
        for s in (-1, 1):
            mk.box(s * (a - .02), s * (a - .20), y - .13, y + .05, 0, .98, stone, .012)
            mk.box(s * (a - .02), s * (a - .16), 0, y - .13, .82, .95, stone)
            for q in (.12, .29):
                mk.lathe(BALUSTER, s * (a - .09), q, stone, 8, z=.05)
    elif st != 'glass':
        belly = .10 if st == 'belly' else None
        kind = {'classic': 'classic', 'scroll': 'scroll', 'belly': 'scroll', 'bars': 'plain'}[st]
        m = iron if st != 'bars' else M['frame'][3]
        x = a - .05
        iron_run(mk, M, lambda q, z, o=0: (q, y + o, z), -x, x, .08, .97, m, kind, .115 if st != 'bars' else .10, belly)
        for s in (-1, 1):
            iron_run(mk, M, lambda q, z, o=0, s=s: (s * (x + o), q, z), .06, y, .08, .97, m, kind, .115, belly)
        for z, r in ((.08, .011), (.985, .021)):
            mk.sweep([(p[0], p[1], z) for p in path], SQ(r) if z < .5 else [(-.026, -.01), (.026, -.01), (.026, .006), (.012, .016), (-.012, .016), (-.026, .006)], m, normal=(0, 0, 1), ccw=True)
        for s in (-1, 1):
            mk.tube([(s * x, y, 0), (s * x, y, 1.0)], .014, m, 6)
            if mk.lod == 0 and st != 'bars':
                mk.lathe([(.008, 0), (.03, .02), (.036, .045), (.03, .07), (.008, .09)], s * x, y, M['brass'], 10, z=.995)
    rail_boxes(mk, M, w, st, d - .06, box)


def rail_boxes(mk, M, w, st, y, box):
    """flower boxes on the rail of a balcony"""
    if box is None:
        return
    rnd = random.Random(box); a = w / 2
    n = max(1, int((w - .3) / .75))
    for i in range(n):
        if rnd.random() < .8:
            flowerbox(mk, M, .6, -a + .15 + (w - .3) * (i + .5) / n, y + (.17 if st == 'belly' else .13), .72, rnd)


def flowerbox(mk, M, w, x, y, z, rnd):
    """window box with geraniums spilling over the front"""
    a = w / 2
    mk.prism([(y - .07, z), (y + .07, z), (y + .09, z + .16), (y - .09, z + .16)], x - a, x + a, M['clay'], 'yz')
    n = max(3, int(w / (.10 if mk.lod == 0 else .30 if mk.mid else .22)))
    for i in range(n):
        for layer in range(3 if mk.lod == 0 else 1 if mk.mid else 2):
            c = rnd.randrange(4); u, v = (c % 2) * .5, (c // 2) * .5
            s = rnd.uniform(.26, .38); px = x - a + w * (i + rnd.random()) / n; yaw = rnd.uniform(-.35, .35)
            dx, dy = math.cos(yaw) * s / 2, math.sin(yaw) * s / 2          # (nearly parallel to the rail: never through it)
            lean = (.02, .12, .20)[layer]; base = z + (.10, .06, -.12)[layer]
            mk.card((px + dx, y + dy + lean * .3, base), (px - dx, y - dy + lean * .3, base),
                    (px - dx, y - dy + lean, base + s), (px + dx, y + dy + lean, base + s), M['geranium'], (u, v, u + .5, v + .5))


BALUSTER = [(.075, 0), (.075, .06), (.045, .08), (.04, .11), (.075, .22), (.085, .30), (.07, .40), (.042, .54), (.038, .62), (.055, .65), (.055, .68), (.04, .70), (.07, .73), (.07, .78)]


def baluster_row(mk, M, a0, a1, y, z, mat='stone', step=.21):
    m = M[mat]
    mk.box(a0, a1, y - .09, y + .09, z, z + .06, m, .008)
    mk.box(a0 - .02, a1 + .02, y - .11, y + .11, z + .82, z + .95, m, .02)
    n = max(1, round((a1 - a0) / step))
    for i in range(n):
        mk.lathe(BALUSTER if mk.lod == 0 else BALUSTER[::3] + [BALUSTER[-1]], a0 + (a1 - a0) * (i + .5) / n, y, m, 10 if mk.lod == 0 else 5, z=z + .05)


def balustrade(mk, M, L, pier=True):
    """roof parapet section between two piers, 1.05 m tall, sits on the cornice (y 0 = wall plane)"""
    m = M['cornice']
    if mk.lod == 2:
        mk.box(-L / 2, L / 2, -.22, -.04, 0, 1.0, m)
        return
    baluster_row(mk, M, -L / 2 + .16, L / 2 - .16, -.14, .04, 'cornice', .23)
    if pier:
        x = -L / 2
        mk.box(x - .17, x + .17, -.31, .03, 0, 1.0, m, .015)
        mk.box(x - .21, x + .21, -.35, .07, 1.0, 1.08, m, .02)


def urn(mk, M):
    if mk.lod < 2:
        mk.box(-.15, .15, -.29, .01, 0, .12, M['cornice'], .015)
        mk.lathe([(.10, .12), (.06, .18), (.07, .22), (.18, .34), (.23, .48), (.21, .60), (.13, .66), (.17, .70), (.17, .74), (.06, .80), (.035, .90), (.055, .95), (.02, 1.02)], 0, -.14, M['cornice'], 16)


# ======================================================================== glazed bay (cierro / mirador)
def mirador(mk, M, w, h, fr=0, i=0, roof=True, d=.62):
    """closed glazed balcony: moulded base on corbels, panelled apron, sash windows on three sides, cornice"""
    a = w / 2; m = M['frame'][fr]
    if mk.lod == 2:
        mk.box(-a, a, 0, d, -.2, h, m)
        mk.card((a * .94, d + .01, .8), (-a * .94, d + .01, .8), (-a * .94, d + .01, h - .25), (a * .94, d + .01, h - .25), M['pane'][i])
        return
    mk.box(-a - .04, a + .04, -.02, d + .04, -.14, .0, M['stone'], .02)
    mk.box(-a + .02, a - .02, -.02, d - .02, -.24, -.14, M['stone'], .03)
    for s in (-1, 1):
        mk.prism([(-.02, -.62), (.08, -.58), (.12, -.44), (.30, -.36), (.42, -.24), (-.02, -.24)], s * (a - .25) - .08, s * (a - .25) + .08, M['stone'], 'yz')
    n = 3 if w < 1.9 else 4
    ph = .74
    for q in range(n + 1):                                              # posts
        x = -a + .035 + (w - .07) * q / n
        mk.box(x - .035, x + .035, d - .07, d, 0, h, m, .006)
    for s in (-1, 1):
        mk.box(s * a, s * (a - .07), 0, .06, 0, h, m)
        mk.box(s * (a - .02), s * (a - .05), .06, d - .07, 0, ph, m)
        mk.box(s * a, s * (a - .06), .06, d - .07, ph, ph + .07, m)
        mk.box(s * a, s * (a - .06), .06, d - .07, h - .5, h - .45, m)
        x = s * (a - .03)
        e = (x, .06, ph), (x, d - .07, ph), (x, d - .07, h - .06), (x, .06, h - .06)
        mk.card(*(e if s > 0 else (e[1], e[0], e[3], e[2])), M['pane'][(i + 1) % 8], (0, 0, .4, 1))
        if mk.lod == 0:
            mk.box(s * (a - .005), s * (a - .03), .13, d - .14, .12, ph - .10, m, .012)
            mk.box(s * a, s * (a - .04), .06 + (d - .13) / 2 - .012, .06 + (d - .13) / 2 + .012, h - .45, h - .06, m)
    mk.box(-a + .04, a - .04, d - .05, d - .02, 0, ph, m)
    for z0, z1 in ((0, .07), (ph, ph + .07), (h - .5, h - .45), (h - .07, h)):
        mk.box(-a, a, d - .065, d + .004, z0, z1, m)
    for q in range(n):
        x0, x1 = -a + .07 + (w - .07) * q / n, -a + (w - .07) * (q + 1) / n
        if mk.lod == 0:
            mk.box(x0 + .05, x1 - .05, d - .04, d - .004, .14, ph - .08, m, .014)
            mk.box((x0 + x1) / 2 - .011, (x0 + x1) / 2 + .011, d - .05, d - .01, h - .45, h - .07, m)
            mk.box(x0, x1, d - .05, d - .012, (ph + h) / 2 - .16, (ph + h) / 2 - .135, m)
    mk.card((a - .04, d - .035, ph), (-a + .04, d - .035, ph), (-a + .04, d - .035, h - .06), (a - .04, d - .035, h - .06), M['pane'][i])
    if roof:
        prof = [(-.3, 0), (0, 0), (.02, .03), (.06, .05), (.09, .10), (.09, .14), (-.3, .2)]
        mk.sweep([(a, -.02, h), (a, d, h), (-a, d, h), (-a, -.02, h)], prof, M['cornice'], normal=(0, 0, 1), ccw=True)
        mk.prism([(a - .2, h + .18), (-a + .2, h + .18), (-a + .35, h + .34), (a - .35, h + .34)], -.02, d - .2, M['steel'])
        mk.box(-a + .2, a - .2, -.02, d - .2, h + .1, h + .19, M['steel'])


# ======================================================================== blinds, shutters, awnings
def blind(mk, M, w, h, z, frac=1.0, c=0, rec=R):
    if mk.lod == 2:
        return
    H = h * frac; n = max(2, round(H / .055)); m = M['blind'][c]; y = -rec + .10
    mk.box(-w / 2, w / 2, y - .02, y + .05, z + h - .10, z + h, m)
    if mk.lod:
        mk.box(-w / 2 + .02, w / 2 - .02, y, y + .012, z + h - H, z + h, m)
        return
    for i in range(n):
        q = z + h - H * i / n
        mk.prism([(y, q - H / n + .004), (y + .006, q - H / n + .001), (y + .015, q - H / n * .5), (y + .006, q - .003), (y, q - .001)], -w / 2 + .025, w / 2 - .025, m, 'yz')
    for s in (-1, 1):
        mk.box(s * w / 2, s * (w / 2 - .03), y - .015, y + .03, z, z + h, m)


def shutters(mk, M, w, h, z, fr=2, open_=1.0):
    """louvred shutters folded back against the wall"""
    if mk.lod == 2:
        for s in (-1, 1):
            mk.box(s * (w / 2 + .05), s * w, 0, .03, z, z + h, M['frame'][fr])
        return
    m = M['frame'][fr]; l = w / 2 - .02
    for s in (-1, 1):
        a, b = sorted((s * (w / 2 + .115), s * (w / 2 + .115 + l)))
        y0, y1 = .03, .07
        for x0, x1, q0, q1 in ((a, a + .06, z, z + h), (b - .06, b, z, z + h), (a + .055, b - .055, z, z + .08), (a + .055, b - .055, z + h - .08, z + h), (a + .055, b - .055, z + h * .48, z + h * .48 + .07)):
            mk.box(x0, x1, y0, y1, q0, q1, m, .005)
        if mk.lod:
            mk.box(a, b, y0 + .01, y1 - .012, z, z + h, m)
        else:
            n = int(h / .055)
            for i in range(n):
                q = z + .08 + (h - .16) * i / n
                mk.prism([(y0 + .002, q + .03), (y0 + .008, q + .036), (y1 - .002, q + .006), (y1 - .008, q)], a + .05, b - .05, m, 'yz')
            for q in (z + .2, z + h - .2):
                mk.box(s * (w / 2 + .10), s * (w / 2 + .17), .0, .078, q - .02, q + .02, M['iron'])


def awning(mk, M, w, c=0, d=.8, drop=.55, name=None):
    """canvas awning: sagging cloth, scalloped valance, folding arms, roller"""
    a = w / 2; m = M['awning'][c]; alu = M['alu_dark']
    if mk.lod == 2:
        mk.add([(a, .05, 0), (-a, .05, 0), (-a, d, -drop), (a, d, -drop)], [(0, 1, 2, 3), (3, 2, 1, 0)], m, closed=False)
        return
    k = 10 if mk.lod == 0 else 4
    top = [(.05 + (d - .05) * i / k, -drop * i / k - .05 * math.sin(math.pi * i / k)) for i in range(k + 1)]
    cs = [(y, z + .008) for y, z in top] + [(y, z - .004) for y, z in reversed(top)]
    mk.prism(cs, -a, a, m, 'yz')
    n = max(3, round(w / .28)); r = w / n / 2
    val = [(a, -drop)]
    for i in range(n):
        c0 = a - (2 * i + 1) * r
        val += [(c0 + r * math.cos(math.pi * q / 6), -drop - .16 - .07 * math.sin(math.pi * q / 6)) for q in range(7 if mk.lod == 0 else 1)] if mk.lod == 0 else [(c0 + r, -drop - .2), (c0 - r, -drop - .2)]
    val.append((-a, -drop))
    mk.prism(val, d - .006, d + .006, m)
    mk.box(-a - .02, a + .02, d - .025, d + .02, -drop - .03, -drop + .02, alu, .006)
    mk.box(-a - .04, a + .04, -.01, .12, -.02, .12, M['ac'], .02)
    for s in (-1, 1):
        x = s * (a - .08)
        mk.tube([(x, .05, -.06), (x - s * .12, (d + .05) / 2, -drop * .5 - .12), (x, d - .02, -drop - .01)], .013, alu, 6)
    if name and mk.lod == 0:
        mk.text(name, .13, M['letters'], 0, d + .006, -drop - .10, .004, w * .8)


# ======================================================================== doors
def door(mk, M, w, h, st='panel', arch='flat', num=1, rec=.28, wood='wood_door'):
    if mk.lod == 2:
        o = outline(w, h, 0, arch, seg=6)
        mk.prism(o, 0, .015, M['frame'][3] if st == 'modern' else M[wood])
        return
    y = -rec
    m = M[wood] if st != 'modern' else M['frame'][3]
    if st == 'iron':
        m = M['iron']
    seg = 14 if mk.lod == 0 else 8
    spring = h - (w / 2 if arch == 'round' else .42)
    o = outline(w, h, 0, arch, seg=seg)
    mk.sweep(P3(o, y), [(0, 0), (-.07, 0), (-.07, .07), (-.03, .10), (0, .10)], m)
    mk.box(-w / 2, w / 2, y, y + .11, spring - .04, spring + .04, m, .008)
    # lit hall behind the glass
    mk.add(P3(o, y + .01), [tuple(reversed(range(len(o))))], M['pane'][3], uvs=[(.5 - x / w, z / h) for x, z in o], closed=False)
    if arch == 'round':
        r = w / 2 - .06
        for q in range(1, 8):
            a = math.pi * q / 8
            mk.tube([(.14 * math.cos(a), y + .05, spring + .04 + .14 * math.sin(a)), (r * math.cos(a), y + .05, spring + r * math.sin(a))], .010, M['iron'], 5)
        if mk.lod == 0:
            for q in range(8):
                a = math.pi * (q + .5) / 8
                scroll(mk, lambda x, z: (x, y + .05, z), r * .72 * math.cos(a), spring + r * .72 * math.sin(a), .085, M['iron'])
        mk.tube([(.14 * math.cos(math.pi * q / 8), y + .05, spring + .04 + .14 * math.sin(math.pi * q / 8)) for q in range(9)], .012, M['iron'], 5)
    else:
        for q in range(1, 7):
            x = -w / 2 + w * q / 7
            mk.tube([(x, y + .05, spring), (x, y + .05, h - .06)], .009, M['iron'], 5)
    lw = w / 2 - .07; top = spring - .04
    for s in (-1, 1):
        a, b = sorted((s * .004, s * lw))
        if st == 'panel':
            mk.box(a, b, y + .015, y + .06, .01, top, m)
            zs = (.14, .74), (.84, top - .72), (top - .62, top - .12)
            for z0, z1 in zs:
                mk.box(a + .09, b - .09, y + .05, y + .072, z0, z1, m, .012)
                mk.box(a + .14, b - .14, y + .05, y + .095, z0 + .05, z1 - .05, m, .025)
                if mk.lod == 0:
                    for q in (z0 - .02, z1 + .005):
                        mk.box(a + .075, b - .075, y + .055, y + .085, q, q + .015, m)
        elif st == 'iron':
            for x0, x1, z0, z1 in ((a, a + .06, 0, top), (b - .06, b, 0, top), (a + .055, b - .055, 0, .5), (a + .055, b - .055, top - .06, top), (a + .055, b - .055, 1.0, 1.05)):
                mk.box(x0, x1, y + .02, y + .065, z0, z1, m, .006)
            mk.box(a + .08, b - .08, y + .06, y + .08, .08, .42, m, .02)
            put = lambda q, z, o=0: (q, y + .06, z)
            iron_run(mk, M, put, a + .06, b - .06, 1.05, top - .06, m, 'scroll', .09)
            if mk.lod == 0:
                for q in (.62, .86):
                    scroll(mk, lambda x, z: (x, y + .06, z), (a + b) / 2 - .13, q, .10, m); scroll(mk, lambda x, z: (x, y + .06, z), (a + b) / 2 + .13, q, .10, m, -1)
        else:
            for x0, x1, z0, z1 in ((a, a + .05, 0, top), (b - .05, b, 0, top), (a + .045, b - .045, 0, .12), (a + .045, b - .045, top - .06, top)):
                mk.box(x0, x1, y + .02, y + .07, z0, z1, m, .004)
        x = s * .055
        if st == 'panel' and mk.lod == 0:                               # knocker, knob
            mk.lathe([(.03, 0), (.03, .01), (.015, .02), (.02, .04), (.034, .055), (.03, .075), (.01, .085)], s * lw / 2, y + .07, M['brass'], 10, z=1.62, axis='y')
            mk.tube([(s * lw / 2 + p, y + .12, 1.54 + q) for p, q in _arc(0, 0, .055, 0, math.tau * 11 / 12, 11)], .008, M['brass'], 6, closed=True)
            mk.lathe([(.018, 0), (.018, .03), (.038, .05), (.036, .075), (.01, .085)], x, y + .06, M['brass'], 12, z=1.02, axis='y')
        elif s > 0:
            mk.tube([(x, y + .07, .85), (x, y + .12, .85), (x, y + .12, 1.35), (x, y + .07, 1.35)], .013, M['brass'] if st == 'iron' else M['steel'], 8)
    mk.box(-w / 2 - .22, w / 2 + .22, y, .16, -.02, .035, M['granite'], .012)
    mk.box(-w / 2, w / 2, y, .0, -.02, .05, M['granite'])
    # intercom + enamel house number beside the door (to the right of whoever arrives)
    if mk.lod == 0:
        x = -w / 2 - .46
        mk.box(x - .07, x + .07, .0, .03, 1.25, 1.62, M['steel'], .006)
        for i in range(5):
            for j in (0, 1):
                mk.box(x - .045 + j * .05, x - .005 + j * .05, .03, .035, 1.29 + i * .042, 1.315 + i * .042, M['letters'])
        mk.box(x - .05, x + .05, .03, .034, 1.53, 1.59, M['iron_grate'])
        mk.box(x - .11, x + .11, .0, .016, 2.02, 2.22, M['cornice'], .005)
        mk.text(str(num), .14, M['sign'][2], x, .016, 2.12, .004)


def garage(mk, M, w, h, st=0, sign=1):
    if mk.lod == 2:
        mk.box(-w / 2, w / 2, 0, .015, 0, h, M['garage'])
        return
    y = -.18; m = M['garage'] if st == 0 else M['frame'][{1: 3, 2: 2, 3: 0}[st]]
    mk.sweep(P3(outline(w, h), y), [(0, 0), (-.08, 0), (-.08, .10), (0, .10)], M['alu_dark'])
    if st == 0:
        n = round(h / .10)
        for i in range(n):
            z0, z1 = h * i / n, h * (i + 1) / n
            mk.prism([(y, z0), (y + .02, z0 + .005), (y + .035, (z0 + z1) / 2), (y + .02, z1 - .005), (y, z1)], -w / 2 + .07, w / 2 - .07, m, 'yz') if mk.lod == 0 else mk.box(-w / 2 + .07, w / 2 - .07, y, y + .03, z0, z1, m)
    else:
        for i in range(4):
            z0, z1 = h * i / 4, h * (i + 1) / 4
            mk.box(-w / 2 + .07, w / 2 - .07, y, y + .03, z0 + .006, z1 - .006, m, .004)
            for j in range(4):
                x0 = -w / 2 + .1 + (w - .2) * j / 4
                if i == 3 and st in (1, 3):
                    mk.box(x0 + .06, x0 + (w - .2) / 4 - .06, y + .03, y + .035, z0 + .15, z1 - .15, M['shop_glass'])
                else:
                    mk.box(x0 + .06, x0 + (w - .2) / 4 - .06, y + .03, y + .045, z0 + .09, z1 - .09, m, .014)
    mk.box(-w / 2 - .06, w / 2 + .06, -.02, .05, h, h + .13, M['stone'], .012)
    if mk.lod == 0 and sign:
        x = -w / 2 - .40
        mk.box(x - .20, x + .20, 0, .012, 1.55, 2.10, M['letters'], .003)
        mk.box(x - .20, x + .20, .012, .015, 1.99, 2.10, M['sign'][2])
        mk.text(WORDS['garage'], .07, M['letters'], x, .015, 2.045, .002)
        mk.lathe([(.13, 0), (.13, .004)], x, .012, M['sign'][0], 24, z=1.83, axis='y', smooth=False)
        mk.lathe([(.10, .004), (.10, .007)], x, .012, M['sign'][2], 24, z=1.83, axis='y', smooth=False)
        mk.text(WORDS['garage2'], .045, M['sign'][0], x, .012, 1.62, .002)


def blade_sign(mk, M, name='BAR', sign=0, st='box'):
    """sign at right angles to the wall, z 0 = its centre"""
    if mk.lod == 2:
        return
    if st == 'cross':                                                   # pharmacy cross
        a, t = .42, .14
        pts = [(-t, -a), (t, -a), (t, -t), (a, -t), (a, t), (t, t), (t, a), (-t, a), (-t, t), (-a, t), (-a, -t), (-t, -t)]
        mk.prism([(y + .62, z) for y, z in pts], -.07, .07, M['ac_dark'], 'yz')
        for s in (-1, 1):
            mk.prism([(y * .9 + .62, z * .9) for y, z in pts], s * .07, s * .08, M['cross'], 'yz')
        mk.box(-.03, .03, 0, .25, -.04, .04, M['steel'])
        return
    mk.tube([(0, 0, .30), (0, .82, .30)], .012, M['iron'], 6)
    mk.tube([(0, 0, .02), (0, .16, .06), (0, .30, .18), (0, .40, .30)], .008, M['iron'], 6)
    mk.box(-.025, .025, .14, .80, -.24, .24, M['sign'][sign], .008)
    for y in (.24, .70):
        mk.tube([(0, y, .24), (0, y, .30)], .005, M['iron'], 4)
    for s in (-1, 1):
        t = type(mk)(mk.lod); t.text(name, .16, M['letters'], 0, .025, 0, .008, .56)
        mk.merge(t, (0, .47, 0), -s * math.pi / 2)


# ======================================================================== small stuff on walls
def laundry(mk, M, w, seed=0):
    """lines under a window with washing pegged on them: shirts, trousers, towels, sheets, socks"""
    if mk.lod == 2 and not mk.mid:
        return
    rnd = random.Random(seed); a = w / 2; near = mk.lod == 0; sag = lambda x: .02 - .03 * (1 - (x / a) ** 2)
    if not mk.mid:                                                      # (from far only the clothes)
        for s in (-1, 1): mk.tube([(s * a, 0, 0), (s * a, .48, .03)], .008, M['steel'], 5); mk.tube([(s * a, 0, -.16), (s * a, .30, .015)], .006, M['steel'], 4)
        for y in (.18, .32, .46): mk.tube([(-a + w * i / 8, y, sag(-a + w * i / 8)) for i in range(9)], .0022, M['letters'], 3)
    SHAPE = {  # outlines from the line down, half width at a height: (z, x) of size 1
        'towel': (.36, .70, [(0, .5), (.33, .5), (.66, .49), (1, .49)]), 'sheet': (.80, .85, [(0, .5), (.33, .495), (.66, .49), (1, .485)]), 'shirt': (.52, .62, [(0, .5), (.12, .49), (.38, .47), (1, .5)]),
        'trousers': (.36, .95, [(0, .5), (.25, .52), (.6, .47), (1, .42)])}
    for y in (.18, .32, .46):
        x = -a + .06
        while x < a - .16:
            kind = rnd.choice(['towel', 'shirt', 'shirt', 'trousers', 'sheet', 'socks']); m = M['cloth'][rnd.randrange(6)]; ph = rnd.uniform(0, 6)
            if kind == 'socks':
                if not mk.mid and near:
                    for i in range(2):
                        q = x + i * .11; mk.prism([(q, -.23), (q + .02, -.255), (q + .11, -.255), (q + .125, -.235), (q + .115, -.21), (q + .075, -.195), (q + .075, sag(q)), (q, sag(q))], y - .004, y + .004, m)
                x += .27; continue
            l, h, out = SHAPE[kind]; s = rnd.uniform(.85, 1.1); l, h = l * s, h * s
            if x + l > a - .04:
                if l > .5 or x + .3 > a - .04: x += .12; continue
                x += .05; continue
            n = 9 if near else 1 if mk.mid else 3; k = 5 if near else 1 if mk.mid else 2; cx = x + l / 2

            def P(u, v):                                                # u across, v down
                q = next((b[1] + (d[1] - b[1]) * (v - b[0]) / (d[0] - b[0]) for b, d in zip(out, out[1:]) if v <= d[0]), out[-1][1])
                hang = .035 * math.cos((u - .5) * math.tau * 1.0) * (1 - v)      # pegged at two places, it sags between them
                return (cx + l * 2 * q * (u - .5), y + (.012 + .030 * v) * math.sin(u * 11 + ph) + .012 * math.sin(v * 7 + ph), sag(cx) - .012 - max(0, .02 - hang) - h * v)

            def cloth(P, n, k):
                vs = [P(i / n, j / k) for j in range(k + 1) for i in range(n + 1)]
                mk.add(vs, [(j * (n + 1) + i, (j + 1) * (n + 1) + i, (j + 1) * (n + 1) + i + 1, j * (n + 1) + i + 1) for j in range(k) for i in range(n)], m, smooth=True, closed=False)
            if kind == 'trousers' and not mk.mid:                       # two legs below the crotch
                cloth(lambda u, v: P(u, v * .28), n, 2 if near else 1)
                for g in (0, 1): cloth(lambda u, v: P((u * .47 if g == 0 else .53 + u * .47), .28 + v * .72), max(2, n // 2), k)
            else:
                cloth(P, n, k)
            if kind == 'shirt' and not mk.mid:                          # sleeves hang down beside it
                for g in (-1, 1):
                    q = P(.5 + g * .5, .02); e = P(.5 + g * .5, .30)
                    cloth(lambda u, v: (q[0] + g * (.02 + .11 * u * (1 - .35 * v)) - g * .02 * (1 - u), q[1] + .012 * math.sin(u * 6 + v * 3 + ph), q[2] - .05 * u - (q[2] - e[2]) * (v * (1.05 + .25 * u)) + .0), 2, 3 if near else 1)
            if near:
                for u in (.12, .88): q = P(u, 0); mk.box(q[0] - .006, q[0] + .006, y - .010, y + .010, sag(cx) - .035, sag(cx) + .022, M['cloth'][(seed + int(u * 9)) % 6])
            x += l + rnd.uniform(.05, .14)


def box_flowers(mk, M, w, seed=0):
    if mk.lod < 2 or mk.mid:
        flowerbox(mk, M, w, 0, .12, .0, random.Random(seed))


def wallpot(mk, M, seed=0):
    """flower pot in an iron ring on the wall"""
    if mk.lod == 2:
        return
    rnd = random.Random(seed)
    mk.tube([(x, .14 + y, .0) for x, y in _arc(0, 0, .105, 0, math.tau * 11 / 12, 11)], .006, M['iron'], 5, closed=True)
    mk.box(-.012, .012, 0, .05, -.05, .05, M['iron'])
    mk.lathe([(.065, -.14), (.095, .01), (.11, .01), (.112, .045), (.09, .045)], 0, .14, M['clay'] if seed % 3 else M['sign'][2], 12)
    for i in range(6 if mk.lod == 0 else 3):
        q = rnd.randrange(4); u, v = (q % 2) * .5, (q // 2) * .5; yaw = math.pi * i / 6; s = .32
        dx, dy = math.cos(yaw) * s / 2, math.sin(yaw) * s / 2
        z = .0 if i % 2 else -.06
        mk.card((dx, .16 + dy, z), (-dx, .16 - dy, z), (-dx, .19 - dy, z + s), (dx, .19 + dy, z + s), M['geranium'], (u, v, u + .5, v + .5))


def dish(mk, M, seed=0):
    """satellite dish on a wall bracket, looking up to the south"""
    if mk.lod == 2: return
    n, k = (28, 7) if mk.lod == 0 else (16, 3); t = .42; R = .40; c, s = math.cos(t), math.sin(t); O = (0, .30, .22); A = M['ac']

    def at(x, z, d): return (O[0] + x, O[1] + d * c - z * s, O[2] + z * c + d * s)      # in the dish: across, up, towards the satellite
    rings = [[at(R * j / k * math.cos(i * math.tau / n), R * j / k * 1.08 * math.sin(i * math.tau / n), .115 * (j / k) ** 2 + o) for i in range(n)] for o, js in ((0, range(1, k + 1)), (-.012, range(k, 0, -1))) for j in js]
    mk.skin(rings, A, crease=1.0)
    if mk.lod == 0: mk.tube([at((R + .004) * math.cos(i * math.tau / n), (R + .004) * 1.08 * math.sin(i * math.tau / n), .110) for i in range(n)], .006, A, 5, closed=True)
    mk.tube([at(0, -.41, .10), at(0, -.40, .16), at(0, -.12, .47)], .009, M['steel'], 6); mk.tube([at(0, -.13, .44), at(0, -.065, .40)], .030, A, 10); mk.tube([at(0, -.065, .40), at(0, -.045, .388)], .024, M['plastic_dark'], 10)
    mk.tube([at(0, 0, -.015), at(0, -.02, -.10), (0, .16, .02), (0, .16, -.16)], .020, M['steel'], 8); mk.tube([(0, .16, -.08), (0, 0, -.08)], .020, M['steel'], 8); mk.box(-.06, .06, 0, .012, -.18, .02, M['steel'], .003); mk.box(-.045, .045, .15, .22, .02, .13, M['steel'], .004)
    if mk.lod == 0: mk.tube([at(0, -.13, .46), at(.0, -.42, .13), at(.01, -.38, .02), (.02, .20, -.14), (.03, .012, -.17), (.03, .002, -.19)], .0035, M['cable'], 4)


def lantern(mk, M, st=0):
    """wall lantern on a scrolled bracket, z 0 = bracket"""
    m = M['iron']
    if mk.lod == 2:
        return
    y = .52
    mk.box(-.05, .05, 0, .025, -.32, .12, m, .008)
    mk.tube([(0, 0, .05), (0, y, .05)], .012, m, 6)
    pts = [(0, .02, -.28), (0, .10, -.24), (0, .22, -.12), (0, .36, .0), (0, .46, .04)]
    mk.tube(pts, .010, m, 6)
    if mk.lod == 0:
        scroll(mk, lambda a, z: (0, a, z), .12, -.06, .075, m, 1, .007)
    mk.tube([(0, y, .06), (0, y, -.02)], .008, m, 5)
    n = 6 if st else 4
    mk.lathe([(.012, .0), (.03, -.02), (.05, -.05), (.17, -.12), (.18, -.14)][::-1], 0, y, m, n * (1 if mk.lod == 0 else 2), smooth=False)
    mk.lathe([(.10, -.44), (.145, -.14)], 0, y, M['lamp_glass'], n * (1 if mk.lod == 0 else 2), smooth=False)
    for k in range(n):
        a = k * math.tau / n
        mk.tube([(.102 * math.cos(a), y + .102 * math.sin(a), -.45), (.148 * math.cos(a), y + .148 * math.sin(a), -.14)], .008, m, 4)
    mk.lathe([(.01, -.53), (.03, -.50), (.06, -.47), (.115, -.455), (.115, -.435)], 0, y, m, n * 2)


def flag(mk, M, kind=0):
    """flag on a slanted pole (Spain, Andalusia, EU)"""
    p0, p1 = (0, 0, 0), (0, 1.15, 1.45)
    mk.tube([p0, p1], .018, M['letters'], 6)
    mk.lathe([(.01, 0), (.035, .03), (.01, .07)], 0, 1.15, M['brass'], 8, z=1.44)
    bands = {0: ((2, .25), (3, .5), (2, .25)), 1: ((5, 1 / 3), (0, 1 / 3), (5, 1 / 3)), 2: ((1, 1.0),)}[kind]
    n = 12 if mk.lod == 0 else 4; v0 = 0.0
    for c, s in bands:                                                  # hangs from the pole, folded by the wind
        vs = []
        for v in (v0, v0 + s):
            for i in range(n + 1):
                u = i / n; k = .30 + .68 * (1 - v)
                b = (0, p1[1] * k, p1[2] * k)
                vs.append((.10 * math.sin(u * 7 + v * 2) * u + .02 * u, b[1] - .02 + .16 * math.sin(u * 5) * u - .15 * u, b[2] - 1.15 * u))
        fs = [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)]
        mk.add(vs, fs + [tuple(reversed(f)) for f in fs], M['cloth'][c], smooth=True, closed=False)
        v0 += s


def plate(mk, M, text='CALLE'):
    """street name on glazed tiles"""
    if mk.lod:
        return
    mk.box(-.42, .42, 0, .012, -.15, .15, M['cornice'], .004)
    mk.sweep([(.40, .012, -.13), (.40, .012, .13), (-.40, .012, .13), (-.40, .012, -.13)], [(-.012, 0), (0, 0), (0, .003), (-.012, .003)], M['sign'][2], closed=True)
    mk.text(text, .10, M['sign'][2], 0, .012, 0, .003, .70)


def downpipe(mk, M, h, bands=2):
    """zinc rainwater pipe with a hopper head, brackets and a cast-iron shoe"""
    m, y = M['pipe'], .115
    if mk.lod == 2:
        return
    mk.lathe([(.045, .0), (.045, h - .35)], 0, y, m, 10)
    if mk.lod == 0:
        mk.lathe([(.055, .02), (.055, 1.9), (.062, 1.92), (.062, 1.97), (.05, 1.98)], 0, y, M['iron'], 10)
        for i in range(int(h / 1.6)):
            mk.box(-.06, .06, .056, y + .055, 2.3 + i * 1.6, 2.33 + i * 1.6, M['iron'])
    mk.prism([(-.06, h - .42), (.06, h - .42), (.12, h - .22), (.12, h - .05), (-.12, h - .05), (-.12, h - .22)], .058, y + .07, m)


def meterbox(mk, M):
    if mk.lod:
        return
    mk.box(-.28, .28, -.01, .012, .47, 1.25, M['steel'], .004)
    mk.box(-.25, .25, .012, .02, .48, 1.22, M['jbox'], .004)
    for i in range(6):
        mk.box(-.15, .15, .02, .024, 1.02 + i * .025, 1.03 + i * .025, M['iron_grate'])
    mk.box(.19, .215, .02, .035, .82, .88, M['iron'])


def vent(mk, M):
    if mk.lod:
        return
    mk.box(-.10, .10, 0, .015, -.10, .10, M['steel'], .004)
    for i in range(5):
        mk.box(-.08, .08, .015, .025, -.075 + i * .035, -.06 + i * .035, M['iron_grate'])


def grime(mk, M, L):
    """splash-back dirt at the foot of a wall"""
    if mk.lod < 2:
        a = L / 2
        mk.card((a, 0, 0), (-a, 0, 0), (-a, 0, .8), (a, 0, .8), M['grime_base'], (0, 0, L / 2.5, 1))


def weather(mk, M, i=0):
    """a stain 1 x 1 m, bottom left corner on the origin's height: 0-2 runs below a ledge, 3-4 rising damp, 5-7 fallen plaster"""
    if mk.lod < 2 or mk.mid:
        y = .02 if mk.mid else 0                                        # (further off the wall, or the two flicker at that distance)
        mk.card((.5, y, 0), (-.5, y, 0), (-.5, y, 1), (.5, y, 1), M['weather'][i])


def aircon(mk, M, seed=0):
    """outdoor unit of an air conditioner on its brackets, .80 x .55 m: louvred case, fan behind a wire guard, pipes into the wall"""
    if mk.lod == 2:
        if mk.mid:
            mk.box(-.40, .40, .12, .40, .02, .55, M['ac'])
        return
    w, d0, d1, h = .40, .12, .40, .55; m, dk = M['ac'], M['ac_dark']; near = mk.lod == 0; fx = -.10
    mk.box(-w, w, d0, d1, .02, h, m, .012)
    for s in (-1, 1):                                                   # brackets
        mk.box(s * .27, s * .30, 0, d1 + .02, -.03, .0, M['steel']); mk.box(s * .27, s * .30, 0, .03, -.26, 0, M['steel'])
        if near: mk.tube([(s * .285, .02, -.24), (s * .285, d1 - .06, -.02)], .010, M['steel'], 4)
    n = 24 if near else 10; y = d1 + .003; R0 = .215; cz = .285
    ring = lambda r, o: [(fx + r * math.cos(-k * math.tau / n), y + o, cz + r * math.sin(-k * math.tau / n)) for k in range(n)]
    mk.add(ring(R0, 0), [tuple(range(n))], dk, closed=False)            # the dark hole
    if near:
        for k in range(5):                                              # blades
            a = k * math.tau / 5 + seed; P = lambda r, t: (fx + r * math.cos(a + t), y + .004, cz + r * math.sin(a + t))
            mk.add([P(.05, -.3), P(.18, -.16), P(.185, .34), P(.05, .5)], [(3, 2, 1, 0)], M['steel'], closed=False)
        for r in (.05, .085, .12, .155, .19):                           # wire guard: flat rings, two triangles a side
            a, b = ring(r, .016), ring(r + .006, .016); mk.add(a + b, [(k, (k + 1) % n, n + (k + 1) % n, n + k) for k in range(n)], m, closed=False)
        for k in range(4):
            a = k * math.pi / 4 + .39; c, q = .215 * math.cos(a), .215 * math.sin(a); mk.tube([(fx - c, y + .013, cz - q), (fx + c, y + .013, cz + q)], .003, m, 3)
        mk.sweep(ring(R0 + .006, .004), [(-.009, -.006), (.009, -.006), (.009, .016), (-.009, .016)], m, closed=True)
        for k in range(9): mk.box(.19, .36, y - .004, y + .004, .08 + k * .05, .095 + k * .05, dk)
        for k in range(8): mk.box(-w - .003, -w + .004, d0 + .04, d1 - .04, .10 + k * .05, .115 + k * .05, dk)
        mk.box(.20, .34, y - .002, y + .003, .035, .06, M['sign'][2])   # maker's plate
        mk.tube([(w + .03, .30, .16), (w + .05, .24, .10), (w + .05, .10, .06), (w + .05, -.02, .06)], .016, M['cable'], 5); mk.tube([(w, .30, .16), (w + .03, .30, .16)], .016, M['cable'], 5)
        mk.tube([(-.2, .2, .02), (-.2, .16, -.12), (-.17, .03, -.40), (-.17, .02, -.9)], .008, m, 4)


def medallion(mk, M):
    if mk.lod < 2:
        m = M['cornice']
        mk.lathe([(.20, -.01), (.20, .03), (.17, .05), (.14, .035), (.10, .035), (.07, .07), (.01, .09)], 0, 0, m, 20, axis='y')
        for k in range(8 if mk.lod == 0 else 0):
            a = k * math.tau / 8
            mk.lathe([(.03, .03), (.025, .05), (.005, .06)], .12 * math.cos(a), 0, m, 8, z=.12 * math.sin(a), axis='y')


# ======================================================================== runs along the wall (1 m modules etc.)
def dentils(mk, M, L, n=5):
    if mk.lod:
        return
    for i in range(n):
        x = -L / 2 + L * (i + .5) / n
        mk.box(x - .05, x + .05, 0, .10, -.12, 0, M['cornice'], .008)


def modillion(mk, M, m='cornice'):
    """bracket under a cornice, z 0 = underside"""
    if mk.lod < 2:
        mk.prism([(-.02, -.34), (.04, -.33), (.06, -.22), (.12, -.14), (.21, -.09), (.22, 0), (-.02, 0)], -.06, .06, M[m], 'yz')


def pilaster(mk, M, h, w=.42, mat='cornice'):
    """flat pilaster with base and capital"""
    m = M[mat]; a = w / 2
    mk.box(-a, a, -.02, .06, .0, h, m, .01)
    if mk.lod == 2:
        return
    mk.box(-a - .05, a + .05, -.02, .10, 0, .22, m, .015); mk.box(-a - .025, a + .025, -.02, .085, .22, .29, m, .02)
    for i in range(3 if mk.lod == 0 else 0):
        x = (-1 + i) * w * .28
        mk.box(x - .025, x + .025, .05, .075, .45, h - .5, m, .012)
    mk.box(-a - .02, a + .02, -.02, .08, h - .34, h - .29, m, .01)
    mk.box(-a - .05, a + .05, -.02, .11, h - .18, h - .08, m, .02); mk.box(-a - .08, a + .08, -.02, .14, h - .08, h, m, .012)
    if mk.lod == 0:
        for s in (-1, 1):
            scroll(mk, lambda x, z: (x, .10, z), s * (a - .02), h - .22, .075, m, s, .017)


def quoins(mk, M, n, mat='stone', side=1):
    """corner stones, n courses of 0.38 m; the corner is at x 0, the stones run towards side * X"""
    if mk.lod == 2:
        mk.box(0, side * .42, 0, .04, 0, n * .38, M[mat]); return
    for i in range(n):
        mk.box(side * -.045, side * (.52 if i % 2 else .32), -.02, .045, i * .38 + .012, (i + 1) * .38 - .012, M[mat], .015)


def eave(mk, M, L, st='rafter', tile='roof_tile'):
    """under and over a tiled eave (overhang 0.45, pitch 24 deg): rafter tails or corbelled brick, first row of tiles"""
    if mk.lod == 2:
        if mk.mid:
            mk.box(-L / 2, L / 2, 0, .30, -.36, -.21, M['rafter'] if st == 'rafter' else M['cornice'] if st == 'mould' else M['wall'][10])
        return
    n = max(1, round(L / .48))
    if st == 'rafter':
        for i in range(n):
            x = -L / 2 + L * (i + .5) / n
            mk.prism([(-.02, -.36), (.26, -.36), (.38, -.30), (.42, -.24), (.42, -.205), (-.02, -.205)], x - .05, x + .05, M['rafter'], 'yz')
    else:
        for k, (y, z) in enumerate(((.09, -.42), (.19, -.35), (.30, -.28))):
            mk.box(-L / 2, L / 2, -.02, y, z, z + .072, M['cornice'] if st == 'mould' else M['wall'][10])
    k = max(1, round(L / .21)); s = L / k; tp = math.tan(math.radians(24)); m = M[tile]
    if mk.lod == 0:
        for i in range(k):
            x = -L / 2 + (i + .5) * s
            half = [(x + s * .40 * math.cos(math.pi * q / 6), s * .36 * math.sin(math.pi * q / 6)) for q in range(7)]
            vs = [(px, y, .075 - (y) * tp - .0 + q) for y in (.52, -.05) for px, q in half]
            fs = [(q, q + 1, 8 + q, 7 + q) for q in range(6)] + [tuple(range(7))]
            mk.add(vs, [tuple(reversed(f)) for f in fs[:-1]] + [fs[-1], tuple(reversed(fs[-1]))] + fs[:-1], m, smooth=False, closed=False)


def model(mk, M, **k):
    raise RuntimeError('imported in kit_library.py')


# ======================================================================== roofs
def solar(mk, M, n=3):
    """panels in aluminium frames on a rack"""
    t = math.radians(30); c, s = math.cos(t), math.sin(t); F, S = M['alu_light'] if 'alu_light' in M else M['skin_metal'][1], M['steel']; at = lambda x, y, d: (x, y * c - d * s, .25 + y * s + d * c)

    def bar(x0, x1, y0, y1, d0, d1, m): mk.add([at(x, y, d) for d in (d0, d1) for y in (y0, y1) for x in (x0, x1)], [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], m)
    for i in range(n):
        x0 = (i - n / 2) * 1.05; x1 = x0 + 1.02
        if mk.lod == 2: bar(x0, x1, 0, 1.7, 0, .035, M['solar']); continue
        bar(x0 + .012, x1 - .012, .012, 1.688, .004, .030, M['solar'])
        for a in ((x0, x1, 0, .014), (x0, x1, 1.686, 1.7), (x0, x0 + .014, .014, 1.686), (x1 - .014, x1, .014, 1.686)): bar(*a, 0, .035, F)
        if mk.lod == 0:                                                 # cells: silver lines between them
            for j in range(1, 10): bar(x0 + .016, x1 - .016, .014 + 1.672 * j / 10 - (.0035 if j != 5 else .008), .014 + 1.672 * j / 10 + (.0035 if j != 5 else .008), .0302, .0306, F)
            for j in range(1, 6): bar(x0 + .014 + .992 * j / 6 - .003, x0 + .014 + .992 * j / 6 + .003, .016, 1.684, .0302, .0306, F)
            for x in (x0 - .015, x1 - .0): [bar(x, x + .03, y - .02, y + .02, .034, .042, F) for y in (.38, 1.32)]
    a, b = -n / 2 * 1.05 - .05, n / 2 * 1.05 + .02
    if mk.lod < 2:
        for y in (.38, 1.32): bar(a, b, y - .02, y + .02, -.042, 0, F)
        for i in range(n + 1):
            x = a + .15 + (b - a - .3) * i / n; p, q = at(x, .10, -.045), at(x, 1.58, -.045); mk.tube([p, q], .018, S, 6); mk.tube([(x, p[1], .03), p], .018, S, 6); mk.tube([(x, q[1], .03), q], .018, S, 6); mk.tube([(x, p[1], .03), (x, q[1], .03)], .018, S, 6)
            if mk.lod == 0: mk.tube([(x, q[1], .10), at(x, .75, -.045)], .010, S, 5); [mk.box(x - .11, x + .11, y - .16, y + .16, 0, .055, M['concrete'], .008) for y in (p[1], q[1])]


def pergola(mk, M, w=3.4, d=2.6, seed=0):
    """timber frame with braces, cloth hung in waves between the beams, a table with two chairs"""
    from world_kits import garden_chair
    m = M['rafter']; h = 2.3; near = mk.lod == 0
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * w / 2, sy * d / 2; mk.box(x - .055, x + .055, y - .055, y + .055, .03, h, m, .010)
            if mk.lod < 2: mk.box(x - .075, x + .075, y - .075, y + .075, 0, .05, M['steel'], .006); mk.prism([(x - sx * .05, h - .42), (x - sx * .05, h - .34), (x - sx * .40, h), (x - sx * .48, h)], y - .025, y + .025, m)
    mk.turned = True
    for sy in (-1, 1):
        e = w / 2 + .28; mk.prism([(-e, h + .05), (-e + .10, h), (e - .10, h), (e, h + .05), (e, h + .15), (-e, h + .15)], sy * d / 2 - .035, sy * d / 2 + .035, m)
    mk.turned = False; n = 8 if mk.lod < 2 else 3
    for i in range(n):
        x = -w / 2 + w * i / (n - 1); e = d / 2 + .28; mk.prism([(-e, h + .20), (-e + .10, h + .15), (e - .10, h + .15), (e, h + .20), (e, h + .26), (-e, h + .26)], x - .025, x + .025, m, 'yz')
    k = (28, 14, 6)[mk.lod]                                             # the cloth lies on the rafters and hangs between them
    vs = [(-w / 2 + w * i / k, y, h + .268 - .075 * abs(math.sin(math.pi * (n - 1) * i / k)) * (1 if near else .5)) for y in (-d / 2, d / 2) for i in range(k + 1)]
    mk.add(vs, [(i, i + 1, k + 2 + i, k + 1 + i) for i in range(k)], M['sail'][seed % 3], closed=False, smooth=True)
    if mk.lod < 2:
        mk.lathe([(.21, 0), (.21, .015), (.05, .035), (.028, .06), (.028, .69), (.06, .70)], 0, 0, M['frame'][1], 14); mk.lathe([(.38, .70), (.40, .705), (.402, .72), (.395, .73)], 0, 0, m, 22)
        for a in (.5, 3.4): t = type(mk)(mk.lod); garden_chair(t, M, M['frame'][1], M['cloth'][seed % 5], m); mk.merge(t, (.72 * math.cos(a), .72 * math.sin(a), 0), a - math.pi / 2)


def clothesline(mk, M, w=3.2, seed=0):
    if mk.lod == 2 and not mk.mid:
        return
    for s in (-1, 1) if not mk.mid else ():
        mk.tube([(s * w / 2, 0, 0), (s * w / 2, 0, 1.95)], .022, M['steel'], 6)
        mk.tube([(s * w / 2, -.45, 1.9), (s * w / 2, .45, 1.9)], .018, M['steel'], 6)
    t = type(mk)(mk.lod, mk.mid); laundry(t, M, w, seed)
    mk.merge(t, (0, -.32, 1.9))


def skylight(mk, M):
    mk.box(-.65, .65, -.45, .45, 0, .32, M['cornice'], .01)
    mk.prism([(-.5, .32), (.5, .32), (0, .66)], -.68, .68, M['rail_glass'], 'yz')
    for i in range(5 if mk.lod == 0 else 0):
        x = -.68 + 1.36 * i / 4
        mk.sweep([(x, .5, .32), (x, 0, .66), (x, -.5, .32)], SQ(.014), M['steel'], normal=(1, 0, 0))


def antenna(mk, M):
    if mk.lod == 2:
        return
    m = M['steel']
    mk.tube([(0, 0, 0), (0, 0, 3.0)], .02, m, 6)
    for z, l, n in ((2.9, 1.1, 11), (2.35, .8, 7)):
        mk.tube([(0, -l * .3, z), (0, l * .7, z)], .010, m, 5)
        for i in range(n if mk.lod == 0 else 4):
            y = -l * .3 + l * i / ((n if mk.lod == 0 else 4) - 1); r = .22 - .10 * i / n
            mk.tube([(-r, y, z), (r, y, z)], .005, m, 4)
    for a in (0, 2.1, 4.2):
        mk.tube([(0, 0, 1.9), (1.1 * math.cos(a), 1.1 * math.sin(a), 0)], .003, m, 3)
    mk.box(-.15, .15, -.15, .15, 0, .06, M['concrete'])


def vent_cowl(mk, M):
    mk.lathe([(.11, 0), (.11, .7), (.16, .72), (.20, .80), (.16, .92), (.04, .98)], 0, 0, M['steel'], 14)


KITS = {k: v for k, v in list(globals().items()) if callable(v) and getattr(v, '__module__', None) == __name__ and
        k not in ('outline', 'P3', '_arc', 'scroll', 'iron_run', 'flowerbox', 'baluster_row', 'SQ', 'model')}
