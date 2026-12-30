"""Run inside Blender 5.3:
  blender -b --factory-startup --python blender/build.py -- data/input.json out/barajas_buildings [--render] [--no-export] [--no-webp] [--one-file]

Every building is an empty B_<ref> (catastro extras) with four meshes B_<ref>_LOD0/1/2/3; street props are
Props_<Category>_LOD<n> objects whose GN output stays instanced (one glTF mesh per kit). LOD distances: lod.py.
The pictures go to textures/ next to the GLB, shared by every model built into the same folder (scripts/share_textures.py);
--one-file keeps them inside.
"""

import bpy, sys, os, json, math, time
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.append(os.path.join(ROOT, 'scripts'))
for m in (
    'gn',
    'materials',
    'kits',
    'main_tree',
    'site_tree',
    'meshkit',
    'facade_kits',
    'street_kits',
    'world_materials',
    'world_kits',
    'nature_kits',
    'vehicle_kits',
    'place_kits',
    'landmark_kits',
    'people_kits',
    'tree_kits',
    'clutter_kits',
    'kit_library',
    'collisions',
    'props_kits',
    'props_tree',
    'lod',
    'ground_wear',
    'site_build',
    'render',
    'export_util',
    'surfaces',
):
    sys.modules.pop(m, None)
import materials, kits, main_tree, site_build, lod, kit_library, collisions, facade_kits, tree_kits

argv = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
INPUT = os.path.join(ROOT, argv[0] if argv else 'data/input.json')
OUT = os.path.join(ROOT, argv[1] if len(argv) > 1 else 'out/barajas_buildings')
RENDER = '--render' in argv
EXPORT = '--no-export' not in argv
WEBP = '--no-webp' not in argv
os.makedirs(os.path.dirname(OUT), exist_ok=True)
T0 = time.time()


def log(*a):
    print(f'[{time.time() - T0:7.1f}s]', *a, flush=True)


# ------------------------------------------------------------------ clean scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
data = json.load(open(INPUT))
# terrain + streets for this region (scripts/prep_site.py), optional
SITE_PATH = os.path.join(os.path.dirname(INPUT), 'site_' + os.path.basename(INPUT))
site = json.load(open(SITE_PATH)) if os.path.exists(SITE_PATH) else None
if '--only' in argv:  # quick test: a few buildings
    _ids = {int(x) for x in argv[argv.index('--only') + 1].split(',')}
    for k in ('buildings', 'segments', 'openings', 'trims', 'decor', 'roofs'):
        data[k] = [r for r in data.get(k, []) if r['bid'] in _ids]
B = {b['bid']: b for b in data['buildings']}


def coll(name, hide=False):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    if hide:
        scene.view_layers[0].layer_collection.children[name].exclude = True
    return c


c_in = coll('SB_Inputs', hide=True)
c_out = coll('SB_Buildings')


# ------------------------------------------------------------------ input meshes
def add_attr(me, name, domain, values, typ='FLOAT'):
    a = me.attributes.new(name, typ, domain)
    a.data.foreach_set('value', values)


verts, faces, f_attr, c_eave = (
    [],
    [],
    {
        k: []
        for k in (
            'height',
            'roof',
            'bid',
            'wallmat',
            'roofmat',
            'top',
            'chimney',
            'pitch',
            'cap',
            'over',
            'party',
            'found',
        )
    },
    [],
)


def footprint(p, poly, eave, roof):
    """roof: 0 flat, 1 pitched, 2 only a roof (its outline differs from the one of the walls)"""
    st = B[p['bid']]
    base = len(verts)
    old = 'roof_mat' not in st
    verts.extend((x, y, 0.0) for x, y in poly)
    faces.append(tuple(range(base, base + len(poly))))
    for k, v in (
        ('height', p['height']),
        ('roof', roof),
        ('bid', p['bid']),
        ('wallmat', st['wall_mat']),
        ('found', st.get('found', 1.2)),
        ('party', int(st.get('zone', 'andalusian') == 'andalusian' and st['family'] not in ('iglesia', 'mercado'))),
        ('roofmat', -1 if old else st['roof_mat']),
        ('top', st.get('top', -1)),
        (
            'chimney',
            1 if old or (st['family'] in ('house', 'cottage', 'timber') and p.get('role', 'main') == 'main') else 0,
        ),
        ('pitch', math.radians(p.get('pitch', 24))),
        ('cap', p.get('cap', 2.6)),
        ('over', p.get('over', 0.45)),
    ):
        f_attr[k].append(v)
    c_eave.extend(float(e) for e in eave)


