"""Street props as Geometry Nodes groups, each in up to 3 levels of detail (LOD0 close, LOD1 mid, LOD2 far).

Origin at ground level, +Z up, +X along the curb (direction of the curb line), +Y towards the road.

Trees are grown in GN: a noisy trunk, scaffold branches sampled along it (golden-angle azimuths, elevation
and length by height), secondary branches sampled along the scaffolds, bark UVs from the spline length,
and alpha-tested foliage cards (twig clusters from textures/generated/foliage_*.png) on the outer branches,
with normals bent away from the crown centre so the crown shades as a volume.
"""
import math
from gn import Tree

UV = None      # SB_PlanarUV node group (set by build_all): box-projected UVs for textured kit parts
GOLDEN = 2.39996323

# species: plane tree (platano de sombra), sophora (acacia del Japon), privet (aligustre)
SPECIES = [
    # crown = ellipsoid envelope (centre height above the trunk base, radii xy / z) filled with foliage cards
    dict(name='Plane', trunk=3.1, lead=4.4, r0=0.19, np=10, f0=0.38, f1=0.97, el=(0.55, 1.2), lp=3.9, top=0.5,
         droop=0.3, ns=9, ls=1.9, nleaf=14, card=0.52, wob=0.35, cz=6.6, crx=3.7, crz=3.0, ncard=4200),
    dict(name='Sophora', trunk=2.4, lead=3.0, r0=0.16, np=9, f0=0.42, f1=0.97, el=(0.35, 1.0), lp=3.4, top=0.65,
         droop=0.5, ns=8, ls=1.6, nleaf=13, card=0.55, wob=0.45, cz=5.2, crx=3.4, crz=2.3, ncard=3700),
    dict(name='Privet', trunk=1.8, lead=1.9, r0=0.1, np=8, f0=0.35, f1=0.97, el=(0.55, 1.25), lp=1.8, top=0.7,
         droop=0.15, ns=6, ls=0.9, nleaf=10, card=0.44, wob=0.25, cz=3.4, crx=1.9, crz=1.7, ncard=3400),
]
LODS = 3


def _cyl(t, r, z0, z1, mat, res=12, x=0.0, y=0.0):
    c = t.n('GeometryNodeMeshCylinder', {'Vertices': res, 'Radius': r, 'Depth': z1 - z0})['Mesh']
    return t.setmat(t.xform(c, t=(x, y, (z0 + z1) / 2)), mat)


def _cone(t, r0, r1, z0, z1, mat, res=12, x=0.0, y=0.0):
    # NB: the GN Cone primitive has its base at z=0 (not centred like the cylinder)
    c = t.n('GeometryNodeMeshCone', {'Vertices': res, 'Radius Bottom': r0, 'Radius Top': r1, 'Depth': z1 - z0})['Mesh']
    return t.setmat(t.xform(c, t=(x, y, z0)), mat)


def _sphere(t, r, z, mat, sx=1.0, sy=1.0, sz=1.0, x=0.0, y=0.0, seg=12, rings=8):
    s = t.n('GeometryNodeMeshUVSphere', {'Segments': seg, 'Radius': r, 'Rings': rings})['Mesh']
    return t.setmat(t.xform(s, t=(x, y, z), s=(sx, sy, sz)), mat)


def _uv(t, geo):
    return t.group(UV, {'Geometry': geo})[0] if UV is not None else geo


def _res(lod, r0, r1, r2):
    return (r0, r1, r2)[min(lod, 2)]


# ======================================================================== trees
def _noise_vec(t, pos, scale, seed):
    nz = t.n('ShaderNodeTexNoise', {'Vector': pos, 'W': float(seed), 'Scale': scale, 'Detail': 1.5},
             noise_dimensions='4D')['Color']
    return t.vmath('SUBTRACT', nz, (0.5, 0.5, 0.5))


def _unit_line(t, n):
    c = t.n('GeometryNodeCurvePrimitiveLine', {'Start': (0, 0, 0), 'End': (0, 0, 1)})[0]
    return t.n('GeometryNodeResampleCurve', {'Curve': c, 'Count': n})[0]


