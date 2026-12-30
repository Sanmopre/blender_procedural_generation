"""Cars, trucks, boats and yard machines. Origin on the ground (boats: waterline), length along Y, front towards +Y."""
import math
from pathlib import Path
import numpy as np

KITS = {}
DIR = Path(__file__).resolve().parent.parent / 'assets' / 'vehicles'


def kit(f):
    KITS[f.__name__] = f
    return f


def loft(mk, secs, mat, smooth=True, caps=True):
    """skin through closed cross-sections with the same number of points; mat: one material or f(section, side)"""
    k = len(secs[0]); vs = [p for s in secs for p in s]
    by = {}
    for i in range(len(secs) - 1):
        for a in range(k):
            m = mat(i, a) if callable(mat) else mat
            by.setdefault(m.name, (m, []))[1].append((i * k + a, i * k + (a + 1) % k, (i + 1) * k + (a + 1) % k, (i + 1) * k + a))
    if caps:
        m = mat(0, 0) if callable(mat) else mat
        by.setdefault(m.name, (m, []))[1].extend([tuple(reversed(range(k))), tuple((len(secs) - 1) * k + a for a in range(k))])
    c = [sum(p[i] for p in vs) / len(vs) for i in range(3)]
    allf = [f for _, fs in by.values() for f in fs]                     # outside out for the whole skin at once
    vol = 0.0
    for f in allf:
        a = [vs[f[0]][i] - c[i] for i in range(3)]
        for j in range(1, len(f) - 1):
            b, d = [vs[f[j]][i] - c[i] for i in range(3)], [vs[f[j + 1]][i] - c[i] for i in range(3)]
            vol += a[0] * (b[1] * d[2] - b[2] * d[1]) + a[1] * (b[2] * d[0] - b[0] * d[2]) + a[2] * (b[0] * d[1] - b[1] * d[0])
    for m, fs in by.values():
        mk.add(vs, [tuple(reversed(f)) for f in fs] if vol < 0 else fs, m, smooth=smooth, closed=False)


def curve(pts):
    """smooth, without overshoot (monotone cubic)"""
    n = len(pts); X, Y = [p[0] for p in pts], [p[1] for p in pts]; d = [(Y[i + 1] - Y[i]) / (X[i + 1] - X[i]) for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]

    def f(x):
        x = min(max(x, X[0]), X[-1]); i = min(max(sum(q <= x for q in X) - 1, 0), n - 2); h = X[i + 1] - X[i]; t = (x - X[i]) / h
        return Y[i] * (1 + 2 * t) * (1 - t) ** 2 + h * m[i] * t * (1 - t) ** 2 + Y[i + 1] * t * t * (3 - 2 * t) + h * m[i + 1] * t * t * (t - 1)
    return f


def wheel(mk, M, x, y, r=.33, w=.22, s=1):
    """s: side the rim looks at"""
    sg = 22 if mk.lod == 0 else 12
    ring = lambda q, o: [(x + s * o, y + q * math.cos(k * math.tau / sg), r + q * math.sin(k * math.tau / sg)) for k in range(sg)]
    loft(mk, [ring(r * .93, -w / 2), ring(r, -w * .3), ring(r, w * .3), ring(r * .93, w / 2), ring(r * .70, w / 2 + .004)], M['rubber'], caps=False)
    d = ring(r * .72, w / 2 - .055); mk.add(d, [tuple(range(sg)), tuple(reversed(range(sg)))], M['plastic_dark'], closed=False)
    loft(mk, [ring(r * .70, w / 2 - .02), ring(r * .66, w / 2 - .03), ring(r * .62, w / 2 - .05)], M['steel'], caps=False)
    if mk.lod < 2:
        for k in range(5):
            a = k * math.tau / 5; c, q = math.cos(a), math.sin(a); t = .045
            P = [(y + c * .05 - q * t, r + q * .05 + c * t), (y + c * r * .64 - q * t * .7, r + q * r * .64 + c * t * .7), (y + c * r * .64 + q * t * .7, r + q * r * .64 - c * t * .7), (y + c * .05 + q * t, r + q * .05 - c * t)]
            mk.prism(P, x + s * (w / 2 - .035), x + s * (w / 2 - .005), M['chrome'], 'yz')


# the cars that a kind of car stands for, and the ones that are never painted in one of the brighter colours
CAR = {'hatch': ['golf', 'countryman', 'hatch', 'compact'], 'sedan': ['corolla', 'sedan99', 'model3', 'sedan94'], 'suv': ['duster', 'tucson', 'x4'], 'estate': ['v60'], 'van': ['ducato', 'titan']}
PARTS = ['paint', 'glass', 'dark', 'chrome', 'steel', 'rubber', 'white', 'red', 'amber', 'inside', 'light', 'seat']      # scripts/make_vehicles.py
_file = {}


