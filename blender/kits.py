"""Facade kit pieces, each a Geometry Nodes group (no inputs, materials baked per variant).

Local frame of every facade kit: origin on the wall plane at floor level, centred on the bay;
+X along the wall, +Y outward (away from the building), +Z up. Wall recess (reveal) depth = R.
"""
import math
from gn import Tree

R = 0.18                 # window reveal depth
WIN_W, WIN_H, WIN_SILL = 1.2, 1.45, 0.95
BD_W, BD_H = 1.0, 2.25   # balcony door
DOOR_W, DOOR_H, DOOR_R = 1.45, 2.65, 0.26
SHOP_W, SHOP_H, SHOP_R = 2.2, 2.85, 0.12
GAR_W, GAR_H, GAR_R = 2.6, 2.45, 0.14
BAL_D = 0.6              # balcony depth

CUTTERS = {  # type -> (w, h, z0, recess)
    0: (WIN_W, WIN_H, WIN_SILL, R),
    1: (BD_W, BD_H, 0.0, R),
    2: (WIN_W, WIN_H, WIN_SILL, R),
    3: (DOOR_W, DOOR_H, 0.0, DOOR_R),
    4: (SHOP_W, SHOP_H, 0.0, SHOP_R),
    5: (GAR_W, GAR_H, 0.0, GAR_R),
}


LOD = 0     # level of detail used while building kits (1: sparser bars, no forged rings)


def bars(t, axis, a0, a1, fixed, z0, z1, spacing, th, mat, skip_ends=True):
    """vertical square bars every `spacing` along X ('x') or Y ('y') between a0..a1."""
    if LOD >= 1:
        spacing *= 2.6
    L = a1 - a0
    n = max(1, int(round(L / spacing)))
    step = L / n
    cnt = n - 1 if skip_ends else n + 1
    start = a0 + step if skip_ends else a0
    if cnt <= 0:
        return None
    if axis == 'x':
        s, off = (start, fixed, (z0 + z1) / 2), (step, 0, 0)
    else:
        s, off = (fixed, start, (z0 + z1) / 2), (0, step, 0)
    pts = t.line_points(cnt, s, off)
    bar = t.n('GeometryNodeMeshCube', {'Size': (th, th, z1 - z0)})[0]
    return t.setmat(t.realize(t.instance(pts, bar)), mat)


def rings(t, axis, a0, a1, fixed, zc, r, mat):
    """row of small iron rings (classic forja band)"""
    if LOD >= 1:
        return None
    L = a1 - a0
    n = max(1, int(L / (2 * r + 0.012)))
    step = L / n
    if axis == 'x':
        s, off = (a0 + step / 2, fixed, zc), (step, 0, 0)
        rot = t.euler(math.pi / 2, 0, 0)
    else:
        s, off = (fixed, a0 + step / 2, zc), (0, step, 0)
        rot = t.euler(math.pi / 2, 0, math.pi / 2)
    pts = t.line_points(n, s, off)
    circ = t.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 14, 'Radius': r - 0.006})[0]
    prof = t.n('GeometryNodeCurvePrimitiveCircle', {'Resolution': 4, 'Radius': 0.006})[0]
    ring = t.n('GeometryNodeCurveToMesh', {'Curve': circ, 'Profile Curve': prof})[0]
    return t.setmat(t.realize(t.instance(pts, ring, rot=rot)), mat)


def frame_rect(t, x0, x1, z0, z1, y0, y1, th, mat):
    return t.join(t.box(x0, x0 + th, y0, y1, z0, z1, mat), t.box(x1 - th, x1, y0, y1, z0, z1, mat),
                  t.box(x0, x1, y0, y1, z0, z0 + th, mat), t.box(x0, x1, y0, y1, z1 - th, z1, mat))


