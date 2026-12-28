"""Level-of-detail groups and visibility distances (metres from the camera).

Every exported LOD object carries glTF extras  lod_group, lod (0..2), lod_range [begin, end]  and is named
<Name>_LOD<n>, so an engine can switch levels by distance. godot/procedural_buildings_import.gd applies
these ranges to GeometryInstance3D.visibility_range_* on import (same table, keep both in sync).
"""
RANGES = {
    'Buildings': [(0, 70), (70, 260), (260, 4000)],
    'Trees': [(0, 45), (45, 170), (170, 900)],
    'Lamps': [(0, 35), (35, 140), (140, 450)],
    'Medium': [(0, 35), (35, 110), (110, 300)],      # benches, containers, fountains, bike racks, planters
    'Street': [(0, 45), (45, 140), (140, 600)],       # terraces, sails, fountains, planters (scripts/street_life.py)
    'Small': [(0, 25), (25, 70)],                    # bollards, bins, signs, parking meters
}


def tag(ob, group, lod):
    ob['lod_group'] = group
    ob['lod'] = lod
    ob['lod_range'] = list(RANGES[group][lod])
