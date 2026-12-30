"""The shops: every kind complete, neighbours unlike each other, rooms inside their houses, nothing on the pavement in the way."""

import json, math, os, random, re, sys

import pytest
from shapely.geometry import Point, Polygon

import facade, shop_atlas, shop_names, shop_views, shops, street_life
from test_plans import ROOT, STYLES, plan

LIFE = street_life.StreetLife


def test_every_trade_is_complete():
    with open(os.path.join(ROOT, 'blender', 'shop_rooms.py'), encoding='utf-8') as f:
        rooms = set(re.findall(r"^    '(\w+)': dict\(", f.read(), re.M))
    assert set(shops.TRADES) == set(shop_names.TEXT) == set(shop_views.TRADES) == rooms
    assert {k for v in LIFE.PUTS.values() for k in v} == set(LIFE.WIDE)
    for t in {
        *LIFE.PUTS,
        *LIFE.TERRACE,
        *shops.SUITS,
        *shops.LIKES,
        *shops.FONTS,
        *shops.ICON,
        *shops.THING,
        *shops.SHADE,
    }:
        assert t in shops.TRADES, t
    for n in {f for v in [*shops.FONTS.values(), shops.CLASSIC, shops.MERRY, shops.PLAIN, shops.RETRO] for f in v}:
        assert os.path.exists(os.path.join(ROOT, 'assets', 'fonts', n + '.ttf')), n


def test_the_styles_only_weigh_trades_that_exist():
    for s in STYLES:
        with open(os.path.join(ROOT, 'styles', s + '.json'), encoding='utf-8') as f:
            assert set(json.load(f).get('buildings', {}).get('trades', {})) <= set(shops.TRADES), s


@pytest.fixture(scope='module')
def street():
    """both sides of a street, 24 bays each"""
    F = facade.Facades()
    for side in (0, 1):
        y = 9 * side
        F.bid = side
        F.st = dict(seed=side + 5, lang='es', wall_mat=1, family='eclectic', ground_h=4.2, trades=None)
        F.g = dict(
            sx=0 if side else 96,
            sy=y,
            dx=1 if side else -1,
            dy=0,
            yaw=0 if side else math.pi,
            L=96,
            seg=side,
            poly=[(0, y), (96, y), (96, y - 12 if side == 0 else y + 12), (0, y - 12 if side == 0 else y + 12)],
        )
        for i in range(24):
            F.shop(2 + 4 * i, 3.7, 4.2, 'eclectic')
    return F


def test_neighbours_differ(street):
    S = street.shops
    assert len(S) > 30 and len({s['trade'] for s in S}) > 18
    names = [s['name'].upper() for s in S if s['trade'] != 'vacant']
    assert len(names) == len(set(names))
    for i, a in enumerate(S):
        for b in S[:i]:
            d = math.dist((a['x'], a['y']), (b['x'], b['y']))
            assert not (d < 20 and a['trade'] == b['trade']), (a['trade'], d)
            assert not (d < 9 and a['front'] == b['front'] and a['c'] == b['c']), (a['name'], b['name'])


@pytest.fixture(scope='module', params=['andalusian', 'medieval', 'seaside', 'urban'])
def planned(request, tmp_path_factory):
    return plan(request.param, tmp_path_factory.mktemp('shops_' + request.param))


def test_rooms_stay_inside_their_houses_and_apart(planned):
    d, _ = planned
    rooms = []
    for r in d['decor']:
        k = json.loads(r['k'].partition('|')[2])
        if r['k'].startswith('shop_room|') and k['d']:
            c, s, w, D = math.cos(r['yaw']), math.sin(r['yaw']), k['w'] / 2, k['d']
            rooms.append(
                (
                    r['bid'],
                    Polygon(
                        [
                            (r['p'][0] + c * u - s * o, r['p'][1] + s * u + c * o)
                            for u, o in ((-w, -0.3), (w, -0.3), (w, -D), (-w, -D))
                        ]
                    ),
                )
            )
    assert rooms
    for i, (b, q) in enumerate(rooms):
        assert any(Polygon(p['poly']).buffer(-0.2).contains(q) for p in d['parts'] if p['bid'] == b)
        assert not any(q.intersects(o) for _, o in rooms[:i])


def test_things_in_front_of_shops_keep_apart_and_off_the_door(planned):
    d, site = planned
    feet = []
    for r in (
        r
        for v in site.values()
        if isinstance(v, list)
        for r in v
        if isinstance(r, dict) and str(r.get('k')).startswith('shop_stand|')
    ):
        k = json.loads(r['k'].partition('|')[2])
        w, D = LIFE.WIDE[k['kind']]
        w = min(w, k.get('w', 1.4)) if 'w' in k or w >= 1.4 else w
        c, s = math.cos(r['yaw']), math.sin(r['yaw'])
        feet.append(
            Polygon(
                [
                    (r['p'][0] + c * u - s * o, r['p'][1] + s * u + c * o)
                    for u, o in ((-w / 2, 0), (w / 2, 0), (w / 2, D), (-w / 2, D))
                ]
            )
        )
    for i, q in enumerate(feet):
        assert not any(q.buffer(-0.02).intersects(o) for o in feet[:i])
    for h in d['shops']:
        if h['door']:
            u = sum(h['door']) / 2
            way = Point(
                h['x'] + math.cos(h['yaw']) * u - math.sin(h['yaw']) * 0.5,
                h['y'] + math.sin(h['yaw']) * u + math.cos(h['yaw']) * 0.5,
            ).buffer(0.3)
            assert not any(q.intersects(way) for q in feet), h['name']


def test_goods_in_the_rooms_keep_apart():
    pytest.importorskip('bpy')  # (the pieces are made with Blender's Python; no picture is taken)
    sys.path.insert(0, os.path.join(ROOT, 'blender'))
    import meshkit, shop_rooms

    class Names(dict):
        def __missing__(self, k):
            return k

    for t in shop_views.TRADES:
        for v in range(shop_views.VARIANTS // 2):
            mk = meshkit.Mesh(0)
            shop_rooms.shop_room(
                mk, Names(), t, 3.2 + 0.7 * v, 2.8, 2.4 + 0.5 * v, v, (0.5, 1.5) if v % 2 else (-0.55, 0.55)
            )
            for i, a in enumerate(mk.boxes):
                for b in mk.boxes[:i]:
                    assert min(min(a[k + 1], b[k + 1]) - max(a[k], b[k]) for k in (0, 2, 4)) < 0.02, (t, v, a, b)
