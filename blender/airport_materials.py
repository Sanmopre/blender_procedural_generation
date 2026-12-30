"""Materials that only airports need, added to those of materials.build()."""

from __future__ import annotations

from typing import Any

import os
import bpy
import materials
from materials import GEN, cutout, decal, flat, pbr, picture


def bsdf(m: bpy.types.Material) -> Any:
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def shiny(name: str, path: str, rough: float = 0.28) -> bpy.types.Material:
    """a painted skin: picture once over the whole thing, glossy, not see-through"""
    return cutout(name, path, rough=rough, double=False, clip=False, spec=0.5)


def see_through(name: str, colour: tuple[float, ...], alpha: float, rough: float = 0.03) -> bpy.types.Material:
    m = flat(name, colour, rough=rough, plain=True)
    bsdf(m).inputs['Alpha'].default_value = alpha
    m.surface_render_method = 'BLENDED'
    m['surface_material'] = 'glass'
    m['cast_shadows'] = False
    return m


def light(name: str, colour: tuple[float, ...], strength: float, surface: str = 'light') -> bpy.types.Material:
    m = flat(name, colour, 0.3, plain=True)
    b = bsdf(m)
    b.inputs['Emission Color'].default_value = (*colour, 1)
    b.inputs['Emission Strength'].default_value = strength
    m['surface_material'] = surface
    return m


def painted(name: str, c: tuple[float, ...]) -> bpy.types.Material:
    """road paint worn down to the ground, in any colour"""
    return pbr(name, 'air_paint', tint=tuple(min(1, v / 0.9) for v in c), uv=6.0)


