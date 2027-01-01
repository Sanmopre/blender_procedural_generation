"""A planned town (scripts/prep.py, scripts/prep_site.py) -> its model, with Blender 5.3:
  blender -b --factory-startup --python blender/build.py -- <plan.json> <out> [--render] [--no-export] [--no-webp] [--one-file]
  python blender/build.py -- ...                                             the same with the package bpy
  --shots [--draft] [--shot <name,name>]   the photos listed in the style file; --render: photos of a real place
  --only <bid,bid>                         a quick test with a few buildings

Writes <out>.glb, <out>.blend and <out>.report.json (triangles, walls that are missing, openings that are walled up). The exit code
is 0 only when all of it was made.

Every building is an empty B_<ref> (catastro extras) with four meshes B_<ref>_LOD0/1/2/3; street props are
Props_<Category>_LOD<n> objects whose GN output stays instanced (one glTF mesh per kit). LOD distances: lod.py.
The pictures go to textures/ next to the GLB, shared by every model built into the same folder (scripts/share_textures.py);
--one-file keeps them inside.
"""

from __future__ import annotations

from typing import Any
from collections.abc import Callable
from collections.abc import Collection

import argparse, json, math, os, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'blender'), os.path.join(ROOT, 'scripts')]
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import intersect_point_line

import collisions, export_util, facade_kits, kit_library, kits, lod, main_tree, materials, plans, render, share_textures, site_build, surfaces, tree_kits
from files import read_json, write_json
from runner import arguments, log, run

OPEN_ASSETS = (
    'Textures and models: Poly Haven (polyhaven.com), CC0 1.0. Vehicles: OpenX Assets (Dogan Ulus and others), '
    '3dcity.live (Michael van Bonn), CC BY 4.0. '
)
INVENTED = OPEN_ASSETS + 'Invented layout. See CREDITS.md'
REAL = OPEN_ASSETS + (
    'Buildings: Direccion General del Catastro. Streets: (c) OpenStreetMap contributors, ODbL. '
    'Terrain: MDT05 (c) IGN/CNIG, CC BY 4.0. See CREDITS.md'
)
SEG_KEYS = ['sx', 'sy', 'dx', 'dy', 'L', 'z0', 'z1', 'floors', 'win', 'street', 'bid', 'seg', 'roof', 'wallmat']


def add_attr(me: bpy.types.Mesh, name: str, domain: str, values: list[float], typ: str = 'FLOAT') -> None:
    a = me.attributes.new(name, typ, domain)
    a.data.foreach_set('value', values)


def bvh_of(me: bpy.types.Mesh) -> Any:
    return BVHTree.FromPolygons([v.co[:] for v in me.vertices], [p.vertices[:] for p in me.polygons])


def shape_of(specs: list[str], colls: list[bpy.types.Collection]) -> Any:
    """spec -> the mesh used for the test: the middle level, or the close one for what only exists there"""
    r = {}
    for i, k in enumerate(specs):
        if k.startswith(('tree|', 'street_tree|')):
            r[k] = tree_kits.hull(**json.loads(k.partition('|')[2]))
            continue
        near, mid = (c.objects[f'{c.name}_{i:04d}'].data for c in colls[:2])
        r[k] = mid if len(mid.polygons) else near
    return r.__getitem__


def rank(keys: list[str]) -> dict[str, int]:
    return {k: i for i, k in enumerate(keys)}


def group_of(name: str) -> str:
    if name.startswith('B_'):
        return ('BuildingKits_LOD' if '_kits_' in name else 'Buildings_LOD') + name[-1]
    return name


