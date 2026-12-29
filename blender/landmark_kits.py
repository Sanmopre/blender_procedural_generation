"""Pieces of landmarks (scripts/landmarks.py) and of tiled roofs (scripts/roofs.py), built with meshkit.
Wall pieces: origin on the wall plane, +X along the wall, +Y outwards, +Z up. Roof pieces: +Y points down the slope."""
import math
from facade_kits import P3, SQ, outline

KITS = {}


def kit(f):
    KITS[f.__name__] = f
    return f


def frusta(mk, prof, mat, n=4, turn=None, x=0.0, y=0.0, smooth=False):
    """stacked rings of n sides, prof = [(half width, height)] from bottom to top"""
    turn = math.pi / n if turn is None else turn
    k = 1 / math.cos(math.pi / n)
    vs = [(x + a * k * math.cos(turn + i * math.tau / n), y + a * k * math.sin(turn + i * math.tau / n), h) for a, h in prof for i in range(n)]
    fs = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(prof) - 1) for i in range(n)]
    mk.add(vs, fs + [tuple(reversed(range(n))), tuple((len(prof) - 1) * n + i for i in range(n))], mat, smooth=smooth)


def cross(mk, M, z, s=1.0, x=0.0, y=0.0):
    """ball, vane and cross on top of a spire"""
    mk.lathe([(.05 * s, 0), (.05 * s, .25 * s), (.20 * s, .34 * s), (.27 * s, .52 * s), (.20 * s, .70 * s), (.04 * s, .78 * s)], x, y, M['bronze'], 14, z=z)
    if mk.lod < 2:
        m = M['iron']; t = .022 * s
        mk.box(x - t, x + t, y - t, y + t, z + .75 * s, z + 2.1 * s, m); mk.box(x - .36 * s, x + .36 * s, y - t, y + t, z + 1.58 * s, z + 1.64 * s, m)
        if mk.lod == 0:
            for a, b in ((-.36, 1.61), (.36, 1.61), (0, 2.1)):
                mk.lathe([(.01, -.06 * s), (.055 * s, 0), (.01, .06 * s)], x + a * s, y, m, 8, z=z + b * s)


# ======================================================================== on tiled roofs
@kit
def dormer(mk, M, p=.445, fr=0, slate=0, w=1.3):
    """gabled dormer; z 0 = roof surface at its front, p = slope of the roof"""
    a, h, r = w / 2, 1.42, .42
    wall, tile, f = M['cornice'], M['tile'][2 if slate else 0], M['frame'][fr]
    back = lambda z: -z / p                                             # where the roof reaches the height z
    for s in (-1, 1):                                                   # cheeks
        mk.prism([(0, -.25), (0, h), (back(h), h), (-.02, -.25)], s * a - .06, s * a + .06, wall, 'yz')
    if mk.lod == 2:
        mk.box(-a, a, -.3, .0, -.2, h, wall)
        if mk.mid:
            mk.box(-a + .16, a - .16, 0, .03, .12, h - .16, M['glass'])
    else:
        mk.box(-a, a, -.14, 0, -.25, .12, wall); mk.box(-a, a, -.14, 0, h - .16, h, wall)
        for s in (-1, 1):
            mk.box(s * a, s * (a - .16), -.14, .02, .12, h - .16, wall)
        mk.box(-a - .06, a + .06, -.05, .07, .08, .14, M['stone'], .01)
        g = a - .16
        mk.box(-g, g, -.115, -.105, .12, h - .16, M['glass'])
        for x0, x1 in ((-g, -g + .06), (-.035, .035), (g - .06, g)):
            mk.box(x0, x1, -.105, -.05, .12, h - .16, f)
        for z in (.12, h - .22) + ((.62,) if mk.lod == 0 else ()):
            mk.box(-g, g, -.105, -.055, z, z + (.06 if z != .62 else .03), f)
    mk.prism([(-a - .06, h), (a + .06, h), (0, h + r)], -.12, -.02, wall)          # gable
    o = .16; q = r / (a + .06)
    for s in (-1, 1):                                                   # roof: two slopes that run back into the big one
        e = a + .06 + o
        ze, zr = h - o * q, h + r
        vs = [(s * e, .16, ze), (0, .16, zr), (0, back(zr), zr), (s * e, back(ze), ze)]
        up = [(x, y, z + .09) for x, y, z in vs]
        mk.add(vs + up, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], tile)
    if mk.lod == 0:
        mk.tube([(0, .17, h + r + .09), (0, back(h + r), h + r + .09)], .07, tile, 8)


