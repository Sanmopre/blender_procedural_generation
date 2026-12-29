"""The trees: what each species looks like (scripts/make_trees.py grows them, blender/tree_kits.py builds them) and how much room
each model needs (scripts/furniture.py and the layouts choose by it).

SPECIES[name]: leaf    picture leaf_<leaf>.png      spray  metres that one spray of it covers (its cell in the picture)
               bark    material M['bark_tree'][..]  sprays number of them on a full tree, closest level
               forms   the models, one after the other: v = 0, 1 grown in the open; 2, 3 as pruned in a street, narrow and with the
                       crown lifted clear of the traffic
A form: (kind of crown, height, radius, height of the lowest boughs, radius of the trunk)
"""
import math

SPECIES = {
    'plane':     dict(leaf='plane', spray=.95, bark='plane', sprays=2500, forms=[('dome', 12.5, 4.3, 3.0, .24), ('dome', 11.2, 3.9, 2.8, .21), ('column', 11.5, 2.5, 4.0, .19), ('column', 10.4, 2.3, 3.8, .17)]),
    'lime':      dict(leaf='lime', spray=.80, bark='lime', sprays=2700, forms=[('egg', 11.0, 3.4, 2.5, .20), ('egg', 10.0, 3.1, 2.4, .18), ('column', 9.6, 2.1, 3.6, .15), ('column', 9.0, 2.0, 3.6, .14)]),
    'hackberry': dict(leaf='hackberry', spray=.68, bark='hackberry', sprays=2900, forms=[('dome', 10.5, 3.7, 2.7, .20), ('dome', 9.6, 3.4, 2.6, .18), ('vase', 9.4, 2.3, 3.6, .15), ('vase', 8.8, 2.1, 3.5, .14)]),
    'sophora':   dict(leaf='sophora', spray=.80, bark='sophora', sprays=2000, forms=[('dome', 9.6, 3.7, 2.5, .18), ('dome', 8.8, 3.4, 2.4, .17), ('vase', 9.0, 2.3, 3.6, .14), ('vase', 8.4, 2.1, 3.5, .13)]),
    'jacaranda': dict(leaf='jacaranda', spray=.90, bark='jacaranda', sprays=1500, forms=[('vase', 9.8, 3.8, 2.6, .18), ('vase', 9.0, 3.5, 2.5, .17), ('vase', 9.2, 2.5, 3.6, .14), ('vase', 8.6, 2.3, 3.6, .13)]),
    'orange':    dict(leaf='orange', spray=.52, bark='orange', sprays=1500, forms=[('ball', 4.3, 1.55, 1.7, .085), ('ball', 4.0, 1.45, 1.6, .08), ('ball', 4.2, 1.25, 2.1, .075), ('ball', 3.9, 1.15, 2.1, .07)], fruit=80),
    'privet':    dict(leaf='privet', spray=.48, bark='privet', sprays=1900, forms=[('egg', 5.6, 1.9, 1.9, .11), ('egg', 5.2, 1.75, 1.8, .10), ('ball', 5.0, 1.35, 2.3, .09), ('ball', 4.7, 1.25, 2.2, .085)]),
    'oak':       dict(leaf='oak', spray=.74, bark='oak', sprays=3000, forms=[('dome', 10.4, 4.4, 2.4, .30), ('dome', 9.4, 4.0, 2.2, .27)]),
    'holm':      dict(leaf='holm', spray=.50, bark='holm', sprays=3600, forms=[('dome', 7.2, 3.5, 1.9, .26), ('dome', 6.6, 3.2, 1.8, .24)]),
    'birch':     dict(leaf='birch', spray=.43, bark='birch', sprays=4000, forms=[('weep', 11.0, 2.7, 2.0, .12), ('weep', 10.0, 2.45, 1.9, .11)]),
    'fruit':     dict(leaf='fruit', spray=.58, bark='fruit', sprays=1500, forms=[('dome', 5.0, 2.2, 1.3, .12), ('dome', 4.6, 2.0, 1.2, .11)]),
    'olive':     dict(leaf='olive', spray=.48, bark='olive', sprays=2200, forms=[('dome', 4.8, 2.1, 1.3, .24), ('dome', 4.4, 1.9, 1.2, .22)]),
    'pine':      dict(leaf='pine', spray=.62, bark='pine', sprays=2300, forms=[('parasol', 10.5, 4.0, 6.4, .23), ('parasol', 9.4, 3.6, 5.6, .21)]),
    'fir':       dict(leaf='fir', spray=.95, bark='pine', sprays=1500, forms=[('cone', 11.5, 2.4, .9, .18), ('cone', 10.2, 2.2, .8, .16)]),
    'cypress':   dict(leaf='cypress', spray=.55, bark='cypress', sprays=2300, forms=[('spindle', 9.5, .75, .35, .14), ('spindle', 8.4, .68, .3, .13)]),
    'palm':      dict(leaf='palm', bark='palm', forms=[('date', 8.6, 3.6, 7.0, .27), ('date', 7.4, 3.5, 5.8, .30), ('fan', 10.5, 2.0, 8.6, .17), ('fan', 9.4, 1.9, 7.6, .17)]),
}
# the leaves: deep = brightness of those inside the crown, rough and spec of the surface. Seen from below, a glossy leaf mirrors the
# sky at its edge and turns grey (Iris)
LEAF = {'plane': {}, 'lime': {}, 'hackberry': {}, 'oak': {}, 'holm': dict(rough=.85), 'birch': {}, 'fruit': {}, 'orange': dict(rough=.78, spec=.5), 'privet': dict(rough=.8, spec=.45),
        'olive': {}, 'jacaranda': {}, 'sophora': {}, 'pine': dict(deep=.5), 'cypress': dict(deep=.45), 'fir': dict(deep=.5), 'palm': {}}
