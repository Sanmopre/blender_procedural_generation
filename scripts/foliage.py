"""Leaf pictures of the trees (called by scripts/make_textures.py): textures/generated/leaf_<species>.png and leaf_<species>_nor.jpg,
2 x 2 sprays each, the cut end of the twig at the bottom centre of its cell.

A spray is laid out leaf by leaf at its real size: every leaf is turned out of the plane of the picture, throws a soft shade on the
ones under it and leaves its slope in the normal map. The leaves are scans of Poly Haven models (CC0) where one has the right
form; the others (plane, lime, birch, oak...) are drawn with their outline, teeth and veins on the colours of a scan.
"""

import math, os, random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

L = 420  # length of a leaf master in pixels
CELL = 1024


# ------------------------------------------------------------------ single leaves: (rgb 0..1, alpha, slope x, slope y), stalk down
def _noise(rng, shape, s):
    n = ndimage.gaussian_filter(rng.random(shape).astype(np.float32), s, mode='wrap')
    n -= n.mean()
    return n / (n.std() + 1e-6)


def _finish(rng, a, veins, colour, vein=(1.28, 1.22, 1.15), gloss=0.0):
    """colours and slopes of a drawn leaf. veins 0..1"""
    _H, W = a.shape
    base = (
        np.array(colour, np.float32) * (1 + 0.07 * _noise(rng, a.shape, 28) + 0.04 * _noise(rng, a.shape, 5))[..., None]
    )
    edge = np.clip(ndimage.distance_transform_edt(a > 0.5) / 9, 0, 1)[..., None]
    base = base * (0.86 + 0.14 * edge) * (1 + (np.array(vein, np.float32) - 1) * np.clip(veins, 0, 1)[..., None])
    h = -ndimage.gaussian_filter(veins, 2.2) * 5 + _noise(rng, a.shape, 14) * 0.9  # the blade bulges between the veins
    gy, gx = np.gradient(h)
    x = (np.arange(W) - W / 2) / (W / 2)
    gx = gx * 1.1 + 0.30 * np.sign(x) * np.minimum(1, np.abs(x) * 6)  # folded along the midrib
    return np.clip(base, 0, 1), a, gx.astype(np.float32), (gy * 1.1).astype(np.float32)


def _raster(poly, W, H):
    im = Image.new('L', (W * 2, H * 2), 0)
    ImageDraw.Draw(im).polygon([(x * 2, y * 2) for x, y in poly], fill=255)
    return np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255


def _strokes(lines, W, H):
    im = Image.new('L', (W, H), 0)
    d = ImageDraw.Draw(im)
    for pts, w, v in lines:
        d.line(pts, fill=int(v * 255), width=max(1, round(w)))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(0.9)), np.float32) / 255


def feather(
    seed, colour, width=0.6, belly=0.42, tip=1.0, teeth=0, tooth=0.03, lobes=0, lobe=0.0, nv=8, slope=0.75, stalk=0.12
):
    """a leaf with one midrib. width: of its length; belly: where it is widest; tip: > 1 drawn out; lobes: of an oak"""
    rng = np.random.default_rng(seed)
    W, H = int(L * max(width, 0.25) * 1.25) // 2 * 2, L
    y0 = H * (1 - stalk)
    LL = y0 - 6
    t = np.linspace(0, 1, 420)
    p = math.log(0.5) / math.log(belly)
    w = np.sin(math.pi * t**p) ** 0.80 * np.where(
        t > belly, (1 - ((t - belly) / (1 - belly)) ** 2 * (tip - 1) * 0.8), 1
    )
    if lobes:
        w *= 1 - lobe * (0.5 + 0.5 * np.cos(t**0.92 * lobes * math.tau)) * np.clip(t * 5, 0, 1)
    side = []
    for sg in (-1, 1):
        q = w * width / 2 * (1 + 0.05 * np.sin(t * 9 + rng.uniform(0, 6)))
        if teeth:
            q = q * (1 - tooth * 3 * (1 - ((t * teeth + (0.5 if sg > 0 else 0)) % 1))) + 0
        bend = 0.05 * np.sin(t * 2.4 + seed)
        side.append([(W / 2 + (sg * a + b) * LL, y0 - s * LL) for a, b, s in zip(q, bend, t)])
    a = _raster(side[0] + side[1][::-1], W, H)
    mid = [(W / 2 + 0.05 * math.sin(s * 2.4 + seed) * LL, y0 - s * LL) for s in np.linspace(0, 0.97, 30)]
    lines = [(mid, 5, 1.0), ([(W / 2, H), mid[0]], 6, 1.0)]
    for k in range(nv):
        s = 0.06 + 0.84 * k / nv
        for sg in (-1, 1):
            m = mid[int(s * 29)]
            r = width * 0.62 * LL
            lines.append(
                (
                    [(m[0] + sg * r * u, m[1] - slope * r * u - 0.25 * r * u * u) for u in np.linspace(0, 1, 9)],
                    2.2,
                    0.62,
                )
            )
    v = _strokes(lines, W, H)
    st = _strokes([([(W / 2, H), (W / 2, y0 - 8)], 6, 1.0)], W, H)
    return _finish(rng, np.maximum(a, st), v * np.maximum(a, st), colour)


