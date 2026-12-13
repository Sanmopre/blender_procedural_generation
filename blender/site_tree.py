"""SB_Site: terrain + streets Geometry Nodes tree.

Data objects (built by build.py from data/site_*.json):
  Terrain   grid mesh, z = smoothed DEM (local, relative to z0)
  Areas     closed edge loops, point attr cls (index into CLASSES) - 2D polygons with holes from prep_site
  Lines     marking polylines, point attrs kind (0 dashed, 1 solid, 2 parking edge), w, side
  Crossings 2-point edges (zebra crossings), attr w
  Curbs     carriageway boundary polylines, road on the LEFT of the direction of travel
  Axes      road centre lines clipped to the asphalt (manholes)
  Points    OSM point features, attr kind (0 tree, 1 bench, 2 bin, 3 bollard, 4 fountain, 5 lamp)
  Context   footprints of neighbouring (not generated) buildings, face attrs height, base
  Buildings footprints of the generated buildings (clearance tests)

Layer input: 0 = ground surfaces + markings + road fixtures, 1 = street furniture, 2 = context massing.
Every surface is the boolean INTERSECT of the terrain solid (shifted by the class height) with a vertical
prism of the class polygons, so all surfaces follow the DEM and raised classes get real curb faces.
"""
import math
from gn import Tree

# name, height above terrain, material key
CLASSES = [('asphalt', 0.0, 'road_asphalt'), ('gutter', 0.005, 'road_gutter'), ('curb', 0.16, 'road_curb'),
           ('sidewalk', 0.15, 'sidewalk'), ('setts', 0.03, 'setts'), ('grass', 0.04, 'grass'),
           ('ground', 0.0, 'dirt')]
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


