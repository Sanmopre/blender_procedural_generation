"""Materials. Built so the glTF exporter maps them cleanly:
image -> (Mix multiply constant tint) -> Base Color, roughness image, normal map."""
import bpy, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, 'textures')
LOW = os.path.join(TEX, '1k')
GEN = os.path.join(TEX, 'generated')
# texture budget: colour maps at 2k only on large surfaces (walls, roofs, streets); everything else and all
# roughness / normal maps use the 1k copies made by scripts/make_textures.py
BIG = {'beige_wall_001', 'plastered_wall_02', 'large_red_bricks', 'brick_wall_02', 'clay_roof_tiles',
       'clay_roof_tiles_02', 'terracotta_floor_tiles', 'concrete_floor_02', 'asphalt_02', 'concrete_tiles',
       'square_cobblestone', 'painted_plaster_wall', 'red_plaster_weathered', 'red_brick_03', 'square_tiled_wall',
       'yellow_stone_wall', 'rustic_stone_wall', 'factory_brick', 'exterior_wall_cladding_03', 'white_stucco', 'slate_clean',
       'clay_roof_tiles_03', 'patterned_terracotta_tiling', 'grey_plaster_02'}


def _tex(tex, key):
    """path of a texture map honouring the budget"""
    full = os.path.join(TEX, f'{tex}_{key}.jpg')
    if tex.startswith('pave_'):              # 8 m composed pavements (scripts/paving_textures.py): every map at 4k
        return full
    low = os.path.join(LOW, f'{tex}_{key}.jpg')
    if key == 'diff' and tex in BIG:
        return full
    return low if os.path.exists(low) else full

# meters covered by one UV unit, per material (used by the GN UV pass)
UV_SCALE = {}
CLASSIC = {}                                 # the ones used by the older node kits (props_kits.py)


def _img(path, non_color=False):
    name = os.path.basename(path)
    im = bpy.data.images.get(name) or bpy.data.images.load(path)
    if non_color:
        im.colorspace_settings.name = 'Non-Color'
    return im


def _brightened(path, tint):
    """the picture times a tint with a part over 1, as a file. A glTF base colour factor ends at 1, and the exporter leaves out
    the whole tint when a part of it is higher: such materials would come out darker and in another colour than in Blender"""
    out = os.path.join(GEN, 'tinted', '{}_{}.jpg'.format(os.path.splitext(os.path.basename(path))[0], '_'.join(f'{round(t * 100)}' for t in tint)))
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im = bpy.data.images.load(path)
        px = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(px)      # sRGB values, as in the file
        c = px.reshape(-1, 4)[:, :3]
        lin = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4) * np.array(tint, np.float32)
        lin = np.clip(lin, 0, 1)
        px.reshape(-1, 4)[:, :3] = np.where(lin <= .0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - .055)
        im.pixels.foreach_set(px)
        im.filepath_raw = out; im.file_format = 'JPEG'
        im.save(quality=95)
        bpy.data.images.remove(im)
    return out


