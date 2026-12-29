"""SB_Site: terrain + streets Geometry Nodes tree.

Data objects (built by build.py from data/site_*.json):
  Terrain   grid mesh, z = smoothed DEM (local, relative to z0)
  Areas     closed edge loops, point attr cls (index into CLASSES) - 2D polygons with holes from prep_site
  Lines     marking polylines, point attrs kind (0 dashed, 1 solid, 2 parking edge), w, side
  Crossings 2-point edges (zebra crossings), attr w
  Curbs     carriageway boundary polylines, road on the LEFT of the direction of travel
  Axes      road centre lines clipped to the asphalt (manholes)
  Margin    ground of the neighbouring blocks, for the markings that reach over the border
  Works     solids of stairs, bridges and retaining walls (scripts/works.py), with their materials
  Context   footprints of neighbouring (not generated) buildings, face attrs height, base

Layer input: 0 = ground surfaces + markings + road fixtures, 2 = context massing.
Street furniture is planned in scripts/furniture.py and instanced by blender/props_tree.py.
Every surface is the boolean INTERSECT of the terrain solid (shifted by the class height) with a vertical
prism of the class polygons, so all surfaces follow the DEM and raised classes get real curb faces.
"""
import math
from gn import Tree

# name, height above terrain, material key
CLASSES = [('asphalt', 0.0, 'road_asphalt'), ('gutter', 0.005, 'road_gutter'), ('curb', 0.16, 'road_curb'),
           ('sidewalk', 0.15, 'sidewalk'), ('setts', 0.02, 'setts'), ('slabs', 0.03, 'slabs'), ('mosaic', 0.03, 'mosaic'),
           ('brickpave', 0.03, 'brickpave'), ('grass', 0.04, 'grass'),
           # surfaces of the invented places (scripts/places.py)
           ('lawn', 0.06, 'g_lawn'), ('gravel', 0.035, 'g_gravel'), ('path', 0.05, 'g_path'), ('drive', 0.04, 'g_drive'), ('concrete', 0.03, 'g_yard'), ('plaza', 0.04, 'g_plaza'),
           ('crop', 0.05, 'g_crop'), ('sand', 0.0, 'g_sand'), ('wetsand', 0.0, 'g_wetsand'), ('deck', 0.05, 'deck'),
           ('ground', 0.0, 'dirt')]
COMPOSED = ('setts', 'slabs', 'mosaic', 'brickpave', 'sidewalk', 'g_lawn', 'g_gravel', 'g_yard', 'g_plaza', 'g_crop', 'g_sand', 'g_wetsand', 'g_road', 'g_cobble')      # 8 m textures


def classes(names):
    """CLASSES plus the "class@material" surfaces of places with zones (scripts/prep_site.py), numbered after them"""
    base = {n: (dz, mk) for n, dz, mk in CLASSES}
    more = sorted(n for n in names or () if '@' in n)
    return CLASSES + [(n, base[n.split('@')[0]][0], base[n.split('@')[0]][1] if n.endswith('@default') else n.split('@')[1]) for n in more]


TERRAIN_T = 1.0      # thickness of the terrain solid


def _mode(nd, prop, value, sock=None):
    """enum as node property (older API) or as menu socket (newer API)"""
    try:
        setattr(nd.node, prop, value)
    except Exception:
        s = nd.node.inputs.get(sock or prop.capitalize())
        if s is not None:
            s.default_value = value.replace('_', ' ').title()
    return nd