@kit
def velux(mk, M, p=.445, w=.94, l=1.4):
    """roof window lying in the slope; z 0 = roof surface at its middle"""
    if mk.lod == 2 and not mk.mid:
        return
    k = math.sqrt(1 + p * p)

    def bar(x0, x1, a0, a1, d0, d1, m):                                 # a: down the slope, d: off the surface
        vs = [(x, a / k + d * p / k, -a * p / k + d / k) for d in (d0, d1) for a in (a0, a1) for x in (x0, x1)]
        mk.add(vs, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], m)
    a, b = w / 2, l / 2
    bar(-a - .10, a + .10, -b - .10, b + .16, -.05, .05, M['alu_dark'])
    bar(-a + .07, a - .07, -b + .07, b - .07, .05, .075, M['glass'])
    if mk.lod == 0:
        for x0, x1, y0, y1 in ((-a, -a + .07, -b, b), (a - .07, a, -b, b), (-a, a, -b, -b + .07), (-a, a, b - .07, b)):
            bar(x0, x1, y0, y1, .05, .10, M['frame'][3])


@kit
def roof_stack(mk, M, w=0, n=2):
    """chimney with n flues; z 0 = roof surface"""
    m = [M['cornice'], M['wall'][10], M['wall'][1]][w]; a = .22 + .19 * n; h = 1.35
    mk.box(-a, a, -.27, .27, -.7, h, m, .01)
    mk.box(-a - .06, a + .06, -.33, .33, h, h + .09, M['stone'] if w != 1 else m, .015)
    if mk.lod == 2:
        return
    if mk.lod == 0:
        mk.box(-a - .03, a + .03, -.30, .30, h - .22, h - .16, m, .01)
    for i in range(n):
        x = (i - (n - 1) / 2) * .38
        mk.lathe([(.12, 0), (.105, .32), (.135, .34), (.135, .39), (.10, .40)], x, 0, M['clay'], 12, z=h + .09)


@kit
def roof_aerial(mk, M):
    if mk.lod == 2:
        return
    m = M['steel']
    mk.tube([(0, 0, -.3), (0, 0, 2.6)], .02, m, 6)
    for z, l, n in ((2.5, 1.1, 11), (2.0, .8, 7)):
        mk.tube([(0, -l * .3, z), (0, l * .7, z)], .010, m, 5)
        k = n if mk.lod == 0 else 4
        for i in range(k):
            y = -l * .3 + l * i / (k - 1); r = .22 - .10 * i / k
            mk.tube([(-r, y, z), (r, y, z)], .005, m, 4)


