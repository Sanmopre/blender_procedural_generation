"""Generated / derived textures (venv python: numpy, scipy, pillow).

  * textures/generated/leaf_<species>.png  sprays of leaves (scripts/foliage.py) and textures/generated/trees/ the trees that carry
    them (scripts/make_trees.py).
  * textures/generated/sign_<code>.png  Spanish traffic signs (S-13 paso de peatones, R-308 estacionamiento
    prohibido), drawn from scratch.
  * textures/1k/  half-resolution copies of the roughness / normal maps and of the colour maps of small items
    (texture budget, see blender/materials.py).

usage: python scripts/make_textures.py [--force]
"""

import os, sys, math, glob, shutil
import numpy as np
from PIL import Image, ImageDraw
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
        m = lab[sl] == i
        ys, xs = np.nonzero(m)
        # principal axis
        cx, cy = xs.mean(), ys.mean()
        cov = np.cov(np.vstack([xs - cx, ys - cy]))
        _ev, evec = np.linalg.eigh(cov)
        ax = evec[:, 1]
        proj = (xs - cx) * ax[0] + (ys - cy) * ax[1]
        lo, hi = proj.min(), proj.max()
        # thinner end = stem/base
        band = (hi - lo) * 0.08
        w_lo = np.sum(proj < lo + band)
        w_hi = np.sum(proj > hi - band)
        base_dir = -1 if w_lo < w_hi else 1  # base at the low end if it is thinner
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


def bleed(im):
    """fill the colour of transparent pixels with the nearest opaque colour (no dark mip fringes)"""
    a = np.asarray(im).astype(np.float32)
    op = a[..., 3] > 127
    if op.any():
        idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
        filled = a[idx[0], idx[1], :3]
        a[..., :3] = np.where(op[..., None], a[..., :3], filled)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA')


