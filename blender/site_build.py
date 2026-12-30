"""Builds the site data objects (terrain, areas, markings...) from data/site_*.json and the Site objects
that carry the SB_Site Geometry Nodes modifier."""

from __future__ import annotations


import bpy, os
import site_tree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _add_attr(me: bpy.types.Mesh, name: str, domain: str, values: list[float], typ: str = 'FLOAT') -> None:
    a = me.attributes.new(name, typ, domain)
    a.data.foreach_set('value', values)


def _obj(name: str, me: bpy.types.Mesh, coll: bpy.types.Collection) -> bpy.types.Object:
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _polylines(
    name: str, lines: list[list[list]], attrs: dict, coll: bpy.types.Collection, closed: bool = False
) -> bpy.types.Object:
    """lines: list of point lists; attrs: {name: per-line values}"""
    v, e, av = [], [], {k: [] for k in attrs}
    for li, pts in enumerate(lines):
        b = len(v)
        v += [(p[0], p[1], 0.0) for p in pts]
        n = len(pts)
        e += [(b + i, b + i + 1) for i in range(n - 1)]
        if closed and n > 2:
            e.append((b + n - 1, b))
        for k in attrs:
            av[k] += [float(attrs[k][li])] * n
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, e, [])
    for k, vals in av.items():
        _add_attr(me, k, 'POINT', vals)
    return _obj(name, me, coll)


