"""SB_Generate: the main Geometry Nodes tree.

Inputs: Footprints object (n-gon per building part, face attrs height/roof/bid/wallmat, corner attr eave)
        Segments object (loose edges = exposed facade runs, point attrs carrying style params)
        Building ID (-1 = all), Plants collection.
"""
import math
from gn import Tree
import kits as KT

UPPER_H = 2.95
PITCH = math.radians(24)
OVERHANG = 0.45
FOUND = 1.2          # m of wall below the ground floor level (buried in the terrain)


def uv_group(M, UVS):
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


def build(M, K, uv_tree, MATLIST):
    MID = {m.name: float(i) for i, m in enumerate(MATLIST)}
    t = Tree('SB_Generate',
             ins=[('Geometry', 'GEO'), ('Footprints', 'OBJ'), ('Segments', 'OBJ'), ('Building ID', 'INT', -1),
                  ('Plants', 'COLL'), ('Detail Props', 'BOOL', True), ('LOD', 'INT', 0),
                  ('Kits', 'BOOL', False)],
             outs=[('Geometry', 'GEO')])
    A = t.attr
    fp_all = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Footprints')}, transform_space='ORIGINAL')['Geometry']
    sg_all = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Segments')}, transform_space='ORIGINAL')['Geometry']
    bid_in = t.inp('Building ID')
    fp = t.separate(fp_all, bid_in.lt(0) | A('bid').eq(bid_in), 'FACE')[0]
    sg = t.separate(sg_all, bid_in.lt(0) | A('bid').eq(bid_in), 'POINT')[0]

    walls = M['wall']
    nw = len(walls)

    # ------------------------------------------------------------ massing
    # shrink each part 1 mm so touching parts never share vertices -> every part is its own closed solid
    fp_s = t.n('GeometryNodeScaleElements', {'Geometry': fp, 'Scale': 0.9999}, domain='FACE')[0]
    # foundation: the solid starts FOUND below the ground-floor level so it sinks into sloping terrain
    fp_s = t.set_pos(fp_s, offset=t.vec(0, 0, -FOUND))
    ex = t.n('GeometryNodeExtrudeMesh', {'Mesh': fp_s, 'Offset': t.vec(0, 0, A('height') + FOUND), 'Individual': False},
             mode='FACES')
    mass = t.store(ex['Mesh'], 'is_top', ex['Top'], 'BOOLEAN', 'FACE')
    bottom = t.n('GeometryNodeFlipFaces', {'Mesh': fp_s})[0]
    mass = t.n('GeometryNodeMergeByDistance', {'Geometry': t.join(mass, bottom), 'Distance': 0.0002})[0]
    is_top = A('is_top', 'BOOLEAN')
    for w in range(nw):
        mass = t.store(mass, 'mid', MID[walls[w].name], 'FLOAT', 'FACE', sel=(~is_top) & A('wallmat').eq(w))
    # blank party walls (medianeras): side faces not lying on any windowed facade run
    win_sg = t.separate(sg, A('win').gt(0.5), 'POINT')[0]
    pz = t.pos()
    fd = t.n('GeometryNodeProximity', {'Geometry': win_sg, 'Sample Position': t.vec(pz.x, pz.y, 0)},
             target_element='EDGES')['Distance']
    mass = t.store(mass, 'facade_d', fd, 'FLOAT', 'FACE')
    mass = t.store(mass, 'mid', MID[M['medianera'].name], 'FLOAT', 'FACE', sel=(~is_top) & A('facade_d').gt(0.15))
    grey_roof = t.rand(0, 1, id=A('bid'), seed=7).lt(0.35)
    mass = t.store(mass, 'mid', MID[M['roof_flat'].name], 'FLOAT', 'FACE', sel=is_top & (~grey_roof))
    mass = t.store(mass, 'mid', MID[M['concrete'].name], 'FLOAT', 'FACE', sel=is_top & grey_roof)

    # ------------------------------------------------------------ segment points
    sp = t.n('GeometryNodeMeshToPoints', {'Mesh': sg}, mode='EDGES')[0]
    sx, sy, dx, dy, L = A('sx'), A('sy'), A('dx'), A('dy'), A('L')
    z0, z1 = A('z0'), A('z1')
    start = t.vec(sx, sy, 0)
    dvec = t.vec(dx, dy, 0)
    left = t.vec(-dy, dx, 0)
    theta = t.atan2(dy, dx)
    rot = t.euler(0, 0, theta)
    win = A('win').gt(0.5)
    street = A('street').gt(0.5)
    roof_flat = A('roof').lt(0.5)

    unit = t.n('GeometryNodeMeshCube', {'Size': (1, 1, 1)})[0]

    def strip(pts, sel, za, zb, y0, y1, ext, mats, mat_idx=None):
        """box along each segment; z extents may be fields; returns INSTANCES (separate boolean operands)"""
        mid = start + dvec * (L * 0.5) + left * ((y0 + y1) / 2)
        pos = mid + t.vec(0, 0, (za + zb) * 0.5)
        p2 = t.set_pos(pts, pos=pos)
        if isinstance(mats, list):
            lst = [t.store(t.setmat(unit, m), 'mid', MID[m.name], 'FLOAT', 'FACE') for m in mats]
            return t.pick_instance(p2, lst, mat_idx, sel=sel, rot=rot, scale=t.vec(L + 2 * ext, y1 - y0, zb - za))
        return t.instance(p2, t.store(t.setmat(unit, mats), 'mid', MID[mats.name], 'FLOAT', 'FACE'), sel=sel, rot=rot, scale=t.vec(L + 2 * ext, y1 - y0, zb - za))

    exposed_from_ground = z0.lt(0.01)
    plinth = strip(sp, street & exposed_from_ground, -FOUND, 0.9, -0.12, 0.045, 0.045, M['granite'])

    # floor bands
    fdup = t.n('GeometryNodeDuplicateElements', {'Geometry': sp, 'Amount': A('floors')}, domain='POINT')
    fpt = fdup['Geometry']
    fi = fdup['Duplicate Index']
    fpt = t.store(fpt, 'f', fi, 'FLOAT', 'POINT')
    ff = A('f')
    zf = A('ground_h') + (ff - 1.0) * UPPER_H
    band_sel = win & A('bands').gt(0.5) & ff.ge(1.0) & ff.ge(A('ff')) & zf.lt(z1 - 0.5)
    bands = strip(fpt, band_sel, zf - 0.17, zf + 0.04, -0.1, 0.045, 0.045, M['stone'])
    # ground floor shop fascia band
    shopband = strip(sp, street & exposed_from_ground & A('shops').gt(0.5), A('ground_h') - 0.25, A('ground_h') + 0.04,
                     -0.1, 0.06, 0.06, M['stone'])

    # cornices
    c_sel = win & roof_flat
    corn = [strip(sp, c_sel, z1 - 0.48, z1 - 0.32, -0.1, 0.06, 0.06, M['cornice']),
            strip(sp, c_sel, z1 - 0.32, z1 - 0.14, -0.1, 0.15, 0.15, M['cornice']),
            strip(sp, c_sel, z1 - 0.14, z1, -0.1, 0.25, 0.25, M['cornice']),
            strip(sp, win & ~roof_flat, z1 - 0.3, z1, -0.1, 0.07, 0.07, M['cornice'])]
    # parapet + coping (flat roofs) on every exposed run, incl. blind party walls
    parapet = strip(sp, roof_flat, z1 - 0.05, z1 + 1.05, -0.25, 0.0, 0.0, walls, A('wallmat'))
    coping = strip(sp, roof_flat, z1 + 1.05, z1 + 1.12, -0.29, 0.04, 0.04, M['stone'])

    # ------------------------------------------------------------ bays x floors
    bay_w = A('bay_w')
    nb = t.maxf(t.floor((L - 0.4) / bay_w), 1.0)
    bdup = t.n('GeometryNodeDuplicateElements', {'Geometry': sp, 'Amount': nb}, domain='POINT')
    bp = t.store(bdup['Geometry'], 'bay', bdup['Duplicate Index'], 'FLOAT', 'POINT')
    bp = t.store(bp, 'nb', nb, 'FLOAT', 'POINT')
    fdup2 = t.n('GeometryNodeDuplicateElements', {'Geometry': bp, 'Amount': A('floors')}, domain='POINT')
    ep = t.store(fdup2['Geometry'], 'f', fdup2['Duplicate Index'], 'FLOAT', 'POINT')
    bay, nbf, f = A('bay'), A('nb'), A('f')
    bayw = L / nbf
    keep = win & L.ge(1.7) & f.ge(A('ff')) & (f.gt(0.5) | exposed_from_ground)
    ep = t.delete(ep, ~keep, 'POINT')
    ground = f.lt(0.5)
    zf = t.switch('FLOAT', ground, A('ground_h') + (f - 1.0) * UPPER_H, 0.0)
    pos = start + dvec * ((bay + 0.5) * bayw) + t.vec(0, 0, zf)
    ep = t.set_pos(ep, pos=pos)
    seg = A('seg')
    col_id = t.math('ADD', t.math('MULTIPLY', seg, 64.0), bay)
    rcol = t.rand(0, 1, id=col_id, seed=11)
    rdoor = t.rand(0, 1, id=seg, seed=12)
    door_bay = t.floor(t.rand(0, 0.999, id=seg, seed=13) * nbf)
    is_door = ground & street & bay.eq(door_bay) & bayw.ge(2.3) & rdoor.lt(0.6)
    is_shop = ground & street & A('shops').gt(0.5) & (~is_door) & bayw.ge(2.0)
    gar_bay = t.floor(t.rand(0, 0.999, id=seg, seed=14) * nbf)
    is_gar = ground & street & (~is_door) & (~is_shop) & bay.eq(gar_bay) & bayw.ge(3.0) & \
        t.rand(0, 1, id=seg, seed=15).lt(A('garage_p'))
    is_bal = (~ground) & street & rcol.lt(A('balcony_p'))
    is_reja = ground & A('rejas').gt(0.5)
    typ = t.switch('FLOAT', is_reja, 0.0, 2.0)
    typ = t.switch('FLOAT', is_bal, typ, 1.0)
    typ = t.switch('FLOAT', is_shop, typ, 4.0)
    typ = t.switch('FLOAT', is_door, typ, 3.0)
    typ = t.switch('FLOAT', is_gar, typ, 5.0)
    ep = t.store(ep, 'typ', typ, 'FLOAT', 'POINT')
    typ = A('typ')
    sur = A('surround').gt(0.5)
    kidx = A('scheme') * 8.0 + typ + t.switch('FLOAT', sur & typ.eq(0), 0.0, 5.0) + \
        t.switch('FLOAT', sur & typ.eq(2), 0.0, 4.0) + t.switch('FLOAT', typ.eq(5), 0.0, 2.0)
    sx_el = t.switch('FLOAT', typ.eq(4), 1.0, t.clamp((bayw - 0.7) / KT.SHOP_W, 0.6, 1.8))
    el_scale = t.vec(sx_el, 1.0, 1.0)

    # repeated kit pieces stay INSTANCES (UV-mapped once in kit space): the glTF exporter (export_gn_mesh) writes
    # each kit mesh once per building and Godot's import script turns them into MultiMeshes
    U = lambda geo: t.group(uv_tree, {'Geometry': t.realize(geo)})[0]     # (nested instances break the glTF export)
    elements = t.pick_instance(ep, [U(t.group(g)[0]) for g in K['facade']], kidx, rot=rot, scale=el_scale)
    elements_l1 = t.pick_instance(ep, [U(t.group(g)[0]) for g in K['facade_l1']], kidx, rot=rot, scale=el_scale)
    # LOD2 window / door decals: flat quads 1.5 cm in front of the wall (+Y is outward)
    decal_geo = []
    for k in range(6):
        w, h, z0, _ = KT.CUTTERS[k]
        mat = {3: M['wood_door'], 4: M['shop_glass'], 5: M['garage']}.get(k, M['glass'])
        g = t.n('GeometryNodeMeshGrid', {'Size X': w, 'Size Y': h, 'Vertices X': 2, 'Vertices Y': 2})['Mesh']
        g = t.xform(g, r=t.euler(-math.pi / 2, 0, 0))
        decal_geo.append(t.setmat(t.xform(g, t=(0, 0.015, z0 + h / 2)), mat))
    decals = t.pick_instance(ep, decal_geo, typ, rot=rot, scale=el_scale)

    cut_geo = []
    for w in range(nw):
        for k in range(6):
            cut_geo.append(t.store(t.group(K['cutters'][k])[0], 'mid', MID[walls[w].name], 'FLOAT', 'FACE'))
    cutters = t.pick_instance(ep, cut_geo, A('wallmat') * 6.0 + typ, rot=rot, scale=el_scale)

    idx = t.index()
    # persianas (roller blinds)
    # open wooden shutters on older buildings (replace the persiana on that window)
    shut_sel = (typ.eq(0)) & f.ge(1) & A('shutters').gt(0.5) & bayw.ge(2.75) & \
        t.rand(0, 1, id=col_id, seed=24).lt(0.8)
    shutters_w = t.pick_instance(ep, [U(t.group(g)[0]) for g in K['shutters']], A('scheme'), sel=shut_sel, rot=rot)
    has_blind = (typ.eq(0) & (~shut_sel)) | typ.eq(1) | typ.eq(2)
    rb = t.rand(0, 1, id=idx, seed=21)
    frac = t.clamp(t.rand(-0.15, 1.25, id=idx, seed=23), 0.06, 1.0)
    is_bd = typ.eq(1)
    top = t.switch('FLOAT', is_bd, KT.WIN_SILL + KT.WIN_H, KT.BD_H)
    hgt = t.switch('FLOAT', is_bd, KT.WIN_H, KT.BD_H)
    bl_pts = t.set_pos(ep, offset=t.vec(0, 0, top))
    # 4 pre-scaled roll-down heights per blind (scaling an instance would squash the slat texture)
    LEVELS = (0.12, 0.38, 0.68, 1.0)
    bl_geo = []
    for gi, g in enumerate(K['blinds']):
        h = KT.WIN_H if gi % 2 == 0 else KT.BD_H        # index = color*2 + (0 window / 1 balcony door)
        for lv in LEVELS:
            bl_geo.append(U(t.xform(t.group(g)[0], s=(1, 1, lv * h))))
    lvl = t.switch('FLOAT', frac.lt(0.25), t.switch('FLOAT', frac.lt(0.53), t.switch('FLOAT', frac.lt(0.84), 3.0, 2.0), 1.0), 0.0)
    blinds = t.pick_instance(bl_pts, bl_geo, (A('blind_color') * 2.0 + t.switch('FLOAT', is_bd, 0.0, 1.0)) * 4.0 + lvl,
                             sel=has_blind & rb.gt(0.22), rot=rot)
    # awnings (toldos)
    raw = t.rand(0, 1, id=col_id, seed=31)
    aw_sel = street & (typ.eq(1) | ((typ.eq(0) | typ.eq(5)) & f.ge(1))) & raw.lt(A('awning_p'))
    aw_top = t.switch('FLOAT', is_bd, KT.WIN_SILL + KT.WIN_H + 0.08, KT.BD_H + 0.08)
    aw_pts = t.set_pos(ep, offset=t.vec(0, 0, aw_top))
    awnings = t.pick_instance(aw_pts, [U(t.group(g)[0]) for g in K['awnings']],
                         t.floor(t.rand(0, len(K['awnings']) - 0.001, id=A('bid'), seed=32)), sel=aw_sel, rot=rot,
                         scale=t.vec(t.switch('FLOAT', is_bd, 1.0, KT.BD_W / KT.WIN_W + 0.1), 1, 1))
    # AC units under windows
    ac_sel = typ.eq(0) & f.ge(1) & t.rand(0, 1, id=idx, seed=41).lt(A('ac_p'))
    ac_pts = t.set_pos(ep, offset=t.vec(0, 0, 0.22))
    acs = t.instance(ac_pts, U(t.group(K['ac'])[0]), sel=ac_sel, rot=rot)
    # shop shutters
    sh_pts = t.set_pos(ep, offset=t.vec(0, 0, KT.SHOP_H - 0.32))
    sh_frac = t.clamp(t.rand(-0.7, 1.15, id=idx, seed=51), 0.03, 1.0)
    shutters = t.instance(sh_pts, t.group(K['shutter'])[0], sel=typ.eq(4), rot=rot,
                          scale=t.vec(sx_el, 1, sh_frac * (KT.SHOP_H - 0.34)))
    # shop sign lettering
    txt_pts = t.set_pos(ep, offset=t.n('FunctionNodeRotateVector', {'Vector': t.vec(0, 0.085, KT.SHOP_H + 0.37),
                                                                     'Rotation': rot})[0])
    ts = t.minf(sx_el, 1.0) * 0.95
    sign_text = t.pick_instance(txt_pts, [U(t.group(g)[0]) for g in K['sign_text']],
                                t.floor(t.rand(0, len(K['sign_text']) - 0.001, id=idx, seed=55)),
                                sel=typ.eq(4), rot=rot, scale=t.vec(ts, 1, ts))
    # plants on balconies (CC0 Poly Haven models)
    side = t.switch('FLOAT', t.rand(0, 1, id=idx, seed=61).gt(0.5), -1.0, 1.0)
    local = t.vec(side * 0.62, KT.BAL_D * 0.45, 0.0)
    world_off = t.n('FunctionNodeRotateVector', {'Vector': local, 'Rotation': rot})[0]
    pl_pts = t.set_pos(ep, offset=world_off)
    plants_c = t.n('GeometryNodeCollectionInfo', {'Collection': t.inp('Plants'), 'Separate Children': True,
                                                  'Reset Children': True})[0]
    plants = t.instance(pl_pts, plants_c, sel=typ.eq(1) & t.rand(0, 1, id=idx, seed=62).lt(A('plants_p')),
                        pick=True, idx=t.floor(t.rand(0, 4.999, id=idx, seed=63)),
                        rot=t.euler(0, 0, t.rand(0, 6.28, id=idx, seed=64)))

    # drainpipes (bajantes) at the start of long street runs
    dp_sel = win & street & L.ge(4.0) & t.rand(0, 1, id=seg, seed=91).lt(0.55)
    pipe = t.n('GeometryNodeMeshCylinder', {'Vertices': 10, 'Radius': 0.05, 'Depth': 1.0})['Mesh']
    pipe = t.setmat(t.xform(pipe, t=(0, 0, 0.5)), M['pipe'])
    dp_pts = t.set_pos(sp, pos=start + dvec * 0.25 + left * 0.09)
    pipes = t.instance(dp_pts, pipe, sel=dp_sel, scale=t.vec(1, 1, z1))
    # wall lanterns (faroles) between the first two bays, above the ground floor
    nb_s = t.maxf(t.floor((L - 0.4) / bay_w), 1.0)
    la_sel = street & exposed_from_ground & nb_s.ge(2) & t.rand(0, 1, id=seg, seed=92).lt(0.6) & A('floors').ge(2)
    la_pts = t.set_pos(sp, pos=start + dvec * (L / nb_s) + t.vec(0, 0, A('ground_h') - 0.35))
    lanterns = t.instance(la_pts, U(t.group(K['lantern'])[0]), sel=la_sel, rot=rot)

    # ------------------------------------------------------------ exterior services: gas pipes + cables
    def tube(r, mat, axis='x', res=8):
        c = t.n('GeometryNodeMeshCylinder', {'Vertices': res, 'Radius': r, 'Depth': 1.0})['Mesh']
        if axis == 'x':
            c = t.xform(c, r=t.euler(0, math.pi / 2, 0))
        elif axis == 'y':
            c = t.xform(c, r=t.euler(math.pi / 2, 0, 0))
        return t.setmat(c, mat)

    floors = A('floors')
    # yellow gas riser (montante de gas) at the end of some street runs, with a branch into every upper floor
    gas_sel = street & exposed_from_ground & win & floors.ge(2) & L.ge(4.0) & t.rand(0, 1, id=seg, seed=95).lt(0.4)
    gx = start + dvec * (L - 0.32)
    riser = t.xform(tube(0.022, M['gas'], 'z'), t=(0, 0.075, 0.5))
    gas_r = t.instance(t.set_pos(sp, pos=gx + t.vec(0, 0, 0.85)), riser, sel=gas_sel, rot=rot,
                       scale=t.vec(1, 1, z1 - 1.45))
    cab = t.join(t.box(-0.26, 0.26, 0.04, 0.17, 0.3, 0.9, M['jbox']),
                 t.box(-0.22, 0.22, 0.17, 0.18, 0.36, 0.84, M['gas']))
    gas_c = t.instance(t.set_pos(sp, pos=gx), cab, sel=gas_sel, rot=rot)
    branch = t.join(t.xform(tube(0.018, M['gas'], 'x'), t=(-0.45, 0.075, 0), s=(0.9, 1, 1)),
                    t.xform(tube(0.018, M['gas'], 'y'), t=(-0.88, 0.04, 0), s=(1, 0.08, 1)),
                    t.box(-0.06, 0.06, 0.05, 0.1, -0.05, 0.05, M['gas']))
    gzf = A('ground_h') + (A('f') - 1.0) * UPPER_H
    gfloor = start + dvec * (L - 0.32) + t.vec(0, 0, gzf + 2.56)
    gas_b = t.instance(t.set_pos(fpt, pos=gfloor), branch,
                       sel=gas_sel & A('f').ge(1.0) & (gzf + 2.56).lt(z1 - 0.6), rot=rot)

    # facade cables (telephone / power) clipped under the first floor band, some also under the cornice
    cab_sel = street & exposed_from_ground & L.ge(2.5) & t.rand(0, 1, id=A('bid'), seed=96).lt(0.75) & \
        t.rand(0, 1, id=seg, seed=97).lt(0.8)
    wire = t.xform(tube(0.011, M['cable'], 'x', 6), t=(0, 0.06, 0))
    cmid = start + dvec * (L * 0.5)
    fc1 = t.instance(t.set_pos(sp, pos=cmid + t.vec(0, 0, A('ground_h') - 0.24)), wire, sel=cab_sel, rot=rot,
                     scale=t.vec(L + 0.12, 1, 1))
    fc1b = t.instance(t.set_pos(sp, pos=cmid + t.vec(0, 0, A('ground_h') - 0.29)), wire,
                      sel=cab_sel & t.rand(0, 1, id=seg, seed=98).lt(0.45), rot=rot, scale=t.vec(L + 0.12, 1, 1))
    fc2 = t.instance(t.set_pos(sp, pos=cmid + t.vec(0, 0, z1 - t.switch('FLOAT', roof_flat, 0.36, 0.54))), wire,
                     sel=street & win & floors.ge(2) & L.ge(2.5) & t.rand(0, 1, id=seg, seed=99).lt(0.35), rot=rot,
                     scale=t.vec(L + 0.12, 1, 1))
    # junction box + vertical drop to a meter box near the ground
    jb = t.join(t.box(-0.12, 0.12, 0.03, 0.11, -0.17, 0.12, M['jbox']),
                t.xform(tube(0.01, M['cable'], 'z', 6), t=(0.06, 0.06, -0.17 - 0.5), s=(1, 1, 1.0)))
    jfrac = t.rand(0.2, 0.8, id=seg, seed=100)
    jpos = start + dvec * (L * jfrac) + t.vec(0, 0, A('ground_h') - 0.24)
    jsel = cab_sel & t.rand(0, 1, id=seg, seed=101).lt(0.6)
    jboxes = t.instance(t.set_pos(sp, pos=jpos), jb, sel=jsel, rot=rot)
    drop_len = A('ground_h') - 0.24 - 0.17 - 1.9
    drop = t.xform(tube(0.01, M['cable'], 'z', 6), t=(0.06, 0.06, 0.5))
    drops = t.instance(t.set_pos(sp, pos=jpos - t.vec(0, 0, 0.17 + drop_len)), drop,
                       sel=jsel & t.rand(0, 1, id=seg, seed=102).lt(0.6), rot=rot, scale=t.vec(1, 1, drop_len))
    mbox = t.box(-0.17, 0.17, 0.03, 0.15, -0.45, 0.0, M['jbox'])
    mboxes = t.instance(t.set_pos(sp, pos=jpos - t.vec(0, 0, 0.17 + drop_len)), mbox,
                        sel=jsel & t.rand(0, 1, id=seg, seed=102).lt(0.6), rot=rot)

    # sagging cables slung across the street to the facing building (ray cast against all footprints)
    target = t.n('GeometryNodeExtrudeMesh', {'Mesh': fp_all, 'Offset': t.vec(0, 0, A('height')), 'Individual': False},
                 mode='FACES')['Mesh']
    xs_sel = street & exposed_from_ground & floors.ge(2) & L.ge(3.5) & t.rand(0, 1, id=seg, seed=103).lt(0.3)
    zc = t.minf(A('ground_h') + 2.55, z1 - 0.7)
    src = start + dvec * (L * t.rand(0.25, 0.75, id=seg, seed=104)) + left * 0.06 + t.vec(0, 0, zc)
    rc = t.n('GeometryNodeRaycast', {'Target Geometry': target, 'Source Position': src, 'Ray Direction': left,
                                     'Ray Length': 26.0})
    xp = t.store(sp, 'c_a', src, 'FLOAT_VECTOR')
    xp = t.store(xp, 'c_b', rc['Hit Position'] + rc['Hit Normal'] * 0.06, 'FLOAT_VECTOR')
    xp = t.store(xp, 'c_ok', xs_sel & rc['Is Hit'] & rc['Hit Distance'].gt(3.5), 'BOOLEAN')
    xp = t.separate(xp, A('c_ok', 'BOOLEAN'), 'POINT')[0]
    nstr = t.switch('FLOAT', t.rand(0, 1, id=seg, seed=105).lt(0.5), 1.0, 2.0)
    sd = t.n('GeometryNodeDuplicateElements', {'Geometry': xp, 'Amount': nstr}, domain='POINT')
    xp = t.store(sd['Geometry'], 'strand', sd['Duplicate Index'], 'FLOAT', 'POINT')
    xp = t.store(xp, 'cid', t.index(), 'INT', 'POINT')
    NS = 18
    kd = t.n('GeometryNodeDuplicateElements', {'Geometry': xp, 'Amount': NS}, domain='POINT')
    xp = t.store(kd['Geometry'], 'k', kd['Duplicate Index'], 'FLOAT', 'POINT')
    u = A('k') / float(NS - 1)
    ca, cb = A('c_a', 'FLOAT_VECTOR'), A('c_b', 'FLOAT_VECTOR')
    span = t.vmath('DISTANCE', ca, cb)
    sag = (0.25 + span * 0.025 + A('strand') * 0.12) * 4.0 * u * (1.0 - u)
    cpos = ca + (cb - ca) * u - t.vec(0, 0, sag + A('strand') * 0.14)
    xp = t.set_pos(xp, pos=cpos)
    xc = t.n('GeometryNodePointsToCurves', {'Points': xp, 'Curve Group ID': A('cid', 'INT'), 'Weight': A('k')})[0]
    prof_c = t.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 6, 'Radius': 0.009})[0]
    xcables = t.setmat(t.n('GeometryNodeCurveToMesh', {'Curve': xc, 'Profile Curve': prof_c})[0], M['cable'])
    services = t.join(gas_r, gas_c, gas_b, fc1, fc1b, fc2, jboxes, drops, mboxes, xcables)

    # ------------------------------------------------------------ pitched roofs (per part, boolean half-space intersection)
    pitched = t.separate(fp, A('roof').gt(0.5), 'FACE')[0]
    roofs = pitched_roofs(t, pitched, M)
    for w in range(nw):
        roofs = t.setmat(roofs, walls[w], sel=A('wallmat').eq(w))
    nz = t.normal().z
    tilevar = A('tilevar').gt(0.5)
    roofs = t.setmat(roofs, M['roof_tile'], sel=nz.gt(0.3) & (~tilevar))
    roofs = t.setmat(roofs, M['roof_tile2'], sel=nz.gt(0.3) & tilevar)
    roofs = t.setmat(roofs, M['roof_flat'], sel=nz.gt(0.995))
    roofs = t.setmat(roofs, M['soffit'], sel=nz.lt(-0.3))

    # ridge / hip caps (cumbreras): convex edges between two sloped tile faces
    roofs = t.store(roofs, 'slope', nz.gt(0.3) & nz.lt(0.99), 'FLOAT', 'FACE')
    ea = t.n('GeometryNodeInputMeshEdgeAngle')
    nbr = t.n('GeometryNodeInputMeshEdgeNeighbors')['Face Count']
    slope_e = t.n('GeometryNodeFieldOnDomain', {'Value': A('slope')}, domain='EDGE', data_type='FLOAT')[0]
    ridge_sel = nbr.eq(2) & slope_e.gt(0.99) & ea['Signed Angle'].gt(0.12)
    ridge_c = t.n('GeometryNodeMeshToCurve', {'Mesh': roofs, 'Selection': ridge_sel})[0]
    ridge_c = t.set_pos(ridge_c, offset=(0, 0, 0.03))
    prof = t.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 10, 'Radius': 0.11})[0]
    ridges = t.n('GeometryNodeCurveToMesh', {'Curve': ridge_c, 'Profile Curve': prof, 'Fill Caps': True})[0]
    ridges = t.setmat(ridges, M['roof_tile2'])

    # chimneys on tiled roofs
    ch_pts = t.n('GeometryNodeDistributePointsOnFaces', {'Mesh': roofs, 'Selection': nz.gt(0.3) & nz.lt(0.99),
                                                         'Distance Min': 5.0, 'Density Max': 0.025,
                                                         'Seed': 3}, distribute_method='POISSON')['Points']
    chimneys = t.pick_instance(ch_pts, [t.group(g)[0] for g in K['chimneys']], A('wallmat'),
                               sel=t.rand(0, 1, id=t.index(), seed=71).lt(0.55), rot=t.euler(0, 0, A('theta0')))

    # ------------------------------------------------------------ flat roof clutter
    tops = t.separate(mass, is_top & A('roof').lt(0.5), 'FACE')[0]
    rp = t.n('GeometryNodeDistributePointsOnFaces', {'Mesh': tops, 'Distance Min': 2.6, 'Density Max': 0.09,
                                                     'Seed': 5}, distribute_method='POISSON')['Points']
    prox = t.n('GeometryNodeProximity', {'Geometry': fp, 'Sample Position': t.pos() - t.vec(0, 0, t.pos().z)},
               target_element='EDGES')['Distance']
    rp = t.store(rp, 'edge_d', prox, 'FLOAT', 'POINT')
    rp = t.delete(rp, A('edge_d').lt(1.3), 'POINT')
    rr = t.rand(0, 1, id=t.index(), seed=81)
    rprops = t.pick_instance(rp, [U(t.group(g)[0]) for g in K['roof_props']],
                             t.floor(t.rand(0, len(K['roof_props']) - 0.001, id=t.index(), seed=82)),
                             sel=rr.lt(0.4), rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=83)))
    stairs = t.pick_instance(rp, [t.group(g)[0] for g in K['stairs']], A('wallmat'),
                             sel=rr.ge(0.88) & A('edge_d').ge(2.6), rot=t.euler(0, 0, t.rand(0, 6.28, id=t.index(), seed=84)))

    # ------------------------------------------------------------ booleans
    # EXACT solver: Manifold silently dropped most walls of some multi-part buildings (e.g. 1854001PB8215S in
    # Huelva: 478 m2 of wall instead of ~6100 m2 -> a see-through building)
    solid = t.boolean('UNION', bs=[mass, plinth, bands, shopband] + corn, solver='EXACT')
    shell = t.boolean('DIFFERENCE', a=solid, bs=[cutters], solver='EXACT')
    # Manifold boolean scrambles material slots -> re-assign from the 'mid' face attribute
    for m in walls + [M['roof_flat'], M['concrete'], M['medianera'], M['granite'], M['stone'], M['cornice']]:
        shell = t.setmat(shell, m, sel=A('mid').eq(MID[m.name]))

    # (sidewalks, curbs and roads are generated by the site tree from OSM, see site_tree.py)
    # ------------------------------------------------------------ levels of detail (Switch is lazy: only the
    # requested level is evaluated, LOD2 never runs the booleans)
    detail = t.realize(t.join(shell, ridges, parapet, coping, pipes, services, roofs, shutters, stairs, chimneys))
    lod0 = t.join(U(detail), t.realize(plants))
    lod0_kits = t.join(elements, blinds, awnings, acs, sign_text, lanterns, shutters_w, rprops)
    # LOD1 (~70-260 m): no plants, ACs, pipes, cables, gas risers, lanterns, antennas; lighter railings
    d1 = t.realize(t.join(shell, ridges, parapet, coping, roofs, shutters, stairs, chimneys))
    lod1 = U(d1)
    lod1_kits = t.join(elements_l1, blinds, awnings, sign_text, shutters_w)
    # LOD2 (> 260 m): massing without booleans + trims + roofs + flat window decals
    m2 = mass
    for m in walls + [M['roof_flat'], M['concrete'], M['medianera']]:
        m2 = t.setmat(m2, m, sel=A('mid').eq(MID[m.name]))
    d2 = t.realize(t.join(m2, plinth, bands, shopband, corn[2], corn[3], parapet, coping, roofs, decals))
    lod2 = t.group(uv_tree, {'Geometry': d2})[0]
    lod = t.inp('LOD')
    # Kits = True: only the instanced kit pieces of that level (a separate object: the glTF exporter fails on
    # objects that output a mesh and instances together)
    kits = t.inp('Kits')
    result = t.switch('GEOMETRY', kits,
                      t.switch('GEOMETRY', lod.ge(1), lod0, t.switch('GEOMETRY', lod.ge(2), lod1, lod2)),
                      t.switch('GEOMETRY', lod.ge(1), lod0_kits, lod1_kits))
    t.out(Geometry=result)
    return t.tree




