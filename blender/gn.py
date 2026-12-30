"""Tiny DSL to author Geometry Node trees from Python.

    t = Tree('MyGroup', ins=[('Geometry','GEO',None), ('Height','FLOAT',3.0)], outs=[('Geometry','GEO')])
    h = t.inp('Height')
    cube = t.n('GeometryNodeMeshCube', {'Size': t.vec(1, 1, h)})
    t.out(Geometry=cube)

Sockets are wrapped in `S`, which overloads + - * / so that field math reads like Python.
"""

from __future__ import annotations

from typing import Any
from collections.abc import Callable
from collections.abc import Sequence

import bpy

SOCK = {
    'GEO': 'NodeSocketGeometry',
    'FLOAT': 'NodeSocketFloat',
    'INT': 'NodeSocketInt',
    'VEC': 'NodeSocketVector',
    'BOOL': 'NodeSocketBool',
    'MAT': 'NodeSocketMaterial',
    'ROT': 'NodeSocketRotation',
    'OBJ': 'NodeSocketObject',
    'COLL': 'NodeSocketCollection',
}


def _alive(s: Any) -> bool:
    if hasattr(s, 'is_unavailable') and s.is_unavailable:
        return False
    return getattr(s, 'enabled', True)


def _pick(socks: Any, key: Any) -> Any:
    if isinstance(key, int):
        return socks[key]
    c = [s for s in socks if (s.name == key or s.identifier == key)]
    a = [s for s in c if _alive(s)]
    if a:
        return a[0]
    if c:
        return c[0]
    raise KeyError(f'socket {key!r} not in {[s.name for s in socks]}')


class S:
    """socket wrapper"""

    def __init__(self, t: Tree, sock: Any) -> None:
        self.t, self.s = t, sock

    @property
    def is_vec(self) -> bool:
        return self.s.type == 'VECTOR'

    def _bin(self, op: str, o: float | S, rev: bool = False) -> S:
        a, b = (o, self) if rev else (self, o)
        ov = (isinstance(o, S) and o.is_vec) or isinstance(o, tuple)
        if self.is_vec or ov:
            if op == 'MULTIPLY' and not (self.is_vec and ov):
                v, f = (self, o) if self.is_vec else (o, self)
                return self.t.vmath('SCALE', v, scale=f)
            if op == 'DIVIDE' and self.is_vec and not ov and not rev:
                return self.t.vmath('SCALE', self, scale=self.t.math('DIVIDE', 1.0, o))
            return self.t.vmath(op, a, b)
        return self.t.math(op, a, b)

    def __add__(self, o: float | S) -> S:
        return self._bin('ADD', o)

    def __radd__(self, o):
        return self._bin('ADD', o, True)

    def __sub__(self, o: float | S) -> S:
        return self._bin('SUBTRACT', o)

    def __rsub__(self, o):
        return self._bin('SUBTRACT', o, True)

    def __mul__(self, o: float | S) -> S:
        return self._bin('MULTIPLY', o)

    def __rmul__(self, o):
        return self._bin('MULTIPLY', o, True)

    def __truediv__(self, o: float | S) -> S:
        return self._bin('DIVIDE', o)

    def __rtruediv__(self, o):
        return self._bin('DIVIDE', o, True)

    def __neg__(self) -> S:
        return self * -1.0

    # comparisons -> bool fields
    def gt(self, o: float) -> S:
        return self.t.cmp('GREATER_THAN', self, o)

    def lt(self, o: float) -> S:
        return self.t.cmp('LESS_THAN', self, o)

    def ge(self, o: float) -> S:
        return self.t.cmp('GREATER_EQUAL', self, o)

    def le(self, o: float) -> S:
        return self.t.cmp('LESS_EQUAL', self, o)

    def eq(self, o: float | S, eps: float = 0.001) -> S:
        return self.t.cmp('EQUAL', self, o, eps=eps)

    def ne(self, o, eps=0.001):
        return self.t.cmp('NOT_EQUAL', self, o, eps=eps)

    # bool ops
    def __and__(self, o: S) -> S:
        return self.t.bmath('AND', self, o)

    def __or__(self, o: S) -> S:
        return self.t.bmath('OR', self, o)

    def __invert__(self) -> S:
        return self.t.bmath('NOT', self)

    @property
    def x(self) -> S:
        return self.t.sep(self)[0]

    @property
    def y(self) -> S:
        return self.t.sep(self)[1]

    @property
    def z(self) -> S:
        return self.t.sep(self)[2]