def palmate(
    seed, colour, lens=(0.50, 0.84, 1.0, 0.84, 0.50), angs=(-82, -43, 0, 43, 82), notch=0.50, teeth=3, stalk=0.24
):
    """plane tree, maple: five pointed lobes with a few large teeth"""
    rng = np.random.default_rng(seed)
    W, H = int(L * 1.16) // 2 * 2, L
    bx, by = W / 2, H * (1 - stalk)
    R = by - 6
    out = []
    for i, (g, l) in enumerate(zip(angs, lens)):
        g = math.radians(g + rng.uniform(-3, 3))
        l = l * rng.uniform(0.95, 1.05)
        half = 0.19 * (1.0 if 0 < i < 4 else 0.8)
        axis, side = (math.sin(g), -math.cos(g)), (math.cos(g), math.sin(g))
        L_, R_ = [], []
        for k in range(teeth + 1):  # from the notch to the tip: out to a tooth, back in
            f = notch + (1 - notch) * k / (teeth + 0.35)
            b = half * (1 - (k / (teeth + 1)) ** 1.15)
            for lst, sg in ((L_, -1), (R_, 1)):
                lst.append((f * l + 0.05, sg * (b * (1.28 if k else 1.0))))
                lst.append((f * l + 0.075, sg * b * 0.80))
        pts = L_ + [(l, 0)] + R_[::-1]
        out += [(bx + (u * axis[0] + s * side[0]) * R, by + (u * axis[1] + s * side[1]) * R) for u, s in pts]
    foot = [(bx + 0.34 * R, by + 0.05 * R), (bx, by - 0.02 * R), (bx - 0.34 * R, by + 0.05 * R)]
    a = _raster(out + foot, W, H)
    a = np.clip((ndimage.gaussian_filter(a, 2.0) - 0.5) * 5 + 0.5, 0, 1)
    lines = [([(bx, H), (bx, by)], 7, 1.0)]
    for g, l in zip(angs, lens):
        g = math.radians(g)
        lines.append(([(bx, by), (bx + math.sin(g) * l * R * 0.96, by - math.cos(g) * l * R * 0.96)], 4.5, 1.0))
        for k in range(1, 6):
            for sg in (-1, 1):
                s = l * (0.18 + 0.14 * k)
                q = g + sg * 0.75
                e = 0.26 * (1 - k / 8)
                lines.append(
                    (
                        [
                            (bx + math.sin(g) * s * R, by - math.cos(g) * s * R),
                            (
                                bx + (math.sin(g) * s + math.sin(q) * e) * R,
                                by - (math.cos(g) * s + math.cos(q) * e) * R,
                            ),
                        ],
                        2,
                        0.6,
                    )
                )
    st = _strokes(lines[:1], W, H)
    a = np.maximum(a, st)
    return _finish(rng, a, _strokes(lines, W, H) * a, colour)


def scanned(sprites, colour=None, keep=0.6, narrow=1.0):
    """leaves of a scan, moved towards a colour (keep: share of their own colour differences)"""
    out = []
    for im in sprites:
        w = max(8, int(im.size[0] * L / im.size[1] * narrow))
        a = np.asarray(im.resize((w, L), Image.LANCZOS), np.float32) / 255
        rgb, al = a[..., :3], a[..., 3]
        op = al > 0.6
        m = rgb[op].mean(0)
        if colour is not None:
            rgb = np.clip(np.array(colour, np.float32) * (1 + (rgb / m - 1) * keep), 0, 1)
        lum = ndimage.gaussian_filter(rgb.mean(-1) * al, 1.5)
        gy, gx = np.gradient(lum)
        x = (np.arange(w) - w / 2) / (w / 2)
        out.append(
            (
                rgb,
                al,
                (-gx * 9 + 0.26 * np.sign(x) * np.minimum(1, np.abs(x) * 6)).astype(np.float32),
                (-gy * 9).astype(np.float32),
            )
        )
    return out