def vehicle(mk, M, name, paint, plate=0, at=(0, 0, 0), swap=None, scale=(1, 1, 1)):
    """one of the models of assets/vehicles. plate: which number plate; swap: other materials for some of its parts"""
    if name not in _file:
        with np.load(DIR / f'{name}.npz') as z: _file[name] = {k: z[k] for k in z.files}
    Z = _file[name]; l = min(mk.lod, 2); P = Z[f'p_{l}'] / 32767.0 * Z[f'b_{l}'] * scale + at; N = Z[f'n_{l}'] / 127.0; F = Z[f'f_{l}'].astype(int); C = Z[f'c_{l}']
    mats = {'paint': paint, 'glass': M['car_window'] if l == 0 else M['car_glass'], 'dark': M['plastic_dark'], 'chrome': M['chrome'], 'steel': M['wheel_rim'], 'rubber': M['rubber'], 'white': M['lamp_white'], 'red': M['lamp_red'],
            'amber': M['lamp_amber'], 'inside': M['plastic_dark'], 'light': M['wear']['grey'], 'seat': M['wear']['anthracite'], **(swap or {})}
    b = len(mk.v); mk.v += [tuple(p) for p in P.tolist()]; n = [tuple(q) for q in N.tolist()]
    for k, p in enumerate(PARTS):
        for f in F[C[k]:C[k + 1]].tolist():
            mk.f.append(tuple(b + i for i in f)); mk.m.append(mats[p]); mk.s.append(True); mk.uv.append(None); mk.n.append([n[i] for i in f])
    for m, s, u in Z['plates'].astype(float) if l < 2 else ():
        m, s, u = m * scale + at, s * scale, u * scale; t = np.cross(s, u); m = m + t / np.linalg.norm(t) * .003; v = 1 - plate % 8 / 8
        mk.card(*(tuple(m + s * i + u * j) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))), M['number_plate'], uv=(0, v - .125, 1, v))


@kit
def car(mk, M, st='hatch', c=0):
    """a parked car, c: 0-9 its colour (and which one of its kind)"""
    kinds = CAR[st]; vehicle(mk, M, kinds[c % len(kinds)], M['paint_car'][c], plate=c * 3 + len(st))


@kit
def truck(mk, M, c=0, L=13.0):
    """tractor and box trailer, front towards +Y"""
    P, D, S = M['paint_car'][[0, 4, 3, 6, 5][c]], M['plastic_dark'], M['steel']; w = 1.25; f = L / 2; T = M['tarp'][c]
    vehicle(mk, M, 'shacman', P, c, at=(0, f - 2.88, 0)); y1 = f - 2.75; y0 = -f + .06; z0, z1 = 1.22, 3.92           # (the back of the cab is 2.4 m behind its front)
    mk.box(-w, w, y0, y1, z0, z1, T, .03); mk.box(-.52, -.40, y0 + .2, y1 - .3, .98, z0, D); mk.box(.40, .52, y0 + .2, y1 - .3, .98, z0, D)
    for z in (z0 - .04, z1 - .06):                                       # frame of the box, top and bottom
        for s in (-1, 1): mk.box(s * (w - .02), s * (w + .012), y0, y1, z, z + .10, S)
    n = 9 if mk.lod == 0 else 0
    for i in range(n + 1 if n else 0):                                   # posts under the cover
        y = y0 + (y1 - y0) * i / n
        for s in (-1, 1): mk.box(s * w, s * (w + .010), max(y - .03, y0), min(y + .03, y1), z0 + .06, z1 - .06, T, .004)
    mk.box(-w, w, y0 - .05, y0, z0 - .04, z1 + .02, S, .01)
    if mk.lod < 2:
        for s in (-1, 1):
            mk.box(s * .02, s * (w - .06), y0 - .07, y0 - .05, z0 + .04, z1 - .06, T, .008)                       # doors with their locking bars
            for x in (.32, .82):
                mk.tube([(s * x, y0 - .095, z0 - .02), (s * x, y0 - .095, z1 - .02)], .017, S, 6)
                if mk.lod == 0: [mk.box(s * x - .035, s * x + .035, y0 - .12, y0 - .07, z, z + .05, S, .006) for z in (z0 + .12, z0 + 1.0, z1 - .3)]; mk.tube([(s * x, y0 - .115, z0 + .75), (s * (x + .28), y0 - .115, z0 + .72)], .012, S, 5)
            mk.tube([(s * .95, y1 - 2.1, .98), (s * .95, y1 - 2.1, .22)], .055, S, 8); mk.box(s * .95 - .12, s * .95 + .12, y1 - 2.24, y1 - 1.96, .16, .22, S)      # legs
            for z in (.55, .85): mk.box(s * (w - .06), s * (w - .02), y0 + 4.5, y1 - 2.7, z, z + .12, M['alu_light'] if 'alu_light' in M else S, .01)              # guard along the side
            for y in (y0 + 4.6, y1 - 2.8): mk.box(s * (w - .10), s * (w - .06), y - .03, y + .03, .5, z0, D)
            mk.box(s * .74, s * 1.16, y0 - .10, y0 - .03, .78, .92, M['lamp_red'], .01); mk.box(s * .62, s * .73, y0 - .10, y0 - .03, .78, .92, M['lamp_amber'], .01)
        mk.box(-1.2, 1.2, y0 - .06, y0 + .02, .50, .62, D, .01); mk.card((.26, y0 - .101, .79), (-.26, y0 - .101, .79), (-.26, y0 - .101, .90), (.26, y0 - .101, .90), M['number_plate'], uv=(0, .5, 1, .625))
        mk.box(-1.18, 1.18, y0 - .02, y0 + .06, .76, .94, D)
    for y in (y0 + 1.3, y0 + 2.55, y0 + 3.8):
        if mk.lod < 2: mk.tube([(-.9, y, .50), (.9, y, .50)], .07, D, 6)
        for q in (-1, 1): wheel(mk, M, q * (w - .19), y, .50, .36, q)
        if mk.lod == 0:
            for q in (-1, 1): mk.tube([(q * (w - .19), y + .58 * math.cos(a), .50 + .58 * math.sin(a)) for a in (.35, .8, 1.3, 1.85, 2.35, 2.8)], .012, D, 4)


