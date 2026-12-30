"""Fills this Godot project with the generated styles:  python godot/styles_demo/setup.py [style ...]
Copies out/<style>.glb (made by scripts/generate.py) with its import settings; the styles share one folder of textures. Then open project.godot in Godot 4.7, or import with
  godot --path godot/styles_demo --import          (not --headless: the import script needs a real renderer)
"""

import json, os, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import share_textures

SETTINGS = """[remap]

importer="scene"
importer_version=1
type="PackedScene"

[deps]

source_file="res://models/{name}.glb"

[params]

meshes/ensure_tangents=true
meshes/generate_lods=false
meshes/create_shadow_meshes=true
animation/import=false
import_script/path="res://import/procedural_buildings_import.gd"
gltf/naming_version=2
gltf/embedded_image_handling=1
"""


def main():
    with open(os.path.join(ROOT, 'docs', 'assets', 'styles.json'), encoding='utf-8') as f:
        styles = json.load(f)
    want = sys.argv[1:] or [s['name'] for s in styles]
    for d in ('models', 'import'):
        os.makedirs(os.path.join(HERE, d), exist_ok=True)
    for f in (
        'procedural_buildings_import.gd',
        'huelva_demo/scripts/free_camera.gd',
        'huelva_demo/shaders/sky.gdshader',
    ):
        shutil.copy(os.path.join(ROOT, 'godot', f), os.path.join(HERE, 'import'))
    for n in want:
        src = os.path.join(ROOT, 'out', f'{n}.glb')
        if not os.path.exists(src):
            print(f'out/{n}.glb is missing: run python scripts/generate.py {n}')
            continue
        dst = shutil.copy(src, os.path.join(HERE, 'models'))
        pictures = os.path.join(ROOT, 'out', 'textures')
        for im in share_textures.read_glb(src)[0]['images']:
            if 'uri' in im:
                os.makedirs(os.path.join(HERE, 'models', 'textures'), exist_ok=True)
                shutil.copy(
                    os.path.join(pictures, os.path.basename(im['uri'])), os.path.join(HERE, 'models', 'textures')
                )
        share_textures.share(dst)  # (a model built with --one-file)
        share_textures.godot_settings(dst)
        p = os.path.join(HERE, 'models', f'{n}.glb.import')
        if not os.path.exists(p):
            with open(p, 'w', encoding='utf-8') as f:
                f.write(SETTINGS.format(name=n))
        print(n)
    have = [s for s in styles if os.path.exists(os.path.join(HERE, 'models', s['name'] + '.glb'))]
    with open(os.path.join(HERE, 'models', 'styles.json'), 'w', encoding='utf-8') as f:
        json.dump(have, f)


if __name__ == '__main__':
    main()