def pbr(name, tex, tint=None, uv=2.0, rough_mul=None, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (600, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (300, 0)
    nt.links.new(bs.outputs[0], out.inputs[0])
    path = _tex(tex, 'diff')
    if tint and max(tint) > 1:
        path, tint = _brightened(path, tint), None
    d = nt.nodes.new('ShaderNodeTexImage'); d.image = _img(path); d.location = (-500, 300)
    col = d.outputs['Color']
    if tint:
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (-150, 300)
        mx.inputs['Factor'].default_value = 1.0
        nt.links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (*tint, 1.0)
        col = mx.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    rp = _tex(tex, 'rough')
    if os.path.exists(rp):
        r = nt.nodes.new('ShaderNodeTexImage'); r.image = _img(rp, True); r.location = (-500, 0)
        nt.links.new(r.outputs['Color'], bs.inputs['Roughness'])
    np_ = _tex(tex, 'nor')
    if os.path.exists(np_):
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = _img(np_, True); n.location = (-500, -300)
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-150, -300)
        nt.links.new(n.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Metallic'].default_value = metal
    UV_SCALE[name] = uv
    return m


def cutout(name, path, rough=0.6, double=True, clip=True, spec=0.35, tint=None):
    """image with alpha -> base colour + alpha clip (exported as glTF alphaMode MASK, cutoff 0.5)"""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (600, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (300, 0)
    nt.links.new(bs.outputs[0], out.inputs[0])
    d = nt.nodes.new('ShaderNodeTexImage'); d.image = _img(path); d.location = (-500, 200)
    col = d.outputs['Color']
    if tint:
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (-150, 250)
        mx.inputs['Factor'].default_value = 1.0
        nt.links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (*tint, 1.0)
        col = mx.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    if clip:
        r = nt.nodes.new('ShaderNodeMath'); r.operation = 'ROUND'; r.location = (-150, 0)
        nt.links.new(d.outputs['Alpha'], r.inputs[0])
        nt.links.new(r.outputs[0], bs.inputs['Alpha'])
    bs.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in bs.inputs:
        bs.inputs['Specular IOR Level'].default_value = spec
    m.use_backface_culling = not double
    UV_SCALE[name] = 1.0
    return m


def picture(name, path, rough=0.05, emit=0.0, spec=0.6):
    """image shown once over a pane (uses the kit's own UVs, see 'kuv' in main_tree.uv_group): opaque, glossy
    like the glass in front of it, optionally lit from inside"""
    m = cutout(name, path, rough=rough, double=True, clip=False, spec=spec)
    if emit:
        bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        im = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
        m.node_tree.links.new(im.outputs['Color'], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = emit
    return m


def decal(name, path, rough=0.9, tint=None):
    """blended decal (glTF alphaMode BLEND): stains, grime, puddles"""
    m = cutout(name, path, rough=rough, double=False, clip=False, spec=0.3, tint=tint)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    im = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
    m.node_tree.links.new(im.outputs['Alpha'], bs.inputs['Alpha'])
    m.surface_render_method = 'BLENDED'
    return m


def flat(name, color, rough=0.5, metal=0.0, uv=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value = (*color, 1.0)
    bs.inputs['Roughness'].default_value = rough
    bs.inputs['Metallic'].default_value = metal
    m.diffuse_color = (*color, 1.0)
    UV_SCALE[name] = uv
    return m


def stripes_image(name, c1, c2, n=8):
    path = os.path.join(TEX, f'{name}_diff.jpg')
    if not os.path.exists(path):
        w, h = 256, 16
        im = bpy.data.images.new(name, w, h)
        px = []
        for y in range(h):
            for x in range(w):
                c = c1 if (x * n // w) % 2 == 0 else c2
                px += [c[0], c[1], c[2], 1.0]
        im.pixels = px
        im.filepath_raw = path
        im.file_format = 'JPEG'
        im.save()
    return name


def build():
    M = {}
    # wall materials, index = style wall_mat
    M['wall'] = [
        pbr('Plaster_White', 'beige_wall_001', tint=(1.05, 1.05, 1.02), uv=3.0),
        pbr('Plaster_Cream', 'beige_wall_001', tint=(1.0, 0.9, 0.74), uv=3.0),
        pbr('Plaster_Ochre', 'beige_wall_001', tint=(1.0, 0.8, 0.52), uv=3.0),
        pbr('Plaster_Salmon', 'plastered_wall_02', tint=(1.0, 0.78, 0.68), uv=3.0),
        pbr('Brick_Red', 'large_red_bricks', uv=1.6),
        pbr('Brick_Madrid', 'brick_wall_02', tint=(1.0, 0.85, 0.75), uv=1.5),
        pbr('Plaster_Almagra', 'red_plaster_weathered', tint=(1.0, 0.92, 0.88), uv=3.2),
        pbr('Plaster_Lime', 'painted_plaster_wall', tint=(1.1, 1.08, 1.02), uv=2.6),
        pbr('Plaster_Albero', 'painted_plaster_wall', tint=(1.12, 0.86, 0.50), uv=2.6),
        pbr('Plaster_Blue', 'painted_plaster_wall', tint=(0.66, 0.82, 0.95), uv=2.6),
        pbr('Brick_Old', 'red_brick_03', tint=(1.1, 0.95, 0.88), uv=1.4),
        pbr('Mosaic_Tile', 'square_tiled_wall', tint=(1.05, 1.0, 0.95), uv=1.6),
    ]
    # dado (zocalo) of the ground floor, index = style 'dado'
    M['dado'] = [pbr('Granite_Plinth', 'granite_wall', uv=1.5)] + \
        [pbr(f'Azulejo_{i}', f'azulejo_{i}', uv=0.56) for i in range(3)] + \
        [pbr('Limestone_Plinth', 'marble_01', uv=1.8), pbr('Granite_Polished', 'granite_tile_03', tint=(0.8, 0.8, 0.82), uv=1.8)]
    M['medianera'] = pbr('Medianera', 'grey_plaster_02', tint=(1.75, 1.62, 1.42), uv=4.5)
    M['granite'] = M['dado'][0]
    M['stone'] = pbr('Stone_Trim', 'marble_01', tint=(0.98, 0.90, 0.76), uv=2.2)
    M['cornice'] = pbr('Cornice_White', 'beige_wall_001', tint=(1.1, 1.08, 1.02), uv=2.0)
    M['roof_tile'] = pbr('Roof_Tiles', 'clay_roof_tiles', uv=2.0)
    M['roof_tile2'] = pbr('Roof_Tiles_Old', 'clay_roof_tiles_02', uv=2.0)
    M['roof_flat'] = pbr('Roof_Flat', 'terracotta_floor_tiles', tint=(1.45, 1.38, 1.25), uv=1.6)
    M['roof_tile3'] = pbr('Roof_Tiles_Flat', 'clay_roof_tiles_03', uv=2.2)
    M['roof_terrace'] = pbr('Roof_Terrace_Pattern', 'patterned_terracotta_tiling', uv=1.8)
    M['concrete'] = pbr('Concrete', 'concrete_floor_02', tint=(0.9, 0.88, 0.85), uv=3.0)
    M['paving'] = pbr('Paving', 'granite_tile', tint=(1.15, 1.12, 1.08), uv=2.4)
    M['asphalt_tex'] = pbr('Asphalt', 'asphalt_02', tint=(0.32, 0.32, 0.34), uv=4.0)
    M['shutter'] = pbr('Metal_Shutter', 'painted_metal_shutter', tint=(0.62, 0.64, 0.66), uv=0.8, metal=0.5)
    M['garage'] = pbr('Garage_Door', 'painted_metal_shutter', tint=(0.55, 0.6, 0.55), uv=0.8, metal=0.4)
    M['wood_door'] = pbr('Wood_Door', 'wood_table_001', tint=(1.25, 1.1, 1.0), uv=1.3)
    M['rafter'] = pbr('Rafter_Wood', 'fine_grained_wood', tint=(1.5, 1.25, 1.0), uv=0.8)
    M['glass'] = flat('Glass', (0.05, 0.07, 0.08), rough=0.04, metal=0.6)
    M['shop_glass'] = flat('Glass_Shop', (0.09, 0.11, 0.12), rough=0.02, metal=0.5)
    M['frame'] = [flat('Frame_White', (0.85, 0.85, 0.83), 0.35),
                  pbr('Frame_Wood', 'fine_grained_wood', tint=(2.1, 1.7, 1.35), uv=0.9),
                  flat('Frame_Green', (0.05, 0.17, 0.09), 0.42),
                  flat('Frame_Anthracite', (0.07, 0.075, 0.085), 0.4, 0.3),
                  flat('Frame_Blue', (0.10, 0.19, 0.30), 0.45)]
    M['blind'] = [flat('Blind_Beige', (0.75, 0.7, 0.6), 0.5),
                  flat('Blind_White', (0.86, 0.86, 0.84), 0.45),
                  flat('Blind_Green', (0.12, 0.28, 0.16), 0.5)]
    M['pane'] = [picture(f'Window_Interior_{i}', os.path.join(GEN, f'pane_{i}.jpg')) for i in range(8)]
    M['display'] = [picture(f'Shop_Display_{i}', os.path.join(GEN, f'display_{i}.jpg'), emit=0.35) for i in range(6)]
    M['grime_sill'] = decal('Grime_Sill', os.path.join(GEN, 'grime_sill.png'))
    M['grime_base'] = decal('Grime_Base', os.path.join(GEN, 'grime_base.png'))
    M['geranium'] = cutout('Geranium', os.path.join(GEN, 'geranium.png'))
    M['clay'] = flat('Clay_Pot', (0.50, 0.20, 0.10), 0.8)
    M['soil'] = flat('Soil', (0.05, 0.035, 0.025), 0.95)
    M['brass'] = flat('Brass', (0.62, 0.42, 0.14), 0.3, 1.0)
    M['rail_glass'] = flat('Glass_Rail', (0.42, 0.55, 0.54), rough=0.04)
    M['rail_glass'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.32
    M['rail_glass'].surface_render_method = 'BLENDED'
    M['solar'] = flat('Solar_Cell', (0.012, 0.02, 0.06), 0.12, 0.4)
    M['cloth'] = [flat('Cloth_White', (0.82, 0.82, 0.80), 0.9), flat('Cloth_Blue', (0.10, 0.20, 0.42), 0.9),
                  flat('Cloth_Red', (0.52, 0.07, 0.07), 0.9), flat('Cloth_Yellow', (0.80, 0.55, 0.08), 0.9),
                  flat('Cloth_Teal', (0.06, 0.32, 0.30), 0.9), flat('Cloth_Green', (0.02, 0.27, 0.10), 0.9)]
    M['sail'] = [flat('Sail_Cream', (0.82, 0.76, 0.62), 0.9), flat('Sail_White', (0.86, 0.85, 0.82), 0.9),
                 flat('Sail_Ochre', (0.74, 0.46, 0.16), 0.9)]
    M['cross'] = flat('Pharmacy_Cross', (0.02, 0.5, 0.14), 0.3)
    _e = M['cross'].node_tree.nodes['Principled BSDF']
    _e.inputs['Emission Color'].default_value = (0.03, 1.0, 0.28, 1.0); _e.inputs['Emission Strength'].default_value = 2.5
    M['bulb'] = flat('Bulb_Lamp_Glass', (1.0, 0.85, 0.6), 0.2)
    _e = M['bulb'].node_tree.nodes['Principled BSDF']
    _e.inputs['Emission Color'].default_value = (1.0, 0.72, 0.38, 1.0); _e.inputs['Emission Strength'].default_value = 1.5
    M['iron'] = flat('Iron_Black', (0.025, 0.025, 0.028), 0.45, 0.8)
    M['alu_dark'] = flat('Alu_Dark', (0.12, 0.12, 0.13), 0.35, 0.7)
    M['ac'] = flat('AC_White', (0.8, 0.8, 0.78), 0.4)
    M['ac_dark'] = flat('AC_Grille', (0.1, 0.1, 0.1), 0.6, 0.3)
    M['tank'] = flat('Water_Tank', (0.65, 0.66, 0.68), 0.35, 0.6)
    M['letters'] = flat('Sign_Letters', (0.92, 0.9, 0.82), 0.35)
    M['pipe'] = flat('Zinc_Pipe', (0.45, 0.46, 0.47), 0.4, 0.8)
    M['gas'] = flat('Gas_Pipe_Yellow', (0.78, 0.55, 0.05), 0.45, 0.3)
    M['cable'] = flat('Cable_Black', (0.012, 0.012, 0.012), 0.6)
    M['jbox'] = flat('Junction_Box', (0.55, 0.55, 0.52), 0.55)
    M['lamp_glass'] = flat('Lamp_Glass', (0.9, 0.8, 0.55), 0.1)
    M['lamp_glass'].node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value = (1.0, 0.75, 0.4, 1.0)
    M['lamp_glass'].node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value = 0.6
    M['soffit'] = flat('Eave_Soffit', (0.82, 0.8, 0.76), 0.8)
    M['sign'] = [flat('Sign_Red', (0.55, 0.06, 0.05), 0.4),
                 flat('Sign_Green', (0.05, 0.3, 0.15), 0.4),
                 flat('Sign_Blue', (0.05, 0.12, 0.35), 0.4)]
    # ---- streets / terrain (site tree)
    M['road_asphalt'] = pbr('Road_Asphalt', 'asphalt_02', tint=(0.36, 0.36, 0.37), uv=5.0)
    M['road_patch'] = pbr('Road_Patch', 'worn_asphalt', tint=(0.5, 0.52, 0.56), uv=3.0)
    M['road_gutter'] = pbr('Road_Gutter', 'asphalt_04', tint=(0.72, 0.71, 0.69), uv=1.5)
    M['road_curb'] = pbr('Road_Curb', 'granite_tile', tint=(1.0, 1.0, 1.0), uv=0.9)
    M['sidewalk'] = pbr('Pave_Tiles', 'pave_tiles', uv=8.0)
    # composed 8 m pavements, no visible repetition (scripts/paving_textures.py)
    M['setts'] = pbr('Pave_Fan_Setts', 'pave_fan', uv=8.0)
    M['slabs'] = pbr('Pave_Slabs', 'pave_slabs', uv=8.0)
    M['mosaic'] = pbr('Pave_Mosaic', 'pave_mosaic', uv=8.0)
    M['brickpave'] = pbr('Pave_Brick', 'pave_brick', uv=8.0)
    M['stain'] = [decal(f'Ground_Stain_{i}', os.path.join(GEN, f'stain_{i}.png'), rough=r) for i, r in enumerate((0.55, 0.8, 0.95))]
    M['leaves'] = cutout('Fallen_Leaves', os.path.join(GEN, 'leaves.png'), rough=0.85)
    M['bronze'] = flat('Bronze', (0.16, 0.12, 0.07), 0.42, 0.9)
    M['water'] = flat('Fountain_Water', (0.05, 0.12, 0.13), 0.03, 0.2)
    M['grass'] = pbr('Grass', 'leafy_grass', uv=3.0)
    M['dirt'] = pbr('Ground_Dirt', 'park_dirt', tint=(0.85, 0.8, 0.75), uv=4.0)
    M['paint'] = flat('Road_Paint', (0.78, 0.78, 0.76), 0.65)
    M['iron_grate'] = flat('Iron_Grate', (0.05, 0.05, 0.05), 0.55, 0.7)
    M['bollard'] = flat('Cast_Iron', (0.03, 0.028, 0.026), 0.5, 0.7)
    M['bench_wood'] = pbr('Bench_Wood', 'brown_planks_03', uv=1.0)
    M['bin'] = flat('Bin_Green', (0.06, 0.16, 0.1), 0.5, 0.4)
    M['fountain'] = flat('Fountain_Green', (0.05, 0.18, 0.12), 0.45, 0.6)
    # ---- street props (blender/props_kits.py)
    M['bark_sp'] = [pbr('Bark_Plane', 'bark_platanus', uv=1.0), pbr('Bark_Sophora', 'tree_bark_03', tint=(0.85, 0.82, 0.78), uv=1.0),
                    pbr('Bark_Privet', 'chinese_hackberry_bark', uv=1.0)]
    M['foliage'] = [cutout(f'Foliage_{n}', os.path.join(GEN, f'foliage_{f}.png'), tint=tn) for n, f, tn in
                    (('Plane', 'plane', (0.9, 1.0, 0.85)), ('Sophora', 'sophora', (0.78, 0.98, 0.7)),
                     ('Privet', 'privet', (1.0, 1.0, 1.0)))]
    M['igloo'] = [flat('Igloo_Glass_Green', (0.08, 0.3, 0.12), 0.45), flat('Igloo_Paper_Blue', (0.04, 0.16, 0.45), 0.45)]
    M['cont_base'] = flat('Container_Base', (0.12, 0.12, 0.12), 0.7)
    M['cont_hole'] = flat('Container_Opening', (0.01, 0.01, 0.01), 0.9)
    M['cont_body'] = flat('Container_Body', (0.045, 0.06, 0.05), 0.55)
    M['cont_lid'] = [flat('Lid_Yellow', (0.85, 0.62, 0.03), 0.45), flat('Lid_Brown', (0.32, 0.17, 0.06), 0.5),
                     flat('Lid_Grey', (0.3, 0.33, 0.31), 0.5)]
    M['cont_label'] = [flat('Label_Yellow', (0.9, 0.7, 0.05), 0.5), flat('Label_Brown', (0.45, 0.25, 0.08), 0.5),
                       flat('Label_Grey', (0.55, 0.57, 0.55), 0.5)]
    M['rubber'] = flat('Rubber', (0.02, 0.02, 0.02), 0.85)
    M['steel'] = flat('Galvanised_Steel', (0.56, 0.57, 0.58), 0.38, 0.9)
    M['sign_face'] = [cutout('Sign_S13', os.path.join(GEN, 'sign_s13.png'), rough=0.35, double=False, clip=False),
                      cutout('Sign_R308', os.path.join(GEN, 'sign_r308.png'), rough=0.35, double=False)]
    M['sign_back'] = flat('Sign_Back', (0.5, 0.51, 0.52), 0.45, 0.8)
    M['meter'] = flat('Parking_Meter', (0.16, 0.18, 0.21), 0.45, 0.4)
    M['meter_top'] = flat('Parking_Meter_Top', (0.05, 0.24, 0.55), 0.4)
    M['context'] = pbr('Context_Plaster', 'beige_wall_001', tint=(0.95, 0.94, 0.92), uv=3.0)
    M['context_roof'] = pbr('Context_Roof', 'concrete_floor_02', tint=(0.75, 0.74, 0.72), uv=4.0)
    # woven acrylic canvas (diff / rough / normal) generated by scripts/make_textures.py
    M['awning'] = [pbr(f'Awning_{c.capitalize()}', f'awning2_{c}', uv=1.2)
                   for c in ('green', 'orange', 'brown', 'blue', 'red', 'terracotta')]
    import world_materials
    CLASSIC.update(UV_SCALE)
    return world_materials.extend(M, pbr, flat, picture, cutout, decal, GEN, UV_SCALE)