def _align_z(t, vec, roll=None):
    r = t.euler(0, 0, roll) if roll is not None else t.euler(0, 0, 0)
    return t.n('FunctionNodeAlignRotationToVector', {'Rotation': r, 'Vector': vec}, axis='Z')['Rotation']


def _rand_unit(t, idx, seed):
    v = t.rand((-1, -1, -1), (1, 1, 1), id=idx, seed=seed, typ='FLOAT_VECTOR')
    return t.vmath('NORMALIZE', v)


def _tube(t, crv, res, mat, uv_v=1.3):
    """curve -> bark mesh with UVs (u around, v = metres along / uv_v)"""
    sp = t.n('GeometryNodeSplineParameter')
    crv = t.store(crv, 'bv', sp['Length'], 'FLOAT', 'POINT')
    prof = t.n('GeometryNodeCurveArc', {'Resolution': res + 1, 'Radius': 1.0, 'Sweep Angle': 2 * math.pi}, mode='RADIUS')['Curve']
    prof = t.store(prof, 'bu', t.n('GeometryNodeSplineParameter')['Factor'], 'FLOAT', 'POINT')
    # Blender 5.x: the profile is scaled by the 'Scale' input (default 1), not implicitly by the curve radius
    m = t.n('GeometryNodeCurveToMesh', {'Curve': crv, 'Profile Curve': prof, 'Fill Caps': False,
                                        'Scale': t.n('GeometryNodeInputRadius')[0]})[0]
    m = t.store(m, 'UVMap', t.vec(t.attr('bu') * 2.0, t.attr('bv') / uv_v, 0), 'FLOAT2', 'CORNER')
    return t.setmat(m, mat)