# ------------------------------------------------------------------ sprays
class Spray:
    def __init__(self, metres, seed):
        self.m, self.rnd = metres, random.Random(seed)
        self.px = CELL / metres
        self.rgb, self.a = np.zeros((CELL, CELL, 3), np.float32), np.zeros((CELL, CELL), np.float32)
        self.gx, self.gy = np.zeros((CELL, CELL), np.float32), np.zeros((CELL, CELL), np.float32)

    def paste(self, leaf, x, y, ang, size, tilt=0.0, roll=0.0, tone=1.0, shade=0.30):
        """leaf with its foot at x, y (metres from the bottom centre), pointing to ang (0 = up, clockwise), size metres long, turned
        out of the picture along its length (tilt) and about its midrib (roll)"""
        rgb, al, gx, gy = leaf
        h, w = al.shape
        k = size * self.px / h
        ky, kx = k * max(0.25, math.cos(tilt)), k * max(0.25, math.cos(roll))
        c, s = math.cos(ang), math.sin(ang)
        X, Y = CELL / 2 + x * self.px, CELL - 2 - y * self.px
        cor = [(X + c * u * kx + s * v * ky, Y + s * u * kx - c * v * ky) for u in (-w / 2, w / 2) for v in (0, h)]
        x0, x1 = max(0, int(min(p[0] for p in cor)) - 12), min(CELL, int(max(p[0] for p in cor)) + 13)
        y0, y1 = max(0, int(min(p[1] for p in cor)) - 12), min(CELL, int(max(p[1] for p in cor)) + 13)
        if x1 - x0 < 4 or y1 - y0 < 4:
            return
        yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
        dx, dy = xx - X, yy - Y
        u, v = (c * dx + s * dy) / kx + w / 2, h - (s * dx - c * dy) / ky

        def smp(ch, sm):
            return ndimage.map_coordinates(
                ndimage.gaussian_filter(ch, sm) if sm > 0.3 else ch, [v, u], order=1, mode='constant'
            )

        blur = max(0, (0.5 / k - 0.5) * 0.55)
        A = smp(al, blur)
        P = np.stack([smp(rgb[..., i] * al, blur) for i in range(3)], -1) / np.maximum(A, 1e-3)[..., None]
        g = (slice(y0, y1), slice(x0, x1))
        sh = ndimage.shift(ndimage.gaussian_filter(A, 5), (7, 3), order=1)  # shade on what lies below
        self.rgb[g] *= (1 - shade * sh)[..., None]
        A = np.clip((A - 0.5) * 1.6 + 0.5, 0, 1)
        q = A[..., None]
        light = tone * (1 + 0.10 * math.sin(roll) - 0.10 * abs(math.sin(tilt)))
        self.rgb[g] = self.rgb[g] * (1 - q) + np.clip(P * light, 0, 1) * q
        lx, ly = (
            smp(gx, blur) + math.tan(max(-1.1, min(1.1, roll))) * 0.7,
            smp(gy, blur) + math.tan(max(-1.1, min(1.1, tilt))) * 0.5,
        )
        self.gx[g] = self.gx[g] * (1 - A) + (c * lx - s * ly) * A
        self.gy[g] = self.gy[g] * (1 - A) + (s * lx + c * ly) * A
        self.a[g] = np.maximum(self.a[g], A)

    def twig(self, pts, w0, w1, colour):
        """round twig through pts (metres), w0 .. w1 metres thick"""
        P = [(CELL / 2 + x * self.px, CELL - y * self.px) for x, y in pts]
        n = len(P) - 1
        for i in range(n):
            (ax, ay), (bx, by) = P[i], P[i + 1]
            r = max(1.3, (w0 + (w1 - w0) * i / n) * self.px / 2)
            x0, x1, y0, y1 = (
                int(max(0, min(ax, bx) - r - 2)),
                int(min(CELL, max(ax, bx) + r + 3)),
                int(max(0, min(ay, by) - r - 2)),
                int(min(CELL, max(ay, by) + r + 3)),
            )
            if x1 <= x0 or y1 <= y0:
                continue
            yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
            dx, dy = bx - ax, by - ay
            l = math.hypot(dx, dy) or 1
            t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / l / l, 0, 1)
            ex, ey = xx - ax - t * dx, yy - ay - t * dy
            d = np.hypot(ex, ey)
            A = np.clip(r + 0.5 - d, 0, 1)
            g = (slice(y0, y1), slice(x0, x1))
            q = A[..., None]
            s = np.clip((ex * -dy + ey * dx) / l / r, -1, 1)
            self.rgb[g] = self.rgb[g] * (1 - q) + np.array(colour, np.float32) * (1 - 0.25 * s * s)[..., None] * q
            self.gx[g] = self.gx[g] * (1 - A) + (s * -dy / l) * A * 0.9
            self.gy[g] = self.gy[g] * (1 - A) + (s * dx / l) * A * 0.9
            self.a[g] = np.maximum(self.a[g], A)

    def axis(self, x, y, ang, length, curl=0.15, n=16):
        p = [(x, y)]
        a = ang
        c = self.rnd.uniform(-curl, curl)
        for _i in range(n):
            a += c / n * 2 + self.rnd.uniform(-0.05, 0.05)
            x += math.sin(a) * length / n
            y += math.cos(a) * length / n
            p.append((x, y))
        return p