class TownBuilder:
    """one plan -> one model. build() takes the steps in order, then export() and the photos"""

    def __init__(self, data: dict, site: dict, out: str) -> None:
        """data: the plan of prep.py; site: that of prep_site.py, or None; out: where the results go, without an ending"""
        self.data, self.site, self.out = data, site, out
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.buildings = {b['bid']: b for b in data['buildings']}
        self.closest = data.get('closest', 0)  # (blocks around the detailed ones do without the closest level)
        self.inputs, self.output = self.coll('SB_Inputs', hide=True), self.coll('SB_Buildings')
        self.verts, self.faces, self.eaves = [], [], []
        self.face_values = {
            k: []
            for k in (
                'height',
                'roof',
                'bid',
                'wallmat',
                'roofmat',
                'top',
                'chimney',
                'pitch',
                'cap',
                'over',
                'party',
                'found',
            )
        }
        self.objects, self.parents, self.site_objects = [], {}, []
        self.triangles, self.uniq, self.ninst = {}, {}, {}
        self.broken, self.walled = [], []

    def build(self) -> None:
        """everything as objects of the scene"""
        self.read_walls()
        self.make_materials()
        self.make_kits()
        self.settle()
        self.make_tree()
        self.make_buildings()
        self.pick_solvers()
        self.make_site()
        kit_library.finish()
        for ob in self.objects:
            ob.modifiers[0].show_viewport = True
        self.note_sources()
        self.examine()

    def report(self) -> dict[str, Collection[str]]:
        """what whoever asked for the model wants to know"""
        return {'triangles': self.triangles, 'missing_walls': self.broken, 'walled_up': self.walled}

    def coll(self, name: str, hide: bool = False) -> bpy.types.Collection:
        c = bpy.data.collections.new(name)
        self.scene.collection.children.link(c)
        if hide:
            self.scene.view_layers[0].layer_collection.children[name].exclude = True
        return c

    def footprint(self, p: dict, poly: list[list[float]], eave: list[int], roof: float) -> None:
        """roof: 0 flat, 1 pitched, 2 only a roof (its outline differs from the one of the walls)"""
        st = self.buildings[p['bid']]
        base = len(self.verts)
        old = 'roof_mat' not in st
        self.verts.extend((x, y, 0.0) for x, y in poly)
        self.faces.append(tuple(range(base, base + len(poly))))
        for k, v in (
            ('height', p['height']),
            ('roof', roof),
            ('bid', p['bid']),
            ('wallmat', st['wall_mat']),
            ('found', st.get('found', 1.2)),
            ('party', int(st.get('zone', 'andalusian') == 'andalusian' and st['family'] not in ('iglesia', 'mercado'))),
            ('roofmat', -1 if old else st['roof_mat']),
            ('top', p.get('top', st.get('top', -1))),
            (
                'chimney',
                1 if old or (st['family'] in ('house', 'cottage', 'timber') and p.get('role', 'main') == 'main') else 0,
            ),
            ('pitch', math.radians(p.get('pitch', 24))),
            ('cap', p.get('cap', 2.6)),
            ('over', p.get('over', 0.45)),
        ):
            self.face_values[k].append(v)
        self.eaves.extend(float(e) for e in eave)

    def read_walls(self) -> None:
        """the outlines of the parts and the runs of facade as meshes, for the node tree"""
        mine = [p for p in self.data['parts'] if p['bid'] in self.buildings]
        for p in mine:
            self.footprint(p, p['poly'], p['eave'], 0 if 'roof_poly' in p or p.get('planned') else p['roof'])
        for p in mine:  # (after all the walls: the parts keep their numbers)
            if 'roof_poly' in p:
                self.footprint(p, p['roof_poly'], p['roof_eave'], 2)
        me = bpy.data.meshes.new('SB_Footprints')
        me.from_pydata(self.verts, [], self.faces)
        for k, v in self.face_values.items():
            add_attr(me, k, 'FACE', [float(x) for x in v])
        add_attr(me, 'eave', 'CORNER', self.eaves)
        me.attributes.new('solver', 'INT', 'FACE')
        self.footprints = bpy.data.objects.new('SB_Footprints', me)
        self.inputs.objects.link(self.footprints)
        self.roofs = self.roof_solids([r for r in self.data.get('roofs', []) if r['bid'] in self.buildings])
        sv, se, sa = [], [], {k: [] for k in SEG_KEYS}
        for si, s in enumerate(self.data['segments']):
            (x0, y0), (x1, y1) = s['start'], s['end']
            L = math.hypot(x1 - x0, y1 - y0)
            st = self.buildings[s['bid']]
            rec = {
                'sx': x0,
                'sy': y0,
                'dx': (x1 - x0) / L,
                'dy': (y1 - y0) / L,
                'L': L,
                'z0': s['z0'],
                'z1': s['z1'],
                'floors': s['floors'],
                'win': s['windows'],
                'street': s['street'],
                'bid': s['bid'],
                'seg': si,
                'roof': self.data['parts'][s['part']]['roof'],
                'wallmat': st['wall_mat'],
            }
            sv += [(x0, y0, 0.0), (x1, y1, 0.0)]
            se.append((2 * si, 2 * si + 1))
            for k in SEG_KEYS:
                sa[k] += [float(rec[k])] * 2
        me = bpy.data.meshes.new('SB_Segments')
        me.from_pydata(sv, se, [])
        for k in SEG_KEYS:
            add_attr(me, k, 'POINT', sa[k])
        self.segments = bpy.data.objects.new('SB_Segments', me)
        self.inputs.objects.link(self.segments)
        log('inputs', len(self.data['parts']), 'parts', len(self.data['segments']), 'segments')

    def roof_solids(self, rows: list[dict]) -> bpy.types.Object:
        """the roofs planned by scripts/roofs.py: their faces on top, closed by upright sides and a level underside"""
        vs, fs, at = [], [], {k: [] for k in ('bid', 'wallmat', 'roofmat', 'chimney', 'tilevar', 'theta0')}
        for r in rows:
            ids, count = {}, {}
            low = min(v[2] for f in r['faces'] for v in f['poly']) - 0.03

            def vertex(x, y, top):
                k = round(x, 3), round(y, 3), top
                if k not in ids:
                    ids[k] = len(vs)
                    vs.append((x, y, r['base'] + (z_at[k[:2]] if top else low)))
                return ids[k]

            z_at = {(round(x, 3), round(y, 3)): z for f in r['faces'] for x, y, z in f['poly']}
            n0 = len(fs)
            for f in r['faces']:
                ring = [(x, y) for x, y, _ in f['poly']]
                fs.append([vertex(x, y, True) for x, y in ring])
                fs.append([vertex(x, y, False) for x, y in ring[::-1]])
                for a, b in zip(ring, ring[1:] + ring[:1]):
                    k = tuple(round(v, 3) for v in (*a, *b))
                    count[k] = a, b
            for k, (a, b) in count.items():
                if (*k[2:], *k[:2]) not in count:  # an edge of the roof
                    fs.append([vertex(*b, True), vertex(*a, True), vertex(*a, False), vertex(*b, False)])
            st = self.buildings[r['bid']]
            for k, v in (
                ('bid', r['bid']),
                ('wallmat', st['wall_mat']),
                ('roofmat', r.get('mat', -1)),
                ('chimney', 0),
                ('tilevar', r['bid'] * 0.618 % 1),
                ('theta0', 0),
            ):
                at[k] += [float(v)] * (len(fs) - n0)
        me = bpy.data.meshes.new('SB_Roofs')
        me.from_pydata(vs, [], fs)
        for k, v in at.items():
            add_attr(me, k, 'FACE', v)
        ob = bpy.data.objects.new('SB_Roofs', me)
        self.inputs.objects.link(ob)
        return ob

    def make_materials(self) -> None:
        """every material, and the node group that lays them on the walls"""
        self.M = materials.build()
        self.M['roof_paint'] = materials.painted_roofs(self.data.get('roof_paint', []))
        facade_kits.WORDS.update(
            facade_kits.LANGUAGES.get(self.data.get('style', {}).get('buildings', {}).get('lang'), {})
        )
        self.materials = {}
        for v in self.M.values():
            if isinstance(v, dict):
                v = [m for e in v.values() for m in (e if isinstance(e, tuple) else (e,))]
            if isinstance(v, list):
                for m in v:
                    self.materials[m.name] = m
            else:
                self.materials[v.name] = v
        UVS = {name: materials.UV_SCALE.get(name, 1.0) for name in self.materials}
        # (the kits bring their UVs along; the trees below make these surfaces)
        surfaces = {
            m.name
            for k in ('wall', 'tile', 'top', 'roof_paint', 'dado', 'frame', 'sign', 'cont_lid')
            for m in self.M[k]
        } | {v.name for k, v in self.M.items() if not isinstance(v, (list, dict))}
        self.uv_tree = main_tree.uv_group(
            self.materials, {k: v for k, v in UVS.items() if k in surfaces or k in materials.CLASSIC}
        )
        self.roof_kits = kits.build_all(self.M)
        log('kits built', len(list(bpy.data.node_groups)))

    def hide(self, c: bpy.types.Collection) -> bpy.types.Collection:
        self.scene.view_layers[0].layer_collection.children[c.name].exclude = True
        return c

    def key_mat(self, k: str) -> bpy.types.Material:
        a, _, i = k.partition(':')
        return self.M[a][int(i)] if i else self.M[a]

    def make_kits(self) -> None:
        """planned facade pieces: one mesh per kind and level of detail"""
        self.trim_keys = sorted({r['m'] for r in self.data['trims']}) or ['stone']
        self.cut_specs = sorted({r['c'] for r in self.data['openings']})
        self.kit_specs = sorted({r['k'] for r in self.data['decor']})
        self.cutters = self.hide(kit_library.cutters(self.cut_specs, -1))
        self.kits = []
        for lv in (0, 1, 2, 3):
            c, n = kit_library.collection(f'SB_Kits_L{lv}', self.kit_specs, self.M, min(lv, 2), mid=lv == 2)
            self.kits.append(self.hide(c))
            log(f'facade kits LOD{lv}: {len(self.kit_specs)} kinds, {n} tris')

    def settle(self) -> None:
        """nothing may cut through anything else (collisions.py)"""
        self.space = collisions.Space()
        _base = (lambda r: self.site['bases'].get(str(r['bid']), 0.0)) if self.site else (lambda r: 0.0)
        _cube = [Vector((x, y, z)) for z in (-0.5, 0.5) for y in (-0.5, 0.5) for x in (-0.5, 0.5)]
        for r in self.data['trims']:
            c = (r['c'][0], r['c'][1], r['c'][2] + _base(r))
            self.space.add(
                'trim',
                _cube,
                [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)],
                collisions.matrix(c, r['yaw'], r['s']),
            )
        self.data['decor'] = collisions.settle(
            self.data['decor'],
            shape_of(self.kit_specs, self.kits),
            collisions.LOOSE,
            self.space,
            _base,
            log,
            'facades',
            self.data['openings'],
        )
        for k in ('decor', 'trims', 'openings'):  # (what stands in the next block was only there for the test)
            self.data[k] = [r for r in self.data[k] if not r.get('halo')]

    def point_object(self, name: str, rows: list[dict], index: Callable) -> bpy.types.Object:
        """rows: planned pieces; index: row -> number of the thing to instance"""
        me = bpy.data.meshes.new(name)
        me.from_pydata([r.get('p') or r['c'] for r in rows], [], [])
        ob = bpy.data.objects.new(name, me)
        self.inputs.objects.link(ob)
        add_attr(me, 'kit', 'POINT', [index(r) for r in rows], 'INT')
        for k, f in (
            ('bid', lambda r: r.get('bid', 0)),
            ('yaw', lambda r: r['yaw']),
            ('op', lambda r: r.get('op', 0)),
            ('sx', lambda r: r.get('s', (1, 1, 1))[0]),
            ('sy', lambda r: r.get('s', (1, 1, 1))[1]),
            ('sz', lambda r: r.get('s', (1, 1, 1))[2]),
        ):
            add_attr(me, k, 'POINT', [float(f(r)) for r in rows])
        return ob

    def make_tree(self) -> None:
        """the node tree that puts a building together"""
        ci, ti, ki = rank(self.cut_specs), rank(self.trim_keys), rank(self.kit_specs)
        self.openings = self.point_object('SB_Openings', self.data['openings'], lambda r: ci[r['c']])
        self.trims = self.point_object('SB_Trims', self.data['trims'], lambda r: ti[r['m']])
        self.decor = self.point_object('SB_Decor', self.data['decor'], lambda r: ki[r['k']])
        self.tree = main_tree.build(
            self.M,
            self.roof_kits,
            self.uv_tree,
            list(self.materials.values()),
            [self.key_mat(k) for k in self.trim_keys],
            party=self.data['crs'] != 'local'
            or self.data['style']['name'] == 'andalusian'
            or any('zone' in b for b in self.data['buildings']),
        )
        log('main tree nodes', len(self.tree.nodes))
        for ng in bpy.data.node_groups:
            for l in ng.links:
                if not l.is_valid:
                    a, b = f'{l.from_node.name}.{l.from_socket.name}', f'{l.to_node.name}.{l.to_socket.name}'
                    raise RuntimeError(f'the node tree {ng.name} has a link that cannot be: {a} -> {b}')

    def make_buildings(self) -> None:
        """one empty and its levels of detail per building"""
        for bid, st in sorted(self.buildings.items()):
            par = bpy.data.objects.new(f'B_{st["ref"]}', None)
            self.output.objects.link(par)
            for k in ('ref', 'year', 'use'):
                par[f'catastro_{k}'] = st[k]
            self.parents[bid] = par
            for lv, pieces in ((0, False), (0, True), (1, False), (1, True), (2, False), (3, False)):
                if lv < self.closest:
                    continue
                name = f'B_{st["ref"]}_kits_LOD{lv}' if pieces else f'B_{st["ref"]}_LOD{lv}'
                me = bpy.data.meshes.new(name)
                ob = bpy.data.objects.new(name, me)
                self.output.objects.link(ob)
                ob.parent = par
                mod = ob.modifiers.new('SpanishBuilding', 'NODES')
                mod.node_group = self.tree
                ids = {
                    s.name: s.identifier
                    for s in self.tree.interface.items_tree
                    if getattr(s, 'in_out', None) == 'INPUT'
                }
                mi = mod.properties.inputs  # Blender 5.x: inputs are RNA props named by socket identifier
                getattr(mi, ids['Footprints']).value = self.footprints
                getattr(mi, ids['Segments']).value = self.segments
                getattr(mi, ids['Building ID']).value = bid
                for k, v in (
                    ('Roofs', self.roofs),
                    ('Openings', self.openings),
                    ('Trims', self.trims),
                    ('Decor', self.decor),
                    ('Cutters', self.cutters),
                    ('Kits L0', self.kits[0]),
                    ('Kits L1', self.kits[1]),
                    ('Kits L2', self.kits[2]),
                    ('Kits L3', self.kits[3]),
                ):
                    getattr(mi, ids[k]).value = v
                getattr(mi, ids['LOD']).value = lv
                getattr(mi, ids['Kits']).value = pieces
                mod.show_viewport = False  # (the operators that import models re-evaluate the scene every time)
                lod.tag(ob, 'Buildings', lv)
                self.objects.append(ob)
        self.bid_of = {f'B_{b["ref"]}_LOD{self.closest}': b['bid'] for b in self.data['buildings']}

    def missing_wall(self, bvh: Any, bid: int, where: set | None = None) -> int:
        """square metres of the planned facade runs with nothing there (one ray per square metre)"""
        n = 0
        deep = [
            (r['p'], json.loads(r['c'])) for r in self.data['openings'] if r['bid'] == bid and '"rec": 0' not in r['c']
        ]  # the rooms of the shops
        for sg in self.data['segments']:
            L = math.dist(sg['start'], sg['end'])
            if sg['bid'] != bid or L < 0.4:
                continue
            u = Vector((sg['end'][0] - sg['start'][0], sg['end'][1] - sg['start'][1], 0)) / L
            out = Vector((-u.y, u.x, 0))
            for i in range(1, int(L) + 1):
                for k in range(int(max(0, sg['z1'] - sg['z0'] - 0.9)) + 1):
                    p = Vector((*sg['start'], sg['z0'] + 0.6 + k)) + u * min(L - 0.15, i - 0.4)
                    far = max(
                        [
                            c['rec']
                            for q, c in deep
                            if math.hypot(q[0] - p.x, q[1] - p.y) < c['w'] / 2 + 0.05
                            and -0.05 < p.z - q[2] < c['h'] + 0.05
                        ],
                        default=0,
                    )
                    hole = bvh.ray_cast(p + out * 0.12, -out, 0.8 + far)[0] is None
                    n += hole
                    if hole and where is not None:
                        where.add(sg['part'])  # (belfry openings and church doors are half a metre deep)
        return n

    def part_at(self, bid, p):
        """the part of a building whose outline is closest"""

        def far(poly):
            d = []
            for a, b in zip(poly, poly[1:] + poly[:1]):
                q, t = intersect_point_line((p[0], p[1]), a, b)
                d.append(math.dist(p[:2], a if t < 0 else b if t > 1 else q[:2]))
            return min(d)

        return min(
            (i for i, pt in enumerate(self.data['parts']) if pt['bid'] == bid),
            key=lambda i: far(self.data['parts'][i]['poly']),
        )

    def walled_up(self, bvh: Any, bid: int, where: set | None = None) -> int:
        """openings of the building that have wall in front of them"""
        n = 0
        for r in self.data['openings']:
            if r['bid'] == bid:
                c = json.loads(r['c'])
                out = Vector((-math.sin(r['yaw']), math.cos(r['yaw']), 0))
                p = Vector((r['p'][0], r['p'][1], r['p'][2] + c['z'] + c['h'] / 2))
                shut = bvh.ray_cast(p + out * 0.8, -out, 0.84)[0] is not None
                n += shut
                if shut and where is not None:
                    where.add(self.part_at(bid, r['p']))
        return n

    def pick_solvers(self) -> None:
        """try the other boolean solvers on the parts of every building that lost wall or has walled-up openings"""
        sol = self.footprints.data.attributes['solver'].data
        part_i = [i for i, p in enumerate(self.data['parts']) if p['bid'] in self.buildings]
        fixed = []
        for ob in self.objects:
            if ob.name not in self.bid_of:
                continue
            bid, t0 = self.bid_of[ob.name], time.time()
            ob.modifiers[0].show_viewport = True

            bad = set()  # the parts where something is wrong

            def defects():
                bad.clear()
                self.footprints.data.update()
                self.footprints.update_tag()
                bvh = bvh_of(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)
                return self.missing_wall(bvh, bid, bad) + self.walled_up(bvh, bid, bad)

            n0 = n = defects()
            mine = [f for f, i in enumerate(part_i) if self.data['parts'][i]['bid'] == bid]
            best = 0
            for way in (1, 2) if n else ():  # the whole building first, that is mostly enough
                for f in mine:
                    sol[f].value = way
                k = defects()
                if k < n:
                    n, best = k, way
            for f in mine:
                sol[f].value = best
            if n:
                defects()
            todo = set(bad)
            for f, i in enumerate(part_i):
                if n and i in todo:
                    best = sol[f].value
                    for way in {0, 1, 2} - {best}:
                        sol[f].value = way
                        k = defects()
                        if k < n:
                            n, best = k, way
                    sol[f].value = best
            ob.modifiers[0].show_viewport = False
            if n0:
                fixed.append(f'{ob.name} {n0} -> {n}')
            if time.time() - t0 > 60:
                log(f'  {ob.name}: {time.time() - t0:.0f} s to cut its openings')
        log('walls cut with another solver:', ', '.join(fixed) or 'none')

    def make_site(self) -> None:
        """terrain, streets, furniture; a flat piece of ground without a site"""
        self.origin = list(self.data['center_utm'])
        if self.site:
            self.origin = self.origin + [self.site['z0']]
            for bid, par in self.parents.items():
                par.location.z = self.site['bases'].get(str(bid), 0.0)
            self.site_objects = site_build.build(
                self.scene,
                self.site,
                self.M,
                self.uv_tree,
                list(self.materials.values()),
                self.inputs,
                self.output,
                self.footprints,
                log,
                self.space,
                shape_of,
                self.closest,
            )
        else:
            gx = [v[0] for v in self.verts]
            gy = [v[1] for v in self.verts]
            pad = 18
            me = bpy.data.meshes.new('Ground')
            x0, x1, y0, y1 = min(gx) - pad, max(gx) + pad, min(gy) - pad, max(gy) + pad
            me.from_pydata([(x0, y0, -0.01), (x1, y0, -0.01), (x1, y1, -0.01), (x0, y1, -0.01)], [], [(0, 1, 2, 3)])
            uv = me.uv_layers.new(name='UVMap')
            for li, lp in enumerate(me.loops):
                co = me.vertices[lp.vertex_index].co
                uv.data[li].uv = (co.x / 4.0, co.y / 4.0)
            me.materials.append(self.M['asphalt_tex'])
            self.site_objects = [bpy.data.objects.new('Ground', me)]
            self.output.objects.link(self.site_objects[0])

    def note_sources(self) -> None:
        """where everything comes from, for whoever opens the model"""
        if self.data['crs'] != 'local':
            self.scene['catastro_center_utm'] = self.data['center_utm']
        self.scene['crs'] = self.data['crs']
        self.credit = INVENTED if self.data['crs'] == 'local' else REAL
        self.scene['credits'] = self.credit
        self.scene['third_party_assets'] = [
            f'{c["name"]} - {c["url"]} - {c["license"]}'
            for c in read_json(os.path.join(ROOT, 'assets', 'credits.json'))['assets']
        ]
        for ob in list(self.parents.values()) + self.objects + self.site_objects:
            ob['origin_utm_epsg25830'] = self.origin

    def examine(self) -> None:
        """counts triangles, and looks for walls that are missing and openings that are walled up"""
        dg = bpy.context.evaluated_depsgraph_get()
        ntri = {}
        keep = {o.name for o in self.objects + self.site_objects}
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
                self.uniq.setdefault(g, {})[mk] = n
                self.ninst[g] = self.ninst.get(g, 0) + 1
            else:
                n = sum(len(p.vertices) - 2 for p in m.polygons)
                if src.name in self.bid_of:
                    bvh = bvh_of(m)
                    w = self.walled_up(bvh, self.bid_of[src.name])
                    gap = self.missing_wall(bvh, self.bid_of[src.name])
                    if w:
                        self.walled.append(f'{src.name} {w}')
                    if gap:
                        self.broken.append(f'{src.name} {gap} m2')
            g = group_of(src.name)
            self.triangles[g] = self.triangles.get(g, 0) + n
        log('buildings with missing walls:', ', '.join(self.broken) or 'none')
        log('buildings with walled-up openings:', ', '.join(self.walled) or 'none')
        for key in sorted(self.triangles):
            extra = (
                f'  ({self.ninst[key]} instances, unique meshes {sum(self.uniq[key].values())} tris)'
                if key in self.uniq
                else ''
            )
            log(f'{key:24s} tris {self.triangles[key]:9d}{extra}')
        log(
            f'LOD{self.closest} view (buildings + site + props) tris',
            sum(v for k, v in self.triangles.items() if k.endswith(f'LOD{self.closest}') or k.startswith('Site_')),
        )

    def export(self, webp: bool, share: bool, last: bool) -> None:
        """the GLB. last: nothing is done afterwards, so the objects made for it can stay"""
        for m in bpy.data.materials:  # before the instances are taken apart: evaluated copies miss what is set later
            m['surface_material'] = surfaces.of(m.name)
            m.update_tag()
        kit_objs = [o for o in self.objects + self.site_objects if '_kits_' in o.name or o.name.startswith('Props_')]
        holders, kit_copies = export_util.instances_to_objects(kit_objs, self.output, log)
        holders.update(
            export_util.bake([o for o in self.objects + self.site_objects if o not in kit_objs], self.output)
        )
        kit_objs = self.objects + self.site_objects
        export_util.swap_names(kit_objs, holders)
        for o in kit_objs:  # not exported: skip their (heavy) evaluation during the export
            for m in o.modifiers:
                m.show_viewport = False
        bpy.context.view_layer.update()
        bpy.ops.object.select_all(action='DESELECT')
        for ob in list(self.parents.values()) + list(holders.values()) + kit_copies:
            ob.select_set(True)
        # export_gn_mesh stays off: with it the exporter walks through all instances once per object (hours for a city)
        kw = dict(
            filepath=self.out + '.glb',
            export_format='GLB',
            use_selection=True,
            export_apply=False,
            export_extras=True,
            export_yup=True,
            export_gn_mesh=False,
            export_copyright=self.credit,
        )
        if webp:  # EXT_texture_webp (supported by Godot 4); ~5x smaller than JPEG/PNG in the GLB
            kw.update(export_image_format='WEBP', export_image_quality=88)
        bpy.ops.export_scene.gltf(**kw)
        if share:
            n, size, known = share_textures.share(self.out + '.glb')
            log(f'textures/: {n} pictures, {size // 1024} KB, {known} of them shared with models built before')
        log('exported', self.out + '.glb', os.path.getsize(self.out + '.glb') // 1024, 'KB')
        if last:
            return
        bpy.data.batch_remove(kit_copies + list(holders.values()))  # back to the GN objects for the previews
        for o in kit_objs:
            o.name = o.name.removesuffix('_gn')
            for m in o.modifiers:
                m.show_viewport = True
        bpy.context.view_layer.update()

    def photograph(self, draft, only):
        """the photos listed in the style file"""
        for ob in self.objects + self.site_objects:
            ob.hide_render = ob.get('lod', 0) > 0
        shots = self.data['style']['shots']
        if only:
            shots = {k: shots[k] for k in only}
        render.table(self.scene, self.M['cornice'])
        # the sun stands behind the photographer's shoulder, so that the fronts in the pictures are lit
        away = [Vector((c[0] - t[0], c[1] - t[1])).normalized() for c, t, *_ in self.data['style']['shots'].values()]
        sun = math.degrees(math.atan2(sum(v.y for v in away), sum(v.x for v in away))) + 38
        render.preview(
            self.scene,
            self.objects + self.site_objects,
            self.out,
            views={k: tuple(v) for k, v in shots.items()},
            sun_energy=5.0,
            sky_power=0.22,
            sun_from=self.data['style'].get('sun', sun),
            samples=10 if draft else 20,
            res=(1000, 625) if draft else (1440, 900),
        )
        log('photos')

    def preview(self):
        """photos of a real place, from places found by themselves"""
        for ob in self.objects + self.site_objects:  # previews show the closest level of detail only
            ob.hide_render = ob.get('lod', 0) > 0
        views = {'overview': ((55, -70, 55), (0, 0, 4), 35), 'top_ne': ((60, 60, 45), (0, 0, 4), 35)}
        views.update(
            render.street_views(
                self.data,
                validate=render.make_validator(self.scene, self.data),
                ground=render.make_ground(self.scene),
                bases=self.site['bases'] if self.site else None,
            )
        )
        if self.site:
            views.update(render.road_views(self.site, render.make_ground(self.scene)))
            views.update(render.prop_views(self.site, render.make_ground(self.scene)))
        render.preview(self.scene, self.objects + self.site_objects, self.out, views=views)
        log('rendered')


def only_some(data, bids):
    """a plan with these buildings alone"""
    for k in ('buildings', 'segments', 'openings', 'trims', 'decor', 'roofs'):
        data[k] = [r for r in data.get(k, []) if r['bid'] in bids]


def main():
    p = argparse.ArgumentParser(
        prog='build.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument('plan')
    p.add_argument('out')
    for flag in ('--render', '--no-export', '--no-webp', '--one-file', '--shots', '--draft'):
        p.add_argument(flag, action='store_true')
    p.add_argument('--shot', type=lambda t: t.split(','))
    p.add_argument('--only', type=lambda t: {int(x) for x in t.split(',')})
    a = p.parse_args(arguments())
    path, out = os.path.join(ROOT, a.plan), os.path.join(ROOT, a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    data = plans.check(read_json(path), plans.TownPlan, path)
    ground = os.path.join(os.path.dirname(path), 'site_' + os.path.basename(path))  # (a flat plane without it)
    if a.only:
        only_some(data, a.only)
    town = TownBuilder(
        data, plans.check(read_json(ground), plans.SitePlan, ground) if os.path.exists(ground) else None, out
    )
    town.build()
    bpy.ops.wm.save_as_mainfile(filepath=out + '.blend')
    log('saved blend')
    if not a.no_export:
        town.export(webp=not a.no_webp, share=not a.one_file, last=not (a.render or a.shots))
    if a.shots:
        town.photograph(a.draft, a.shot)
    if a.render:
        town.preview()
    write_json(out + '.report.json', town.report(), indent=1)


if __name__ == '__main__':
    run(main)
