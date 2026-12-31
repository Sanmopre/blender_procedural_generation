"""Invents a sample of a style (styles/<name>.json): a street crossing with its buildings, gardens and terrain (places.py).

The output has the same shape as the files made from real data (Catastro buildings, OpenStreetMap ways), so prep.py,
prep_site.py and the Blender build treat an invented crossing and the real centre of Huelva alike. On top of those, a layout
may carry what maps do not know:

  buildings[].style     architecture of one building (family, wall, floors... see scripts/facade.py, scripts/families.py)
  parts[].roof          {"eaves": [0/1 per edge], "pitch": degrees, "cap": max rise}; an edge without eave is a gable
  surfaces              [{cls, ring}] lawns, driveways, sand, water... (classes: blender/site_tree.py)
  rows                  [{k: "kit|{json}", x, y, yaw, s, up}] single things (cars, boats, wells...)
  fences                [{k: "kit|{json}", pts, L}] a kit repeated every L metres along a line
  relief                {x0, y0, step, h} height grid

usage: python scripts/layout.py <style> <out_buildings.json> <out_streets.json> [--seed N]
"""

from __future__ import annotations

from typing import Any
from typing import TYPE_CHECKING

import json, math, os, random, sys
from shapely.geometry.polygon import orient

if TYPE_CHECKING:
    from shapely.geometry import Polygon


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plans
from files import read_json, write_json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_style(name: str) -> dict:
    """a style by the name of its file in styles/, or by its path, checked"""
    path = name if name.endswith('.json') else os.path.join(ROOT, 'styles', f'{name}.json')
    if not os.path.exists(path):
        known = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json'))
        sys.exit(f'there is no style {name}; styles/ has {", ".join(known)}')
    return plans.check(read_json(path), plans.Style, path)


def polys(g: Polygon) -> list[Polygon]:
    return [h for h in getattr(g, 'geoms', [g]) if h.geom_type == 'Polygon' and h.area > 0.5]


def ring(p: Polygon) -> list[list[float]]:
    return [[round(x, 3), round(y, 3)] for x, y in list(orient(p, 1).exterior.coords)[:-1]]


def spec(kit: str, **kw) -> str:
    return kit + '|' + json.dumps(kw, sort_keys=True, ensure_ascii=False)