mine = [p for p in data['parts'] if p['bid'] in B]
for p in mine:
    footprint(p, p['poly'], p['eave'], 0 if 'roof_poly' in p or p.get('planned') else p['roof'])
for p in mine:  # (after all the walls: the parts keep their numbers)
    if 'roof_poly' in p:
        footprint(p, p['roof_poly'], p['roof_eave'], 2)
me = bpy.data.meshes.new('SB_Footprints')
me.from_pydata(verts, [], faces)
for k, v in f_attr.items():
    add_attr(me, k, 'FACE', [float(x) for x in v])
add_attr(me, 'eave', 'CORNER', c_eave)
me.attributes.new('solver', 'INT', 'FACE')
fp_ob = bpy.data.objects.new('SB_Footprints', me)
c_in.objects.link(fp_ob)


def roof_solids(rows):
    """the roofs planned by scripts/roofs.py: their faces on top, closed by upright sides and a level underside"""
    vs, fs, at = [], [], {k: [] for k in ('bid', 'wallmat', 'roofmat', 'chimney', 'tilevar', 'theta0')}
    for r in rows:
        ids, count = {}, {}
        low = min(v[2] for f in r['faces'] for v in f['poly']) - 0.03

        def vertex(x, y, top):
            k = round(x, 3), round(y, 3), top
            if k not in ids:
                ids[k] = len(vs)
                vs.append((x, y, r['base'] + (z_at[k[:2]] if top else low)))
            return ids[k]

        z_at = {(round(x, 3), round(y, 3)): z for f in r['faces'] for x, y, z in f['poly']}
        n0 = len(fs)
        for f in r['faces']:
            ring = [(x, y) for x, y, _ in f['poly']]
            fs.append([vertex(x, y, True) for x, y in ring])
            fs.append([vertex(x, y, False) for x, y in ring[::-1]])
            for a, b in zip(ring, ring[1:] + ring[:1]):
                k = tuple(round(v, 3) for v in (*a, *b))
                count[k] = a, b
        for k, (a, b) in count.items():
            if (*k[2:], *k[:2]) not in count:  # an edge of the roof
                fs.append([vertex(*b, True), vertex(*a, True), vertex(*a, False), vertex(*b, False)])
        st = B[r['bid']]
        for k, v in (
            ('bid', r['bid']),
            ('wallmat', st['wall_mat']),
            ('roofmat', r.get('mat', -1)),
            ('chimney', 0),
            ('tilevar', r['bid'] * 0.618 % 1),
            ('theta0', 0),
        ):
            at[k] += [float(v)] * (len(fs) - n0)
    me = bpy.data.meshes.new('SB_Roofs')
    me.from_pydata(vs, [], fs)
    for k, v in at.items():
        add_attr(me, k, 'FACE', v)
    ob = bpy.data.objects.new('SB_Roofs', me)
    c_in.objects.link(ob)
    return ob


rf_ob = roof_solids([r for r in data.get('roofs', []) if r['bid'] in B])

SEG_KEYS = ['sx', 'sy', 'dx', 'dy', 'L', 'z0', 'z1', 'floors', 'win', 'street', 'bid', 'seg', 'roof', 'wallmat']
sv, se, sa = [], [], {k: [] for k in SEG_KEYS}
for si, s in enumerate(data['segments']):
    (x0, y0), (x1, y1) = s['start'], s['end']
    L = math.hypot(x1 - x0, y1 - y0)
    st = B[s['bid']]
    rec = {
        'sx': x0,
        'sy': y0,
        'dx': (x1 - x0) / L,
        'dy': (y1 - y0) / L,
        'L': L,
        'z0': s['z0'],
        'z1': s['z1'],
        'floors': s['floors'],
        'win': s['windows'],
        'street': s['street'],
        'bid': s['bid'],
        'seg': si,
        'roof': data['parts'][s['part']]['roof'],
        'wallmat': st['wall_mat'],
    }
    sv += [(x0, y0, 0.0), (x1, y1, 0.0)]
    se.append((2 * si, 2 * si + 1))
    for k in SEG_KEYS:
        sa[k] += [float(rec[k])] * 2
