"""Run inside Blender 5.3:
  blender -b --factory-startup --python blender/build.py -- data/input.json out/barajas_buildings [--render] [--no-export] [--no-webp]

Every building is an empty B_<ref> (catastro extras) with three meshes B_<ref>_LOD0/1/2; street props are
Props_<Category>_LOD<n> objects whose GN output stays instanced (one glTF mesh per kit). LOD distances: lod.py.
"""
import bpy, sys, os, json, math, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
for m in ('gn', 'materials', 'kits', 'main_tree', 'site_tree', 'props_kits', 'props_tree', 'lod', 'site_build', 'render', 'export_util'):
    sys.modules.pop(m, None)
import materials, kits, main_tree, site_build, lod

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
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
B = {b['bid']: b for b in data['buildings']}


def coll(name, hide=False):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    if hide:
        scene.view_layers[0].layer_collection.children[name].exclude = True
    return c


c_in = coll('SB_Inputs', hide=True)
c_pl = coll('SB_Plants', hide=True)
c_out = coll('SB_Buildings')

# ------------------------------------------------------------------ input meshes
def add_attr(me, name, domain, values, typ='FLOAT'):
    a = me.attributes.new(name, typ, domain)
    a.data.foreach_set('value', values)


verts, faces, f_attr, c_eave = [], [], {k: [] for k in ('height', 'roof', 'bid', 'wallmat')}, []
for p in data['parts']:
    base = len(verts)
    verts += [(x, y, 0.0) for x, y in p['poly']]
    faces.append(tuple(range(base, base + len(p['poly']))))
    f_attr['height'].append(p['height']); f_attr['roof'].append(p['roof'])
    f_attr['bid'].append(p['bid']); f_attr['wallmat'].append(B[p['bid']]['wall_mat'])
    c_eave += [float(e) for e in p['eave']]
me = bpy.data.meshes.new('SB_Footprints')
me.from_pydata(verts, [], faces)
for k, v in f_attr.items():
    add_attr(me, k, 'FACE', [float(x) for x in v])
add_attr(me, 'eave', 'CORNER', c_eave)
fp_ob = bpy.data.objects.new('SB_Footprints', me)
c_in.objects.link(fp_ob)

SEG_KEYS = ['sx', 'sy', 'dx', 'dy', 'L', 'z0', 'z1', 'floors', 'ff', 'win', 'street', 'bid', 'seg', 'roof',
            'bay_w', 'ground_h', 'balcony_p', 'shops', 'rejas', 'scheme', 'bands', 'surround', 'wallmat',
            'awning_p', 'plants_p', 'ac_p', 'blind_color', 'garage_p', 'shutters', 'ext_s', 'ext_e']
sv, se, sa = [], [], {k: [] for k in SEG_KEYS}
for si, s in enumerate(data['segments']):
    (x0, y0), (x1, y1) = s['start'], s['end']
    L = math.hypot(x1 - x0, y1 - y0)
    st = B[s['bid']]
    rec = {'sx': x0, 'sy': y0, 'dx': (x1 - x0) / L, 'dy': (y1 - y0) / L, 'L': L, 'z0': s['z0'], 'z1': s['z1'],
           'floors': s['floors'], 'ff': s['first_floor'], 'win': s['windows'], 'street': s['street'],
           'bid': s['bid'], 'seg': si, 'roof': data['parts'][s['part']]['roof'],
           'bay_w': st['bay_w'], 'ground_h': st['ground_h'], 'balcony_p': st['balcony_p'], 'shops': st['shops'],
           'rejas': st['rejas'], 'scheme': st['scheme'], 'bands': st['bands'], 'surround': st['surround'],
           'wallmat': st['wall_mat'], 'awning_p': st['awning_p'], 'plants_p': st['plants_p'], 'ac_p': st['ac_p'],
           'blind_color': st['blind_color'], 'garage_p': st['garage_p'], 'shutters': st['shutters'],
           'ext_s': s.get('ext_s', 0.0), 'ext_e': s.get('ext_e', 0.0)}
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

