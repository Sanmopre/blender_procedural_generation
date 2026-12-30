"""What stands around the aircraft: passenger bridges, tractors, trolleys, belt loaders, stairs, catering and fuel lorries, buses, fire
engines, cones, floodlight masts, signs, lights and aerials. Machines: origin on the ground in the middle, front towards +Y (SIZE has the
ground each one takes, for the plan). mk.lod 0 to 2, the big ones 0 to 3."""
import math
from vehicle_kits import loft, wheel
from meshkit import Mesh, round_poly

KITS = {}
SIZE = {  # width and length on the ground
    'pushback': (2.7, 6.0), 'bag_tug': (1.4, 2.9), 'bag_train': (1.6, 14.4), 'uld_train': (2.6, 13.0), 'belt_loader': (2.1, 8.2), 'gpu': (1.7, 4.2), 'stair_truck': (2.5, 8.6), 'catering': (2.6, 8.6), 'fuel_truck': (2.6, 10.6), 'hydrant': (2.3, 6.4),
    'service_truck': (2.1, 6.0), 'apron_bus': (3.0, 13.8), 'fire_engine': (3.1, 11.6), 'high_loader': (3.4, 8.8), 'air_start': (2.0, 4.6), 'follow_me': (1.9, 4.6), 'cone': (.4, .4), 'chock': (.5, .5), 'extinguisher': (.7, .9)}


def kit(f):
    KITS[f.__name__] = f
    return f


def rails(mk, m, runs, h=1.05, r=.022, mid=True, step=1.5):
    """handrails along paths of floor points"""
    if mk.lod > 1: return
    for p in runs:
        up = lambda q, z: [(x, y, w + z) for x, y, w in q]
        mk.tube(up(p, h), r, m, 6)
        if mid and mk.lod == 0: mk.tube(up(p, h * .55), r * .8, m, 5)
        for a, b in zip(p, p[1:]):
            n = max(1, round(math.dist(a, b) / step))
            for i in range(n + 1): q = [a[k] + (b[k] - a[k]) * i / n for k in range(3)]; mk.tube([tuple(q), (q[0], q[1], q[2] + h)], r, m, 5)


def steps(mk, m, x0, x1, a, b, tread=.27):
    """open stairs from a = (y, z) up to b"""
    n = max(2, round(abs(b[1] - a[1]) / .19))
    for i in range(n if mk.lod < 2 else 0):
        y = a[0] + (b[0] - a[0]) * (i + .5) / n; z = a[1] + (b[1] - a[1]) * (i + 1) / n; mk.box(x0, x1, y - tread / 2, y + tread / 2, z - .04, z, m)
    if mk.lod > 1: mk.prism([(a[0], a[1]), (b[0], b[1] - .1), (b[0], b[1]), (a[0], a[1] + .1)], x0, x1, m, 'yz')
    for x in (x0, x1): mk.prism([(a[0], a[1]), (b[0], b[1] - .22), (b[0], b[1] + .03), (a[0], a[1] + .22)], x - .03, x + .03, m, 'yz')