@kit
def forklift(mk, M):
    Y, D = M['machine_yellow'], M['plastic_dark']
    mk.box(-.52, .52, -1.05, .55, .28, .95, Y, .06); mk.box(-.50, .50, -1.15, -.75, .30, 1.10, Y, .08); mk.box(-.26, .26, -.55, -.05, .95, 1.1, D, .03); mk.box(-.26, .26, -.62, -.50, 1.05, 1.55, D, .03)
    for x in (-.46, .46): mk.tube([(x, -.85, 1.0), (x, -.65, 2.12), (x, .30, 2.12), (x, .50, .95)], .028, D, 6)
    for i in range(5): mk.box(-.46, .46, -.6 + i * .2, -.55 + i * .2, 2.10, 2.14, D)
    for x in (-.32, .32): mk.box(x - .05, x + .05, .62, .74, .08, 2.25, D); mk.box(x - .06, x + .06, .78, 1.85, .10, .15, M['steel']); mk.box(x - .06, x + .06, .74, .80, .10, .75, M['steel'])
    mk.box(-.45, .45, .72, .76, .35, .43, D); mk.box(-.45, .45, .72, .76, .68, .76, D); mk.tube([(0, .25, .95), (0, .12, 1.3)], .02, D, 5)
    for q in (-1, 1): wheel(mk, M, q * .45, .32, .30, .2, q); wheel(mk, M, q * .43, -.80, .24, .18, q)


@kit
def boat(mk, M, c=0, sand=0, z=0):
    """wooden fishing boat, 4.6 m; sand: drawn up on the beach"""
    col = [M['cloth'][1], M['door_col'][5], M['cloth'][3], M['door_col'][0]][c % 4]; W = M['frame'][0]; up = z + (.02 if sand else -.22)
    S = []
    for y, b, k, h in ((-2.2, .62, .02, .72), (-1.4, .84, 0, .68), (0, .92, 0, .66), (1.2, .74, .02, .74), (1.95, .38, .10, .90), (2.35, .03, .30, 1.05)):
        S.append((y, b, k, h))
    out = [[(-b, y, up + h), (-b * .94, y, up + h * .5), (-b * .55, y, up + k + .06), (0, y, up + k), (b * .55, y, up + k + .06), (b * .94, y, up + h * .5), (b, y, up + h), (b * .90, y, up + h), (b * .5, y, up + k + .16), (-b * .5, y, up + k + .16), (-b * .90, y, up + h)] for y, b, k, h in S]
    loft(mk, out, lambda i, a: col if a in (0, 5) else W if a in (1, 2, 3, 4) else M['deck'])
    for y, b, h in ((-1.3, .76, .5), (.1, .84, .48), (1.2, .64, .56)): mk.box(-b, b, y - .13, y + .13, up + h - .04, up + h, M['deck'], .01)
    for s in (-1, 1): mk.tube([(s * b, y, up + h + .01) for y, b, k, h in S], .035, M['deck'], 5); mk.tube([(s * .35, -1.6, up + .56), (s * .45, 1.5, up + .66)], .022, M['deck'], 5)