def casement(t, W, z0, H, frame_mat, glass, leaves=2, bottom_panel=0.0):
    """window frame with `leaves` casements, sitting at the back of the reveal"""
    yb, yf = -R, -R + 0.075
    x0, x1 = -W / 2, W / 2
    parts = [frame_rect(t, x0, x1, z0, z0 + H, yb, yf, 0.06, frame_mat)]
    lw = (W - 0.12) / leaves
    for k in range(leaves):
        lx0 = x0 + 0.06 + k * lw
        lx1 = lx0 + lw
        parts.append(frame_rect(t, lx0, lx1, z0 + 0.06, z0 + H - 0.06, yb + 0.012, yf - 0.012, 0.05, frame_mat))
        if bottom_panel > 0:
            parts.append(t.box(lx0 + 0.05, lx1 - 0.05, yb + 0.02, yf - 0.03, z0 + 0.11, z0 + 0.11 + bottom_panel, frame_mat))
            parts.append(t.box(lx0 + 0.05, lx1 - 0.05, yb + 0.02, yf - 0.02, z0 + 0.11 + bottom_panel, z0 + 0.14 + bottom_panel, frame_mat))
    parts.append(t.box(x0 + 0.06, x1 - 0.06, yb + 0.03, yb + 0.04, z0 + 0.06, z0 + H - 0.06, glass))
    # blind guides (persiana) in front of the frame
    parts.append(t.box(x0, x0 + 0.035, yf, yf + 0.04, z0, z0 + H, frame_mat))
    parts.append(t.box(x1 - 0.035, x1, yf, yf + 0.04, z0, z0 + H, frame_mat))
    return t.join(*parts)