def _at(pts, f):
    i = min(len(pts) - 2, int(f * (len(pts) - 1)))
    t = f * (len(pts) - 1) - i
    (ax, ay), (bx, by) = pts[i], pts[i + 1]
    return ax + (bx - ax) * t, ay + (by - ay) * t, math.atan2(bx - ax, by - ay)


def broadleaf(
    leaves,
    metres,
    size,
    seed,
    bark,
    side=7,
    gap=0.05,
    spread=1.05,
    side_len=0.42,
    side_ang=0.75,
    droop=0.0,
    tone=0.16,
    extra=(),
):
    """main shoot, side shoots left and right of it, leaves along all of them. gap: metres between two leaves"""
    S = Spray(metres, seed)
    r = S.rnd
    m = metres
    main = S.axis(r.uniform(-0.02, 0.02) * m, 0, r.uniform(-0.12, 0.12), m * 0.77)
    shoots = [(main, 0.10)]
    for i in range(side):
        f = 0.08 + 0.82 * (i + r.uniform(-0.25, 0.25)) / side
        x, y, a = _at(main, max(0.05, f))
        sg = 1 if i % 2 else -1
        shoots.append(
            (
                S.axis(
                    x,
                    y,
                    a + sg * r.uniform(side_ang - 0.15, side_ang + 0.2),
                    m * side_len * (1.12 - 0.62 * f) * r.uniform(0.75, 1.2),
                    curl=0.45,
                ),
                0.08,
            )
        )
    put = []
    for pts, f0 in shoots:
        ln = sum(math.dist(p, q) for p, q in zip(pts, pts[1:]))
        n = max(3, int(ln / gap))
        for i in range(n + 1):
            f = f0 + (1 - f0) * i / n
            x, y, a = _at(pts, min(f, 0.999))
            last = i == n
            put.append(
                (
                    r.random() + (0.25 if last else 0),
                    x,
                    y,
                    a
                    + (0 if last else (1 if i % 2 else -1) * spread * r.uniform(0.65, 1.25))
                    + droop * r.uniform(0.2, 1),
                    size * r.uniform(0.72, 1.14) * (1.05 - 0.25 * f),
                )
            )
    put.sort()
    cut = int(len(put) * 0.45)
    for j, (_z, x, y, a, s) in enumerate(put):
        if j == cut:  # the wood lies between the leaves behind it and the ones in front
            for pts, _ in shoots[1:]:
                S.twig(pts, 0.0050 * m / 0.7, 0.0022, bark)
            S.twig(main, 0.0095 * m / 0.7, 0.0030, bark)
        t = (0.78 + 0.22 * j / len(put)) * r.uniform(1 - tone, 1 + tone)
        S.paste(r.choice(leaves), x, y, a, s, tilt=r.gauss(0.1, 0.5), roll=r.gauss(0, 0.55), tone=t)
    for leaf, n, s in extra:  # blossom, berries
        for _ in range(n):
            pts, _f = r.choice(shoots)
            x, y, a = _at(pts, r.uniform(0.45, 0.999))
            S.paste(
                leaf,
                x,
                y,
                a + r.uniform(-0.9, 0.9),
                s * r.uniform(0.8, 1.2),
                r.gauss(0, 0.3),
                r.gauss(0, 0.3),
                r.uniform(0.85, 1.1),
            )
    return S