def cabin(mk, M, y0, y1, w, z0, z1, paint, rake=.35, glass_from=None, back=False):
    """driver's cab of a tractor or fire engine between y0 (back) and y1 (front): round edges, wrapped windscreen, doors, mirrors"""
    from meshkit import rounded
    near = mk.lod == 0; g = glass_from or z0 + (z1 - z0) * .46; k = w / 2; t = .07; G, D = M['car_glass'], M['plastic_dark']; n = (5, 2, 1)[min(mk.lod, 2)]; r = min(.16, w * .08)
    lean = lambda z: k - t * max(0, (z - g) / (z1 - g)); q = lambda z: y1 - rake * max(0, (z - g) / (z1 - g))
    def ring(z, i=0.0, o=0.0): a, b = lean(z) - i + o, (q(z) - y0) / 2 - i + o; return rounded(a, b, r + o, z, n, 0, (q(z) + y0) / 2)
    e = .07 if mk.lod < 2 else 0
    mk.skin([ring(z0, .03), ring(z0 + .05), ring(g), ring(z1 - e)] + ([ring(z1 - .02, .03), ring(z1, .09)] if e else []), paint, crease=.75)
    a, b = g + .03, z1 - .15; A, B = ring(a, o=.006), ring(b, o=.006); m = len(A)
    idx = list(range((n + 1) // 2, n + 1 + n // 2 + 1)); mk.add([A[i] for i in idx] + [B[i] for i in idx], [(i, i + 1, len(idx) + i + 1, len(idx) + i)[::-1] for i in range(len(idx) - 1)], G, closed=False, crease=1.0)       # windscreen, round the corners
    ry = lambda z: min(q(z) - r * 1.25, q(a) - .2)
    for s in (-1, 1):
        X = lambda z: s * (lean(z) + .005); P = [(ry(a), a), (y0 + .20, a), (y0 + .20, b), (ry(b), b)]; mk.add([(X(z), y, z) for y, z in round_poly(P, .05, 3 if near else 0)], [tuple(range(len(round_poly(P, .05, 3 if near else 0))))[::-s]], G, closed=False)
        if mk.lod < 2:
            mk.tube([(s * (k - .02), q(a) - .08, g + .50), (s * (k + .14), q(a) + .02, g + .48), (s * (k + .14), q(a) + .02, g + .10)], .014, D, 6); mk.pad(s * (k + .14) - .10, s * (k + .14) + .10, q(a) - .02, q(a) + .06, g + .10, g + .44, .03, D, .01, 3)
            mk.box(s * k, s * (k + .02), y0 + .28, y0 + .42, g - .16, g - .125, D, .004)
            c = k * .72; mk.pad(s * c - .15, s * c + .15, y1 - .05, y1 + .022, z0 + .20, z0 + .37, .03, D, .0, 2); [mk.lathe([(.055, 0), (.06, .015), (.045, .022)], s * c + u, y1 + .018, M['lamp_white'], 12, z=z0 + .285, axis='y') for u in (-.07, .07)]; mk.box(s * (k - .055), s * (k - .015), y1 - .10, y1 - .02, z0 + .24, z0 + .33, M['beacon'])
        if near:
            for y in (y0 + .14, ry(a) + .06): mk.box(s * (k - .001), s * (k + .002), y - .004, y + .004, z0 + .10, g, D)          # door
            mk.box(s * (k - .001), s * (k + .002), y0 + .14, ry(a) + .06, z0 + .10, z0 + .108, D); mk.tube([(s * .35, q(a) + .012, a + .01), (s * .02, q(b * .7 + a * .3) + .02, b * .7 + a * .3)], .007, D, 4)
    if back: mk.add([(x, y0 - .006, z) for x, z in round_poly([(-k + .2, a), (k - .2, a), (k - .25, b), (-k + .25, b)], .05, 3 if near else 0)], [tuple(range(len(round_poly([(-k + .2, a), (k - .2, a), (k - .25, b), (-k + .25, b)], .05, 3 if near else 0))))], G, closed=False)
    mk.pad(-k + .02, k - .02, y1 - .20, y1 + .08, z0 - .10, z0 + .14, .08, D, .02, 4)
    if mk.lod < 2:
        for i in range(4): z = z0 + .20 + i * (g - .10 - z0 - .20) / 4; mk.box(-k * .42, k * .42, y1 - .01, y1 + .014, z, z + (g - .10 - z0 - .20) / 4 * .62, D, .004)
        lamp(mk, M, 0, (y0 + y1) / 2, z1)


def cab(mk, M, y1, w, z0, z1, paint):
    """the cab of a light lorry (assets/vehicles), front at y1, w wide, from z0 to its roof at z1"""
    from vehicle_kits import vehicle
    k, h = w / 1.72, (z1 - z0) / 1.62; vehicle(mk, M, 'titan_cab', paint, int(w * 10), at=(0, y1 - 2.5 * k, z0 - .39 * h), scale=(k, k, h)); lamp(mk, M, 0, y1 - 1.0 * k, z1 - .01)


def lamp(mk, M, x, y, z):
    """turning amber light"""
    mk.lathe([(.09, 0), (.09, .03), (.07, .035), (.075, .13), (.05, .17)], x, y, M['beacon'], 10, z=z)


def chassis(mk, M, w, y0, y1, axles, r=.42, tw=.30, z=.62):
    """frame, axles, wheels, mudguards"""
    D = M['plastic_dark']
    mk.box(-w * .30, w * .30, y0, y1, z - .22, z + .02, D)
    for y in axles:
        if mk.lod < 2: mk.tube([(-w / 2 + .2, y, r), (w / 2 - .2, y, r)], .07, D, 6)
        for s in (-1, 1):
            if mk.lod < 3: wheel(mk, M, s * (w / 2 - tw / 2 - .02), y, r, tw, s)
    for s in (-1, 1):
        mk.box(s * w * .28, s * w * .40, y0 - .04, y0 + .02, z - .16, z - .04, M['lamp_red'])


def hazard(mk, M, x0, x1, y, z0, z1, s=1):
    """yellow and black slanted stripes on a face looking to s * Y"""
    mk.box(x0, x1, y, y + s * .012, z0, z1, M['gse']['yellow'])
    if mk.lod: return
    h = z1 - z0; n = int((x1 - x0) / h / 1.3); d = (x1 - x0) / max(n, 1)
    for i in range(n):
        a = x0 + d * i + .1 * h; mk.prism([(a, z0), (a + h * .5, z0), (min(a + h, x1), z1), (min(a + h, x1) - h * .5, z1)], y + s * .012, y + s * .016, M['plastic_dark'])


@kit
def pushback(mk, M, c=0):
    """tractor that takes the nose wheel between its arms: low and heavy"""
    P, D = M['gse'][('white', 'yellow', 'orange')[c % 3]], M['plastic_dark']; near = mk.lod == 0
    for s in (-1, 1): mk.slab([(-2.9, .30), (2.75, .30), (2.93, .48), (2.95, .90), (.95, 1.02), (-2.75, .92), (-2.92, .75)], s * .62, s * 1.32, P, .09, .06); mk.box(s * .58, s * 1.33, -2.97, -2.88, .35, .8, D, .02)
    mk.box(-.64, .64, .30, 2.9, .30, .97, P, .04); mk.box(-.62, .62, -.35, .30, .28, .62, D, .03); mk.box(-.62, .62, -2.2, -1.9, .16, .34, D, .02)
    for s in (-1, 1): mk.slab([(-1.9, .18), (-1.2, .14), (-1.1, .34), (-1.75, .52)], s * .50, s * .60, D, .03, .01); mk.tube([(s * .54, -.4, .50), (s * .54, -1.3, .30)], .05, M['steel'], 10)          # cradle for the wheel
    cabin(mk, M, 1.15, 2.75, 2.3, .98, 1.98, P, .25, 1.18, back=True)
    for y in (2.05, -1.75):
        for s in (-1, 1):
            wheel(mk, M, s * 1.16, y, .42, .34, s)
            if mk.lod < 2: mk.sweep([(s * 1.325, y + .50 * math.cos(a), .42 + .50 * math.sin(a)) for a in (i * math.pi / 8 for i in range(9))][::1 if near else 2], [(-.03, -.012), (.03, -.012), (.03, .02), (-.03, .02)], D, normal=(1, 0, 0))
    for s in (-1, 1): mk.box(s * .75, s * 1.1, 2.93, 2.965, .62, .76, M['lamp_white'], .01); mk.box(s * .8, s * 1.1, -2.98, -2.92, .62, .72, M['lamp_red'], .01)
    if near:
        for s in (-1, 1):
            for i in range(6): mk.box(s * 1.318, s * 1.326, -.75 + i * .16, -.65 + i * .16, .60, .84, D)
            mk.box(s * .70, s * 1.24, -.9, .6, .972, .985, D)
    hazard(mk, M, -1.25, 1.25, 2.955, .36, .54); rails(mk, D, [[(-1.1, 1.0, 1.02), (-1.1, -.6, 1.0)], [(1.1, 1.0, 1.02), (1.1, -.6, 1.0)]], .35, .018, False)


@kit
def bag_tug(mk, M, c=0):
    """electric tractor for the bag trolleys"""
    P, D = M['gse'][('white', 'blue', 'yellow', 'red')[c % 4]], M['plastic_dark']; near = mk.lod == 0
    mk.slab([(-1.40, .28), (1.30, .28), (1.40, .42), (1.38, .84), (.48, 1.02), (.36, .52), (-.62, .52), (-.68, .95), (-1.38, .92)], -.62, .62, P, .09, .055)
    for s in (-1, 1):
        x = s * .30; mk.slab([(-.60, .55), (-.12, .57), (-.09, .68), (-.14, .73), (-.60, .70)], x - .20, x + .20, D, .03, .03); mk.slab([(-.68, .70), (-.58, .70), (-.62, 1.18), (-.68, 1.26), (-.76, 1.22)], x - .20, x + .20, D, .03, .03)
        mk.lathe([(.06, 0), (.065, .02), (.05, .03)], s * .44, 1.37, M['lamp_white'], 14, z=.68, axis='y') if mk.lod < 2 else mk.box(s * .4, s * .5, 1.36, 1.39, .62, .74, M['lamp_white']); mk.box(s * .42, s * .56, -1.42, -1.38, .66, .76, M['lamp_red'], .008)
    for s in (-1, 1): mk.tube([(s * .56, .50, .98), (s * .55, .34, 1.78), (s * .55, .26, 1.86), (s * .55, -.98, 1.86), (s * .55, -1.07, 1.78), (s * .56, -1.07, .92)], .026, D, 8)
    mk.pad(-.62, .62, -1.14, .36, 1.865, 1.915, .12, P, .02, 5); mk.card((.52, .515, 1.02), (-.52, .515, 1.02), (-.52, .36, 1.82), (.52, .36, 1.82), M['car_glass']); lamp(mk, M, 0, -.3, 1.915)
    if mk.lod < 2: mk.tube([(-.30, .40, .92), (-.30, .16, 1.10)], .022, D, 8); q = .95; mk.tube([(-.30 + .16 * math.cos(a), .15 + .16 * math.sin(a) * .85, 1.11 + .16 * math.sin(a) * .5) for a in (i * math.tau / 18 for i in range(18))], .012, D, 6, closed=True); mk.tube([(0, -1.4, .42), (0, -1.55, .42)], .04, M['steel'], 8)
    if near:
        mk.pad(-.50, .50, .52, 1.26, .96, .97, .08, D, 0, 3) if 0 else None; mk.box(-.625, .625, -1.30, -.74, .60, .64, D); mk.box(.05, .48, .36, .44, .86, 1.0, D, .02)
        for i in range(5): mk.box(-.26, .26, 1.385, 1.398, .46 + i * .045, .485 + i * .045, D)
    for y in (.88, -.95):
        for s in (-1, 1): wheel(mk, M, s * .56, y, .29, .20, s)


def pile_of_bags(mk, M, x0, x1, y0, y1, z, rows, seed):
    """cases in rows, never one in another"""
    n = seed
    for r in range(rows):
        y = y0
        while y < y1 - .3:
            n = (n * 1103515245 + 12345) & 0x7fffffff; w = .30 + (n >> 8) % 5 * .05; h = .26 + (n >> 12) % 4 * .03; x = x0
            w = min(w, y1 - y)
            while x < x1 - .42:
                n = (n * 1103515245 + 12345) & 0x7fffffff; l = min(.48 + (n >> 9) % 5 * .06, x1 - x)
                if (n >> 5) % 9 or r == 0:
                    m = M['bag'][(n >> 14) % 7]; mk.box(x + .012, x + l - .012, y + .012, y + w - .012, z + r * .36, z + r * .36 + h, m, .035)
                    if mk.lod == 0: mk.box(x + l / 2 - .09, x + l / 2 + .09, y + .002, y + .014, z + r * .36 + h * .45, z + r * .36 + h * .55, M['plastic_dark'])
                x += l
            y += w


@kit
def bag_train(mk, M, n=4, c=0, load=1):
    """baggage trolleys with roofs, coupled; the drawbar of the first is at the front"""
    P, D, S = M['gse'][('blue', 'grey', 'green')[c % 3]], M['plastic_dark'], M['steel']; L = 3.6; y = L * n / 2
    for i in range(n):
        a, b = y - L * i - .55, y - L * (i + 1) + .10                       # front and back of the bed
        mk.box(-.75, .75, b, a, .42, .52, P, .01); mk.tube([(0, a, .40), (0, a + .52, .34)], .035, S, 6)
        for s in (-1, 1):
            for e in (a - .03, b + .03): mk.tube([(s * .72, e, .5), (s * .72, e, 1.86)], .025, P, 5)
            for e in (a - .55, b + .55): wheel(mk, M, s * .62, e, .20, .12, s)
            if mk.lod == 0:
                for z in (.85, 1.2): mk.tube([(s * .72, a - .03, z), (s * .72, b + .03, z)], .014, P, 4)
        mk.box(-.78, .78, b - .02, a + .02, 1.86, 1.90, P, .01)
        for e in (a - .03, b + .03): mk.box(-.72, .72, e - .012, e + .012, .52, 1.2, S)
        k = (load + i * 2 + c) % 4 if load else 0
        if k and mk.lod < 2: pile_of_bags(mk, M, -.68, .68, b + .08, a - .08, .52, k, 17 + i * 31 + c * 7 + load)
        elif k: mk.box(-.62, .62, b + .1, a - .1, .52, .52 + k * .33, M['bag'][(i + c) % 7])


@kit
def uld_train(mk, M, n=3, c=0):
    """containers of the lower hold on roller dollies"""
    P, S = M['gse'][('yellow', 'grey')[c % 2]], M['steel']; L = 4.3; y = L * n / 2; O = [(-.78, 0), (.78, 0), (1.22, .47), (1.22, 1.60), (-.78, 1.60)]
    for i in range(n):
        m = y - L * i - 2.35; mk.box(-1.25, 1.25, m - 1.65, m + 1.65, .38, .50, P, .01); mk.tube([(0, m + 1.65, .40), (0, m + 2.25, .34)], .04, S, 6)
        for s in (-1, 1):
            for e in (m - 1.1, m + 1.1): wheel(mk, M, s * 1.02, e, .20, .14, s)
        if mk.lod == 0:
            for k in range(9): mk.tube([(-1.1, m - 1.5 + k * .375, .52), (1.1, m - 1.5 + k * .375, .52)], .025, S, 5)
        if (i * 5 + c) % 4 == 3: continue
        U = M['uld']; mk.prism([(a, b + .56) for a, b in O], m - .76, m + .76, U)
        if mk.lod < 2:
            for a in (-.78, -.02, .74): mk.box(a, a + .04, m + .76, m + .775, .60, 2.10, S); mk.box(a, a + .04, m - .775, m - .76, .60, 2.10, S)
            mk.box(-.6, .1, m + .778, m + .782, 1.25, 1.75, M['aero_' + ('navy', 'orange', 'wine', 'teal')[(i + c) % 4]]); mk.box(.2, .7, m + .778, m + .782, 1.45, 1.70, M['frame'][0]); mk.box(-.79, 1.23, m - .77, m + .77, .54, .58, S)


@kit
def belt_loader(mk, M, h=2.4, c=0):
    """conveyor on wheels, raised at the front to height h of the hold's sill"""
    P, D = M['gse'][('yellow', 'white', 'orange')[c % 3]], M['plastic_dark']
    mk.box(-.98, .98, -2.6, 2.4, .38, .78, P, .05)
    for y in (1.55, -1.75):
        for s in (-1, 1): wheel(mk, M, s * .86, y, .34, .24, s)
    a, b = (-4.0, .92), (4.0, h); d = (b[1] - a[1]) / 8; Z = lambda y: a[1] + (y + 4.0) * d
    mk.prism([(-4.0, a[1] - .22), (4.0, h - .22), (4.0, h - .06), (-4.0, a[1] - .06)], -.02, .72, P, 'yz'); mk.prism([(-4.02, a[1] - .10), (4.02, h - .10), (4.02, h), (-4.02, a[1])], .06, .64, M['rubber'], 'yz')
    for y in (-2.0, 1.5): mk.tube([(.35, y, .7), (.35, y + .5, Z(y + .5) - .2)], .05, M['steel'], 6)
    mk.box(-.9, -.35, -.35, .15, .78, 1.0, D, .04); mk.box(-.9, -.35, -.45, -.33, .95, 1.55, D, .04)
    if mk.lod == 0:
        mk.tube([(-.62, .75, .78), (-.62, .55, 1.25)], .025, D, 5); mk.lathe([(.18, 0), (.2, .015), (.18, .03)], -.62, .53, D, 14, z=1.24)
        for i in range(12): y = -3.8 + i * .66; mk.prism([(y, Z(y)), (y + .05, Z(y) + .006), (y + .05, Z(y) + .02), (y, Z(y) + .02)], .08, .62, D, 'yz')
    rails(mk, D, [[(.74, -3.6, Z(-3.6)), (.74, 3.4, Z(3.4))]], .75, .02, False, 2.3); lamp(mk, M, -.8, -2.3, .78); mk.box(.02, .68, 4.0, 4.10, h - .2, h - .02, M['rubber'], .03)


@kit
def gpu(mk, M, c=0):
    """ground power unit on a trailer"""
    P, D = M['gse'][('yellow', 'white', 'blue')[c % 3]], M['plastic_dark']; near = mk.lod == 0
    mk.slab([(-1.75, .46), (1.25, .46), (1.25, 1.40), (1.05, 1.65), (-1.62, 1.65), (-1.75, 1.52)], -.80, .80, P, .07, .05); mk.box(-.7, .7, -1.7, 1.2, .34, .46, D)
    for x in (-.45, .45): mk.tube([(x, 1.2, .40), (0, 1.85, .36)], .032, M['steel'], 8)
    mk.tube([(0, 1.80, .36), (0, 2.02, .34)], .035, M['steel'], 8)
    for y in (.75, -1.2):
        for s in (-1, 1): wheel(mk, M, s * .70, y, .27, .18, s)
    if mk.lod < 2:
        for s in (-1, 1):
            mk.box(s * .797, s * .806, -1.55, -.45, .70, 1.48, D)
            for i in range(9 if near else 5): z = .74 + i * (.082 if near else .148); mk.prism([(s * .806, z), (s * .822, z - .012), (s * .822, z + .004), (s * .806, z + .045)], -1.50, -.50, P, 'xz')
            for a, b in ((-.35, .35), (.42, 1.12)) if near else (): [mk.box(s * .798, s * .803, y0, y1, z0, z1, D) for y0, y1, z0, z1 in ((a, b, .60, .606), (a, b, 1.52, 1.526), (a, a + .006, .60, 1.526), (b - .006, b, .60, 1.526))]; mk.box(s * .80, s * .815, b - .14, b - .06, 1.02, 1.10, D, .004)
        mk.box(-.5, .5, 1.245, 1.258, .86, 1.36, D); mk.tube([(.5, -1.2, 1.64), (.5, -1.2, 1.88), (.5, -1.24, 1.97), (.5, -1.34, 2.0)], .045, M['engine_metal'], 10); lamp(mk, M, 0, .85, 1.65)
        if near:
            for i in range(3): mk.lathe([(.05, 0), (.052, .008), (.044, .010)], -.30 + i * .16, 1.256, M['frame'][0], 14, z=1.22, axis='y'); mk.box(-.34 + i * .16, -.30 + i * .16, 1.256, 1.27, 1.02, 1.06, M['gse'][('green', 'red', 'orange')[i]], .004)
            for i in range(4): mk.tube([(.10 + (.17 + i * .004) * math.cos(a) + .12, 1.275 + .02 * i, .98 + (.10 + i * .004) * math.sin(a)) for a in (j * math.tau / 16 for j in range(16))], .014, M['rubber'], 6, closed=True)      # its cable, rolled up


@kit
def air_start(mk, M, c=0):
    """air conditioner for the parked aircraft, on a trailer"""
    P, D = M['gse'][('white', 'yellow')[c % 2]], M['plastic_dark']; near = mk.lod == 0
    mk.slab([(-2.2, .56), (1.7, .56), (1.7, 1.74), (1.45, 2.0), (-2.05, 2.0), (-2.2, 1.85)], -.95, .95, P, .09, .06); mk.box(-.85, .85, -2.1, 1.6, .38, .56, D)
    for y in (1.0, -1.4):
        for s in (-1, 1): wheel(mk, M, s * .80, y, .32, .22, s)
    for y in (-1.45, -.35): mk.lathe([(.44, 0), (.44, .09), (.40, .10), (.40, .03), (.002, .028)], 0, y, D, 24, z=1.995); [mk.tube([(-.41, y + o, 2.09), (.41, y + o, 2.09)], .006, M['steel'], 4) for o in (-.2, 0, .2)] if near else None
    for x in (-.5, .5): mk.tube([(x, 1.65, .44), (0, 2.12, .37)], .032, M['steel'], 8)
    mk.tube([(0, 2.08, .37), (0, 2.25, .34)], .035, M['steel'], 8)
    if mk.lod < 2:
        mk.lathe([(.21, 0), (.21, .05), (.17, .06), (.17, .20), (.15, .20), (.14, .02), (.002, .02)], .4, 1.69, M['steel'], 18, z=1.05, axis='y')
        for s in (-1, 1):
            mk.box(s * .947, s * .955, -1.75, -.15, .85, 1.75, D)
            for i in range(10 if near else 5): z = .89 + i * (.086 if near else .172); mk.prism([(s * .955, z), (s * .972, z - .012), (s * .972, z + .004), (s * .955, z + .05)], -1.70, -.20, P, 'xz')
            if near: [mk.box(s * .948, s * .953, y0, y1, z0, z1, D) for y0, y1, z0, z1 in ((.15, 1.35, .72, .727), (.15, 1.35, 1.72, 1.727), (.15, .157, .72, 1.727), (1.343, 1.35, .72, 1.727), (.745, .752, .72, 1.727))]; mk.box(s * .95, s * .966, .62, .70, 1.20, 1.30, D, .004)
        lamp(mk, M, .7, 1.2, 1.995)


@kit
def stair_truck(mk, M, h=3.4, c=0, canopy=1):
    """passenger stairs on a lorry; the top platform is at the front, at height h"""
    P = M['gse'][('white', 'grey')[c % 2]]; S = M['alu_light']; chassis(mk, M, 2.3, -4.1, 3.0, (2.0, -2.3), .38, .26, .60)
    mk.box(-1.1, 1.1, -3.9, 1.3, .60, .72, P); cab(mk, M, 3.05, 2.1, .50, 1.95, P)
    x = .85; top = 2.6; steps(mk, S, -x, x, (-4.0, .45), (top, h)); mk.box(-x - .1, x + .1, top, 4.15, h - .12, h, S, .01); mk.box(-x - .05, x + .05, 4.15, 4.28, h - .16, h - .02, M['rubber'], .03)
    for s in (-1, 1):
        mk.tube([(s * .8, 1.2, .7), (s * .8, 2.2, h - .45)], .06, M['steel'], 8); mk.tube([(s * .8, -1.6, .7), (s * .8, -1.0, 1.65)], .06, M['steel'], 8)
        a, b = (-3.9, .47), (top, h); X = s * (x + .05); mk.prism([(a[0], a[1] + .05), (b[0], b[1] + .03), (4.1, h + .03), (4.1, h + 1.05), (b[0], h + 1.05), (a[0], a[1] + 1.05)], X - .015, X + .015, M['panel']['white'], 'yz')
        mk.tube([(X, a[0], a[1] + 1.08), (X, b[0], h + 1.08), (X, 4.1, h + 1.08)], .028, S, 6)
        mk.box(X - .02, X + .02, .0, 1.8, 1.75, 1.95, M['aero_' + ('orange', 'navy')[c % 2]]) if mk.lod == 0 else None
    if canopy:
        for s in (-1, 1): mk.tube([(s * .9, top, h + 1.0), (s * .9, top, h + 2.15)], .03, S, 6); mk.tube([(s * .9, 4.05, h + 1.0), (s * .9, 4.05, h + 2.15)], .03, S, 6)
        mk.prism([(-1.0, h + 2.12), (1.0, h + 2.12), (.7, h + 2.38), (-.7, h + 2.38)], top - .1, 4.12, M['panel']['white'])
    for s in (-1, 1): mk.tube([(s * 1.0, -3.2, .5), (s * 1.0, -3.2, .05)], .05, M['steel'], 6); mk.box(s * 1.0 - .13, s * 1.0 + .13, -3.33, -3.07, 0, .05, M['steel'])


@kit
def catering(mk, M, h=3.4, c=0):
    """high lift lorry: the box raised on scissors to height h, a platform at its front"""
    P = M['gse']['white']; A = M['aero_' + ('teal', 'orange', 'wine')[c % 3]]; D = M['plastic_dark']; chassis(mk, M, 2.4, -4.1, 3.7, (2.75, -2.4), .46, .28, .78)
    cab(mk, M, 3.85, 2.3, .62, 2.35, P); b = h - .15; mk.box(-1.24, 1.24, -4.2, 1.95, b, b + 2.35, P, .03); mk.box(-1.15, 1.15, -4.1, 1.8, .78, .92, D)
    for s in (-1, 1):
        for q in ((-3.7, 1.4), (1.4, -3.7)): mk.prism([(q[0] - .1, .92), (q[0] + .1, .92), (q[1] + .1, b), (q[1] - .1, b)], s * .95 - .04 - (.09 if q[0] > 0 else 0), s * .95 + .04 - (.09 if q[0] > 0 else 0), M['steel'], 'yz')
        mk.box(s * 1.24, s * 1.25, -4.0, 1.7, b + .55, b + 1.05, A); mk.box(s * 1.24, s * 1.252, -4.0, 1.7, b + .40, b + .47, A)
        mk.tube([(s * 1.05, 1.55, .8), (s * 1.05, 1.55, .05)], .06, M['steel'], 6); mk.box(s * 1.05 - .16, s * 1.05 + .16, 1.4, 1.7, 0, .05, D)
    mk.box(-.9, .9, 1.95, 3.75, h - .12, h, M['steel']); mk.card((.85, 1.96, h + .02), (-.85, 1.96, h + .02), (-.85, 1.96, b + 2.2), (.85, 1.96, b + 2.2), M['shutter']); rails(mk, D, [[(-.88, 1.98, h), (-.88, 3.7, h)], [(.88, 1.98, h), (.88, 3.7, h)]], 1.05)
    mk.card((-1.1, -4.21, b + .1), (1.1, -4.21, b + .1), (1.1, -4.21, b + 2.2), (-1.1, -4.21, b + 2.2), M['shutter'])


@kit
def fuel_truck(mk, M, c=0):
    P = M['gse'][('white', 'yellow')[c % 2]]; D = M['plastic_dark']; chassis(mk, M, 2.5, -5.2, 4.9, (3.7, -2.6, -3.95), .50, .30, .88); cab(mk, M, 5.1, 2.45, .60, 2.75, P)
    el = lambda y, q: [(1.18 * q * math.copysign(abs(math.cos(a)) ** .75, math.cos(a)), y, 1.95 + .92 * q * math.copysign(abs(math.sin(a)) ** .75, math.sin(a))) for a in (k * math.tau / 24 for k in range(24))]
    loft(mk, [el(-5.15, .86), el(-5.05, .98), el(-4.95, 1), el(2.65, 1), el(2.75, .98), el(2.85, .86)], P); A = M['aero_' + ('orange', 'teal')[c % 2]]
    loft(mk, [el(-2.0, 1.006), el(-1.2, 1.006)], A, caps=False); loft(mk, [el(.6, 1.006), el(1.0, 1.006)], A, caps=False); mk.box(-1.2, 1.2, -5.0, 2.8, .88, 1.05, D)
    for s in (-1, 1): mk.box(s * .85, s * 1.24, -1.6, 2.2, .42, 1.12, P, .03); mk.box(s * 1.24, s * 1.25, -1.4, .2, .5, 1.05, M['shutter']); mk.box(s * 1.24, s * 1.25, .4, 2.0, .5, 1.05, M['alu_dark'])
    mk.box(-.35, .35, -4.6, 2.4, 2.86, 2.90, M['steel']); rails(mk, M['steel'], [[(-.45, -4.6, 2.84), (-.45, 2.4, 2.84)]], .5, .02, False, 2.3)
    for y in (-3.6, -1.1, 1.5): mk.lathe([(.28, 0), (.28, .08), (.2, .13)], 0, y, M['steel'], 14, z=2.88)


@kit
def hydrant(mk, M, c=0):
    """dispenser that fuels from the pits in the ground"""
    P = M['gse'][('white', 'yellow')[c % 2]]; D = M['plastic_dark']; chassis(mk, M, 2.1, -3.0, 2.9, (2.0, -1.9), .38, .24, .62); cab(mk, M, 3.05, 2.05, .46, 2.05, P)
    mk.box(-1.05, 1.05, -3.0, 1.2, .62, .74, P); mk.box(-.95, .95, -.6, .9, .74, 1.65, P, .03); mk.lathe([(.34, 0), (.34, 1.0), (.26, 1.16)], -.5, -1.4, M['alu_light'], 16, z=.74); mk.lathe([(.34, 0), (.34, 1.0), (.26, 1.16)], .4, -1.4, M['alu_light'], 16, z=.74)
    if mk.lod < 2:
        for i in range(4): mk.lathe([(.42 - i * .05, 0), (.42 - i * .05, .06)], 0, -2.8 + i * .08, D, 16, z=1.3, axis='y')
        for z in (.95, 1.25): mk.box(.95, .965, -.4, .7, z, z + .2, M['shop_glass'])
        rails(mk, D, [[(-1.0, -2.9, .74), (-1.0, -.7, .74)], [(1.0, -2.9, .74), (1.0, -.7, .74)]], .9)


@kit
def service_truck(mk, M, c=0):
    """water (blue band) or toilet (green band) lorry"""
    P = M['gse']['white']; D = M['plastic_dark']; chassis(mk, M, 2.0, -2.9, 2.7, (1.85, -1.75), .36, .24, .60); cab(mk, M, 2.85, 1.95, .44, 1.98, P)
    mk.box(-.98, .98, -2.6, 1.0, .60, .70, D); mk.box(-.92, .92, -1.7, .9, .70, 1.75, P, .08); mk.box(-.93, .93, -1.68, .88, 1.05, 1.25, M['gse'][('blue', 'green')[c % 2]]); mk.box(-.7, .7, -2.75, -2.0, 1.0, 1.06, M['steel']); rails(mk, D, [[(-.7, -2.0, 1.06), (-.7, -2.75, 1.06), (.7, -2.75, 1.06), (.7, -2.0, 1.06)]], .95)


@kit
def apron_bus(mk, M, c=0):
    from vehicle_kits import vehicle
    A = M['aero_' + ('teal', 'navy', 'orange')[c % 3]]; vehicle(mk, M, 'bus', A, swap={'white': M['gse']['white'], 'seat': M['plastic_dark'], 'amber': M['gse']['yellow'], 'steel': M['gse']['grey']}); lamp(mk, M, 0, 5.0, 3.0)


@kit
def fire_engine(mk, M, c=0):
    """airport fire engine with a roof monitor, three axles"""
    P = M['gse'][('red', 'hivis')[c % 2]]; D, S, Y = M['plastic_dark'], M['shutter'], M['gse']['yellow']; near = mk.lod == 0; chassis(mk, M, 3.0, -5.5, 5.2, (3.6, -2.2, -3.9), .68, .42, 1.05)
    cabin(mk, M, 3.0, 5.6, 2.95, .85, 3.15, P, .55, 1.55); mk.slab([(-5.6, 1.05), (2.9, 1.05), (2.9, 3.20), (-5.2, 3.20), (-5.6, 2.85)], -1.48, 1.48, P, .12, .07)
    for s in (-1, 1):
        for a, b, z0 in ((-5.1, -4.95, 0), (-3.05, -3.0, 0)): pass
        for a, b, z0 in ((-5.25, -3.15, 1.62), (-3.0, -1.35, 1.62), (-1.15, .05, 1.28), (.20, 1.40, 1.28), (1.55, 2.70, 1.28)):                 # lockers with roller shutters
            mk.box(s * 1.475, s * 1.484, a, b, z0, 2.66, S)
            if near:
                for y0, y1, z, z1 in ((a - .03, a, z0 - .03, 2.70), (b, b + .03, z0 - .03, 2.70), (a, b, 2.66, 2.70), (a, b, z0 - .03, z0)): mk.box(s * 1.475, s * 1.496, y0, y1, z, z1, M['alu_light'], .003)
                for i in range(int((2.62 - z0) / .09)): mk.box(s * 1.482, s * 1.487, a, b, z0 + .05 + i * .09, z0 + .058 + i * .09, D)
                mk.tube([(s * 1.50, a + .2, z0 + .05), (s * 1.50, b - .2, z0 + .05)], .012, D, 5)
        mk.box(s * 1.478, s * 1.486, -5.3, 2.8, 2.82, 2.98, M['frame'][0]); mk.box(s * 1.478, s * 1.488, -1.3, 2.8, 1.10, 1.22, Y)
        for y in (-2.2, -3.9, 3.6): mk.sweep([(s * 1.40, y + .84 * math.cos(a), .72 + .84 * math.sin(a)) for a in (i * math.pi / 10 for i in range(11))][::1 if near else 2], [(-.12, -.02), (.12, -.02), (.12, .025), (-.12, .025)], D, normal=(1, 0, 0), smooth=near) if mk.lod < 2 else None
    mk.lathe([(.24, 0), (.24, .04), (.16, .06), (.15, .26), (.10, .30)], 0, 4.0, M['steel'], 18, z=3.14); mk.tube([(0, 3.8, 3.5), (0, 5.0, 3.60)], .085, Y, 12); mk.tube([(0, 5.0, 3.60), (0, 5.3, 3.625)], .115, D, 12)
    for s in (-1, 1): mk.pad(s * 1.0 - .28, s * 1.0 + .28, 3.45, 3.72, 3.14, 3.30, .08, M['sign'][2], .03, 4)
    if mk.lod < 2:
        mk.box(-.62, .62, -4.8, 2.4, 3.2, 3.23, M['steel']); L = M['alu_light']                                       # walkway, ladder, suction hoses
        for x in (-1.12, -.80): mk.box(x - .025, x + .025, -4.4, 1.2, 3.28, 3.35, L)
        for i in range(19 if near else 6): y = -4.25 + i * (.29 if near else 1.0); mk.tube([(-1.12, y, 3.315), (-.80, y, 3.315)], .014, L, 5)
        for x in (.80, 1.04): mk.tube([(x, -4.6, 3.32), (x, 1.8, 3.32)], .085, D, 12); [mk.tube([(x, y, 3.32), (x, y + .12, 3.32)], .10, M['brass'], 12) for y in (-4.72, 1.8)]
        rails(mk, L, [[(-1.36, 2.6, 3.2), (-1.36, -5.0, 3.2)], [(1.36, 2.6, 3.2), (1.36, -5.0, 3.2)]], .32, .018, False, 2.0)
        for s in (-1, 1): mk.box(s * 1.05, s * 1.35, -5.63, -5.58, 1.55, 1.90, M['lamp_red'], .01); mk.box(s * 1.05, s * 1.35, -5.63, -5.58, 1.93, 2.05, M['beacon'], .01)
        if near:
            for i in range(9): mk.box(.55, .95, -5.70, -5.60, 1.3 + i * .22, 1.33 + i * .22, L, .004)
            for x in (.55, .95): mk.tube([(x, -5.62, 1.2), (x, -5.70, 1.25), (x, -5.70, 3.2), (x, -5.45, 3.32)], .018, L, 6)
    mk.tube([(0, 5.6, .95), (0, 5.85, .85)], .08, Y, 10); hazard(mk, M, -1.4, 1.4, -5.6, 1.1, 1.5, -1)


@kit
def high_loader(mk, M, h=2.4, c=0):
    """lifts containers to the hold"""
    P, D, S = M['gse'][('yellow', 'white')[c % 2]], M['plastic_dark'], M['steel']
    mk.box(-1.55, 1.55, -4.2, 4.1, .35, .62, P, .03)
    for z, a, b in ((.95, -4.3, 1.2), (h, 1.5, 4.3)):
        mk.box(-1.45, 1.45, a, b, z - .16, z - .04, P, .01)
        for i in range(int((b - a) / (.3 if mk.lod == 0 else 1.4))): y = a + .15 + i * (.3 if mk.lod == 0 else 1.4); mk.tube([(-1.2, y, z - .02), (1.2, y, z - .02)], .045, S, 6)
        for s in (-1, 1): mk.box(s * 1.32, s * 1.45, a, b, z - .04, z + .10, P)
    for s in (-1, 1):
        for q in ((1.7, 4.0), (4.0, 1.7)): mk.prism([(q[0] - .09, .62), (q[0] + .09, .62), (q[1] + .09, h - .16), (q[1] - .09, h - .16)], s * 1.2 - .04 - (.09 if q[0] > 2 else 0), s * 1.2 + .04 - (.09 if q[0] > 2 else 0), S, 'yz')
        for y in (-3.0, -2.1, 2.9): wheel(mk, M, s * 1.38, y, .34, .24, s)
    mk.box(-1.68, -1.5, 1.6, 3.2, h - .1, h - .02, S); rails(mk, D, [[(-1.68, 1.6, h - .02), (-1.68, 3.2, h - .02)]], 1.0); mk.box(-1.68, -1.52, 2.9, 3.2, h - .02, h + .9, D, .02)


@kit
def follow_me(mk, M):
    """marshaller's car, yellow, with its board"""
    from vehicle_kits import car
    m = dict(M); m['paint_car'] = [M['gse']['yellow']] * len(M['paint_car']); car(mk, m, 'suv', 0)
    mk.box(-.62, .62, -.30, -.18, 1.70, 2.12, M['plastic_dark'], .02); lamp(mk, M, 0, .1, 1.68)
    if mk.lod < 2: t = Mesh(mk.lod); t.text('FOLLOW ME', .20, M['gse']['yellow'], 0, 0, 0, .01, 1.1); mk.merge(t, (0, -.305, 1.91), math.pi); mk.merge(t, (0, -.175, 1.91), 0)


# ------------------------------------------------------------ small things on the ground
@kit
def cone(mk, M):
    mk.box(-.18, .18, -.18, .18, 0, .035, M['rubber'], .01); O, W = M['gse']['orange'], M['frame'][0]; r = lambda z: .135 - z * .15
    for a, b, m in ((.035, .25, O), (.25, .37, W), (.37, .48, O), (.48, .58, W), (.58, .72, O)): mk.lathe([(r(a), a), (r(b), b)], 0, 0, m, 14 if mk.lod == 0 else 10)


@kit
def chock(mk, M):
    """pair of wheel chocks with the rope, either side of the wheel at the origin (radius .4, along Y)"""
    for s in (-1, 1): mk.prism([(s * .42, 0), (s * .66, 0), (s * .58, .16), (s * .52, .17)], -.32, .32, M['gse']['yellow'], 'yz')
    mk.tube([(.36, -.55, .03), (.42, 0, .02), (.36, .55, .03)], .012, M['net'], 5)


@kit
def extinguisher(mk, M):
    R = M['gse']['red']; mk.lathe([(.05, 0), (.17, .06), (.17, .85), (.10, 1.0), (.04, 1.05)], 0, .05, R, 14, z=.18); mk.box(-.27, .27, -.28, -.22, .18, .24, M['plastic_dark']); mk.tube([(-.2, -.25, .2), (-.2, -.38, 1.1), (.2, -.38, 1.1), (.2, -.25, .2)], .018, M['plastic_dark'], 5)
    for s in (-1, 1): wheel(mk, M, s * .27, -.12, .17, .07, s)
    mk.tube([(0, .05, 1.2), (.18, .1, 1.05), (.22, .1, .5)], .018, M['rubber'], 5)


@kit
def pit(mk, M):
    """fuel hydrant or power pit: lid flush with the slabs"""
    mk.lathe([(.36, 0), (.36, .012), (.30, .016)], 0, 0, M['iron_grate'], 18, smooth=False); mk.lathe([(.44, 0), (.44, .008), (.36, .010)], 0, 0, M['gse']['red'], 18, smooth=False)


@kit
def jet_barrier(mk, M, w=6.0):
    """blast fence: curved slats on frames, 3 m high, turning the air up; the aircraft side is +Y"""
    S = M['steel']; n = max(2, round(w / 2)); P = [(1.0, .25), (.62, .75), (.32, 1.35), (.12, 2.0), (.0, 2.75)]
    for i in range(n + 1): x = -w / 2 + w * i / n; mk.tube([(x, y - .06, z) for y, z in P], .045, S, 5); mk.tube([(x, -1.3, .02), (x, .28, 1.4)], .045, S, 5); mk.box(x - .15, x + .15, -1.5, 1.2, 0, .06, M['cast'])
    for a, b in zip(P, P[1:]): mk.prism([(a[0], a[1]), (b[0], b[1] - .10), (b[0] - .03, b[1] - .10), (a[0] - .03, a[1])], -w / 2, w / 2, S, 'yz')


@kit
def luggage_carts(mk, M, n=9):
    """row of baggage trolleys pushed into each other, along X"""
    S, A = M['steel'], M['gse']['blue']; n = n if mk.lod < 2 else 3
    for i in range(n):
        x = -1.6 + 3.2 * i / (n - 1) if n > 1 else 0
        for s in (-1, 1): mk.tube([(x + .35, s * .28, .16), (x - .40, s * .28, .22), (x - .46, s * .26, 1.0)], .016, S, 5); mk.lathe([(.05, 0), (.05, .04)], x + .3, s * .28, M['rubber'], 8, z=.06, axis='z')
        mk.tube([(x - .46, -.27, 1.0), (x - .46, .27, 1.0)], .025, A, 6); mk.box(x - .40, x + .34, -.24, .24, .20, .22, S)
        if mk.lod == 0: mk.box(x - .45, x - .43, -.2, .2, .62, .86, M['aero_teal'])


# ------------------------------------------------------------ signs, lights, masts
@kit
def high_mast(mk, M, h=25.0, heads=6, two=0):
    """apron floodlights: the lamps look to +Y, and to -Y as well if two"""
    S = M['steel']; mk.lathe([(.42, 0), (.42, .06), (.30, .08), (.26, 1.5), (.13, h)], 0, 0, S, 14); mk.box(-.7, .7, -.7, .7, -.3, .06, M['cast'], .02)
    k = heads // 2; w = k * .62; mk.box(-w, w, -.08, .08, h - .35, h - .22, S); mk.box(-w, w, -.08, .08, h + .55, h + .68, S)
    for r, z in ((k, h - .1), (heads - k, h + .8)):
        for i in range(r):
            x = (i - (r - 1) / 2) * (2 * w / r)
            for s in ((1, -1) if two else (1,)):
                mk.prism([(s * .10, z - .42), (s * .46, z - .08), (s * .34, z + .06), (s * .02, z - .28)], x - .27, x + .27, M['alu_dark'], 'yz')      # the lens looks down and outwards
                p = [(x + .25, s * .125, z - .41), (x - .25, s * .125, z - .41), (x - .25, s * .45, z - .103), (x + .25, s * .45, z - .103)]; mk.card(*(p if s > 0 else p[::-1]), M['flood_lens'])
    mk.lathe([(.10, h + 1.0), (.10, h + 1.22)], .3, 0, M['obstruction'], 8); mk.tube([(.3, 0, h + .6), (.3, 0, h + 1.0)], .03, S, 5)
    if mk.lod < 2: rails(mk, S, [[(-w, -.55, h - .3), (w, -.55, h - .3)]], .9, .02, False); mk.box(-w, w, -.58, -.08, h - .36, h - .32, M['iron_grate']); mk.tube([(0, 0, h + .7), (0, 0, h + 1.9)], .015, S, 4); mk.box(.24, .52, -.18, .18, .5, 1.5, M['ac'], .01)


def letters(mk, m, s, size, t, yaw, maxw=None):
    q = Mesh(min(mk.lod, 1)); q.text(s, size, m, 0, 0, 0, .006, maxw); mk.merge(q, t, yaw)


@kit
def stand_board(mk, M, s='12', h=6.5):
    """lit number of a stand on a post, readable from +Y (the taxiing aircraft)"""
    S = M['steel']; mk.lathe([(.11, 0), (.09, h)], 0, 0, S, 10); mk.box(-.25, .25, -.25, .25, 0, .05, S); mk.box(-.95, .95, -.10, .12, h - .2, h + 1.5, M['alu_dark'], .03); mk.box(-.88, .88, .12, .135, h - .13, h + 1.43, M['way_yellow'])
    if mk.lod < 2: letters(mk, M['plastic_dark'], s, 1.15, (0, .137, h + .65), 0, 1.6)


@kit
def vdgs(mk, M):
    """docking guidance display at the end of a stand's line, on the wall at the origin"""
    mk.box(-.55, .55, 0, .28, -.9, .9, M['plastic_dark'], .04); mk.box(-.45, .45, .28, .29, .1, .75, M['car_glass']); mk.box(-.06, .06, .29, .30, -.7, 0, M['beacon']); mk.box(-.4, -.12, .29, .30, -.35, -.27, M['beacon']); mk.box(.12, .4, .29, .30, -.35, -.27, M['nav_green'])


@kit
def taxi_sign(mk, M, rows=(('L', 'A'), ('D', 'B>'))):
    """lit board beside a taxiway, readable from +Y. rows of (kind, text): L where one is (yellow on black), D direction (black on yellow),
    M mandatory (white on red), R distance (white on black)"""
    W = [max(.9, .52 * len(t.replace('<', '').replace('>', '')) + (.62 if '<' in t or '>' in t else 0) + .36) for _, t in rows]; w = sum(W); x = w / 2; D = M['plastic_dark']
    mk.box(-w / 2 - .04, w / 2 + .04, -.13, .13, .28, 1.36, D, .02)
    for i in range(max(2, round(w / 1.2)) if mk.lod < 2 else 0): p = -w / 2 + .3 + (w - .6) * i / (max(2, round(w / 1.2)) - 1); mk.tube([(p, 0, 0), (p, 0, .3)], .04, M['gse']['yellow'], 6); mk.box(p - .12, p + .12, -.12, .12, 0, .03, D)
    for (k, t), b in zip(rows, W):
        face, ink = {'L': ('way_black', 'way_yellow'), 'D': ('way_yellow', 'plastic_dark'), 'M': ('way_red', 'way_white'), 'R': ('way_black', 'way_white')}[k]; m = x - b / 2
        mk.box(m - b / 2 + .012, m + b / 2 - .012, .13, .142, .33, 1.31, M[face])
        if mk.lod < 2:
            s = t.replace('<', '').replace('>', ''); o = .31 if '<' in t else -.31 if '>' in t else 0; letters(mk, M[ink], s, .72, (m - o, .144, .82), 0, b - .3)
            if o: a = m + (b / 2 - .42) * (1 if o > 0 else -1); q = 1 if o > 0 else -1; mk.prism([(a + q * .24, .82), (a + .0, .60), (a + .0, .74), (a - q * .22, .74), (a - q * .22, .90), (a + .0, .90), (a + .0, 1.04)], .142, .148, M[ink])
        x -= b


@kit
def edge_light(mk, M, c='blue'):
    mk.lathe([(.09, 0), (.09, .02), (.035, .03), (.035, .26), (.06, .28), (.06, .30)], 0, 0, M['gse']['yellow'], 10); mk.lathe([(.055, .30), (.055, .36), (.035, .40)], 0, 0, M['nav_' + c], 10)


@kit
def windsock(mk, M):
    S = M['frame'][0]; mk.lathe([(.09, 0), (.05, 6.0)], 0, 0, S, 10); mk.box(-.3, .3, -.3, .3, -.1, .06, M['cast']); n = 5
    for i in range(n):
        a, b = i / n, (i + 1) / n; R = lambda t: .42 - .24 * t; y = lambda t: .1 + 3.0 * t; z = lambda t: 5.75 - .75 * t * t; ring = lambda t: [(R(t) * math.cos(k * math.tau / 14), y(t), z(t) + R(t) * math.sin(k * math.tau / 14)) for k in range(14)]
        p, q = ring(a), ring(b); m = M['gse']['orange'] if i % 2 == 0 else M['cloth'][0]; vs = p + q; f = [(k, (k + 1) % 14, 14 + (k + 1) % 14, 14 + k) for k in range(14)]; mk.add(vs, f + [g[::-1] for g in f], m, closed=False, smooth=True)
    mk.tube([(.42 * math.cos(k * math.tau / 14), .1, 5.75 + .42 * math.sin(k * math.tau / 14)) for k in range(14)], .02, S, 5, closed=True)


@kit
def radar(mk, M, h=18.0):
    """surveillance radar: lattice tower, platform, turning reflector"""
    S = M['steel']; a = 2.2
    for i in range(4):
        q = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; p, r = q[i], q[(i + 1) % 4]; mk.tube([(p[0] * a, p[1] * a, 0), (p[0] * a * .7, p[1] * a * .7, h)], .11, S, 6); n = 5
        for k in range(n):
            f, g = 1 - .3 * k / n, 1 - .3 * (k + 1) / n; z, y = h * k / n, h * (k + 1) / n; mk.tube([(p[0] * a * g, p[1] * a * g, y), (r[0] * a * g, r[1] * a * g, y)], .05, S, 5)
            if mk.lod < 2: mk.tube([(p[0] * a * f, p[1] * a * f, z), (r[0] * a * g, r[1] * a * g, y)], .04, S, 5); mk.tube([(r[0] * a * f, r[1] * a * f, z), (p[0] * a * g, p[1] * a * g, y)], .04, S, 5)
    mk.box(-2.4, 2.4, -2.4, 2.4, h, h + .15, S); rails(mk, S, [[(-2.35, -2.35, h + .15), (2.35, -2.35, h + .15), (2.35, 2.35, h + .15), (-2.35, 2.35, h + .15), (-2.35, -2.35, h + .15)]]); mk.lathe([(.7, 0), (.7, 1.0), (.35, 1.2), (.35, 1.9)], 0, 0, M['frame'][0], 14, z=h + .15)
    n = 12; R = M['frame'][0]
    for i in range(5): z = h + 2.1 + i * .55; mk.tube([(-3.2 + 6.4 * k / n, .5 * ((k / n - .5) * 2) ** 2 + .12 * abs(i - 2) ** 1.5, z) for k in range(n + 1)], .05, R, 5)
    for k in range(0, n + 1, 1 if mk.lod == 0 else 3): mk.tube([(-3.2 + 6.4 * k / n, .5 * ((k / n - .5) * 2) ** 2 + .12 * abs(i - 2) ** 1.5, h + 2.1 + i * .55) for i in range(5)], .025, R, 4)
    mk.tube([(0, 0, h + 2.0), (0, 1.6, h + 2.3)], .06, S, 6); mk.box(-.25, .25, 1.5, 1.7, h + 2.2, h + 3.2, M['frame'][0])


@kit
def carport(mk, M, n=8, solar=1, cars=(), p=2.5, d=5.2):
    """row of n parking places (along X) under a roof with solar cells; the cars come in from +Y. cars: [[place, model, colour]]"""
    S = M['frame'][3]; w = n * p; h0, h1 = 2.5, 3.0
    for i in range(0, n + 1, 2) if mk.lod < 2 else range(0, n + 1, max(2, n // 3 * 2 or 2)):
        x = min(max(-w / 2 + i * p, -w / 2 + .15), w / 2 - .15); mk.box(x - .08, x + .08, .22, .42, 0, h0 - .05, S); mk.prism([(0, h0 - .20), (d, h1 - .16), (d, h1 - .06), (0, h0 - .02)], x - .06, x + .06, S, 'yz')
        if mk.lod == 0: mk.tube([(x, .4, 1.5), (x, 2.2, h0 + .02)], .045, S, 5)
    m = M['solar'] if solar else M['roof_ribbed']; Z = lambda y, o=0: h0 + (h1 - h0) * y / d + o
    mk.prism([(0, Z(0)), (d, Z(d)), (d, Z(d, .05)), (0, Z(0, .05))], -w / 2, w / 2, S, 'yz')
    k = max(1, round(w / 1.05)) if mk.lod < 2 else 1; r = 3 if mk.lod < 2 else 1
    for i in range(k):
        for j in range(r):
            a, b = -w / 2 + w * i / k + .012, -w / 2 + w * (i + 1) / k - .012; y, t = d * j / r + .012, d * (j + 1) / r - .012; q = 6 if mk.lod else 1; mk.card((a, y, Z(y, .056)), (b, y, Z(y, .056)), (b, t, Z(t, .056)), (a, t, Z(t, .056)), m, (0, 0, (b - a), (t - y)))
    from vehicle_kits import car
    for i, st, c in cars:
        q = Mesh(mk.lod); car(q, M, st, c); mk.merge(q, (-w / 2 + (i + .5) * p, d / 2 + .15, 0), 0 if (i * 7 + c) % 3 else math.pi)


# ------------------------------------------------------------ passenger bridge
def tunnel(mk, M, y0, y1, w, z, h, livery, posts=2.4, back=False):
    """a stretch of tunnel along Y from y0 to y1, floor at 0: a floor beam, ribbed skirts, a long band of real glass, a roof"""
    P, S, D = M['panel']['white'], M['panel']['silver'], M['panel']['dark']; k = w / 2; t = .06
    mk.box(-k, k, y0, y1, z - .32, z - .02, S, .02); mk.box(-k - .05, k + .05, y0, y1, z + h, z + h + .14, P, .03)
    if mk.lod > 1:
        mk.box(-k, k, y0, y1, z, z + h, S)
        for s in (-1, 1): mk.box(s * k, s * (k + .01), y0 + .15, y1 - .15, z + .95, z + 2.05, M['shop_glass'])
        return
    mk.box(-k + .02, k - .02, y0, y1, z - .02, z, M['rubber'])
    for s in (-1, 1):
        a, b = (s * (k - t), s * k)
        mk.box(a, b, y0, y1, z, z + .90, P); mk.box(a, b, y0, y1, z + 2.10, z + h, P); mk.box(s * k, s * (k + .012), y0 + .03, y1 - .03, z + .30, z + .62, livery)
        n = max(1, round((y1 - y0) / posts)); X = s * (k - t / 2)
        for i in range(n): u, v = y0 + (y1 - y0) * i / n + .05, y0 + (y1 - y0) * (i + 1) / n - .05; p = [(X, v, z + .90), (X, u, z + .90), (X, u, z + 2.10), (X, v, z + 2.10)]; mk.card(*(p if s < 0 else p[::-1]), M['pane_clear'])
        for i in range(n + 1): u = y0 + (y1 - y0) * i / n; mk.box(a, s * (k + .02), max(y0, u - .05), min(y1, u + .05), z - .02, z + h, S)
        if mk.lod == 0: mk.tube([(s * (k - .14), y0 + .1, z + .95), (s * (k - .14), y1 - .1, z + .95)], .02, M['alu_light'], 6)
    for i in range(max(1, round((y1 - y0) / 2.4))): u = y0 + 1.2 + i * 2.4; mk.box(-.12, .12, u - .55, min(y1 - .05, u + .55), z + h - .05, z + h - .01, M['ceiling_light'])


@kit
def jetbridge(mk, M, L=18.0, z0=4.2, z1=3.4, cab=70.0, walk=(), s='12', c=0):
    """Passenger bridge. Origin on the ground under the turning column by the building; the telescopic tunnel runs towards +Y to the axis of the
    cab at distance L; floor z0 at the column, z1 at the cab, whose mouth is turned by `cab` degrees (positive to the left, seen along +Y).
    walk: [length, direction in degrees] of the fixed part from the column to the building, whose end is at height z0."""
    P, S, D, G = M['panel']['white'], M['panel']['silver'], M['panel']['dark'], M['steel']; A = M['aero_' + ('teal', 'navy', 'orange', 'wine')[c % 4]]
    slope = (z1 - z0) / L; h = 2.45
    # ---- column and turning room
    mk.lathe([(1.0, 0), (1.0, .10), (.52, .12), (.52, z0 - .75), (1.0, z0 - .45)], 0, 0, S, 20); seg = 20 if mk.lod < 2 else 12; R = 1.85
    mk.lathe([(R + .08, z0 - .45), (R + .08, z0 - .02)], 0, 0, S, 28, smooth=False); mk.lathe([(R + .12, z0 + h + .02), (R + .12, z0 + h + .28), (R - .5, z0 + h + .42)], 0, 0, P, 28, smooth=False)
    wa = math.radians(walk[1]) if walk else math.pi; gap = lambda a: min(abs((a - b + math.pi) % math.tau - math.pi) for b in ((0.0, wa) if walk else (0.0,)))     # angles measured from +Y to the left
    for i in range(seg * 2 if mk.lod == 0 else seg):
        n = seg * 2 if mk.lod == 0 else seg; a = (i + .5) * math.tau / n
        if gap(a) < .80: continue
        p = lambda q, r: (-r * math.sin(q), r * math.cos(q)); d = math.pi / n * .92; q = [p(a - d, R), p(a + d, R), p(a + d, R - .05), p(a - d, R - .05)]; mk.prism(q, z0 - .02, z0 + h + .02, S if i % 2 else P, 'xy')
    # ---- fixed walkway
    if walk:
        q = Mesh(mk.lod); l = walk[0]; tunnel(q, M, R - .55, l, 2.9, z0, h, A)
        if l > 9: [q.box(x - .16, x + .16, l * .6 - .16, l * .6 + .16, 0, z0 - .3, S) for x in (-1.0, 1.0)]
        mk.merge(q, (0, 0, 0), wa)
    # ---- telescopic tunnel, each part wider than the one before
    q = Mesh(mk.lod); parts = 3 if L > 17 else 2; a, b = R - .5, L - 1.6; l = (b - a); W = (2.35, 2.65, 2.95)[3 - parts:]
    for i in range(parts):
        u = a + l * i / parts - (.6 if i else 0); v = a + l * (i + 1) / parts; tunnel(q, M, u, v, W[i], -.05 * i, h + .10 * i, A)
        if i: q.box(-W[i] / 2 - .06, W[i] / 2 + .06, u - .12, u + .05, -.30, h + .14 + .10 * i, P if mk.lod > 1 else S); q.box(-W[i] / 2 - .02, W[i] / 2 + .02, u - .02, u + .3, h + .24 + .1 * i, h + .30 + .1 * i, D)
    if mk.lod < 2:                                                       # cable tray and energy chain under the tunnel
        q.box(-.55, -.25, a + .5, b - .4, -.52, -.34, D); q.box(-.2, .2, b - 3.6, b - 2.4, h + .30, h + .85, M['ac'], .03)
    q.v = [(x, y, z + z0 + slope * y) for x, y, z in q.v]; mk.merge(q)
    # ---- lift columns and wheels
    y = a + l * .80; zb = z0 + slope * y - .45; O = 1.85
    for x in (-O, O): mk.box(x - .19, x + .19, y - .19, y + .19, .62, zb + 1.9, S, .02); mk.box(x - .13, x + .13, y - .13, y + .13, zb + 1.9, zb + 2.7, G)
    mk.box(-O - .2, O + .2, y - .24, y + .24, zb - .25, zb, S, .02); mk.box(-O, O, y - .16, y + .16, .5, .82, S, .02); mk.box(-O - .25, O + .25, y - .55, y - .30, .55, .72, M['gse']['yellow']); hazard(mk, M, -O - .25, O + .25, y + .20, .55, .80)
    if mk.lod < 3:
        for x in (-1.15, 1.15):
            for e in (-1, 1): wheel(mk, M, x + e * .34, y, .48, .36, e)
            mk.box(x - .10, x + .10, y - .2, y + .2, .4, .75, D)
    # ---- cab: a drum that turns, with a mouth and a folding canopy
    zc = z1 - .10; r = 1.75; q = Mesh(mk.lod); q.lathe([(r + .05, -.40), (r + .05, 0)], 0, 0, S, 24, smooth=False); q.lathe([(r + .1, h + .22), (r + .1, h + .42), (r - .4, h + .55)], 0, 0, P, 24, smooth=False)
    n = 28 if mk.lod == 0 else 14; back = math.pi - math.radians(cab)                                       # the tunnel comes from there, in the frame of the cab
    for i in range(n):
        t = (i + .5) * math.tau / n; g = min(abs((t - k + math.pi) % math.tau - math.pi) for k in (0.0, back))
        if g < .82: continue
        d = math.pi / n * 1.0; p = lambda w, o: (-o * math.sin(w), o * math.cos(w)); q.prism([p(t - d, r), p(t + d, r), p(t + d, r - .06), p(t - d, r - .06)], 0, h + .22, P, 'xy')
    q.box(-1.55, 1.55, .9, 2.45, -.30, 0, S, .02); q.box(-1.45, 1.45, 2.40, 2.62, -.22, .02, M['rubber'], .04); q.box(-1.55, 1.55, .9, 2.2, h + .25, h + .40, P, .02)
    for e in (-1, 1): q.box(e * 1.47, e * 1.55, .9, 2.2, 0, h + .25, P); q.box(e * 1.55, e * 1.56, 1.2, 1.95, 1.0, 1.9, M['car_glass'])
    f = 5 if mk.lod < 2 else 1                                          # bellows
    for i in range(f):
        o = 2.2 + .42 * i / f; m = .42 / f; e = .06 * (i % 2)
        for x in (-1, 1): q.box(x * (1.30 + e), x * (1.62 + e), o, o + m, .0, h + .42 + e, M['tarp'][4] if i % 2 else D)
        q.box(-1.62 - e, 1.62 + e, o, o + m, h + .12, h + .46 + e, M['tarp'][4] if i % 2 else D)
    q.box(-.5, .5, 1.3, 1.6, h + .20, h + .245, M['ceiling_light']); q.box(-1.4, -.9, .95, 1.25, 0, 1.05, D, .02)
    mk.merge(q, (0, L, zc), math.radians(cab))
    # ---- service stairs at the right, number boards
    zt = z0 + slope * (L - 3.0) - .05; x = 1.55 + .15; g = 1.0; q = Mesh(mk.lod); q.box(-.55, .55, -.55, .65, zt - .08, zt, G)
    run = (zt) * 1.05; steps(q, G, -.42, .42, (-.55 - run, 0), (-.55, zt)); rails(q, G, [[(.45, -.55 - run, .1), (.45, -.55, zt), (.45, .62, zt), (-.3, .62, zt)], [(-.45, -.55 - run, .1), (-.45, -.6, zt)]])
    if zt - zb > -9: mk.merge(q, (x + .55, L - 3.0, 0), 0.0)
    zn = z0 + slope * (L - 5) + h + .35
    for e, yaw in ((1, -math.pi / 2), (-1, math.pi / 2)):
        t = Mesh(mk.lod); t.box(-.8, .8, -.06, .06, 0, 1.2, M['way_yellow'], .02)
        if mk.lod < 2: t.text(s, .95, M['plastic_dark'], 0, .062, .6, .006, 1.4)
        mk.merge(t, (e * 1.25, L - 5.2, zn), yaw)
