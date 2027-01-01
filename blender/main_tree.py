"""SB_Generate: the main Geometry Nodes tree.

Inputs: Footprints object (n-gon per building part, face attrs height/roof/bid/wallmat, corner attr eave)
        Segments object (loose edges = exposed facade runs, point attrs carrying style params)
        Openings, Trims, Decor objects (points planned by scripts/facade.py) and the collections they pick from
        Building ID (-1 = all)
"""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

from gn import Tree

if TYPE_CHECKING:
    from gn import S
    import bpy


def uv_group(M: dict[str, bpy.types.Material], UVS: dict[str, float]) -> Any:
    """node group that gives every face flat texture coordinates in metres of its material"""
    t = Tree('SB_PlanarUV', ins=[('Geometry', 'GEO')], outs=[('Geometry', 'GEO')])
    g = t.inp('Geometry')
    g = t.store(g, 'fn', t.normal(), 'FLOAT_VECTOR', 'FACE')
    for name, s in UVS.items():
        sel = t.n('GeometryNodeMaterialSelection', {'Material': M[name]})[0]
        g = t.store(g, 'uvs', s, 'FLOAT', 'FACE', sel=sel)
    n = t.attr('fn', 'FLOAT_VECTOR')
    t0 = t.vmath('CROSS_PRODUCT', (0, 0, 1), n)
    tl = t.vmath('LENGTH', t0)
    T = t.switch('VECTOR', tl.lt(0.05), t.vmath('NORMALIZE', t0), (1, 0, 0))
    B = t.vmath('CROSS_PRODUCT', n, T)
    p = t.pos()
    s = t.maxf(t.attr('uvs'), 0.1)
    uv = t.vec(t.vmath('DOT_PRODUCT', p, T) / s, t.vmath('DOT_PRODUCT', p, B) / s, 0)
    g = t.store(g, 'UVMap', uv, 'FLOAT2', 'CORNER')
    t.out(Geometry=g)
    return t.tree