def needles(metres, seed, bark, colour, length=0.11, tufts=9, per=70):
    """pine: tufts of long needles at the ends of the shoots"""
    S = Spray(metres, seed)
    r = S.rnd
    m = metres
    ends = []
    main = S.axis(0, 0, r.uniform(-0.1, 0.1), m * 0.62)
    S.twig(main, 0.012, 0.006, bark)
    ends.append(_at(main, 0.999))
    for i in range(tufts - 1):
        f = 0.30 + 0.62 * i / tufts
        x, y, a = _at(main, f)
        p = S.axis(x, y, a + (1 if i % 2 else -1) * r.uniform(0.6, 1.0), m * r.uniform(0.22, 0.36) * (1.2 - 0.5 * f))
        S.twig(p, 0.008, 0.005, bark)
        ends.append(_at(p, 0.999))
    r.shuffle(ends)
    for _j, (x, y, a) in enumerate(ends):
        for i in range(per):
            g = a + r.gauss(0, 0.85)
            d = r.uniform(-0.06, 0.02)
            l = length * r.uniform(0.7, 1.1)
            bx, by = x + math.sin(a) * d, y + math.cos(a) * d
            c = r.uniform(-0.25, 0.25)
            t = (0.62 + 0.38 * i / per) * r.uniform(0.8, 1.2)
            S.twig(
                [
                    (bx, by),
                    (bx + math.sin(g) * l * 0.5, by + math.cos(g) * l * 0.5),
                    (
                        bx + math.sin(g) * l * 0.5 + math.sin(g + c) * l * 0.5,
                        by + math.cos(g) * l * 0.5 + math.cos(g + c) * l * 0.5,
                    ),
                ],
                0.0021,
                0.0012,
                [v * t for v in colour],
            )
    return S


def scales(metres, seed, colour, depth=3):
    """cypress: feathery sprays of scale leaves"""
    S = Spray(metres, seed)
    r = S.rnd
    todo = []

    def grow(x, y, a, l, d):
        """a twig with its smaller twigs"""
        p = S.axis(x, y, a, l, 0.3, 8)
        todo.append((d, p))
        if d:
            for i in range(9 if d == depth else 6):
                f = 0.10 + 0.86 * i / (9 if d == depth else 6)
                q = _at(p, f)
                grow(
                    q[0],
                    q[1],
                    q[2] + (1 if i % 2 else -1) * r.uniform(0.45, 0.75),
                    l * (0.46 if d == depth else 0.42) * (1.15 - 0.6 * f),
                    d - 1,
                )

    grow(0, 0, r.uniform(-0.1, 0.1), metres * 0.82, depth)
    r.shuffle(todo)
    todo.sort(key=lambda e: -e[0])
    for d, p in todo:
        t = r.uniform(0.70, 1.25)
        S.twig(
            p, 0.006 if d == depth else 0.0052, 0.0036, [v * t for v in ((0.30, 0.22, 0.14) if d == depth else colour)]
        )
    return S


