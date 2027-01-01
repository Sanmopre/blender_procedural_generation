"""Blocks of a large place: everything belongs to exactly one, and the ground is cut without gaps."""

import os, sys

import pytest
from shapely.geometry import Polygon, box

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
import blocks, district, files, hill, plans


def houses(n=12, step=25):
    return [box(i * step, j * step, i * step + 12, j * step + 15) for j in range(n) for i in range(n)]


def test_cells_cover_the_houses_and_their_streets_without_overlaps():
    core = houses()
    cs = blocks.cells(core, 100, 25)
    ground = blocks.area(cs)
    assert all(ground.contains(h.buffer(24)) for h in core)
    assert ground.area == pytest.approx(sum(box(*c['box']).area for c in cs))
    assert {c['closest'] for c in cs} == {0}


def test_the_ring_around_has_no_closest_level_and_no_holes():
    core = houses()
    inner, all_ = blocks.cells(core, 100, 25), blocks.cells(core, 100, 25, 150)
    near = [c for c in all_ if c['closest'] == 0]
    assert blocks.area(near).equals(blocks.area(inner))
    ring = blocks.area(all_)
    assert ring.geom_type == 'Polygon' and not ring.interiors
    assert ring.contains(blocks.area(inner).buffer(100))


def test_split_gives_every_thing_to_one_block():
    core = houses()
    cs = blocks.cells(core, 100, 25)
    x0, y0, x1, y1 = blocks.area(cs).bounds
    parts = [{'bid': i, 'poly': list(h.exterior.coords)[:-1]} for i, h in enumerate(core)]

    def middle(i):
        return [core[i].centroid.x, core[i].centroid.y, 3.0]

    def rows(k):
        return [{'bid': i, k: middle(i), 'no': i} for i in range(len(core))]

    plan = {
        'site_cells': cs,
        'parts': parts,
        'segments': [{'bid': i, 'part': i, 'start': p['poly'][0], 'end': p['poly'][1]} for i, p in enumerate(parts)],
        'buildings': [{'bid': i} for i in range(len(core))],
        'openings': rows('p'),
        'trims': rows('c'),
        'decor': rows('p'),
        'shops': [],
        'roofs': [{**r, 'parts': [r['bid']]} for r in rows('p')],
    }
    grid = {'x0': x0, 'y0': y0, 'step': 1.0, 'nx': int(x1 - x0) + 1, 'ny': int(y1 - y0) + 1}
    grid['h'] = grid['road'] = [[0.0] * grid['nx'] for _ in range(grid['ny'])]
    ground = [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    street = [
        {'p': [x + 0.5, y + 0.5, 0], 'no': (x, y)}
        for x in range(int(x0), int(x1), 7)
        for y in range(int(y0), int(y1), 7)
    ]
    wear = [
        {'no': i, 'q': [[x0 + i, 3, 0, 0], [x0 + i + 1, 3, 1, 0], [x0 + i + 1, 4, 1, 1], [x0 + i, 4, 0, 1]]}
        for i in range(int(x1 - x0))
    ]
    site = {
        'terrain': grid,
        'areas': {'asphalt': {'dz': 0, 'polys': [[ground]]}},
        'wear': wear,
        'kerbs': [{'p': s['p'], 'no': s['no']} for s in street],
        'crossings': [],
        'curb_lines': [],
        'axes': [],
        'walls': [],
        'context': [],
        'props': [],
        'street': street,
        'works': street,
    }
    out = blocks.split(plan, site)
    assert len(out) == len(cs)

    def own(i, k):
        return sorted(r['no'] for o in out for r in o[i][k] if not r.get('halo'))

    for k in ('openings', 'trims', 'decor', 'roofs'):
        assert own(1, k) == list(range(len(core)))
    assert own(2, 'street') == own(2, 'works') == own(2, 'kerbs') == sorted(s['no'] for s in street)
    for c, p, s in out:
        assert {q['bid'] for q in p['parts']} == {b['bid'] for b in p['buildings']}
        assert all(p['parts'][g['part']]['bid'] == g['bid'] for g in p['segments'])
        assert all(p['parts'][i]['bid'] == r['bid'] for r in p['roofs'] for i in r['parts'])
        assert Polygon(s['areas']['asphalt']['polys'][0][0]).equals(box(*c['box']))
        assert s['terrain']['road'] and len(s['terrain']['road']) == len(s['terrain']['h'])
        assert {w['no'] for w in s['wear']} == {
            w['no']
            for w in wear
            if c['box'][1] < 4 and c['box'][3] > 3 and c['box'][0] < w['q'][1][0] and c['box'][2] > w['q'][0][0]
        }  # (every block has the pictures that reach into it)


def test_pictures_without_a_block_go_and_the_folders_of_others_stay(tmp_path):
    import share_textures

    for f in ('used.jpg', 'old.jpg'):
        (tmp_path / 'textures').mkdir(exist_ok=True)
        (tmp_path / 'textures' / f).write_bytes(b'x')
    (tmp_path / 'textures' / 'ktx2_rdo').mkdir()  # (the tile builder keeps its compressed pictures there)
    (tmp_path / 'textures' / 'ktx2_rdo' / 'a.ktx2').write_bytes(b'x')
    share_textures.write_glb(
        str(tmp_path / 'a.glb'),
        {'asset': {'version': '2.0'}, 'images': [{'uri': 'textures/used.jpg'}], 'buffers': [{'byteLength': 4}]},
        b'0000',
    )
    share_textures.prune(str(tmp_path))
    assert sorted(p.name for p in (tmp_path / 'textures').iterdir()) == ['ktx2_rdo', 'used.jpg']
    assert (tmp_path / 'textures' / 'ktx2_rdo' / 'a.ktx2').exists()


def test_the_plans_of_the_blocks_are_what_blender_reads(tmp_path):
    """a real request with several blocks: each block's files pass the check that blender/build.py makes"""
    q = {**hill.request(), 'block': 30}
    hill.write(tmp_path)
    i = district.plan(q, lambda p: os.path.join(tmp_path, p), str(tmp_path))
    cs = blocks.write(i, os.path.join(tmp_path, 'blocks'))
    assert len(cs) > 1
    for c in cs:
        for kind, name in ((plans.TownPlan, f'{c["id"]}.json'), (plans.SitePlan, f'site_{c["id"]}.json')):
            plans.check(files.read_json(os.path.join(tmp_path, 'blocks', name)), kind, name)


def test_a_drawn_area_decides_which_buildings_are_built(tmp_path):
    """request "area": the buildings with their centre in the polygons, and only what stands in their streets besides"""
    q = hill.request()
    cx, cy = q['center']
    centres = {b['ref']: Polygon(b['parts'][0]['polys'][0]['exterior']).centroid for b in q['buildings']}
    x = sorted(p.x for p in centres.values())[len(centres) // 2] + 0.5
    west = box(cx - 500, cy - 500, x, cy + 500)
    hill.write(tmp_path)

    def built(**more):
        i = district.plan({**q, 'ring': 1, 'block': 0, **more}, lambda p: os.path.join(tmp_path, p), str(tmp_path))
        return {b['ref'] for b in files.read_json(i)['buildings']}

    inside = {r for r, p in centres.items() if west.contains(p)}
    chosen = built(area=[{'exterior': list(west.exterior.coords)[:-1]}])
    everything = built()
    assert inside & everything <= chosen < everything


def test_nothing_is_put_on_the_ground_of_a_landmark(tmp_path):
    """request "landmarks": built ground without a building of ours"""
    import prep_site

    q = hill.request()
    cx, cy = q['center']
    hill.write(tmp_path)
    square = [[cx - 30, cy - 30], [cx + 30, cy - 30], [cx + 30, cy + 30], [cx - 30, cy + 30]]
    place = {**q, 'landmarks': [{'exterior': square}], 'buildings': q['buildings'][:1]}
    os.makedirs(tmp_path / 'in', exist_ok=True)
    district.convert(place, str(tmp_path / 'in'), {})
    osm, known = files.read_json(tmp_path / 'in' / 'streets.json'), files.read_json(tmp_path / 'in' / 'buildings.json')
    assert osm['landmarks'] == [[[[-30, -30], [30, -30], [30, 30], [-30, 30]]]]
    planner = prep_site.SitePlanner.__new__(prep_site.SitePlanner)
    planner.__dict__.update(
        source={**known, 'buildings': []},
        osm=osm,
        cx=cx,
        cy=cy,
        dx=0,
        dy=0,
        refs={},
        shapes={},
        context=[],
        zones=None,
        around=box(-100, -100, 100, 100),
        site=box(-50, -50, 50, 50),
    )
    planner.read_buildings()
    assert abs(planner.built.area - 3600) < 1 and planner.context == []


def test_ground_outside_the_drawn_zones_may_have_no_style():
    from shapely.geometry import box

    import street_zones

    owner = {(x, y): 'urban' if x > 0 else None for x in (-15, -5, 5, 15) for y in (-10, 0, 10)}
    p = street_zones.Patches(owner, box(-20, -20, 20, 20), {'urban': {'street': {'yard': None}}}, None)
    assert set(p.area) == {None, 'urban'} and abs(sum(g.area for g in p.area.values()) - 1600) < 2
    assert p.garden(box(-20, -20, 20, 20), box(0, 0, 1, 1), box(2, 2, 3, 3), 1) == ([], [])
