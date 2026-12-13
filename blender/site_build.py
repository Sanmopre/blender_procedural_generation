"""Builds the site data objects (terrain, areas, markings...) from data/site_*.json and the Site objects
that carry the SB_Site Geometry Nodes modifier."""
import bpy, os
import site_tree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _add_attr(me, name, domain, values, typ='FLOAT'):
    a = me.attributes.new(name, typ, domain)
    a.data.foreach_set('value', values)


def _obj(name, me, coll):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _polylines(name, lines, attrs, coll, closed=False):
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


def _import_model(name, coll, ratio=None):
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


def _move(ob, coll):
    for c in ob.users_collection:
        c.objects.unlink(ob)
    coll.objects.link(ob)


def _floor_origin(ob):
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]
    zs = [v.co.z for v in ob.data.vertices]
    cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    for v in ob.data.vertices:
        v.co.x -= cx; v.co.y -= cy; v.co.z -= z0
    return max(zs) - z0


def build_props(coll):
    """cast-iron lamp post (Poly Haven street_lamp_01, decimated; the lantern head is a GN kit) + manhole cover"""
    post = _import_model('street_lamp_01', coll, ratio=0.2)
    hp = _floor_origin(post)
    post.name = 'Prop_LampPost'
    post['height'] = hp
    man = _import_model('water_manhole_cover', coll, ratio=0.35)
    _floor_origin(man)
    man.name = 'Prop_Manhole'
    _move(post, coll); _move(man, coll)
    return post, man


def build(scene, site, M, uv_tree, MATS, c_in, c_out, fp_ob, log=print):
    import site_kits
    K = site_kits.build_all(M)
    lamp, manhole = build_props(c_in)
    tree = site_tree.build(M, K, uv_tree, MATS, lamp_h=lamp['height'])

    # terrain grid
    T = site['terrain']
    nx, ny, st, x0, y0 = T['nx'], T['ny'], T['step'], T['x0'], T['y0']
    verts = [(x0 + i * st, y0 + j * st, T['h'][j][i]) for j in range(ny) for i in range(nx)]
    faces = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(ny - 1) for i in range(nx - 1)]
    me = bpy.data.meshes.new('SB_Terrain'); me.from_pydata(verts, [], faces)
    terrain = _obj('SB_Terrain', me, c_in)

    # area loops
    loops, cls = [], []
    for ci, (name, dz, mk) in enumerate(site_tree.CLASSES):
        for poly in site['areas'][name]['polys']:
            for ring in poly:
                loops.append(ring); cls.append(ci)
    areas = _polylines('SB_Areas', loops, {'cls': cls}, c_in, closed=True)
    L = site['lines']
    lines = _polylines('SB_Lines', [l['pts'] for l in L],
                       {'kind': [l['kind'] for l in L], 'w': [l['w'] for l in L], 'side': [l.get('side', 0) for l in L]}, c_in)
    C = site['crossings']
    crossings = _polylines('SB_Crossings', [[c['a'], c['b']] for c in C], {'w': [c['w'] for c in C]}, c_in)
    curbs = _polylines('SB_Curbs', site['curb_lines'], {}, c_in)
    axes = _polylines('SB_Axes', site['axes'], {}, c_in)
    walls = _polylines('SB_Walls', site.get('walls', []), {'wid': list(range(len(site.get('walls', []))))}, c_in)
    pts = site['points']
    me = bpy.data.meshes.new('SB_Points'); me.from_pydata([(p['xy'][0], p['xy'][1], 0.0) for p in pts], [], [])
    _add_attr(me, 'kind', 'POINT', [float(p['kind']) for p in pts])
    points = _obj('SB_Points', me, c_in)
    # context buildings
    v, f, h, b = [], [], [], []
    for c in site['context']:
        k = len(v)
        v += [(x, y, 0.0) for x, y in c['poly']]
        f.append(tuple(range(k, k + len(c['poly']))))
        h.append(c['floors'] * 3.0 + 0.9); b.append(c['base'])
    me = bpy.data.meshes.new('SB_Context'); me.from_pydata(v, [], f)
    _add_attr(me, 'height', 'FACE', h); _add_attr(me, 'base', 'FACE', b)
    context = _obj('SB_Context', me, c_in)
    log('site inputs: terrain', nx, 'x', ny, 'loops', len(loops), 'lines', len(L), 'crossings', len(C),
        'context', len(site['context']))

    objs = []
    for layer, name in enumerate(('Site_Ground', 'Site_Furniture', 'Site_Context')):
        me = bpy.data.meshes.new(name)
        ob = _obj(name, me, c_out)
        mod = ob.modifiers.new('Site', 'NODES')
        mod.node_group = tree
        ids = {s.name: s.identifier for s in tree.interface.items_tree if getattr(s, 'in_out', None) == 'INPUT'}
        mi = mod.properties.inputs
        for k, o in (('Terrain', terrain), ('Areas', areas), ('Lines', lines), ('Crossings', crossings),
                     ('Curbs', curbs), ('Axes', axes), ('Points', points), ('Context', context),
                     ('Buildings', fp_ob), ('Lamp', lamp), ('Manhole', manhole), ('Walls', walls)):
            getattr(mi, ids[k]).value = o
        getattr(mi, ids['Layer']).value = layer
        objs.append(ob)
    return objs