# ------------------------------------------------------------------ plant models (CC0 Poly Haven)
PLANTS = ['planter_box_01', 'planter_box_02', 'potted_plant_04', 'planter_box_01', 'potted_plant_04']
done = {}
for i, name in enumerate(PLANTS):
    if name in done:
        src = done[name]
        ob = src.copy()
        c_pl.objects.link(ob)
        continue
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ROOT, 'models', name, f'{name}.gltf'))
    new = [o for o in bpy.data.objects if o not in before and o.type == 'MESH']
    for o in list(bpy.data.objects):
        if o not in before and o.type != 'MESH':
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action='DESELECT')
    for o in new:
        o.select_set(True)
    bpy.context.view_layer.objects.active = new[0]
    if len(new) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.parent = None
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    # origin at bottom centre
    xs = [v.co.x for v in ob.data.vertices]; ys = [v.co.y for v in ob.data.vertices]; zs = [v.co.z for v in ob.data.vertices]
    cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
    for v in ob.data.vertices:
        v.co.x -= cx; v.co.y -= cy; v.co.z -= z0
    ob.location = (0, 0, 0)
    dims = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))
    log('plant', name, 'dims %.2f %.2f %.2f' % dims)
    ob.name = f'Plant_{name}'
    for c in ob.users_collection:
        c.objects.unlink(ob)
    c_pl.objects.link(ob)
    done[name] = ob

# ------------------------------------------------------------------ materials, kits, trees
M = materials.build()
MATS = {}
for k, v in M.items():
    if isinstance(v, list):
        for m in v:
            MATS[m.name] = m
    else:
        MATS[v.name] = v
UVS = {name: materials.UV_SCALE.get(name, 1.0) for name in MATS}
uv_tree = main_tree.uv_group(MATS, UVS)
K = kits.build_all(M)
log('kits built', len([g for g in bpy.data.node_groups]))
tree = main_tree.build(M, K, uv_tree, list(MATS.values()))
log('main tree nodes', len(tree.nodes))
for ng in bpy.data.node_groups:
    for l in ng.links:
        if not l.is_valid or (hasattr(l, 'is_muted') and False):
            fn = l.from_node
            print('  from-node inputs:', [(i.name, [x.from_node.name for x in i.links]) for i in fn.inputs if i.links])
            print('  to-node outputs:', [(o.name, [x.to_node.name for x in o.links]) for o in l.to_node.outputs])
            print('INVALID LINK', ng.name, l.from_node.bl_idname, l.from_socket.name, '->', l.to_node.bl_idname, l.to_socket.name, l.from_node.name, l.to_node.name)

# ------------------------------------------------------------------ one empty + 3 LOD meshes per building
objs, parents = [], {}
for bid, st in sorted(B.items()):
    par = bpy.data.objects.new(f'B_{st["ref"]}', None)
    c_out.objects.link(par)
    for k in ('ref', 'year', 'use'):
        par[f'catastro_{k}'] = st[k]
    parents[bid] = par
    for lv, kits in ((0, False), (0, True), (1, False), (1, True), (2, False)):
        name = f'B_{st["ref"]}_kits_LOD{lv}' if kits else f'B_{st["ref"]}_LOD{lv}'
        me = bpy.data.meshes.new(name)
        ob = bpy.data.objects.new(name, me)
        c_out.objects.link(ob)
        ob.parent = par
        mod = ob.modifiers.new('SpanishBuilding', 'NODES')
        mod.node_group = tree
        ids = {s.name: s.identifier for s in tree.interface.items_tree if getattr(s, 'in_out', None) == 'INPUT'}
        mi = mod.properties.inputs          # Blender 5.x: inputs are RNA props named by socket identifier
        getattr(mi, ids['Footprints']).value = fp_ob
        getattr(mi, ids['Segments']).value = sg_ob
        getattr(mi, ids['Building ID']).value = bid
        getattr(mi, ids['Plants']).value = c_pl
        getattr(mi, ids['LOD']).value = lv
        getattr(mi, ids['Kits']).value = kits
        lod.tag(ob, 'Buildings', lv)
        objs.append(ob)

