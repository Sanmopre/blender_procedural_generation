"""Street furniture kits (Geometry Nodes groups). Origin at ground level, +Z up, +X along the curb."""
import math
from gn import Tree


def _cyl(t, r, z0, z1, mat, res=12, x=0.0, y=0.0):
    c = t.n('GeometryNodeMeshCylinder', {'Vertices': res, 'Radius': r, 'Depth': z1 - z0})['Mesh']
    return t.setmat(t.xform(c, t=(x, y, (z0 + z1) / 2)), mat)


def _cone(t, r0, r1, z0, z1, mat, res=12, x=0.0, y=0.0):
    # NB: the GN Cone primitive has its base at z=0 (not centred like the cylinder)
    c = t.n('GeometryNodeMeshCone', {'Vertices': res, 'Radius Bottom': r0, 'Radius Top': r1, 'Depth': z1 - z0})['Mesh']
    return t.setmat(t.xform(c, t=(x, y, z0)), mat)


def _sphere(t, r, z, mat, sx=1.0, sy=1.0, sz=1.0, x=0.0, y=0.0, seg=12, rings=8):
    s = t.n('GeometryNodeMeshUVSphere', {'Segments': seg, 'Rings': rings, 'Radius': r})['Mesh']
    return t.setmat(t.xform(s, t=(x, y, z), s=(sx, sy, sz)), mat)


