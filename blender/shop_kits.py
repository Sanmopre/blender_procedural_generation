"""Shop fronts, signs, awnings and what shops put out on the pavement (planned by scripts/shops.py and scripts/street_life.py; the rooms
behind the glass are in shop_rooms.py). Frame of every piece: +X along the wall, +Y towards the street, +Z up, y 0 = the wall."""
import math, random
import meshkit
from facade_kits import outline, P3
from shop_goods import Room, A, size

PAINT = lambda M, c: M['front'].get(c) or M['gilt'] if c != 'steel' else M['steel']
DOOR = {'es': 'ABIERTO', 'en': 'OPEN', 'de': 'OFFEN'}
VACANT = {'es': ('SE ALQUILA', 'LOCAL COMERCIAL'), 'en': ('TO LET', 'SHOP UNIT'), 'de': ('ZU VERMIETEN', 'LADENLOKAL')}


def plain(mk, M, cell, x0, x1, y0, y1, z0, z1, level=4, faces='flrtb'):
    Room(mk, M, outside=True).box(x0, x1, y0, y1, z0, z1, cell, faces=faces) if level == 4 else lit(mk, M, cell, x0, x1, y1, z0, z1, level)


def lit(mk, M, cell, x0, x1, y, z0, z1, level=0):
    """a face that glows from behind"""
    u0, v0, u1, v1 = A.uv(cell); mk.add([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], [(0, 1, 2, 3)], M['shop'][level], uvs=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)], closed=False)


def glass(mk, M, x0, x1, y, z0, z1): mk.add([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], [(0, 1, 2, 3)], M['shop_pane'], closed=False)


def sticker(mk, M, cell, x, y, z, w):
    u = A.STICKERS[cell]; h = w * u[3] / u[2]; mk.card((x + w / 2, y, z - h / 2), (x - w / 2, y, z - h / 2), (x - w / 2, y, z + h / 2), (x + w / 2, y, z + h / 2), M['shop_cut'][1], A.uv(cell, True))


# ------------------------------------------------------------------------ the front
FRAME = {   # depth of the profile, its width, metres between mullions, stall riser, height of the transom light, rows and columns of small panes in it
    'timber': (.09, .06, 1.3, .50, .42, 1, 4), 'pub': (.10, .07, .85, .82, .50, 2, 3), 'grid': (.05, .035, 1.4, .32, 0, 0, 0), 'alu': (.08, .05, 1.35, .22, .34, 0, 0),
    'stone': (.06, .045, 1.9, .45, 0, 0, 0), 'tile': (.08, .06, 1.3, .55, .38, 1, 2), 'panel': (.05, .035, 2.4, .10, 0, 0, 0), 'open': (.08, .05, 9, 0, .34, 0, 0)}