me = bpy.data.meshes.new('SB_Segments')
me.from_pydata(sv, se, [])
for k in SEG_KEYS:
    add_attr(me, k, 'POINT', sa[k])
sg_ob = bpy.data.objects.new('SB_Segments', me)
c_in.objects.link(sg_ob)
log('inputs', len(data['parts']), 'parts', len(data['segments']), 'segments')

# ------------------------------------------------------------------ materials, kits, trees
M = materials.build()
facade_kits.WORDS.update(facade_kits.LANGUAGES.get(data.get('style', {}).get('buildings', {}).get('lang'), {}))
MATS = {}
for k, v in M.items():
    if isinstance(v, dict):
        v = [m for e in v.values() for m in (e if isinstance(e, tuple) else (e,))]
    if isinstance(v, list):
        for m in v:
            MATS[m.name] = m
    else:
        MATS[v.name] = v
UVS = {name: materials.UV_SCALE.get(name, 1.0) for name in MATS}
# (the kits bring their UVs along; the trees below make these surfaces)
surfaces = {m.name for k in ('wall', 'tile', 'top', 'dado', 'frame', 'sign', 'cont_lid') for m in M[k]} | {
    v.name for k, v in M.items() if not isinstance(v, (list, dict))
}
uv_tree = main_tree.uv_group(MATS, {k: v for k, v in UVS.items() if k in surfaces or k in materials.CLASSIC})
K = kits.build_all(M)
log('kits built', len(list(bpy.data.node_groups)))


def hide(c):
    scene.view_layers[0].layer_collection.children[c.name].exclude = True
    return c


# planned facade pieces: one mesh per kind and level of detail, points that say where each one goes
def key_mat(k):
    a, _, i = k.partition(':')
    return M[a][int(i)] if i else M[a]


trim_keys = sorted({r['m'] for r in data['trims']}) or ['stone']
cut_specs = sorted({r['c'] for r in data['openings']})
kit_specs = sorted({r['k'] for r in data['decor']})
c_cut = hide(kit_library.cutters(cut_specs, -1))
c_kits = []
for lv in (0, 1, 2, 3):
    c, n = kit_library.collection(f'SB_Kits_L{lv}', kit_specs, M, min(lv, 2), mid=lv == 2)
    c_kits.append(hide(c))
    log(f'facade kits LOD{lv}: {len(kit_specs)} kinds, {n} tris')


# nothing may cut through anything else (collisions.py)
def shape_of(specs, colls):
    """spec -> the mesh used for the test: the middle level, or the close one for what only exists there"""
    r = {}
    for i, k in enumerate(specs):
        if k.startswith(('tree|', 'street_tree|')):
            r[k] = tree_kits.hull(**json.loads(k.partition('|')[2]))
            continue
        near, mid = (c.objects[f'{c.name}_{i:04d}'].data for c in colls[:2])
        r[k] = mid if len(mid.polygons) else near
    return r.__getitem__


space = collisions.Space()
_base = (lambda r: site['bases'].get(str(r['bid']), 0.0)) if site else (lambda r: 0.0)
_cube = [Vector((x, y, z)) for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)]
for r in data['trims']:
    c = (r['c'][0], r['c'][1], r['c'][2] + _base(r))
    space.add(
        'trim',
        _cube,
        [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)],
        collisions.matrix(c, r['yaw'], r['s']),
    )
data['decor'] = collisions.settle(
    data['decor'], shape_of(kit_specs, c_kits), collisions.LOOSE, space, _base, log, 'facades', data['openings']
)
for k in ('decor', 'trims', 'openings'):  # (what stands in the next block was only there for the test)
    data[k] = [r for r in data[k] if not r.get('halo')]


def point_object(name, rows, index):
    """rows: planned pieces; index: row -> number of the thing to instance"""
    me = bpy.data.meshes.new(name)
    me.from_pydata([r.get('p') or r['c'] for r in rows], [], [])
    ob = bpy.data.objects.new(name, me)
    c_in.objects.link(ob)
    add_attr(me, 'kit', 'POINT', [index(r) for r in rows], 'INT')
    for k, f in (
        ('bid', lambda r: r.get('bid', 0)),
        ('yaw', lambda r: r['yaw']),
        ('op', lambda r: r.get('op', 0)),
        ('sx', lambda r: r.get('s', (1, 1, 1))[0]),
        ('sy', lambda r: r.get('s', (1, 1, 1))[1]),
        ('sz', lambda r: r.get('s', (1, 1, 1))[2]),
    ):
        add_attr(me, k, 'POINT', [float(f(r)) for r in rows])
    return ob


