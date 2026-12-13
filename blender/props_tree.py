"""SB_Props_<Category>_L<lod>: instance the planned street props (data/site_*.json 'props', made by
scripts/furniture.py) with the kit of their kind / variant at one level of detail.

Input Points: one vertex per prop at its final position (z already on the street surface), attributes
k (kind), v (variant), yaw, s (scale). The output stays INSTANCES (not realized): the glTF exporter
(export_gn_mesh) then writes every kit once as a mesh and one node per prop, and Godot shares the mesh.
"""
import props_kits as PK
from gn import Tree


def smooth(t, geo, angle=0.62):
    """smooth shading with sharp edges above `angle` (rad) - auto-smooth equivalent"""
    g = t.n('GeometryNodeSetShadeSmooth', {'Geometry': geo, 'Shade Smooth': True}, domain='FACE')[0]
    ea = t.n('GeometryNodeInputMeshEdgeAngle')['Unsigned Angle']
    return t.n('GeometryNodeSetShadeSmooth', {'Geometry': g, 'Shade Smooth': ea.lt(angle)}, domain='EDGE')[0]


def build(K, models, cat, lod):
    """models: {kind: [object per lod]} for the imported kinds (5 lamp post, 6 wall lantern)"""
    t = Tree(f'SB_Props_{cat}_L{lod}', ins=[('Geometry', 'GEO'), ('Points', 'OBJ')], outs=[('Geometry', 'GEO')])
    A = t.attr
    pts = t.n('GeometryNodeObjectInfo', {'Object': t.inp('Points')}, transform_space='ORIGINAL')['Geometry']
    rot = t.euler(0, 0, A('yaw'))
    scl = A('s')
    outs = []
    for kind, (c, nv, nl) in PK.KINDS.items():
        if c != cat or lod >= nl:
            continue
        for v in range(nv):
            if kind in models:
                ob = models[kind][lod]
                if ob is None:
                    continue
                oi = t.n('GeometryNodeObjectInfo', None, transform_space='ORIGINAL')
                oi.node.inputs['Object'].default_value = ob
                geo = oi['Geometry']
            else:
                key = (kind, v, lod)
                if key not in K:
                    continue
                geo = t.group(K[key])[0]
                if kind not in (0, 10, 11):          # trees / planter carry custom foliage normals
                    geo = smooth(t, geo)
            sel = A('k').eq(float(kind)) & A('v').eq(float(v))
            outs.append(t.instance(pts, geo, sel=sel, rot=rot, scale=scl))
        if kind == 0 and ('pit', 0, lod) in K:      # tree pit (alcorque) under every street tree, not scaled
            outs.append(t.instance(pts, smooth(t, t.group(K[('pit', 0, lod)])[0]), sel=A('k').eq(0.0), rot=rot))
    if not outs:
        return None
    t.out(Geometry=t.join(*outs))
    return t.tree
