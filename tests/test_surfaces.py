"""Every material says what it is made of (blender/surfaces.py): infrared cameras, lidar and radar read it from the tiles."""

import glob, os, re

import surfaces

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# the ids of materials.json in the tileset repository (tiler/src/materials.cpp)
CATALOGUE = set(
    """asphalt concrete road_paint stone_paving gravel soil sand rock vegetation grass wetland water snow brick stone plaster roof_tile
metal_sheet painted_metal steel wire_mesh aluminium glass porcelain wood plastic_film plastic solar_panel rubber light skin clothing terrain generic""".split()
)


def names():
    """the materials that the Blender scripts make, by their names in the code"""
    for f in glob.glob(os.path.join(ROOT, 'blender', '*.py')):
        with open(f, encoding='utf-8') as code:
            for n in re.findall(r"\b(?:pbr|flat|cutout|decal|picture)\(\s*f?'([^']+)'", code.read()):
                if n != 'Ground_{k.capitalize()}':  # the grounds: named by their kind, below
                    yield n


def test_every_material_has_a_rule():
    found = set(names())
    assert len(found) > 100
    assert not sorted(n for n in found if surfaces.known(n) is None), 'add these names to blender/surfaces.py'


def test_the_rules_use_ids_of_the_catalogue():
    assert {s for s, _ in surfaces.FIRST + surfaces.RULES} <= CATALOGUE


def test_names_that_look_alike():
    for name, what in {
        'Window_Interior_Lit_3': 'glass',
        'Lamp_Glass': 'light',
        'street_lamp_01_glass': 'light',
        'street_lamp_01': 'painted_metal',
        'Car_Glass': 'glass',
        'Car_Light_Blue': 'painted_metal',
        'Iron_Black': 'painted_metal',
        'Galvanised_Steel': 'metal_sheet',
        'Skin_3': 'skin',
        'Wear_Denim': 'clothing',
        'outdoor_table_chair_set_01_chair': 'wood',
        'potted_plant_01_leaves': 'vegetation',
        'Clay_Pot': 'roof_tile',
        'Signal_Red': 'plastic',
        'Cornice_White': 'plaster',
        'Road_Gutter': 'concrete',
        'Ground_Wetsand': 'sand',
        'Fountain_Water': 'water',
    }.items():
        assert surfaces.of(name) == what, name