def kit_bollard(name, M):
    """cast-iron Madrid bollard: tapered shaft, collar ring, domed head"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    m = M['bollard']
    parts = [_cone(t, 0.075, 0.062, 0.0, 0.72, m, 14),
             _cyl(t, 0.085, 0.0, 0.05, m, 14),
             _cyl(t, 0.074, 0.62, 0.66, m, 14),
             _cyl(t, 0.07, 0.72, 0.76, m, 14),
             _sphere(t, 0.066, 0.78, m, sz=0.75, seg=14, rings=7),
             _sphere(t, 0.022, 0.84, m, seg=8, rings=5)]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_bench(name, M):
    """wooden-slat bench on two cast-iron frames (seat + backrest)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    w, ir = M['bench_wood'], M['bollard']
    parts = []
    for x in (-0.75, 0.75):
        parts += [t.box(x - 0.03, x + 0.03, -0.22, -0.16, 0.0, 0.44, ir),
                  t.box(x - 0.03, x + 0.03, 0.18, 0.24, 0.0, 0.44, ir),
                  t.box(x - 0.03, x + 0.03, -0.24, 0.26, 0.40, 0.45, ir)]
        back = t.n('GeometryNodeMeshCube', {'Size': (0.05, 0.05, 0.5)})[0]
        parts.append(t.setmat(t.xform(back, t=(x, 0.27, 0.66), r=t.euler(-0.22, 0, 0)), ir))
    for i in range(4):                                  # seat slats
        y = -0.2 + i * 0.12
        parts.append(t.box(-0.95, 0.95, y, y + 0.09, 0.45, 0.49, w))
    for i in range(3):                                  # backrest slats
        z = 0.56 + i * 0.13
        slat = t.n('GeometryNodeMeshCube', {'Size': (1.9, 0.035, 0.09)})[0]
        parts.append(t.setmat(t.xform(slat, t=(0, 0.25 + (z - 0.56) * 0.22, z), r=t.euler(-0.22, 0, 0)), w))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_bin(name, M):
    """papelera: slotted cylindrical bin hanging from a short post"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    m, d = M['bin'], M['bollard']
    parts = [_cyl(t, 0.025, 0.0, 1.05, d, 8, y=-0.04),
             _cyl(t, 0.17, 0.42, 0.95, m, 18, y=0.16),
             _cyl(t, 0.18, 0.93, 0.97, d, 18, y=0.16),
             _cyl(t, 0.18, 0.42, 0.45, d, 18, y=0.16)]
    for i in range(10):                                  # vertical slats (relief)
        a = i / 10 * 2 * math.pi
        x, y = math.cos(a) * 0.172, 0.16 + math.sin(a) * 0.172
        parts.append(t.box(x - 0.012, x + 0.012, y - 0.012, y + 0.012, 0.47, 0.91, d))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_fountain(name, M):
    """fuente de agua: cast-iron column with a small basin"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    m = M['fountain']
    parts = [_cyl(t, 0.2, 0.0, 0.08, m, 16), _cone(t, 0.14, 0.1, 0.08, 0.95, m, 16),
             _cyl(t, 0.16, 0.95, 1.02, m, 16), _sphere(t, 0.1, 1.08, m, sz=0.8),
             _cyl(t, 0.24, 0.55, 0.6, m, 16, y=0.22),
             t.box(-0.02, 0.02, 0.08, 0.2, 0.85, 0.89, M['pipe'])]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_tree(name, M):
    """street tree (plane-tree like): trunk, forks and a lumpy canopy, in a square tree pit (alcorque)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    bark, leaves = M['bark'], M['leaves']
    parts = [t.box(-0.6, 0.6, -0.6, 0.6, -0.02, 0.01, M['dirt']),
             t.box(-0.66, 0.66, -0.66, -0.6, -0.02, 0.03, M['road_curb']),
             t.box(-0.66, 0.66, 0.6, 0.66, -0.02, 0.03, M['road_curb']),
             t.box(-0.66, -0.6, -0.6, 0.6, -0.02, 0.03, M['road_curb']),
             t.box(0.6, 0.66, -0.6, 0.6, -0.02, 0.03, M['road_curb']),
             _cone(t, 0.17, 0.12, 0.0, 2.9, bark, 12)]
    forks = [(0.0, 0.5), (2.1, 0.45), (4.2, 0.5), (1.0, 0.25)]
    for k, (a, tilt) in enumerate(forks):
        c = t.n('GeometryNodeMeshCone', {'Vertices': 8, 'Radius Bottom': 0.1, 'Radius Top': 0.04, 'Depth': 2.4})['Mesh']
        c = t.xform(c, r=t.euler(tilt, 0, a))
        parts.append(t.setmat(t.xform(c, t=(0, 0, 2.7)), bark))
    # canopy: clusters of displaced spheres
    import random
    rnd = random.Random(7)
    for i in range(16):
        a = rnd.uniform(0, 2 * math.pi); r = rnd.uniform(0.3, 2.0)
        x, y, z = math.cos(a) * r, math.sin(a) * r, rnd.uniform(4.2, 6.4) - r * 0.3
        s = t.n('GeometryNodeMeshIcoSphere', {'Radius': rnd.uniform(0.9, 1.5), 'Subdivisions': 3})['Mesh']
        s = t.xform(s, t=(x, y, z), s=(1.0, 1.0, 0.8))
        parts.append(t.setmat(s, leaves))
    canopy_noise = t.n('ShaderNodeTexNoise', {'Scale': 1.3, 'Detail': 3.0})
    g = t.join(*parts)
    leaf_sel = t.n('GeometryNodeMaterialSelection', {'Material': leaves})[0]
    disp = t.vec(canopy_noise['Fac'] - 0.5, canopy_noise['Fac'] - 0.5, canopy_noise['Fac'] - 0.5) * 0.9
    g = t.set_pos(g, offset=t.n('ShaderNodeVectorMath', {0: t.normal(), 1: disp}, operation='MULTIPLY')[0], sel=leaf_sel)
    t.out(Geometry=g)
    return t.tree


def kit_lamp_head(name, M):
    """Madrid 'fernandina' style lantern head: tapered glass body, iron frame, cap and finial; origin at its base"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    ir, gl = M['bollard'], M['lamp_glass']
    parts = [_cyl(t, 0.07, 0.0, 0.08, ir, 12),
             _cone(t, 0.13, 0.2, 0.08, 0.14, ir, 6)]
    body = t.n('GeometryNodeMeshCone', {'Vertices': 6, 'Radius Bottom': 0.15, 'Radius Top': 0.24, 'Depth': 0.52})['Mesh']
    parts.append(t.setmat(t.xform(body, t=(0, 0, 0.14)), gl))
    for i in range(6):                                        # frame ribs
        a = i / 6 * 2 * math.pi
        rib = t.n('GeometryNodeMeshCube', {'Size': (0.025, 0.025, 0.54)})[0]
        r = 0.195
        rib = t.xform(rib, r=t.euler(0, -0.17, 0))
        rib = t.xform(rib, t=(r, 0, 0.4))
        parts.append(t.setmat(t.xform(rib, r=t.euler(0, 0, a)), ir))
    parts += [_cyl(t, 0.27, 0.66, 0.7, ir, 6),
              _cone(t, 0.3, 0.05, 0.7, 0.92, ir, 6),
              _cyl(t, 0.05, 0.92, 0.98, ir, 8),
              _sphere(t, 0.045, 1.02, ir, seg=8, rings=6),
              _cone(t, 0.02, 0.0, 1.05, 1.16, ir, 6)]
    t.out(Geometry=t.join(*parts))
    return t.tree


def build_all(M):
    return {'bollard': kit_bollard('K_Bollard', M), 'bench': kit_bench('K_Bench', M), 'bin': kit_bin('K_Bin', M),
            'fountain': kit_fountain('K_Fountain', M), 'tree': kit_tree('K_Tree', M),
            'lamp_head': kit_lamp_head('K_LampHead', M)}
