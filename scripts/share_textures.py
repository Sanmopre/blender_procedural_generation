"""Move the pictures out of GLB files into one folder, so that models which use the same texture share one copy of it.

A GLB out of Blender carries every texture inside. Ten models of the same style carry ten copies, and an engine that loads
them side by side holds all ten in video memory. Here each picture becomes textures/<hash of its bytes>.<ext> next to the
model, named by what is in it: models that use the same picture point to the same file, which Godot, the web viewer and
3D Tiles clients load once. The pictures themselves are not touched (no quality is lost), nor is the geometry.

usage: python scripts/share_textures.py <model.glb ...> [--dir textures] [--prune] [--godot]
  --dir: the folder of the pictures, relative to each model
  --prune: delete the pictures there that no GLB next to it uses any more
  --godot: write Godot's import settings next to the pictures (compressed in video memory, with mipmaps)
"""

from __future__ import annotations

from typing import Any

import glob, hashlib, json, os, struct, sys

EXT = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp', 'image/ktx2': 'ktx2'}


def read_glb(path: str) -> tuple[dict, bytes]:
    with open(path, 'rb') as f:
        b = f.read()
    magic, version, _ = struct.unpack_from('<4sII', b)
    if magic != b'glTF' or version != 2:
        raise ValueError(f'{path} is not a glTF 2 binary file')
    n = struct.unpack_from('<I', b, 12)[0]
    g = json.loads(b[20 : 20 + n])
    at = 20 + n
    return g, b[at + 8 : at + 8 + struct.unpack_from('<I', b, at)[0]] if at < len(b) else b''


def write_glb(path: str, g: dict, blob: bytes) -> None:
    """writes the JSON and the binary part as a GLB"""
    js = json.dumps(g, separators=(',', ':'), ensure_ascii=False).encode()
    js += b' ' * (-len(js) % 4)
    blob += b'\0' * (-len(blob) % 4)
    tail = struct.pack('<I4s', len(blob), b'BIN\0') + blob if blob else b''
    with open(path + '.part', 'wb') as f:
        f.write(
            struct.pack('<4sII', b'glTF', 2, 20 + len(js) + len(tail))
            + struct.pack('<I4s', len(js), b'JSON')
            + js
            + tail
        )
    os.replace(path + '.part', path)


def place(view: Any) -> dict[str, int]:
    """where the bytes of a buffer view are in the file: the view itself, or its compressed form"""
    return view.get('extensions', {}).get('EXT_meshopt_compression', view)


def share(path: str, folder: str = 'textures') -> tuple[int, ...]:
    """-> (pictures moved out, their bytes, how many of them were there already)"""
    g, blob = read_glb(path)
    views, moved, size, known = g.get('bufferViews', []), set(), 0, 0
    os.makedirs(os.path.join(os.path.dirname(path) or '.', folder), exist_ok=True)
    for im in g.get('images', []):
        if 'bufferView' not in im:
            continue
        v = views[im['bufferView']]
        data = blob[v.get('byteOffset', 0) : v.get('byteOffset', 0) + v['byteLength']]
        uri = f'{folder}/{hashlib.blake2b(data, digest_size=12).hexdigest()}.{EXT[im["mimeType"]]}'
        file = os.path.join(os.path.dirname(path), uri)
        if os.path.exists(file) and os.path.getsize(file) == len(data):
            known += 1
        else:
            part = f'{file}.{os.getpid()}.part'  # (blocks of one place are built at the same time)
            with open(part, 'wb') as f:
                f.write(data)
            os.replace(part, file)
        moved.add(im.pop('bufferView'))
        size += len(data)
        im['uri'] = uri
    if not moved:
        return 0, 0, 0
    # what is left moves together
    new, number, out = [], {}, bytearray()
    for i, v in enumerate(views):
        if i in moved:
            continue
        number[i] = len(new)
        new.append(v)
        p = place(v)
        if p['buffer'] == 0:
            a = p.get('byteOffset', 0)
            out += b'\0' * (-len(out) % 8)
            p['byteOffset'] = len(out)
            out += blob[a : a + p['byteLength']]

    def renumber(x):
        if isinstance(x, dict):
            if 'bufferView' in x:
                x['bufferView'] = number[x['bufferView']]
            x = list(x.values())
        if isinstance(x, list):
            for y in x:
                renumber(y)

    renumber(g.get('accessors', []))
    renumber(g.get('meshes', []))
    g['bufferViews'] = new
    g['buffers'][0]['byteLength'] = len(out) + -len(out) % 4
    write_glb(path, g, bytes(out))
    return len(moved), size, known


def prune(directory, folder='textures'):
    """deletes the pictures that no GLB of the folder uses"""
    used = set()
    for f in glob.glob(os.path.join(directory, '*.glb')):
        used |= {
            os.path.basename(im['uri'])
            for im in read_glb(f)[0].get('images', [])
            if im.get('uri', '').startswith(folder + '/')
        }
    gone = [
        f
        for f in glob.glob(os.path.join(directory, folder, '*'))
        if os.path.isfile(f) and not f.endswith('.import') and os.path.basename(f) not in used
    ]
    for f in gone:
        os.remove(f)
        if os.path.exists(f + '.import'):
            os.remove(f + '.import')
    return len(gone)


GODOT = """[remap]

importer="texture"
type="CompressedTexture2D"

[deps]

source_file="{path}"

[params]

compress/mode=2
compress/high_quality=false
compress/normal_map={normal}
mipmaps/generate=true
detect_3d/compress_to=0
"""


def godot_settings(path):
    """Godot takes pictures for flat, uncompressed ones unless told otherwise"""
    g = read_glb(path)[0]
    base = os.path.dirname(os.path.abspath(path))
    project = base
    while not os.path.exists(os.path.join(project, 'project.godot')) and os.path.dirname(project) != project:
        project = os.path.dirname(project)

    def source(t):
        return g['textures'][t].get('extensions', {}).get('EXT_texture_webp', g['textures'][t])['source']

    normal = {source(m['normalTexture']['index']) for m in g.get('materials', []) if 'normalTexture' in m}
    for i, im in enumerate(g.get('images', [])):
        file = os.path.join(base, im.get('uri', ''))
        if 'uri' in im and not os.path.exists(file + '.import'):
            with open(file + '.import', 'w', encoding='utf-8') as f:
                f.write(
                    GODOT.format(
                        path='res://' + os.path.relpath(file, project).replace(os.sep, '/'),
                        normal=1 if i in normal else 2,
                    )
                )


def main():
    a = sys.argv[1:]
    folder = 'textures'
    if '--dir' in a:
        i = a.index('--dir')
        folder = a[i + 1]
        del a[i : i + 2]
    files = [x for x in a if not x.startswith('--')]
    for f in files:
        n, size, known = share(f, folder)
        print(
            f'{f}: {n} pictures ({size / 1e6:.1f} MB) in {folder}/, {known} of them already there; model {os.path.getsize(f) / 1e6:.1f} MB'
        )
        if '--godot' in a:
            godot_settings(f)
    if '--prune' in a:
        for d in sorted({os.path.dirname(f) or '.' for f in files}):
            print(d, 'pictures nobody uses, deleted:', prune(d, folder))


if __name__ == '__main__':
    main()