def build(
    M: dict,
    K: dict,
    uv_tree: Any,
    MATLIST: list[bpy.types.Material],
    TRIM_MATS: list[bpy.types.Material],
    party: bool = True,
) -> Any:
    """the node group that makes the buildings: footprints in, walls with their openings, roofs and pieces out"""
    MID = {m.name: float(i) for i, m in enumerate(MATLIST)}
    t = Tree(
        'SB_Generate',
        ins=[
            ('Geometry', 'GEO'),
            ('Footprints', 'OBJ'),
            ('Segments', 'OBJ'),
            ('Roofs', 'OBJ'),
            ('Building ID', 'INT', -1),
            ('Openings', 'OBJ'),
            ('Trims', 'OBJ'),
            ('Decor', 'OBJ'),
            ('Cutters', 'COLL'),
            ('Kits L0', 'COLL'),
            ('Kits L1', 'COLL'),
            ('Kits L2', 'COLL'),
            ('Kits L3', 'COLL'),
            ('LOD', 'INT', 0),
            ('Kits', 'BOOL', False),
        ],
        outs=[('Geometry', 'GEO')],
    )
    A = t.attr
    fp_all = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Footprints')}, transform_space='ORIGINAL')['Geometry']
    sg_all = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Segments')}, transform_space='ORIGINAL')['Geometry']
    bid_in = t.inp('Building ID')
    fp_roof = t.separate(fp_all, bid_in.lt(0) | A('bid').eq(bid_in), 'FACE')[0]
    fp = t.separate(fp_roof, A('roof').lt(1.5), 'FACE')[0]
    sg = t.separate(sg_all, bid_in.lt(0) | A('bid').eq(bid_in), 'POINT')[0]

    walls = M['wall']
    nw = len(walls)

    # ------------------------------------------------------------ massing
    # shrink each part 1 mm so touching parts never share vertices -> every part is its own closed solid
    fp_s = t.n('GeometryNodeScaleElements', {'Geometry': fp, 'Scale': 0.9999}, domain='FACE')[0]
    # foundation: the solid starts 'found' below the ground-floor level so it sinks into sloping terrain
    fp_s = t.set_pos(fp_s, offset=t.vec(0, 0, A('found') * -1.0))
    fp_s = t.store(fp_s, 'pid', t.index(), 'INT', 'FACE')
    ex = t.n(
        'GeometryNodeExtrudeMesh',
        {'Mesh': fp_s, 'Offset': t.vec(0, 0, A('height') + A('found')), 'Individual': False},
        mode='FACES',
    )
    mass = t.store(ex['Mesh'], 'is_top', ex['Top'], 'BOOLEAN', 'FACE')
    bottom = t.n('GeometryNodeFlipFaces', {'Mesh': fp_s})[0]
    mass = t.join(mass, bottom)
    is_top = A('is_top', 'BOOLEAN')
    for w in range(nw):
        mass = t.store(mass, 'mid', MID[walls[w].name], 'FLOAT', 'FACE', sel=(~is_top) & A('wallmat').eq(w))
    # blank party walls (medianeras): side faces not lying on any windowed facade run
    win_sg = t.separate(sg, A('win').gt(0.5), 'POINT')[0]
    pz = t.pos()
    fd = t.n(
        'GeometryNodeProximity', {'Geometry': win_sg, 'Sample Position': t.vec(pz.x, pz.y, 0)}, target_element='EDGES'
    )['Distance']
    mass = t.store(mass, 'facade_d', fd, 'FLOAT', 'FACE')
    if party:  # (only where blank walls stay unpainted: the Spanish towns)
        mass = t.store(
            mass,
            'mid',
            MID[M['medianera'].name],
            'FLOAT',
            'FACE',
            sel=(~is_top) & A('facade_d').gt(0.15) & A('party').gt(0.5),
        )
    rr = t.rand(0, 1, id=A('bid'), seed=7)
    grey_roof = rr.lt(0.3)
    mass = t.store(mass, 'mid', MID[M['roof_flat'].name], 'FLOAT', 'FACE', sel=is_top & (~grey_roof))
    mass = t.store(mass, 'mid', MID[M['concrete'].name], 'FLOAT', 'FACE', sel=is_top & grey_roof)
    mass = t.store(mass, 'mid', MID[M['roof_terrace'].name], 'FLOAT', 'FACE', sel=is_top & rr.gt(0.75))

    for i, m in enumerate(M['top']):  # flat roof chosen by the style
        mass = t.store(mass, 'mid', MID[m.name], 'FLOAT', 'FACE', sel=is_top & A('top').eq(float(i)))
    painted = list(enumerate(M['roof_paint'], 100))  # seen from above (scripts/prep.py, PAINTED)
    for i, m in painted:
        mass = t.store(mass, 'mid', MID[m.name], 'FLOAT', 'FACE', sel=is_top & A('top').eq(float(i)))

    unit = t.n('GeometryNodeMeshCube', {'Size': (1, 1, 1)})[0]

    # ------------------------------------------------------------ planned pieces (scripts/facade.py)
    def planned(name):
        g = t.n('GeometryNodeObjectInfo', {'Object': t.inp(name)}, transform_space='ORIGINAL')['Geometry']
        return t.separate(g, bid_in.lt(0) | A('bid').eq(bid_in), 'POINT')[0]

    def pick(pts, coll):
        c = t.n(
            'GeometryNodeCollectionInfo', {'Collection': t.inp(coll), 'Separate Children': True, 'Reset Children': True}
        )[0]
        return t.instance(
            pts, c, pick=True, idx=A('kit', 'INT'), rot=t.euler(0, 0, A('yaw')), scale=t.vec(A('sx'), A('sy'), A('sz'))
        )

    holes = planned('Openings')
    trims = planned('Trims')
    cubes = [t.store(t.setmat(unit, m), 'mid', MID[m.name], 'FLOAT', 'FACE') for m in TRIM_MATS]

    def boxes(sel):
        return t.pick_instance(
            trims, cubes, A('kit'), sel=sel, rot=t.euler(0, 0, A('yaw')), scale=t.vec(A('sx'), A('sy'), A('sz'))
        )

    fused, laid = boxes(A('op').lt(1.5)), boxes(A('op').gt(1.5))
    decor = planned('Decor')

    def U(geo):
        return t.group(uv_tree, {'Geometry': t.realize(geo)})[0]

    # ------------------------------------------------------------ pitched roofs (per part, boolean half-space intersection)
    pitched = t.separate(fp_roof, A('roof').gt(0.5), 'FACE')[0]
    planned_roofs = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Roofs')}, transform_space='ORIGINAL')['Geometry']
    roofs = t.join(
        pitched_roofs(t, pitched, M), t.separate(planned_roofs, bid_in.lt(0) | A('bid').eq(bid_in), 'FACE')[0]
    )
    for w in range(nw):
        roofs = t.setmat(roofs, walls[w], sel=A('wallmat').eq(w))
    nz = t.normal().z
    tilevar = A('tilevar').gt(0.5)
    roofs = t.setmat(roofs, M['roof_tile'], sel=nz.gt(0.3) & (~tilevar))
    roofs = t.setmat(roofs, M['roof_tile2'], sel=nz.gt(0.3) & tilevar)
    for i, m in [*enumerate(M['tile']), *painted]:
        roofs = t.setmat(roofs, m, sel=nz.gt(0.3) & A('roofmat').eq(float(i)))
    roofs = t.setmat(roofs, M['roof_flat'], sel=nz.gt(0.9995) & A('roofmat').lt(99.5))
    roofs = t.setmat(roofs, M['soffit'], sel=nz.lt(-0.3))

    # ridge / hip caps (cumbreras): convex edges between two sloped tile faces
    roofs = t.store(roofs, 'slope', nz.gt(0.3) & nz.lt(0.9995), 'FLOAT', 'FACE')
    ea = t.n('GeometryNodeInputMeshEdgeAngle')
    nbr = t.n('GeometryNodeInputMeshEdgeNeighbors')['Face Count']
    slope_e = t.n('GeometryNodeFieldOnDomain', {'Value': A('slope')}, domain='EDGE', data_type='FLOAT')[0]
    ridge_sel = nbr.eq(2) & slope_e.gt(0.99) & ea['Signed Angle'].gt(0.12)
    ridge_c = t.n('GeometryNodeMeshToCurve', {'Mesh': roofs, 'Selection': ridge_sel})[0]
    ridge_c = t.set_pos(ridge_c, offset=(0, 0, 0.03))
    prof = t.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 10, 'Radius': 0.11})[0]
    ridges = t.n('GeometryNodeCurveToMesh', {'Curve': ridge_c, 'Profile Curve': prof, 'Fill Caps': True})[0]
    ridges = t.setmat(ridges, M['roof_tile2'])
    for i, m in [*enumerate(M['tile']), *painted]:
        ridges = t.setmat(ridges, m, sel=A('roofmat').gt(i - 0.5) & A('roofmat').lt(i + 0.5))

    # chimneys on tiled roofs
    ch_pts = t.n(
        'GeometryNodeDistributePointsOnFaces',
        {
            'Mesh': roofs,
            'Selection': nz.gt(0.3) & nz.lt(0.99) & A('chimney').gt(0.5),
            'Distance Min': 5.0,
            'Density Max': 0.025,
            'Seed': 3,
        },
        distribute_method='POISSON',
    )['Points']
    chimneys = t.pick_instance(
        ch_pts,
        [t.group(g)[0] for g in K['chimneys']],
        A('wallmat'),
        sel=t.rand(0, 1, id=t.index(), seed=71).lt(0.55),
        rot=t.euler(0, 0, A('theta0')),
    )

    antennas = t.instance(
        ch_pts,
        U(t.group(K['roof_props'][0])[0]),
        sel=t.rand(0, 1, id=t.index(), seed=71).gt(0.6),
        rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=72)),
    )

    # ------------------------------------------------------------ booleans
    # EXACT solver: Manifold silently dropped most walls of some multi-part buildings (e.g. 1854001PB8215S in
    # Huelva: 478 m2 of wall instead of ~6100 m2 -> a see-through building)
    # Each building part and each moulding is cut on its own, one simple prism at a time. All parts in one boolean (either
    # solver) walled up the windows of whole buildings or lost their walls. Even so each solver fails on a few parts:
    # build.py measures the result and picks another one for those ('solver' of the footprint)
    def cut_part(_, i):
        """one part of a building with its openings cut out"""
        part = t.separate(mass, A('pid', 'INT').eq(i), 'FACE')[0]
        part = t.n('GeometryNodeMergeByDistance', {'Geometry': part, 'Distance': 0.0002})[0]
        # (only the openings within a metre of this part: a palace of ten parts and 500 windows took minutes)
        near = t.n('GeometryNodeProximity', {'Geometry': part, 'Sample Position': t.pos()}, target_element='FACES')[
            'Distance'
        ].lt(1.0)
        mine = t.realize(pick(t.separate(holes, near, 'POINT')[0], 'Cutters'))

        def cut(kind):
            return t.boolean('DIFFERENCE', a=part, bs=[mine], solver=kind)

        again = cut('EXACT')
        again.s.node.inputs['Self Intersection'].default_value = True
        way = t.sample_index(fp_s, A('solver', 'INT'), i, 'INT', 'FACE')
        return t.switch('GEOMETRY', way.gt(0), cut('EXACT'), t.switch('GEOMETRY', way.gt(1), cut('MANIFOLD'), again))

    def cut_moulding(e, _):
        bar = t.realize(e)
        p = t.pos()
        flat = t.set_pos(bar, pos=t.vec(p.x, p.y, 0))
        near = t.n(
            'GeometryNodeProximity', {'Geometry': flat, 'Sample Position': t.vec(p.x, p.y, 0)}, target_element='EDGES'
        )['Distance'].lt(4.0)
        return t.boolean(
            'DIFFERENCE', a=bar, bs=[t.realize(pick(t.separate(holes, near, 'POINT')[0], 'Cutters'))], solver='EXACT'
        )

    shell = t.join(t.each(fp_s, 'FACE', cut_part), t.each(fused, 'INSTANCE', cut_moulding))
    # the boolean scrambles material slots -> re-assign from the 'mid' face attribute (-1 = reveal of an opening,
    # takes the wall material of the building)
    bwall = t.sample_index(fp, A('wallmat'), 0, 'FLOAT', 'FACE')
    others = (
        M['top'] + M['roof_paint'] + [M['medianera']] + [m for m in TRIM_MATS if m not in walls and m not in M['top']]
    )

    def by_mid(g):
        for w, m in enumerate(walls):
            g = t.setmat(g, m, sel=A('mid').eq(MID[m.name]) | (A('mid').lt(-0.5) & bwall.eq(float(w))))
        for m in others:
            g = t.setmat(g, m, sel=A('mid').eq(MID[m.name]))
        return g

    shell = by_mid(shell)

    # (sidewalks, curbs and roads are generated by the site tree from OSM, see site_tree.py)
    # ------------------------------------------------------------ levels of detail (Switch is lazy: only the
    # requested level is evaluated, the far ones never run the booleans)
    lod0 = U(t.join(shell, ridges, laid, roofs, chimneys))
    lod0_kits = t.join(pick(decor, 'Kits L0'), antennas)
    # LOD1 (~70-180 m): no antennas; lighter kits
    lod1 = U(t.join(shell, ridges, laid, roofs, chimneys))
    lod1_kits = pick(decor, 'Kits L1')
    # LOD2 (~180-500 m): massing without booleans + mouldings + roofs + windows with flat frames, sills and hoods
    # LOD3 (farther): the same with nothing but the window pictures
    solid = by_mid(mass)
    lod2 = t.join(U(t.join(solid, fused, laid, roofs, ridges, chimneys)), t.realize(pick(decor, 'Kits L2')))
    lod3 = t.join(U(t.join(solid, fused, laid, roofs)), t.realize(pick(decor, 'Kits L3')))
    lod = t.inp('LOD')
    # Kits = True: only the instanced kit pieces of that level (a separate object: the glTF exporter fails on
    # objects that output a mesh and instances together)
    kits = t.inp('Kits')
    result = t.switch(
        'GEOMETRY',
        kits,
        t.switch(
            'GEOMETRY',
            lod.ge(1),
            lod0,
            t.switch('GEOMETRY', lod.ge(2), lod1, t.switch('GEOMETRY', lod.ge(3), lod2, lod3)),
        ),
        t.switch('GEOMETRY', lod.ge(1), lod0_kits, lod1_kits),
    )
    t.out(Geometry=result)
    return t.tree