def rank(keys):
    return {k: i for i, k in enumerate(keys)}


ci, ti, ki = rank(cut_specs), rank(trim_keys), rank(kit_specs)
op_ob = point_object('SB_Openings', data['openings'], lambda r: ci[r['c']])
tr_ob = point_object('SB_Trims', data['trims'], lambda r: ti[r['m']])
de_ob = point_object('SB_Decor', data['decor'], lambda r: ki[r['k']])
tree = main_tree.build(
    M,
    K,
    uv_tree,
    list(MATS.values()),
    [key_mat(k) for k in trim_keys],
    party=data['crs'] != 'local'
    or data['style']['name'] == 'andalusian'
    or any('zone' in b for b in data['buildings']),
)
log('main tree nodes', len(tree.nodes))
for ng in bpy.data.node_groups:
    for l in ng.links:
        if not l.is_valid or (hasattr(l, 'is_muted') and False):
            fn = l.from_node
            print('  from-node inputs:', [(i.name, [x.from_node.name for x in i.links]) for i in fn.inputs if i.links])
            print('  to-node outputs:', [(o.name, [x.to_node.name for x in o.links]) for o in l.to_node.outputs])
            print(
                'INVALID LINK',
                ng.name,
                l.from_node.bl_idname,
                l.from_socket.name,
                '->',
                l.to_node.bl_idname,
                l.to_socket.name,
                l.from_node.name,
                l.to_node.name,
            )

# ------------------------------------------------------------------ one empty + its LOD meshes per building
CLOSEST = data.get('closest', 0)  # (blocks around the detailed ones do without the closest level)
objs, parents = [], {}
for bid, st in sorted(B.items()):
    par = bpy.data.objects.new(f'B_{st["ref"]}', None)
    c_out.objects.link(par)
    for k in ('ref', 'year', 'use'):
        par[f'catastro_{k}'] = st[k]
    parents[bid] = par
    for lv, kits in ((0, False), (0, True), (1, False), (1, True), (2, False), (3, False)):
        if lv < CLOSEST:
            continue
        name = f'B_{st["ref"]}_kits_LOD{lv}' if kits else f'B_{st["ref"]}_LOD{lv}'
        me = bpy.data.meshes.new(name)
        ob = bpy.data.objects.new(name, me)
        c_out.objects.link(ob)
        ob.parent = par
        mod = ob.modifiers.new('SpanishBuilding', 'NODES')
        mod.node_group = tree
        ids = {s.name: s.identifier for s in tree.interface.items_tree if getattr(s, 'in_out', None) == 'INPUT'}
        mi = mod.properties.inputs  # Blender 5.x: inputs are RNA props named by socket identifier
        getattr(mi, ids['Footprints']).value = fp_ob
        getattr(mi, ids['Segments']).value = sg_ob
        getattr(mi, ids['Building ID']).value = bid
        for k, v in (
            ('Roofs', rf_ob),
            ('Openings', op_ob),
            ('Trims', tr_ob),
            ('Decor', de_ob),
            ('Cutters', c_cut),
            ('Kits L0', c_kits[0]),
            ('Kits L1', c_kits[1]),
            ('Kits L2', c_kits[2]),
            ('Kits L3', c_kits[3]),
        ):
            getattr(mi, ids[k]).value = v
        getattr(mi, ids['LOD']).value = lv
        getattr(mi, ids['Kits']).value = kits
        mod.show_viewport = False  # (the operators that import models re-evaluate the scene every time)
        lod.tag(ob, 'Buildings', lv)
        objs.append(ob)

# ------------------------------------------------------------------ are the walls whole and the windows open?
bid_of = {f'B_{b["ref"]}_LOD{CLOSEST}': b['bid'] for b in data['buildings']}


def bvh_of(me):
    return BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])