# ======================================================================== churches
@kit
def dome(mk, M, r=4.0, drum=3.0, st=0, wall='cornice', deep=1.2):
    """drum with windows, ribbed dome and lantern; z 0 = a metre below its square base ends, which goes down into the roof by `deep`. st: 0 slate, 1 tiles"""
    k, _, i = wall.partition(':'); w = M[k][int(i)] if i else M[k]
    s, t = M['stone'], M['tile'][2 if st == 0 else 0]
    b = r + .35
    mk.box(-b, b, -b, b, -deep, 1.1, w); mk.box(-b - .15, b + .15, -b - .15, b + .15, 1.1, 1.3, s, .03)
    z0, z1 = 1.3, 1.3 + drum
    frusta(mk, [(r * .96, z0), (r * .96, z1)], w, 8)
    frusta(mk, [(r * .99, z1 - .1), (r * 1.03, z1 + .12), (r * 1.10, z1 + .22), (r * 1.10, z1 + .38), (r * .98, z1 + .40)], s, 8)
    n = 14 if mk.lod == 0 else 7 if mk.lod == 1 else 4
    H = r * 1.12
    prof = [(r * math.cos(q * math.pi / 2 / n * .93), z1 + .38 + H * math.sin(q * math.pi / 2 / n * .93)) for q in range(n + 1)]
    frusta(mk, prof, t, 8)
    top = prof[-1][1]
    if mk.lod < 2:
        for q in range(8):
            a = math.pi / 8 + q * math.tau / 8; c = 1 / math.cos(math.pi / 8)
            mk.tube([(p * c * math.cos(a), p * c * math.sin(a), z + .02) for p, z in prof], .09, M['pipe'], 6)
            a = q * math.tau / 8; ca, sa = math.cos(a), math.sin(a); f = r * .96
            hw = r * .16; hz = drum * .68

            def on(x, y, z):                                            # the window's own frame, turned to the side of the drum
                return (ca * (f + y) - sa * x, sa * (f + y) + ca * x, z)
            o = outline(hw * 2, hz, z0 + drum * .16, 'round', seg=10 if mk.lod == 0 else 6)
            mk.add([on(x, .02, z) for x, z in o], [tuple(range(len(o)))], M['glass'], closed=False)
            path = [on(x, .03, z) for x, z in o]
            mk.tube(path, .07, s, 6, closed=True)
            for x in (-r * .33, r * .33):                               # pilasters of the drum
                vs = [on(x + dx, y, z) for z in (z0, z1) for y in (-.05, .12) for dx in (-.14, .14)]
                mk.add(vs, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)], s)
    l = max(.55, r * .20)                                               # lantern
    frusta(mk, [(l * 1.35, top - .25), (l * 1.35, top + .12), (l, top + .14), (l, top + 1.6 * l + .8), (l * 1.25, top + 1.6 * l + .85), (l * 1.25, top + 1.6 * l + 1.0)], s, 8)
    e = top + 1.6 * l + 1.0
    if mk.lod < 2:
        for q in range(8):
            a = q * math.tau / 8; ca, sa = math.cos(a), math.sin(a); y = l + .012
            pts = [(-l * .22, top + .35), (l * .22, top + .35), (l * .22, top + 1.4 * l + .6), (-l * .22, top + 1.4 * l + .6)]
            mk.add([(ca * y - sa * x, sa * y + ca * x, z) for x, z in pts], [(0, 1, 2, 3)], M['glass'], closed=False)
    frusta(mk, [(l * 1.15, e), (l * .95, e + l * .7), (l * .5, e + l * 1.25), (l * .12, e + l * 1.7)], t, 8)
    cross(mk, M, e + l * 1.65, max(.7, r * .22))