class N:
    """node wrapper"""

    def __init__(self, t: Tree, node: Any) -> None:
        self.t, self.node = t, node

    def __getitem__(self, k: int | str) -> S:
        return S(self.t, _pick(self.node.outputs, k))

    def o(self, k=0):
        return self[k]

    def i(self, k: str) -> Any:
        return _pick(self.node.inputs, k)


def _as_sock(v: Any) -> Any:
    if isinstance(v, S):
        return v.s
    if isinstance(v, N):
        return _pick(v.node.outputs, 0)
    if isinstance(v, bpy.types.NodeSocket):
        return v
    return None


class Tree:
    def __init__(self, name: Any, ins: Any = (), outs: Any = (), tree: Any = None) -> None:
        """a new node group with these inputs and outputs, or an existing one (tree)"""
        if tree is None:
            old = bpy.data.node_groups.get(name)
            if old:
                bpy.data.node_groups.remove(old)
            tree = bpy.data.node_groups.new(name, 'GeometryNodeTree')
            for spec in ins:
                nm, typ = spec[0], spec[1]
                s = tree.interface.new_socket(nm, in_out='INPUT', socket_type=SOCK[typ])
                if len(spec) > 2 and spec[2] is not None:
                    s.default_value = spec[2]
            for spec in outs:
                tree.interface.new_socket(spec[0], in_out='OUTPUT', socket_type=SOCK[spec[1]])
        self.tree = tree
        self.nodes, self.links = tree.nodes, tree.links
        self.gin = self.nodes.new('NodeGroupInput')
        self.gout = self.nodes.new('NodeGroupOutput')
        self._col = 0
        self._sep_cache = {}

    # ----------------------------------------------------------- core
    def n(self, typ: str, ins: dict | None = None, **props) -> N:
        node = self.nodes.new(typ)
        node.location = (self._col * 40 % 4000, -(self._col // 100) * 300)
        self._col += 1
        for k, v in props.items():
            setattr(node, k, v)
        if ins:
            items = ins.items() if isinstance(ins, dict) else enumerate(ins)
            for k, v in items:
                self.set(_pick(node.inputs, k), v)
        return N(self, node)

    def set(self, sock: Any, v: Any) -> None:
        """connects a value, or writes it into the socket"""
        if v is None:
            return
        if isinstance(v, (list,)) and sock.is_multi_input:
            for x in v:
                self.links.new(_as_sock(x), sock)
            return
        src = _as_sock(v)
        if src is not None:
            self.links.new(src, sock)
        else:
            if isinstance(v, bool) and sock.type in ('VALUE', 'INT'):
                v = float(v)
            sock.default_value = v

    def inp(self, name: str) -> S:
        return S(self, _pick(self.gin.outputs, name))

    def out(self, **kw) -> None:
        for k, v in kw.items():
            self.set(_pick(self.gout.inputs, k), v)

    # ----------------------------------------------------------- math
    def math(self, op: str, a: Any, b: Any = None, c: Any = None, clamp: bool = False) -> S:
        ins = {0: a}
        if b is not None:
            ins[1] = b
        if c is not None:
            ins[2] = c
        return self.n('ShaderNodeMath', ins, operation=op, use_clamp=clamp)[0]

    def vmath(self, op, a, b=None, c=None, scale=None):
        ins = {0: a}
        if b is not None:
            ins[1] = b
        if c is not None:
            ins[2] = c
        if scale is not None:
            ins['Scale'] = scale
        nd = self.n('ShaderNodeVectorMath', ins, operation=op)
        if op in ('DOT_PRODUCT', 'LENGTH', 'DISTANCE'):
            return nd['Value']
        return nd['Vector']

    def cmp(self, op: str, a: S, b: float | S, eps: float = 0.001) -> S:
        nd = self.n('FunctionNodeCompare', None, data_type='FLOAT', operation=op)
        self.set(_pick(nd.node.inputs, 'A'), a)
        self.set(_pick(nd.node.inputs, 'B'), b)
        if op in ('EQUAL', 'NOT_EQUAL'):
            self.set(_pick(nd.node.inputs, 'Epsilon'), eps)
        return nd['Result']

    def bmath(self, op: str, a: S, b: S | None = None) -> S:
        ins = {0: a}
        if b is not None:
            ins[1] = b
        return self.n('FunctionNodeBooleanMath', ins, operation=op)[0]

    def vec(self, x: float | S = 0.0, y: float | S = 0.0, z: float | S = 0.0) -> S:
        return self.n('ShaderNodeCombineXYZ', {'X': x, 'Y': y, 'Z': z})[0]

    def sep(self, v: S) -> tuple[S, ...]:
        key = (v.s.node.name, v.s.identifier)
        if key not in self._sep_cache:
            nd = self.n('ShaderNodeSeparateXYZ', {0: v})
            self._sep_cache[key] = (nd['X'], nd['Y'], nd['Z'])
        return self._sep_cache[key]

    def switch(self, typ: str, cond: S, f: S, t: S | tuple[int, ...]) -> S:
        nd = self.n('GeometryNodeSwitch', None, input_type=typ)
        self.set(_pick(nd.node.inputs, 'Switch'), cond)
        self.set(_pick(nd.node.inputs, 'False'), f)
        self.set(_pick(nd.node.inputs, 'True'), t)
        return nd['Output']

    def clamp(self, v, lo, hi):
        return self.n('ShaderNodeClamp', {'Value': v, 'Min': lo, 'Max': hi})[0]

    def floor(self, v: S) -> S:
        return self.math('FLOOR', v)

    def maxf(self, a: S, b: float) -> S:
        return self.math('MAXIMUM', a, b)

    def minf(self, a, b):
        return self.math('MINIMUM', a, b)

    def atan2(self, y: S, x: S) -> S:
        return self.math('ARCTAN2', y, x)

    def mod(self, a: S, b: S) -> S:
        return self.math('FLOORED_MODULO', a, b)

    def rand(self, lo: float = 0.0, hi: float = 1.0, id: S | None = None, seed: int = 0, typ: str = 'FLOAT') -> S:
        nd = self.n('FunctionNodeRandomValue', None, data_type=typ)
        self.set(_pick(nd.node.inputs, 'Min'), lo)
        self.set(_pick(nd.node.inputs, 'Max'), hi)
        if id is not None:
            self.set(_pick(nd.node.inputs, 'ID'), id)
        self.set(_pick(nd.node.inputs, 'Seed'), seed)
        return nd['Value']

    def index(self) -> S:
        return self.n('GeometryNodeInputIndex')[0]

    def pos(self) -> S:
        return self.n('GeometryNodeInputPosition')[0]

    def normal(self) -> S:
        return self.n('GeometryNodeInputNormal')['Normal']

    def euler(self, x: float | S = 0.0, y: float = 0.0, z: float | S = 0.0) -> S:
        return self.n('FunctionNodeEulerToRotation', {0: self.vec(x, y, z)})[0]

    # ----------------------------------------------------------- attributes
    def attr(self, name: str, typ: str = 'FLOAT') -> S:
        return self.n('GeometryNodeInputNamedAttribute', {'Name': name}, data_type=typ)['Attribute']

    def store(
        self, geo: S, name: str, value: float | S, typ: str = 'FLOAT', domain: str = 'POINT', sel: S | None = None
    ) -> S:
        nd = self.n('GeometryNodeStoreNamedAttribute', None, data_type=typ, domain=domain)
        self.set(nd.i('Geometry'), geo)
        self.set(nd.i('Name'), name)
        self.set(nd.i('Value'), value)
        if sel is not None:
            self.set(nd.i('Selection'), sel)
        return nd[0]

    def sample_index(self, geo: S, value: S, idx: S | int, typ: str = 'FLOAT', domain: str = 'POINT') -> S:
        nd = self.n('GeometryNodeSampleIndex', None, data_type=typ, domain=domain)
        self.set(nd.i('Geometry'), geo)
        self.set(nd.i('Value'), value)
        self.set(nd.i('Index'), idx)
        return nd['Value']

    # ----------------------------------------------------------- geometry
    def join(self, *geos) -> S:
        geos = [g for g in geos if g is not None]
        nd = self.n('GeometryNodeJoinGeometry')
        for g in reversed(geos):  # multi-input sockets insert at the top
            self.links.new(_as_sock(g), nd.node.inputs[0])
        return nd[0]

    def join_ordered(self, geos):
        """join keeping the given order (matters for Geometry to Instance / pick instance)"""
        nd = self.n('GeometryNodeGeometryToInstance')
        for g in geos:
            self.links.new(_as_sock(g), nd.node.inputs[0])
        return nd[0]

    def xform(self, geo: S, t: S | tuple = (0, 0, 0), r: S | None = None, s: tuple[int, ...] = (1, 1, 1)) -> S:
        ins = {'Geometry': geo, 'Translation': t, 'Scale': s}
        if r is not None:
            ins['Rotation'] = r
        return self.n('GeometryNodeTransform', ins)[0]

    def setmat(self, geo: S, mat: bpy.types.Material, sel: S | None = None) -> S:
        ins = {'Geometry': geo, 'Material': mat}
        if sel is not None:
            ins['Selection'] = sel
        return self.n('GeometryNodeSetMaterial', ins)[0]

    def box(
        self, x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, mat: bpy.types.Material | None = None
    ) -> S:
        """axis aligned box from constant extents"""
        c = self.n('GeometryNodeMeshCube', {'Size': (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))})[0]
        g = self.xform(c, t=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        if mat is not None:
            g = self.setmat(g, mat)
        return g

    def realize(self, geo: S) -> S:
        return self.n('GeometryNodeRealizeInstances', {'Geometry': geo})[0]

    def boolean(self, op: str, a: S | None = None, bs: Sequence[S] = (), solver: str = 'MANIFOLD') -> S:
        nd = self.n('GeometryNodeMeshBoolean', None, operation=op, solver=solver)
        if a is not None:
            self.set(nd.i('Mesh 1'), a)
        for b in bs:
            self.links.new(_as_sock(b), nd.i('Mesh 2'))
        return nd['Mesh']

    def each(self, geo: S, domain: str, body: Callable) -> S:
        """For Each Geometry Element: body(element, index) returns the geometry made from one element"""
        a = self.n('GeometryNodeForeachGeometryElementInput')
        b = self.n('GeometryNodeForeachGeometryElementOutput', domain=domain)
        a.node.pair_with_output(b.node)
        self.set(a.node.inputs['Geometry'], geo)
        made = body(S(self, a.node.outputs['Element']), S(self, a.node.outputs['Index']))
        self.links.new(_as_sock(made), [i for i in b.node.inputs if i.type == 'GEOMETRY'][-1])
        return S(self, [o for o in b.node.outputs if o.type == 'GEOMETRY'][-1])

    def separate(self, geo: S, sel: S, domain: str = 'POINT') -> tuple[S, S]:
        nd = self.n('GeometryNodeSeparateGeometry', {'Geometry': geo, 'Selection': sel}, domain=domain)
        return nd['Selection'], nd['Inverted']

    def delete(self, geo: S, sel: S, domain: str = 'POINT') -> S:
        return self.n('GeometryNodeDeleteGeometry', {'Geometry': geo, 'Selection': sel}, domain=domain)[0]

    def instance(
        self,
        pts: S,
        inst: S,
        sel: S | None = None,
        pick: bool = False,
        idx: S | None = None,
        rot: S | None = None,
        scale: S | None = None,
    ) -> S:
        ins = {'Points': pts, 'Instance': inst, 'Pick Instance': pick}
        if sel is not None:
            ins['Selection'] = sel
        if idx is not None:
            ins['Instance Index'] = idx
        if rot is not None:
            ins['Rotation'] = rot
        if scale is not None:
            ins['Scale'] = scale
        return self.n('GeometryNodeInstanceOnPoints', ins)[0]

    def pick_instance(
        self, pts: S, geos: list[S], idx: S, sel: S | None = None, rot: S | None = None, scale: S | None = None
    ) -> S:
        """order-independent replacement for Pick Instance: one Instance on Points per variant"""
        outs = []
        for k, g in enumerate(geos):
            s = idx.eq(float(k), eps=0.25)
            if sel is not None:
                s = sel & s
            outs.append(self.instance(pts, g, sel=s, rot=rot, scale=scale))
        return self.join(*outs)

    def translate_inst(self, inst: S, t: S, local: bool = True) -> S:
        return self.n('GeometryNodeTranslateInstances', {'Instances': inst, 'Translation': t, 'Local Space': local})[0]

    def set_pos(self, geo: S, pos: S | None = None, offset: Any = None, sel: Any = None) -> S:
        ins = {'Geometry': geo}
        if pos is not None:
            ins['Position'] = pos
        if offset is not None:
            ins['Offset'] = offset
        if sel is not None:
            ins['Selection'] = sel
        return self.n('GeometryNodeSetPosition', ins)[0]

    def group(self, tree: Any, ins: dict[str, S] | None = None) -> N:
        nd = self.n('GeometryNodeGroup')
        nd.node.node_tree = tree
        if ins:
            for k, v in ins.items():
                self.set(_pick(nd.node.inputs, k), v)
        return nd

    def line_points(self, count: int, start: tuple[float, ...], offset: tuple) -> S:
        """mesh line of `count` points, start + i*offset"""
        return self.n(
            'GeometryNodeMeshLine', {'Count': count, 'Start Location': start, 'Offset': offset}, mode='OFFSET'
        )[0]