# ------------------------------------------------------------------ traffic signs
def make_signs(S=512):
    """traffic signs that Wikimedia does not have in this form"""
    blue, red, white, black = (0, 86, 170, 255), (200, 16, 26, 255), (255, 255, 255, 255), (20, 20, 20, 255)
    out = os.path.join(GEN, 'sign_s13.png')
    if not os.path.exists(out) or FORCE:  # S-13 paso para peatones
        im = Image.new('RGBA', (S, S), white)
        d = ImageDraw.Draw(im)
        m = S * 0.035
        d.rounded_rectangle([m, m, S - m, S - m], radius=S * 0.04, fill=blue)
        tri = [(S * 0.5, S * 0.13), (S * 0.87, S * 0.82), (S * 0.13, S * 0.82)]
        d.polygon(tri, fill=white)
        # zebra stripes + walking figure
        for i in range(5):
            x = S * (0.27 + i * 0.1)
            d.polygon(
                [(x, S * 0.77), (x + S * 0.06, S * 0.77), (x + S * 0.04, S * 0.72), (x - S * 0.01, S * 0.72)],
                fill=black,
            )
        cx = S * 0.5
        d.ellipse([cx - S * 0.035, S * 0.31, cx + S * 0.035, S * 0.38], fill=black)
        w = int(S * 0.03)
        d.line([(cx, S * 0.39), (cx - S * 0.01, S * 0.55)], fill=black, width=w)  # body
        d.line([(cx - S * 0.01, S * 0.55), (cx - S * 0.08, S * 0.69)], fill=black, width=w)  # legs
        d.line([(cx - S * 0.01, S * 0.55), (cx + S * 0.06, S * 0.68)], fill=black, width=w)
        d.line([(cx, S * 0.43), (cx - S * 0.07, S * 0.52)], fill=black, width=int(w * 0.8))  # arms
        d.line([(cx, S * 0.43), (cx + S * 0.07, S * 0.5)], fill=black, width=int(w * 0.8))
        im.save(out)
        print('wrote', out)
    out = os.path.join(GEN, 'sign_r308.png')
    if not os.path.exists(out) or FORCE:  # R-308 estacionamiento prohibido
        big = S * 2
        im = Image.new('RGBA', (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([4, 4, big - 4, big - 4], fill=white)
        d.ellipse([big * 0.03, big * 0.03, big * 0.97, big * 0.97], fill=red)
        d.ellipse([big * 0.15, big * 0.15, big * 0.85, big * 0.85], fill=blue)
        r = big * 0.36
        c = big / 2
        a = math.radians(45)
        d.line(
            [(c - r * math.cos(a), c - r * math.sin(a)), (c + r * math.cos(a), c + r * math.sin(a))],
            fill=red,
            width=int(big * 0.11),
        )
        im = im.resize((S, S), Image.LANCZOS)
        bleed(im).save(out)
        print('wrote', out)


# ------------------------------------------------------------------ texture budget (1k copies)
def make_low():
    """copies of the pictures with 1024 pixels, for things that are small or far"""
    n = 0
    for p in glob.glob(os.path.join(ROOT, 'textures', '*.jpg')):
        if os.path.basename(p).startswith(('detail_', 'aged_')):  # made at the size they are used at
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
    'green': [(0.07, 0.30, 0.15), (0.90, 0.89, 0.84)],
    'orange': [(0.86, 0.40, 0.07), (0.92, 0.88, 0.78)],
    'brown': [(0.42, 0.23, 0.11), (0.86, 0.76, 0.56)],
    'blue': [(0.08, 0.20, 0.45), (0.92, 0.92, 0.90)],
    'red': [(0.62, 0.08, 0.07), (0.93, 0.91, 0.86)],
    'terracotta': [(0.58, 0.27, 0.15)],
}


def make_awnings(S=1024):
    """canvas of the awnings, plain and striped"""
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
        im = Image.fromarray((g * 255).astype(np.uint8)).resize(
            (S + int(S / g.shape[1] * 2), S + int(S / g.shape[0] * 2)), Image.BICUBIC
        )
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
        Image.fromarray((srgb * 255).astype(np.uint8)).save(
            os.path.join(ROOT, 'textures', f'awning2_{name}_diff.jpg'), quality=92
        )
    rough = np.clip(0.78 + 0.12 * (1 - weave) + 0.06 * (streak - 0.5) + 0.03 * fine, 0, 1)
    Image.fromarray((rough * 255).astype(np.uint8)).save(
        os.path.join(ROOT, 'textures', 'awning2_rough.jpg'), quality=92
    )
    h = weave * 0.8 + streak * 0.6 + blotch * 0.3
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 1.2
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 1.2
    nz = np.ones_like(h)
    nrm = np.stack([-gx, gy, nz], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    Image.fromarray(((nrm * 0.5 + 0.5) * 255).astype(np.uint8)).save(
        os.path.join(ROOT, 'textures', 'awning2_nor.jpg'), quality=95
    )
    for name in AWNINGS:
        for key in ('rough', 'nor'):
            shutil.copyfile(
                os.path.join(ROOT, 'textures', f'awning2_{key}.jpg'),
                os.path.join(ROOT, 'textures', f'awning2_{name}_{key}.jpg'),
            )
    print('awnings:', len(AWNINGS))


if __name__ == '__main__':
    make_signs()
    if FORCE or not os.path.exists(os.path.join(ROOT, 'textures', 'awning2_red_nor.jpg')):
        make_awnings()
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import decor_textures, paving_textures
    import world_textures, detail_textures, foliage, make_trees, tree_pictures, tree_views, shop_textures

    if FORCE or not os.path.exists(os.path.join(GEN, 'pane_7_lit.jpg')):
        decor_textures.make_all(ROOT)
    if FORCE or not os.path.exists(os.path.join(GEN, 'stain_2.png')):
        paving_textures.make_all(ROOT)
    world_textures.make_all(ROOT, FORCE)
    detail_textures.make_all(ROOT, FORCE)
    foliage.make(ROOT, FORCE)
    make_trees.make(FORCE)
    tree_pictures.make(FORCE)
    tree_views.make(FORCE)
    import wear_textures

    done = os.path.join(GEN, 'wear_drift.png')
    if FORCE or not os.path.exists(done) or os.path.getmtime(done) < os.path.getmtime(wear_textures.__file__):
        wear_textures.make_all(ROOT, sprites('island_tree_02'))
    shop_textures.make_all()
    make_low()
