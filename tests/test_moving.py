"""What moves by itself says so (extras.motion of the glTF materials): the words that Iris and the tileset pipeline know, and
kits that give hung things the coordinates that say how far they swing."""

import glob, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# docs/guide/moving.md of the tileset repository
WORDS = {'rotor', 'yaw', 'hang', 'on_wire', 'flag', 'windsock', 'jet', 'ripples', 'signal', 'smoke', 'steam'}


def source(name):
    with open(os.path.join(ROOT, 'blender', name), encoding='utf-8') as f:
        return f.read()


def test_the_words_are_known():
    found = set(re.findall(r"moving\(\s*flat\(.*?\),\s*'(\w+)'", source('materials.py'), re.DOTALL))
    assert len(found) > 3
    assert found <= WORDS


def test_hung_things_say_how_far_they_swing():
    """a kit that uses a hung material sets Mesh.swing before"""
    for path in glob.glob(os.path.join(ROOT, 'blender', '*_kits.py')):
        for kit in source(os.path.basename(path)).split('\n@kit')[1:]:
            hung = re.search(r"M\['\w+_hung'\]", kit)
            if hung:
                assert 'mk.swing = ' in kit[: hung.start()], kit.split('(')[0].strip()
