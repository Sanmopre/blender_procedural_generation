"""People in the streets: the figures of assets/people (scripts/make_people.py) in changing clothes. Origin on the ground
between the feet (seated ones: below the hips), looking towards +Y."""

from __future__ import annotations

from typing import TYPE_CHECKING

from collections.abc import Callable
import json
from pathlib import Path
import numpy as np

if TYPE_CHECKING:
    from meshkit import Mesh


KITS: dict[str, Callable] = {}
DIR = Path(__file__).resolve().parent.parent / 'assets' / 'people'
_file: dict = {}

# what the figures wear: parts of a figure -> names in M['wear'], one row per variant c
TOPS = {
    'shirt': ['white', 'sky', 'pink', 'denim'],
    'tee': ['white', 'navy', 'red', 'mustard'],
    'jacket': ['navy', 'olive', 'black', 'sand'],
    'cardigan': ['grey', 'wine', 'teal', 'brown'],
    'hoodie': ['grey', 'navy', 'mustard', 'teal'],
    'suit': ['anthracite', 'navy', 'brown', 'grey'],
    'dress': ['red', 'teal', 'white', 'navy'],
}
LEGS = {
    'jeans': ['denim', 'navy', 'black', 'denim'],
    'slim': ['black', 'denim', 'white', 'grey'],
    'trousers': ['anthracite', 'sand', 'grey', 'navy'],
    'shorts': ['sand', 'denim', 'olive', 'navy'],
    'skirt': ['wine', 'black', 'denim', 'olive'],
}
HAIR = {
    0: ['brown', 'black', 'brown', 'black'],
    1: ['brown', 'black', 'blond', 'auburn'],
    5: ['black'],
    6: ['black'],
    7: ['brown', 'black', 'blond', 'brown'],
}


def figures() -> dict[str, np.ndarray]:
    if not _file:
        z = np.load(DIR / 'people.npz', allow_pickle=False)
        _file.update({k: z[k] for k in z.files})
    return _file


def _figure(mk: Mesh, M: dict, v: str = 'man_walk', c: int = 0) -> None:
    """a person in this pose, dressed in one of the sets of colours"""
    F = figures()
    I = json.loads(str(F[v + '_info']))
    W = I['wear'].split()
    R = M['wear']

    def pick(q):
        return q[c % len(q)]

    top = pick(next(TOPS[w] for w in W if w in TOPS))
    legs = next((pick(LEGS[w]) for w in W if w in LEGS), top)
    hair = 'grey_hair' if I['age'] > 0.8 else pick(HAIR.get(I['skin'], HAIR[0])) + '_hair'
    mats = [
        M['skin'][I['skin']],
        R[hair],
        R[top],
        R[legs],
        R['shoe_white' if 'sneakers' in W and c % 2 else pick(['leather', 'black', 'leather', 'anthracite'])],
        R['sole_white'] if 'sneakers' in W else R['black'],
        R[pick(['leather', 'black', 'olive', 'wine'])],
        R['black'],
        R[pick(['white', 'sky', 'white', 'grey'])],
    ]
    vs, f, m, uv = (F[f'{v}_{mk.lod}_{a}'] for a in ('v', 'f', 'm', 'uv'))
    b = len(mk.v)
    mk.v += [tuple(p) for p in vs.astype(float).tolist()]
    for t, k, q in zip((f.astype(int) + b).tolist(), m.tolist(), uv.astype(float).tolist()):
        mk.f.append(tuple(t))
        mk.m.append(mats[k])
        mk.s.append(True)
        mk.n.append(None)
        mk.uv.append([tuple(a) for a in q] if q[0][0] == q[0][0] else None)


KITS['person'] = _figure  # on their feet: may be moved a little (blender/collisions.py)
KITS['sitter'] = _figure  # on a chair or a bench
