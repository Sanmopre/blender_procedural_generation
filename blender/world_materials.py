"""Materials of the styles beyond the Spanish city: called at the end of materials.build(M). The numbers of the walls (M['wall']),
roofs (M['tile'], M['top']) and ground classes are the ones used by scripts/families.py, scripts/places.py and styles/*.json."""

from __future__ import annotations

from collections.abc import Callable

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
from tree_table import BARK, FRUIT, LEAF


def extend(
    M: dict,
    pbr: Callable,
    flat: Callable,
    picture: Callable,
    cutout: Callable,
    decal: Callable,
    GEN: str,
    UV_SCALE: dict[str, float],
) -> dict:
    """adds the materials of the other styles: claddings, brick, metal, crops, signs"""

    # ---- walls 12.. (0-11 are the Spanish ones)
    def side(n, t):
        return pbr(f'Siding_{n}', 'exterior_wall_cladding_03', tint=t, uv=2.4)

    M['wall'] += [
        side('White', (1.75, 1.75, 1.70)),
        side('Blue_Grey', (0.78, 0.95, 1.10)),
        side('Sage', (0.86, 1.0, 0.74)),
        side('Charcoal', (0.30, 0.32, 0.35)),
        side('Cream', (1.75, 1.55, 1.12)),
        side('Barn_Red', (0.62, 0.14, 0.10)),
        pbr('Stone_Yellow', 'yellow_stone_wall', tint=(1.12, 1.06, 0.95), uv=2.6),
        pbr('Stone_Rustic', 'rustic_stone_wall', tint=(1.1, 1.08, 1.02), uv=2.6),
        pbr('Stone_Rubble', 'old_stone_wall', tint=(1.15, 1.1, 1.0), uv=2.4),
        pbr('Render_Rough', 'plaster_stone_wall_01', tint=(1.2, 1.17, 1.08), uv=2.8),
        pbr('Planks_Dark', 'dark_planks', uv=2.2),
        pbr('Cladding_Blue_Grey', 'corrugated_iron_03', tint=(0.62, 0.74, 0.86), uv=2.0, metal=0.25),
        pbr('Cladding_Light', 'corrugated_iron_03', tint=(1.35, 1.35, 1.32), uv=2.0, metal=0.2),
        pbr('Brick_White', 'whitewashed_brick', tint=(1.05, 1.03, 0.98), uv=1.8),
        pbr('Brick_Factory', 'factory_brick', uv=2.0),
        pbr('Brick_Dark', 'brick_wall_10', tint=(0.72, 0.68, 0.68), uv=1.8),
        pbr('Brick_Mixed', 'mixed_brick_wall', uv=2.0),
        pbr('Concrete_Wall', 'brushed_concrete', tint=(1.05, 1.03, 1.0), uv=3.2),
        pbr('Stucco_White', 'white_stucco', tint=(1.12, 1.11, 1.08), uv=3.0),
        pbr('Limestone', 'large_sandstone_blocks', tint=(1.12, 1.06, 0.96), uv=3.2),
        pbr('Panel_Dark', 'concrete_tile_facade', tint=(0.34, 0.36, 0.40), uv=3.0),
        pbr('Stucco_Pink', 'white_stucco', tint=(1.08, 0.72, 0.66), uv=3.0),
        pbr('Stucco_Yellow', 'white_stucco', tint=(1.12, 0.90, 0.55), uv=3.0),
        pbr('Stucco_Aqua', 'white_stucco', tint=(0.62, 0.90, 0.90), uv=3.0),
    ]
    # ---- roofs
    M['tile'] = [
        M['roof_tile'],
        M['roof_tile2'],
        pbr('Roof_Slate', 'slate_clean', tint=(0.80, 0.84, 0.92), uv=2.4),
        pbr('Roof_Slate_Large', 'grey_roof_tiles_02', tint=(0.95, 0.93, 0.90), uv=2.4),
        pbr('Roof_Shingle', 'roof_slates_02', tint=(0.92, 0.80, 0.70), uv=2.4),
        pbr('Roof_Thatch', 'thatch_roof_angled', tint=(1.05, 0.95, 0.78), uv=2.6),
        pbr('Roof_Metal', 'corrugated_iron_02', tint=(1.05, 1.08, 1.12), uv=2.2, metal=0.3),
    ]
    M['top'] = [
        M['roof_flat'],
        M['concrete'],
        M['roof_terrace'],
        pbr('Roof_Bitumen', 'bitumen', tint=(0.75, 0.75, 0.78), uv=3.5),
        pbr('Roof_Gravel', 'gravel_floor_02', tint=(1.05, 1.02, 0.98), uv=2.4),
    ]
    # ---- woodwork, metal, glass
    M['timber'] = pbr('Timber_Frame', 'medieval_wood', tint=(0.62, 0.50, 0.42), uv=1.2)
    M['deck'] = pbr('Deck_Boards', 'weathered_brown_planks', tint=(1.12, 1.05, 0.98), uv=1.6)
    M['fence_wood'] = [
        pbr('Fence_Cedar', 'weathered_brown_planks', tint=(1.25, 1.0, 0.80), uv=1.4),
        pbr('Fence_Grey', 'weathered_brown_planks', tint=(1.0, 1.02, 1.05), uv=1.4),
        pbr('Fence_Dark', 'dark_planks', uv=1.6),
    ]
    M['metal_trim'] = flat('Metal_Trim_Dark', (0.075, 0.085, 0.085), 0.42, 0.5)
    M['skin_metal'] = [
        flat('Mullion_Dark', (0.05, 0.055, 0.06), 0.35, 0.7),
        flat('Mullion_Silver', (0.62, 0.64, 0.66), 0.30, 0.8),
        flat('Mullion_Bronze', (0.24, 0.16, 0.10), 0.36, 0.7),
        flat('Mullion_White', (0.80, 0.80, 0.78), 0.4),
    ]
    glass = [
        picture(f'Curtain_Glass_{i}', os.path.join(GEN, f'office_{i}.jpg'), rough=0.04, emit=0.10, spec=0.9)
        for i in range(6)
    ]
    M['office'] = glass
    M['spandrel'] = [
        flat('Spandrel_Slate', (0.035, 0.055, 0.07), 0.08, 0.6),
        flat('Spandrel_Green', (0.03, 0.085, 0.08), 0.08, 0.6),
        flat('Spandrel_Bronze', (0.10, 0.065, 0.035), 0.10, 0.6),
        flat('Spandrel_Blue', (0.03, 0.07, 0.14), 0.08, 0.6),
    ]
    M['stained'] = [
        picture(f'Stained_Glass_{i}', os.path.join(GEN, f'stained_{i}.jpg'), rough=0.12, emit=0.15) for i in range(3)
    ]
    M['clockface'] = cutout('Clock_Face', os.path.join(GEN, 'clock.jpg'), rough=0.4, double=False, clip=False)
    M['door_col'] = [
        flat(f'Door_{n}', c, 0.32)
        for n, c in (
            ('Red', (0.38, 0.035, 0.03)),
            ('Navy', (0.03, 0.07, 0.17)),
            ('Green', (0.03, 0.13, 0.07)),
            ('Yellow', (0.70, 0.43, 0.05)),
            ('Black', (0.02, 0.02, 0.022)),
            ('Teal', (0.03, 0.22, 0.23)),
        )
    ]
    # ---- cars and machines
    M['paint_car'] = [
        flat(f'Car_{n}', c, 0.16, m)
        for n, c, m in (
            ('White', (0.80, 0.80, 0.79), 0),
            ('Silver', (0.52, 0.54, 0.56), 0.55),
            ('Black', (0.012, 0.012, 0.015), 0.1),
            ('Red', (0.42, 0.018, 0.015), 0.1),
            ('Blue', (0.025, 0.09, 0.30), 0.2),
            ('Grey', (0.14, 0.15, 0.165), 0.45),
            ('Green', (0.03, 0.12, 0.08), 0.2),
            ('Sand', (0.48, 0.40, 0.28), 0.3),
            ('Orange', (0.62, 0.19, 0.02), 0.1),
            ('Light_Blue', (0.24, 0.42, 0.55), 0.2),
        )
    ]
    M['car_glass'] = flat('Car_Glass', (0.018, 0.024, 0.028), 0.03, 0.5)
    M['car_window'] = flat('Car_Window', (0.030, 0.040, 0.042), 0.03, 0.0)
    M['car_window'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.5
    M['car_window'].surface_render_method = 'BLENDED'
    M['wheel_rim'] = flat('Steel_Rim', (0.42, 0.43, 0.45), 0.32, 0.6)
    M['lamp_amber'] = flat('Lamp_Amber', (0.75, 0.24, 0.01), 0.15)
    M['number_plate'] = picture(
        'Sign_Number_Plate',
        os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'vehicles', 'plates.png'),
        rough=0.35,
    )
    M['lamp_red'] = flat('Lamp_Red', (0.45, 0.01, 0.01), 0.15)
    M['lamp_white'] = flat('Lamp_White', (0.85, 0.87, 0.9), 0.08, 0.2)
    M['chrome'] = flat('Chrome', (0.72, 0.73, 0.75), 0.12, 1.0)
    M['plastic_dark'] = flat('Plastic_Dark', (0.028, 0.028, 0.03), 0.6)
    M['machine_yellow'] = flat('Machine_Yellow', (0.78, 0.42, 0.02), 0.4)
    M['tarp'] = [
        flat(f'Trailer_{n}', c, 0.5)
        for n, c in (
            ('White', (0.80, 0.80, 0.78)),
            ('Blue', (0.04, 0.14, 0.36)),
            ('Red', (0.46, 0.04, 0.03)),
            ('Green', (0.05, 0.22, 0.13)),
            ('Grey', (0.38, 0.40, 0.42)),
        )
    ]
    M['container'] = [
        pbr(f'Container_{n}', 'container_side', tint=t, uv=2.4, metal=0.2)
        for n, t in (
            ('Red', (1.5, 0.35, 0.25)),
            ('Blue', (0.35, 0.75, 1.5)),
            ('Green', (0.45, 1.2, 0.65)),
            ('Orange', (2.0, 0.85, 0.25)),
            ('Grey', (1.2, 1.25, 1.3)),
            ('White', (2.4, 2.4, 2.3)),
            ('Brown', (0.95, 0.55, 0.40)),
        )
    ]
    # ---- traffic lights
    for n, c in (('Red', (1.0, 0.05, 0.02)), ('Amber', (1.0, 0.45, 0.02)), ('Green', (0.05, 1.0, 0.35))):
        m = flat(f'Signal_{n}', tuple(v * 0.5 for v in c), 0.3)
        b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Emission Color'].default_value = (*c, 1)
        b.inputs['Emission Strength'].default_value = 2.0 if n != 'Amber' else 0.1
        M.setdefault('signal', []).append(m)

    # ---- plants
    # ---- trees (scripts/tree_table.py): leaves in the light and, in the same picture, the ones deep in the crown
    def leafy(sp, deep=0.62, rough=0.92, spec=0.35):
        def f(n, t):
            return cutout(
                f'Foliage_{sp.capitalize()}{n}',
                os.path.join(GEN, f'leaf_{sp}.png'),
                rough=rough,
                tint=t,
                spec=spec,
                normal=os.path.join(GEN, f'leaf_{sp}_nor.jpg'),
            )

        return f('_Tree', None), f('_Inside', (deep,) * 3)

    M['leaf_tree'] = {sp: leafy(sp, **k) for sp, k in LEAF.items()}
    M['bark_tree'] = {n: pbr(f'Bark_{n.capitalize()}', t, tint=c, uv=1.0) for n, (t, c) in BARK.items()}
    M['tree_far'] = cutout(
        'Foliage_Far',
        os.path.join(GEN, 'tree_far.png'),
        rough=0.95,
        double=False,
        spec=0.2,
        normal=os.path.join(GEN, 'tree_far_nor.jpg'),
    )  # scripts/tree_pictures.py
    F = M['leaf_tree']
    M['leaf'] = {
        'oak': F['oak'][0],
        'birch': F['birch'][0],
        'olive': F['olive'][0],
        'fruit': F['fruit'][0],
        'hedge': F['privet'][0],
    }  # shrubs, hedges, flower beds, pots
    M['foliage'] = [F['privet'][0]] * 3
    M['bark_world'] = {'oak': M['bark_tree']['oak']}
    M['orange_fruit'] = flat('Orange_Fruit', FRUIT, 0.45)
    M['petal'] = [
        flat(f'Petal_{n}', c, 0.7)
        for n, c in (
            ('White', (0.85, 0.84, 0.80)),
            ('Pink', (0.78, 0.24, 0.42)),
            ('Violet', (0.33, 0.15, 0.55)),
            ('Yellow', (0.85, 0.60, 0.05)),
            ('Red', (0.62, 0.03, 0.04)),
        )
    ]
    M['hedge_core'] = flat('Hedge_Core', (0.018, 0.040, 0.010), 0.9)
    M['trim_white'] = flat('Trim_White', (0.82, 0.82, 0.79), 0.45)
    M['stem'] = flat('Stem_Green', (0.10, 0.22, 0.05), 0.8)
    M['straw'] = pbr('Straw', 'thatch_roof_angled', tint=(1.9, 1.62, 1.05), uv=1.6)
    M['wool'] = flat('Wool', (0.70, 0.66, 0.58), 0.95)
    M['hide'] = flat('Hide_Black', (0.03, 0.028, 0.026), 0.8)
    # ---- ground (8 m composed textures, scripts/world_textures.py)
    for k, tex in (
        ('lawn', 'pave_lawn'),
        ('sand', 'pave_sand'),
        ('wetsand', 'pave_wet'),
        ('gravel', 'pave_gravel'),
        ('road', 'pave_asphalt'),
        ('crop', 'pave_soil'),
        ('yard', 'pave_concrete'),
        ('plaza', 'pave_plaza'),
        ('cobble', 'pave_cobble'),
    ):
        M['g_' + k] = pbr(f'Ground_{k.capitalize()}', tex, tint={'sand': (0.92, 0.95, 1.0)}.get(k), uv=8.0)
    M['g_path'] = pbr('Ground_Path', 'stone_pathway', tint=(1.05, 1.02, 0.98), uv=2.6)
    M['g_drive'] = pbr('Ground_Drive', 'concrete_pavement', tint=(1.0, 0.98, 0.95), uv=3.0)
    # ---- water
    M['sea'] = flat('Sea_Water', (0.035, 0.17, 0.20), 0.05, 0.0)
    M['pool_water'] = flat('Pool_Water', (0.10, 0.52, 0.60), 0.03, 0)
    M['foam'] = flat('Foam', (0.85, 0.88, 0.88), 0.7)
    M['pool_tile'] = flat('Pool_Tile', (0.55, 0.78, 0.80), 0.35)
    nor = os.path.join(os.path.dirname(GEN), 'water_nor.jpg')
    if os.path.exists(nor):
        import bpy

        for k, s in (('sea', 9.0), ('pool_water', 2.5)):
            nt = M[k].node_tree
            bs = nt.nodes['Principled BSDF']
            im = nt.nodes.new('ShaderNodeTexImage')
            im.image = bpy.data.images.get('water_nor.jpg') or bpy.data.images.load(nor)
            im.image.colorspace_settings.name = 'Non-Color'
            nm = nt.nodes.new('ShaderNodeNormalMap')
            nm.inputs['Strength'].default_value = 0.7
            nt.links.new(im.outputs['Color'], nm.inputs['Color'])
            nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
            UV_SCALE[M[k].name] = s
    return M
