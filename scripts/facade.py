"""Facade planner. Called by prep.py: decides the architecture of every building and places every opening, moulding
and piece of decoration on its facades and flat roofs. Nothing is modelled here; the output is three point lists that
blender/main_tree.py instances:

  openings  {c: opening shape (cut out of the wall), p, yaw, bid}
  trims     {m: material key, c: centre, s: size, yaw, bid, op}   op 1 = fused with the wall and cut by the openings,
                                                                  op 2 = laid over it (parapets, copings)
  decor     {k: "kit|{parameters}" (blender/facade_kits.py), p, yaw, bid, s}

The Spanish families, picked by year and use (or by the weights of the style preset) and kept different from their neighbours:
  eclectic  1900-1955 bourgeois block: pilasters or quoins, pediments, bulged balconies, balustrade with urns
  andaluz   lime-washed or albero walls, glazed bays (cierros), pot-bellied grilles, tiled dado, flower pots
  regional  brick and glazed tile, arched windows, rafter eaves
  block     1960-90 housing block: brick, sliding windows, blinds, awnings, laundry, air conditioning
  modern    from 1992: big openings, glass balconies, thin frames, polished stone base
  civic     public buildings: rusticated ground floor, arches, flags
More families (lofts, towers, houses, cottages, sheds...) live in families.py.
"""

from __future__ import annotations

from typing import Any
from collections.abc import Callable

import json, math, random
from typing import ClassVar
import families, shops
import clutter_atlas as atlas

STREETS = ['C/ MARINA', 'C/ PUERTO', 'C/ RÁBIDA', 'C/ PALOS', 'C/ BOCAS', 'C/ TETUÁN', 'C/ MÉNDEZ N.', 'C/ CONCEPCIÓN']
# wall materials (blender/materials.py M['wall']): 0 white 1 cream 2 ochre 3 salmon 4 red brick 5 brown brick 6 almagra
# 7 lime 8 albero 9 pale blue 10 old brick 11 mosaic tile
WALLS = {
    'eclectic': [1, 3, 2, 9, 0],
    'andaluz': [7, 8, 0, 6],
    'regional': [10, 7, 6],
    'block': [4, 5, 11, 1],
    'modern': [0, 11, 5, 1],
    'civic': [2, 7, 1],
}


def rule(preset: dict, plot: dict[str, float]) -> None:
    """first of the "real" rules of a style that fits a building of a real place. plot: area (m2), simple (convex outline), floors"""
    for r in (preset or {}).get('real', []):
        lo, hi = r.get('area', [0, 1e9])
        a, b = r.get('floors', [0, 1000])
        if lo <= plot['area'] < hi and a <= plot.get('floors', a) <= b and (not r.get('simple') or plot['simple']):
            return r
    return None


def family(year: int, use: str, rnd: random.Random, preset: dict | None = None) -> str:
    if preset and preset.get('families'):  # weights given by the style
        return rnd.choices(list(preset['families']), list(preset['families'].values()))[0]
    if 'publicServices' in use:
        return 'civic' if year < 1975 else 'modern'
    if year < 1962:
        return rnd.choice(['eclectic', 'andaluz', 'regional', 'eclectic', 'andaluz'])
    return 'block' if year < 1992 else 'modern'


def choose_style(ref, year, use, maxf, near, preset=None, own=None, plot=None):
    """near: styles of the neighbours decided so far (avoid the same wall or family next door). preset: the "buildings" part of a
    style file. own: what the layout already decided for this building. plot: size and shape, for the rules of real places"""
    preset, own = preset or {}, own or {}
    if plot and not own.get('family'):
        r = rule(preset, plot)
        if r:
            extra = random.Random(ref + 'rule')
            fam = r.get('families')
            preset = {
                **preset,
                'all': {
                    **preset.get('all', {}),
                    **r.get('all', {}),
                    **{k: extra.choice(v) for k, v in r.get('any', {}).items()},
                },
            }
            if fam:
                preset['families'] = fam
    rnd = random.Random(ref)
    best = None
    for _k in range(12):
        fam = own.get('family') or family(year, use, rnd, preset)
        walls = preset.get('walls', {}).get(fam) or WALLS.get(fam) or families.DEFAULTS[fam]['walls']
        wall = own.get('wall_mat', rnd.choice(walls))
        clash = sum((n['wall_mat'] == wall) * 3 + (n['family'] == fam) for n in near)
        if best is None or clash < best[0]:
            best = (clash, fam, wall)
    _, fam, wall = best
    streets = preset.get('streets') or STREETS
    if fam in families.DEFAULTS:
        st = {
            **families.BASE,
            **{k: v for k, v in families.DEFAULTS[fam].items() if k != 'walls'},
            'family': fam,
            'wall_mat': wall,
            'awning': rnd.randrange(6),
            'blind': rnd.randrange(3),
            'number': rnd.randrange(1, 60),
            'accent': rnd.randrange(6),
            'street': rnd.choice(streets),
            'seed': rnd.randrange(1 << 30),
            'lang': preset.get('lang', 'en'),
            'trades': preset.get('trades'),
        }
        if fam == 'timber':
            st['fr'] = rnd.choice([1, 0, 2, 1])
            st['shops'] = int(rnd.random() < 0.65)
        st.update(preset.get('all', {}))
        st.update(own)
        return st
    old = fam in ('eclectic', 'andaluz', 'regional', 'civic')
    st = {
        'family': fam,
        'wall_mat': wall,
        'upper_h': 3.3 if fam in ('eclectic', 'civic') else 3.15 if old else 2.95,
        'fr': rnd.choice(
            {
                'eclectic': [1, 0, 2, 4],
                'andaluz': [2, 1, 4],
                'regional': [1, 2],
                'block': [0, 0, 1],
                'modern': [3, 3, 0],
                'civic': [1, 2],
            }[fam]
        ),
        'dado': {
            'eclectic': rnd.choice([0, 4]),
            'andaluz': rnd.choice([1, 2, 3]),
            'regional': rnd.choice([1, 2, 3]),
            'block': rnd.choice([0, 5]),
            'modern': 5,
            'civic': 0,
        }[fam],
        'rustic': 1 if fam == 'civic' or (fam == 'eclectic' and rnd.random() < 0.5) else 0,
        'corner': rnd.choice(['quoins', 'pilasters', 'none']) if fam in ('eclectic', 'civic') else 'none',
        'sur': {
            'eclectic': 'mould',
            'andaluz': rnd.choice(['flat', 'azul']),
            'regional': rnd.choice(['brick', 'azul']),
            'block': 'none',
            'modern': rnd.choice(['none', 'flat']),
            'civic': rnd.choice(['quoin', 'mould']),
        }[fam],
        'bal': {
            'eclectic': rnd.choice(['belly', 'scroll', 'stone']),
            'andaluz': rnd.choice(['classic', 'belly']),
            'regional': rnd.choice(['classic', 'scroll']),
            'block': rnd.choice(['bars', 'classic']),
            'modern': rnd.choice(['glass', 'bars']),
            'civic': 'stone',
        }[fam],
        'arched': 1 if fam in ('regional', 'civic') and rnd.random() < 0.7 else 0,
        'bay_w': {'eclectic': 2.75, 'andaluz': 2.85, 'regional': 2.7, 'block': 3.0, 'modern': 3.3, 'civic': 3.1}[fam]
        + rnd.uniform(0, 0.35),
        'pitched': 0
        if fam == 'eclectic' and rnd.random() < 0.7
        else 1
        if old
        else (1 if maxf <= 2 or rnd.random() < 0.3 else 0),
        'cornice': {
            'eclectic': rnd.choice(['dentils', 'modillions']),
            'civic': 'modillions',
            'andaluz': 'plain',
            'regional': 'plain',
            'block': 'thin',
            'modern': 'thin',
        }[fam],
        'awning': rnd.randrange(6),
        'blind': rnd.randrange(3),
        'number': rnd.randrange(1, 60),
        'street': rnd.choice(streets),
        'seed': rnd.randrange(1 << 30),
        'accent': rnd.randrange(6),
        'lang': preset.get('lang', 'es'),
        'trades': preset.get('trades'),
        'flags': preset.get('flags', ['spain', 'eu'] if preset.get('lang', 'es') == 'es' else ['eu']),
    }
    st['shops'] = (
        0 if fam == 'civic' else 1 if ('retail' in use or 'office' in use or (maxf >= 3 and rnd.random() < 0.7)) else 0
    )
    if fam in preset.get('tiled', {}):  # share of the houses of a family with a tiled roof
        st['pitched'] = int(random.Random(ref + 'tiled').random() < preset['tiled'][fam])
    st.update(preset.get('all', {}))
    st.update(own)
    return st