def pitched_roofs(t: Tree, faces: S, M: dict) -> S:
    """For each part face: start from a box, intersect with one half-space per footprint edge:
    a vertical plane (offset outward by the overhang on eave edges) and, on eave edges, the roof
    slope plane. Convex footprints only (prep.py guarantees)."""
    nodes, _links = t.nodes, t.links
    fin = nodes.new('GeometryNodeForeachGeometryElementInput')
    fout = nodes.new('GeometryNodeForeachGeometryElementOutput')
    fin.pair_with_output(fout)
    fout.domain = 'FACE'
    t.set(fin.inputs['Geometry'], faces)
    from gn import S

    el = S(t, fin.outputs['Element'])
    A = t.attr
    n = t.n('GeometryNodeAttributeDomainSize', {'Geometry': el}, component='MESH')['Face Corner Count']
    E = t.sample_index(el, A('height'), 0, 'FLOAT', 'FACE')
    wm = t.sample_index(el, A('wallmat'), 0, 'FLOAT', 'FACE')
    bid = t.sample_index(el, A('bid'), 0, 'FLOAT', 'FACE')
    bb = t.n('GeometryNodeBoundBox', {'Geometry': el})
    mn, mx = bb['Min'], bb['Max']

    def at(k):
        return t.sample_index(el, A(k), 0, 'FLOAT', 'FACE')

    pitch, cap, over = at('pitch'), at('cap'), at('over')
    sp, cp = t.math('SINE', pitch), t.math('COSINE', pitch)
    tp = sp / cp
    low = over * tp  # how far the eaves hang below the top of the wall
    size = (mx - mn) + t.vec(2.0, 2.0, 0)
    size = t.vec(size.x, size.y, cap + low)
    ctr = (mn + mx) * 0.5
    ctr = t.vec(ctr.x, ctr.y, E + (cap - low) / 2)
    start = t.xform(t.n('GeometryNodeMeshCube', {'Size': size})[0], t=ctr)

    rin = nodes.new('GeometryNodeRepeatInput')
    rout = nodes.new('GeometryNodeRepeatOutput')
    rin.pair_with_output(rout)
    t.set(rin.inputs['Iterations'], n)
    t.set(rin.inputs['Geometry'], start)
    i = S(t, rin.outputs['Iteration'])
    geo = S(t, rin.outputs['Geometry'])
    a = t.sample_index(el, t.pos(), i, 'FLOAT_VECTOR', 'CORNER')
    b = t.sample_index(el, t.pos(), t.mod(i + 1.0, n), 'FLOAT_VECTOR', 'CORNER')
    eave = t.sample_index(el, A('eave'), i, 'FLOAT', 'CORNER')
    d = t.vmath('NORMALIZE', b - a)
    nrm = t.vec(d.y, -d.x, 0)
    th = t.atan2(d.y, d.x)
    o = eave * over
    mid = (a + b) * 0.5
    mid = t.vec(mid.x, mid.y, 0)
    big = t.n('GeometryNodeMeshCube', {'Size': (300, 300, 300)})[0]
    vc = t.xform(big, t=mid + nrm * o - nrm * 150.0, r=t.euler(0, 0, th))
    g1 = t.boolean('INTERSECT', bs=[geo, vc])
    q = mid + nrm * o + t.vec(0, 0, E + 0.06 - o * tp)
    N = nrm * sp + t.vec(0, 0, cp)
    sc = t.xform(big, t=q - N * 150.0, r=t.euler(pitch, 0, th))
    g2 = t.boolean('INTERSECT', bs=[g1, sc])
    nxt = t.switch('GEOMETRY', eave.gt(0.5), g1, g2)
    t.set(rout.inputs['Geometry'], nxt)
    roof = S(t, rout.outputs['Geometry'])
    # per-part attributes for materials and chimneys
    a0 = t.sample_index(el, t.pos(), 0, 'FLOAT_VECTOR', 'CORNER')
    b0 = t.sample_index(el, t.pos(), 1, 'FLOAT_VECTOR', 'CORNER')
    d0 = b0 - a0
    roof = t.store(roof, 'wallmat', wm, 'FLOAT', 'FACE')
    for k in ('roofmat', 'chimney'):
        roof = t.store(roof, k, at(k), 'FLOAT', 'FACE')
    roof = t.store(roof, 'tilevar', t.rand(0, 1, id=bid, seed=91).gt(0.6), 'FLOAT', 'FACE')
    roof = t.store(roof, 'theta0', t.atan2(d0.y, d0.x), 'FLOAT', 'FACE')
    gen_in = [s for s in fout.inputs if s.name == 'Geometry'][-1]
    t.set(gen_in, roof)
    gen_out = [s for s in fout.outputs if s.name == 'Geometry'][-1]
    return S(t, gen_out)