# terrain, streets, furniture (or a flat ground plane without site data)
origin = list(data['center_utm'])
if site:
    origin = origin + [site['z0']]
    for bid, par in parents.items():
        par.location.z = site['bases'].get(str(bid), 0.0)
    site_objs = site_build.build(scene, site, M, uv_tree, list(MATS.values()), c_in, c_out, fp_ob, log)
else:
    gx = [v[0] for v in verts]; gy = [v[1] for v in verts]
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

scene['catastro_center_utm'] = data['center_utm']
scene['crs'] = data['crs']
CREDIT = ('Textures and models: Poly Haven (polyhaven.com), CC0 1.0. Buildings: Direccion General del Catastro. '
          'Streets: (c) OpenStreetMap contributors, ODbL. Terrain: MDT05 (c) IGN/CNIG, CC BY 4.0. See CREDITS.md')
scene['credits'] = CREDIT
try:
    scene['third_party_assets'] = [f"{c['name']} - {c['url']} - {c['license']}" for c in
                                   json.load(open(os.path.join(ROOT, 'assets', 'credits.json')))['assets']]
except Exception:
    pass
for ob in list(parents.values()) + objs + site_objs:
    ob['origin_utm_epsg25830'] = origin

# evaluate once for stats (triangles; instanced kits / props counted per instance and per unique mesh)
dg = bpy.context.evaluated_depsgraph_get()
keep = set(o.name for o in objs + site_objs)


def group_of(name):
    if name.startswith('B_'):
        return ('BuildingKits_LOD' if '_kits_' in name else 'Buildings_LOD') + name[-1]
    return name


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
    g = group_of(src.name)
    tris[g] = tris.get(g, 0) + n
groups = tris
for key in sorted(groups):
    extra = f"  ({ninst[key]} instances, unique meshes {sum(uniq[key].values())} tris)" if key in uniq else ''
    log(f'{key:24s} tris {groups[key]:9d}{extra}')
log('LOD0 view (buildings LOD0 + site + props LOD0) tris',
    sum(v for k, v in groups.items() if k.endswith('LOD0') or k.startswith('Site_')))

bpy.ops.wm.save_as_mainfile(filepath=OUT + '.blend')
log('saved blend')

if EXPORT:
    import export_util
    kit_objs = [o for o in objs if '_kits_' in o.name]
    holders, kit_copies = export_util.instances_to_objects(kit_objs, c_out, log)
    export_util.swap_names(kit_objs, holders)
    for o in kit_objs:                    # not exported: skip their (heavy) evaluation during the export
        o.modifiers[0].show_viewport = False
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action='DESELECT')
    for ob in list(parents.values()) + [o for o in objs if o not in kit_objs] + site_objs + \
            list(holders.values()) + kit_copies:
        ob.select_set(True)
    kw = dict(filepath=OUT + '.glb', export_format='GLB', use_selection=True, export_apply=True, export_extras=True,
              export_yup=True, export_gn_mesh=True, export_copyright=CREDIT)
    if WEBP:     # EXT_texture_webp (supported by Godot 4); ~5x smaller than JPEG/PNG in the GLB
        kw.update(export_image_format='WEBP', export_image_quality=88)
    bpy.ops.export_scene.gltf(**kw)
    log('exported', OUT + '.glb', os.path.getsize(OUT + '.glb') // 1024, 'KB')
    for o in kit_copies + list(holders.values()):       # back to the GN objects for the previews
        bpy.data.objects.remove(o)
    for o in kit_objs:
        o.name = o.name[:-3] if o.name.endswith('_gn') else o.name
        o.modifiers[0].show_viewport = True
    bpy.context.view_layer.update()

if RENDER:
    import render
    for ob in objs + site_objs:            # previews show the closest level of detail only
        ob.hide_render = ob.get('lod', 0) > 0
    views = {'overview': ((55, -70, 55), (0, 0, 4), 35), 'top_ne': ((60, 60, 45), (0, 0, 4), 35)}
    views.update(render.street_views(data, validate=render.make_validator(scene, data), ground=render.make_ground(scene),
                                     bases=site['bases'] if site else None))
    if site:
        views.update(render.road_views(site, render.make_ground(scene)))
        views.update(render.prop_views(site, render.make_ground(scene)))
    render.preview(scene, objs + site_objs, OUT, views=views)
    log('rendered')