@kit
def chapitel(mk, M, w=5.0, h=8.0, st=0):
    """slate spire of the towers of Castile: ogee roof, small dormers, open lantern and needle. st 1: plain tiled pyramid"""
    a = w / 2; s = M['stone']; t = M['tile'][2 if st == 0 else 0]
    frusta(mk, [(a + .05, -.3), (a + .10, 0), (a + .38, .16), (a + .38, .32), (a + .20, .36)], s, 4)
    if st:
        frusta(mk, [(a + .36, .30), (.12, .32 + a * .95)], t, 4)
        cross(mk, M, .25 + a * .95, .9)
        return
    prof = [(a + .34, .34), (a * .93, .62), (a * .80, h * .16), (a * .66, h * .27), (a * .47, h * .36), (a * .36, h * .41)]
    frusta(mk, prof, t, 4)
    z = h * .41
    frusta(mk, [(a * .42, z), (a * .42, z + .14)], M['pipe'], 4)
    frusta(mk, [(a * .30, z + .1), (a * .30, z + h * .16)], t, 4)       # lantern
    if mk.lod < 2:
        for q in range(4):
            c, d = math.cos(q * math.pi / 2), math.sin(q * math.pi / 2)
            o = outline(a * .30, h * .12, z + .2, 'round', seg=8)
            y = a * .30 + .012
            mk.add([(c * y - d * x, d * y + c * x, zz) for x, zz in o], [tuple(range(len(o)))], M['plastic_dark'], closed=False)
            y0, zz = a * .80, h * .15                                    # dormers of the big slope
            b, g = a * .17, a * .42
            vs = [(-b, y0 - .5, zz), (b, y0 - .5, zz), (b, y0 - .5, zz + g), (0, y0 - .5, zz + g * 1.45), (-b, y0 - .5, zz + g),
                  (-b, y0 + .14, zz), (b, y0 + .14, zz), (b, y0 + .14, zz + g), (0, y0 + .14, zz + g * 1.45), (-b, y0 + .14, zz + g)]
            mk.add([(c * v - d * u, d * v + c * u, k) for u, v, k in vs], [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [(i, (i + 1) % 5, 5 + (i + 1) % 5, 5 + i) for i in range(5)], t)
            mk.add([(c * (y0 + .155) - d * u, d * (y0 + .155) + c * u, k) for u, k in ((-b * .6, zz + .1), (b * .6, zz + .1), (b * .6, zz + g * .95), (-b * .6, zz + g * .95))], [(0, 1, 2, 3)], M['plastic_dark'], closed=False)
    z += h * .16
    frusta(mk, [(a * .42, z), (a * .40, z + .12), (a * .24, z + h * .06), (a * .10, z + h * .16), (.05, h)], t, 4)
    cross(mk, M, h - .1, max(.8, a * .32))


def column(mk, M, x, y, r, z0, z1, m):
    h = z1 - z0
    if mk.lod == 2:
        mk.box(x - r, x + r, y - r, y + r, z0, z1, m); return
    mk.box(x - r * 1.35, x + r * 1.35, y - r * 1.35, y + r * 1.35, z0, z0 + r * .5, m)
    mk.lathe([(r * 1.25, 0), (r * 1.28, r * .2), (r * 1.05, r * .4), (r, r * .5), (r, h * .35), (r * .85, h - r * 2.0), (r * .95, h - r * 1.9), (r * .88, h - r * 1.8), (r * 1.2, h - r * 1.25), (r * 1.2, h - r * 1.1)], x, y, m, 20, z=z0 + r * .5)
    mk.box(x - r * 1.35, x + r * 1.35, y - r * 1.35, y + r * 1.35, z1 - r * .62, z1, m)


@kit
def church_portal(mk, M, w=2.0, h=3.6, H=8.0, st=0):
    """stone portal round a door: columns, entablature, pediment and a niche with its saint (H: total height)"""
    s = M['stone']; a = w / 2 + .30; r = .19; d = .42
    b = a + .85
    for q in (-1, 1):
        mk.box(q * (a - .16), q * b, -.05, .22, -1.0, .75, s, .02)
        mk.box(q * (a - .12), q * (b - .02), -.05, .10, .75, h + .55, s)
        mk.box(q * (a - .12), q * (b + .02), -.05, d + .18, -1.0, .78, s, .02)
        column(mk, M, q * (a + .34), d - .06, r, .78, h + .55, s)
        mk.box(q * (w / 2 + .01), q * (a - .1), -.05, .08, 0, h + .3, s)
    z = h + .55
    top = outline(w + .02, h, 0, 'round', seg=12)
    mk.box(-a, a, -.05, .07, h + .02, z, s)
    for y, u, v in ((d + .12, 0, .22), (d + .04, .22, .50), (d + .22, .50, .60), (d + .34, .60, .72)):
        mk.box(-b - (y - d), b + (y - d), -.05, y, z + u, z + v, s, .01)
    z += .72
    if H - z < 1.6:
        return
    g = min(1.35, (H - z) * .45)                                        # split pediment
    for q in (-1, 1):
        mk.prism([(q * (b + .30), z), (q * .75, z + g), (q * .75, z + g + .22), (q * (b + .42), z + .20), (q * (b + .42), z)], -.05, d + .20, s)
        mk.prism([(q * (b + .1), z), (q * .75, z), (q * .75, z + g)], -.05, .10, s)
    n0, n1 = z + .15, min(H - .75, z + 2.6)                              # niche
    if n1 - n0 > 1.2:
        o = outline(.86, n1 - n0, n0, 'round', seg=10)
        mk.box(-.70, -.43, -.05, .26, n0 - .15, n1 - .1, s, .015); mk.box(.43, .70, -.05, .26, n0 - .15, n1 - .1, s, .015)
        mk.add(P3(o, .015), [tuple(reversed(range(len(o))))], M['granite'], closed=False)
        mk.box(-.80, .80, -.05, .34, n1 - .1, n1 + .12, s, .015); mk.prism([(-.86, n1 + .12), (.86, n1 + .12), (0, n1 + .55)], -.05, .30, s)
        k = (n1 - n0 - .35) / 1.6                                       # the figure
        mk.box(-.24, .24, .0, .24, n0 - .02, n0 + .10, s)
        mk.lathe([(.19 * k, 0), (.21 * k, .10), (.16 * k, .7 * k), (.20 * k, 1.05 * k), (.20 * k, 1.18 * k), (.07 * k, 1.28 * k), (.10 * k, 1.36 * k), (.10 * k, 1.46 * k), (.03, 1.56 * k)], 0, .13, s, 12, z=n0 + .10)


@kit
def oculus(mk, M, r=1.0):
    """round window"""
    mk.lathe([(r + .28, -.02), (r + .28, .10), (r + .14, .16), (r, .08), (r, .02)], 0, 0, M['stone'], 32, axis='y', smooth=False)
    n = 24
    mk.add([(r * math.cos(i * math.tau / n), .03, r * math.sin(i * math.tau / n)) for i in range(n)], [tuple(reversed(range(n)))], M['stained'][1],
           uvs=[(.5 + .5 * math.cos(i * math.tau / n), .5 + .5 * math.sin(i * math.tau / n)) for i in range(n)], closed=False)
    if mk.lod == 0:
        for i in range(8):
            a = i * math.tau / 8
            mk.tube([(r * .25 * math.cos(a), .06, r * .25 * math.sin(a)), (r * math.cos(a), .06, r * math.sin(a))], .035, M['stone'], 5)
        mk.tube([(r * .25 * math.cos(q * math.tau / 14), .06, r * .25 * math.sin(q * math.tau / 14)) for q in range(14)], .04, M['stone'], 5, closed=True)


@kit
def bell(mk, M, r=.42):
    mk.lathe([(r, 0), (r * .92, r * .18), (r * .66, r * .8), (r * .55, r * 1.35), (r * .3, r * 1.6), (.03, r * 1.66)], 0, 0, M['bronze'], 18)
    if mk.lod < 2:
        mk.box(-r * 1.3, r * 1.3, -.09, .09, r * 1.62, r * 2.1, M['rafter'], .02)
        mk.lathe([(.05, -r * .2), (.09, -r * .1), (.03, r * .3)], 0, 0, M['iron'], 8)


@kit
def espadana(mk, M, w=4.0, h=4.6, wall='cornice'):
    """bell gable on top of a facade: two arches, a third one above, pediment and cross"""
    k, _, i = wall.partition(':'); m = M[k][int(i)] if i else M[k]; s = M['stone']
    a = w / 2; y0, y1 = -.75, -.05
    z1 = h * .56
    mk.box(-a, a, y0, y1, -.3, .5, m)
    q = a * .30; c = a * .47                                            # arches: half width and centre
    for x0, x1 in ((-a, -c - q), (-c + q, c - q), (c + q, a)):
        mk.box(x0, x1, y0, y1, .5, z1, m)
    seg = 10 if mk.lod == 0 else 5
    for cx in (-c, c):
        t = z1 - q - .25
        pts = [(cx + q * math.cos(math.pi * j / seg), t + q * math.sin(math.pi * j / seg)) for j in range(seg + 1)]
        for (xa, za), (xb, zb) in zip(pts, pts[1:]):
            mk.prism([(xa, za), (xb, zb), (xb, z1), (xa, z1)], y0, y1, m)
        if mk.lod < 2:
            sub = type(mk)(mk.lod); bell(sub, M, q * .72); mk.merge(sub, (cx, (y0 + y1) / 2, t - q * 1.0))
    mk.box(-a - .12, a + .12, y0 - .12, y1 + .12, z1, z1 + .20, s, .02)
    b = a * .52; z2 = h * .86
    for x0, x1 in ((-b, -q), (q, b)):
        mk.box(x0, x1, y0, y1, z1 + .2, z2, m)
    t = z2 - q - .15
    pts = [(q * math.cos(math.pi * j / seg), t + q * math.sin(math.pi * j / seg)) for j in range(seg + 1)]
    for (xa, za), (xb, zb) in zip(pts, pts[1:]):
        mk.prism([(xa, za), (xb, zb), (xb, z2), (xa, z2)], y0, y1, m)
    if mk.lod < 2:
        sub = type(mk)(mk.lod); bell(sub, M, q * .6); mk.merge(sub, (0, (y0 + y1) / 2, t - q * .85))
        for x in (-a + .2, a - .2):
            mk.lathe([(.16, 0), (.10, .10), (.20, .35), (.14, .55), (.02, .75)], x, (y0 + y1) / 2, s, 12, z=z1 + .2)
    mk.prism([(-b - .15, z2), (b + .15, z2), (0, h)], y0 - .08, y1 + .08, s)
    cross(mk, M, h - .15, .62, 0, (y0 + y1) / 2)


# ======================================================================== public buildings
@kit
def fronton(mk, M, w=7.0, h=1.9, st=0):
    """pediment over the cornice in the middle of a facade. st: 0 coat of arms, 1 clock"""
    a = w / 2; m = M['cornice']; s = M['stone']
    mk.box(-a, a, -.55, .02, 0, .55, m); mk.box(-a - .12, a + .12, -.6, .22, .55, .70, m, .02)
    mk.prism([(-a, .70), (a, .70), (0, .70 + h)], -.5, .0, m)
    for q in (-1, 1):
        mk.prism([(q * (a + .22), .70), (0, .70 + h), (0, .95 + h), (q * (a + .22), .93)], -.56, .24, m)
    if mk.lod == 2:
        return
    c = .70 + h * .40; r = h * .27
    if st:
        import world_kits
        sub = type(mk)(mk.lod); world_kits.clock(sub, M, r); mk.merge(sub, (0, 0, c))
    else:
        mk.prism([(-r * .75, c + r), (r * .75, c + r), (r * .75, c - r * .2), (0, c - r), (-r * .75, c - r * .2)], 0, .10, s)
        mk.box(-.03, .03, .10, .13, c - r * .7, c + r * .9, s); mk.box(-r * .65, r * .65, .10, .13, c + r * .2, c + r * .3, s)
        for k in range(5):
            mk.lathe([(.05, 0), (.03, .16), (.055, .2), (.01, .27)], (k - 2) * r * .34, .05, s, 8, z=c + r)


@kit
def giant_order(mk, M, h=8.0, r=.30, mat='stone'):
    """engaged column with its pedestal, over several storeys"""
    m = M[mat]
    mk.box(-r * 1.7, r * 1.7, -.05, r * 1.75, 0, .5, m, .02)
    column(mk, M, 0, r * .30, r, .5, h, m)


@kit
def entablature(mk, M, w=6.0):
    m = M['stone']
    for y, z0, z1 in ((.50, 0, .28), (.44, .28, .62), (.62, .62, .74), (.80, .74, .92)):
        mk.box(-w / 2 - (y - .5), w / 2 + (y - .5), -.05, y, z0, z1, m, .012)


@kit
def hall_window(mk, M, w=3.0, h=5.0, z=.9, rec=.28):
    """big arched window of a market hall or station, small iron panes"""
    y = -rec + .05 if mk.lod < 2 else .012
    o = outline(w, h, z, 'round', seg=20 if mk.lod == 0 else 8)
    mk.add(P3(o, y), [tuple(reversed(range(len(o))))], M['glass'], closed=False)
    if mk.lod == 2:
        return
    m = M['frame'][2]; sp = z + h - w / 2; a = w / 2
    n = max(3, round(w / .55))
    for i in range(1, n):
        x = -a + w * i / n; top = sp + math.sqrt(max(a * a - x * x, 0)) - .02
        t = .045 if i % 2 == 0 else .025
        mk.box(x - t / 2, x + t / 2, y, y + .05, z, top, m)
    k = max(2, round((sp - z) / .62))
    for i in range(k + 1):
        zz = z + (sp - z) * i / k; mk.box(-a, a, y, y + (.08 if i in (0, k) else .045), zz - .02, zz + .02 + (.05 if i == k else 0), m)
    for q in (.55, 1.0):
        mk.tube([(a * q * math.cos(j * math.pi / 14), y + .03, sp + a * q * math.sin(j * math.pi / 14)) for j in range(15)], .03, m, 5)


@kit
def monitor(mk, M, L=12.0, w=3.2, h=1.7, deep=1.6):
    """glazed lantern along the ridge of a hall"""
    a, b = L / 2, w / 2; f, t = M['frame'][2], M['tile'][2]
    mk.box(-a, a, -b, b, -deep, .25, M['cornice'])
    mk.box(-a + .05, a - .05, -b + .05, b - .05, .25, h, M['glass'])
    n = max(2, round(L / 1.1))
    if mk.lod < 2:
        for y in (-b, b):
            for i in range(n + 1):
                x = -a + L * i / n
                mk.box(x - .04, x + .04, y - .05, y + .05, .25, h, f)
            mk.box(-a, a, y - .05, y + .05, h * .6, h * .6 + .05, f)
        for x in (-a, a):
            for i in range(4):
                y = -b + w * i / 3
                mk.box(x - .05, x + .05, y - .04, y + .04, .25, h, f)
    mk.box(-a - .1, a + .1, -b - .1, b + .1, h, h + .14, f)
    mk.prism([(-b - .3, h + .14), (b + .3, h + .14), (0, h + .14 + b * .55)], -a - .3, a + .3, t, 'yz')


@kit
def lettering(mk, M, text='', w=8.0, h=.42):
    """name of a building in metal letters on its frieze"""
    if mk.lod < 2:
        mk.text(text, h * 1.35, M['letters'], y=.02, depth=.04, maxw=w)