class Layout:
    def __init__(self, style: dict, seed: Any = None) -> None:
        self.style = style
        self.p = style['layout']
        self.seed0 = seed if seed is not None else style.get('seed', 1)
        self.rnd = random.Random(self.seed0)
        w, h = self.p['size']
        self.box = (-w / 2, -h / 2, w / 2, h / 2)
        self.buildings, self.ways, self.nodes = [], [], []
        self.surfaces, self.rows, self.fences = [], [], []
        self.nid = 0
        self.height = lambda x, y: 0.0
        self.ground = None  # class of the ground outside the streets

    # ------------------------------------------------------------ writers
    def key(self, *parts) -> None:
        """the random choices that follow depend on this key alone (kind and place, with the seed), not on how many were drawn
        before: one more bench in one square leaves every other square, street and feature as it was"""
        self.rnd.seed(' '.join(f'{p:.1f}' if isinstance(p, float) else str(p) for p in (self.seed0, *parts)))

    def road(self, pts: list[tuple[float, float]], hw: str = 'residential', name: str = '', **tags) -> None:
        """nodes at equal positions are shared, so crossing streets make a junction"""
        ids = []
        for x, y in pts:
            k = next((n['id'] for n in self.nodes if math.dist(n['xy'], (x, y)) < 0.05), None)
            if k is None:
                self.nid += 1
                k = self.nid
                self.nodes.append({'id': k, 'xy': [x, y], 'tags': {}})
            ids.append(k)
        self.ways.append(
            {
                'nodes': ids,
                'pts': [list(p) for p in pts],
                'tags': {'highway': hw, 'name': name, **{k.replace('__', ':'): str(v) for k, v in tags.items()}},
            }
        )

    def tag(self, x: float, y: float, **t) -> None:
        self.nid += 1
        self.nodes.append({'id': self.nid, 'xy': [x, y], 'tags': t})

    def surface(self, cls: str, geom: Polygon) -> None:
        for g in polys(geom):
            self.surfaces.append(
                {
                    'cls': cls,
                    'ring': ring(g),
                    'holes': [[[round(x, 3), round(y, 3)] for x, y in list(h.coords)[:-1]] for h in g.interiors],
                }
            )

    def put(self, kit: str, x: float, y: float, /, yaw: float = 0.0, s: float = 1.0, up: float = 0.0, **kw) -> None:
        self.rows.append(
            {'k': spec(kit, **kw), 'x': round(x, 3), 'y': round(y, 3), 'yaw': round(yaw, 4), 's': s, 'up': up}
        )

    def model(self, n, x, y, /, yaw=0.0, s=1.0, ratio=0.5, up=0.0, **kw):
        self.put('model', x, y, yaw=yaw, s=s, up=up, n=n, ratio=ratio, **kw)

    def fence(self, kit: str, pts: list[tuple[float, float]], L: float, **kw) -> None:
        self.fences.append({'k': spec(kit, L=L, **kw), 'pts': [[round(x, 3), round(y, 3)] for x, y in pts], 'L': L})

    def building(self, parts: list[tuple], use: str = 'residential', year: int = 1970, **style) -> None:
        """parts: [(polygon, floors, roof or None[, role])]. roof: eaves or axis (ridge direction), pitch, cap, over (overhang) and,
        when the roof covers another outline than the walls, poly"""
        rows = []
        for i, (poly, floors, roof, *role) in enumerate(parts):
            r = {
                'floors_above': floors,
                'polys': [{'exterior': ring(poly)}],
                'role': role[0] if role else 'wing' if i else 'main',
            }
            if roof:
                roof = dict(roof)
                e = roof.pop('axis', None)  # ridge direction -> eaves on the edges along it
                R = ring(poly)

                def eaves(R):
                    return [
                        1 if abs(math.cos(math.atan2(b[1] - a[1], b[0] - a[0]) - e)) > 0.8 else 0
                        for a, b in zip(R, R[1:] + R[:1])
                    ]

                if e is not None:
                    roof['eaves'] = eaves(R)
                if 'poly' in roof:
                    roof['poly'] = ring(roof['poly'])
                    roof['poly_eaves'] = eaves(roof['poly'])
                r['roof'] = roof
            rows.append(r)
        self.buildings.append(
            {
                'ref': f'{self.style["name"][:3].upper()}{len(self.buildings):03d}',
                'year': year,
                'use': use,
                'style': style,
                'footprint': [q for r in rows for q in r['polys']],
                'parts': rows,
            }
        )

    # ------------------------------------------------------------ land
    def relief(self, step: float = 1.0) -> dict:
        x0, y0, x1, y1 = (v + (-20 if i < 2 else 20) for i, v in enumerate(self.box))
        nx, ny = int((x1 - x0) / step) + 1, int((y1 - y0) / step) + 1
        return {
            'x0': x0,
            'y0': y0,
            'step': step,
            'h': [[round(self.height(x0 + i * step, y0 + j * step), 3) for i in range(nx)] for j in range(ny)],
        }

    # ------------------------------------------------------------ results
    def save(self, cat: str, osm: str) -> None:
        """writes the invented place the way extract_catastro.py and extract_osm.py write a real one"""
        meta = {'center': [0, 0], 'crs': 'local', 'site_box': list(self.box)}
        write_json(cat, {**meta, 'buildings': self.buildings})
        write_json(
            osm,
            {
                'center_utm': [0, 0],
                'ways': self.ways,
                'nodes': self.nodes,
                'surfaces': self.surfaces,
                'rows': self.rows,
                'fences': self.fences,
                'relief': self.relief(),
                'ground': self.ground,
                'style': self.style,
            },
        )
        print(
            self.style['name'],
            len(self.buildings),
            'buildings',
            len(self.ways),
            'streets',
            len(self.surfaces),
            'surfaces',
            len(self.rows),
            'things',
            len(self.fences),
            'fences',
        )


def main() -> None:
    a = sys.argv[1:]
    seed = None
    if '--seed' in a:
        i = a.index('--seed')
        seed = int(a[i + 1])
        del a[i : i + 2]
    import places

    style = load_style(a[0])
    L = Layout(style, seed)
    places.crossing(L)
    L.save(a[1], a[2])


if __name__ == '__main__':
    main()
