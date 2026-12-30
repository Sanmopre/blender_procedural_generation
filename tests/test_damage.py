"""Damaged and collapsed buildings (scripts/damage.py), made from a house of eight triangles."""

import json, os

import numpy as np
import pytest

import damage, share_textures, surfaces

W, D, H = 14.0, 11.0, 12.0


@pytest.fixture(scope='module')
def ruins(tmp_path_factory):
    out = tmp_path_factory.mktemp('damage')
    pictures = out / 'textures'  # stand-ins for the downloaded ones, which are not there in the checks without Blender
    pictures.mkdir()
    for tex, *_ in damage.OWN.values():
        (pictures / f'{tex}_diff.jpg').write_bytes(tex.encode())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(damage, 'ROOT', str(out))
        yield broken(out)


def broken(out):
    """the folder with the house, whole and broken, in two files that should be the same"""
    w = damage.Writer(None, str(out / 'block.glb'))
    w.src = type('Block', (), {'g': {'materials': [{'name': 'Facade'}]}})()
    r = np.array([(0, 0), (W, 0), (W, D), (0, D)])
    soup = damage.Soup()
    wall = [[(*a, 0), (*b, 0), (*b, H), (*a, H)] for a, b in zip(r, np.roll(r, -1, 0))] + [[(*p, H) for p in r]]
    soup.quads(0, np.array(wall))
    w.building('w1', 'x', {0: (soup, []), 1: (soup, [])})
    w.g['nodes'][-1].update(name='B_w1', extras={'ref': 'w1'})
    w.save()
    plan = {
        'buildings': [{'bid': 0, 'ref': 'w1', 'year': 1900}],
        'parts': [{'bid': 0, 'poly': r.tolist(), 'height': H}, {'bid': 1, 'poly': (r + (0, D)).tolist(), 'height': H}],
    }
    site = {
        'terrain': {'x0': -40, 'y0': -40, 'step': 10, 'nx': 12, 'ny': 12, 'h': [[0.0] * 12] * 12},
        'bases': {'0': 0.0},
    }
    for n, d in ('plan', plan), ('site', site):
        (out / f'{n}.json').write_text(json.dumps(d))

    def run(name):
        return damage.run(*(str(out / f) for f in ('block.glb', 'plan.json', 'site.json', name)))

    assert run('a.glb') == run('b.glb') == 2
    return out


def shape(ruins, state, lod=0):
    m = damage.Model(str(ruins / 'a.glb'))
    i = next(n['mesh'] for n in m.g['nodes'] if n.get('name') == f'B_w1_{state}_LOD{lod}')
    return {m.names[mat]: p @ damage.UP.T for mat, p, _, _ in m.mesh(i)}


def area(t):
    return np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2


def test_the_same_building_breaks_in_the_same_way(ruins):
    assert (ruins / 'a.glb').read_bytes() == (ruins / 'b.glb').read_bytes()


def test_damaged(ruins):
    s = shape(ruins, 'damaged')
    whole = 2 * (W + D) * H + W * D
    assert 0.6 * whole < area(s['Facade']) < 0.97 * whole
    assert s['Facade'][..., 2].max() > H - 0.1  # most of it still stands
    assert {'Damage_Brick', 'Damage_Soot_Stain'} <= set(s)


def test_collapsed(ruins):
    s = shape(ruins, 'collapsed')
    assert area(s['Facade']) < 0.4 * (2 * (W + D) * H + W * D)
    assert max(p[..., 2].max() for p in s.values()) < H * 0.9
    assert max(p[..., 2].max() for n, p in s.items() if n.startswith('Damage_R')) > 1


@pytest.mark.parametrize('state', damage.STATES)
def test_stays_on_its_plot(ruins, state):
    """rubble lies on the pavement, not across the street, and the house next door (y > D) keeps clear"""
    p = np.concatenate([q.reshape(-1, 3) for q in shape(ruins, state).values()])
    assert p[:, 0].min() > -4 and p[:, 0].max() < W + 4 and p[:, 1].min() > -4
    assert not np.any((p[:, 1] > D + 0.6) & (p[:, 0] > 0.6) & (p[:, 0] < W - 0.6))
    assert np.isfinite(p).all() and p[:, 2].min() > -1.5


def test_farther_levels_are_lighter(ruins):
    n = [sum(len(p) for p in shape(ruins, 'collapsed', l).values()) for l in (0, 1)]
    assert n[1] < n[0] * 0.6


def test_every_material_has_a_rule(ruins):
    g, _ = share_textures.read_glb(str(ruins / 'a.glb'))
    assert not [
        m['name'] for m in g['materials'] if m['name'].startswith('Damage') and surfaces.known(m['name']) is None
    ]
    assert not [n for n in (*damage.OWN, damage.STEEL, damage.SOOT) if surfaces.known(n) is None]
    assert all(os.path.exists(ruins / i['uri']) for i in g['images'])