def missing_wall(bvh, bid, where=None):
    """square metres of the planned facade runs with nothing there (one ray per square metre)"""
    n = 0
    deep = [
        (r['p'], json.loads(r['c'])) for r in data['openings'] if r['bid'] == bid and '"rec": 0' not in r['c']
    ]  # the rooms of the shops
    for sg in data['segments']:
        L = math.dist(sg['start'], sg['end'])
        if sg['bid'] != bid or L < 0.4:
            continue
        u = Vector((sg['end'][0] - sg['start'][0], sg['end'][1] - sg['start'][1], 0)) / L
        out = Vector((-u.y, u.x, 0))
        for i in range(1, int(L) + 1):
            for k in range(int(max(0, sg['z1'] - sg['z0'] - 0.9)) + 1):
                p = Vector((*sg['start'], sg['z0'] + 0.6 + k)) + u * min(L - 0.15, i - 0.4)
                far = max(
                    [
                        c['rec']
                        for q, c in deep
                        if math.hypot(q[0] - p.x, q[1] - p.y) < c['w'] / 2 + 0.05 and -0.05 < p.z - q[2] < c['h'] + 0.05
                    ],
                    default=0,
                )
                hole = bvh.ray_cast(p + out * 0.12, -out, 0.8 + far)[0] is None
                n += hole
                if hole and where is not None:
                    where.add(sg['part'])  # (belfry openings and church doors are half a metre deep)
    return n


def part_at(bid, p):
    """the part of a building whose outline is closest"""
    from mathutils.geometry import intersect_point_line

    def far(poly):
        d = []
        for a, b in zip(poly, poly[1:] + poly[:1]):
            q, t = intersect_point_line((p[0], p[1]), a, b)
            d.append(math.dist(p[:2], a if t < 0 else b if t > 1 else q[:2]))
        return min(d)

    return min(
        (i for i, pt in enumerate(data['parts']) if pt['bid'] == bid), key=lambda i: far(data['parts'][i]['poly'])
    )


def walled_up(bvh, bid, where=None):
    """openings of the building that have wall in front of them"""
    n = 0
    for r in data['openings']:
        if r['bid'] == bid:
            c = json.loads(r['c'])
            out = Vector((-math.sin(r['yaw']), math.cos(r['yaw']), 0))
            p = Vector((r['p'][0], r['p'][1], r['p'][2] + c['z'] + c['h'] / 2))
            shut = bvh.ray_cast(p + out * 0.8, -out, 0.84)[0] is not None
            n += shut
            if shut and where is not None:
                where.add(part_at(bid, r['p']))
    return n


