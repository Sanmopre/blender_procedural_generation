"""Kerb stones are closed towards the outside: an engine that leaves out back faces has to show them."""

import os, sys

import pytest

pytest.importorskip('bpy')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'blender'))


@pytest.mark.parametrize('worn', [0, 7, 8, 9, 10, 11])
@pytest.mark.parametrize('near', [True, False])
def test_kerb_stones_face_the_road_and_the_sky(worn, near):
    import ground_wear

    class Faces(list):
        def add(self, mat, corners):
            self.append(corners)

    faces = Faces()  # along +x, with the road on the left (+y)
    ground_wear.stone(faces, 'stone', {'p': [0.5, 0], 'a': [0, 0, 0, -1, 0], 'b': [1, 0, 0, -1, 0.1], 'c': worn}, near)

    def normal(f):
        return f[0][3:6]

    top, front = (
        [f for f in faces if min(c[2] for c in f) > 0.1 and abs(normal(f)[2]) > 0.8],
        [f for f in faces if all(abs(c[1]) < 0.03 for c in f) and abs(normal(f)[1]) > 0.8],
    )
    assert top and all(normal(f)[2] > 0 for f in top)
    assert front and all(normal(f)[1] > 0 for f in front)
    assert all(
        c[1] > 0.001 for f in front for c in f if c[2] < 0.1
    )  # the paving ends at 0: in the same plane the two would flicker