def pitched_roofs(t, faces, M):
    """For each part face: start from a box, intersect with one half-space per footprint edge:
    a vertical plane (offset outward by the overhang on eave edges) and, on eave edges, the roof
    slope plane. Convex footprints only (prep.py guarantees)."""
    nodes, links = t.nodes, t.links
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
    cap = 2.6
    size = (mx - mn) + t.vec(2 * OVERHANG + 1, 2 * OVERHANG + 1, 0)
    size = t.vec(size.x, size.y, cap + 0.2)
    ctr = (mn + mx) * 0.5
    ctr = t.vec(ctr.x, ctr.y, E + (cap - 0.2) / 2)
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
    o = eave * OVERHANG
    mid = (a + b) * 0.5
    mid = t.vec(mid.x, mid.y, 0)
    big = t.n('GeometryNodeMeshCube', {'Size': (300, 300, 300)})[0]
    vc = t.xform(big, t=mid + nrm * o - nrm * 150.0, r=t.euler(0, 0, th))
    g1 = t.boolean('INTERSECT', bs=[geo, vc])
    tp, cp = math.tan(PITCH), math.cos(PITCH)
    q = mid + nrm * o + t.vec(0, 0, E + 0.06 - o * tp)
    N = nrm * math.sin(PITCH) + t.vec(0, 0, cp)
    sc = t.xform(big, t=q - N * 150.0, r=t.euler(PITCH, 0, th))
    g2 = t.boolean('INTERSECT', bs=[g1, sc])
    nxt = t.switch('GEOMETRY', eave.gt(0.5), g1, g2)
    t.set(rout.inputs['Geometry'], nxt)
    roof = S(t, rout.outputs['Geometry'])
    # per-part attributes for materials and chimneys
    a0 = t.sample_index(el, t.pos(), 0, 'FLOAT_VECTOR', 'CORNER')
    b0 = t.sample_index(el, t.pos(), 1, 'FLOAT_VECTOR', 'CORNER')
    d0 = b0 - a0
    roof = t.store(roof, 'wallmat', wm, 'FLOAT', 'FACE')
    roof = t.store(roof, 'tilevar', t.rand(0, 1, id=bid, seed=91).gt(0.6), 'FLOAT', 'FACE')
    roof = t.store(roof, 'theta0', t.atan2(d0.y, d0.x), 'FLOAT', 'FACE')
    gen_in = [s for s in fout.inputs if s.name == 'Geometry'][-1]
    t.set(gen_in, roof)
    gen_out = [s for s in fout.outputs if s.name == 'Geometry'][-1]
    return S(t, gen_out)