FRIEZE = 1.17  # from the top of the wall to the foot of the band with the name of a public building
FLAGS = {
    'spain': 0,
    'andalusia': 1,
    'eu': 2,
}  # on public buildings (facade_kits.flag); a style names its own: buildings.flags
PLASTER = {0, 1, 2, 3, 6, 7, 8, 9, 21, 30, 33, 34, 35}  # walls (materials.py, M['wall']) that stain and flake
BRICK = {4, 5, 10, 25, 26, 27, 28}
LIT = (0.35, 0.10, 0.15, 0.20, 0.20)  # windows that stay dark at night, and the four kinds of the others


class Facades:
    def __init__(self) -> None:
        self.openings, self.trims, self.decor = [], [], []
        self.holes = []  # openings of the current run: u0, u1, z0, z1
        self.rolled = []  # its closed roller shutters: middle, width, height, where their face lies
        self.piers = []  # its pilasters, the same way
        self.shops = []  # for the street planner (terraces, boards, crates)
        self.town = shops.Shops(self)
        self.g = {}
        self.feet = []

    # ------------------------------------------------------------ slopes: g['gz'] = pavement in front of the run, every metre or so
    def street_z(self, u: float) -> float:
        """pavement at u, relative to the ground floor"""
        z = self.g.get('gz')
        if not z:
            return 0.0
        t = min(max(u / self.g['L'], 0.0), 1.0) * (len(z) - 1)
        i = min(int(t), len(z) - 2)
        return z[i] + (z[i + 1] - z[i]) * (t - i)

    def sloped(self):
        z = self.g.get('gz')
        return bool(z) and max(max(z), -min(z)) > 0.06

    def shift(self, u: float, z: float) -> float:
        """how far something of the ground floor moves with the pavement"""
        if not self.sloped() or z >= self.st['ground_h'] * 0.92 or self.st['family'] == 'tower':
            return 0.0
        return round(min(self.street_z(u), 0.35), 2)

    def buried(self, u: float, z: float, sill: float = 0.6) -> bool:
        return self.sloped() and self.street_z(u) > z + sill

    # ------------------------------------------------------------ local frame of the current run
    def at(self, u: float, out: float = 0.0, z: float = 0.0) -> list[float]:
        g = self.g
        return [
            round(g['sx'] + g['dx'] * u - g['dy'] * out, 4),
            round(g['sy'] + g['dy'] * u + g['dx'] * out, 4),
            round(z, 4),
        ]

    STAYS = (
        'quoins',
        'pilaster',
        'eave',
        'gutter',
        'balustrade',
        'urn',
        'lobby',
        'curtain',
        'corner_post',
        'crown',
        'rake',
        'weather',
    )

    def put(
        self, kit: str, u: float, z: float, /, out: float = 0.0, s: tuple[float, ...] = (1, 1, 1), yaw: Any = 0.0, **kw
    ) -> None:
        """places a piece at u along the wall and height z, unless it would be below the ground"""
        if kit not in self.STAYS:
            if self.buried(u, z + (kw.get('z') or 0)):
                return
            d = self.shift(u, z)
            z += d
            if kit in ('downpipe', 'buttress') and d:
                kw['h'] = round(kw['h'] - d, 2)
        self.decor.append(
            {
                'k': kit + '|' + json.dumps(kw, sort_keys=True, ensure_ascii=False),
                'p': self.at(u, out, z),
                'yaw': round(self.g['yaw'] + yaw, 5),
                'bid': self.bid,
                's': [round(v, 4) for v in s],
            }
        )

    def pane(self, u: float, z: float, /, i: int = 0, **kw) -> None:
        """a window picture. Two homes in three light up at night, some earlier and longer than others (materials.py, LIT_SHARE)"""
        p = self.at(u, 0, z)
        home = random.Random(
            f'{p[0]:.2f} {p[1]:.2f} {p[2]:.2f} {kw.get("z", 0)}'
        )  # (of its own: the look of the facade stays as it was)
        when = home.choices((None, 0, 1, 2, 3), LIT)[0]
        self.put('pane', u, z, i=i, **kw) if when is None else self.put(
            'pane', u, z, i=2 * when + i % 2, lit=True, **kw
        )

    def cut(self, u: float, z: float, /, **kw) -> None:
        """cuts an opening, moved with the ground on a slope"""
        if self.buried(u, z + (kw.get('z') or 0)):
            return
        d = self.shift(u, z)
        z += d
        if d < -2.2 and z - d < 0.01:
            self.feet.append((u, z + kw['z'] + kw['h'], kw['w']))
        self.holes.append((u - kw['w'] / 2, u + kw['w'] / 2, z + kw.get('z', 0), z + kw.get('z', 0) + kw['h']))
        self.openings.append(
            {
                'c': json.dumps(kw, sort_keys=True),
                'p': self.at(u, 0, z),
                'yaw': round(self.g['yaw'], 5),
                'bid': self.bid,
            }
        )

    def strip(self, m: str, u0: float, u1: float, y0: float, y1: float, z0: float, z1: float, op: int = 1) -> None:
        """a moulding. The plinth (everything below 1.3 m) follows a sloping pavement in steps"""
        gz = self.g.get('gz')
        if gz and op == 1 and z0 < -1 and self.sloped():
            z0 = min(gz) - 1.0
        if gz and op == 1 and z1 <= 1.3 and self.sloped() and self.st['family'] != 'tower':
            n = max(1, min(round((u1 - u0) / 1.6), math.ceil((max(gz) - min(gz)) / 0.12)))
            for i in range(n):
                a, b = u0 + (u1 - u0) * i / n, u0 + (u1 - u0) * (i + 1) / n
                d = round(max(self.street_z(a), self.street_z(b)) * 10) / 10
                self._strip(m, a, b, y0, y1, z0 if z0 < -1 else z0 + d, z1 + d, op)
            return
        self._strip(m, u0, u1, y0, y1, z0, z1, op)

    def lower_windows(self) -> None:
        """where the street falls away by a storey or more: windows between the door down there and the ground floor"""
        feet, self.feet = self.feet, []
        top = self.st['ground_h'] - 0.5
        for u, z, w in feet:
            n = int((top - z) / 2.7)
            for i in range(n):
                q = z + (top - z) * i / n
                k = round(q - self.shift(u, 0) + 0.85, 2)  # (window() moves with the pavement as well)
                self.window(
                    u, 0, min(1.1, w), 1.35, k, fr=min(self.st['fr'], 4), sur='flat', leaves=2 if w > 0.9 else 1
                )

    def _strip(self, m: str, u0: float, u1: float, y0: float, y1: float, z0: float, z1: float, op: int = 1) -> None:
        self.trims.append(
            {
                'm': m,
                'c': self.at((u0 + u1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
                's': [round(u1 - u0, 4), round(y1 - y0, 4), round(z1 - z0, 4)],
                'yaw': round(self.g['yaw'], 5),
                'bid': self.bid,
                'op': op,
            }
        )

    def frieze(self) -> bool:
        """a public building with a name has a plain band for it under the cornice; the windows of the top floor are lower there"""
        return bool((self.st.get('centre') or {}).get('sign')) and self.g['floors'] > 1 and self.st['upper_h'] >= 2.9

    def clear(self, u0: float, u1: float, z0: float, z1: float, mould: float = 0.38) -> bool:
        """no opening of this run, with the mouldings around it, and no pilaster in this piece of wall"""
        return not any(
            a - mould < u1 and b + mould > u0 and c - 0.05 < z1 and d + mould > z0 for a, b, c, d in self.holes
        ) and not any(a < u1 and b > u0 and c < z1 and d > z0 for a, b, c, d in self.piers)

    # ------------------------------------------------------------ openings
    def window(
        self,
        u: float,
        z: float,
        w: float,
        h: float,
        sill: float,
        arch: str = 'flat',
        fr: float = 0,
        sur: Any = 'none',
        hood: str | None = None,
        rec: float = 0.20,
        blind: bool | None = None,
        simple: bool = False,
        **frame,
    ) -> None:
        """an opening with glass, frame, sill, surround and hood"""
        rnd = self.rnd
        if self.buried(u, z, sill):
            return
        self.cut(u, z, w=w, h=h, z=sill, arch=arch, rec=rec)
        self.pane(u, z, w=w, h=h, z=sill, arch=arch, i=rnd.randrange(8), rec=rec)
        self.put('frame', u, z, w=w, h=h, z=sill, arch=arch, fr=fr, rec=rec, **frame)
        if sill > 0.2:
            self.put('sill', u, z, w=w, z=sill, stone=self.st['family'] != 'modern')
        if sur != 'none':
            self.put(
                'surround',
                u,
                z,
                w=w,
                h=h,
                z=sill,
                arch=arch,
                st=sur,
                mat='stone' if sur == 'quoin' else 'trim_white' if self.st['family'] == 'house' else 'cornice',
            )
        if hood:
            self.put('hood', u, z, w=w, z=round(sill + h + (0.17 if sur == 'mould' else 0.13), 3), st=hood)
        if blind and arch == 'flat' and rnd.random() < 0.75:
            self.put(
                'blind',
                u,
                z,
                w=round(w - 0.02, 3),
                h=h,
                z=sill,
                frac=rnd.choice([0.15, 0.3, 0.5, 0.75, 1.0]),
                c=self.st['blind'],
                rec=rec,
            )

    def upper_cell(
        self, u: float, z: float, bw: float, kind: str, f: int, top: bool, above: str, flowers: float
    ) -> None:
        """one bay of one upper floor. kind: W window, B balcony, M glazed bay, L long balcony door"""
        st, rnd, fam = self.st, self.rnd, self.st['family']
        fr, sur = st['fr'], st['sur']
        H = st['upper_h']
        free = above not in ('B', 'M', 'L')
        if fam == 'block':
            w = min(1.9 if kind == 'W' else 1.6, bw - 0.9)
            w = round(w * 10) / 10
            if kind == 'W':
                self.window(u, z, w, 1.35, 1.0, fr=fr, blind=True, leaves=2, handle=False)
                if rnd.random() < 0.14:
                    self.put('laundry', u, z + 0.80, w=1.6, seed=rnd.randrange(6))
                elif rnd.random() < 0.30:
                    self.ac(u, z + 0.18)
            else:
                self.window(u, z, w, 2.25, 0.0, fr=fr, blind=True, leaves=2, handle=False)
                self.put(
                    'balcony',
                    u,
                    z,
                    w=round(min(bw - 0.35, w + 1.1), 2),
                    st=st['bal'],
                    d=0.95,
                    box=rnd.randrange(5) if rnd.random() < flowers else None,
                )
                self.balcony_life(u, z, w, 0.95)
            if rnd.random() < 0.28:
                self.put(
                    'awning',
                    u,
                    z + (2.45 if kind == 'W' else 2.36),
                    w=round(w + 0.4, 2),
                    c=st['awning'],
                    d=0.85,
                    drop=0.6,
                )
            return
        if fam == 'modern':
            if kind == 'W':
                w = min(rnd.choice([1.2, 2.0]), round(bw - 0.7, 1))
                self.window(u, z, w, 1.75, 0.70, fr=fr, sur=sur, leaves=1 if w < 1.5 else 2, handle=False, th=0.045)
            else:
                w = min(2.2, round(bw - 0.6, 1))
                self.window(u, z, w, 2.35, 0.0, fr=fr, leaves=2, handle=False, th=0.045)
                self.put('balcony', u, z, w=round(min(bw - 0.2, w + 0.8), 2), st=st['bal'], d=1.15, box=None)
                self.balcony_life(u, z, w, 1.15)
            return
        arch = 'round' if st['arched'] and (f == 1 or top) else 'segment' if fam == 'regional' else 'flat'
        hood = None
        if fam in ('eclectic', 'civic') and free and not top:
            hood = 'pediment' if f == 1 else 'arc' if f == 2 else 'cornice'
            hood = hood if arch == 'flat' else None
        if fam in ('eclectic', 'civic') and top and arch == 'flat':
            hood = None
        if kind == 'M':
            self.cut(u, z, w=1.3, h=2.5, z=0.0, arch='flat', rec=0.2)
            self.put(
                'mirador',
                u,
                z,
                w=1.75,
                h=round(H - 0.38, 2),
                fr=0 if fam == 'andaluz' and rnd.random() < 0.6 else fr,
                i=rnd.randrange(8),
                roof=above != 'M',
            )
        elif kind in ('B', 'L'):
            w = 1.1 if bw > 2.4 else 1.0
            h = (2.4 if fam in ('eclectic', 'civic') else 2.3) - (0.15 if top else 0)
            if top and self.frieze():  # (the balcony door of a building with two floors)
                h, arch, sur, hood = round(min(h, H - FRIEZE - 0.13), 2), 'flat', 'flat', None
            self.window(
                u,
                z,
                w,
                h,
                0.0,
                arch=arch,
                fr=fr,
                sur=sur,
                hood=hood,
                leaves=2,
                panel=0.42,
                bars=1,
                transom=0 if arch == 'round' else 0.42,
            )
            if kind == 'B':
                self.put(
                    'balcony',
                    u,
                    z,
                    w=round(min(bw - 0.3, 2.1), 2),
                    st=st['bal'],
                    d=0.62,
                    box=rnd.randrange(8) if st['bal'] != 'stone' and rnd.random() < flowers else None,
                )
                self.balcony_life(u, z, w, 0.62)
            if fam == 'andaluz' and rnd.random() < 0.3:
                self.put('awning', u, z + h + 0.20, w=round(w + 0.4, 2), c=st['awning'], d=0.75, drop=0.55)
        else:
            w, h, s = (1.1, 1.65, 0.85) if fam in ('eclectic', 'civic') else (1.1, 1.45, 0.95)
            if fam in ('eclectic', 'civic') and top:
                w, h, s = 1.1, 1.4, 0.95
                if self.frieze():
                    s = 0.75
                    h = round(min(1.4, H - FRIEZE - 0.38 - s), 2)
            if top and fam in ('andaluz', 'regional'):
                h, s = 1.3, 0.9
            sh = fam in ('andaluz', 'regional') and arch != 'round' and self.shut and bw > 2.6 and rnd.random() < 0.85
            self.window(
                u,
                z,
                w,
                h,
                s,
                arch=arch,
                fr=fr,
                sur='flat' if sh and sur == 'azul' else sur,
                hood=hood,
                leaves=2,
                bars=2 if fam != 'regional' else 1,
                blind=fam == 'andaluz' and not sh,
            )
            if sh and sur != 'brick':
                self.put('shutters', u, z, w=w, h=h, z=s, fr=fr, out=0.03)
            elif sh:
                self.put('shutters', u, z, w=w, h=h, z=s, fr=fr)
            if rnd.random() < flowers * 0.8:
                self.put('box_flowers', u, z + s + 0.02, w=w, seed=rnd.randrange(6), out=0.02)
            elif fam != 'civic' and rnd.random() < 0.10:
                self.ac(u, z + 0.12)

    def balcony_set(self, u: float, z: float, w: float, d: float) -> None:
        """a chair or two and a towel on a deep terrace"""
        rnd = self.rnd
        if rnd.random() < 0.7:
            self.put('terrace_set', u + rnd.uniform(-0.3, 0.3), z + 0.03, out=round(d * 0.5, 2), c=rnd.randrange(6))
        else:
            self.balcony_life(u, z, w * 0.5, d)

    def edge(self, g: dict[str, float], st: dict) -> None:
        """a whole edge of a roof (run() sees only the pieces that are not covered by a neighbour)"""
        self.g, self.st, self.bid = g, st, g['bid']
        self.rnd = random.Random(st['seed'] * 17 + g['seg'])
        families.edge(self, g, st)

    def ac(self, u: float, z: float) -> None:
        self.put('aircon', u, z, seed=self.rnd.randrange(2))

    def balcony_life(self, u: float, z: float, w: float, d: float) -> None:
        rnd = self.rnd
        if rnd.random() < 0.45:
            self.put(
                'pot_plant',
                u + rnd.choice([-1, 1]) * (w / 2 + 0.20),
                z + 0.022,
                out=round(d * 0.47, 3),
                yaw=rnd.uniform(0, 6.28),
                v=rnd.randrange(8),
            )

    # ------------------------------------------------------------ age
    def age(self, g: dict, st: dict) -> None:
        """stains on the bare wall between the openings: runs below the roof line and the balconies, damp at the foot, plaster that fell off"""
        if st['wall_mat'] not in PLASTER | BRICK:
            return
        rnd = random.Random(st['seed'] * 13 + g['seg'])
        L, z0, z1 = g['L'], g['z0'], g['z1']
        wear = max(0.15, min(1.0, (2025 - (st.get('year') or 1960)) / 90)) * {'modern': 0.5, 'civic': 0.6}.get(
            st['family'], 1
        )
        dip = min(0, *g['gz']) if z0 <= 0.01 and self.sloped() else 0  # the wall goes on down to a falling street

        def free(a, b, lo, hi):
            return (
                a > 0.1
                and b < L - 0.1
                and lo >= z0 + dip
                and hi <= z1
                and not any(a < q and b > p and lo < t and hi > s for p, q, s, t in self.holes)
            )

        top = z1 - (0.24 if g['win'] else 0.06)
        for i in range(int(L / 1.6)):  # below the cornice or the coping
            if rnd.random() < 0.75 * wear:
                w, h = rnd.uniform(1.0, 2.2), rnd.uniform(0.7, 2.6)
                u = rnd.uniform(w / 2, max(w / 2, L - w / 2))
                while h > 0.5 and not free(u - w / 2, u + w / 2, top - h, top):
                    h *= 0.7
                if h > 0.5:
                    self.put('weather', u, top - h, out=0.004 + 0.0015 * (i % 3), s=(w, 1, h), i=rnd.randrange(3))
        for d in [
            d for d in self.decor[self.first :] if d['k'].startswith(('balcony|', 'aircon|'))
        ]:  # water off the ends of the slabs
            w = json.loads(d['k'].partition('|')[2]).get('w', 0.7)
            q = d['p']
            u0 = (q[0] - g['sx']) * g['dx'] + (q[1] - g['sy']) * g['dy']
            for sg in (-1, 1):
                b, h, u = rnd.uniform(0.35, 0.7), rnd.uniform(0.8, 1.9), u0 + sg * (w / 2 - 0.1)
                if rnd.random() < 0.7 * wear and free(u - b / 2, u + b / 2, q[2] - 0.15 - h, q[2] - 0.15):
                    self.put('weather', u, q[2] - 0.15 - h, out=0.007, s=(b, 1, h), i=rnd.randrange(3))
        if z0 <= 0.01 and st['wall_mat'] in PLASTER:
            foot = 1.0 if g['win'] and g['street'] else 0.02  # (above the dado)
            for i in range(int(L / 3)):
                w, h, u = rnd.uniform(1.2, 2.6), rnd.uniform(0.6, 1.3), rnd.uniform(0, L)
                f = foot + (max(self.street_z(u - w / 2), self.street_z(u + w / 2)) + 0.05 if self.sloped() else 0)
                if rnd.random() < 0.45 * wear and free(u - w / 2, u + w / 2, f, f + h):
                    self.put('weather', u, f, out=0.006 + 0.0015 * (i % 3), s=(w, 1, h), i=rnd.choice((3, 4)))
        if st['wall_mat'] in PLASTER and wear > 0.5:
            for i in range(int(L * (z1 - z0) / 45)):
                q, u, z = (
                    rnd.uniform(0.5, 1.3),
                    rnd.uniform(0, L),
                    z0 + 1.0 + rnd.random() ** 1.6 * max(0.1, z1 - z0 - 3),
                )
                if rnd.random() < 0.5 * wear and free(u - q / 2, u + q / 2, z, z + q * 0.8):
                    self.put('weather', u, z, out=0.010, s=(q, 1, q * 0.8), i=rnd.choice((5, 6, 7)))

    # ------------------------------------------------------------ graffiti, posters, notices
    SPARED: ClassVar = {
        'church': 0,
        'iglesia': 0,
        'tower': 0,
        'palace': 0,
        'townhall': 0,
        'house': 0,
        'cottage': 0,
        'civic': 0.25,
        'timber': 0.5,
        'barn': 0.2,
        'loft': 1.3,
        'factory': 1.4,
    }

    def marks(self, g: dict, st: Any) -> None:
        """on the bare wall at arm's height, away from windows, pipes and lamps, and on closed roller shutters. st['graffiti'], st['bills']: how much"""
        k = self.SPARED.get(st['family'], 1)
        spray, bills = st.get('graffiti', 0) * k, st.get('bills', 0) * k
        if g['z0'] > 0.01 or not g['street'] or not spray + bills:
            return
        rnd = random.Random(st['seed'] * 19 + g['seg'])
        L = g['L']
        pieces = []
        for d in self.decor[self.first :]:  # what hangs or stands on this wall: middle, half width, from, to
            kit, _, js = d['k'].partition('|')
            if kit not in ('weather', 'grime', 'pane', 'shop_room', 'sill', 'eave', 'gutter'):
                kw = json.loads(js)
                u = (d['p'][0] - g['sx']) * g['dx'] + (d['p'][1] - g['sy']) * g['dy']  # (.55: the bells beside a door)
                z = d['p'][2] + (kw.get('z') or 0)
                h = kw.get('h', 0.9)
                pieces.append(
                    (
                        u,
                        (kw.get('w') or 0.4) / 2 + (0.55 if kit.endswith('door') else 0.10),
                        z - 0.5,
                        z + (h if isinstance(h, (int, float)) else 0.9) + 0.1,
                    )
                )
        mould = [
            (
                (t['c'][0] - g['sx']) * g['dx'] + (t['c'][1] - g['sy']) * g['dy'],
                t['s'][0] / 2,
                t['c'][2] - t['s'][2] / 2,
                t['c'][2] + t['s'][2] / 2,
                (t['c'][1] - g['sy']) * g['dx'] - (t['c'][0] - g['sx']) * g['dy'] + t['s'][1] / 2,
            )
            for t in self.trims[self.first_trim :]
        ]

        def spot(w, h, lo, hi, tries=30):
            """(u, z, how far out): a place for something w x h with its foot between lo and hi"""
            for _ in range(tries):
                if w + 0.3 > L:
                    return None
                u, z = rnd.uniform(w / 2 + 0.12, L - w / 2 - 0.12), rnd.uniform(lo, hi)
                d = self.shift(u, z)
                a, b, p, q = u - w / 2 - 0.04, u + w / 2 + 0.04, z + d, z + d + h
                if (
                    q > g['z1'] - 0.3
                    or any(a < f and b > e and p < t and q > s for e, f, s, t in self.holes)
                    or any(a < c + r and b > c - r and p < t and q > s for c, r, s, t in pieces)
                ):
                    continue
                out, on = 0.0, True
                for c, r, s, t, o in mould:
                    if a < c + r and b > c - r and p < t and q > s and o > 0.002:
                        on = on and a >= c - r and b <= c + r and p >= s and q <= t
                        out = max(out, o)
                if on:
                    pieces.append((u, w / 2 + 0.05, p, q))
                    return u, z, out
            return None

        def paint(names, lo, hi, s=1.0):
            n = rnd.choice(names)
            w, h = atlas.size(n)
            q = spot(w * s, h * s, lo, hi)
            if q:
                self.put('graffito', q[0], q[1], out=q[2] + 0.014, n=n, s=(s, 1, s))

        for u, w, h, out in self.rolled:  # shutters are the first to be painted
            if rnd.random() < min(0.95, 0.75 * spray):
                n = rnd.choice(atlas.THROWS + atlas.TAGS + atlas.PIECES[:1] * (w > 2.4))
                a, b = atlas.size(n)
                s = round(min((w - 0.2) / a, (h - 0.9) / b, 1.35), 2)
                self.put('graffito', u, 0.35, out=out, n=n, s=(s, 1, s))
        if not g['win'] and L > 4.2 and rnd.random() < 0.6 * spray:
            paint(atlas.PIECES, 0.15, 0.35)
        for _ in range(int(L * 0.035 * spray + rnd.random())):
            paint(atlas.THROWS, 0.35, 0.9, rnd.choice((0.8, 1.0)))
        for _ in range(int(L * 0.12 * spray + rnd.random())):
            paint(
                rnd.choice((atlas.TAGS, atlas.TAGS, atlas.STENCILS, atlas.SCRAWLS)),
                0.9,
                1.6,
                rnd.choice((0.6, 0.8, 1.0)),
            )
        for _ in range(1 + int(L / 12)):  # posters in rows, pasted by the same firm
            if rnd.random() > 0.65 * bills:
                continue
            for cols, rows in ((rnd.randint(2, 5), rnd.choice((1, 1, 2))), (2, 1), (1, 1)):
                w, h = atlas.size('poster_0')
                q = spot(cols * w + 0.1, rows * h + 0.08, 0.85, 1.35)
                if q:
                    self.put('bills', q[0], q[1], out=q[2] + 0.012, seed=rnd.randrange(12), cols=cols, rows=rows)
                    break
        if bills and g['floors'] > 1 and rnd.random() < 0.045:
            q = spot(0.72, 0.72, st['ground_h'] * 0.75, st['ground_h'] + 1.6)
            if q:
                self.put(
                    'notice',
                    q[0],
                    q[1],
                    out=q[2] + 0.012,
                    n=rnd.choice(atlas.NOTICES.get(st.get('lang'), atlas.NOTICES['en'])),
                )

    # ------------------------------------------------------------ one run of facade
    def run(self, g: dict, st: dict, street_name: str) -> None:
        """g: segment with sx, sy, dx, dy, yaw, L, z0, z1, floors, ff, win, street, bid, roof, gz"""
        self.holes, self.piers, self.first, self.feet = [], [], len(self.decor), []
        self.first_trim, self.rolled = len(self.trims), []
        self.dress(g, st, street_name)
        self.lower_windows()
        if st.get('centre'):
            families.landmarks.centrepiece(self, g, st)
        self.age(g, st)
        self.marks(g, st)

    def dress(self, g: dict, st: dict, street_name: str) -> None:
        """everything on one wall g of a building with the style st"""
        self.g, self.st, self.bid = g, st, g['bid']
        self.rnd = rnd = random.Random(st['seed'] * 31 + g['seg'])
        fam, L, z0, z1, H = st['family'], g['L'], g['z0'], g['z1'], st['upper_h']
        gh = st['ground_h']
        street, low = g['street'], z0 <= 0.01
        flat = not g['roof']
        self.shut = rnd.random() < 0.6
        wall = f'wall:{st["wall_mat"]}'
        self.street_name = street_name
        if fam in families.RUN:
            families.RUN[fam](self, g, st)
            return
        if g['win'] and street:
            self.trim(g, st, wall)
        elif g['win']:
            self.strip('cornice', -0.04, L + 0.04, -0.1, 0.06, z1 - 0.22, z1 - (0.02 if flat else 0.24 - 0.02))
        if flat:
            self.parapet(g, st, wall)
        elif g['win']:
            n = max(1, round(L / 1.0))
            q = L / n
            kind = 'rafter' if fam in ('regional', 'andaluz') else 'mould'
            if g.get('eave'):
                for i in range(n):
                    self.put(
                        'eave',
                        q * (i + 0.5),
                        z1,
                        s=(q, 1, 1),
                        L=1.0,
                        st=kind,
                        tile='roof_tile2' if fam == 'andaluz' else 'roof_tile',
                    )
        if not g['win'] or L < 1.5:
            return
        m0, m1 = (g['in_s'], g['in_e'])  # inner corners: keep clear of the other wall
        deep = 1.35 if street else 0.35
        m0, m1 = m0 * deep, m1 * deep
        if L - m0 - m1 < 1.5:
            return
        nb = max(1, int((L - m0 - m1 - 0.5) / st['bay_w']))
        bw = (L - m0 - m1) / nb
        self.m0 = m0
        upper = range(max(1, g['ff']), g['floors'])
        if not street:
            for f in range(g['ff'] + g['on_roof'], g['floors']):  # the first row would sit behind the tiles
                z = 0 if f == 0 else gh + (f - 1) * H
                for b in range(nb):
                    u = m0 + (b + 0.5) * bw
                    w = min(1.1, round(bw - 0.5, 1))
                    if w < 0.5 or rnd.random() < 0.08:
                        continue
                    self.window(
                        u,
                        z,
                        w,
                        1.3,
                        1.0,
                        fr=0 if fam != 'regional' else 1,
                        blind=True,
                        leaves=2 if w > 0.8 else 1,
                        handle=False,
                    )
                    r = rnd.random()
                    if f > 0 and r < 0.13:
                        self.put('laundry', u, z + 0.8, w=1.6, seed=rnd.randrange(6))
                    elif r < 0.30 and f > 0:
                        self.ac(u, z + 0.15)
                    elif r < 0.38 and f > 0:
                        self.put('dish', u + bw * 0.42, z + 1.5)
                    elif r < 0.46:
                        self.put('vent', u + bw * 0.4, z + 0.4)
            return
        kinds = self.columns(nb, bw, fam, g['floors'])
        flowers = {'andaluz': 0.75, 'regional': 0.5, 'eclectic': 0.3, 'block': 0.3, 'modern': 0, 'civic': 0.0}[fam]
        for f in upper:
            z = gh + (f - 1) * H
            for b in range(nb):

                def cell(f):  # no bay under the eaves, no balcony on top of a bay
                    k = kinds[b](f)
                    if k == 'M' and f == g['floors'] - 1:
                        k = 'B'
                    return 'W' if k == 'B' and f > 1 and kinds[b](f - 1) == 'M' else k

                k, ab = cell(f), cell(f + 1) if f + 1 < g['floors'] else 'W'
                if bw < 1.6:
                    if bw > 1.1:
                        self.window(m0 + (b + 0.5) * bw, z, 0.7, 1.4, 0.95, fr=st['fr'], sur='flat', leaves=1, bars=2)
                    continue
                self.upper_cell(m0 + (b + 0.5) * bw, z, bw, k, f, f == g['floors'] - 1, ab, flowers)
        if low:
            self.ground(g, st, nb, bw, kinds)
        self.wall_stuff(g, st, nb, bw, kinds, street_name)

    def columns(self, nb, bw, fam, floors):
        """what stands above each other: which of the nb bays has windows, balconies or a bay window"""
        rnd = self.rnd
        c = (nb - 1) / 2
        out = []
        base = rnd.randrange(2)
        for b in range(nb):
            i = min(b, nb - 1 - b)  # symmetric facades
            if fam == 'eclectic':
                centre = abs(b - c) < 0.6
                if centre and nb >= 3:
                    out.append(lambda f: 'M' if f in (1, 2) else 'B')
                elif i % 2 == base:
                    out.append(lambda f, t=floors: 'B' if f < t - 1 else 'W')
                else:
                    out.append(lambda f: 'B' if f == 1 else 'W')
            elif fam == 'andaluz':
                k = 'M' if i % 3 == base and nb > 1 else 'B' if i % 3 == (base + 1) % 3 else 'W'
                out.append(lambda f, k=k: k if not (k == 'M' and f > 2) else 'B')
            elif fam == 'regional':
                out.append(lambda f, i=i: 'B' if (i + f) % 2 == base else 'W')
            elif fam == 'civic':
                centre = abs(b - c) < 0.6
                out.append(lambda f, q=centre: 'B' if q and f == 1 else 'W')
            else:
                k = 'B' if i % 2 == base else 'W'
                out.append(lambda f, k=k: k)
        return out

    # ------------------------------------------------------------ ground floor
    def ground(self, g: dict, st: dict, nb: int, bw: float, kinds: list[Callable]) -> None:
        """the ground floor: door, shops, garages, windows"""
        rnd, fam, L = self.rnd, st['family'], g['L']
        gh = st['ground_h']
        door = rnd.randrange(nb) if nb < 4 else nb // 2
        doorless = L < 4 or rnd.random() < 0.15
        gar = None
        if fam in ('block', 'modern') and nb >= 3 and bw >= 3.0 and rnd.random() < 0.5:
            gar = 0 if door != 0 else nb - 1
        solid = []  # intervals without wall at the foot (no dado stains)
        for b in range(nb):
            u = self.m0 + (b + 0.5) * bw
            if b == door and not doorless and bw > 2.2:
                w = 1.5
                h = min(3.0 if st['arched'] or fam in ('eclectic', 'civic') else 2.6, gh - 0.62)
                style, arch = {
                    'eclectic': ('panel', 'round' if gh > 3.6 else 'flat'),
                    'andaluz': ('panel', 'flat'),
                    'regional': ('panel', 'round'),
                    'civic': ('panel', 'round'),
                    'block': (rnd.choice(['modern', 'iron']), 'flat'),
                    'modern': ('modern', 'flat'),
                }[fam]
                if fam == 'eclectic' and rnd.random() < 0.5:
                    style = 'iron'
                self.cut(u, 0, w=w, h=h, z=0.0, arch=arch, rec=0.28)
                self.put('door', u, 0, w=w, h=h, st=style, arch=arch, num=st['number'])
                self.put(
                    'surround',
                    u,
                    0,
                    w=w,
                    h=h,
                    z=0.0,
                    arch=arch,
                    st='quoin' if fam in ('civic', 'eclectic', 'regional') else 'flat',
                    mat='stone' if fam != 'modern' else 'cornice',
                )
                solid.append((u - 1.05, u + 1.05))
                if fam != 'modern' and bw > 2.6:
                    self.put('lantern', u + 1.08, 2.45, st=1 if fam in ('eclectic', 'civic') else 0)
                if fam == 'civic':
                    for i, k in enumerate(st['flags']):
                        self.put(
                            'flag', u + (i - (len(st['flags']) - 1) / 2) * 0.75, gh + 0.70, out=0.626, kind=FLAGS[k]
                        )
            elif b == gar:
                self.cut(u, 0, w=2.7, h=2.5, z=0.0, arch='flat', rec=0.18)
                self.put('garage', u, 0, w=2.7, h=2.5, st=rnd.randrange(3))
                solid.append((u - 1.4, u + 1.4))
            elif st['shops'] and bw > 2.2:
                self.shop(u, bw - (0.9 if st['corner'] == 'quoins' and b in (0, nb - 1) else 0), gh, fam)
                solid.append((u - bw / 2 + 0.1, u + bw / 2 - 0.1))
            elif bw >= 1.7:
                if fam in ('andaluz', 'regional', 'eclectic', 'civic'):
                    arch = 'round' if st['arched'] or fam == 'civic' else 'flat'
                    h = 1.85 if arch == 'round' else 1.6
                    self.window(
                        u,
                        0,
                        1.15,
                        h,
                        1.0,
                        arch=arch,
                        fr=st['fr'],
                        sur=st['sur'] if st['sur'] != 'brick' else 'flat',
                        leaves=2,
                        bars=2,
                    )
                    if arch == 'round':
                        self.put('reja', u, 0, w=1.15, h=h, z=1.0, st='flat')
                    else:
                        self.put('reja', u, 0, w=1.15, h=h, z=1.0, st='bulge' if fam == 'andaluz' else 'scroll')
                else:
                    self.window(
                        u, 0, min(1.6, round(bw - 0.7, 1)), 1.4, 1.1, fr=st['fr'], blind=True, leaves=2, handle=False
                    )
                    self.put('reja', u, 0, w=min(1.6, round(bw - 0.7, 1)), h=1.4, z=1.1, st='flat')
        # splash-back dirt where the wall meets the ground
        out = 0.062 if fam != 'civic' else 0.064
        edge = 0.0
        for a, b in sorted(solid) + [(L, L)]:
            q = a - edge
            if q > 0.5:
                n = max(1, round(q / 2.5))
                for i in range(n):
                    self.put('grime', edge + q * (i + 0.5) / n, 0.02, out=out, s=(q / n / 2.5, 1, 1), L=2.5)
            edge = max(edge, b)

    def shop(self, u: float, bw: float, gh: float, fam: str) -> None:
        """a shop in the bay around u (shops.py)"""
        self.town.place(u, bw, gh, fam)

    # ------------------------------------------------------------ mouldings
    def trim(self, g: dict, st: dict, wall: str) -> None:
        """plinth, bands and cornice"""
        fam, L, z0, z1, H, gh = st['family'], g['L'], g['z0'], g['z1'], st['upper_h'], st['ground_h']
        flat = not g['roof']
        low = z0 <= 0.01
        S = self.strip
        if low:
            m = f'dado:{st["dado"]}'
            top = {'eclectic': 0.95, 'andaluz': 1.0, 'regional': 1.0, 'block': 0.9, 'modern': gh - 0.12, 'civic': 0.75}[
                fam
            ]
            if st['shops'] and fam != 'modern':
                top = 0.55
            S(m, -0.05, L + 0.05, -0.12, 0.05, -1.2, top)
            if fam in ('andaluz', 'regional'):
                S('dado:1', -0.06, L + 0.06, -0.1, 0.062, top, top + 0.06)
            elif fam != 'modern' and not (st['rustic'] and self.sloped()):
                S('stone', -0.07, L + 0.07, -0.1, 0.075, top, top + 0.07)
            if st['rustic']:  # horizontal channelled courses
                z, q = top + 0.07, 0.40
                n = max(1, round((gh - 0.24 - z) / q))
                q = (gh - 0.24 - z) / n
                for i in range(-math.ceil(max(0, -min(g.get('gz') or [0])) / q), n):
                    # level all along, as they are built: a sloping street cuts them off, they do not follow it
                    self._strip('stone', -0.055, L + 0.055, -0.1, 0.055, z + i * q + 0.025, z + (i + 1) * q)
            if g['floors'] > 1:
                S('stone' if fam != 'modern' else 'cornice', -0.07, L + 0.07, -0.1, 0.07, gh - 0.20, gh - 0.07)
                S('stone' if fam != 'modern' else 'cornice', -0.11, L + 0.11, -0.1, 0.11, gh - 0.07, gh + 0.0)
        if fam in ('eclectic', 'regional', 'civic', 'block'):
            for f in range(max(2, g['ff'] + 1), g['floors']):
                z = gh + (f - 1) * H
                if fam == 'regional':
                    S(
                        'wall:10' if st['wall_mat'] != 10 else 'cornice',
                        -0.03,
                        L + 0.03,
                        -0.1,
                        0.035,
                        z - 0.16,
                        z - 0.02,
                    )
                elif fam != 'block' or st['wall_mat'] in (4, 5):
                    S('cornice', -0.05, L + 0.05, -0.1, 0.05, z - 0.15, z - 0.02)
        if self.frieze():  # the moulding that carries the band with the name
            S('cornice', -0.09, L + 0.09, -0.1, 0.09, z1 - FRIEZE, z1 - FRIEZE + 0.08)
        if flat:
            thin = st['cornice'] == 'thin'
            if thin:
                S('cornice', -0.10, L + 0.10, -0.1, 0.10, z1 - 0.16, z1)
            else:
                S('cornice', -0.06, L + 0.06, -0.1, 0.06, z1 - 0.50, z1 - 0.42)
                S('cornice', -0.14, L + 0.14, -0.1, 0.14, z1 - 0.24, z1 - 0.15)
                S('cornice', -0.30, L + 0.30, -0.1, 0.30, z1 - 0.15, z1 - 0.06)
                S('cornice', -0.35, L + 0.35, -0.1, 0.35, z1 - 0.06, z1)
                if st['cornice'] == 'dentils':
                    n = max(1, round(L))
                    q = L / n
                    for i in range(n):
                        self.put('dentils', q * (i + 0.5), z1 - 0.24, L=round(q, 2), n=5)
                elif st['cornice'] == 'modillions':
                    n = max(1, round(L / 0.62))
                    q = L / n
                    for i in range(n):
                        self.put('modillion', q * (i + 0.5), z1 - 0.15)
        else:
            S('cornice', -0.07, L + 0.07, -0.1, 0.07, z1 - 0.52, z1 - 0.36)
        if st['corner'] == 'quoins' and L > 3:
            zq = gh if st['rustic'] else max(z0, 1.05)
            n = int((z1 - 0.5 - max(zq, z0)) / 0.38)
            if n > 1:
                self.put('quoins', 0, max(zq, z0), n=n, side=1)
                self.put('quoins', L, max(zq, z0), n=n, side=-1)

    def parapet(self, g: dict, st: dict, wall: str) -> None:
        """balustrade or wall with urns on top"""
        L, z1, fam = g['L'], g['z1'], st['family']
        if g['street'] and g['win'] and fam in ('eclectic', 'civic') and L > 2.5:
            n = max(1, round(L / 2.2))
            q = L / n
            for i in range(n):
                self.put('balustrade', q * (i + 0.5), z1, L=round(q, 2))
                if i % 2 == 0 and i > 0 and fam == 'eclectic':
                    self.put('urn', q * i, z1 + 1.083)
            self.put('urn', 0.0, z1 + 1.083)
            self.strip('cornice', L - 0.17, L + 0.03, -0.31, 0.03, z1 - 0.05, z1 + 1.08, 2)
        else:
            self.strip(wall, 0, L, -0.25, 0, z1 - 0.05, z1 + 1.0, 2)
            self.strip('cornice' if fam != 'andaluz' else 'stone', -0.04, L + 0.04, -0.29, 0.05, z1 + 1.0, z1 + 1.08, 2)

    # ------------------------------------------------------------ loose things between the bays
    def wall_stuff(self, g: dict, st: dict, nb: int, bw: float, kinds: list[Callable], street_name: str) -> None:
        """what hangs on the piers between the bays: pilasters, flower pots, lamps, street names"""
        rnd, fam, L, gh, H = self.rnd, st['family'], g['L'], st['ground_h'], st['upper_h']
        low = g['z0'] <= 0.01
        for b in range(1, nb):  # on the piers between two bays
            u = self.m0 + b * bw
            if st['corner'] == 'pilasters' and g['floors'] > 2 and (nb < 5 or b % 2 == 0) and bw > 2.6:
                top = g['z1'] - (FRIEZE if self.frieze() else 0.5)
                self.put('pilaster', u, max(gh, g['z0']), h=round(top - max(gh, g['z0']), 2))
                self.piers.append((u - 0.3, u + 0.3, max(gh, g['z0']), top))
                continue
            for f in range(max(1, g['ff']), g['floors']):
                z = gh + (f - 1) * H
                r = rnd.random()
                if fam == 'andaluz' and r < 0.5 and bw > 2.7 and not self.shut:
                    self.put('wallpot', u, z + 1.35, seed=rnd.randrange(6))
                    if rnd.random() < 0.5:
                        self.put('wallpot', u, z + 1.95, seed=rnd.randrange(6))
                elif fam == 'block' and r < 0.14:
                    self.put('dish', u, z + 1.2)
                elif fam == 'eclectic' and r < 0.3 and f == 1 and st['corner'] == 'none' and bw > 2.8:
                    self.put('medallion', u, z + 1.8)
            if low and fam == 'andaluz' and rnd.random() < 0.6 and not st['shops']:
                for q in (1.35, 1.9):
                    self.put('wallpot', u, q, seed=rnd.randrange(6))
            elif low and fam in ('block', 'regional') and not st['shops'] and rnd.random() < 0.3:
                self.put('meterbox', u, 0.55, out=0.012)
        if low and L > 4 and fam not in ('modern',):  # rainwater pipe near one end of the run
            self.put(
                'downpipe',
                0.20 if g['seg'] % 2 else L - 0.20,
                0.02,
                h=round(g['z1'] - (0.56 if not g['roof'] else 0.5), 2),
                bands=2,
            )
        if low and L > 4:
            self.put(
                'plate',
                0.75,
                3.0 if gh > 3.6 else 2.75,
                out=0.056 if st['rustic'] or fam == 'modern' else 0,
                text=street_name,
            )
            if L > 7 and not st['shops'] and fam != 'modern':
                self.put('lantern', self.m0 + bw * (1 if nb > 1 else 0.1), 3.0, st=0)
        if (
            fam == 'civic'
            and g['floors'] > 1
            and L > 8
            and not self.frieze()
            and self.clear(L / 2 - 0.3, L / 2 + 0.3, g['z1'] - 1.35, g['z1'] - 0.85)
        ):
            self.put('model', L / 2, g['z1'] - 1.12, n='lion_head', ratio=0.3, wall=True, far=False, s=(1.3, 1.3, 1.3))

    def tops(self, st, bid, centre, high):
        """domes, spires and lanterns that landmarks.py planned. high: function (x, y) -> height of the walls there"""
        self.g, self.st, self.bid = {'sx': 0, 'sy': 0, 'dx': 1, 'dy': 0, 'yaw': 0}, st, bid
        for t in st.get('tops', []):
            self.put(t['k'], t['p'][0] - centre[0], t['z'], out=t['p'][1] - centre[1], yaw=t['yaw'], **t['kw'])
        for x, y, w in st.get('spires', []):
            self.put(
                'chapitel',
                x - centre[0],
                high(x - centre[0], y - centre[1]),
                out=y - centre[1],
                yaw=st['front'],
                w=w,
                h=round(w * 1.5, 1),
                st=0,
            )

    # ------------------------------------------------------------ tiled roofs
    def on_tiles(self, r, st, i):
        """chimneys, dormers, roof windows and aerials on a roof planned by scripts/roofs.py"""
        from shapely.geometry import Polygon, Point, LineString

        rnd = self.rnd = random.Random(st['seed'] * 13 + i)
        self.st, self.bid, self.feet = st, r['bid'], []
        slopes = [(Polygon([v[:2] for v in f['poly']]), f['poly']) for f in r['faces'] if f['kind'] == 'slope']
        E, taken = r['base'], []
        t = math.tan(math.radians(r['pitch']))
        home = {'sx': 0, 'sy': 0, 'dx': 1, 'dy': 0, 'yaw': 0, 'L': 1}
        own = st['family'] in ('eclectic', 'block', 'civic', 'andaluz', 'regional', 'townhall', 'palace')
        dormers = (
            own
            and rnd.random()
            < {'eclectic': 0.6, 'civic': 0.5, 'townhall': 0.6, 'palace': 0.6, 'block': 0.25}.get(st['family'], 0.12)
            and t < 0.8
        )
        for ax, ay, bx, by in r['eaves']:  # along the eaves; seen from outside the wall runs b -> a
            L = math.dist((ax, ay), (bx, by))
            if L < 4 or not own:
                continue
            self.g = {
                'sx': bx,
                'sy': by,
                'dx': (ax - bx) / L,
                'dy': (ay - by) / L,
                'yaw': math.atan2(ay - by, ax - bx),
                'L': L,
            }
            n = int((L - 1.2) / 3.4)
            for k in range(n):
                u = L * (k + 0.5) / n
                for kind, w, d0, d1 in ((('dormer', 1.7, 0.5, 1.0 + 1.75 / t),) if dormers else ()) + (
                    ('velux', 1.2, 1.3, 3.0),
                ):
                    if kind == 'velux' and rnd.random() > (0.35 if dormers else 0.3):
                        continue
                    c = [self.at(u + x, -d)[:2] for x, d in ((-w / 2, d0), (w / 2, d0), (w / 2, d1), (-w / 2, d1))]
                    q = Polygon(c)
                    if any(
                        P.buffer(-0.12).contains(q) and abs(self.height(f, c[0]) - self.height(f, c[1])) < 0.05
                        for P, f in slopes
                    ) and not any(q.intersects(o) for o in taken):
                        z = E + 0.06 + 1.0 * t
                        if kind == 'dormer':
                            self.put(
                                'dormer',
                                u,
                                z,
                                out=-1.0,
                                p=round(t, 3),
                                fr=min(st['fr'], 4),
                                slate=1 if st.get('roof_mat') in (2, 3) else 0,
                            )
                        else:
                            self.put('velux', u, E + 0.06 + 2.1 * t, out=-2.1, p=round(t, 3))
                        taken.append(q.buffer(0.25))
                        break
        self.g = home
        area = sum(P.area for P, _ in slopes)
        if st['family'] in ('church', 'iglesia', 'mercado', 'shed', 'barn', 'factory') or not slopes:
            return
        for kind, k, half in [
            ('roof_stack', min(6, 1 + int(area / 75)), 0.45),
            ('roof_aerial', min(3, int(area / 120) + (rnd.random() < 0.5)), 0.2),
        ]:
            for _ in range(k):
                for _ in range(25):
                    P, f = rnd.choice(slopes)
                    x0, y0, x1, y1 = P.bounds
                    x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
                    q = Point(x, y).buffer(half + 0.15)
                    if (
                        P.contains(q)
                        and self.height(f, (x, y)) > min(1.0, r['top'] * 0.45)
                        and not any(q.intersects(o) for o in taken)
                    ):
                        e = min(r['eaves'], key=lambda e: LineString([e[:2], e[2:]]).distance(Point(x, y)))
                        self.put(
                            kind,
                            x,
                            E + self.height(f, (x, y)),
                            out=y,
                            yaw=math.atan2(e[3] - e[1], e[2] - e[0]),
                            **({'w': rnd.randrange(3), 'n': rnd.choice([1, 2, 2, 3])} if kind == 'roof_stack' else {}),
                        )
                        taken.append(q)
                        break

    @staticmethod
    def height(f, p):
        """height of a sloping face (its first corners give the plane) at p"""
        best = None
        a = f[0]
        for b, c in zip(f[1:], f[2:]):
            d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            if best is None or abs(d) > abs(best[0]):
                best = (d, b, c)
        d, b, c = best
        if abs(d) < 1e-6:
            return a[2]
        s = ((p[0] - a[0]) * (c[1] - a[1]) - (p[1] - a[1]) * (c[0] - a[0])) / d
        t = ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) / d
        return a[2] + s * (b[2] - a[2]) + t * (c[2] - a[2])

    # ------------------------------------------------------------ flat roofs
    def roof(self, poly: list[tuple[float, float]], z: float, st: dict, bid: int) -> None:
        """what stands on a flat roof: stairs, tanks, aerials, laundry, air conditioning"""
        from shapely.geometry import Polygon, Point

        self.g = {'sx': 0, 'sy': 0, 'dx': 1, 'dy': 0, 'yaw': 0}
        self.bid, self.st = bid, st
        rnd = self.rnd = random.Random(st['seed'] + int(z * 100) + len(self.decor))
        P = Polygon(poly).buffer(0)
        inner = P.buffer(-1.0)
        if inner.is_empty or P.area < 14:
            return
        e = max(zip(poly, poly[1:] + poly[:1]), key=lambda s: math.dist(*s))
        yaw = math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0])
        done, own = [], {}
        new = st['family'] in families.RUN
        if st['family'] == 'factory' and P.area > 250 and families.sawtooth(self, poly, z, st, bid):
            return
        want = [('stair', 2.4)] if P.area > 70 else []
        want += rnd.sample(
            [
                ('solar', 2.3),
                ('pergola', 2.6),
                ('clothesline', 2.0),
                ('clothesline', 2.0),
                ('skylight', 1.1),
                ('antenna', 0.8),
                ('antenna', 0.8),
                ('plants', 0.9),
                ('plants', 0.9),
                ('vent', 0.5),
                ('vent', 0.5),
            ],
            min(11, 2 + int(P.area / 22)),
        )
        if new:
            q = families.ROOF.get(st['family'], [])
            own = {f'{k}{i}': (k, kw) for i, (k, r, kw) in enumerate(q)}
            want = [(f'{k}{i}', r) for i, (k, r, kw) in enumerate(q) if P.area > (60 if r > 1.5 else 25)]
            if st['family'] != 'tower':
                want = want[:2] + rnd.sample(want[2:], min(len(want[2:]), 1 + int(P.area / 40)))
        x0, y0, x1, y1 = inner.bounds
        for k, r in want:
            for _ in range(40):
                x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
                if P.buffer(-r - 0.3).contains(Point(x, y)) and all(
                    math.hypot(x - a, y - b) > r + c + 0.3 for a, b, c in done
                ):
                    done.append((x, y, r))
                    break
            else:
                continue
            q = yaw + rnd.choice([0, math.pi / 2, math.pi, -math.pi / 2])
            k, kw = own.get(k, (k, None))
            if k == 'stair':
                self.g = {'sx': x, 'sy': y, 'dx': math.cos(q), 'dy': math.sin(q), 'yaw': q}
                self.strip(f'wall:{st["wall_mat"]}', -1.6, 1.6, -1.3, 1.3, z, z + 2.5, 2)
                self.strip('stone', -1.72, 1.72, -1.42, 1.42, z + 2.5, z + 2.62, 2)
                self.strip(f'frame:{st["fr"]}', -0.42, 0.42, 1.25, 1.33, z, z + 2.05, 2)
                self.g = {'sx': 0, 'sy': 0, 'dx': 1, 'dy': 0, 'yaw': 0}
            elif k == 'plants':
                for _i in range(rnd.randint(2, 4)):
                    self.decor.append(
                        {
                            'k': 'pot_plant|' + json.dumps({'v': rnd.randrange(8)}),
                            'p': [round(x + rnd.uniform(-0.7, 0.7), 3), round(y + rnd.uniform(-0.7, 0.7), 3), z],
                            'yaw': rnd.uniform(0, 6),
                            'bid': bid,
                            's': [1.25, 1.25, 1.25],
                        }
                    )
            elif kw is not None:
                if k == 'solar':
                    q = math.pi
                self.decor.append(
                    {
                        'k': k + '|' + json.dumps(kw, sort_keys=True),
                        'p': [round(x, 3), round(y, 3), z],
                        'yaw': round(q, 4),
                        'bid': bid,
                        's': [1, 1, 1],
                    }
                )
            else:
                name, kw = {
                    'solar': ('solar', {'n': rnd.choice([2, 3])}),
                    'pergola': ('pergola', {'seed': rnd.randrange(3)}),
                    'clothesline': ('clothesline', {'seed': rnd.randrange(5)}),
                    'skylight': ('skylight', {}),
                    'antenna': ('antenna', {}),
                    'vent': ('vent_cowl', {}),
                }[k]
                if k == 'solar':
                    q = math.pi  # panels face south
                self.decor.append(
                    {
                        'k': name + '|' + json.dumps(kw),
                        'p': [round(x, 3), round(y, 3), z],
                        'yaw': round(q, 4),
                        'bid': bid,
                        's': [1, 1, 1],
                    }
                )