def pick_solvers():
    """try the other boolean solvers on the parts of every building that lost wall or has walled-up openings"""
    sol = fp_ob.data.attributes['solver'].data
    part_i = [i for i, p in enumerate(data['parts']) if p['bid'] in B]
    fixed = []
    for ob in objs:
        if ob.name not in bid_of:
            continue
        bid, t0 = bid_of[ob.name], time.time()
        ob.modifiers[0].show_viewport = True

        bad = set()  # the parts where something is wrong

        def defects():
            bad.clear()
            fp_ob.data.update()
            fp_ob.update_tag()
            bvh = bvh_of(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
            return missing_wall(bvh, bid, bad) + walled_up(bvh, bid, bad)

        n0 = n = defects()
        mine = [f for f, i in enumerate(part_i) if data['parts'][i]['bid'] == bid]
        best = 0
        for way in (1, 2) if n else ():  # the whole building first, that is mostly enough
            for f in mine:
                sol[f].value = way
            k = defects()
            if k < n:
                n, best = k, way
        for f in mine:
            sol[f].value = best
        if n:
            defects()
        todo = set(bad)
        for f, i in enumerate(part_i):
            if n and i in todo:
                best = sol[f].value
                for way in {0, 1, 2} - {best}:
                    sol[f].value = way
                    k = defects()
                    if k < n:
                        n, best = k, way
                sol[f].value = best
        ob.modifiers[0].show_viewport = False
        if n0:
            fixed.append(f'{ob.name} {n0} -> {n}')
        if time.time() - t0 > 60:
            log(f'  {ob.name}: {time.time() - t0:.0f} s to cut its openings')
    log('walls cut with another solver:', ', '.join(fixed) or 'none')


pick_solvers()

# terrain, streets, furniture (or a flat ground plane without site data)
origin = list(data['center_utm'])
if site:
    origin = origin + [site['z0']]
    for bid, par in parents.items():
        par.location.z = site['bases'].get(str(bid), 0.0)
    site_objs = site_build.build(
        scene, site, M, uv_tree, list(MATS.values()), c_in, c_out, fp_ob, log, space, shape_of, CLOSEST
    )
else:
    gx = [v[0] for v in verts]
    gy = [v[1] for v in verts]
    pad = 18
    me = bpy.data.meshes.new('Ground')
    x0, x1, y0, y1 = min(gx) - pad, max(gx) + pad, min(gy) - pad, max(gy) + pad
    me.from_pydata([(x0, y0, -0.01), (x1, y0, -0.01), (x1, y1, -0.01), (x0, y1, -0.01)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new(name='UVMap')
    for li, lp in enumerate(me.loops):
        co = me.vertices[lp.vertex_index].co
        uv.data[li].uv = (co.x / 4.0, co.y / 4.0)
    me.materials.append(M['asphalt_tex'])
    site_objs = [bpy.data.objects.new('Ground', me)]
    c_out.objects.link(site_objs[0])
ground = None
kit_library.finish()
for ob in objs:
    ob.modifiers[0].show_viewport = True

if data['crs'] != 'local':
    scene['catastro_center_utm'] = data['center_utm']
scene['crs'] = data['crs']
CREDIT = (
    'Textures and models: Poly Haven (polyhaven.com), CC0 1.0. Vehicles: OpenX Assets (Dogan Ulus and others), 3dcity.live (Michael van Bonn), CC BY 4.0. Invented layout. See CREDITS.md'
    if data['crs'] == 'local'
    else (
        'Textures and models: Poly Haven (polyhaven.com), CC0 1.0. Vehicles: OpenX Assets (Dogan Ulus and others), 3dcity.live (Michael van Bonn), CC BY 4.0. Buildings: Direccion General del Catastro. '
        'Streets: (c) OpenStreetMap contributors, ODbL. Terrain: MDT05 (c) IGN/CNIG, CC BY 4.0. See CREDITS.md'
    )
)
scene['credits'] = CREDIT
try:
    scene['third_party_assets'] = [
        f'{c["name"]} - {c["url"]} - {c["license"]}'
        for c in json.load(open(os.path.join(ROOT, 'assets', 'credits.json')))['assets']
    ]
except Exception:
    pass
for ob in list(parents.values()) + objs + site_objs:
    ob['origin_utm_epsg25830'] = origin

# evaluate once for stats (triangles; instanced kits / props counted per instance and per unique mesh)
dg = bpy.context.evaluated_depsgraph_get()
keep = {o.name for o in objs + site_objs}


def group_of(name):
    if name.startswith('B_'):
        return ('BuildingKits_LOD' if '_kits_' in name else 'Buildings_LOD') + name[-1]
    return name


broken, walled = [], []
tris, uniq, ntri, ninst = {}, {}, {}, {}
for inst in dg.object_instances:
    src = inst.parent.original if inst.is_instance and inst.parent else inst.object.original
    if src.name not in keep or inst.object.type != 'MESH':
        continue
    m = inst.object.data
    if inst.is_instance:
        mk = m.as_pointer()
        if mk not in ntri:
            ntri[mk] = sum(len(p.vertices) - 2 for p in m.polygons)
        n = ntri[mk]
        g = group_of(src.name)
        uniq.setdefault(g, {})[mk] = n
        ninst[g] = ninst.get(g, 0) + 1
    else:
        n = sum(len(p.vertices) - 2 for p in m.polygons)
        if src.name in bid_of:
            bvh = bvh_of(m)
            w = walled_up(bvh, bid_of[src.name])
            gap = missing_wall(bvh, bid_of[src.name])
            if w:
                walled.append(f'{src.name} {w}')
            if gap:
                broken.append(f'{src.name} {gap} m2')
    g = group_of(src.name)
    tris[g] = tris.get(g, 0) + n
groups = tris
log('buildings with missing walls:', ', '.join(broken) or 'none')
log('buildings with walled-up openings:', ', '.join(walled) or 'none')
for key in sorted(groups):
    extra = f'  ({ninst[key]} instances, unique meshes {sum(uniq[key].values())} tris)' if key in uniq else ''
    log(f'{key:24s} tris {groups[key]:9d}{extra}')
log(
    f'LOD{CLOSEST} view (buildings + site + props) tris',
    sum(v for k, v in groups.items() if k.endswith(f'LOD{CLOSEST}') or k.startswith('Site_')),
)

bpy.ops.wm.save_as_mainfile(filepath=OUT + '.blend')
log('saved blend')

if EXPORT:
    import export_util, surfaces

    for m in bpy.data.materials:  # before the instances are taken apart: evaluated copies miss what is set later
        m['surface_material'] = surfaces.of(m.name)
        m.update_tag()
    kit_objs = [o for o in objs + site_objs if '_kits_' in o.name or o.name.startswith('Props_')]
    holders, kit_copies = export_util.instances_to_objects(kit_objs, c_out, log)
    holders.update(export_util.bake([o for o in objs + site_objs if o not in kit_objs], c_out))
    kit_objs = objs + site_objs
    export_util.swap_names(kit_objs, holders)
    for o in kit_objs:  # not exported: skip their (heavy) evaluation during the export
        for m in o.modifiers:
            m.show_viewport = False
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for ob in list(parents.values()) + list(holders.values()) + kit_copies:
        ob.select_set(True)
    # export_gn_mesh stays off: with it the exporter walks through all instances once per object (hours for a city)
    kw = dict(
        filepath=OUT + '.glb',
        export_format='GLB',
        use_selection=True,
        export_apply=False,
        export_extras=True,
        export_yup=True,
        export_gn_mesh=False,
        export_copyright=CREDIT,
    )
    if WEBP:  # EXT_texture_webp (supported by Godot 4); ~5x smaller than JPEG/PNG in the GLB
        kw.update(export_image_format='WEBP', export_image_quality=88)
    bpy.ops.export_scene.gltf(**kw)
    if '--one-file' not in argv:
        import share_textures

        n, size, known = share_textures.share(OUT + '.glb')
        log(f'textures/: {n} pictures, {size // 1024} KB, {known} of them shared with models built before')
    log('exported', OUT + '.glb', os.path.getsize(OUT + '.glb') // 1024, 'KB')
    if not RENDER and '--shots' not in argv:
        sys.stdout.flush()
        os._exit(0)  # nothing left to do: taking 50,000 objects apart again takes longer than the build
    bpy.data.batch_remove(kit_copies + list(holders.values()))  # back to the GN objects for the previews
    for o in kit_objs:
        o.name = o.name[:-3] if o.name.endswith('_gn') else o.name
        for m in o.modifiers:
            m.show_viewport = True
    bpy.context.view_layer.update()

if '--shots' in argv:  # the photos listed in the style file
    import render

    for ob in objs + site_objs:
        ob.hide_render = ob.get('lod', 0) > 0
    draft = '--draft' in argv
    shots = data['style']['shots']
    if '--shot' in argv:
        shots = {k: shots[k] for k in argv[argv.index('--shot') + 1].split(',')}
    render.table(scene, M['cornice'])
    # the sun stands behind the photographer's shoulder, so that the fronts in the pictures are lit
    away = [Vector((c[0] - t[0], c[1] - t[1])).normalized() for c, t, *_ in data['style']['shots'].values()]
    sun = math.degrees(math.atan2(sum(v.y for v in away), sum(v.x for v in away))) + 38
    render.preview(
        scene,
        objs + site_objs,
        OUT,
        views={k: tuple(v) for k, v in shots.items()},
        sun_energy=5.0,
        sky_power=0.22,
        sun_from=data['style'].get('sun', sun),
        samples=10 if draft else 20,
        res=(1000, 625) if draft else (1440, 900),
    )
    log('photos')

if RENDER:
    import render

    for ob in objs + site_objs:  # previews show the closest level of detail only
        ob.hide_render = ob.get('lod', 0) > 0
    views = {'overview': ((55, -70, 55), (0, 0, 4), 35), 'top_ne': ((60, 60, 45), (0, 0, 4), 35)}
    views.update(
        render.street_views(
            data,
            validate=render.make_validator(scene, data),
            ground=render.make_ground(scene),
            bases=site['bases'] if site else None,
        )
    )
    if site:
        views.update(render.road_views(site, render.make_ground(scene)))
        views.update(render.prop_views(site, render.make_ground(scene)))
    render.preview(scene, objs + site_objs, OUT, views=views)
    log('rendered')
