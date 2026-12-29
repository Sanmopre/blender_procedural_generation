"""Pictures that only airports need (numpy, pillow): pavement of aprons, worn paint, tyre marks, skins of aircraft, screens and
signs, halls seen through glass. All drawn here, nothing downloaded. Called by scripts/airport.py; writes textures/air_*.jpg and
textures/generated/air_*.{jpg,png}. `python scripts/airport_textures.py --tileset <tileset repository>/assets/textures/airport` writes the
set for runways and taxiways there.

The pavements are squares of TILE metres (4 x 4 slabs). They look the same from every side at their edges, so the ground can turn and
mirror each square and no repeat shows (blender/airport_build.py, ground()).

The airlines are invented.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from detail_textures import noise, normal, step, srgb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, 'textures'); GEN = os.path.join(TEX, 'generated')
TILE, S = 30.0, 2048
# name, body, lower body or None, tail, accent, letters (linear-ish sRGB 0-255)
AIRLINES = [('VENTALIA', (244, 245, 246), None, (12, 74, 130), (242, 146, 28), (12, 74, 130)), ('marisol', (246, 246, 244), (225, 96, 62), (214, 74, 52), (250, 196, 70), (190, 58, 44)),
            ('ALBORADA', (238, 238, 234), None, (120, 24, 52), (222, 170, 72), (120, 24, 52)), ('halvard', (232, 238, 242), (26, 52, 74), (26, 52, 74), (88, 190, 196), (26, 52, 74))]


def font(size, bold=True):
    return ImageFont.load_default(size=size)


def save(a, name, q=92):
    im = a if isinstance(a, Image.Image) else Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8))
    im.save(os.path.join(TEX, name), quality=q)


def pavement(name, h, colour, rough, k):
    save(srgb(colour), f'{name}_diff.jpg'); save(np.repeat(np.clip(rough, 0, 1)[..., None], 3, -1), f'{name}_rough.jpg', 88); save(normal(h, k), f'{name}_nor.jpg', 90)


def cracks(rng, n, length, width, wob=.5, margin=.08):
    """wandering lines that keep away from the edges of the picture"""
    im = Image.new('L', (S, S), 0); d = ImageDraw.Draw(im)
    for _ in range(n):
        x, y = rng.uniform(margin, 1 - margin, 2) * S; a = rng.uniform(0, math.tau); pts = [(x, y)]
        for _ in range(int(length / 12)):
            a += rng.normal(0, wob * .35); x += 12 * math.cos(a); y += 12 * math.sin(a)
            if not (margin * S < x < (1 - margin) * S and margin * S < y < (1 - margin) * S):
                break
            pts.append((x, y))
        if len(pts) > 2:
            d.line(pts, fill=255, width=width, joint='curve')
    return np.asarray(im.filter(ImageFilter.GaussianBlur(.7)), np.float32) / 255


def concrete():
    rng = np.random.default_rng(4); n = 4; q = S // n
    slab = np.kron(rng.normal(0, 1, (n, n)), np.ones((q, q))).astype(np.float32); warm = np.kron(rng.normal(0, 1, (n, n)), np.ones((q, q))).astype(np.float32)
    x = np.arange(S); near = np.minimum(x % q, q - 1 - x % q).astype(np.float32); joint = np.minimum(near[None], near[:, None])
    jag = noise(S, 260, 260, 9, 2)
    line = 1 - step(joint + (jag - .5) * 2.2, .9, 2.3); spall = step(noise(S, 120, 120, 5, 3), .66, .80) * (1 - step(joint, 2, 9))
    broom = rng.random((S, S // 4)).repeat(4, 1)[:, :S].astype(np.float32); fine = rng.random((S, S)).astype(np.float32); big = noise(S, 5, 5, 1, 5); mid = noise(S, 34, 34, 2, 4)
    dirt = step(noise(S, 9, 9, 7, 5), .52, .78) * .5 + (1 - step(joint, 0, 34)) * .30 * noise(S, 40, 40, 11, 3); crack = cracks(rng, 9, 520, 2)
    popped = step(noise(S, 420, 420, 12, 1), .86, .93)
    v = .36 * (1 + .055 * slab + .16 * (big - .5) + .12 * (mid - .5) + .05 * (fine - .5) + .035 * (broom - .5)) * (1 - .30 * dirt) * (1 - .78 * line) * (1 - .30 * spall) * (1 - .55 * crack) * (1 - .25 * popped)
    c = np.stack([v * (1.02 + .012 * warm), v, v * (.94 - .012 * warm)], -1)
    h = .5 * mid + .10 * broom + .12 * fine - 2.2 * line - .9 * spall - .8 * crack - .4 * popped
    pavement('air_concrete', h, c, .80 + .10 * mid - .10 * dirt + .1 * line, .9)


def asphalt():
    rng = np.random.default_rng(8); fine = rng.random((S, S)).astype(np.float32); grit = np.asarray(Image.fromarray((fine * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8)), np.float32) / 255
    big, mid = noise(S, 5, 5, 21, 5), noise(S, 30, 30, 22, 4); q = S // 8; x = np.arange(S)
    seam = np.abs((x + q / 2) % q - q / 2)[None] + (noise(S, 90, 90, 25, 2) - .5) * 3; line = 1 - step(seam, .4, 1.8)
    lane = np.repeat(rng.normal(0, 1, 8), q)[None]
    seal = cracks(rng, 16, 620, 5, .7); hair = cracks(rng, 16, 420, 2, .9)
    v = .078 * (1 + .30 * (big - .5) + .20 * (mid - .5) + .75 * (grit - .5) + .05 * lane) * (1 - .35 * line) * (1 - .42 * seal) * (1 - .45 * hair)
    im = Image.new('L', (S, S), 0); d = ImageDraw.Draw(im)                # cut-out and filled places
    for _ in range(5):
        a, b = rng.uniform(.12, .8, 2) * S; d.rectangle([a, b, a + rng.uniform(80, 260), b + rng.uniform(60, 200)], fill=int(rng.uniform(120, 255)))
    patch = np.asarray(im, np.float32) / 255; edge = np.asarray(im.filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(1)), np.float32) / 255
    v = v * (1 - .22 * patch) * (1 - .5 * np.clip(edge * 2, 0, 1))
    c = np.stack([v * 1.02, v, v * .985], -1)
    pavement('air_asphalt', .9 * grit - .9 * line + .5 * seal - .7 * hair - .5 * edge, c, .90 + .08 * (mid - .5) - .32 * seal, 1.1)


def paint():
    """nearly white, worn down to the aggregate in places; the material multiplies it with its colour"""
    s = 1024; rng = np.random.default_rng(3); f = rng.random((s, s)).astype(np.float32)
    worn = step(noise(s, 60, 60, 2, 4) * .7 + f * .3, .60, .74); dirt = noise(s, 9, 9, 3, 5)
    v = .90 * (1 - .45 * worn) * (1 - .28 * step(dirt, .45, .8)) * (1 - .10 * f)
    save(srgb(np.stack([v, v * .985, v * .96], -1)), 'air_paint_diff.jpg'); save(np.repeat((.55 + .3 * worn)[..., None], 3, -1), 'air_paint_rough.jpg', 88); save(normal(-worn + .2 * f, .7), 'air_paint_nor.jpg', 90)


def decals():
    rng = np.random.default_rng(11); w, h = 256, 1024
    for k in range(3):                                                   # tyre marks: narrow bundles along the picture, fading at both ends
        a = np.zeros((h, w), np.float32); y = np.linspace(0, 1, h)[:, None]; x = np.linspace(0, 1, w)[None]
        for _ in range((5, 12, 26)[k]):
            c, s = rng.normal(.5, (.10, .13, .17)[k]), rng.uniform(.010, .035); y0, y1 = sorted(rng.uniform(-.1, 1.1, 2)); bend = rng.uniform(-.05, .05)
            a += rng.uniform(.10, .38) * np.exp(-((x - c - bend * (y - .5) ** 2) / s) ** 2) * step(y, y0, y0 + .25) * (1 - step(y, y1 - .25, y1))
        grain = noise(1024, 200, 500, 30 + k, 3)[:, :w]
        a = np.clip(a, 0, .86) * (.55 + .8 * grain) * np.sin(np.pi * np.clip(y, 0, 1)) ** .5 * step(x, 0, .12) * (1 - step(x, .88, 1))
        px = np.zeros((h, w, 4), np.uint8); px[..., :3] = (17, 17, 18); px[..., 3] = np.clip(a, 0, 1) * 255
        Image.fromarray(px).save(os.path.join(GEN, f'air_tyre_{k}.png'))
    for k in range(3):                                                   # drips under engines and gear
        s = 512; r = np.hypot(*(np.mgrid[0:s, 0:s] / s - .5)); m = noise(s, 7, 7, 40 + k, 5); spots = step(noise(s, 46, 46, 50 + k, 2), .70, .80)
        a = np.clip(step(m - r * 1.1, .12, .34) * .62 + spots * step(.46 - r, 0, .25) * .5, 0, .8) * step(.5 - r, 0, .1)
        px = np.zeros((s, s, 4), np.uint8); px[..., :3] = (26, 23, 20); px[..., 3] = a * 255
        Image.fromarray(px).save(os.path.join(GEN, f'air_oil_{k}.png'))


def tileset(out):
    """the set that the airport layer of spain_tileset_generator uses for runways and taxiways: assets/textures/airport"""
    import json, shutil
    os.makedirs(out, exist_ok=True); index = {}; concrete(); asphalt(); os.makedirs(GEN, exist_ok=True); decals(); rng = np.random.default_rng(23)
    for name in ('asphalt', 'concrete'):
        shutil.copy(os.path.join(TEX, f'air_{name}_diff.jpg'), os.path.join(out, f'{name}.jpg')); shutil.copy(os.path.join(TEX, f'air_{name}_nor.jpg'), os.path.join(out, f'{name}_n.jpg'))
        index[name] = {'file': f'airport/{name}.jpg', 'normal': f'airport/{name}_n.jpg', 'size_m': TILE}
    for a, b in [(f'air_tyre_{k}', f'tyres_{k}') for k in range(3)] + [('air_oil_0', 'oil')]:
        shutil.copy(os.path.join(GEN, f'{a}.png'), os.path.join(out, f'{b}.png')); index[b] = {'file': f'airport/{b}.png'}
    for k in range(2):                                                   # sealed cracks: poured bitumen, a little ragged
        a = np.maximum(cracks(rng, 7 + 5 * k, 1300, 11, .45, .04), cracks(rng, 5, 620, 7, .8, .06)) * (.62 + .38 * noise(S, 60, 60, 70 + k, 3)); px = np.zeros((S, S, 4), np.uint8); px[..., :3] = (24, 24, 26); px[..., 3] = np.clip(a, 0, .92) * 255
        Image.fromarray(px).resize((1024, 1024), Image.LANCZOS).save(os.path.join(out, f'seal_{k}.png')); index[f'seal_{k}'] = {'file': f'airport/seal_{k}.png'}
    with open(os.path.join(out, 'airport.json'), 'w', encoding='utf-8') as f: json.dump(index, f, indent=1)


# ---------------------------------------------------------------- aircraft
def tube_skin(name, L, D, line, W=4096, H=1024, cabin=(.155, .80), doors=(.128, .845), exits=(.40, .43), pitch=.533, cargo=(.25, .66)):
    """fuselage: x along the aircraft from the nose, y once around it, starting and ending at the keel. The right side is the first half"""
    title, body, belly, tail, acc, ink = line; im = Image.new('RGB', (W, H), body); d = ImageDraw.Draw(im, 'RGBA'); px = W / L; py = H / (math.pi * D)
    deg = lambda a: a / 360 * H                                          # height on the skin of an angle from the keel
    if belly:
        d.rectangle([0, 0, W, deg(64)], fill=belly); d.rectangle([0, H - deg(64), W, H], fill=belly)
    else:
        d.rectangle([0, 0, W, deg(38)], fill=(176, 180, 184)); d.rectangle([0, H - deg(38), W, H], fill=(176, 180, 184))
    P = [(W * .80, 0), (W * 1, 0), (W, H), (W * .80, H), (W * .77, H * .75), (W * .73, H * .5), (W * .77, H * .25)]; d.polygon(P, fill=tail)
    for i, w in enumerate((.018, .010, .006)): o = W * (.022 + .026 * i); d.line([(a - o, b) for a, b in P[3:] + P[:1]], fill=acc if i % 2 == 0 else tail, width=int(W * w))
    for side in (0, 1):                                                  # 0: right (first half), 1: left
        Y = (lambda a: deg(a)) if side == 0 else (lambda a: H - deg(a))
        layer = Image.new('RGBA', (W, H // 2), (0, 0, 0, 0)); e = ImageDraw.Draw(layer)
        x = cabin[0] * L
        while x < cabin[1] * L:                                          # windows with their frames, a shade drawn in some
            u = x * px; a = 101; y = Y(a); w, h = .115 * px, .165 * py
            d.rounded_rectangle([u - w - 3, y - h - 3, u + w + 3, y + h + 3], w * .9, fill=(206, 208, 210)); d.rounded_rectangle([u - w, y - h, u + w, y + h], w * .9, fill=(24, 29, 36))
            if (int(x / pitch) * 7919 + side * 31) % 5 < 2:
                t = .4 + .5 * ((int(x / pitch) * 104729) % 10) / 10; s0, s1 = (y - h + 1, y + h - 1); far = -1 if side else 1
                d.rounded_rectangle([u - w + 1, s1 - (s1 - s0) * t, u + w - 1, s1] if far > 0 else [u - w + 1, s0, u + w - 1, s0 + (s1 - s0) * t], w * .8, fill=(196, 194, 188))
            x += pitch
        door = lambda u, w, lo, hi, r=6: d.rounded_rectangle([u * W - w * px / 2, min(Y(lo), Y(hi)), u * W + w * px / 2, max(Y(lo), Y(hi))], r, outline=(92, 96, 102), width=3)
        for u in doors: door(u, .86, 74, 118); d.ellipse([u * W - 5, Y(100) - 7, u * W + 5, Y(100) + 7], fill=(28, 32, 38)); d.rectangle([u * W + .2 * px, Y(91) - 2, u * W + .34 * px, Y(91) + 2], fill=(90, 92, 96))
        for u in exits: door(u, .55, 88, 112)
        if side == 0:
            for u in cargo: door(u, 1.85, 34, 66)
        for u in np.linspace(.06, .97, 17): d.line([(u * W, Y(12)), (u * W, Y(178))], fill=(120, 126, 132, 70), width=2)
        for a in (30, 72, 124, 152): d.line([(W * .05, Y(a)), (W * .96, Y(a))], fill=(120, 126, 132, 55), width=2)
        size = int(1.45 * py); f = font(size); key = line[0][0]; title = '' if key == 'X' else title; tw = int(e.textlength(title, font=f)); t = Image.new('RGBA', (tw + 30, int(size * 1.35)), (0, 0, 0, 0)); ImageDraw.Draw(t).text((15, 4), title, font=f, fill=ink + (255,))
        t = t.transpose(Image.ROTATE_180) if side == 0 else t             # (seen from outside, both sides read from left to right)
        im.paste(t, (int(W * .20), int((Y(109) if side == 0 else Y(109) - t.height))), t)
        reg = Image.new('RGBA', (int(3.2 * px), int(.7 * py)), (0, 0, 0, 0)); ImageDraw.Draw(reg).text((4, 0), {'V': 'ZZ-VNT', 'm': 'ZZ-MRS', 'A': 'ZZ-ALB', 'h': 'ZZ-HLV', 'X': 'ZZ-JET'}[key], font=font(int(.5 * py)), fill=(255, 255, 255, 235))
        reg = reg.transpose(Image.ROTATE_180) if side == 0 else reg; im.paste(reg, (int(W * .885), int(Y(116) - reg.height / 2)), reg)
    a = np.asarray(im, np.float32) / 255; n = noise(1024, 60, 6, 5, 4); n = np.asarray(Image.fromarray(n).resize((W, H), Image.BICUBIC))   # grime along the airflow, more below
    low = np.abs(np.linspace(-1, 1, H))[:, None] ** 2.5; a = a * (1 - .20 * low[..., None] * n[..., None]) * (1 - .04 * n[..., None])
    Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(os.path.join(GEN, f'{name}.jpg'), quality=93)


def fin(name, line):
    s = 512; _, body, belly, tail, acc, ink = line; im = Image.new('RGB', (s, s), tail); d = ImageDraw.Draw(im); k = line[0][0]
    if k == 'V':
        for i in range(4): d.polygon([(60 + i * 95, s), (150 + i * 95, s), (310 + i * 95, 0), (250 + i * 95, 0)], fill=acc if i % 2 == 0 else (255, 255, 255))
    elif k == 'm': d.ellipse([150, 120, 390, 360], fill=acc); [d.arc([-60, 330 + i * 46, 580, 520 + i * 46], 200, 340, fill=(255, 255, 255), width=16) for i in range(3)]
    elif k == 'A': [d.pieslice([90 - i * 40, 200 - i * 40, 430 + i * 40, 540 + i * 40], 180 + i * 0, 360, outline=acc, width=14) for i in range(4)]
    else: d.polygon([(110, 420), (256, 90), (402, 420), (256, 330)], fill=acc)
    im.save(os.path.join(GEN, f'{name}.jpg'), quality=93)


# ---------------------------------------------------------------- pictures in and on buildings
def halls():
    """a bay of a departure hall behind dark glass, for windows seen from afar: 6 x 5 m"""
    for k in range(3):
        rng = np.random.default_rng(60 + k); w, h = 768, 640; im = Image.new('RGB', (w, h), (30, 36, 40)); d = ImageDraw.Draw(im)
        for y in range(h): t = y / h; c = (int(58 - 30 * t), int(66 - 32 * t), int(70 - 34 * t)); d.line([(0, y), (w, y)], fill=c)
        d.rectangle([0, 0, w, 110], fill=(70, 74, 74)); [d.line([(x, 0), (w / 2 + (x - w / 2) * .55, 110)], fill=(214, 208, 190), width=7) for x in range(-200, w + 260, 150)]
        d.rectangle([0, 235, w, 430], fill=(74, 70, 62)); d.rectangle([0, 430, w, h], fill=(44, 46, 46))
        for _ in range(5): x = rng.uniform(0, w); d.rectangle([x, 270, x + rng.uniform(70, 170), 430], fill=tuple(int(v) for v in rng.uniform((60, 60, 60), (160, 140, 120))))
        x = rng.uniform(0, 500); d.rectangle([x, 175, x + 220, 222], fill=(226, 178, 20)); d.rectangle([x + 14, 188, x + 120, 208], fill=(30, 28, 20))
        for i in range(12): x = 20 + i * 64; d.rounded_rectangle([x, 455, x + 50, 520], 8, fill=(26, 28, 32)); d.rectangle([x + 4, 520, x + 46, 532], fill=(18, 18, 20))
        for _ in range(6): x = rng.uniform(20, w - 40); y = rng.uniform(340, 380); c = tuple(int(v) for v in rng.uniform(25, 120, 3)); d.ellipse([x + 7, y, x + 25, y + 20], fill=(120, 92, 74)); d.rounded_rectangle([x, y + 20, x + 32, y + 78], 8, fill=c); d.rectangle([x + 5, y + 78, x + 27, y + 140], fill=(26, 28, 40))
        im = im.filter(ImageFilter.GaussianBlur(1.6)); a = np.asarray(im, np.float32) / 255
        lit = Image.fromarray((np.clip(a * 1.9 * np.array([1.05, 1, .88]), 0, 1) * 255).astype(np.uint8)); lit.save(os.path.join(GEN, f'air_hall_{k}_lit.jpg'), quality=90)
        sky = np.linspace(1, 0, h)[:, None, None] ** 1.5 * np.array([.20, .27, .34]) * .5
        Image.fromarray((np.clip(a * .62 + sky, 0, 1) * 255).astype(np.uint8)).save(os.path.join(GEN, f'air_hall_{k}.jpg'), quality=90)


def screens():
    rng = np.random.default_rng(77); towns = 'LISBOA PARIS ROMA LONDRES BERLIN AMSTERDAM MILAN GINEBRA BRUSELAS OPORTO VIENA DUBLIN PRAGA COPENHAGUE TENERIFE BILBAO'.split()
    for k in range(2):
        im = Image.new('RGB', (640, 360), (10, 18, 38)); d = ImageDraw.Draw(im); d.rectangle([0, 0, 640, 40], fill=(232, 178, 20)); d.text((14, 6), ('SALIDAS  DEPARTURES', 'LLEGADAS  ARRIVALS')[k], font=font(24), fill=(16, 16, 20))
        for i in range(9):
            y = 48 + i * 34; d.rectangle([0, y, 640, y + 32], fill=(16, 28, 56) if i % 2 else (12, 22, 46)); f = font(20)
            t = 7 * 60 + i * 25 + int(rng.integers(0, 20)); d.text((14, y + 4), f'{t // 60:02d}:{t % 60:02d}', font=f, fill=(250, 214, 90)); d.text((100, y + 4), str(rng.choice(towns)), font=f, fill=(240, 240, 240))
            d.text((350, y + 4), f'{rng.choice(["VT", "MS", "AB", "NV"])}{rng.integers(100, 999)}', font=f, fill=(200, 210, 230)); d.text((470, y + 4), f'{rng.choice(list("ABC"))}{rng.integers(1, 26)}', font=f, fill=(240, 240, 240)); d.ellipse([570, y + 8, 586, y + 24], fill=[(60, 200, 90), (230, 160, 30), (60, 200, 90)][int(rng.integers(0, 3))])
        im.save(os.path.join(GEN, f'air_fids_{k}.jpg'), quality=92)
    texts = [('A  1-12', '>'), ('B  11-20', '<'), ('C  21-25', '>'), ('Embarque  Gates', '^'), ('Equipajes  Baggage', '<'), ('Salida  Exit', '>'), ('Check-in', '^'), ('Taxi  Bus', '>')]
    for k, (t, a) in enumerate(texts):                                    # hanging signs, black on yellow
        im = Image.new('RGB', (1024, 192), (240, 184, 16)); d = ImageDraw.Draw(im); d.rectangle([18, 18, 174, 174], fill=(22, 22, 22)); c = (240, 184, 16)
        P = {'>': [(50, 82), (100, 82), (100, 52), (146, 96), (100, 140), (100, 110), (50, 110)], '^': [(82, 142), (82, 92), (52, 92), (96, 46), (140, 92), (110, 92), (110, 142)]}
        P['<'] = [(192 - x, y) for x, y in P['>']]; d.polygon(P[a], fill=c); d.text((210, 48), t, font=font(82), fill=(22, 22, 22)); im.save(os.path.join(GEN, f'air_way_{k}.jpg'), quality=92)


def main():
    os.makedirs(GEN, exist_ok=True)
    concrete(); asphalt(); paint(); decals(); halls(); screens()
    for i, a in enumerate(AIRLINES):
        tube_skin(f'air_skin_jet_{i}', 37.57, 3.95, a); fin(f'air_fin_{i}', a)
        if i < 2: tube_skin(f'air_skin_prop_{i}', 27.17, 2.87, a, W=3072, H=768, cabin=(.24, .80), doors=(.86,), exits=(.20,), pitch=.762, cargo=(.155,))
    plain = ('', (240, 240, 238), None, (40, 60, 92), (170, 140, 80), (40, 60, 92)); W = {'biz': (15.9, 1.85, dict(W=2048, H=512, cabin=(.30, .62), doors=(.225,), exits=(), pitch=.95, cargo=()))}
    for k, (L, D, kw) in W.items(): tube_skin(f'air_skin_{k}', L, D, ('X',) + plain[1:], **kw)


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 2 and sys.argv[1] == '--tileset': tileset(sys.argv[2])
    else: main()
