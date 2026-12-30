"""Trees with a known height and crown (for example from lidar)."""

import math

import tree_table


def test_closest_model():
    for h, d in ((4, 3), (9, 6), (14, 9), (22, 14), (12, 2.5)):
        sp, v, across, up = tree_table.closest(['plane', 'hackberry', 'orange', 'cypress'], h, d)
        _, H, r, _, _ = tree_table.form(sp, v)
        assert math.isclose(H * up, h, rel_tol=0.01)
        assert 0.69 <= across / up <= 1.46
        if d / h > 0.3:
            assert math.isclose(2 * r * across, d, rel_tol=0.25), (h, d, sp)


def test_known_species_stays():
    assert tree_table.closest(['pine'], 8, 7)[0] == 'pine'
