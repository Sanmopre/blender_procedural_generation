"""Things written down in more than one place, and the parts of the interface that other repositories rely on."""

import json, os, re, struct, subprocess, sys

import district, hill, lod, share_textures, style_map

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding='utf-8') as f:
        return f.read()


def test_style_map_gives_the_shared_answers():
    v = json.loads(read('data', 'style_map_vectors.json'))
    m = style_map.StyleMap(v['zones'])
    assert [style_map.hash32(s, k) for s, k, _ in v['hashes']] == [h for *_, h in v['hashes']]
    assert [m.zone_of(r, x, y) for r, x, y, _ in v['picks']] == [z for *_, z in v['picks']]


def test_godot_has_the_same_distances():
    table = re.search(r'const RANGES := (\{.*?\n\})', read('godot', 'procedural_buildings_import.gd'), re.DOTALL)[1]
    godot = json.loads(re.sub(r',(\s*[}\]])', r'\1', table))
    assert godot == {k: [list(r) for r in v] for k, v in lod.RANGES.items()}


def test_every_style_is_in_the_documentation():
    names = {f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles'))}
    for n in names:
        assert json.loads(read('styles', f'{n}.json'))['name'] == n
        assert os.path.exists(os.path.join(ROOT, 'docs', 'styles', f'{n}.md')) and f'styles/{n}.md' in read(
            'mkdocs.yml'
        )
        assert {f'{n}_{s}.jpg' for s in ('aerial', 'street', 'corner')} <= set(
            os.listdir(os.path.join(ROOT, 'docs', 'photos'))
        )


def test_every_asset_has_its_credit():
    credit, manifest = read('CREDITS.md'), json.loads(read('assets', 'manifest.json'))
    for k, v in manifest.items():
        if isinstance(v, dict):
            assert not [n for n in v.get('items', {}) if n not in credit], k


def test_district_says_its_contract_and_refuses_another(tmp_path):
    def call(*a):
        return subprocess.run(
            [sys.executable, os.path.join(ROOT, 'scripts', 'district.py'), *map(str, a)],
            check=False,
            capture_output=True,
            text=True,
        )

    assert call('--contract').stdout.strip() == str(district.CONTRACT)
    path = tmp_path / 'request.json'
    path.write_text(json.dumps({**hill.request(), 'contract': 0}))
    r = call(path, tmp_path / 'out')
    assert r.returncode and 'contract' in r.stderr


def test_shared_textures_keep_pictures_and_geometry(tmp_path):
    g = {
        'asset': {'version': '2.0'},
        'buffers': [{'byteLength': 16}],
        'bufferViews': [
            {'buffer': 0, 'byteOffset': 0, 'byteLength': 5},
            {'buffer': 0, 'byteOffset': 8, 'byteLength': 8},
        ],
        'images': [{'mimeType': 'image/png', 'bufferView': 0}],
        'accessors': [{'bufferView': 1, 'componentType': 5126, 'count': 2, 'type': 'SCALAR'}],
    }
    for n in 'ab':
        share_textures.write_glb(
            str(tmp_path / f'{n}.glb'), json.loads(json.dumps(g)), b'photo\0\0\0' + struct.pack('<2f', 1.5, -2)
        )
        share_textures.share(str(tmp_path / f'{n}.glb'))
    pictures = os.listdir(tmp_path / 'textures')
    assert len(pictures) == 1 and (tmp_path / 'textures' / pictures[0]).read_bytes() == b'photo'
    h, blob = share_textures.read_glb(str(tmp_path / 'b.glb'))
    v = h['bufferViews'][h['accessors'][0]['bufferView']]
    assert h['images'][0]['uri'] == f'textures/{pictures[0]}' and struct.unpack_from(
        '<2f', blob, v.get('byteOffset', 0)
    ) == (1.5, -2)
