"""Materials. Built so the glTF exporter maps them cleanly:
image -> (Mix multiply constant tint) -> Base Color, roughness image, normal map."""
import bpy, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, 'textures')

# meters covered by one UV unit, per material (used by the GN UV pass)
UV_SCALE = {}


def _img(path, non_color=False):
    name = os.path.basename(path)
    im = bpy.data.images.get(name) or bpy.data.images.load(path)
    if non_color:
        im.colorspace_settings.name = 'Non-Color'
    return im


def pbr(name, tex, tint=None, uv=2.0, rough_mul=None, metal=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); out.location = (600, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled'); bs.location = (300, 0)
    nt.links.new(bs.outputs[0], out.inputs[0])
    d = nt.nodes.new('ShaderNodeTexImage'); d.image = _img(os.path.join(TEX, f'{tex}_diff.jpg')); d.location = (-500, 300)
    col = d.outputs['Color']
    if tint:
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.location = (-150, 300)
        mx.inputs['Factor'].default_value = 1.0
        nt.links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (*tint, 1.0)
        col = mx.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    rp = os.path.join(TEX, f'{tex}_rough.jpg')
    if os.path.exists(rp):
        r = nt.nodes.new('ShaderNodeTexImage'); r.image = _img(rp, True); r.location = (-500, 0)
        nt.links.new(r.outputs['Color'], bs.inputs['Roughness'])
    np_ = os.path.join(TEX, f'{tex}_nor.jpg')
    if os.path.exists(np_):
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = _img(np_, True); n.location = (-500, -300)
        nm = nt.nodes.new('ShaderNodeNormalMap'); nm.location = (-150, -300)
        nt.links.new(n.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Metallic'].default_value = metal
    UV_SCALE[name] = uv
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
    ]
    M['medianera'] = pbr('Medianera', 'plastered_wall_02', tint=(0.82, 0.78, 0.72), uv=2.5)
    M['granite'] = pbr('Granite_Plinth', 'granite_wall', uv=1.5)
    M['stone'] = pbr('Stone_Trim', 'large_sandstone_blocks', tint=(1.0, 0.97, 0.9), uv=1.2)
    M['cornice'] = pbr('Cornice_White', 'beige_wall_001', tint=(1.1, 1.08, 1.02), uv=2.0)
    M['roof_tile'] = pbr('Roof_Tiles', 'clay_roof_tiles', uv=2.0)
    M['roof_tile2'] = pbr('Roof_Tiles_Old', 'clay_roof_tiles_02', uv=2.0)
    M['roof_flat'] = pbr('Roof_Flat', 'terracotta_floor_tiles', tint=(1.0, 0.9, 0.85), uv=1.6)
    M['concrete'] = pbr('Concrete', 'concrete_floor_02', tint=(0.9, 0.88, 0.85), uv=3.0)
    M['paving'] = pbr('Paving', 'granite_tile', tint=(1.15, 1.12, 1.08), uv=2.4)
    M['asphalt_tex'] = pbr('Asphalt', 'asphalt_02', tint=(0.32, 0.32, 0.34), uv=4.0)
    M['shutter'] = pbr('Metal_Shutter', 'painted_metal_shutter', tint=(0.62, 0.64, 0.66), uv=0.8, metal=0.5)
    M['garage'] = pbr('Garage_Door', 'painted_metal_shutter', tint=(0.55, 0.6, 0.55), uv=0.8, metal=0.4)
    M['wood_door'] = pbr('Wood_Door', 'brown_planks_03', tint=(0.55, 0.35, 0.22), uv=1.2)
    M['glass'] = flat('Glass', (0.05, 0.07, 0.08), rough=0.04, metal=0.6)
    M['shop_glass'] = flat('Glass_Shop', (0.09, 0.11, 0.12), rough=0.02, metal=0.5)
    M['frame'] = [flat('Frame_White', (0.85, 0.85, 0.83), 0.35),
                  flat('Frame_Brown', (0.23, 0.14, 0.08), 0.45),
                  flat('Frame_Green', (0.08, 0.2, 0.12), 0.45)]
    M['blind'] = [flat('Blind_Beige', (0.75, 0.7, 0.6), 0.5),
                  flat('Blind_White', (0.86, 0.86, 0.84), 0.45),
                  flat('Blind_Green', (0.12, 0.28, 0.16), 0.5)]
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
    M['sidewalk'] = pbr('Sidewalk_Tiles', 'concrete_tiles', tint=(0.95, 0.95, 0.97), uv=2.4)
    M['setts'] = pbr('Granite_Setts', 'square_cobblestone', tint=(0.95, 0.95, 0.97), uv=1.4)
    M['grass'] = pbr('Grass', 'leafy_grass', uv=3.0)
    M['dirt'] = pbr('Ground_Dirt', 'park_dirt', tint=(0.85, 0.8, 0.75), uv=4.0)
    M['paint'] = flat('Road_Paint', (0.78, 0.78, 0.76), 0.65)
    M['iron_grate'] = flat('Iron_Grate', (0.05, 0.05, 0.05), 0.55, 0.7)
    M['bollard'] = flat('Cast_Iron', (0.03, 0.028, 0.026), 0.5, 0.7)
    M['bench_wood'] = pbr('Bench_Wood', 'brown_planks_03', uv=1.0)
    M['bin'] = flat('Bin_Green', (0.06, 0.16, 0.1), 0.5, 0.4)
    M['fountain'] = flat('Fountain_Green', (0.05, 0.18, 0.12), 0.45, 0.6)
    M['bark'] = pbr('Bark', 'brown_planks_03', tint=(0.55, 0.5, 0.45), uv=0.8)
    M['leaves'] = pbr('Leaves', 'leafy_grass', tint=(0.45, 0.75, 0.3), uv=1.5)
    M['context'] = pbr('Context_Plaster', 'beige_wall_001', tint=(0.95, 0.94, 0.92), uv=3.0)
    M['context_roof'] = pbr('Context_Roof', 'concrete_floor_02', tint=(0.75, 0.74, 0.72), uv=4.0)
    stripes_image('awning_green', (0.08, 0.32, 0.15), (0.92, 0.9, 0.85))
    stripes_image('awning_orange', (0.85, 0.42, 0.08), (0.92, 0.9, 0.85))
    stripes_image('awning_brown', (0.45, 0.25, 0.12), (0.85, 0.75, 0.55))
    M['awning'] = [pbr('Awning_Green', 'awning_green', uv=1.2),
                   pbr('Awning_Orange', 'awning_orange', uv=1.2),
                   pbr('Awning_Brown', 'awning_brown', uv=1.2)]
    return M