def atlas(gen, name, sprays):
    """four sprays of leaves on one picture, with their bumps"""
    big = np.zeros((2 * CELL, 2 * CELL, 4), np.float32)
    nor = np.zeros((2 * CELL, 2 * CELL, 3), np.float32)
    for i, S in enumerate(sprays[:4]):
        g = (
            slice((1 - i // 2) * CELL, (2 - i // 2) * CELL),
            slice((i % 2) * CELL, (i % 2 + 1) * CELL),
        )  # cell i: u = i % 2, v = i // 2 from below
        a = S.a.copy()
        a[:3] = 0
        a[:, :3] = 0
        a[:, -3:] = 0
        op = a > 0.5
        idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
        c = np.minimum(S.rgb[idx[0], idx[1]] * 1.10, 1)
        c = c * 0.86 + (c @ [0.3, 0.59, 0.11])[..., None] * 0.14  # sunlit leaves are paler than one thinks
        big[g] = np.dstack([c, a])
        n = np.dstack([-S.gx, S.gy, np.ones_like(S.gx)])[idx[0], idx[1]]
        n /= np.linalg.norm(n, axis=-1, keepdims=True)
        nor[g] = n * 0.5 + 0.5
    Image.fromarray((big.clip(0, 1) * 255).astype(np.uint8), 'RGBA').save(os.path.join(gen, f'leaf_{name}.png'))
    Image.fromarray((nor.clip(0, 1) * 255).astype(np.uint8), 'RGB').resize((CELL, CELL), Image.LANCZOS).save(
        os.path.join(gen, f'leaf_{name}_nor.jpg'), quality=92
    )
    print(f'wrote leaf_{name}: covers {np.mean(big[..., 3] > 0.5):.0%}', flush=True)


def palm(gen):
    """left: green for single blades (u < .07) and dry straw (up to .13); right (u > .56): half a feather leaf, its rib on the left"""
    S = 2 * CELL
    rng = np.random.default_rng(9)
    rgb = np.zeros((S, S, 3), np.float32)
    a = np.zeros((S, S), np.float32)
    v = _noise(rng, (S, 1), 60) * 0.10 + _noise(rng, (S, S), (90, 1.2)) * 0.06
    rgb[:] = np.array([0.30, 0.40, 0.17], np.float32) * (1 + v)[..., None]
    dry = np.arange(S) / S > 0.07
    rgb[:, dry] = (np.array([0.47, 0.38, 0.24], np.float32) * (1 + 1.5 * v)[..., None])[:, dry]
    a[:, : S // 2] = 1
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = random.Random(9)
    x0 = int(0.56 * S)
    for i in range(150):
        f = (i + r.random()) / 150
        y = S - 4 - f * (S * 0.97)
        l = S * 0.40 * (math.sin(min(1, f * 1.02 + 0.10) ** 0.75 * math.pi) ** 0.55 + 0.08) * r.uniform(0.93, 1.05)
        g = 0.42 + 0.40 * f + r.uniform(-0.05, 0.05)
        w = S * 0.0062
        t = r.uniform(0.72, 1.2)
        dx, dy = math.cos(g), -math.sin(g)
        m = (x0 + dx * l * 0.5, y + dy * l * 0.5 + w)
        e = (min(S - 3, x0 + dx * l), max(2, y + dy * l + 2.5 * w))
        c = tuple(int(255 * q * t) for q in (0.30, 0.40, 0.17)) + (255,)
        c2 = tuple(int(q * 0.80) for q in c[:3]) + (255,)
        d.polygon([(x0, y - w), m, e, (m[0], m[1] - 2 * w)], fill=c)
        d.polygon([(x0, y + w), (m[0], m[1] + w), e, m], fill=c2)
    d.rectangle([x0 - 4, 0, x0 + 10, S], fill=(118, 122, 62, 255))
    q = np.asarray(im, np.float32) / 255
    R = slice(x0 - 4, S)
    op = q[:, R, 3] > 0.5
    ix = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
    rgb[:, R] = q[:, R][ix[0], ix[1], :3]
    a[:, R] = q[:, R, 3]
    Image.fromarray((np.dstack([rgb, a]).clip(0, 1) * 255).astype(np.uint8), 'RGBA').save(
        os.path.join(gen, 'leaf_palm.png')
    )
    Image.new('RGB', (64, 64), (128, 128, 255)).save(os.path.join(gen, 'leaf_palm_nor.jpg'))
    print('wrote leaf_palm')


def birch_bark(root):
    """white paper bark: dark dashes across the stem, grey bands, black scars at the foot of old boughs"""
    S = 1024
    rng = np.random.default_rng(12)

    def n(s):
        return _noise(rng, (S, S), s)

    h = 0.35 * n((3, 40)) + 0.25 * n((9, 60)) + 0.25 * n(2)
    c = np.array([0.80, 0.78, 0.73], np.float32) * (1 + 0.05 * n((14, 90)) + 0.04 * n(40))[..., None]
    dark = np.zeros((S, S), np.float32)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)

    def wrap(e):
        return np.abs((e + S / 2) % S - S / 2)

    for k in range(230):
        cx, cy, w, t = (
            rng.uniform(0, S),
            rng.uniform(0, S),
            rng.uniform(10, 75) * (1 if k % 9 else 2),
            rng.uniform(1.4, 4.2),
        )
        dark = np.maximum(dark, np.clip(1.3 - (wrap(x - cx) / w) ** 2 - (wrap(y - cy) / t) ** 2, 0, 1))
    for k in range(7):
        cx, cy, w = rng.uniform(0, S), rng.uniform(0, S), rng.uniform(45, 85)
        q = (
            1.25
            - (wrap(x - cx) / w) ** 2
            - ((((y - cy + S / 2) % S - S / 2) + wrap(x - cx) * 0.5) / (w * 0.32)) ** 2
            + 0.25 * n(6)
        )
        dark = np.maximum(dark, np.clip(q * 2, 0, 1))
    c = c * (1 - dark[..., None]) + np.array([0.10, 0.09, 0.08], np.float32) * dark[..., None]
    h = ndimage.gaussian_filter(h - dark * 3, 1.2, mode='wrap')
    gx, gy = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.8, (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.8
    m = np.stack([-gx, gy, np.ones_like(h)], -1)
    m /= np.linalg.norm(m, axis=-1, keepdims=True)
    for key, e in (('diff', c), ('nor', m * 0.5 + 0.5), ('rough', np.clip(0.62 + 0.25 * dark + 0.04 * n(8), 0, 1))):
        Image.fromarray((e.clip(0, 1) * 255).astype(np.uint8)).save(
            os.path.join(root, 'textures', f'birch_bark_{key}.jpg'), quality=92
        )
    print('wrote birch_bark')


def _scans(root, name):
    import make_textures

    return make_textures.sprites(name, min_frac=0.004)


@lru_cache(None)
def _elliptic(root):
    s = _scans(root, 'island_tree_02')
    return [im for im in s if im.size[1] > im.size[0]]


def species(root, name):
    """the four sprays of a species"""

    def E(c, k=0.5, nar=1.0):
        return scanned(_elliptic(root), c, k, nar)

    def B(f, *a, **k):
        return [broadleaf(f, *a, seed=100 + i, **k) for i in range(4)]

    brown, grey = (0.36, 0.28, 0.20), (0.44, 0.40, 0.35)

    def vary(f, c, n=5, **k):
        return [
            f(i, [v * (1 + 0.09 * math.sin(i * 2.1) + 0.03 * math.sin(i * 1.3 + 2 * j)) for j, v in enumerate(c)], **k)
            for i in range(n)
        ]

    if name == 'plane':
        return B(
            vary(palmate, (0.36, 0.47, 0.20)), 0.95, 0.165, bark=(0.42, 0.38, 0.26), side=7, gap=0.056, spread=1.15
        )
    if name == 'lime':
        return B(
            vary(feather, (0.31, 0.45, 0.18), width=0.86, belly=0.36, tip=1.25, teeth=22, tooth=0.02, nv=6, stalk=0.2),
            0.80,
            0.105,
            bark=grey,
            side=9,
            gap=0.036,
            droop=0.1,
        )
    if name == 'hackberry':
        return B(
            vary(feather, (0.29, 0.41, 0.18), width=0.46, belly=0.32, tip=1.6, teeth=18, tooth=0.025, nv=6, stalk=0.1),
            0.68,
            0.100,
            bark=grey,
            side=10,
            gap=0.028,
            spread=0.95,
        )
    if name == 'oak':
        return B(
            vary(feather, (0.31, 0.42, 0.16), width=0.60, belly=0.60, lobes=4.2, lobe=0.46, nv=5, stalk=0.06),
            0.72,
            0.118,
            bark=brown,
            side=9,
            gap=0.030,
        )
    if name == 'holm':
        return B(
            vary(feather, (0.24, 0.30, 0.17), width=0.50, belly=0.42, teeth=7, tooth=0.03, nv=6, stalk=0.08),
            0.45,
            0.058,
            bark=grey,
            side=11,
            gap=0.014,
            spread=1.0,
        )
    if name == 'birch':
        return B(
            vary(feather, (0.36, 0.50, 0.19), width=0.74, belly=0.30, tip=1.5, teeth=14, tooth=0.035, nv=6, stalk=0.22),
            0.52,
            0.066,
            bark=(0.30, 0.20, 0.15),
            side=11,
            gap=0.019,
            side_ang=0.55,
            droop=0.0,
        )
    if name == 'fruit':
        return B(
            vary(feather, (0.32, 0.46, 0.18), width=0.50, belly=0.45, tip=1.3, teeth=20, tooth=0.02, nv=7, stalk=0.12),
            0.58,
            0.090,
            bark=(0.35, 0.22, 0.17),
            side=9,
            gap=0.024,
        )
    if name == 'orange':
        return B(
            E((0.20, 0.36, 0.11), 0.45, 1.05),
            0.56,
            0.098,
            bark=(0.33, 0.38, 0.20),
            side=9,
            gap=0.026,
            spread=0.95,
            tone=0.2,
        )
    if name == 'privet':
        return B(E((0.23, 0.37, 0.14), 0.45, 1.0), 0.48, 0.072, bark=grey, side=11, gap=0.017, spread=0.95, tone=0.2)
    if name == 'olive':
        return [
            broadleaf(
                [(a, b, c, d) for a, b, c, d in E((0.40, 0.46, 0.32), 0.30, 0.52)] + E((0.60, 0.64, 0.54), 0.25, 0.50),
                0.46,
                0.066,
                100 + i,
                bark=grey,
                side=13,
                gap=0.0125,
                spread=0.70,
                side_ang=0.55,
                tone=0.2,
            )
            for i in range(4)
        ]
    if name in ('jacaranda', 'sophora'):
        f = [im for im in _scans(root, 'jacaranda_tree') if im.size[1] > 300]
        if name == 'sophora':
            return B(
                scanned(f, (0.30, 0.43, 0.17), 0.6, 0.95),
                0.80,
                0.27,
                bark=(0.36, 0.38, 0.24),
                side=6,
                gap=0.085,
                spread=0.85,
            )
        green = scanned(f, (0.36, 0.50, 0.20), 0.6)
        out = [broadleaf(green, 1.0, 0.38, 100 + i, brown, side=5, gap=0.13, spread=0.8) for i in range(2)]
        for i in range(2):  # panicles
            tone = vary(feather, (0.52, 0.42, 0.80), width=0.42, belly=0.74, nv=3, stalk=0.2)
            out.append(
                broadleaf(
                    tone,
                    0.50,
                    0.058,
                    110 + i,
                    (0.35, 0.28, 0.30),
                    side=13,
                    gap=0.012,
                    spread=0.95,
                    side_len=0.34,
                    side_ang=0.95,
                    tone=0.22,
                )
            )
        return out
    if name == 'pine':
        return [needles(0.62, 100 + i, brown, (0.30, 0.41, 0.17)) for i in range(4)]
    if name == 'cypress':
        return [scales(0.45, 100 + i, (0.20, 0.30, 0.13)) for i in range(4)]
    if name == 'fir':
        tw = [im for im in make_sprites(root, 'fir_tree_01_twig') if min(im.size) > 200]
        tw = scanned(tw, (0.25, 0.37, 0.20), 0.9)
        out = []
        for i in range(4):
            S = Spray(0.95, 100 + i)
            r = S.rnd
            main = S.axis(0, 0, 0, 0.78, 0.06)
            S.twig(main, 0.012, 0.006, brown)
            put = []
            for k in range(26):
                f = k / 26
                x, y, a = _at(main, f)
                put.append(
                    (
                        r.random(),
                        x,
                        y,
                        a + (1 if k % 2 else -1) * r.uniform(0.75, 1.05),
                        (0.40 - 0.20 * f) * r.uniform(0.85, 1.1),
                    )
                )
            put.append((2, *_at(main, 0.90), 0.24))
            for _z, x, y, a, s in sorted(put):
                S.paste(r.choice(tw), x, y, a, s, r.gauss(0, 0.2), r.gauss(0, 0.3), r.uniform(0.8, 1.15))
            out.append(S)
        return out
    raise KeyError(name)


def make_sprites(root, stem):
    """cut-outs of a twig scan (textures/source/<stem>_diff / _alpha), the thick end down"""
    d = os.path.join(root, 'textures', 'source')

    def find(k):
        return next(os.path.join(d, f) for f in sorted(os.listdir(d)) if f.startswith(f'{stem}_{k}.'))

    rgb, al = (
        np.asarray(Image.open(find('diff')).convert('RGB')),
        np.asarray(Image.open(find('alpha')).convert('L').resize(Image.open(find('diff')).size)),
    )
    lab, _n = ndimage.label(ndimage.binary_closing(al > 120, iterations=2))
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        h, w = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        m = lab[sl] == i
        if (
            min(h, w) < 90
            or h > 0.7 * al.shape[0]
            or m.mean() > 0.75
            or sl[1].start < 8
            or w > 1.9 * h
            or sl[0].start > 0.82 * al.shape[0]
        ):
            continue
        out.append(Image.fromarray(np.dstack([rgb[sl], al[sl] * m]).astype(np.uint8), 'RGBA'))
    return out


SPECIES = (
    'plane',
    'lime',
    'hackberry',
    'oak',
    'holm',
    'birch',
    'fruit',
    'orange',
    'privet',
    'olive',
    'jacaranda',
    'sophora',
    'pine',
    'cypress',
    'fir',
    'palm',
)


def one(a):
    root, name = a
    if name == 'palm':
        birch_bark(root)
        return palm(os.path.join(root, 'textures', 'generated'))
    atlas(os.path.join(root, 'textures', 'generated'), name, species(root, name))


def make(root, force=False):
    """the pictures of all leaves; only those older than this file, unless force"""
    from concurrent.futures import ProcessPoolExecutor

    gen = os.path.join(root, 'textures', 'generated')
    here = os.path.getmtime(__file__)

    def old(n):
        return (
            force
            or not os.path.exists(os.path.join(gen, f'leaf_{n}_nor.jpg'))
            or os.path.getmtime(os.path.join(gen, f'leaf_{n}_nor.jpg')) < here
        )

    todo = [(root, n) for n in SPECIES if old(n)]
    if todo:
        with ProcessPoolExecutor(max(1, min(4, os.cpu_count() or 1))) as ex:
            list(ex.map(one, todo))


if __name__ == '__main__':
    import sys

    R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for n in sys.argv[1:] or SPECIES:
        one((R, n))