def shop_front(mk, M, w, h, st='timber', c='bottle', door=None, leaves=1, glazed=1, closed=0.0, ajar=0, back=0.0, arch=0, frame='paint', tile=1, sticks=(), band=None, lang='es', vacant=0, rec=.22, fh=.6):
    """door: (x0, x1) or none (a greengrocer open to the street). back: how far the entrance is set back. frame: 'paint' (c), 'white', 'dark' or 'wood'.
    glazed: 1 if there is a room behind (a flat picture brings its own reflections)"""
    dp, t, step, kick, light, rows, cols = FRAME[st]; f = {'white': M['frame'][0], 'dark': M['frame'][3], 'wood': M['frame'][1]}.get(frame) or PAINT(M, c); s_ = PAINT(M, c); a = w / 2; y = -rec; kick *= .72 if h < 2.2 else 1; top = h - light if light else h - t
    clad = {'stone': M['stone'], 'tile': M['dado'][tile % 6 if tile else 1]}.get(st, s_)
    if mk.lod == 2:
        for s in (-1, 1): mk.box(s * a, s * (a + .24), 0, .05, 0, h, clad if st in ('timber', 'pub', 'tile', 'stone', 'panel') else f)
        if kick > .2 and door:
            for x0, x1 in ((-a, door[0]), (door[1], a)):
                if x1 - x0 > .2: mk.box(x0, x1, 0, .04, 0, kick, clad)
        if closed: mk.box(-a, a, 0, .05, (h - .3) * (1 - closed), h, M['shutter'])
        return
    y1 = y + dp; near = mk.lod == 0
    if st != 'open': mk.sweep(P3(outline(w, h), y), [(0, 0), (-t, 0), (-t, dp), (0, dp)], f)
    spans = [(-a + t, a - t)] if not door else [q for q in ((-a + t, door[0]), (door[1], a - t)) if q[1] - q[0] > .12]
    head = h - t
    if st != 'open':
        for x0, x1 in spans:
            n = max(1, round((x1 - x0) / step)); q = (x1 - x0) / n
            for i in range(0 if x0 > -a + t + .01 else 1, n + (1 if x1 < a - t - .01 else 0)): x = x0 + q * i; mk.box(x - t / 2, x + t / 2, y, y1, 0, head, f, .005)
            if kick > .15:                                              # stall riser
                k = clad if st in ('stone', 'tile') else f; mk.box(x0, x1, y - .02, y + (dp - .02 if k is f else dp + .02), 0, kick, k); mk.box(x0, x1, y - .02, y + dp + .04, kick, kick + .05, f if st != 'stone' else M['stone'], .008)
                if st in ('timber', 'pub') and near:
                    for i in range(n): mk.box(x0 + q * i + .09, x0 + q * (i + 1) - .09, y + .05, y + dp, .10, kick - .09, f, .018)
            else: mk.box(x0, x1, y, y1, 0, kick, f)
            if st == 'grid' and near:                                   # small panes in steel
                k = max(2, round(q / .42)); m = max(3, round((head - kick) / .55))
                for i in range(n):
                    for j in range(1, k): x = x0 + q * i + q * j / k; mk.box(x - .011, x + .011, y + .012, y + .04, kick, head, f)
                for j in range(1, m): z = kick + (head - kick) * j / m; mk.box(x0, x1, y + .010, y + .038, z - .011, z + .011, f)
            if arch and near:                                           # arched heads
                for i in range(n):
                    p, e = x0 + q * i + t / 2, x0 + q * (i + 1) - t / 2; r = (e - p) / 2; g = min(r, .42); zt = top - (.03 if light else 0); k = 8
                    arc = [((p + e) / 2 + r * math.cos(math.pi * j / k), zt - g + g * math.sin(math.pi * j / k)) for j in range(k + 1)]
                    mk.prism([(e, zt + .002)] + arc[:k // 2 + 1], y + .015, y + dp - .02, f); mk.prism([(p, zt + .002)] + arc[k // 2:][::-1], y + .015, y + dp - .02, f)
            if near and glazed: glass(mk, M, x0, x1, y + .03, kick, h - t)
        if light:
            mk.box(-a + t, a - t, y, y1, top - .03, top + .03, f, .005)
            if rows and near:
                for x0, x1 in [*spans, *([door] if door else [])]:
                    n = max(1, round((x1 - x0) / (step / cols)))
                    for i in range(1, n): x = x0 + (x1 - x0) * i / n; mk.box(x - .010, x + .010, y + .02, y + .06, top, head, f)
                    for j in range(1, rows): z = top + (head - top) * j / rows; mk.box(x0, x1, y + .02, y + .058, z - .010, z + .010, f)
            if door and near and glazed: glass(mk, M, door[0], door[1], y + .03, top, head)
    # the entrance
    if door:
        d0, d1 = door; yd = y - back; zd = top - .03 if light else head
        if back:                                                        # a little lobby: glass at both sides, a soffit
            for x in (d0, d1):
                mk.box(x - t / 2, x + t / 2, yd, yd + t, 0, zd, f); mk.box(x - .02, x + .02, yd, y, 0, kick, clad if st in ('stone', 'tile') else f); mk.box(x - .02, x + .02, yd, y, zd - .05, zd, f)
                if near and glazed:
                    e = 1 if x == d0 else -1; q = [(x + .001 * e, y, kick), (x + .001 * e, yd, kick), (x + .001 * e, yd, zd), (x + .001 * e, y, zd)]; mk.add(q, [(0, 1, 2, 3) if e < 0 else (3, 2, 1, 0)], M['shop_pane'], closed=False)
            mk.box(d0, d1, yd - .01, y, zd - .04, zd, f)
            if near: mk.box((d0 + d1) / 2 - .06, (d0 + d1) / 2 + .06, (yd + y) / 2 - .06, (yd + y) / 2 + .06, zd - .055, zd - .04, M['shop_lamp'])
        g = t / 2; W = (d1 - d0 - 2 * g) / leaves; low = {'timber': .62, 'pub': .85, 'grid': .32, 'tile': .5}.get(st, .12); zt = zd - (.045 if back else .005)
        for k in range(leaves):
            hinge = -1 if leaves == 2 and k == 0 or leaves == 1 and abs(d0 + a) < abs(d1 - a) else 1      # at the side of the wall
            L = meshkit.Mesh(mk.lod); b = min(.08, .05 + dp * .3) if st not in ('panel', 'stone', 'grid') else .05; e = .006
            for p, q, z0, z1 in ((e, b, .01, zt), (W - b, W - e, .01, zt), (b, W - b, .01, low), (b, W - b, zt - b, zt)): L.box(p, q, 0, .05, z0, z1, f, .005)
            if st in ('timber', 'pub', 'tile') and near: L.box(b + .05, W - b - .05, .045, .062, .10, low - .07, f, .014)
            if st == 'pub' and near:
                for z in (low + (zt - b - low) * .5,): L.box(b, W - b, .008, .045, z - .012, z + .012, f)
                L.box(W / 2 - .012, W / 2 + .012, .008, .045, low, zt - b, f)
            hm = M['gilt'] if st in ('timber', 'pub', 'tile') else M['steel']; hx = W - b * .5
            if near:
                if closed: pass
                elif st in ('panel', 'stone', 'grid'): L.tube([(hx, .05, .7), (hx, .11, .7), (hx, .11, 1.75), (hx, .05, 1.75)], .014, hm, 8)
                else: L.tube([(hx, .05, 1.0), (hx, .10, 1.0), (hx, .10, 1.25), (hx, .05, 1.25)], .012, hm, 6); L.box(hx - .02, hx + .02, .05, .054, .92, 1.33, hm)
                if glazed: L.add([(W - b, .02, low), (b, .02, low), (b, .02, zt - b), (W - b, .02, zt - b)], [(0, 1, 2, 3)], M['shop_pane'], closed=False)
            turn = (1.15 if ajar else 0) if k == 0 else 0
            if hinge < 0: mk.merge(L, (d0 + g, yd + .012, 0), -turn)
            else:                                                       # the same leaf, mirrored
                R = meshkit.Mesh(mk.lod); R.v = [(-p[0], p[1], p[2]) for p in L.v]; R.f = [tuple(reversed(q)) for q in L.f]; R.m, R.s = L.m, L.s; R.uv = [u and u[::-1] for u in L.uv]; R.n = L.n; mk.merge(R, (d1 - g, yd + .012, 0), turn)
        if near and glazed and not ajar:                                # the paper with the hours and the sign that says open
            x = (d0 + d1) / 2 + (W / 2 if leaves == 2 else 0); sticker(mk, M, f'hours_{lang}', x, yd + .042, 1.42, .17)
        elif near and spans:
            x0, x1 = max(spans, key=lambda q: q[1] - q[0]); x = x1 - .2 if x1 < a - .2 else x0 + .2; sticker(mk, M, f'hours_{lang}', x, y + .036, 1.45, .17)
    if near and st != 'open' and spans:
        big = max(spans, key=lambda q: q[1] - q[0]); X = (big[0] + big[1]) / 2; B = big[1] - big[0]
        if band is not None:
            n = max(1, round(B / 1.1))
            for i in range(n): sticker(mk, M, f'band_{band}', big[0] + B * (i + .5) / n, y + .034, kick + (h - kick) * .33, B / n)
        for i, k in enumerate(sticks): sticker(mk, M, f'glass_{lang}_{k}', X + B * (-.2 if i else .12) * (1 if len(sticks) > 1 else 0), y + .036, 1.55 + .42 * i if not vacant else 1.5, min(.95, B * .6))
        if vacant: mk.box(X - .45, X + .45, y + .036, y + .04, 1.2, 1.75, M['front']['red']); mk.text(VACANT[lang][0], .17, M['letters'], X, y + .04, 1.55, .002, .82, 'bebas-neue'); mk.text(VACANT[lang][1], .09, M['letters'], X, y + .04, 1.33, .002, .8, 'montserrat')
    # shutter box, shutter
    m = M['shutter']
    if st in ('alu', 'open') or closed: mk.box(-a + .01, a - .01, y + dp + .01, -.012, h - .32, h - .005, m if closed or st == 'alu' else f, .01)
    if closed:
        H = (h - .3) * closed; k = max(1, round(H / .09)); y2 = y + dp + .035
        if near:
            for i in range(k): z0 = h - .3 - H + H * i / k; mk.prism([(y2, z0), (y2 + .025, z0 + H / k * .3), (y2 + .025, z0 + H / k * .7), (y2, z0 + H / k)], -a + .03, a - .03, m, 'yz')
        else: mk.box(-a + .03, a - .03, y2, y2 + .015, h - .3 - H, h - .3, m)
        mk.box(-a + .03, a - .03, y2 - .015, y2 + .045, h - .33 - H, h - .28 - H, M['alu_dark'])
    # what frames the opening on the wall
    if st in ('timber', 'pub'):
        for s in (-1, 1):
            x = s * (a + .13); mk.box(x - .12, x + .12, -.02, .07, 0, h + .02, f, .008); mk.box(x - .145, x + .145, -.02, .11, 0, .34, f, .015); mk.box(x - .145, x + .145, -.02, .12, h - .20, h + .02, f, .02)
            if near and st == 'timber': mk.box(x - .075, x + .075, .06, .085, .45, h - .32, f, .012)
            elif near:
                for i in (-1, 0, 1): mk.box(x + i * .06 - .017, x + i * .06 + .017, .06, .088, .42, h - .28, f, .008)
    elif st == 'tile':
        for s in (-1, 1): mk.box(s * a, s * (a + .22), -.02, .035, 0, h + .02, clad); mk.box(s * (a + .22), s * (a + .245), -.02, .05, 0, h + .02, M['stone'])
    elif st == 'stone':
        for s in (-1, 1): mk.box(s * a, s * (a + .20), -.02, .06, 0, h, M['stone'], .012)
        mk.box(-a - .20, a + .20, -.02, .06, h, h + .05, M['stone'], .01)
    elif st == 'panel':
        for s in (-1, 1): mk.box(s * a, s * (a + .27), -.02, .045, 0, h, s_, .004)
    elif st == 'grid':
        for s in (-1, 1): mk.box(s * a, s * (a + .08), -.02, .03, 0, h + .02, f)


# ------------------------------------------------------------------------ signs
SCRIPT = ('lobster', 'pacifico', 'great-vibes', 'yellowtail')


def ink(M, c): return M['neon'][c[5:]] if c.startswith('neon_') else M['gilt'] if c == 'gold' else M['letters'] if c == 'white' else M['steel'] if c == 'steel' else M['front'][c]


def shop_sign(mk, M, w, h, fh=.6, st='board', text='BAR', sub=None, font='playfair-display', font2='montserrat', c='bottle', tc='gold', lamp=None, x=0.0, space=1.0):
    """the band over the opening, from z = h (its top) to h + fh. x: its middle, for shops that take two bays"""
    a = w / 2; near = mk.lod == 0; z0, z1 = h + .03, h + fh; bd = PAINT(M, c); y = .08; F = fh - .05
    if mk.lod == 2:
        if st in ('letters', 'painted'): return
        mk.box(x - a, x + a, 0, .06, z0, z1, bd if st != 'tile' else M['cornice'] if 'cornice' in M else bd); return
    if st == 'board':                                                   # a painted fascia under a small cornice
        k = min(.16, fh * .24); z1 -= k; mk.box(x - a, x + a, -.02, y, z0 - .01, z1, bd, .01); mk.prism([(-.02, z1), (y + .01, z1), (y + .04, z1 + k * .3), (y + .10, z1 + k * .55), (y + .10, z1 + k * .75), (-.02, z1 + k)], x - a - .05, x + a + .05, bd, 'yz'); F -= k
        if near:
            for q0, q1, e0, e1 in ((x - a + .05, x + a - .05, z0 + .035, z0 + .05), (x - a + .05, x + a - .05, z1 - .05, z1 - .035)): mk.box(q0, q1, y, y + .006, e0, e1, ink(M, tc) if tc in ('gold', 'white', 'cream') else bd)
    elif st == 'light':                                                 # a box with a face lit from inside
        y = .16; mk.box(x - a, x + a, -.02, y - .005, z0, z1, M['alu'] if 'alu' in M else M['steel'], .008); lit(mk, M, 'c_' + c, x - a + .02, x + a - .02, y, z0 + .02, z1 - .02)
    elif st == 'panel': y = .055; mk.box(x - a, x + a, -.02, y, h, z1, bd, .004)
    elif st == 'glassgold': mk.box(x - a, x + a, -.02, .05, z0, z1, M['front']['black']); y = .05; [mk.box(x - a, x + a, .03, .065, q, q + .025, M['gilt']) for q in (z0, z1 - .025)]
    elif st == 'slab': y = .06; mk.box(x - a, x + a, -.02, y, z0, z1, M['stone'], .012)
    elif st == 'tile':
        y = .04; plain(mk, M, 'c_white', x - a, x + a, -.02, y, z0, z1)
        for q0, q1, e0, e1 in ((x - a, x + a, z0, z0 + .045), (x - a, x + a, z1 - .045, z1), (x - a, x - a + .045, z0, z1), (x + a - .045, x + a, z0, z1)): plain(mk, M, 'c_' + (c if 'c_' + c in A.DRAWN else 'blue'), q0, q1, .0, y + .008, e0, e1)
    elif st == 'neon':
        y = .05; mk.box(x - a, x + a, -.02, y, z0, z1, M['front']['black'], .01)
        if near: q = .035; mk.tube([(x - a + q, y + .02, z0 + q), (x + a - q, y + .02, z0 + q), (x + a - q, y + .02, z1 - q), (x - a + q, y + .02, z1 - q)], .010, ink(M, tc), 5, closed=True)
    else: y = .03 if st == 'letters' else .0                            # straight on the wall
    zm = (z0 + z1) / 2; m = ink(M, tc); dep = {'painted': .006, 'letters': .035, 'neon': .02, 'tile': .004, 'light': .012, 'slab': .008}.get(st, .022)
    script = font in SCRIPT; big = min(.62, F * (.60 if sub else .74)) * (1.12 if script else 1)
    mk.text(text, big, m, x, y, zm + (F * .15 if sub else 0), dep, 2 * a * .88, font, space)
    if sub and near: mk.text(sub, F * .20, m if st != 'neon' else M['letters'], x, y, zm - F * .31, min(dep, .010), 2 * a * .82, font2, 1.08)
    if near and st == 'letters':
        for s in (-.3, .3): mk.box(x + s * a - .006, x + s * a + .006, 0, y, zm, zm + .012, M['steel'])
    if lamp and near:
        n = max(2, round(w / 1.3))
        for i in range(n):
            q = x - a + w * (i + .5) / n; z = h + fh + .02
            if lamp == 'swan':
                mk.tube([(q, 0, z), (q, .16, z + .13), (q, .32, z + .14), (q, .42, z + .04)], .010, M['iron'], 6); mk.lathe([(.075, -.05), (.05, .0), (.02, .03), (.012, .05)], q, .43, M['iron'], 10, z=z); mk.lathe([(.02, -.07), (.032, -.045), (.02, -.02)], q, .43, M['bulb'], 8, z=z)
            elif lamp == 'spot': mk.box(q - .012, q + .012, 0, .34, z - .01, z + .014, M['alu_dark']); mk.box(q - .06, q + .06, .30, .38, z - .05, z + .014, M['alu_dark'], .008); mk.box(q - .05, q + .05, .31, .37, z - .054, z - .05, M['bulb'])
        if lamp == 'strip': z = h + fh + .03; mk.box(x - a * .9, x + a * .9, .16, .20, z, z + .035, M['alu_dark']); mk.box(x - a * .89, x + a * .89, .165, .195, z - .006, z, M['neon']['warm']); mk.box(x - .1, x + .1, .16, .20, z - .010, z - .007, M['shop_bulb']); [mk.box(x + s * a * .8 - .01, x + s * a * .8 + .01, 0, .17, z + .01, z + .03, M['alu_dark']) for s in (-1, 1)]


def _ring(cx, cz, r, n=12, a0=0.0, a1=math.tau, sx=1.0): return [(cx + r * sx * math.cos(a0 + (a1 - a0) * i / n), cz + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + (a1 - a0 < math.tau - .01))]


def _bar(x0, z0, x1, z1, t):
    l = math.hypot(x1 - x0, z1 - z0); n = (-(z1 - z0) / l * t / 2, (x1 - x0) / l * t / 2); return [(x0 + n[0], z0 + n[1]), (x1 + n[0], z1 + n[1]), (x1 - n[0], z1 - n[1]), (x0 - n[0], z0 - n[1])]


ICONS = {   # outlines in a square of -1 ... 1
    'cup': [[(-.6, .3), (-.5, -.4), (-.25, -.55), (.15, -.55), (.4, -.4), (.5, .3)], _bar(.45, .2, .8, .1, .12), _bar(.8, .14, .74, -.18, .12), _bar(.76, -.15, .42, -.25, .12), _bar(-.8, -.68, .7, -.68, .10), _bar(-.25, .45, -.15, .85, .08), _bar(.1, .45, .2, .85, .08)],
    'glass': [[(-.5, .85), (-.45, .3), (-.2, .02), (.2, .02), (.45, .3), (.5, .85)], _bar(0, .05, 0, -.7, .10), _bar(-.4, -.74, .4, -.74, .11)],
    'scissors': [_bar(-.55, -.35, .5, .85, .15), _bar(.55, -.35, -.5, .85, .15), _ring(-.55, -.55, .30, 12), _ring(.55, -.55, .30, 12)],
    'spectacles': [_ring(-.48, 0, .40, 14), _ring(.48, 0, .40, 14), _bar(-.15, .12, .15, .12, .10), _bar(-.95, .3, -.82, .12, .09), _bar(.95, .3, .82, .12, .09)],
    'boot': [[(-.35, .85), (.2, .85), (.2, -.1), (.75, -.35), (.8, -.65), (-.4, -.65)], [(-.4, -.72), (.8, -.72), (.8, -.80), (-.08, -.80), (-.08, -.9), (-.4, -.9)]],
    'key': [_ring(-.55, 0, .36, 14), _bar(-.25, 0, .85, 0, .16), _bar(.55, -.05, .55, -.42, .13), _bar(.78, -.05, .78, -.34, .13)],
    'fish': [[(-.85, 0), (-.5, .3), (0, .42), (.45, .15), (.85, .42), (.72, 0), (.85, -.42), (.45, -.15), (0, -.42), (-.5, -.3)]],
    'book': [[(-.03, .5), (-.85, .62), (-.85, -.5), (-.03, -.62)], [(.03, .5), (.85, .62), (.85, -.5), (.03, -.62)]],
    'flower': [*[_ring(.5 * math.cos(i * math.tau / 6), .5 * math.sin(i * math.tau / 6) + .1, .27, 10) for i in range(6)], _ring(0, .1, .22, 10)],
    'cone': [[(-.42, .05), (.42, .05), (0, -.9)], _ring(0, .15, .46, 14, 0, math.pi), _ring(0, .52, .32, 12)],
    'loaf': [[(-.85, -.3), (-.9, .05), (-.6, .32), (0, .42), (.6, .32), (.9, .05), (.85, -.3)]],
    'pig': [_ring(0, .05, .5, 14, 0, math.tau, 1.35), _ring(-.72, .15, .26, 10), _bar(-.4, -.3, -.4, -.75, .16), _bar(.4, -.3, .4, -.75, .16), _bar(.62, .2, .85, .4, .07)],
    'grapes': [*[_ring(x, z, .19, 9) for x, z in ((-.4, .3), (0, .3), (.4, .3), (-.2, -.05), (.2, -.05), (0, -.4))], [(-.05, .5), (.05, .5), (.35, .85), (.05, .75)]],
    'dress': [[(-.25, .85), (-.12, .7), (.12, .7), (.25, .85), (.3, .4), (.18, .1), (.6, -.8), (-.6, -.8), (-.18, .1), (-.3, .4)]],
    'ring': [_ring(0, -.2, .52, 16), [(-.28, .38), (.28, .38), (.45, .62), (.25, .85), (-.25, .85), (-.45, .62)]],
    'note': [_ring(-.4, -.5, .25, 12), _ring(.45, -.35, .25, 12), _bar(-.2, -.5, -.2, .7, .10), _bar(.65, -.35, .65, .85, .10), _bar(-.24, .65, .69, .82, .20)],
    'hammer': [_bar(0, -.85, 0, .4, .18), [(-.55, .35), (-.55, .75), (.3, .75), (.75, .5), (.3, .38)]],
    'spool': [_bar(-.45, .7, .45, .7, .18), _bar(-.45, -.7, .45, -.7, .18), [(-.3, .55), (.3, .55), (.3, -.55), (-.3, -.55)]],
    'leaf': [_bar(0, -.85, 0, .2, .09), [(0, .85), (.4, .4), (.3, -.1), (0, -.35), (-.3, -.1), (-.4, .4)]]}
HOLES = {'scissors': [(-.55, -.55, .17), (.55, -.55, .17)], 'spectacles': [(-.48, 0, .29), (.48, 0, .29)], 'key': [(-.55, 0, .20)], 'ring': [(0, -.2, .38)]}


def icon(mk, m, ground, name, x, y, z, s, dep=.010):
    for p in ICONS[name]: mk.prism([(x - a * s, z + b * s) for a, b in p], y, y + dep, m)
    for a, b, r in HOLES.get(name, ()): mk.prism([(x - a * s + r * s * p, z + b * s + r * s * q) for p, q in _ring(0, 0, 1, 12)], y + dep, y + dep + .002, ground)


def shop_blade(mk, M, st='round', text=None, pic=None, font='playfair-display', c='bottle', tc='gold', good=None, s=1.0):
    """what hangs at right angles to the wall, z 0 = its middle. st: round, oval, rect, shield, box (lit), neon (letters above each other), pole (barber), good (a thing, far too large)"""
    if mk.lod == 2: return
    bd, m, iron = PAINT(M, c), ink(M, tc), M['iron']; near = mk.lod == 0

    def both(draw):                                                     # the same on both faces
        for q in (-1, 1): t = meshkit.Mesh(mk.lod); draw(t); mk.merge(t, (0, .47, 0), -q * math.pi / 2)
    if st == 'pole':
        mk.box(-.05, .05, 0, .03, -.45, .45, M['steel']); [mk.box(-.012, .012, 0, .16, q - .012, q + .012, M['steel']) for q in (-.33, .33)]; mk.lathe([(.05, -.44), (.085, -.38), (.085, -.33), (.07, -.32), (.07, -.30)], 0, .16, M['steel'], 14); mk.lathe([(.07, .30), (.07, .32), (.085, .33), (.085, .38), (.05, .45), (.02, .47)], 0, .16, M['steel'], 14)
        n, k = 12, 10 if near else 5                                     # the stripes wind around it
        for i in range(k):
            for j in range(n):
                P = lambda a, b: (.066 * math.cos(b * math.tau / n), .16 + .066 * math.sin(b * math.tau / n), -.30 + .6 * a / k); cell = ('c_red', 'c_white', 'c_blue', 'c_white')[(i + j // 1) % 12 // 3]; u = A.uv(cell); q = ((u[0] + u[2]) / 2, (u[1] + u[3]) / 2)
                mk.add([P(i, j), P(i, j + 1), P(i + 1, j + 1), P(i + 1, j)], [(0, 1, 2, 3)], M['shop'][1], uvs=[q] * 4, smooth=True, closed=False)
        return
    if st == 'neon':
        t = text[:7]; H = .23 * len(t) + .12; mk.box(-.07, .07, .16, .50, -H / 2, H / 2, M['front']['black'], .015); [mk.box(-.012, .012, 0, .17, q - .012, q + .012, M['steel']) for q in (-H * .35, H * .35)]
        for e in (-1, 1): q = meshkit.Mesh(mk.lod); [q.text(k, .24, m, 0, .07, H / 2 - .06 - .23 * (i + .5), .02, .26, font) for i, k in enumerate(t)]; mk.merge(q, (0, .33, 0), -e * math.pi / 2)
        return
    if st == 'box':
        mk.box(-.08, .08, .14, .82, -.26, .26, M['alu_dark'], .01); [mk.box(-.012, .012, 0, .15, q - .012, q + .012, M['alu_dark']) for q in (-.15, .15)]
        both(lambda t: (lit(t, M, 'c_' + c, -.32, .32, .081, -.24, .24), icon(t, m, bd, pic, 0, .081, .06 if text else 0, .13 if text else .20), text and t.text(text, .11, m, 0, .081, -.16, .004, .58, font)) if pic else (lit(t, M, 'c_' + c, -.32, .32, .081, -.24, .24), t.text(text, .19, m, 0, .081, 0, .006, .58, font)))
        return
    # an iron arm with a scroll
    mk.tube([(0, 0, .36), (0, .86, .36)], .012, iron, 6); mk.box(-.03, .03, 0, .015, .08, .44, iron)
    if near: mk.tube([(0, 0, .10)] + [(0, .06 + .30 * (1 - math.cos(q * .32)), .12 + .22 * math.sin(q * .314)) for q in range(1, 6)], .008, iron, 6); mk.tube([(0, .86 + .035 * math.cos(q), .36 + .035 * math.sin(q) + .035) for q in [i * .7 for i in range(9)]], .007, iron, 5)
    for y in (.27, .67): mk.tube([(0, y, .24), (0, y, .36)], .005, iron, 4)
    if st == 'good':
        R = Room(mk, M, outside=True); a, b, H = size(good); k = .52 / max(a, b, H) * s; R.good(good, 0, .47, .20 - H * k, math.pi / 2 if a > b else 0, k); mk.tube([(0, .27, .24), (0, .67, .24)], .006, iron, 4); mk.tube([(0, .47, .24), (0, .47, .18)], .006, iron, 4); return
    sh = {'round': _ring(0, -.04, .29, 24), 'oval': _ring(0, -.02, .25, 24, 0, math.tau, 1.42), 'rect': [(-.33, -.26), (.33, -.26), (.33, .24), (-.33, .24)],
          'shield': [(-.27, .24), (.27, .24), (.27, -.05)] + [(.27 * math.cos(q * .314), -.05 - .27 * math.sin(q * .314)) for q in range(1, 5)] + [(-.27, -.05)]}[st]
    mk.prism([(y + .47, z) for y, z in sh], -.02, .02, m if near else bd, 'yz')
    if near: mk.prism([(y * .93 + .47, z * .93 - .002) for y, z in sh], -.024, .024, bd, 'yz')
    both(lambda t: (pic and icon(t, m, bd, pic, 0, .024, -.02 if not text else .05, .17 if not text else .12), text and t.text(text, .14 if not pic else .085, m, 0, .024, -.03 if not pic else -.14, .006, .5 if st != 'round' else .46, font)))


# ------------------------------------------------------------------------ awnings
def shop_awning(mk, M, w, d=1.2, drop=.55, st='slope', c='green', c2=None, text=None, font='montserrat', edge='scallop'):
    """slope: sun blind on folding arms; box: fixed, closed at the sides; dome: a ribbed half dome. c, c2: colours of the stripes"""
    a = w / 2; n = max(4, 2 * round(w / .44) + 1) if c2 else max(1, round(w / .9)); cell = lambda i: 'c_' + (c2 if c2 and i % 2 else c); near = mk.lod == 0; m = M['shop'][4]

    def face(ps, k):                                                    # seen from both sides
        u = A.uv(k); q = ((u[0] + u[2]) / 2, (u[1] + u[3]) / 2); n = meshkit.unit(meshkit.cross(meshkit.sub(ps[1], ps[0]), meshkit.sub(ps[-1], ps[0]))); e = .003
        mk.add([tuple(p[i] + n[i] * e for i in range(3)) for p in ps], [tuple(range(len(ps)))], m, uvs=[q] * len(ps), closed=False); mk.add([tuple(p[i] - n[i] * e for i in range(3)) for p in ps], [tuple(reversed(range(len(ps))))], m, uvs=[q] * len(ps), closed=False)
    if mk.lod == 2:
        for i in range(n if c2 else 1): e = lambda j: a - 2 * a * j / (n if c2 else 1); face([(e(i), .05, 0), (e(i + 1), .05, 0), (e(i + 1), d, -drop), (e(i), d, -drop)], cell(i))
        return
    if st == 'dome':
        k, g = 5 if near else 3, 12 if near else 6
        P = lambda i, j: (a * math.cos(math.pi * i / g) * (1 if j < k else 1), .03 + d * math.sin(math.pi * i / g) ** .8 * math.sin(math.pi / 2 * j / k), -drop * (1 - math.cos(math.pi / 2 * j / k)) ** 1.0)
        for i in range(g):
            for j in range(k): face([P(i, j), P(i + 1, j), P(i + 1, j + 1), P(i, j + 1)], cell(i))
            p, q = P(i, k), P(i + 1, k); face([p, q, (q[0], q[1], q[2] - .18), (p[0], p[1], p[2] - .18)], cell(i))
        for i in range(0, g + 1, 2): mk.tube([(p[0], p[1] - .006, p[2] - .006) for p in [P(i, j) for j in range(k + 1)]], .008, M['alu_dark'], 4)
        return
    k = 8 if near and st == 'slope' else 1 if st == 'box' else 3; Y = lambda j: .05 + (d - .05) * j / k; Z = lambda j: -drop * j / k - (.05 * math.sin(math.pi * j / k) if st == 'slope' else 0)
    for i in range(n):
        x0, x1 = a - 2 * a * i / n, a - 2 * a * (i + 1) / n
        for j in range(k): face([(x0, Y(j), Z(j)), (x1, Y(j), Z(j)), (x1, Y(j + 1), Z(j + 1)), (x0, Y(j + 1), Z(j + 1))], cell(i))
        b = max(1, round((x0 - x1) / .22)); q = (x0 - x1) / b
        for e in range(b):                                              # valance
            p0, p1 = x0 - q * e, x0 - q * (e + 1); xm = (p0 + p1) / 2; H = .20
            low = [(p1, d, -drop - H), (p0, d, -drop - H)] if edge == 'straight' or not near else [(xm + q / 2 * math.cos(t), d, -drop - H * .72 - .07 * math.sin(t)) for t in [math.pi * (1 - o / 6) for o in range(7)]] if edge == 'scallop' else [(p1, d, -drop - H * .7), (xm, d, -drop - H * 1.15), (p0, d, -drop - H * .7)]
            face([(p0, d, -drop), (p1, d, -drop), *low], cell(i) if c2 else cell(0))
    if st == 'box':
        for s in (-1, 1): face([(s * a, .05, 0), (s * a, d, -drop), (s * a, d, -drop - .2), (s * a, .05, -drop - .2)], cell(0))
        for s in (-1, 1): mk.tube([(s * (a - .02), .03, -drop - .17), (s * (a - .02), d - .02, -drop - .17)], .010, M['alu_dark'], 4)
    else:
        for s in (-1, 1): x = s * (a - .08); mk.tube([(x, .05, -.08), (x - s * .12, (d + .05) / 2, -drop * .5 - .16), (x, d - .02, -drop - .02)], .013, M['alu_dark'], 6)
        mk.box(-a - .03, a + .03, 0, .11, -.02, .10, M['ac'], .02)
    mk.box(-a - .01, a + .01, d - .028, d - .004, -drop - .025, -drop + .005, M['alu_dark'])
    if text and near: mk.text(text, .15, M['letters'] if c not in ('white', 'cream', 'sand', 'yellow') else M['front']['navy'], 0, d + .010, -drop - .095, .004, w * .8, 'montserrat' if font in SCRIPT else font, 1.1)      # (thin joined letters break up at this size)


def hanging_basket(mk, M, seed=0):
    """flowers in a basket on a bracket, z 0 = the bracket"""
    if mk.lod == 2: return
    r = random.Random(seed); R = Room(mk, M, seed=seed, outside=True); mk.tube([(0, 0, 0), (0, .36, .03)], .010, M['iron'], 5); mk.tube([(0, 0, -.16), (0, .20, .015)], .007, M['iron'], 4)
    for k in range(3): q = k * 2.1; mk.tube([(0, .34, .02), (.15 * math.cos(q), .34 + .15 * math.sin(q), -.36)], .003, M['iron'], 3)
    R.turned([(.05, -.50), (.13, -.44), (.17, -.35)], 0, .34, 0, 'c_choc', 10, 'c_leaf'); names = [k for k in A.STICKERS if k.split('_')[0] in ('rose', 'daisy', 'tulip')]; c = r.choice(names)
    for k in range(6): q = k * 1.05; R.flowers(.09 * math.cos(q), .34 + .09 * math.sin(q), -.40, .30, .27, c if k % 3 else r.choice(names), q, 1)
    for k in range(5): q = k * 1.26; mk.card(*[(.17 * math.cos(q) + e * .11 * math.sin(q), .34 + .17 * math.sin(q) - e * .11 * math.cos(q), z) for e, z in ((-1, -.34), (1, -.34), (1, -.62), (-1, -.62))], M['shop_cut'][1], A.uv(f'green_{r.randrange(6)}', True))


# ------------------------------------------------------------------------ on the pavement. Origin: middle of the side at the wall
def shop_stand(mk, M, kind, seed=0, lang='es', w=1.4):
    if mk.lod == 2 and not mk.mid: return
    R = Room(mk, M, h=2.4, seed=seed, outside=True); r = R.rnd; a = w / 2; wood = r.choice(['m_pine', 'm_oak', 'm_walnut', 'm_painted']); col = 'c_' + r.choice(['green', 'navy', 'red', 'teal', 'mustard', 'white', 'wine'])
    if kind == 'flowers':                                               # buckets on steps
        for i, z in enumerate((.02, .26, .52)):
            y = .84 - .28 * i
            if i: R.box(-a, a, y - .27, y, 0, z, wood)
            R.fill(-a, a, y - .01, z, .56, .27, ['bouquet', 'bouquet', 'bouquet', 'plant'], gap=.004)
    elif kind == 'pots':
        R.box(-a, a, .06, .30, 0, .28, wood); R.fill(-a, a, .29, .28, .44, .22, ['plant', 'plant', 'bouquet'], gap=.02); R.fill(-a, a, .60, .02, .42, .26, ['plant', 'plant', 'good:clay_pot', 'bouquet', 'good:watering_can'], gap=.03)
    elif kind == 'fruit':
        for i, z in enumerate((.32, .56, .80)):
            y = .98 - .32 * i; R.box(-a, a, y - .31, y, 0, z, wood); R.fill(-a, a, y - .005, z, .2, .305, ['fruit'], gap=.004)
        for x in (-a + .02, a - .02): R.rod([(x, .06, 0), (x, .06, 1.35)], .012, 'steel')
        R.rod([(-a + .02, .06, 1.33), (a - .02, .06, 1.33)], .010, 'steel'); [R.good('bananas', -a + .3 + i * .45, .16, 1.10, r.uniform(0, 6), 1.1) for i in range(int((w - .3) / .45))]
    elif kind == 'books':                                               # a barrow
        for x in (-a + .22, a - .22):
            for y in (.10, .50): mk.lathe([(.10, -.018), (.10, .018)], x, y, M['tyre'] if 'tyre' in M else M['iron'], 14, z=.10, axis='y')
        for x in (-a + .05, a - .05): R.box(x - .02, x + .02, .08, .54, .10, .98, wood, faces='flrtk')
        for z, y in ((.32, .54), (.72, .46)): R.box(-a + .05, a - .05, .08, y, z - .03, z, wood); R.box(-a + .05, a - .05, y - .015, y, z, z + .09, wood, faces='ftk'); R.fill(-a + .08, a - .08, y - .03, z, .30, .3, ['books', 'books', 'cover'], gap=.004)
    elif kind == 'clothes':
        R.rail(-a + .08, a - .08, .30, 1.50); [R.box(x - .02, x + .02, .06, .54, 0, .04, 'c_steel') for x in (-a + .08, a - .08)]
    elif kind == 'cards':                                               # turning rack
        R.rod([(0, .34, .03), (0, .34, 1.72)], .016, 'steel'); R.turned([(.24, -.06), (.24, .03), (.03, .06)], 0, .34, 0, 'c_coal', 12)
        for k in range(4):
            q = k * math.pi / 2 + .5; t = meshkit.Mesh(mk.lod); T = Room(t, M, seed=seed * 4 + k, outside=True)
            for z in (.62, .90, 1.18, 1.46): T.fill(-.17, .17, .19, z, .25, .10, ['cover', 'mag', 'home'], gap=.012); T.box(-.17, .17, .10, .20, z - .012, z, 'c_steel', faces='ftb')
            mk.merge(t, (0, .34, 0), q)
    elif kind == 'table':                                               # souvenirs, hats, bags on a cloth
        R.box(-a, a, .06, .62, .0, .72, f'cloth_{r.randrange(18)}'); R.fill(-a, a, .60, .72, .34, .27, ['good:hat', 'bag', 'good:plate_carved', 'cups', 'plush', 'good:basket_flat'], gap=.03); R.box(-a, a, .06, .32, .72, .92, wood); R.fill(-a, a, .31, .92, .42, .25, ['bag', 'plush', 'good:vase_4*.7', 'cover', 'folded', 'good:elephant'], gap=.02)
    elif kind == 'tools':
        R.good('broom', -a + .22, .30, 0, 0, 1); R.good('ladder', a - .35, .34, 0, math.pi / 2, .80); R.fill(-a + .46, a - .66, .62, .0, .5, .46, ['good:bucket_wood', 'good:watering_can', 'good:toolbox', 'paint'], gap=.05); R.fill(-a + .46, a - .66, .20, .0, .75, .20, ['paint', 'paint'], gap=.02)
    elif kind == 'board':                                               # an A-board, read from both ways along the street
        c = r.choice([f'menu_{r.randrange(4)}', f'menu_{r.randrange(4)}', f'poster_{r.randrange(16)}']); W, H = A.DRAWN[c][2:]; k = .84 / H; b = min(.62, W * k); fr = 'c_' + r.choice(['choc', 'black', 'red', 'green', 'white'])
        for s in (-1, 1):
            t = meshkit.Mesh(mk.lod); T = Room(t, M, outside=True); g = .24
            P = lambda x, z, o=0.0: (x, g * (1 - z / 1.02) + .012 + o, z); T.quad(P(b / 2, .08), P(-b / 2, .08), P(-b / 2, .95), P(b / 2, .95), c)
            for x0, x1, z0, z1 in ((-b / 2 - .035, -b / 2, 0, 1.0), (b / 2, b / 2 + .035, 0, 1.0), (-b / 2, b / 2, .95, 1.0), (-b / 2, b / 2, .04, .08)): T.quad(P(x1, z0, .012), P(x0, z0, .012), P(x0, z1, .012), P(x1, z1, .012), fr); T.quad(P(x0, z0, -.012), P(x1, z0, -.012), P(x1, z1, -.012), P(x0, z1, -.012), fr); T.quad(P(x1, z0, -.012), P(x1, z0, .012), P(x1, z1, .012), P(x1, z1, -.012), fr); T.quad(P(x0, z0, .012), P(x0, z0, -.012), P(x0, z1, -.012), P(x0, z1, .012), fr)
            mk.merge(t, (0, .42, 0), s * math.pi / 2)
    elif kind == 'barrel':                                              # to stand at with a drink
        R.good('barrel', 0, .55, 0, r.uniform(0, 6), 1.12); z = size('barrel')[2] * 1.12; g = r.choice(['metal_stool', 'bar_stool']); [R.good(g, s * .72, .55 + r.uniform(-.1, .1), 0, r.uniform(0, 6)) for s in (-1, 1)]; R.fill(-.30, .30, .74, z, .34, .3, ['bottle:1', 'glasses_row:2', 'good:plate', 'cups'], gap=.05)
    elif kind == 'bench':
        R.box(-a, a, .10, .46, .42, .46, wood); [R.box(x - .03, x + .03, .12, .44, 0, .42, 'c_coal') for x in (-a + .2, a - .2)]; R.box(-a, a, .06, .10, .58, .84, wood, faces='flrtbk'); [R.box(x - .02, x + .02, .07, .095, .4, .84, 'c_coal') for x in (-a + .2, a - .2)]; R.fill(-a + .1, a - .1, .42, .46, .4, .3, ['plant', 'good:pillow_1*.7', 'baguette'], gap=.5, dense=.1)
    elif kind == 'mags':
        for i in range(4): z = .30 + .30 * i; y = .42 - .07 * i; R.box(-a, a, .06, y, z - .02, z, 'c_steel', faces='flrtb'); R.fill(-a + .02, a - .02, y - .005, z, .28, .1, ['mag', 'mag', 'mag', 'cover'], gap=.006)
        for x in (-a, a - .02): R.box(x, x + .02, .05, .09, 0, 1.45, 'c_steel')
        plain(mk, M, col, -a, a, .05, .08, 1.42, 1.62)
    elif kind == 'shoes':
        for i, z in enumerate((.42, .68)): R.box(-a, a, .34 - .28 * i, .62 - .28 * i, 0, z, col); R.fill(-a, a, .61 - .28 * i, z, .2, .275, ['shoes'], gap=.02)
    elif kind == 'old':
        x = -a
        for g, k, t in (('chair_wicker', 1, math.pi), ('side_table', .9, 0), ('suitcase', 1, math.pi), ('armchair_old', .9, math.pi)):
            q = size(g)[0] * k
            if x + q <= a: R.good(g, x + q / 2, .42, 0, t + r.uniform(-.15, .15), k); (R.fill(x + .02, x + q - .02, .55, size(g)[2] * k, .5, .3, ['good:vase_old', 'good:brass_pot*.7', 'good:horse', 'good:mantel_clock']) if g == 'side_table' else None); x += q + .07
    elif kind == 'toys':
        R.box(-a, a, .08, .60, 0, .42, col, front=f'pack_{r.randrange(36)}'); R.fill(-a, a, .58, .42, .4, .25, ['good:football', 'good:duck', 'plush', 'blocks', 'good:rugby_ball'], gap=.02); R.fill(-a, a, .32, .42, .5, .24, ['plush', 'pack', 'globe'], gap=.02)
    elif kind == 'cone':                                                # the big ice cream
        x, y = 0, .36; R.turned([(.20, 0), (.20, .06), (.06, .10)], x, y, 0, 'c_white', 14); R.turned([(.05, .08), (.21, .95), (.23, .95), (.23, 1.02)], x, y, 0, 'm_pine', 14)
        for i, c in enumerate(r.sample(range(12), 3)): q = .23 - .025 * i; R.turned([(q * .8, 0), (q * 1.05, .07), (q, .16), (q * .6, .24), (0, .27)], x + .03 * (i % 2), y, 1.00 + .19 * i, f'gelato_{c}', 14)
    elif kind == 'menu':
        R.turned([(.17, 0), (.17, .02), (.02, .04), (.02, 1.02)], 0, .30, 0, 'c_coal', 10); c = f'menu_{r.randrange(4)}'; R.quad((.20, .42, 1.0), (-.20, .42, 1.0), (-.20, .22, 1.36), (.20, .22, 1.36), c); R.quad((-.215, .425, .98), (.215, .425, .98), (.215, .21, 1.375), (-.215, .21, 1.375), 'c_choc')
    elif kind == 'topiary':
        p = 'c_' + r.choice(['white', 'coal', 'copper', 'grey']); R.box(-.19, .19, .10, .48, 0, .38, p, top='c_choc', faces='flrtk'); R.rod([(0, .29, .36), (0, .29, .95)], .02, 'brown')
        for k in range(12 if mk.lod == 0 else 5): t, q = k * 2.4, math.acos(1 - 2 * (k + .5) / 12); X, Y, Z = .13 * math.sin(q) * math.cos(t), .13 * math.sin(q) * math.sin(t), .13 * math.cos(q); R.flowers(X, .29 + Y, 1.0 + Z, .32, .30, 'green_0' if k % 3 else 'green_4', t, 2)
    elif kind == 'freezer':
        R.box(-a, a, .08, .70, .06, .82, 'c_white', front=col); R.front(-a + .1, a - .1, .703, .22, .70, f'gelato_{r.randrange(12)}'); plain(mk, M, 'c_steel', -a, a, .08, .70, .82, .88); plain(mk, M, 'c_ice', -a + .05, a - .05, .14, .64, .88, .89)
    else: raise KeyError(kind)


def cafe_set(mk, M, st='bistro', n=2, seed=0, c='c_white'):
    """a table with its chairs, the first two along Y (scripts/street_life.py seats people there)"""
    if mk.lod == 2 and not mk.mid: return
    R = Room(mk, M, h=2.4, seed=seed, outside=True); r = R.rnd
    if st == 'barrel':
        R.good('barrel', 0, 0, 0, seed, 1.15); z = size('barrel')[2] * 1.15; R.fill(-.3, .3, .15, z, .34, .3, ['bottle:1', 'glasses_row:2', 'good:plate'], gap=.05); [R.good('metal_stool' if seed % 2 else 'bar_stool', .72 * math.sin(q), .72 * math.cos(q), 0, r.uniform(0, 6)) for q in [i * math.tau / n for i in range(n)]]; return
    chair, turn, k = {'bistro': ('chair_wicker', 0, .94), 'wood': ('chair_wood', 0, 1.0), 'dark': ('chair_dining', math.pi, .98), 'plastic': ('chair_plastic', 0, 1.0)}[st]
    for i in range(n):
        q = (0, math.pi, math.pi / 2, -math.pi / 2)[i]; R.good(chair, -.62 * math.sin(q), .62 * math.cos(q), 0, q + turn + r.uniform(-.12, .12), k)
    if st == 'plastic': R.box(-.36, .36, -.36, .36, .69, .72, 'c_white', faces='flrtbk'); [R.box(x - .025, x + .025, y - .025, y + .025, 0, .69, 'c_white', faces='flrk') for x in (-.3, .3) for y in (-.3, .3)]
    elif st == 'wood': R.good('round_table', 0, 0, 0, 0, .74); R.turned([(.36, .53), (.36, .72)], 0, 0, 0, f'cloth_{seed % 18}', 14, f'cloth_{seed % 18}')
    else: R.turned([(.20, 0), (.20, .02), (.025, .05), (.025, .70)], 0, 0, 0, 'c_coal', 12); R.turned([(.31, .70), (.32, .705), (.32, .725)], 0, 0, 0, 'c_steel' if st == 'dark' else 'm_marble', 18, 'm_marble' if st == 'bistro' else 'm_walnut')
    R.fill(-.20, .20, .12, .725, .3, .24, ['cups', 'good:plate', 'glasses_row:2', 'bottle:1'], gap=.04)


KITS = dict(shop_front=shop_front, shop_sign=shop_sign, shop_blade=shop_blade, shop_awning=shop_awning, hanging_basket=hanging_basket, shop_stand=shop_stand, cafe_set=cafe_set)
