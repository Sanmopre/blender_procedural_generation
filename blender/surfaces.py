"""What every material is made of, for sensor simulation (infrared, lidar, radar) and physics. The names are those of the tileset's
materials.json; build.py writes them into the glTF materials as extras.surface_material. The first rule that fits wins."""

import re

RULES = [
    ('generic', ('poster', 'cardboard')),
    ('glass', ('window_interior', 'glass', 'shop_display', 'mirror', 'windscreen')),
    ('light', ('bulb', 'pharmacy_cross', 'lamp_white', 'lamp_red', 'lamp_amber', 'signal_')),
    ('steel', ('manhole', 'water_tank')),
    ('water', ('water', 'puddle')),
    ('solar_panel', ('solar',)),
    ('road_paint', ('marking', 'road_paint')),
    ('concrete', ('_pot', 'planter', 'concrete', 'roof_flat', 'spandrel')),
    (
        'vegetation',
        (
            'foliage',
            'leaves',
            'geranium',
            'potted_plant',
            'hedge',
            'bush',
            'ivy',
            'petal',
            'stem',
            'straw',
            'thatch',
            'bark_palm',
        ),
    ),
    ('grass', ('grass', 'lawn')),
    ('plastic', ('store_goods', 'store_glow', 'neon_')),
    ('vegetation', ('store_flowers',)),
    (
        'wood',
        (
            'shopfront_',
            'wood',
            'bark',
            'rafter',
            'timber',
            'barrel',
            'chair',
            'table',
            'chalkboard',
            'deck',
            'fence',
            'door_',
            'siding',
        ),
    ),
    ('asphalt', ('asphalt', 'ground_road', 'road_patch', 'bitumen', 'shingle', 'ground_drive')),
    ('roof_tile', ('roof_tiles', 'slate', 'roof_terrace')),
    ('stone_paving', ('pave_', 'sett', 'cobble', 'curb', 'plaza', 'ground_path')),
    ('brick', ('brick',)),
    ('soil', ('soil', 'dirt', 'mud', 'crop', 'stain')),
    ('gravel', ('gravel', 'ground_yard')),
    ('sand', ('ground_sand', 'wetsand', 'beach')),
    (
        'plastic',
        (
            'awning',
            'sail',
            'cloth',
            'bin_',
            'trashbag',
            'container',
            'igloo',
            'lid_',
            'ac_',
            'cable',
            'plastic',
            'aircon',
            'camera',
            'label',
            'foam',
            'hide',
            'wool',
            'wear_',
            'hair_',
        ),
    ),
    ('rubber', ('rubber',)),
    ('aluminium', ('alu', 'mullion', 'frame_anthracite', 'frame_white', 'panel')),
    ('wood', ('frame_', 'blind')),
    (
        'metal_sheet',
        (
            'zinc',
            'shutter',
            'garage',
            'cladding',
            'galvanised',
            'car_',
            'sign',
            'utility_box',
            'junction_box',
            'roof_metal',
            'machine',
            'trailer',
            'parking_meter',
        ),
    ),
    ('steel', ('iron', 'steel', 'metal', 'brass', 'gilt', 'bronze', 'street_lamp', 'pipe', 'chrome')),
    ('porcelain', ('azulejo', 'mosaic', 'tile', 'clock')),
    ('generic', ('skin_',)),
    ('stone', ('stone', 'granite', 'marble', 'lion')),
    ('plaster', ('plaster', 'stucco', 'cornice', 'medianera', 'soffit', 'grime', 'wall', 'render', 'trim')),
]


# These come before RULES (^: at the beginning of the name). What a surface is painted with decides how it shines in the infrared: painted iron emits like paint, bare
# zinc reflects the cold sky. The glass of a lamp stays "light": Iris finds the lamps to switch on by it.
FIRST = [
    ('glass', ('^car_glass', '^car_window')),
    ('light', ('lamp_glass', 'lamp_01_glass', 'lamp_02_glass')),
    ('light', ('lamp_01_bulb', 'lamp_02_bulb')),
    ('skin', ('^skin_',)),
    ('clothing', ('^wear_', '^hair_')),
    ('plastic', ('signal_', 'pharmacy_cross')),
    ('metal_sheet', ('galvanised', 'sign_back')),
    ('plastic', ('^container_body', '^container_base', '^container_opening')),
    (
        'painted_metal',
        (
            '^car_',
            '^iron_',
            'cast_iron',
            'metal_trim',
            'metal_shutter',
            'garage',
            '^sign_',
            'street_lamp',
            'junction_box',
            'utility_box',
            'parking_meter',
            'machine',
            'container_',
            'cladding',
            'frame_anthracite',
            'frame_white',
            'alu_',
            'mullion_dark',
            'mullion_white',
            'mullion_bronze',
            'aircon',
            '^ac_',
            'gas_pipe',
            'fountain_green',
        ),
    ),
    ('roof_tile', ('clay',)),
    ('concrete', ('gutter', 'context_roof')),
    ('stone_paving', ('paving',)),
    ('wood', ('planks',)),
    ('vegetation', ('fruit',)),
    ('plastic', ('^trailer_',)),
]


def known(name):
    """the material of a name, None if no rule has it"""
    n = name.lower()
    return next((s for s, words in FIRST + RULES if any(re.search(w, n) for w in words)), None)


def of(name: str) -> str:
    return known(name) or 'generic'
