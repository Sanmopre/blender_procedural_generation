"""Materials of the styles beyond the Spanish city: called at the end of materials.build(M). The numbers of the walls (M['wall']),
roofs (M['tile'], M['top']) and ground classes are the ones used by scripts/families.py, scripts/places.py and styles/*.json."""
import os


def extend(M, pbr, flat, picture, cutout, decal, GEN, UV_SCALE):
    # ---- walls 12.. (0-11 are the Spanish ones)
    side = lambda n, t: pbr(f'Siding_{n}', 'exterior_wall_cladding_03', tint=t, uv=2.4)
    M['wall'] += [
        side('White', (1.75, 1.75, 1.70)), side('Blue_Grey', (.78, .95, 1.10)), side('Sage', (.86, 1.0, .74)), side('Charcoal', (.30, .32, .35)),
        side('Cream', (1.75, 1.55, 1.12)), side('Barn_Red', (.62, .14, .10)),
        pbr('Stone_Yellow', 'yellow_stone_wall', tint=(1.12, 1.06, .95), uv=2.6), pbr('Stone_Rustic', 'rustic_stone_wall', tint=(1.1, 1.08, 1.02), uv=2.6),
        pbr('Stone_Rubble', 'old_stone_wall', tint=(1.15, 1.1, 1.0), uv=2.4), pbr('Render_Rough', 'plaster_stone_wall_01', tint=(1.2, 1.17, 1.08), uv=2.8),
        pbr('Planks_Dark', 'dark_planks', uv=2.2),
        pbr('Cladding_Blue_Grey', 'corrugated_iron_03', tint=(.62, .74, .86), uv=2.0, metal=.25), pbr('Cladding_Light', 'corrugated_iron_03', tint=(1.35, 1.35, 1.32), uv=2.0, metal=.2),
        pbr('Brick_White', 'whitewashed_brick', tint=(1.05, 1.03, .98), uv=1.8), pbr('Brick_Factory', 'factory_brick', uv=2.0), pbr('Brick_Dark', 'brick_wall_10', tint=(.72, .68, .68), uv=1.8),
        pbr('Brick_Mixed', 'mixed_brick_wall', uv=2.0), pbr('Concrete_Wall', 'brushed_concrete', tint=(1.05, 1.03, 1.0), uv=3.2),
        pbr('Stucco_White', 'white_stucco', tint=(1.12, 1.11, 1.08), uv=3.0), pbr('Limestone', 'large_sandstone_blocks', tint=(1.12, 1.06, .96), uv=3.2),
        pbr('Panel_Dark', 'concrete_tile_facade', tint=(.34, .36, .40), uv=3.0),
        pbr('Stucco_Pink', 'white_stucco', tint=(1.08, .72, .66), uv=3.0), pbr('Stucco_Yellow', 'white_stucco', tint=(1.12, .90, .55), uv=3.0), pbr('Stucco_Aqua', 'white_stucco', tint=(.62, .90, .90), uv=3.0)]
    # ---- roofs
    M['tile'] = [M['roof_tile'], M['roof_tile2'], pbr('Roof_Slate', 'slate_clean', tint=(.80, .84, .92), uv=2.4), pbr('Roof_Slate_Large', 'grey_roof_tiles_02', tint=(.95, .93, .90), uv=2.4),
                 pbr('Roof_Shingle', 'roof_slates_02', tint=(.92, .80, .70), uv=2.4), pbr('Roof_Thatch', 'thatch_roof_angled', tint=(1.05, .95, .78), uv=2.6),
                 pbr('Roof_Metal', 'corrugated_iron_02', tint=(1.05, 1.08, 1.12), uv=2.2, metal=.3)]
    M['top'] = [M['roof_flat'], M['concrete'], M['roof_terrace'], pbr('Roof_Bitumen', 'bitumen', tint=(.75, .75, .78), uv=3.5), pbr('Roof_Gravel', 'gravel_floor_02', tint=(1.05, 1.02, .98), uv=2.4)]
    # ---- woodwork, metal, glass
    M['timber'] = pbr('Timber_Frame', 'medieval_wood', tint=(.62, .50, .42), uv=1.2)
    M['deck'] = pbr('Deck_Boards', 'weathered_brown_planks', tint=(1.12, 1.05, .98), uv=1.6)
    M['fence_wood'] = [pbr('Fence_Cedar', 'weathered_brown_planks', tint=(1.25, 1.0, .80), uv=1.4), pbr('Fence_Grey', 'weathered_brown_planks', tint=(1.0, 1.02, 1.05), uv=1.4), pbr('Fence_Dark', 'dark_planks', uv=1.6)]
    M['metal_trim'] = flat('Metal_Trim_Dark', (.075, .085, .085), .42, .5)
    M['skin_metal'] = [flat('Mullion_Dark', (.05, .055, .06), .35, .7), flat('Mullion_Silver', (.62, .64, .66), .30, .8), flat('Mullion_Bronze', (.24, .16, .10), .36, .7), flat('Mullion_White', (.80, .80, .78), .4)]
    glass = [picture(f'Curtain_Glass_{i}', os.path.join(GEN, f'office_{i}.jpg'), rough=.04, emit=.10, spec=.9) for i in range(6)]
    M['office'] = glass
    M['spandrel'] = [flat('Spandrel_Slate', (.035, .055, .07), .08, .6), flat('Spandrel_Green', (.03, .085, .08), .08, .6), flat('Spandrel_Bronze', (.10, .065, .035), .10, .6), flat('Spandrel_Blue', (.03, .07, .14), .08, .6)]
    M['stained'] = [picture(f'Stained_Glass_{i}', os.path.join(GEN, f'stained_{i}.jpg'), rough=.12, emit=.15) for i in range(3)]
    M['clockface'] = cutout('Clock_Face', os.path.join(GEN, 'clock.jpg'), rough=.4, double=False, clip=False)
    M['door_col'] = [flat(f'Door_{n}', c, .32) for n, c in (('Red', (.38, .035, .03)), ('Navy', (.03, .07, .17)), ('Green', (.03, .13, .07)), ('Yellow', (.70, .43, .05)), ('Black', (.02, .02, .022)), ('Teal', (.03, .22, .23)))]
    # ---- cars and machines
    M['paint_car'] = [flat(f'Car_{n}', c, .16, m) for n, c, m in (('White', (.80, .80, .79), 0), ('Silver', (.52, .54, .56), .55), ('Black', (.012, .012, .015), .1), ('Red', (.42, .018, .015), .1), ('Blue', (.025, .09, .30), .2),
                      ('Grey', (.14, .15, .165), .45), ('Green', (.03, .12, .08), .2), ('Sand', (.48, .40, .28), .3), ('Orange', (.62, .19, .02), .1), ('Light_Blue', (.24, .42, .55), .2))]
    M['car_glass'] = flat('Car_Glass', (.018, .024, .028), .03, .5)
    M['lamp_red'] = flat('Lamp_Red', (.45, .01, .01), .15)
    M['lamp_white'] = flat('Lamp_White', (.85, .87, .9), .08, .2)
    M['chrome'] = flat('Chrome', (.72, .73, .75), .12, 1.0)
    M['plastic_dark'] = flat('Plastic_Dark', (.028, .028, .03), .6)
    M['machine_yellow'] = flat('Machine_Yellow', (.78, .42, .02), .4)
    M['tarp'] = [flat(f'Trailer_{n}', c, .5) for n, c in (('White', (.80, .80, .78)), ('Blue', (.04, .14, .36)), ('Red', (.46, .04, .03)), ('Green', (.05, .22, .13)), ('Grey', (.38, .40, .42)))]
    M['container'] = [pbr(f'Container_{n}', 'container_side', tint=t, uv=2.4, metal=.2) for n, t in (('Red', (1.5, .35, .25)), ('Blue', (.35, .75, 1.5)), ('Green', (.45, 1.2, .65)), ('Orange', (2.0, .85, .25)), ('Grey', (1.2, 1.25, 1.3)), ('White', (2.4, 2.4, 2.3)), ('Brown', (.95, .55, .40)))]
    # ---- traffic lights
    for n, c in (('Red', (1.0, .05, .02)), ('Amber', (1.0, .45, .02)), ('Green', (.05, 1.0, .35))):
        m = flat(f'Signal_{n}', tuple(v * .5 for v in c), .3); b = m.node_tree.nodes['Principled BSDF']
        b.inputs['Emission Color'].default_value = (*c, 1); b.inputs['Emission Strength'].default_value = 2.0 if n != 'Amber' else .1
        M.setdefault('signal', []).append(m)
    # ---- plants
    # ---- trees (scripts/tree_table.py): leaves in the light and, in the same picture, the ones deep in the crown
    # rough: seen from below, a glossy leaf mirrors the sky at its edge and turns grey (Iris)
    def leafy(sp, tint=(1, 1, 1), deep=.62, rough=.92, spec=.35):
        f = lambda n, t: cutout(f'Foliage_{sp.capitalize()}{n}', os.path.join(GEN, f'leaf_{sp}.png'), rough=rough, tint=t, spec=spec, normal=os.path.join(GEN, f'leaf_{sp}_nor.jpg'))
        return f('_Tree', None if min(tint) == 1 else tint), f('_Inside', tuple(c * deep for c in tint))
    M['leaf_tree'] = {sp: leafy(sp, **k) for sp, k in (('plane', {}), ('lime', {}), ('hackberry', {}), ('oak', {}), ('holm', dict(rough=.85)), ('birch', {}), ('fruit', {}), ('orange', dict(rough=.78, spec=.5)), ('privet', dict(rough=.8, spec=.45)),
                                                         ('olive', {}), ('jacaranda', {}), ('sophora', {}), ('pine', dict(deep=.5)), ('cypress', dict(deep=.45)), ('fir', dict(deep=.5)), ('palm', dict(deep=.62)))}
    M['bark_tree'] = {n: pbr(f'Bark_{n.capitalize()}', t, tint=c, uv=1.0) for n, t, c in (
        ('plane', 'bark_platanus', (1.30, 1.28, 1.12)), ('lime', 'japanese_zelkova_bark', (.92, .90, .86)), ('hackberry', 'chinese_hackberry_bark', None), ('sophora', 'tree_bark_03', (.85, .82, .78)), ('jacaranda', 'chinese_hackberry_bark', (.82, .76, .68)),
        ('orange', 'japanese_zelkova_bark', (.52, .50, .42)), ('privet', 'chinese_hackberry_bark', (.92, .92, .88)), ('oak', 'jolcham_oak_bark_01', None), ('holm', 'bark_willow_02', (.62, .60, .56)), ('birch', 'birch_bark', None), ('fruit', 'sakura_bark', None),
        ('olive', 'bark_willow_02', (.92, .92, .88)), ('pine', 'pine_bark', None), ('cypress', 'japanese_cedar_bark', None), ('palm', 'palm_tree_bark', (.66, .57, .46)))}
    F = M['leaf_tree']; M['leaf'] = {'oak': F['oak'][0], 'birch': F['birch'][0], 'olive': F['olive'][0], 'fruit': F['fruit'][0], 'hedge': F['privet'][0]}      # shrubs, hedges, flower beds, pots
    M['foliage'] = [F['privet'][0]] * 3
    M['bark_world'] = {'oak': M['bark_tree']['oak']}
    M['orange_fruit'] = flat('Orange_Fruit', (.88, .30, .02), .45)
    M['petal'] = [flat(f'Petal_{n}', c, .7) for n, c in (('White', (.85, .84, .80)), ('Pink', (.78, .24, .42)), ('Violet', (.33, .15, .55)), ('Yellow', (.85, .60, .05)), ('Red', (.62, .03, .04)))]
    M['hedge_core'] = flat('Hedge_Core', (.018, .040, .010), .9)
    M['trim_white'] = flat('Trim_White', (.82, .82, .79), .45)
    M['stem'] = flat('Stem_Green', (.10, .22, .05), .8)
    M['straw'] = pbr('Straw', 'thatch_roof_angled', tint=(1.35, 1.15, .72), uv=1.6)
    M['wool'] = flat('Wool', (.70, .66, .58), .95)
    M['hide'] = flat('Hide_Black', (.03, .028, .026), .8)
    # ---- ground (8 m composed textures, scripts/world_textures.py)
    for k, tex in (('lawn', 'pave_lawn'), ('sand', 'pave_sand'), ('wetsand', 'pave_wet'), ('gravel', 'pave_gravel'), ('road', 'pave_road'), ('crop', 'pave_soil'), ('yard', 'pave_concrete'), ('plaza', 'pave_plaza'), ('cobble', 'pave_cobble')):
        M['g_' + k] = pbr(f'Ground_{k.capitalize()}', tex, tint={'sand': (.92, .95, 1.0)}.get(k), uv=8.0)
    M['g_path'] = pbr('Ground_Path', 'stone_pathway', tint=(1.05, 1.02, .98), uv=2.6)
    M['g_drive'] = pbr('Ground_Drive', 'concrete_pavement', tint=(1.0, .98, .95), uv=3.0)
    # ---- water
    M['sea'] = flat('Sea_Water', (.035, .17, .20), .05, .0)
    M['pool_water'] = flat('Pool_Water', (.10, .52, .60), .03, 0)
    M['foam'] = flat('Foam', (.85, .88, .88), .7)
    M['pool_tile'] = flat('Pool_Tile', (.55, .78, .80), .35)
    nor = os.path.join(os.path.dirname(GEN), 'water_nor.jpg')
    if os.path.exists(nor):
        import bpy
        for k, s in (('sea', 9.0), ('pool_water', 2.5)):
            nt = M[k].node_tree; bs = nt.nodes['Principled BSDF']
            im = nt.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.get('water_nor.jpg') or bpy.data.images.load(nor); im.image.colorspace_settings.name = 'Non-Color'
            nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = .7
            nt.links.new(im.outputs['Color'], nm.inputs['Color']); nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
            UV_SCALE[M[k].name] = s
    return M