def build(M, K, uv_tree, MATLIST, lamp_h=3.87):
    t = Tree('SB_Site',
             ins=[('Geometry', 'GEO'), ('Terrain', 'OBJ'), ('Areas', 'OBJ'), ('Lines', 'OBJ'), ('Crossings', 'OBJ'),
                  ('Curbs', 'OBJ'), ('Axes', 'OBJ'), ('Points', 'OBJ'), ('Context', 'OBJ'), ('Buildings', 'OBJ'),
                  ('Lamp', 'OBJ'), ('Manhole', 'OBJ'), ('Walls', 'OBJ'), ('Layer', 'INT', 0)],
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
    surf = {}
    for ci, (name, dz, mk) in enumerate(CLASSES):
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
        s = t.setmat(s, M[mk])
        surf[name] = s
    road = t.join(surf['asphalt'], surf['gutter'])
    walk = t.join(surf['sidewalk'], surf['curb'], surf['setts'])
    ground_all = t.join(*surf.values())

    # ------------------------------------------------------------ road markings (drape onto the road surface)
    lines = t.n('GeometryNodeMeshToCurve', {'Mesh': obj('Lines')})[0]
    pl_len = t.n('GeometryNodeSplineParameter')['Length']
    lines = t.store(lines, 'u', pl_len, 'FLOAT', 'POINT')
    lp = curve_points(lines, 0.5)
    lpts = lp['Points']
    kind = A('kind')
    dash_off = kind.eq(0) & t.mod(A('u'), 7.5).gt(3.0)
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
    prc = t.n('GeometryNodeRaycast', {'Target Geometry': road, 'Source Position': t.vec(pp.x, pp.y, 60.0),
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
    qrc = t.n('GeometryNodeRaycast', {'Target Geometry': surf['asphalt'], 'Source Position': t.vec(qp.x, qp.y, 60.0),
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
    layer0 = t.realize(t.join(ground_all, paint, patches, drains, manholes, walls, coping))
    layer0 = t.group(uv_tree, {'Geometry': layer0})[0]

    # ------------------------------------------------------------ street furniture (layer 1)
    bfp = t.join(obj('Buildings'), obj('Context'))
    walk_all = t.join(walk, road, surf['ground'], surf['grass'])
    right_of = lambda rot: t.n('FunctionNodeRotateVector', {'Vector': (0, -1, 0), 'Rotation': rot})[0]

    def clearance(pts):
        pts = t.store(pts, 'db', t.n('GeometryNodeProximity', {'Geometry': bfp, 'Sample Position': t.pos()},
                                       target_element='EDGES')['Distance'], 'FLOAT', 'POINT')
        pts = t.store(pts, 'inb', t.n('GeometryNodeProximity', {'Geometry': bfp, 'Sample Position': t.pos()},
                                        target_element='FACES')['Distance'].lt(0.01), 'BOOLEAN', 'POINT')
        pts = t.store(pts, 'dc', dist_to(crossings_m), 'FLOAT', 'POINT')
        return drape_pts(pts, walk_all)

    # lamp posts (farolas) every 21 m at 0.65 m from the curb, where the sidewalk is wide enough
    lpc = curve_points(curbs, 21.0)
    lamp_pts = t.set_pos(lpc['Points'], offset=right_of(lpc['Rotation']) * 0.65)
    lamp_pts = clearance(lamp_pts)
    lamp_sel = A('db').gt(1.05) & (~A('inb', 'BOOLEAN')) & A('dc').gt(2.8)
    lamp_geo = t.join(obj('Lamp', True), t.xform(t.group(K['lamp_head'])[0], t=(0, 0, lamp_h - 0.06)))
    lamps = t.instance(lamp_pts, lamp_geo, sel=lamp_sel, rot=lpc['Rotation'])
    # bollards (bolardos) along the curb on both sides of each zebra crossing
    bpc = curve_points(curbs, 1.6)
    bol_pts = t.set_pos(bpc['Points'], offset=right_of(bpc['Rotation']) * 0.42)
    bol_pts = clearance(bol_pts)
    bol_sel = A('dc').gt(2.5) & A('dc').lt(7.5) & A('db').gt(0.8) & (~A('inb', 'BOOLEAN'))
    bollards = t.instance(bol_pts, t.group(K['bollard'])[0], sel=bol_sel)
    # OSM point features
    P = drape_pts(obj('Points'), walk_all)
    pk = A('kind')
    trees = t.instance(P, t.group(K['tree'])[0], sel=pk.eq(0),
                       rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=311)),
                       scale=t.rand(0.85, 1.15, id=t.index(), seed=312))
    benches = t.instance(P, t.group(K['bench'])[0], sel=pk.eq(1), rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=313)))
    bins_ = t.instance(P, t.group(K['bin'])[0], sel=pk.eq(2))
    osm_bol = t.instance(P, t.group(K['bollard'])[0], sel=pk.eq(3))
    fountains = t.instance(P, t.group(K['fountain'])[0], sel=pk.eq(4))
    osm_lamps = t.instance(P, lamp_geo, sel=pk.eq(5))
    # a litter bin next to some lamp posts
    bin_pts = t.set_pos(lamp_pts, offset=t.n('FunctionNodeRotateVector', {'Vector': (1.0, 0, 0), 'Rotation': lpc['Rotation']})[0])
    bins2 = t.instance(bin_pts, t.group(K['bin'])[0], sel=lamp_sel & t.rand(0, 1, id=t.index(), seed=314).lt(0.45),
                       rot=lpc['Rotation'])
    # trees in private yards (behind the tapias), away from facades and walls
    yp = t.n('GeometryNodeDistributePointsOnFaces', {'Mesh': surf['ground'], 'Distance Min': 6.0, 'Density Max': 0.03,
                                                     'Seed': 9}, distribute_method='POISSON')['Points']
    yp = clearance(yp)
    yp = t.store(yp, 'dw', t.n('GeometryNodeProximity', {'Geometry': obj('Walls'), 'Sample Position': t.pos()},
                                 target_element='EDGES')['Distance'], 'FLOAT', 'POINT')
    ysel = A('db').gt(3.0) & (~A('inb', 'BOOLEAN')) & A('dw').gt(2.0) & t.rand(0, 1, id=t.index(), seed=331).lt(0.55)
    ytrees = t.instance(yp, t.group(K['tree'])[0], sel=ysel, rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=332)),
                        scale=t.rand(0.55, 1.0, id=t.index(), seed=333))
    furn = t.realize(t.join(lamps, bollards, trees, ytrees, benches, bins_, bins2, osm_bol, fountains, osm_lamps))
    layer1 = t.group(uv_tree, {'Geometry': furn})[0]

    # ------------------------------------------------------------ context massing (layer 2)
    C = obj('Context')
    C = t.set_pos(C, offset=t.vec(0, 0, A('base') - 1.2))
    cex = extrude(C, t.vec(0, 0, A('height') + 1.2))
    cm = merge(t.join(cex['Mesh'], flip(C)))
    cm = t.setmat(cm, M['context'])
    cm = t.setmat(cm, M['context_roof'], sel=t.normal().z.gt(0.9))
    layer2 = t.group(uv_tree, {'Geometry': cm})[0]

    lay = t.inp('Layer')
    out = t.switch('GEOMETRY', lay.eq(1), t.switch('GEOMETRY', lay.eq(2), layer0, layer2), layer1)
    t.out(Geometry=out)
    return t.tree