def _import_model(name: str, coll: bpy.types.Collection, ratio: float | None = None) -> bpy.types.Object:
    """a downloaded model as one object"""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'models', name, f'{name}.gltf'))
    new = [o for o in bpy.data.objects if o not in before]
    new_names = [o.name for o in new]
    meshes = [o for o in new if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    for m in ob.data.materials:  # some models use their opacity map as the colour of a grille: the
        b = m and m.node_tree.nodes.get('Principled BSDF')  # exporter then writes a texture without an image
        src = b and b.inputs['Base Color'].links and b.inputs['Base Color'].links[0].from_node
        if src and getattr(src, 'image', None) and 'opacity' in src.image.filepath:
            for k in ('Base Color', 'Alpha'):
                for l in list(b.inputs[k].links):
                    m.node_tree.links.remove(l)
            b.inputs['Base Color'].default_value = (0.045, 0.045, 0.05, 1)
            b.inputs['Alpha'].default_value = 1
        for l in (
            list(b.inputs['Specular IOR Level'].links) if b else []
        ):  # (a grey picture of the shine: the exporter cannot write it either)
            m.node_tree.links.remove(l)
    for n in new_names:
        o = bpy.data.objects.get(n)
        if o is not None and o != ob:
            bpy.data.objects.remove(o)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if ratio:
        d = ob.modifiers.new('dec', 'DECIMATE')
        d.ratio = ratio
        bpy.ops.object.modifier_apply(modifier='dec')
    return ob


def _move(ob: bpy.types.Object, coll: bpy.types.Collection) -> None:
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll.objects.link(ob)


def _floor_origin(ob: bpy.types.Object) -> float:
    xs = [v.co.x for v in ob.data.vertices]
    ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    for v in ob.data.vertices:
        v.co.x -= cx
        v.co.y -= cy
        v.co.z -= z0
    return max(zs) - z0


def _decimated(src: bpy.types.Object, name: str, ratio: float, coll: bpy.types.Collection) -> bpy.types.Object:
    """a copy with a share `ratio` of the triangles"""
    ob = src.copy()
    ob.data = src.data.copy()
    ob.name = name
    bpy.context.scene.collection.objects.link(ob)  # must be in the view layer to apply the modifier
    if ratio < 0.999:
        w = ob.modifiers.new('weld', 'WELD')
        w.merge_threshold = 1e-5  # the points along the seams of the picture are double: they would tear open
        d = ob.modifiers.new('dec', 'DECIMATE')
        d.ratio = ratio
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.select_all(action='DESELECT')
        ob.select_set(True)
        bpy.ops.object.modifier_apply(modifier='weld')
        bpy.ops.object.modifier_apply(modifier='dec')
    return ob


def _orient_wall_lantern(ob: bpy.types.Object) -> None:
    """Poly Haven street_lamp_02: wall plate at y = 0 (max Y), the arm and lantern towards -Y. Rotate +90 deg about Z
    so the lantern points to +X (the props' yaw points from the wall into the street), plate at x = 0, bottom at z = 0."""
    import math, mathutils

    ob.data.transform(mathutils.Matrix.Rotation(math.pi / 2, 4, 'Z'))
    vs = ob.data.vertices
    xs = [v.co.x for v in vs]
    ys = [v.co.y for v in vs]
    zs = [v.co.z for v in vs]
    ob.data.transform(mathutils.Matrix.Translation((-min(xs), -(min(ys) + max(ys)) / 2, -min(zs))))


def build_props(coll: bpy.types.Collection) -> tuple[dict, bpy.types.Object]:
    """imported CC0 models (Poly Haven) with their LOD meshes: cast-iron lamp post, wall lantern, manhole cover"""
    models = {}
    post = _import_model('street_lamp_01', coll)
    _floor_origin(post)
    models[5] = [_decimated(post, f'Prop_LampPost_L{i}', r, coll) for i, r in enumerate((0.3, 0.06, 0.02))]
    wl = _import_model('street_lamp_02', coll)
    _orient_wall_lantern(wl)
    models[6] = [_decimated(wl, f'Prop_WallLantern_L{i}', r, coll) for i, r in enumerate((0.25, 0.08, 0.03))]
    for o in (post, wl):
        bpy.data.objects.remove(o)
    man = _import_model('water_manhole_cover', coll, ratio=0.35)
    _floor_origin(man)
    man.name = 'Prop_Manhole'
    for o in models[5] + models[6] + [man]:
        _move(o, coll)
    return models, man


def build(scene, site, M, uv_tree, MATS, c_in, c_out, fp_ob, log=print, space=None, shape_of=None, closest=0):
    """the streets: ground, furniture, trees and everything that stands there, at every level of detail"""
    import props_kits, props_tree, lod, ground_wear

    K = props_kits.build_all(M, c_in)
    models, manhole = build_props(c_in)
    tree = site_tree.build(
        M,
        uv_tree,
        MATS,
        present={k for k, v in site['areas'].items() if v['polys']},
        angle=site.get('angle', 0.0),
        look=site.get('look'),
    )

    # terrain grid
    T = site['terrain']
    nx, ny, st, x0, y0 = T['nx'], T['ny'], T['step'], T['x0'], T['y0']
    faces = [
        (j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)
        for j in range(ny - 1)
        for i in range(nx - 1)
    ]

    def grid(name, h):
        me = bpy.data.meshes.new(name)
        me.from_pydata([(x0 + i * st, y0 + j * st, h[j][i]) for j in range(ny) for i in range(nx)], [], faces)
        return _obj(name, me, c_in)

    terrain, road = grid('SB_Terrain', T['h']), grid('SB_Road', T['road'])
    # area loops
    loops, cls = [], []
    for ci, (name, _dz, mk) in enumerate(site_tree.classes(k for k, v in site['areas'].items() if v['polys'])):
        for poly in site['areas'].get(name, {'polys': []})['polys']:
            for ring in poly:
                loops.append(ring)
                cls.append(ci)
    areas = _polylines('SB_Areas', loops, {'cls': cls}, c_in, closed=True)
    C = site['crossings']
    crossings = _polylines('SB_Crossings', [[c['a'], c['b']] for c in C], {'w': [c['w'] for c in C]}, c_in)
    curbs = _polylines('SB_Curbs', site['curb_lines'], {}, c_in)
    axes = _polylines('SB_Axes', site['axes'], {}, c_in)
    walls = _polylines(
        'SB_Walls',
        site.get('walls', []),
        {'wid': site.get('wall_ids') or list(range(len(site.get('walls', []))))},
        c_in,
    )
    # context buildings
    v, f, h, b = [], [], [], []
    for c in site['context']:
        k = len(v)
        v += [(x, y, 0.0) for x, y in c['poly']]
        f.append(tuple(range(k, k + len(c['poly']))))
        h.append(c['floors'] * 3.0 + 0.9)
        b.append(c['base'])
    me = bpy.data.meshes.new('SB_Context')
    me.from_pydata(v, [], f)
    _add_attr(me, 'height', 'FACE', h)
    _add_attr(me, 'base', 'FACE', b)
    context = _obj('SB_Context', me, c_in)
    # stairs, bridges, retaining walls (scripts/works.py)
    v, f, mi_ = [], [], []
    R = site.get('works', [])
    mats = sorted({r['m'] for r in R})
    for r in R:
        k = len(v)
        v += r['v']
        f += [[k + i for i in q] for q in r['f']]
        mi_ += [mats.index(r['m'])] * len(r['f'])
    me = bpy.data.meshes.new('SB_Works')
    me.from_pydata(v, [], f)
    for k in mats:
        a, _, i = k.partition(':')
        me.materials.append(M[a][int(i)] if i else M[a])
    me.polygons.foreach_set('material_index', mi_)
    works = _obj('SB_Works', me, c_in)
    # planned street props (scripts/furniture.py)
    P = site.get('props', [])
    if space is not None:
        import collisions

        P = collisions.settle_props(P, space, log)
    P = [p for p in P if not p.get('halo')]
    me = bpy.data.meshes.new('SB_Props')
    me.from_pydata([(p['x'], p['y'], p['z']) for p in P], [], [])
    for key in ('k', 'v', 'yaw', 's'):
        _add_attr(me, key, 'POINT', [float(p[key]) for p in P])
    props = _obj('SB_Props', me, c_in)
    log(
        'site inputs: terrain',
        nx,
        'x',
        ny,
        'loops',
        len(loops),
        'crossings',
        len(C),
        'context',
        len(site['context']),
        'props',
        len(P),
    )

    objs = []
    for layer, name in ((0, 'Site_Ground'), (2, 'Site_Context')):
        me = bpy.data.meshes.new(name)
        ob = _obj(name, me, c_out)
        mod = ob.modifiers.new('Site', 'NODES')
        mod.node_group = tree
        ids = {s.name: s.identifier for s in tree.interface.items_tree if getattr(s, 'in_out', None) == 'INPUT'}
        mi = mod.properties.inputs
        for k, o in (
            ('Terrain', terrain),
            ('Road', road),
            ('Areas', areas),
            ('Crossings', crossings),
            ('Curbs', curbs),
            ('Axes', axes),
            ('Context', context),
            ('Manhole', manhole),
            ('Walls', walls),
            ('Works', works),
        ):
            getattr(mi, ids[k]).value = o
        getattr(mi, ids['Layer']).value = layer
        objs.append(ob)
    look, open_ = site.get('look', {}), {'r': set(), 'w': set()}
    for name, _, mk in site_tree.classes(k for k, v in site['areas'].items() if v['polys']):
        c = name.split('@')[0]
        if c != 'curb':
            open_['r' if c in site_tree.ROAD else 'w'].add(M[look.get(name, mk)].name)
    objs += ground_wear.build(
        site, objs[0], M, open_['r'], open_['w'] - open_['r'], M[look.get('curb', 'road_curb')], c_out, log, closest
    )

    # street props: one object per category and level of detail, output = instances
    for cat in props_kits.CATEGORIES:
        for lv in range(closest, 3):
            g = props_tree.build(K, models, cat, lv)
            if g is None:
                continue
            ob = _obj(f'Props_{cat}_LOD{lv}', bpy.data.meshes.new(f'Props_{cat}_LOD{lv}'), c_out)
            mod = ob.modifiers.new('Props', 'NODES')
            mod.node_group = g
            ids = {s.name: s.identifier for s in g.interface.items_tree if getattr(s, 'in_out', None) == 'INPUT'}
            getattr(mod.properties.inputs, ids['Points']).value = props
            lod.tag(ob, cat, lv)
            objs.append(ob)

    # improvised street life (scripts/street_life.py): one object per level, output = instances
    rows = site.get('street', [])
    if rows:
        import kit_library
        from gn import Tree

        specs = sorted({r['k'] for r in rows})
        idx = {k: i for i, k in enumerate(specs)}
        colls = []
        for lv in range(3):
            c, n = kit_library.collection(f'SB_StreetKits_L{lv}', specs, M, lv)
            scene.view_layers[0].layer_collection.children[c.name].exclude = True
            colls.append(c)
            log(f'street kits LOD{lv}: {len(specs)} kinds, {n} tris')
        if space is not None:
            rows = collisions.settle(rows, shape_of(specs, colls), collisions.STREET, space, log=log, name='street')
            log('pieces that still cut each other:', collisions.audit(space) or 'none')
        rows = [r for r in rows if not r.get('halo')]
        trees = {i for k, i in idx.items() if k.partition('|')[0] in ('tree', 'street_tree')}
        for name, group, mine in (
            ('Street_kits', 'Street', [r for r in rows if idx[r['k']] not in trees]),
            ('Trees_kits', 'Trees', [r for r in rows if idx[r['k']] in trees]),
        ):
            if not mine:
                continue
            me = bpy.data.meshes.new(f'SB_{name}')
            me.from_pydata([r['p'] for r in mine], [], [])
            _add_attr(me, 'kit', 'POINT', [idx[r['k']] for r in mine], 'INT')
            _add_attr(me, 'yaw', 'POINT', [r['yaw'] for r in mine])
            _add_attr(me, 's', 'POINT', [r['s'][0] for r in mine])
            _add_attr(me, 'sq', 'POINT', [r['s'][1] for r in mine])
            _add_attr(me, 'sz', 'POINT', [r['s'][2] for r in mine])
            pts = _obj(f'SB_{name}', me, c_in)
            for lv in range(closest, 3):
                c = colls[lv]
                t = Tree(f'SB_{name}_L{lv}', ins=[('Geometry', 'GEO')], outs=[('Geometry', 'GEO')])
                oi = t.n('GeometryNodeObjectInfo', None, transform_space='ORIGINAL')
                oi.node.inputs['Object'].default_value = pts
                ci = t.n('GeometryNodeCollectionInfo', {'Separate Children': True, 'Reset Children': True})
                ci.node.inputs['Collection'].default_value = c
                t.out(
                    Geometry=t.instance(
                        oi['Geometry'],
                        ci[0],
                        pick=True,
                        idx=t.attr('kit', 'INT'),
                        rot=t.euler(0, 0, t.attr('yaw')),
                        scale=t.vec(t.attr('s'), t.attr('sq'), t.attr('sz')),
                    )
                )
                ob = _obj(f'{name}_LOD{lv}', bpy.data.meshes.new(f'{name}_LOD{lv}'), c_out)
                ob.modifiers.new('Street', 'NODES').node_group = t.tree
                lod.tag(ob, group, lv)
                objs.append(ob)
    return objs