def _card(t, k, mat):
    """foliage card, 1 x 1, pivot at the bottom centre, in the XZ plane (up = +Z), atlas cell k of 2x2"""
    g = t.n('GeometryNodeMeshGrid', {'Size X': 1.0, 'Size Y': 1.0, 'Vertices X': 2, 'Vertices Y': 2})
    u0, v0 = (k % 2) * 0.5, 0.5 - (k // 2) * 0.5
    uv = g['UV Map']
    m = t.store(g['Mesh'], 'UVMap', t.vec(t.sep(uv)[0] * 0.5 + u0, t.sep(uv)[1] * 0.5 + v0, 0), 'FLOAT2', 'CORNER')
    m = t.xform(m, t=(0, 0.5, 0))
    m = t.xform(m, r=t.euler(math.pi / 2, 0, 0))
    return t.setmat(m, mat)


def kit_tree(name, M, sp, lod, var=0):
    P = SPECIES[sp]
    t = Tree(name, outs=[('Geometry', 'GEO')])
    bark, leaf = M['bark_sp'][sp], M['foliage'][sp]
    s0 = 100 * sp + 17 * var                         # seed base
    tr, br, sr = _res(lod, 10, 7, 5), _res(lod, 6, 4, 3), _res(lod, 4, 3, 3)
    H = P['trunk'] + P['lead']

    # ---- trunk: noisy line, radius tapering, flared base
    trunk = t.n('GeometryNodeCurvePrimitiveLine', {'Start': (0, 0, -0.1), 'End': (0, 0, H)})[0]
    trunk = t.n('GeometryNodeResampleCurve', {'Curve': trunk, 'Count': 14})[0]
    f = t.n('GeometryNodeSplineParameter')['Factor']
    wob = _noise_vec(t, t.pos(), 0.25, s0 + 1)
    trunk = t.set_pos(trunk, offset=t.vmath('MULTIPLY', wob, t.vec(P['wob'] * 2, P['wob'] * 2, 0)) * f)
    rad = P['r0'] * (1.0 - 0.55 * f) + P['r0'] * 0.6 * t.maxf(0.0, 1.0 - f * 14.0)
    trunk = t.n('GeometryNodeSetCurveRadius', {'Curve': trunk, 'Radius': rad})[0]

    # ---- scaffold branches sampled along the upper trunk
    n_p = P['np']
    pts = t.line_points(n_p, (0, 0, 0), (0, 0, 0))
    i = t.index()
    fi = t.math('DIVIDE', i, float(max(n_p - 1, 1)))
    ft = P['f0'] + (P['f1'] - P['f0']) * fi
    smp = t.n('GeometryNodeSampleCurve', {'Curves': trunk, 'Factor': ft}, mode='FACTOR')
    az = i * GOLDEN + t.rand(-0.35, 0.35, id=i, seed=s0 + 2)
    el = P['el'][0] + (P['el'][1] - P['el'][0]) * fi + t.rand(-0.15, 0.15, id=i, seed=s0 + 3)
    ce = t.math('COSINE', el)
    d = t.vec(t.math('COSINE', az) * ce, t.math('SINE', az) * ce, t.math('SINE', el))
    L = P['lp'] * (1.0 + (P['top'] - 1.0) * fi) * t.rand(0.8, 1.15, id=i, seed=s0 + 4)
    rb = P['r0'] * (1.0 - 0.55 * ft) * 0.62
    pts = t.set_pos(pts, pos=smp['Position'])
    pts = t.store(pts, 'L', L, 'FLOAT', 'POINT')
    pts = t.store(pts, 'rb', rb, 'FLOAT', 'POINT')
    prim = t.realize(t.instance(pts, _unit_line(t, 9), rot=_align_z(t, d), scale=L))
    f = t.n('GeometryNodeSplineParameter')['Factor']
    Lf = t.attr('L')
    bend = t.vec(0, 0, -P['droop'] * 0.25) * (Lf * f * f) + _noise_vec(t, t.pos(), 0.5, s0 + 5) * (Lf * 0.35 * f)
    prim = t.set_pos(prim, offset=bend)
    prim = t.store(prim, 'bf', f, 'FLOAT', 'POINT')
    prim = t.n('GeometryNodeSetCurveRadius', {'Curve': prim, 'Radius': t.attr('rb') * (1.0 - 0.72 * f)})[0]

    parts = [_tube(t, trunk, tr, bark), _tube(t, prim, br, bark)]
    leaf_hosts = []

    # ---- secondary branches (LOD0/1)
    if lod <= 1:
        ns = P['ns'] if lod == 0 else max(3, P['ns'] // 2)
        sp_ = t.n('GeometryNodeCurveToPoints', {'Curve': prim, 'Count': ns + 2}, mode='COUNT')
        spts = t.store(sp_['Points'], 'tg', sp_['Tangent'], 'FLOAT_VECTOR', 'POINT')
        bf = t.attr('bf')
        j = t.index()
        spts = t.delete(spts, bf.lt(0.22) | bf.gt(0.96) | t.rand(0, 1, id=j, seed=s0 + 6).gt(0.88), 'POINT')
        d2 = t.vmath('NORMALIZE', t.attr('tg', 'FLOAT_VECTOR') * 0.7 + _rand_unit(t, j, s0 + 7) * 0.95 + t.vec(0, 0, 0.35))
        L2 = P['ls'] * (t.attr('L') / P['lp']) * t.rand(0.65, 1.1, id=j, seed=s0 + 8) * (1.0 - 0.45 * bf)
        spts = t.store(spts, 'L', L2, 'FLOAT', 'POINT')
        spts = t.store(spts, 'rb', t.attr('rb') * (1.0 - 0.72 * bf) * 0.6, 'FLOAT', 'POINT')
        sec = t.realize(t.instance(spts, _unit_line(t, 6), rot=_align_z(t, d2), scale=L2))
        f = t.n('GeometryNodeSplineParameter')['Factor']
        sec = t.set_pos(sec, offset=t.vec(0, 0, -P['droop'] * 0.2) * (t.attr('L') * f * f) +
                        _noise_vec(t, t.pos(), 1.1, s0 + 9) * (t.attr('L') * 0.4 * f))
        sec = t.store(sec, 'bf', f, 'FLOAT', 'POINT')
        sec = t.n('GeometryNodeSetCurveRadius', {'Curve': sec, 'Radius': t.maxf(t.attr('rb') * (1.0 - 0.8 * f), 0.008)})[0]
        parts.append(_tube(t, sec, sr, bark))
        nl = P['nleaf'] if lod == 0 else max(3, int(P['nleaf'] * 0.45))
        a = t.n('GeometryNodeCurveToPoints', {'Curve': sec, 'Count': nl}, mode='COUNT')['Points']
        leaf_hosts.append(t.delete(a, t.attr('bf').lt(0.15), 'POINT'))
        a2 = t.n('GeometryNodeCurveToPoints', {'Curve': prim, 'Count': 7}, mode='COUNT')['Points']
        leaf_hosts.append(t.delete(a2, t.attr('bf').lt(0.62), 'POINT'))
        card_s = P['card'] * (1.0 if lod == 0 else 1.5)
    else:
        a2 = t.n('GeometryNodeCurveToPoints', {'Curve': prim, 'Count': 8}, mode='COUNT')['Points']
        leaf_hosts.append(t.delete(a2, t.attr('bf').lt(0.35), 'POINT'))
        card_s = P['card'] * 2.5

    # ---- foliage cards: on the outer branches (LOD0) + on a noisy crown envelope (all LODs, same silhouette)
    crown_c = t.vec(0, 0, P['cz'])
    cards_geo = [_card(t, c, leaf) for c in range(4)]

    def place(pts, size, seed):
        k = t.index()
        out = t.vmath('NORMALIZE', t.pos() - crown_c)
        dirc = t.vmath('NORMALIZE', out * 0.85 + _rand_unit(t, k, seed) * 0.6 + t.vec(0, 0, 0.3))
        rot = _align_z(t, dirc, roll=t.rand(0, 6.283, id=k, seed=seed + 1))
        scl = t.rand(0.75, 1.25, id=k, seed=seed + 2) * size
        cell = t.floor(t.rand(0, 3.999, id=k, seed=seed + 3))
        return t.realize(t.pick_instance(pts, cards_geo, cell, rot=rot, scale=scl))

    groups = []
    if lod == 0:
        groups.append(place(t.join(*leaf_hosts), P['card'] * 0.85, s0 + 10))
    n_env = int(P['ncard'] * (1.0, 0.24, 0.09)[lod])
    env_s = P['card'] * (.78, 1.45, 2.4)[lod]
    sph = t.n('GeometryNodeMeshIcoSphere', {'Radius': 1.0, 'Subdivisions': 3})['Mesh']
    ep = t.n('GeometryNodeDistributePointsOnFaces', {'Mesh': sph, 'Density': n_env / 12.566, 'Seed': s0 + 20})['Points']
    e = t.pos()
    # the crown is a heap of boughs with gaps between them, not a ball
    lump = 1.0 + (t.n('ShaderNodeTexNoise', {'Vector': e, 'W': float(s0), 'Scale': 1.2}, noise_dimensions='4D')['Factor'] - 0.5) * 0.7 + \
        (t.n('ShaderNodeTexNoise', {'Vector': e, 'W': float(s0 + 3), 'Scale': 3.4}, noise_dimensions='4D')['Factor'] - 0.5) * 0.55
    depth = lump * t.rand(0.62, 1.0, id=t.index(), seed=s0 + 21)
    ep = t.set_pos(ep, pos=t.vec(e.x * P['crx'], e.y * P['crx'], e.z * P['crz']) * depth + crown_c)
    ep = t.delete(ep, t.pos().z.lt(P['trunk'] + 0.6), 'POINT')
    groups.append(place(ep, env_s, s0 + 30))
    cards = t.join(*groups)
    # crown-volume normals: the direction from the crown centre (flattened ellipsoid) -> soft volumetric shading
    vol = t.vmath('NORMALIZE', t.vmath('DIVIDE', t.pos() - crown_c, (P['crx'], P['crx'], P['crz'])))
    cards = set_normals(t, cards, vol)

    t.out(Geometry=t.join(*(parts + [cards])))
    return t.tree


def set_normals(t, mesh, vec):
    """custom normals (Blender 4.5+ 'Set Mesh Normal', free mode); no-op if unavailable"""
    try:
        nd = t.n('GeometryNodeSetMeshNormal', None)
        for mode in ('FREE', 'CUSTOM'):
            try:
                nd.node.mode = mode
                break
            except Exception:
                pass
        try:
            nd.node.domain = 'POINT'
        except Exception:
            pass
        t.set(nd.i('Mesh'), mesh)
        sock = [s for s in nd.node.inputs if s.type == 'VECTOR' and s.enabled]
        if not sock:
            return mesh
        t.set(sock[0], vec)
        return nd[0]
    except Exception:
        return mesh


def kit_tree_pit(name, M, lod):
    """alcorque: square tree pit with granite curb, soil and a cast-iron grate ring"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    c = M['road_curb']
    parts = [t.box(-0.6, 0.6, -0.6, 0.6, -0.03, 0.115, M['dirt']),
             t.box(-0.68, 0.68, -0.68, -0.6, -0.05, 0.16, c), t.box(-0.68, 0.68, 0.6, 0.68, -0.05, 0.16, c),
             t.box(-0.68, -0.6, -0.6, 0.6, -0.05, 0.16, c), t.box(0.6, 0.68, -0.6, 0.6, -0.05, 0.16, c)]
    if lod == 0:
        for k in range(8):                     # grate bars around the trunk
            a = k / 8 * math.pi
            bar = t.n('GeometryNodeMeshCube', {'Size': (1.12, 0.035, 0.02)})[0]
            parts.append(t.setmat(t.xform(bar, t=(0, 0, 0.13), r=t.euler(0, 0, a)), M['iron_grate']))
    t.out(Geometry=_uv(t, t.join(*parts)))
    return t.tree


# ======================================================================== furniture
def kit_bollard(name, M, lod):
    """cast-iron Madrid bollard: tapered shaft, collar ring, domed head"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    m = M['bollard']
    r = _res(lod, 14, 8, 6)
    parts = [_cone(t, 0.075, 0.062, -0.05, 0.72, m, r), _sphere(t, 0.066, 0.78, m, sz=0.75, seg=r, rings=max(4, r // 2))]
    if lod == 0:
        parts += [_cyl(t, 0.085, 0.0, 0.05, m, r), _cyl(t, 0.074, 0.62, 0.66, m, r), _cyl(t, 0.07, 0.72, 0.76, m, r),
                  _sphere(t, 0.022, 0.84, m, seg=8, rings=5)]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_bench(name, M, lod):
    """wooden-slat bench on two cast-iron frames; the sitter faces -Y (away from the road)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    w, ir = M['bench_wood'], M['bollard']
    parts = []
    for x in (-0.75, 0.75):
        parts += [t.box(x - 0.03, x + 0.03, -0.22, -0.16, 0.0, 0.44, ir),
                  t.box(x - 0.03, x + 0.03, 0.18, 0.24, 0.0, 0.44, ir),
                  t.box(x - 0.03, x + 0.03, -0.24, 0.26, 0.40, 0.45, ir)]
        back = t.n('GeometryNodeMeshCube', {'Size': (0.05, 0.05, 0.5)})[0]
        parts.append(t.setmat(t.xform(back, t=(x, 0.27, 0.66), r=t.euler(-0.22, 0, 0)), ir))
    if lod == 0:
        for i in range(4):
            y = -0.2 + i * 0.12
            parts.append(t.box(-0.95, 0.95, y, y + 0.09, 0.45, 0.49, w))
        for i in range(3):
            z = 0.56 + i * 0.13
            slat = t.n('GeometryNodeMeshCube', {'Size': (1.9, 0.035, 0.09)})[0]
            parts.append(t.setmat(t.xform(slat, t=(0, 0.25 + (z - 0.56) * 0.22, z), r=t.euler(-0.22, 0, 0)), w))
    else:
        parts.append(t.box(-0.95, 0.95, -0.2, 0.25, 0.45, 0.49, w))
        slab = t.n('GeometryNodeMeshCube', {'Size': (1.9, 0.035, 0.36)})[0]
        parts.append(t.setmat(t.xform(slab, t=(0, 0.28, 0.7), r=t.euler(-0.22, 0, 0)), w))
    t.out(Geometry=_uv(t, t.join(*parts)))
    return t.tree


def kit_bin(name, M, lod):
    """papelera: slotted cylindrical bin hanging from a short post"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    m, d = M['bin'], M['bollard']
    r = _res(lod, 18, 10, 6)
    parts = [_cyl(t, 0.025, -0.05, 1.05, d, 8 if lod == 0 else 5, y=-0.04), _cyl(t, 0.17, 0.42, 0.95, m, r, y=0.16)]
    if lod == 0:
        parts += [_cyl(t, 0.18, 0.93, 0.97, d, r, y=0.16), _cyl(t, 0.18, 0.42, 0.45, d, r, y=0.16)]
        for i in range(10):
            a = i / 10 * 2 * math.pi
            x, y = math.cos(a) * 0.172, 0.16 + math.sin(a) * 0.172
            parts.append(t.box(x - 0.012, x + 0.012, y - 0.012, y + 0.012, 0.47, 0.91, d))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_fountain(name, M, lod):
    """fuente de agua: cast-iron column with a small basin"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    m = M['fountain']
    r = _res(lod, 16, 10, 6)
    parts = [_cyl(t, 0.2, -0.05, 0.08, m, r), _cone(t, 0.14, 0.1, 0.08, 0.95, m, r),
             _cyl(t, 0.16, 0.95, 1.02, m, r), _cyl(t, 0.24, 0.55, 0.6, m, r, y=0.22)]
    if lod == 0:
        parts += [_sphere(t, 0.1, 1.08, m, sz=0.8), t.box(-0.02, 0.02, 0.08, 0.2, 0.85, 0.89, M['pipe'])]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_container(name, M, v, lod):
    """Madrid waste containers. v: 0 glass igloo (green), 1 paper igloo (blue), 2 packaging (yellow lid),
    3 organic (brown lid), 4 rest (grey-green lid). Long side along X."""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    r = _res(lod, 20, 12, 8)
    parts = []
    if v <= 1:
        m = M['igloo'][v]
        parts += [_cyl(t, 0.74, -0.03, 0.12, M['cont_base'], r), _cone(t, 0.78, 0.72, 0.12, 1.05, m, r),
                  _sphere(t, 0.72, 1.05, m, sz=0.55, seg=r, rings=max(4, r // 3))]
        if lod <= 1:
            parts += [_cyl(t, 0.05, 1.42, 1.62, M['steel'], 8), _sphere(t, 0.09, 1.66, M['steel'], seg=8, rings=4, sz=0.6)]
        if lod == 0:
            for a in (0.0, math.pi):            # bottle / paper openings
                hole = _cyl(t, 0.11 if v == 0 else 0.07, -0.02, 0.02, M['cont_hole'], 12)
                hole = t.xform(t.xform(hole, r=t.euler(0, math.pi / 2, 0)), t=(0.765, 0, 0.92))
                parts.append(t.xform(hole, r=t.euler(0, 0, a)))
    else:
        lid = M['cont_lid'][v - 2]
        body = M['cont_body']
        parts += [_cone_box(t, 1.34, 1.0, 1.24, 0.94, 0.12, 1.2, body),
                  t.box(-0.69, 0.69, -0.53, 0.53, 1.2, 1.3, lid)]
        if lod <= 1:
            parts.append(t.box(-0.7, 0.7, -0.6, -0.5, 1.05, 1.12, body))           # handle bar (road side)
        if lod == 0:
            for x in (-0.55, 0.55):
                for y in (-0.38, 0.38):
                    wh = _cyl(t, 0.08, -0.04, 0.0, M['rubber'], 10)
                    parts.append(t.xform(t.xform(wh, r=t.euler(math.pi / 2, 0, 0)), t=(x, y, 0.08)))
            parts.append(t.box(-0.5, 0.5, 0.47, 0.5, 0.75, 1.0, M['cont_label'][v - 2]))
    t.out(Geometry=t.join(*parts))
    return t.tree


def _cone_box(t, x0, y0, x1, y1, z0, z1, mat):
    """box tapered towards the bottom (x0,y0 = top size, x1,y1 = bottom size)"""
    c = t.n('GeometryNodeMeshCube', {'Size': (1, 1, 1)})[0]
    p = t.pos()
    zf = p.z + 0.5                                    # 0 bottom .. 1 top
    sx = x1 + (x0 - x1) * zf
    sy = y1 + (y0 - y1) * zf
    c = t.set_pos(c, pos=t.vec(p.x * sx, p.y * sy, z0 + zf * (z1 - z0)))
    return t.setmat(c, mat)


def kit_bike_rack(name, M, lod):
    """aparcabicis: four galvanised U hoops in a row along X, hoops across the curb (in YZ)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    r = _res(lod, 8, 5, 4)
    # the arc is in XY: rotate it into the YZ plane, centred at z = 0.55
    arc_fix = t.n('GeometryNodeCurveArc', {'Resolution': 10 if lod == 0 else 5, 'Radius': 0.3, 'Sweep Angle': math.pi},
                  mode='RADIUS')['Curve']
    arc_fix = t.xform(t.xform(arc_fix, r=t.euler(math.pi / 2, 0, math.pi / 2)), t=(0, 0, 0.55))
    hoop = t.join(t.n('GeometryNodeCurvePrimitiveLine', {'Start': (0, -0.3, -0.05), 'End': (0, -0.3, 0.55)})[0], arc_fix,
                  t.n('GeometryNodeCurvePrimitiveLine', {'Start': (0, 0.3, 0.55), 'End': (0, 0.3, -0.05)})[0])
    prof = t.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': r, 'Radius': 0.025})[0]
    hm = t.setmat(t.n('GeometryNodeCurveToMesh', {'Curve': hoop, 'Profile Curve': prof})[0], M['steel'])
    parts = [t.xform(hm, t=(x, 0, 0)) for x in (-1.35, -0.45, 0.45, 1.35)]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_sign(name, M, v, lod):
    """traffic sign on a galvanised pole; the face looks along -X (towards traffic moving in +X).
    v: 0 S-13 paso de peatones (square), 1 R-308 estacionamiento prohibido (round)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    r = _res(lod, 10, 6, 4)
    parts = [_cyl(t, 0.032, -0.05, 2.85, M['steel'], r), _sphere(t, 0.035, 2.85, M['steel'], seg=r, rings=3)]
    g = t.n('GeometryNodeMeshGrid', {'Size X': 0.6, 'Size Y': 0.6, 'Vertices X': 2, 'Vertices Y': 2})
    face = t.store(g['Mesh'], 'UVMap', g['UV Map'], 'FLOAT2', 'CORNER')
    face = t.setmat(face, M['sign_face'][v])
    # grid (XY, +Z normal) -> plane YZ facing -X, at x = -0.045 in front of the pole
    face = t.xform(face, r=t.euler(0, -math.pi / 2, 0), t=(-0.045, 0, 2.45))
    back = t.setmat(t.xform(t.n('GeometryNodeMeshGrid', {'Size X': 0.6, 'Size Y': 0.6})['Mesh'],
                            r=t.euler(0, math.pi / 2, 0), t=(-0.04, 0, 2.45)), M['sign_back'])
    if v == 1:
        back = t.delete(back, t.vmath('LENGTH', t.pos() - t.vec(-0.04, 0, 2.45)).gt(0.31), 'POINT')
        disc = t.n('GeometryNodeMeshCircle', {'Vertices': 24 if lod == 0 else 12, 'Radius': 0.3}, fill_type='NGON')['Mesh']
        back = t.setmat(t.xform(disc, r=t.euler(0, math.pi / 2, 0), t=(-0.04, 0, 2.45)), M['sign_back'])
    parts += [face, back]
    if lod == 0:
        parts += [t.box(-0.035, -0.02, -0.04, 0.04, 2.2, 2.26, M['steel']), t.box(-0.035, -0.02, -0.04, 0.04, 2.64, 2.7, M['steel'])]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_meter(name, M, lod):
    """parquimetro (SER regulated parking): ticket machine on a short pedestal"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    b = M['meter']
    parts = [t.box(-0.12, 0.12, -0.1, 0.1, -0.05, 0.85, b), t.box(-0.2, 0.2, -0.15, 0.15, 0.85, 1.55, b),
             t.box(-0.22, 0.22, -0.17, 0.17, 1.55, 1.62, M['meter_top'])]
    if lod == 0:
        parts += [t.box(-0.13, 0.13, 0.15, 0.16, 1.25, 1.45, M['glass']),
                  t.box(-0.15, 0.15, 0.15, 0.17, 1.62, 1.7, M['meter_top']),
                  t.box(-0.06, 0.06, 0.15, 0.17, 1.0, 1.1, M['steel'])]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_planter(name, M, lod):
    """jardinera: concrete planter with a clipped shrub (privet foliage cards)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [_uv(t, t.join(t.box(-0.6, 0.6, -0.3, 0.3, -0.05, 0.5, M['concrete']), t.box(-0.54, 0.54, -0.24, 0.24, 0.5, 0.52, M['dirt'])))]
    n = _res(lod, 40, 16, 6)
    pts = t.n('GeometryNodeDistributePointsOnFaces', {'Mesh': _sphere(t, 1.0, 0.0, M['dirt'], seg=10, rings=6),
                                                     'Density': float(n) / 12.0, 'Seed': 4})['Points']
    p = t.pos()
    pts = t.set_pos(pts, pos=t.vec(p.x * 0.48, p.y * 0.25, 0.75 + p.z * 0.32))
    k = t.index()
    out = t.vmath('NORMALIZE', t.pos() - t.vec(0, 0, 0.75))
    rot = _align_z(t, t.vmath('NORMALIZE', out + t.vec(0, 0, 0.4)), roll=t.rand(0, 6.28, id=k, seed=3))
    s = t.rand(0.4, 0.55, id=k, seed=5) * (1.0 if lod == 0 else 1.6 if lod == 1 else 2.4)
    cards = t.realize(t.pick_instance(pts, [_card(t, c, M['foliage'][2]) for c in range(4)],
                                      t.floor(t.rand(0, 3.99, id=k, seed=6)), rot=rot, scale=s))
    cards = t.xform(cards, t=(0, 0, -0.2))
    cards = set_normals(t, cards, t.vmath('NORMALIZE', t.pos() - t.vec(0, 0, 0.5)))
    t.out(Geometry=t.join(*(parts + [cards])))
    return t.tree


# ======================================================================== registry
# kind -> (category, number of variants, LOD levels available)
KINDS = {0: ('Trees', 6, 3), 1: ('Medium', 1, 2), 2: ('Small', 1, 2), 3: ('Small', 1, 2), 4: ('Medium', 1, 2),
         5: ('Lamps', 1, 3), 6: ('Lamps', 1, 3), 7: ('Medium', 5, 3), 8: ('Medium', 1, 2), 9: ('Small', 2, 2),
         10: ('Medium', 1, 3), 11: ('Trees', 6, 3), 12: ('Small', 1, 2)}
CATEGORIES = ['Trees', 'Lamps', 'Medium', 'Small']


def build_all(M, uv_tree=None):
    """K[(kind, variant, lod)] -> node group (kinds 5/6 are imported models, handled by props_tree)"""
    global UV
    UV = uv_tree
    K = {}
    for lod in range(LODS):
        for sp in range(3):
            for var in range(2):
                g = kit_tree(f'K_Tree_{SPECIES[sp]["name"]}{var}_L{lod}', M, sp, lod, var)
                K[(0, sp * 2 + var, lod)] = g
                K[(11, sp * 2 + var, lod)] = g
        if lod <= 1:
            K[('pit', 0, lod)] = kit_tree_pit(f'K_TreePit_L{lod}', M, lod)
            K[(1, 0, lod)] = kit_bench(f'K_Bench_L{lod}', M, lod)
            K[(2, 0, lod)] = kit_bin(f'K_Bin_L{lod}', M, lod)
            K[(3, 0, lod)] = kit_bollard(f'K_Bollard_L{lod}', M, lod)
            K[(4, 0, lod)] = kit_fountain(f'K_Fountain_L{lod}', M, lod)
            K[(8, 0, lod)] = kit_bike_rack(f'K_BikeRack_L{lod}', M, lod)
            K[(9, 0, lod)] = kit_sign(f'K_Sign_S13_L{lod}', M, 0, lod)
            K[(9, 1, lod)] = kit_sign(f'K_Sign_R308_L{lod}', M, 1, lod)
            K[(12, 0, lod)] = kit_meter(f'K_Meter_L{lod}', M, lod)
        for v in range(5):
            K[(7, v, lod)] = kit_container(f'K_Container{v}_L{lod}', M, v, lod)
        K[(10, 0, lod)] = kit_planter(f'K_Planter_L{lod}', M, lod)
    return K