def kit_window(name, M, frame, surround=False):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    W, H, S = WIN_W, WIN_H, WIN_SILL
    parts = [casement(t, W, S, H, frame, M['glass'])]
    # stone sill (vierteaguas) projecting out of the wall
    parts.append(t.box(-W / 2 - 0.09, W / 2 + 0.09, -R, 0.06, S - 0.06, S + 0.012, M['stone']))
    if surround:
        parts.append(frame_rect(t, -W / 2 - 0.14, W / 2 + 0.14, S, S + H + 0.14, -0.02, 0.03, 0.14, M['cornice']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_balcony(name, M, frame):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    W, H, D = BD_W, BD_H, BAL_D
    iron = M['iron']
    hw = W / 2 + 0.45
    parts = [casement(t, W, 0.0, H, frame, M['glass'], leaves=2, bottom_panel=0.45)]
    # slab + moulding + brackets (mensulas)
    # (no face of the slab may be coplanar with the cutter's reveal floor (z 0) or the floor band (z -0.17 / 0.04))
    parts.append(t.box(-hw, hw, -R + 0.01, D, -0.12, 0.016, M['stone']))
    parts.append(t.box(-hw + 0.04, hw - 0.04, -0.03, D - 0.04, -0.19, -0.12, M['stone']))
    for sx in (-1, 1):
        x = sx * (hw - 0.2)
        parts.append(t.box(x - 0.07, x + 0.07, -0.03, D - 0.12, -0.33, -0.19, M['stone']))
        parts.append(t.box(x - 0.06, x + 0.06, -0.03, D * 0.4, -0.51, -0.33, M['stone']))
    # railing
    yf = D - 0.05
    xs = hw - 0.04
    for (a, b) in [((-xs, yf), (xs, yf)), ((-xs, 0), (-xs, yf)), ((xs, 0), (xs, yf))]:
        horiz = a[1] == b[1]
        for z0, z1, th in [(0.06, 0.09, 0.025), (0.80, 0.82, 0.02), (0.97, 1.0, 0.05)]:
            if horiz:
                parts.append(t.box(a[0], b[0], yf - th / 2, yf + th / 2, z0, z1, iron))
            else:
                parts.append(t.box(a[0] - th / 2, a[0] + th / 2, 0, yf, z0, z1, iron))
        if horiz:
            parts.append(bars(t, 'x', a[0], b[0], yf, 0.09, 0.80, 0.11, 0.016, iron))
            parts.append(rings(t, 'x', a[0], b[0], yf, 0.895, 0.07, iron))
        else:
            parts.append(bars(t, 'y', 0, yf, a[0], 0.09, 0.80, 0.11, 0.016, iron))
            parts.append(rings(t, 'y', 0, yf, a[0], 0.895, 0.07, iron))
    for x in (-xs, xs):
        parts.append(t.box(x - 0.022, x + 0.022, yf - 0.022, yf + 0.022, 0, 1.0, iron))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_reja(name, M, frame, surround=False):
    """ground floor window with a projecting wrought iron grille"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    W, H, S = WIN_W, WIN_H, WIN_SILL
    iron = M['iron']
    parts = [casement(t, W, S, H, frame, M['glass'])]
    parts.append(t.box(-W / 2 - 0.09, W / 2 + 0.09, -R, 0.06, S - 0.06, S + 0.012, M['stone']))
    if surround:
        parts.append(frame_rect(t, -W / 2 - 0.14, W / 2 + 0.14, S, S + H + 0.14, -0.02, 0.03, 0.14, M['cornice']))
    gx, y = W / 2 + 0.08, 0.13
    z0, z1 = S - 0.04, S + H + 0.06
    parts.append(bars(t, 'x', -gx, gx, y, z0, z1, 0.12, 0.018, iron, skip_ends=False))
    for z in (z0, z0 + 0.25, z1 - 0.3, z1 - 0.02):
        parts.append(t.box(-gx, gx, y - 0.012, y + 0.012, z - 0.012, z + 0.012, iron))
    for x in (-gx, gx):
        for z in (z0, z1 - 0.02):
            parts.append(t.box(x - 0.01, x + 0.01, 0, y, z - 0.01, z + 0.01, iron))
    parts.append(rings(t, 'x', -gx, gx, y, z1 - 0.16, 0.07, iron))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_door(name, M, frame):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    W, H, Rd = DOOR_W, DOOR_H, DOOR_R
    wood = M['wood_door']
    yb = -Rd
    parts = []
    tr = 0.55  # transom height
    # door leaves
    lw = W / 2
    for k in (0, 1):
        x0 = -W / 2 + k * lw
        x1 = x0 + lw
        parts.append(t.box(x0 + 0.005, x1 - 0.005, yb, yb + 0.06, 0, H - tr, wood))
        # raised panels
        for (pz0, pz1) in [(0.15, 0.95), (1.1, H - tr - 0.15)]:
            parts.append(t.box(x0 + 0.1, x1 - 0.1, yb + 0.06, yb + 0.085, pz0, pz1, wood))
            parts.append(t.box(x0 + 0.15, x1 - 0.15, yb + 0.085, yb + 0.1, pz0 + 0.05, pz1 - 0.05, wood))
        # knob
        kx = x1 - 0.12 if k == 0 else x0 + 0.12
        parts.append(t.box(kx - 0.025, kx + 0.025, yb + 0.06, yb + 0.12, 1.05, 1.1, M['alu_dark']))
    # transom window with bars
    parts.append(frame_rect(t, -W / 2, W / 2, H - tr, H, yb, yb + 0.07, 0.06, wood))
    parts.append(t.box(-W / 2 + 0.06, W / 2 - 0.06, yb + 0.03, yb + 0.04, H - tr + 0.06, H - 0.06, M['glass']))
    parts.append(bars(t, 'x', -W / 2, W / 2, yb + 0.09, H - tr + 0.06, H - 0.06, 0.1, 0.014, M['iron']))
    # stone surround (jambs + lintel + keystone) on the wall face
    g = M['granite']
    parts.append(t.box(-W / 2 - 0.24, -W / 2, -0.02, 0.06, 0, H + 0.04, g))
    parts.append(t.box(W / 2, W / 2 + 0.24, -0.02, 0.06, 0, H + 0.04, g))
    parts.append(t.box(-W / 2 - 0.3, W / 2 + 0.3, -0.02, 0.08, H, H + 0.32, g))
    parts.append(t.box(-0.12, 0.12, 0.0, 0.11, H - 0.05, H + 0.36, g))
    # step
    parts.append(t.box(-W / 2 - 0.12, W / 2 + 0.12, yb, 0.32, 0, 0.13, g))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_shop(name, M, sign):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    W, H, Rs = SHOP_W, SHOP_H, SHOP_R
    alu = M['alu_dark']
    yb = -Rs
    parts = [frame_rect(t, -W / 2, W / 2, 0, H - 0.32, yb, yb + 0.07, 0.07, alu)]
    # mullions: door panel on the left third
    for x in (-W / 2 + 0.95, W / 2 - 0.6):
        parts.append(t.box(x - 0.03, x + 0.03, yb, yb + 0.07, 0, H - 0.32, alu))
    parts.append(t.box(-W / 2, W / 2, yb, yb + 0.07, 0.0, 0.35, alu))          # kick plate
    parts.append(t.box(-W / 2 + 0.07, W / 2 - 0.07, yb + 0.03, yb + 0.04, 0.35, H - 0.39, M['shop_glass']))
    parts.append(t.box(-W / 2 + 0.07, -W / 2 + 0.88, yb + 0.07, yb + 0.09, 0.95, 1.0, M['iron']))  # handle bar
    # roller shutter box at the top of the opening
    parts.append(t.box(-W / 2, W / 2, yb, -0.01, H - 0.32, H, M['shutter']))
    # shop sign (rotulo) on the wall above the opening
    parts.append(t.box(-W / 2 - 0.1, W / 2 + 0.1, 0.0, 0.08, H + 0.12, H + 0.62, sign))
    parts.append(t.box(-W / 2 - 0.12, W / 2 + 0.12, 0.0, 0.1, H + 0.6, H + 0.65, alu))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_shutter(name, M, W=SHOP_W):
    """metal roller shutter, origin at its TOP, 1 m tall (scaled in Z per instance)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [t.box(-W / 2 + 0.02, W / 2 - 0.02, -0.07, -0.05, -1.0, 0.0, M['shutter']),
             t.box(-W / 2 + 0.02, W / 2 - 0.02, -0.08, -0.04, -1.0, -0.97, M['alu_dark'])]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_blind(name, mat, W):
    """persiana (roller blind), origin at its TOP, 1 m tall (scaled in Z per instance)"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    yf = -R + 0.08
    n = 24
    pts = t.line_points(n, (0, yf + 0.012, -1.0 / n / 2), (0, 0, -1.0 / n))
    slat = t.n('GeometryNodeMeshCube', {'Size': (W - 0.06, 0.016, 1.0 / n * 0.82)})[0]
    parts = [t.setmat(t.realize(t.instance(pts, slat)), mat),
             t.box(-W / 2 + 0.03, W / 2 - 0.03, yf + 0.0, yf + 0.03, -1.0, -0.96, mat)]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_awning(name, M, mat, W):
    """toldo (drop-arm awning): origin at the top of the opening, on the wall. The canvas sags between the
    roller and the front bar, and ends in a scalloped valance; stripes come from the woven canvas texture."""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    Wa = W + 0.35
    ang = math.atan2(0.55, 0.8)
    L = math.hypot(0.55, 0.8)
    p = t.pos()
    # canvas: subdivided along the slope, parabolic sag of 4 cm
    fab = t.n('GeometryNodeMeshCube', {'Size': (Wa, L, 0.012), 'Vertices X': 6, 'Vertices Y': 12, 'Vertices Z': 2})[0]
    v = p.y * (2.0 / L)
    fab = t.set_pos(fab, offset=t.vec(0, 0, (v * v - 1.0) * 0.04))
    fab = t.xform(fab, t=(0, 0.4 + 0.04, 0.12 - 0.275), r=t.euler(-ang, 0, 0))
    # valance (bambalina) with 7 rounded tabs
    vh = 0.24
    val = t.n('GeometryNodeMeshCube', {'Size': (Wa, 0.01, vh), 'Vertices X': 57, 'Vertices Y': 2, 'Vertices Z': 2})[0]
    tabs = t.math('ABSOLUTE', t.math('SINE', (p.x + Wa / 2) * (math.pi * 7 / Wa)))
    lift = t.math('POWER', 1.0 - tabs, 0.6)
    val = t.set_pos(val, offset=t.vec(0, 0, lift * 0.07), sel=p.z.lt(0))
    val = t.xform(val, t=(0, 0.838, -0.42 - vh / 2 + 0.02))
    alu = M['alu_dark']
    parts = [t.setmat(fab, mat), t.setmat(val, mat),
             t.box(-Wa / 2, Wa / 2, 0.81, 0.86, -0.445, -0.395, alu),                  # front bar
             t.box(-Wa / 2 - 0.02, Wa / 2 + 0.02, -0.02, 0.11, 0.1, 0.23, alu)]       # roller box
    for sx in (-1, 1):
        arm = t.n('GeometryNodeMeshCube', {'Size': (0.025, L, 0.025)})[0]
        arm = t.xform(arm, t=(sx * (Wa / 2 - 0.06), 0.42, 0.10 - 0.3), r=t.euler(-ang, 0, 0))
        parts.append(t.setmat(arm, alu))
        parts.append(t.box(sx * (Wa / 2 - 0.06) - 0.03, sx * (Wa / 2 - 0.06) + 0.03, 0.0, 0.06, 0.05, 0.13, alu))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_ac(name, M):
    """split AC condenser hung on the wall; origin = wall plane at its bottom"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [t.box(-0.4, 0.4, 0.02, 0.3, 0.0, 0.55, M['ac'])]
    fan = t.n('GeometryNodeMeshCylinder', {'Vertices': 20, 'Radius': 0.2, 'Depth': 0.012})['Mesh']
    fan = t.xform(fan, t=(0.1, 0.305, 0.275), r=t.euler(math.pi / 2, 0, 0))
    parts.append(t.setmat(fan, M['ac_dark']))
    parts.append(bars(t, 'x', -0.1, 0.3, 0.312, 0.08, 0.47, 0.04, 0.008, M['ac_dark'], skip_ends=False))
    for x in (-0.3, 0.3):
        parts.append(t.box(x - 0.015, x + 0.015, 0.0, 0.34, -0.05, -0.02, M['iron']))
    parts.append(t.box(-0.42, -0.38, 0.0, 0.08, -0.6, 0.3, M['ac']))  # pipe cover
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_cutter(name, w, h, z0, rec):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    t.out(Geometry=t.box(-w / 2, w / 2, -rec, 0.6, z0, z0 + h))
    return t.tree


# ------------------------------------------------------------------ rooftop props
def kit_roof_tank(name, M):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    cyl = t.n('GeometryNodeMeshCylinder', {'Vertices': 24, 'Radius': 0.55, 'Depth': 1.5})['Mesh']
    cyl = t.xform(cyl, t=(0, 0, 1.05), r=t.euler(0, math.pi / 2, 0))
    parts = [t.setmat(cyl, M['tank'])]
    for x in (-0.5, 0.5):
        parts.append(t.box(x - 0.04, x + 0.04, -0.5, 0.5, 0, 0.5, M['iron']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_roof_ac(name, M):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [t.box(-0.45, 0.45, -0.17, 0.17, 0.1, 0.72, M['ac']),
             t.box(-0.5, 0.5, -0.2, 0.2, 0.0, 0.1, M['iron'])]
    fan = t.n('GeometryNodeMeshCylinder', {'Vertices': 20, 'Radius': 0.22, 'Depth': 0.01})['Mesh']
    parts.append(t.setmat(t.xform(fan, t=(0.1, 0.175, 0.41), r=t.euler(math.pi / 2, 0, 0)), M['ac_dark']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_chimney(name, M, wall):
    """chimney; origin at roof level, extends 1.2 m below to sit on sloped roofs"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [t.box(-0.3, 0.3, -0.3, 0.3, -1.2, 1.1, wall),
             t.box(-0.36, 0.36, -0.36, 0.36, 1.1, 1.18, M['stone']),
             t.box(-0.1, 0.1, -0.1, 0.1, 1.18, 1.4, M['roof_flat']),
             t.box(-0.25, 0.25, -0.25, 0.25, 1.4, 1.45, M['roof_tile'])]
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_antenna(name, M):
    t = Tree(name, outs=[('Geometry', 'GEO')])
    iron = M['alu_dark']
    parts = [t.box(-0.02, 0.02, -0.02, 0.02, 0, 3.2, iron)]
    for k, z in enumerate((2.4, 2.75, 3.05)):
        w = 0.9 - 0.2 * k
        parts.append(t.box(-0.012, 0.012, -w / 2, w / 2, z - 0.01, z + 0.01, iron))
        parts.append(bars(t, 'y', -w / 2, w / 2, 0.0, z - 0.01, z + 0.012, 0.09, 0.008, iron, skip_ends=False))
    dish = t.n('GeometryNodeMeshCone', {'Vertices': 20, 'Radius Top': 0.4, 'Radius Bottom': 0.05, 'Depth': 0.15})['Mesh']
    parts.append(t.setmat(t.xform(dish, t=(0, 0.12, 1.5), r=t.euler(-math.pi / 2 + 0.6, 0, 0)), M['ac']))
    parts.append(t.box(-0.15, 0.15, -0.15, 0.15, 0, 0.08, M['roof_flat']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_stair_house(name, M, wall, frame):
    """caseton: stair/lift housing on flat roofs"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    parts = [t.box(-1.6, 1.6, -1.3, 1.3, 0, 2.6, wall),
             t.box(-1.7, 1.7, -1.4, 1.4, 2.6, 2.75, M['stone']),
             t.box(-0.45, 0.45, 1.25, 1.32, 0, 2.05, frame)]
    t.out(Geometry=t.join(*parts))
    return t.tree


SHOP_NAMES = ['FARMACIA', 'PANADERÍA', 'BAR', 'FRUTERÍA', 'CAFETERÍA', 'PELUQUERÍA', 'FERRETERÍA',
              'ESTANCO', 'MERCERÍA', 'CARNICERÍA', 'LIBRERÍA', 'ULTRAMARINOS']


def kit_sign_text(name, text, mat):
    """extruded lettering for the shop sign; origin at the sign centre on its front face"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    nd = t.n('GeometryNodeStringToCurves', {'String': text, 'Size': 0.3})
    for k, v in (('align_x', 'CENTER'), ('align_y', 'MIDDLE'), ('pivot_mode', 'MIDPOINT')):
        try:
            setattr(nd.node, k, v)
        except Exception:
            pass
    crv = nd['Curve Instances']
    crv = t.realize(crv)
    fill = t.n('GeometryNodeFillCurve', {'Curve': crv})[0]
    bb = t.n('GeometryNodeBoundBox', {'Geometry': fill})
    fill = t.set_pos(fill, offset=-((bb['Min'] + bb['Max']) * 0.5))
    # Extrude's Offset is an implicit normal field: an unlinked default is ignored -> link a vector
    ext = t.n('GeometryNodeExtrudeMesh', {'Mesh': fill, 'Offset': t.vec(0, 0, 0.025)}, mode='FACES')['Mesh']
    g = t.join(ext, t.n('GeometryNodeFlipFaces', {'Mesh': fill})[0])
    g = t.xform(g, r=t.euler(math.pi / 2, 0, math.pi))
    t.out(Geometry=t.setmat(g, mat))
    return t.tree


def kit_lantern(name, M):
    """wall lantern (farol) on an iron bracket; origin on the wall at bracket height"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    iron = M['iron']
    parts = [t.box(-0.08, 0.08, 0.0, 0.03, -0.25, 0.12, iron),                 # wall plate
             t.box(-0.015, 0.015, 0.0, 0.55, 0.06, 0.09, iron),                 # arm
             t.box(-0.012, 0.012, 0.0, 0.4, -0.2, -0.17, iron)]                 # lower brace
    brace = t.n('GeometryNodeMeshCube', {'Size': (0.02, 0.5, 0.02)})[0]
    parts.append(t.setmat(t.xform(brace, t=(0, 0.22, -0.05), r=t.euler(0.55, 0, 0)), iron))
    cy = 0.5
    parts.append(t.box(-0.02, 0.02, cy - 0.02, cy + 0.02, -0.05, 0.08, iron))  # hanger
    body_top = -0.05
    parts.append(t.box(-0.16, 0.16, cy - 0.16, cy + 0.16, body_top - 0.04, body_top, iron))   # roof
    cone = t.n('GeometryNodeMeshCone', {'Vertices': 4, 'Radius Bottom': 0.2, 'Radius Top': 0.03, 'Depth': 0.14})['Mesh']
    parts.append(t.setmat(t.xform(cone, t=(0, cy, body_top + 0.07), r=t.euler(0, 0, math.pi / 4)), iron))
    parts.append(t.box(-0.12, 0.12, cy - 0.12, cy + 0.12, body_top - 0.42, body_top - 0.04, M['lamp_glass']))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 0.125, cy + sy * 0.125
            parts.append(t.box(x - 0.012, x + 0.012, y - 0.012, y + 0.012, body_top - 0.44, body_top - 0.04, iron))
    parts.append(t.box(-0.14, 0.14, cy - 0.14, cy + 0.14, body_top - 0.47, body_top - 0.42, iron))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_garage(name, M):
    """garage door (roll-up metal door) with a 'VADO PERMANENTE' plate"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    W, H, Rg = GAR_W, GAR_H, GAR_R
    parts = [t.box(-W / 2, W / 2, -Rg, -Rg + 0.04, 0, H, M['garage']),
             frame_rect(t, -W / 2, W / 2, 0, H, -Rg, -Rg + 0.08, 0.06, M['alu_dark']),
             t.box(-W / 2 - 0.05, W / 2 + 0.05, -0.02, 0.05, H, H + 0.12, M['stone'])]
    # vado permanente plate (white plate, red band, lettering)
    px = W / 2 + 0.45
    parts.append(t.box(px - 0.22, px + 0.22, 0.0, 0.015, 1.45, 1.75, M['letters']))
    parts.append(t.box(px - 0.2, px + 0.2, 0.015, 0.02, 1.47, 1.53, M['sign'][0]))
    for i, word in enumerate(('VADO', 'PERMANENTE')):
        nd = t.n('GeometryNodeStringToCurves', {'String': word, 'Size': 0.06})
        crv = t.realize(nd['Curve Instances'])
        fill = t.n('GeometryNodeFillCurve', {'Curve': crv})[0]
        bb = t.n('GeometryNodeBoundBox', {'Geometry': fill})
        fill = t.set_pos(fill, offset=-((bb['Min'] + bb['Max']) * 0.5))
        g = t.xform(fill, t=(px, 0.021, 1.69 - i * 0.08), r=t.euler(math.pi / 2, 0, math.pi))
        parts.append(t.setmat(g, M['iron']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def kit_shutters(name, M, mat, W=WIN_W, S=WIN_SILL, H=WIN_H):
    """open louvred wooden shutters (contraventanas) folded against the wall"""
    t = Tree(name, outs=[('Geometry', 'GEO')])
    lw = W / 2
    parts = []
    for sx in (-1, 1):
        x0 = sx * (W / 2 + 0.17)
        x1 = x0 + sx * lw
        a, b = min(x0, x1), max(x0, x1)
        parts.append(frame_rect(t, a, b, S, S + H, 0.0, 0.035, 0.05, mat))
        parts.append(t.box(a, b, 0.0, 0.03, S + H / 2 - 0.03, S + H / 2 + 0.03, mat))
        n = int((H - 0.16) / 0.045)
        pts = t.line_points(n, ((a + b) / 2, 0.018, S + 0.07), (0, 0, (H - 0.14) / n))
        slat = t.n('GeometryNodeMeshCube', {'Size': (lw - 0.08, 0.006, 0.042)})[0]
        slat = t.xform(slat, r=t.euler(0.6, 0, 0))
        parts.append(t.setmat(t.realize(t.instance(pts, slat)), mat))
        for z in (S + 0.25, S + H - 0.25):          # hinges
            hx = sx * (W / 2 + 0.17)
            parts.append(t.box(hx - 0.02, hx + 0.02, 0.0, 0.045, z - 0.015, z + 0.015, M['iron']))
    t.out(Geometry=t.join(*parts))
    return t.tree


def build_facade(M, lod=0):
    """facade element kits; index = scheme*8 + kit (0 win,1 balcony,2 reja,3 door,4 shop,5 win+surround,
    6 reja+surround,7 garage). lod 1: lighter railings / grilles (for the building LOD1)"""
    global LOD
    LOD = lod
    sfx = '' if lod == 0 else f'_L{lod}'
    out = []
    for s in range(3):
        fr = M['frame'][s]
        out += [kit_window(f'K_Window_{s}{sfx}', M, fr), kit_balcony(f'K_Balcony_{s}{sfx}', M, fr),
                kit_reja(f'K_WindowReja_{s}{sfx}', M, fr), kit_door(f'K_Door_{s}{sfx}', M, fr),
                kit_shop(f'K_Shop_{s}{sfx}', M, M['sign'][s]),
                kit_window(f'K_WindowSurround_{s}{sfx}', M, fr, True),
                kit_reja(f'K_WindowRejaSurround_{s}{sfx}', M, fr, True),
                kit_garage(f'K_Garage_{s}{sfx}', M)]
    LOD = 0
    return out


def build_all(M):
    K = {}
    K['facade'] = build_facade(M, 0)
    K['facade_l1'] = build_facade(M, 1)
    K['cutters'] = [kit_cutter(f'K_Cutter_{k}', *CUTTERS[k]) for k in range(6)]   # index = type
    K['shutters'] = [kit_shutters(f'K_Shutters_{s}', M, M['frame'][s]) for s in range(3)]
    K['blinds'] = []      # index = color*2 + (0 window / 1 balcony door)
    for c in range(3):
        K['blinds'] += [kit_blind(f'K_Blind_W_{c}', M['blind'][c], WIN_W), kit_blind(f'K_Blind_D_{c}', M['blind'][c], BD_W)]
    K['shutter'] = kit_shutter('K_ShopShutter', M)
    K['awnings'] = [kit_awning(f'K_Awning_{c}', M, M['awning'][c], WIN_W) for c in range(len(M['awning']))]
    K['ac'] = kit_ac('K_AC', M)
    K['sign_text'] = [kit_sign_text(f'K_SignText_{i}', n, M['letters']) for i, n in enumerate(SHOP_NAMES)]
    K['lantern'] = kit_lantern('K_Lantern', M)
    # no AC units or water tanks on roofs: TV antennas only
    K['roof_props'] = [kit_antenna('K_Antenna', M)]   # roofs: TV antennas only (no tanks, no ACs)
    K['chimneys'] = [kit_chimney(f'K_Chimney_{w}', M, M['wall'][w]) for w in range(len(M['wall']))]
    K['stairs'] = [kit_stair_house(f'K_StairHouse_{w}', M, M['wall'][w], M['frame'][0]) for w in range(len(M['wall']))]
    return K