def build(M, uv_tree, MATLIST, present=None, angle=0.0, look=None):
    """angle: direction of the streets, the composed pavements are laid along it.
    look: {class: material key} of the style, instead of the third column of CLASSES.
    present: names of the surface classes that have polygons in this region (None = all). A Boolean
    INTERSECT with an empty prism returns the whole terrain solid, so missing classes must be skipped."""
    t = Tree('SB_Site',
             ins=[('Geometry', 'GEO'), ('Terrain', 'OBJ'), ('Areas', 'OBJ'), ('Lines', 'OBJ'), ('Crossings', 'OBJ'),
                  ('Curbs', 'OBJ'), ('Axes', 'OBJ'), ('Context', 'OBJ'), ('Manhole', 'OBJ'), ('Walls', 'OBJ'), ('Margin', 'OBJ'), ('Works', 'OBJ'),
                  ('Layer', 'INT', 0)],
             outs=[('Geometry', 'GEO')])
    A = t.attr

    def obj(name, inst=False):
        return t.n('GeometryNodeObjectInfo', {'Object': t.inp(name), 'As Instance': inst},
                   transform_space='ORIGINAL')['Geometry']

    def merge(g, d=0.0005):
        return t.n('GeometryNodeMergeByDistance', {'Geometry': g, 'Distance': d})[0]

    def flip(g, sel=None):
        ins = {'Mesh': g}
        if sel is not None:
            ins['Selection'] = sel
        return t.n('GeometryNodeFlipFaces', ins)[0]

    def extrude(g, off):
        return t.n('GeometryNodeExtrudeMesh', {'Mesh': g, 'Offset': off, 'Individual': False}, mode='FACES')

    def drape(geo, target, off=0.0, sel=None):
        """drop every point onto the target surface (ray cast from above)"""
        p = t.pos()
        rc = t.n('GeometryNodeRaycast', {'Target Geometry': target, 'Source Position': t.vec(p.x, p.y, 60.0),
                                         'Ray Direction': (0, 0, -1), 'Ray Length': 200.0})
        z = t.switch('FLOAT', rc['Is Hit'], p.z, rc['Hit Position'].z + off + p.z)
        return t.set_pos(geo, pos=t.vec(p.x, p.y, z), sel=sel)

    class CP(dict):
        pass

    def drape_pts(pts, target, off=0.0):
        """move points onto the target surface; points without a surface below are deleted"""
        p = t.pos()
        rc = t.n('GeometryNodeRaycast', {'Target Geometry': target, 'Source Position': t.vec(p.x, p.y, 60.0),
                                         'Ray Direction': (0, 0, -1), 'Ray Length': 200.0})
        pts = t.store(pts, 'hit', rc['Is Hit'], 'BOOLEAN', 'POINT')
        pts = t.set_pos(pts, pos=t.vec(p.x, p.y, rc['Hit Position'].z + off))
        return t.delete(pts, ~A('hit', 'BOOLEAN'), 'POINT')

    def curve_points(crv, length):
        """points every `length` m; 'Rotation' = yaw only (X along the curve tangent, Z up)"""
        nd = t.n('GeometryNodeCurveToPoints', {'Curve': crv, 'Length': length})
        _mode(nd, 'mode', 'LENGTH')
        tg = nd['Tangent']
        out = CP()
        out['Points'] = t.store(nd['Points'], 'yaw', t.atan2(tg.y, tg.x), 'FLOAT', 'POINT')
        out['Rotation'] = t.euler(0, 0, A('yaw'))
        return out

    def quad(sx, sy, nx=2, ny=2):
        return t.n('GeometryNodeMeshGrid', {'Size X': sx, 'Size Y': sy, 'Vertices X': nx, 'Vertices Y': ny})[0]

    # ------------------------------------------------------------ terrain solid
    T = obj('Terrain')
    ex = extrude(flip(T), t.vec(0, 0, -TERRAIN_T))
    tsolid = merge(t.join(ex['Mesh'], T))

    areas = obj('Areas')
    look = look or {}
    surf = {}
    for ci, (name, dz, mk) in enumerate(classes(present)):
        if present is not None and name not in present:
            surf[name] = t.join()                                     # empty geometry
            continue
        loops = t.separate(areas, A('cls').eq(float(ci)), 'POINT')[0]
        crv = t.n('GeometryNodeMeshToCurve', {'Mesh': loops})[0]
        fl = _mode(t.n('GeometryNodeFillCurve', {'Curve': crv}), 'mode', 'TRIANGLES')[0]
        fl = flip(fl, t.normal().z.lt(0))
        fl = t.xform(fl, t=(0, 0, -60))
        pex = extrude(fl, t.vec(0, 0, 120))
        prism = merge(t.join(pex['Mesh'], flip(fl)))
        solid = t.xform(tsolid, t=(0, 0, dz))
        s = t.boolean('INTERSECT', bs=[solid, prism])
        s = t.delete(s, t.normal().z.lt(-0.3), 'FACE')                 # bottom
        s = t.setmat(s, M[look.get(name, mk)])
        base = name.split('@')[0]
        surf[base] = t.join(surf[base], s) if base != name else s
    road = t.join(surf['asphalt'], surf['gutter'])
    walk = t.join(surf['sidewalk'], surf['curb'], surf['setts'], surf['slabs'], surf['mosaic'], surf['brickpave'])
    ground_all = t.join(*surf.values())

    # ------------------------------------------------------------ road markings (drape onto the road surface)
    lines = t.n('GeometryNodeMeshToCurve', {'Mesh': obj('Lines')})[0]
    pl_len = t.n('GeometryNodeSplineParameter')['Length']
    lines = t.store(lines, 'u', pl_len, 'FLOAT', 'POINT')
    lp = curve_points(lines, 0.5)
    lpts = lp['Points']
    kind = A('kind')
    dash_off = kind.eq(0) & t.mod(A('u') + A('u0'), 7.5).gt(3.0)
    strip = t.setmat(quad(0.53, 1.0), M['paint'])
    m_lines = t.instance(lpts, strip, sel=~dash_off, rot=lp['Rotation'], scale=t.vec(1, A('w'), 1))
    # parking bay ticks every 5 m towards the parking side
    tp = curve_points(lines, 5.0)
    tick = t.setmat(quad(0.1, 1.0, 2, 4), M['paint'])
    ticks = t.instance(tp['Points'], tick, sel=kind.eq(2), rot=tp['Rotation'], scale=t.vec(1, 2.0, 1))
    ticks = t.translate_inst(ticks, t.vec(0, A('side') * 1.0, 0), local=True)

    # zebra crossings: 0.5 m bars every 1 m across the carriageway, long side along the road
    cr = t.n('GeometryNodeMeshToCurve', {'Mesh': obj('Crossings')})[0]
    cr = t.store(cr, 'pl', t.n('GeometryNodeSplineParameter')['Length'], 'FLOAT', 'POINT')
    cr = t.store(cr, 'sl', t.n('GeometryNodeSplineLength')['Length'], 'FLOAT', 'POINT')
    cp = curve_points(cr, 1.0)
    bar = t.setmat(quad(0.5, 1.0, 2, 9), M['paint'])
    zsel = A('pl').gt(0.45) & A('pl').lt(A('sl') - 0.45)
    zebras = t.instance(cp['Points'], bar, sel=zsel, rot=cp['Rotation'], scale=t.vec(1, A('w'), 1))

    paint = t.realize(t.join(m_lines, ticks, zebras))
    pp = t.pos()
    margin = obj('Margin')
    prc = t.n('GeometryNodeRaycast', {'Target Geometry': t.join(road, margin), 'Source Position': t.vec(pp.x, pp.y, 60.0),
                                      'Ray Direction': (0, 0, -1), 'Ray Length': 200.0})
    paint = t.store(paint, 'hit', prc['Is Hit'], 'BOOLEAN', 'POINT')
    paint = t.set_pos(paint, pos=t.vec(pp.x, pp.y, prc['Hit Position'].z + 0.006))
    paint = t.delete(paint, ~A('hit', 'BOOLEAN'), 'POINT')

    # utility repair patches (parches) on the asphalt
    pa = t.n('GeometryNodeDistributePointsOnFaces', {'Mesh': surf['asphalt'], 'Distance Min': 5.0, 'Density Max': 0.03,
                                                     'Seed': 17}, distribute_method='POISSON')['Points']
    pa = t.delete(pa, t.rand(0, 1, id=t.index(), seed=341).gt(0.4), 'POINT')
    patches = t.instance(pa, t.setmat(quad(1.0, 1.0, 4, 4), M['road_patch']),
                         rot=t.euler(0, 0, t.rand(-0.15, 0.15, id=t.index(), seed=342) + t.floor(t.rand(0, 3.99, id=t.index(), seed=345)) * (math.pi / 2)),
                         scale=t.vec(t.rand(0.8, 3.2, id=t.index(), seed=343), t.rand(0.6, 2.2, id=t.index(), seed=344), 1))
    patches = t.realize(patches)
    qp = t.pos()
    qrc = t.n('GeometryNodeRaycast', {'Target Geometry': t.join(surf['asphalt'], margin), 'Source Position': t.vec(qp.x, qp.y, 60.0),
                                      'Ray Direction': (0, 0, -1), 'Ray Length': 200.0})
    patches = t.store(patches, 'hit', qrc['Is Hit'], 'BOOLEAN', 'POINT')
    patches = t.set_pos(patches, pos=t.vec(qp.x, qp.y, qrc['Hit Position'].z + 0.003))
    patches = t.delete(patches, ~A('hit', 'BOOLEAN'), 'POINT')

    # storm drains (imbornales) in the gutter every 14 m, not on zebra crossings
    curbs = t.n('GeometryNodeMeshToCurve', {'Mesh': obj('Curbs')})[0]
    crossings_m = obj('Crossings')

    def dist_to(geo, elem='EDGES'):
        return t.n('GeometryNodeProximity', {'Geometry': geo, 'Sample Position': t.pos()},
                   target_element=elem)['Distance']

    dp = curve_points(curbs, 14.0)
    left = t.n('FunctionNodeRotateVector', {'Vector': (0, 1, 0), 'Rotation': dp['Rotation']})[0]
    dpts = t.set_pos(dp['Points'], offset=left * 0.17)
    dpts = t.store(dpts, 'dc', dist_to(crossings_m), 'FLOAT', 'POINT')
    grate = t.join(t.box(-0.3, 0.3, -0.14, 0.14, -0.02, 0.012, M['iron_grate']),
                   *[t.box(-0.27 + i * 0.06, -0.25 + i * 0.06, -0.11, 0.11, 0.012, 0.018, M['iron_grate'])
                     for i in range(9)])
    dpts = drape_pts(t.delete(dpts, A('dc').le(3.0), 'POINT'), road)
    drains = t.instance(dpts, grate, rot=dp['Rotation'])

    # manholes along the road axes, random lateral offset / rotation
    axes = t.n('GeometryNodeMeshToCurve', {'Mesh': obj('Axes')})[0]
    mp = curve_points(axes, 19.0)
    side = t.n('FunctionNodeRotateVector', {'Vector': (0, 1, 0), 'Rotation': mp['Rotation']})[0]
    mpts = t.set_pos(mp['Points'], offset=side * t.rand(-0.9, 0.9, id=t.index(), seed=301))
    mpts = t.store(mpts, 'dc', dist_to(crossings_m), 'FLOAT', 'POINT')
    mpts = t.delete(mpts, A('dc').le(3.0) | t.rand(0, 1, id=t.index(), seed=302).gt(0.8), 'POINT')
    mpts = drape_pts(mpts, road, -0.05)
    manholes = t.instance(mpts, obj('Manhole', True), rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=303)))

    # yard walls (tapias): 0.8 m wall segments standing on the terrain, plaster or brick per wall, with coping
    W = t.n('GeometryNodeMeshToCurve', {'Mesh': obj('Walls')})[0]
    wpc = curve_points(W, 0.8)
    wpts = drape_pts(wpc['Points'], ground_all)
    wall_h = 2.3
    unit = t.n('GeometryNodeMeshCube', {'Size': (1, 1, 1)})[0]
    seg_w = [t.xform(t.setmat(unit, M['wall'][0]), t=(0, 0, 0.5)), t.xform(t.setmat(unit, M['wall'][4]), t=(0, 0, 0.5))]
    wv = t.floor(t.rand(0, 1.999, id=A('wid'), seed=321))
    walls = t.pick_instance(wpts, seg_w, wv, rot=wpc['Rotation'], scale=t.vec(0.84, 0.3, wall_h + 0.6))
    walls = t.translate_inst(walls, t.vec(0, 0, -0.6), local=False)
    coping = t.instance(t.set_pos(wpts, offset=(0, 0, wall_h)), t.xform(t.setmat(unit, M['stone']), t=(0, 0, 0.5)),
                        rot=wpc['Rotation'], scale=t.vec(0.86, 0.38, 0.07))
    layer0 = t.realize(t.join(ground_all, paint, patches, drains, manholes, walls, coping, obj('Works')))
    layer0 = t.group(uv_tree, {'Geometry': layer0})[0]
    p = t.pos(); ca, sa = math.cos(angle), math.sin(angle)
    along = t.vec((p.x * ca + p.y * sa) / 8.0, (p.y * ca - p.x * sa) / 8.0, 0)
    up = t.normal().z.gt(0.5)
    for k in sorted({look.get(n, m) for n, _, m in classes(present) if present is None or n in present} & set(COMPOSED)):
        sel = t.n('GeometryNodeMaterialSelection', {'Material': M[k]})[0]
        layer0 = t.store(layer0, 'UVMap', along, 'FLOAT2', 'CORNER', sel=sel & up)

    # (street furniture: planned in scripts/furniture.py, instanced by blender/props_tree.py)

    # ------------------------------------------------------------ context massing (layer 2)
    C = obj('Context')
    C = t.set_pos(C, offset=t.vec(0, 0, A('base') - 1.2))
    cex = extrude(C, t.vec(0, 0, A('height') + 1.2))
    cm = merge(t.join(cex['Mesh'], flip(C)))
    cm = t.setmat(cm, M['context'])
    cm = t.setmat(cm, M['context_roof'], sel=t.normal().z.gt(0.9))
    layer2 = t.group(uv_tree, {'Geometry': cm})[0]

    lay = t.inp('Layer')
    out = t.switch('GEOMETRY', lay.eq(2), layer0, layer2)
    t.out(Geometry=out)
    return t.tree