# the bark: scan and tint
BARK = {'plane': ('bark_platanus', (1.30, 1.28, 1.12)), 'lime': ('japanese_zelkova_bark', (.92, .90, .86)), 'hackberry': ('chinese_hackberry_bark', None), 'sophora': ('tree_bark_03', (.85, .82, .78)),
        'jacaranda': ('chinese_hackberry_bark', (.82, .76, .68)), 'orange': ('japanese_zelkova_bark', (.52, .50, .42)), 'privet': ('chinese_hackberry_bark', (.92, .92, .88)), 'oak': ('jolcham_oak_bark_01', None),
        'holm': ('bark_willow_02', (.62, .60, .56)), 'birch': ('birch_bark', None), 'fruit': ('sakura_bark', None), 'olive': ('bark_willow_02', (.92, .92, .88)), 'pine': ('pine_bark', None),
        'cypress': ('japanese_cedar_bark', None), 'palm': ('palm_tree_bark', (.66, .57, .46))}
FRUIT = (.88, .30, .02)
STREET = ('plane', 'lime', 'hackberry', 'sophora', 'jacaranda', 'orange', 'privet')       # have forms for narrow pavements
HEIGHT_CLEAR = 3.4                                                                        # of a crown over a lane or a parked van


def form(sp, v):
    f = SPECIES[sp]['forms']
    return f[v % len(f)]


def fit(sp, room, lane, rnd, lo=.78, hi=1.06):
    """a model of the species for a place with `room` metres to the next wall and `lane` metres to the road -> (v, scale) or None"""
    out = []
    for v, (_, h, r, base, _) in enumerate(SPECIES[sp]['forms']):
        top, low = min(hi, room / r), lo
        if r * top > lane:                                                   # over the road only with a high crown, or a smaller tree
            if top * base >= HEIGHT_CLEAR:
                low = max(lo, HEIGHT_CLEAR / base)
            else:
                top = lane / r
        if top >= low:
            out.append((v, low, top))
    if not out:
        return None
    wide = [o for o in out if o[0] < 2]
    v, low, top = rnd.choice(wide or out)
    return v, round(rnd.uniform(max(low, top - .18), top), 3)


def closest(species, height, crown):
    """the model whose proportions come closest to a measured tree -> (species, v, scale across, scale upwards)"""
    best = None
    for n, sp in enumerate(species):
        for v, (_, h, r, _, _) in enumerate(SPECIES[sp]['forms']):
            across, up = crown / 2 / r, height / h
            # as little stretching as possible, then as little change of size (leaves grow with it), then the order of the species
            off = abs(math.log(up / across)) + .5 * max(0, abs(math.log(up)) - .25) + .04 * n
            if best is None or off < best[0]:
                best = off, sp, v, across, up
    _, sp, v, across, up = best
    return sp, v, round(min(max(across, up / 1.45), up * 1.45), 3), round(up, 3)       # (a crown is never squeezed more than that)
