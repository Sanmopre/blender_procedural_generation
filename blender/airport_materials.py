"""Materials that only airports need, added to those of materials.build()."""
import os
import bpy
import materials
from materials import GEN, UV_SCALE, cutout, decal, flat, pbr, picture


def bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')


def shiny(name, path, rough=.28):
    """a painted skin: picture once over the whole thing, glossy, not see-through"""
    return cutout(name, path, rough=rough, double=False, clip=False, spec=.5)


def see_through(name, colour, alpha, rough=.03):
    m = flat(name, colour, rough=rough, plain=True)
    bsdf(m).inputs['Alpha'].default_value = alpha
    m.surface_render_method = 'BLENDED'; m['surface_material'] = 'glass'; m['cast_shadows'] = False
    return m


def light(name, colour, strength, surface='light'):
    m = flat(name, colour, .3, plain=True); b = bsdf(m)
    b.inputs['Emission Color'].default_value = (*colour, 1); b.inputs['Emission Strength'].default_value = strength; m['surface_material'] = surface
    return m


def painted(name, c):
    """road paint worn down to the ground, in any colour"""
    return pbr(name, 'air_paint', tint=tuple(min(1, v / .9) for v in c), uv=6.0)


def extend(M, code='airport'):
    """code: of the airport, for the groups that its lamps are switched by"""
    g = lambda f: os.path.join(GEN, f)
    # ---- ground
    M['apron'] = pbr('Apron_Concrete', 'air_concrete', uv=30.0); M['tarmac'] = pbr('Apron_Asphalt', 'air_asphalt', uv=30.0)
    M['shoulder'] = pbr('Shoulder_Asphalt', 'air_asphalt', tint=(.80, .79, .77), uv=30.0); M['hall_floor'] = pbr('Hall_Floor_Tile', 'granite_tile_03', tint=(.72, .72, .73), uv=2.4); M['shed_floor'] = pbr('Shed_Floor_Concrete', 'air_concrete', tint=(.82, .84, .86), uv=30.0)
    M['meadow'] = pbr('Meadow_Grass', 'grass_ground', uv=5.0) if os.path.exists(os.path.join(materials.TEX, 'grass_ground_diff.jpg')) else M['g_lawn']
    M['mark'] = {k: painted(f'Marking_{k.title()}', c) for k, c in dict(yellow=(.80, .47, .015), white=(.80, .80, .78), red=(.52, .025, .02), black=(.022, .022, .024), blue=(.03, .12, .42), green=(.05, .22, .10)).items()}
    M['tyre'] = [decal(f'Tyre_Rubber_Mark_{i}', g(f'air_tyre_{i}.png'), rough=.8) for i in range(3)]
    M['oil'] = [decal(f'Oil_Stain_{i}', g(f'air_oil_{i}.png'), rough=.55) for i in range(3)]
    # ---- buildings
    M['pane_clear'] = see_through('Glass_Hall', (.16, .24, .25), .34); M['pane_clear']['cast_shadows'] = False
    M['pane_cab'] = see_through('Glass_Cab', (.05, .13, .11), .55)
    M['hall_far'] = []
    for i in range(3):
        m = picture(f'Glass_Hall_Far_{i}', g(f'air_hall_{i}.jpg'), rough=.05, emit=.05, light=g(f'air_hall_{i}_lit.jpg')); m['lit_share'] = .02; M['hall_far'].append(m)
    m = light('Ceiling_Light', (1.0, .95, .86), 1.2, 'plastic'); m['lit_share'] = .02; M['ceiling_light'] = m
    M['panel'] = {k: flat(f'Panel_{k.title()}', c, .38, .25) for k, c in dict(white=(.80, .81, .81), silver=(.56, .58, .60), grey=(.30, .315, .33), dark=(.065, .07, .078), sand=(.62, .50, .34), blue=(.035, .13, .34), red=(.44, .035, .03), yellow=(.80, .48, .02), green=(.04, .24, .15), wood=(.40, .22, .10), terracotta=(.50, .19, .09)).items()}
    M['ribbed'] = {k: pbr(f'Cladding_Ribbed_{k.title()}', 'corrugated_iron_03', tint=t, uv=2.4, metal=.2) for k, t in dict(white=(1.55, 1.56, 1.55), silver=(1.05, 1.08, 1.12), blue=(.22, .42, .85), sand=(1.45, 1.22, .86), green=(.42, .72, .55)).items()}
    M['roof_white'] = pbr('Roof_Membrane_Plastic', 'bitumen', tint=(2.9, 2.9, 2.85), uv=4.0); M['roof_ribbed'] = pbr('Roof_Seam_Metal', 'corrugated_iron_02', tint=(1.30, 1.33, 1.36), uv=2.6, metal=.35)
    M['soffit_slat'] = pbr('Soffit_Slats', 'fine_grained_wood', tint=(3.4, 2.5, 1.7), uv=1.6)
    M['cast'] = pbr('Concrete_Cast', 'brushed_concrete' if os.path.exists(os.path.join(materials.TEX, 'brushed_concrete_diff.jpg')) else 'air_concrete', tint=(1.9, 1.88, 1.82), uv=6.0)
    M['fids'] = [picture(f'Screen_Plastic_{i}', g(f'air_fids_{i}.jpg'), rough=.25, emit=.6) for i in range(2)]
    M['way'] = [picture(f'Sign_Way_{i}', g(f'air_way_{i}.jpg'), rough=.4, emit=.35) for i in range(8)]
    # ---- aircraft and what serves them
    M['skin_jet'] = [shiny(f'Car_Aircraft_Skin_{i}', g(f'air_skin_jet_{i}.jpg')) for i in range(4)]; M['skin_prop'] = [shiny(f'Car_Aircraft_Skin_Prop_{i}', g(f'air_skin_prop_{i}.jpg')) for i in range(2)]; M['skin_biz'] = shiny('Car_Aircraft_Skin_Business', g('air_skin_biz.jpg'), .2)
    M['fin'] = [shiny(f'Car_Aircraft_Fin_{i}', g(f'air_fin_{i}.jpg')) for i in range(4)]
    for k, c in dict(white=(.80, .81, .82), grey=(.46, .48, .50), navy=(.010, .034, .070), wine=(.19, .010, .034), orange=(.67, .07, .035), teal=(.02, .26, .28)).items(): M[f'aero_{k}'] = flat(f'Car_Aircraft_{k.title()}', c, .26)
    M['alu_light'] = flat('Alu_Polished', (.62, .64, .66), .24, .9, plain=True); M['engine_metal'] = flat('Steel_Engine', (.26, .25, .24), .34, .9, plain=True)
    M['nav_red'] = light('Nav_Red', (.9, .02, .01), 1.5, 'plastic'); M['nav_green'] = light('Nav_Green', (.02, .7, .12), 1.5, 'plastic'); M['beacon'] = light('Beacon_Amber', (1, .42, .02), 1.0, 'plastic')
    M['gse'] = {k: flat(f'Car_Machine_{k.title()}', c, .42) for k, c in dict(white=(.76, .77, .76), yellow=(.80, .46, .02), blue=(.03, .14, .38), red=(.50, .03, .02), orange=(.70, .17, .015), grey=(.34, .36, .38), green=(.05, .26, .12), hivis=(.62, .74, .03)).items()}
    M['uld'] = flat('Alu_Container', (.60, .62, .63), .36, .75); M['net'] = flat('Cloth_Net', (.55, .50, .36), .9); M['bag'] = [M['cloth'][1], M['cloth'][2], M['cloth'][4], M['plastic_dark'], M['wear']['brown'], M['wear']['grey'], M['wear']['navy']]
    M['nav_blue'] = light('Nav_Blue', (.03, .10, 1.0), 1.6, 'plastic'); M['nav_white'] = light('Nav_White', (1, .95, .84), 1.6, 'plastic'); M['flood_lens'] = light('Flood_Lens_Glass', (1, .97, .9), 1.5)
    M['obstruction'] = light('Obstruction_Red', (1, .03, .02), 2.0, 'plastic')
    for k, g, more in (('flood_lens', f'airport/{code}/apron', {'light_beam': [70.0, 60.0]}), ('obstruction', 'obstruction/airport', {'light_intensity': .6})):
        for a, v in {'light': True, 'light_group': g, 'light_hours': 'night', **more}.items(): M[k][a] = v
    for k, c in dict(yellow=(.88, .56, .02), red=(.62, .02, .015), black=(.012, .012, .013), white=(.88, .88, .86)).items(): m = light(f'Board_{k.title()}', c, .12 if k != 'black' else 0, 'plastic'); M[f'way_{k}'] = m
    for m in bpy.data.materials:
        if m.name.startswith(('Marking_', 'Tyre_', 'Oil_', 'Apron_', 'Shoulder_', 'Meadow_')): m['cast_shadows'] = False
    return M
