"""Generated / derived textures (venv python: numpy, scipy, pillow).

  * textures/generated/foliage_<species>.png  RGBA leaf-cluster atlases (2x2 twig clusters) for the tree
    foliage cards. Made from the CC0 Poly Haven leaf scans in textures/source/ (see assets/manifest.json):
    leaves are cut out with the scan's alpha map, oriented, recoloured slightly and arranged along a twig.
    The colour is bled into the transparent area so mipmaps do not get dark fringes.
  * textures/generated/sign_<code>.png  Spanish traffic signs (S-13 paso de peatones, R-308 estacionamiento
    prohibido), drawn from scratch.
  * textures/1k/  half-resolution copies of the roughness / normal maps and of the colour maps of small items
    (texture budget, see blender/materials.py).

usage: python scripts/make_textures.py [--force]
"""
import os, sys, math, random, glob, shutil
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'textures', 'source')
GEN = os.path.join(ROOT, 'textures', 'generated')
LOW = os.path.join(ROOT, 'textures', '1k')
FORCE = '--force' in sys.argv
os.makedirs(GEN, exist_ok=True)
os.makedirs(LOW, exist_ok=True)


# ------------------------------------------------------------------ leaf sprites from the scans
def load_scan(aid):
    d = Image.open(glob.glob(os.path.join(SRC, f'{aid}_leaves_diff.*'))[0]).convert('RGB')
    a = Image.open(glob.glob(os.path.join(SRC, f'{aid}_leaves_alpha.*'))[0]).convert('L').resize(d.size)
    return np.asarray(d).astype(np.float32), np.asarray(a).astype(np.float32) / 255.0


def sprites(aid, min_frac=0.0015, keep=None):
    """connected leaf components -> list of RGBA sprites, oriented base-down/tip-up"""
    rgb, al = load_scan(aid)
    mask = al > 0.5
    lab, n = ndimage.label(mask, structure=np.ones((3, 3)))
    sizes = ndimage.sum(mask, lab, range(1, n + 1))
    H, W = mask.shape
    out = []
    for i, s in enumerate(sizes, 1):
        if s < min_frac * H * W:
            continue
        sl = ndimage.find_objects((lab == i).astype(int))[0]
        m = (lab[sl] == i)
        ys, xs = np.nonzero(m)
        # principal axis
        cx, cy = xs.mean(), ys.mean()
        cov = np.cov(np.vstack([xs - cx, ys - cy]))
        ev, evec = np.linalg.eigh(cov)
        ax = evec[:, 1]
        proj = (xs - cx) * ax[0] + (ys - cy) * ax[1]
        lo, hi = proj.min(), proj.max()
        # thinner end = stem/base
        band = (hi - lo) * 0.08
        w_lo = np.sum(proj < lo + band)
        w_hi = np.sum(proj > hi - band)
        base_dir = -1 if w_lo < w_hi else 1          # base at the low end if it is thinner
        ang = math.degrees(math.atan2(ax[1], ax[0]))  # image coords (y down)
        rgba = np.dstack([rgb[sl], al[sl] * m]).clip(0, 255)
        rgba[..., 3] = (al[sl] * m) * 255
        im = Image.fromarray(rgba.astype(np.uint8), 'RGBA')
        # rotate so the axis is vertical with the base at the bottom
        rot = ang - 90 if base_dir == 1 else ang + 90
        im = im.rotate(rot, resample=Image.BICUBIC, expand=True)
        bb = im.getchannel('A').point(lambda v: 255 if v > 20 else 0).getbbox()
        if bb:
            im = im.crop(bb)
        out.append(im)
    if keep:
        out = keep(out)
    return out