def extend(M, code='airport'):
    """code: of the airport, for the groups that its lamps are switched by"""

    def g(f):
        return os.path.join(GEN, f)

    # ---- ground
    M['apron'] = pbr('Apron_Concrete', 'air_concrete', uv=30.0)
    M['tarmac'] = pbr('Apron_Asphalt', 'air_asphalt', uv=30.0)
    M['shoulder'] = pbr('Shoulder_Asphalt', 'air_asphalt', tint=(0.80, 0.79, 0.77), uv=30.0)
    M['hall_floor'] = pbr('Hall_Floor_Tile', 'granite_tile_03', tint=(0.72, 0.72, 0.73), uv=2.4)
    M['shed_floor'] = pbr('Shed_Floor_Concrete', 'air_concrete', tint=(0.82, 0.84, 0.86), uv=30.0)
    M['meadow'] = (
        pbr('Meadow_Grass', 'grass_ground', uv=5.0)
        if os.path.exists(os.path.join(materials.TEX, 'grass_ground_diff.jpg'))
        else M['g_lawn']
    )
    M['mark'] = {
        k: painted(f'Marking_{k.title()}', c)
        for k, c in dict(
            yellow=(0.80, 0.47, 0.015),
            white=(0.80, 0.80, 0.78),
            red=(0.52, 0.025, 0.02),
            black=(0.022, 0.022, 0.024),
            blue=(0.03, 0.12, 0.42),
            green=(0.05, 0.22, 0.10),
        ).items()
    }
    M['tyre'] = [decal(f'Tyre_Rubber_Mark_{i}', g(f'air_tyre_{i}.png'), rough=0.8) for i in range(3)]
    M['oil'] = [decal(f'Oil_Stain_{i}', g(f'air_oil_{i}.png'), rough=0.55) for i in range(3)]
    # ---- buildings
    M['pane_clear'] = see_through('Glass_Hall', (0.16, 0.24, 0.25), 0.34)
    M['pane_clear']['cast_shadows'] = False
    M['pane_cab'] = see_through('Glass_Cab', (0.05, 0.13, 0.11), 0.55)
    M['hall_far'] = []
    for i in range(3):
        m = picture(
            f'Glass_Hall_Far_{i}', g(f'air_hall_{i}.jpg'), rough=0.05, emit=0.05, light=g(f'air_hall_{i}_lit.jpg')
        )
        m['lit_share'] = 0.02
        M['hall_far'].append(m)
    m = light('Ceiling_Light', (1.0, 0.95, 0.86), 1.2, 'plastic')
    m['lit_share'] = 0.02
    M['ceiling_light'] = m
    M['panel'] = {
        k: flat(f'Panel_{k.title()}', c, 0.38, 0.25)
        for k, c in dict(
            white=(0.80, 0.81, 0.81),
            silver=(0.56, 0.58, 0.60),
            grey=(0.30, 0.315, 0.33),
            dark=(0.065, 0.07, 0.078),
            sand=(0.62, 0.50, 0.34),
            blue=(0.035, 0.13, 0.34),
            red=(0.44, 0.035, 0.03),
            yellow=(0.80, 0.48, 0.02),
            green=(0.04, 0.24, 0.15),
            wood=(0.40, 0.22, 0.10),
            terracotta=(0.50, 0.19, 0.09),
        ).items()
    }
    M['ribbed'] = {
        k: pbr(f'Cladding_Ribbed_{k.title()}', 'corrugated_iron_03', tint=t, uv=2.4, metal=0.2)
        for k, t in dict(
            white=(1.55, 1.56, 1.55),
            silver=(1.05, 1.08, 1.12),
            blue=(0.22, 0.42, 0.85),
            sand=(1.45, 1.22, 0.86),
            green=(0.42, 0.72, 0.55),
        ).items()
    }
    M['roof_white'] = pbr('Roof_Membrane_Plastic', 'bitumen', tint=(2.9, 2.9, 2.85), uv=4.0)
    M['roof_ribbed'] = pbr('Roof_Seam_Metal', 'corrugated_iron_02', tint=(1.30, 1.33, 1.36), uv=2.6, metal=0.35)
    M['soffit_slat'] = pbr('Soffit_Slats', 'fine_grained_wood', tint=(5.2, 4.0, 2.8), uv=1.6)
    M['cast'] = pbr(
        'Concrete_Cast',
        'brushed_concrete'
        if os.path.exists(os.path.join(materials.TEX, 'brushed_concrete_diff.jpg'))
        else 'air_concrete',
        tint=(1.9, 1.88, 1.82),
        uv=6.0,
    )
    M['fids'] = [picture(f'Screen_Plastic_{i}', g(f'air_fids_{i}.jpg'), rough=0.25, emit=0.6) for i in range(2)]
    M['way'] = [picture(f'Sign_Way_{i}', g(f'air_way_{i}.jpg'), rough=0.4, emit=0.35) for i in range(8)]
    # ---- aircraft and what serves them
    M['skin_jet'] = [shiny(f'Car_Aircraft_Skin_{i}', g(f'air_skin_jet_{i}.jpg')) for i in range(4)]
    M['skin_prop'] = [shiny(f'Car_Aircraft_Skin_Prop_{i}', g(f'air_skin_prop_{i}.jpg')) for i in range(2)]
    M['skin_biz'] = shiny('Car_Aircraft_Skin_Business', g('air_skin_biz.jpg'), 0.2)
    M['fin'] = [shiny(f'Car_Aircraft_Fin_{i}', g(f'air_fin_{i}.jpg')) for i in range(4)]
    for k, c in dict(
        white=(0.80, 0.81, 0.82),
        grey=(0.46, 0.48, 0.50),
        navy=(0.010, 0.034, 0.070),
        wine=(0.19, 0.010, 0.034),
        orange=(0.67, 0.07, 0.035),
        teal=(0.02, 0.26, 0.28),
    ).items():
        M[f'aero_{k}'] = flat(f'Car_Aircraft_{k.title()}', c, 0.26)
    M['alu_light'] = flat('Alu_Polished', (0.62, 0.64, 0.66), 0.24, 0.9, plain=True)
    M['engine_metal'] = flat('Steel_Engine', (0.26, 0.25, 0.24), 0.34, 0.9, plain=True)
    M['nav_red'] = light('Nav_Red', (0.9, 0.02, 0.01), 1.5, 'plastic')
    M['nav_green'] = light('Nav_Green', (0.02, 0.7, 0.12), 1.5, 'plastic')
    M['beacon'] = light('Beacon_Amber', (1, 0.42, 0.02), 1.0, 'plastic')
    M['gse'] = {
        k: flat(f'Car_Machine_{k.title()}', c, 0.42)
        for k, c in dict(
            white=(0.76, 0.77, 0.76),
            yellow=(0.80, 0.46, 0.02),
            blue=(0.03, 0.14, 0.38),
            red=(0.50, 0.03, 0.02),
            orange=(0.70, 0.17, 0.015),
            grey=(0.34, 0.36, 0.38),
            green=(0.05, 0.26, 0.12),
            hivis=(0.62, 0.74, 0.03),
        ).items()
    }
    M['uld'] = flat('Alu_Container', (0.60, 0.62, 0.63), 0.36, 0.75)
    M['net'] = flat('Cloth_Net', (0.55, 0.50, 0.36), 0.9)
    M['bag'] = [
        M['cloth'][1],
        M['cloth'][2],
        M['cloth'][4],
        M['plastic_dark'],
        M['wear']['brown'],
        M['wear']['grey'],
        M['wear']['navy'],
    ]
    M['nav_blue'] = light('Nav_Blue', (0.03, 0.10, 1.0), 1.6, 'plastic')
    M['nav_white'] = light('Nav_White', (1, 0.95, 0.84), 1.6, 'plastic')
    M['flood_lens'] = light('Flood_Lens_Glass', (1, 0.97, 0.9), 1.5)
    M['obstruction'] = light('Obstruction_Red', (1, 0.03, 0.02), 2.0, 'plastic')
    for k, g, more in (
        ('flood_lens', f'airport/{code}/apron', {'light_beam': [70.0, 60.0]}),
        ('obstruction', 'obstruction/airport', {'light_intensity': 0.6}),
    ):
        for a, v in {'light': True, 'light_group': g, 'light_hours': 'night', **more}.items():
            M[k][a] = v
    for k, c in dict(
        yellow=(0.88, 0.56, 0.02), red=(0.62, 0.02, 0.015), black=(0.012, 0.012, 0.013), white=(0.88, 0.88, 0.86)
    ).items():
        m = light(f'Board_{k.title()}', c, 0.12 if k != 'black' else 0, 'plastic')
        M[f'way_{k}'] = m
    for m in bpy.data.materials:
        if m.name.startswith(('Marking_', 'Tyre_', 'Oil_', 'Apron_', 'Shoulder_', 'Meadow_')):
            m['cast_shadows'] = False
    return M