def palmate(src, size=520, lobes=5, seed=0):
    """plane-tree style leaf: a palmate silhouette cut out of a scanned leaf texture"""
    rnd = random.Random(seed)
    # leaf interior only: bleed the leaf colour over the transparent background, crop the central part
    a = np.asarray(src).astype(np.float32)
    op = a[..., 3] > 200
    mean = tuple(int(v) for v in a[op][:, :3].mean(0)) if op.any() else (90, 110, 50)
    flat = Image.new('RGB', src.size, mean)
    flat.paste(src.convert('RGB'), (0, 0), src.getchannel('A').point(lambda v: 255 if v > 200 else 0))
    w, h = flat.size
    tex = flat.crop((int(w * 0.2), int(h * 0.15), int(w * 0.8), int(h * 0.85))).resize((size, size), Image.BICUBIC)
    mask = Image.new('L', (size, size), 0)
    dr = ImageDraw.Draw(mask)
    bx, by = size / 2, size * 0.86
    angs = [-68, -36, 0, 36, 68]
    lens = [0.5, 0.82, 0.95, 0.82, 0.5]
    pts = []
    N = 240
    for k in range(N + 1):
        th = -88 + 176 * k / N
        # nearest lobe tips
        r = 0.2
        for a, l in zip(angs, lens):
            d = abs(th - a)
            r = max(r, l * (1 - 0.45 * min(1.0, d / 22.0) ** 1.4))     # broad lobes, shallow sinuses
        r *= 1 + 0.03 * math.sin(k * 1.7) + rnd.uniform(-0.01, 0.01)        # small teeth
        rr = r * size * 0.78
        t = math.radians(th)
        pts.append((bx + math.sin(t) * rr, by - math.cos(t) * rr))
    dr.polygon(pts, fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    # main veins (lighter) from the base to the lobe tips
    tex = tex.convert('RGB')
    vd = ImageDraw.Draw(tex, 'RGBA')
    for a, l in zip(angs, lens):
        t = math.radians(a)
        vd.line([(bx, by), (bx + math.sin(t) * l * size * 0.7, by - math.cos(t) * l * size * 0.7)],
                fill=(205, 215, 150, 110), width=max(2, size // 120))
    # petiole
    vd.line([(bx, by), (bx, size - 2)], fill=(120, 110, 60, 255), width=max(3, size // 70))
    pm = ImageDraw.Draw(mask)
    pm.line([(bx, by), (bx, size - 2)], fill=255, width=max(3, size // 70))
    im = tex.convert('RGBA')
    im.putalpha(mask)
    return im.crop(im.getchannel('A').getbbox())


def tint(im, rnd, amt=0.12, bias=(1.0, 1.0, 1.0)):
    a = np.asarray(im).astype(np.float32)
    f = np.array([1 + rnd.uniform(-amt, amt) * 0.6, 1 + rnd.uniform(-amt, amt), 1 + rnd.uniform(-amt, amt) * 0.6]) * np.array(bias)
    f *= rnd.uniform(0.82, 1.08)
    a[..., :3] = (a[..., :3] * f).clip(0, 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA')


def twig_cluster(leaves, rnd, cell=1024, n=(6, 9), scale=(0.3, 0.42), spread=(35, 70), twig_len=0.82,
                 twig_col=(84, 66, 46), side_twigs=0, dense=False, bias=(1.0, 1.0, 1.0)):
    """one cluster card: a curved twig from the bottom centre with leaves along it"""
    canvas = Image.new('RGBA', (cell, cell), (0, 0, 0, 0))
    dr = ImageDraw.Draw(canvas)

    def twig(x0, y0, ang0, length, width):
        pts = []
        ang = ang0
        x, y = x0, y0
        steps = 24
        for i in range(steps + 1):
            pts.append((x, y))
            ang += rnd.uniform(-0.05, 0.05)
            x += math.sin(ang) * length / steps
            y -= math.cos(ang) * length / steps
        for i in range(steps):
            w = max(2, int(width * (1 - i / steps * 0.7)))
            dr.line([pts[i], pts[i + 1]], fill=twig_col + (255,), width=w)
        return pts

    main = twig(cell / 2 + rnd.uniform(-40, 40), cell - 4, rnd.uniform(-0.25, 0.25), cell * twig_len, cell / 90)
    twigs = [main]
    for s in range(side_twigs):
        p = main[rnd.randint(6, 16)]
        twigs.append(twig(p[0], p[1], rnd.choice([-1, 1]) * rnd.uniform(0.5, 0.9), cell * twig_len * 0.45, cell / 140))
    places = []
    for tw in twigs:
        k = rnd.randint(*n) if tw is main else max(2, rnd.randint(*n) // 2)
        for i in range(k):
            f = 0.25 + 0.75 * (i + rnd.uniform(0, 0.6)) / k
            j = min(int(f * (len(tw) - 1)), len(tw) - 2)
            p, q = tw[j], tw[j + 1]
            tang = math.degrees(math.atan2(q[0] - p[0], -(q[1] - p[1])))
            side = 1 if i % 2 == 0 else -1
            places.append((p, tang + side * rnd.uniform(*spread)))
        # terminal leaf
        p, q = tw[-2], tw[-1]
        places.append((q, math.degrees(math.atan2(q[0] - p[0], -(q[1] - p[1]))) + rnd.uniform(-10, 10)))
    rnd.shuffle(places)
    for (p, ang) in places:
        lf = rnd.choice(leaves)
        s = rnd.uniform(*scale) * cell / max(lf.size)
        if dense:
            s *= rnd.uniform(0.8, 1.15)
        lf = lf.resize((max(4, int(lf.size[0] * s)), max(4, int(lf.size[1] * s))), Image.BICUBIC)
        lf = tint(lf, rnd, bias=bias)
        # rotate around the leaf base (bottom centre)
        w, h = lf.size
        pad = Image.new('RGBA', (w, h * 2), (0, 0, 0, 0))
        pad.paste(lf, (0, 0))
        pad = pad.rotate(-ang, resample=Image.BICUBIC, expand=True, center=(w / 2, h))
        cx, cy = pad.size[0] / 2, pad.size[1] / 2
        canvas.alpha_composite(pad, (int(p[0] - cx), int(p[1] - cy)) if 0 <= int(p[0] - cx) and 0 <= int(p[1] - cy)
                               else (max(0, int(p[0] - cx)), max(0, int(p[1] - cy))))
    return canvas


def bleed(im):
    """fill the colour of transparent pixels with the nearest opaque colour (no dark mip fringes)"""
    a = np.asarray(im).astype(np.float32)
    op = a[..., 3] > 127
    if op.any():
        idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
        filled = a[idx[0], idx[1], :3]
        a[..., :3] = np.where(op[..., None], a[..., :3], filled)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')


def atlas(name, cells):
    out = os.path.join(GEN, f'foliage_{name}.png')
    if os.path.exists(out) and not FORCE:
        return
    A = Image.new('RGBA', (2048, 2048), (0, 0, 0, 0))
    for i, c in enumerate(cells[:4]):
        A.alpha_composite(c, ((i % 2) * 1024, (i // 2) * 1024))
    bleed(A).save(out, optimize=True)
    print('wrote', out)


def make_foliage():
    # privet (aligustre): small elliptic leaves, dense twigs
    # (the island_tree_02 scans are clean single elliptic leaves: small + dark glossy green = privet)
    br = sprites('island_tree_02', min_frac=0.004)
    rnd = random.Random(11)
    atlas('privet', [twig_cluster(br, rnd, n=(11, 15), scale=(0.1, 0.13), spread=(40, 80), side_twigs=4,
                                  dense=True, twig_col=(70, 62, 48), bias=(0.74, 0.92, 0.64)) for _ in range(4)])
    # sophora (acacia del Japon): pinnate fronds radiating from a short twig
    fr = sprites('jacaranda_tree', min_frac=0.01)
    rnd = random.Random(12)
    atlas('sophora', [twig_cluster(fr, rnd, n=(3, 4), scale=(0.5, 0.62), spread=(20, 55), twig_len=0.45,
                                   twig_col=(78, 70, 52)) for _ in range(4)])
    # plane tree (platano): palmate leaves cut from the scanned broad leaves
    rnd = random.Random(13)
    pal = [palmate(b, seed=i) for i, b in enumerate(br)]
    atlas('plane', [twig_cluster(pal, rnd, n=(7, 10), scale=(0.2, 0.26), spread=(30, 75), twig_len=0.62,
                                 side_twigs=2, twig_col=(96, 84, 60), bias=(0.85, 1.0, 0.8)) for _ in range(4)])


# ------------------------------------------------------------------ traffic signs
def make_signs(S=512):
    blue, red, white, black = (0, 86, 170, 255), (200, 16, 26, 255), (255, 255, 255, 255), (20, 20, 20, 255)
    out = os.path.join(GEN, 'sign_s13.png')
    if not os.path.exists(out) or FORCE:      # S-13 paso para peatones
        im = Image.new('RGBA', (S, S), white)
        d = ImageDraw.Draw(im)
        m = S * 0.035
        d.rounded_rectangle([m, m, S - m, S - m], radius=S * 0.04, fill=blue)
        tri = [(S * 0.5, S * 0.13), (S * 0.87, S * 0.82), (S * 0.13, S * 0.82)]
        d.polygon(tri, fill=white)
        # zebra stripes + walking figure
        for i in range(5):
            x = S * (0.27 + i * 0.1)
            d.polygon([(x, S * 0.77), (x + S * 0.06, S * 0.77), (x + S * 0.04, S * 0.72), (x - S * 0.01, S * 0.72)], fill=black)
        cx = S * 0.5
        d.ellipse([cx - S * 0.035, S * 0.31, cx + S * 0.035, S * 0.38], fill=black)
        w = int(S * 0.03)
        d.line([(cx, S * 0.39), (cx - S * 0.01, S * 0.55)], fill=black, width=w)              # body
        d.line([(cx - S * 0.01, S * 0.55), (cx - S * 0.08, S * 0.69)], fill=black, width=w)   # legs
        d.line([(cx - S * 0.01, S * 0.55), (cx + S * 0.06, S * 0.68)], fill=black, width=w)
        d.line([(cx, S * 0.43), (cx - S * 0.07, S * 0.52)], fill=black, width=int(w * 0.8))   # arms
        d.line([(cx, S * 0.43), (cx + S * 0.07, S * 0.5)], fill=black, width=int(w * 0.8))
        im.save(out); print('wrote', out)
    out = os.path.join(GEN, 'sign_r308.png')
    if not os.path.exists(out) or FORCE:      # R-308 estacionamiento prohibido
        big = S * 2
        im = Image.new('RGBA', (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([4, 4, big - 4, big - 4], fill=white)
        d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=red)
        d.ellipse([big * 0.15, big * 0.15, big * 0.85, big * 0.85], fill=blue)
        r = big * 0.36
        c = big / 2
        a = math.radians(45)
        d.line([(c - r * math.cos(a), c - r * math.sin(a)), (c + r * math.cos(a), c + r * math.sin(a))],
               fill=red, width=int(big * 0.11))
        im = im.resize((S, S), Image.LANCZOS)
        bleed(im).save(out); print('wrote', out)


# ------------------------------------------------------------------ texture budget (1k copies)
def make_low():
    n = 0
    for p in glob.glob(os.path.join(ROOT, 'textures', '*.jpg')):
        if os.path.basename(p).startswith(('detail_', 'aged_')):       # made at the size they are used at
            continue
        out = os.path.join(LOW, os.path.basename(p))
        if os.path.exists(out) and not FORCE:
            continue
        im = Image.open(p)
        if max(im.size) > 1024:
            im = im.resize((im.size[0] // 2, im.size[1] // 2), Image.LANCZOS)
        im.save(out, quality=90)
        n += 1
    print('1k copies:', n)


# ------------------------------------------------------------------ awning fabric (toldos)
# one tile = 1.2 m (UV scale of the awning materials); stripes run along V (down the slope / valance)
AWNINGS = {
    'green':      [(0.07, 0.30, 0.15), (0.90, 0.89, 0.84)],
    'orange':     [(0.86, 0.40, 0.07), (0.92, 0.88, 0.78)],
    'brown':      [(0.42, 0.23, 0.11), (0.86, 0.76, 0.56)],
    'blue':       [(0.08, 0.20, 0.45), (0.92, 0.92, 0.90)],
    'red':        [(0.62, 0.08, 0.07), (0.93, 0.91, 0.86)],
    'terracotta': [(0.58, 0.27, 0.15)],
}


def make_awnings(S=1024):
    rng = np.random.default_rng(5)
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    # plain canvas weave (warp along V, weft along U), period 4 px ~ 4.7 mm
    warp = 0.5 + 0.5 * np.cos(2 * np.pi * x / 4.0)
    weft = 0.5 + 0.5 * np.cos(2 * np.pi * y / 4.0)
    checker = ((np.floor(x / 4) + np.floor(y / 4)) % 2).astype(np.float32)
    weave = np.where(checker > 0.5, warp, weft) * 0.8 + 0.2 * (warp * weft)

    def smooth_noise(scale_x, scale_y, seed):
        r = np.random.default_rng(seed)
        g = r.random((int(S / scale_y) + 2, int(S / scale_x) + 2)).astype(np.float32)
        im = Image.fromarray((g * 255).astype(np.uint8)).resize((S + int(S / g.shape[1] * 2), S + int(S / g.shape[0] * 2)), Image.BICUBIC)
        a = np.asarray(im, np.float32)[:S, :S] / 255.0
        return a

    # lengthwise streaks (rain / sun bleaching run down the fabric) and blotchy dirt
    streak = smooth_noise(6, 200, 1) * 0.6 + smooth_noise(2, 60, 2) * 0.4
    blotch = smooth_noise(90, 90, 3) * 0.7 + smooth_noise(25, 25, 4) * 0.3
    fine = rng.normal(0, 1, (S, S)).astype(np.float32)
    # 8 stripes per tile with slightly soft, woven-in edges
    n = 8
    u = (x + 0.5) / S * n
    edge = np.abs((u % 1.0) - 0.5)
    stripe = np.clip((0.5 - edge) * 40.0 + 0.5, 0, 1)  # 1 inside even stripe
    stripe = np.where(np.floor(u) % 2 == 0, stripe, 1 - stripe)
    stripe = np.clip(stripe + (weave - 0.5) * 0.25 * (1 - np.abs(stripe * 2 - 1)), 0, 1)
    for name, cols in AWNINGS.items():
        c1 = np.array(cols[0], np.float32)
        c2 = np.array(cols[-1], np.float32)
        base = c1[None, None] * stripe[..., None] + c2[None, None] * (1 - stripe[..., None])
        shade = 0.86 + 0.14 * weave + 0.02 * fine
        fade = 1.0 + (streak - 0.5) * 0.16
        dirt = 1.0 - np.clip(blotch - 0.55, 0, 1) * 0.35
        col = base * (shade * fade * dirt)[..., None]
        # sun-bleached towards a dusty grey-beige
        bleach = np.clip((streak - 0.35) * 0.35, 0, 0.18)[..., None]
        col = col * (1 - bleach) + np.array([0.78, 0.74, 0.66], np.float32) * bleach
        srgb = np.clip(col, 0, 1)
        Image.fromarray((srgb * 255).astype(np.uint8)).save(os.path.join(ROOT, 'textures', f'awning2_{name}_diff.jpg'), quality=92)
    rough = np.clip(0.78 + 0.12 * (1 - weave) + 0.06 * (streak - 0.5) + 0.03 * fine, 0, 1)
    Image.fromarray((rough * 255).astype(np.uint8)).save(os.path.join(ROOT, 'textures', 'awning2_rough.jpg'), quality=92)
    h = weave * 0.8 + streak * 0.6 + blotch * 0.3
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 1.2
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 1.2
    nz = np.ones_like(h)
    nrm = np.stack([-gx, gy, nz], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    Image.fromarray(((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save(os.path.join(ROOT, 'textures', 'awning2_nor.jpg'), quality=95)
    for name in AWNINGS:
        for key in ('rough', 'nor'):
            shutil.copyfile(os.path.join(ROOT, 'textures', f'awning2_{key}.jpg'),
                            os.path.join(ROOT, 'textures', f'awning2_{name}_{key}.jpg'))
    print('awnings:', len(AWNINGS))


if __name__ == '__main__':
    make_foliage()
    make_signs()
    if FORCE or not os.path.exists(os.path.join(ROOT, 'textures', 'awning2_red_nor.jpg')):
        make_awnings()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import decor_textures, paving_textures
    import world_textures, detail_textures
    if FORCE or not os.path.exists(os.path.join(GEN, 'pane_7_lit.jpg')):
        decor_textures.make_all(ROOT)
    if FORCE or not os.path.exists(os.path.join(GEN, 'stain_2.png')):
        paving_textures.make_all(ROOT)
    world_textures.make_all(ROOT, twig_cluster, sprites, bleed, FORCE)
    detail_textures.make_all(ROOT, FORCE)
    import wear_textures
    done = os.path.join(GEN, 'wear_drift.png')
    if FORCE or not os.path.exists(done) or os.path.getmtime(done) < os.path.getmtime(wear_textures.__file__):
        wear_textures.make_all(ROOT, sprites('island_tree_02'))
    make_low()
