"""Materials. Built so the glTF exporter maps them cleanly:
image -> (Mix multiply constant tint) -> Base Color, roughness image, normal map."""

from __future__ import annotations

from typing import Any
from collections.abc import Callable

import bpy, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, 'textures')
LOW = os.path.join(TEX, '1k')
GEN = os.path.join(TEX, 'generated')
# texture budget: colour maps at 2k only on large surfaces (walls, roofs, streets); everything else and all
# roughness / normal maps use the 1k copies made by scripts/make_textures.py
BIG = {
    'beige_wall_001',
    'plastered_wall_02',
    'large_red_bricks',
    'brick_wall_02',
    'clay_roof_tiles',
    'clay_roof_tiles_02',
    'terracotta_floor_tiles',
    'concrete_floor_02',
    'asphalt_02',
    'concrete_tiles',
    'square_cobblestone',
    'painted_plaster_wall',
    'red_plaster_weathered',
    'red_brick_03',
    'square_tiled_wall',
    'yellow_stone_wall',
    'rustic_stone_wall',
    'factory_brick',
    'exterior_wall_cladding_03',
    'white_stucco',
    'slate_clean',
    'clay_roof_tiles_03',
    'patterned_terracotta_tiling',
    'grey_plaster_02',
}


def _tex(tex: str, key: str) -> str:
    """path of a texture map honouring the budget"""
    full = os.path.join(TEX, f'{tex}_{key}.jpg')
    if tex.startswith(
        ('pave_', 'aged_', 'detail_')
    ):  # composed pavements and walls (paving_textures.py, detail_textures.py): as made
        return full
    low = os.path.join(LOW, f'{tex}_{key}.jpg')
    if key == 'diff' and tex in BIG:
        return full
    return low if os.path.exists(low) else full


# meters covered by one UV unit, per material (used by the GN UV pass)
UV_SCALE: dict = {}
AGED = {
    f[:-9] for f in (os.listdir(TEX) if os.path.isdir(TEX) else []) if f.startswith('aged_') and f.endswith('_diff.jpg')
}
CLASSIC: dict = {}  # the ones used by the older node kits (props_kits.py)


def _img(path: str, non_color: bool = False) -> Any:
    name = os.path.basename(path)
    im = bpy.data.images.get(name) or bpy.data.images.load(path)
    if non_color:
        im.colorspace_settings.name = 'Non-Color'
    return im


def _changed(path: str, out: str, change: Callable) -> str:
    """a picture with its pixels (n x 4, as in the file) changed in place, kept as a file"""
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im = bpy.data.images.load(path)
        px = np.empty(len(im.pixels), np.float32)
        im.pixels.foreach_get(px)  # sRGB values, as in the file
        change(px.reshape(-1, 4))
        im.pixels.foreach_set(px)
        im.filepath_raw = out
        im.file_format = 'JPEG'
        im.save(quality=95)
        bpy.data.images.remove(im)
    return out


def _brightened(path: str, tint: tuple[float, ...]) -> str:
    """the picture times a tint with a part over 1, as a file. A glTF base colour factor ends at 1, and the exporter leaves out
    the whole tint when a part of it is higher: such materials would come out darker and in another colour than in Blender"""
    out = os.path.join(
        GEN,
        'tinted',
        '{}_{}.jpg'.format(os.path.splitext(os.path.basename(path))[0], '_'.join(f'{round(t * 100)}' for t in tint)),
    )

    def change(px):
        c = px[:, :3]
        lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4) * np.array(tint, np.float32)
        lin = np.clip(lin, 0, 1)
        px[:, :3] = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)

    return _changed(path, out, change)


def _roughened(path: str, rough: float) -> str:
    """roughness of a detail surface, drawn around .5, moved to the one of the material"""

    def change(px):
        px[:, :3] = np.clip(rough + (px[:, :3] - 0.5) * min(1, 2.2 * min(rough, 1.05 - rough)), 0.02, 1)

    return _changed(
        path,
        os.path.join(GEN, 'tinted', f'{os.path.splitext(os.path.basename(path))[0]}_{round(rough * 100)}.jpg'),
        change,
    )


def pbr(
    name: str,
    tex: str,
    tint: tuple[float, ...] | None = None,
    uv: float = 2.0,
    rough: float | None = None,
    metal: float = 0.0,
    pale: tuple[float, ...] | None = None,
) -> bpy.types.Material:
    """a material from the pictures of a scan: colour, bumps and roughness; uv: metres that the picture covers; pale: the picture
    is multiplied by this first, as a file that many tints share"""
    if f'aged_{tex}' in AGED:  # walls: a 3 x 3 picture of the scan with stains, repairs and cracks
        tex, uv = f'aged_{tex}', uv * 3
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (600, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.location = (300, 0)
    nt.links.new(bs.outputs[0], out.inputs[0])
    path = _tex(tex, 'diff')
    if pale:
        path = _brightened(path, pale)
    if tint and max(tint) > 1:
        path, tint = _brightened(path, tint), None
    d = nt.nodes.new('ShaderNodeTexImage')
    d.image = _img(path)
    d.location = (-500, 300)
    col = d.outputs['Color']
    if tint:
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = 'MULTIPLY'
        mx.location = (-150, 300)
        mx.inputs['Factor'].default_value = 1.0
        nt.links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (*tint, 1.0)
        col = mx.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    rp = _tex(tex, 'rough')
    if os.path.exists(rp):
        rp = _roughened(rp, rough) if rough is not None else rp
        r = nt.nodes.new('ShaderNodeTexImage')
        r.image = _img(rp, True)
        r.location = (-500, 0)
        nt.links.new(r.outputs['Color'], bs.inputs['Roughness'])
    np_ = _tex(tex, 'nor')
    if os.path.exists(np_):
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = _img(np_, True)
        n.location = (-500, -300)
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.location = (-150, -300)
        nt.links.new(n.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Metallic'].default_value = metal
    UV_SCALE[name] = uv
    return m


# roofs seen from above: picture, metres it covers, name (blender/surfaces.py goes by it), metal
ROOF_COVERS = {
    'clay_tile': ('clay_roof_tiles_02', 2.0, 'Roof_Tiles_Seen', 0.0),
    'slate': ('slate_clean', 2.4, 'Roof_Slate_Seen', 0.0),
    'metal_sheet': ('corrugated_iron_02', 2.2, 'Roof_Metal_Seen', 0.3),
    'gravel': ('gravel_floor_02', 2.4, 'Roof_Gravel_Seen', 0.0),
    'red_terrace': ('terracotta_floor_tiles', 1.6, 'Roof_Terrace_Seen', 0.0),
    'concrete': ('concrete_floor_02', 3.0, 'Roof_Flat_Seen', 0.0),  # and everything else
}

PALE = 0.5  # how bright their pictures are on the whole, before the colour of the roof


def painted_roofs(rows: list[list[str]]) -> list[bpy.types.Material]:
    """[cover, #rrggbb] -> a material each whose picture has that colour on the whole"""
    out, means = [], {}

    def linear(c):
        return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)

    for cover, colour in rows:
        tex, uv, name, metal = ROOF_COVERS.get(cover, ROOF_COVERS['concrete'])
        if tex not in means:
            im = _img(_tex(tex, 'diff'))
            px = np.empty(len(im.pixels), np.float32)
            im.pixels.foreach_get(px)
            means[tex] = linear(px.reshape(-1, 4)[::7, :3].astype(float)).mean(0)
        want = linear(np.array([int(colour[k : k + 2], 16) for k in (1, 3, 5)]) / 255)
        pale = tuple(round(float(PALE / max(v, 0.01)), 2) for v in means[tex])
        tint = tuple(round(min(float(v) / PALE, 1.0), 3) for v in want)
        out.append(pbr(f'{name}_{colour[1:]}', tex, tint=tint, uv=uv, metal=metal, pale=pale))
    return out


def cutout(
    name: str,
    path: str,
    rough: float = 0.6,
    double: bool = True,
    clip: bool = True,
    spec: float = 0.35,
    tint: tuple[float, ...] | None = None,
    normal: str | None = None,
) -> bpy.types.Material:
    """image with alpha -> base colour + alpha clip (exported as glTF alphaMode MASK, cutoff 0.5)"""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    out.location = (600, 0)
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    bs.location = (300, 0)
    nt.links.new(bs.outputs[0], out.inputs[0])
    d = nt.nodes.new('ShaderNodeTexImage')
    d.image = _img(path)
    d.location = (-500, 200)
    col = d.outputs['Color']
    if tint:
        mx = nt.nodes.new('ShaderNodeMix')
        mx.data_type = 'RGBA'
        mx.blend_type = 'MULTIPLY'
        mx.location = (-150, 250)
        mx.inputs['Factor'].default_value = 1.0
        nt.links.new(col, mx.inputs[6])
        mx.inputs[7].default_value = (*tint, 1.0)
        col = mx.outputs[2]
    nt.links.new(col, bs.inputs['Base Color'])
    if clip:
        r = nt.nodes.new('ShaderNodeMath')
        r.operation = 'ROUND'
        r.location = (-150, 0)
        nt.links.new(d.outputs['Alpha'], r.inputs[0])
        nt.links.new(r.outputs[0], bs.inputs['Alpha'])
    if normal:
        n = nt.nodes.new('ShaderNodeTexImage')
        n.image = _img(normal, True)
        n.location = (-500, -300)
        nm = nt.nodes.new('ShaderNodeNormalMap')
        nm.location = (-150, -300)
        nt.links.new(n.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bs.inputs['Normal'])
    bs.inputs['Roughness'].default_value = rough
    if 'Specular IOR Level' in bs.inputs:
        bs.inputs['Specular IOR Level'].default_value = spec
    m.use_backface_culling = not double
    UV_SCALE[name] = 1.0
    return m


def lit_through():
    """photos only, after the export: the sun shines through the leaves. Iris does the same with everything that is vegetation"""
    for m in bpy.data.materials:
        if not m.name.startswith('Foliage_') or m.node_tree is None or m.node_tree.nodes.get('through'):
            continue
        nt = m.node_tree
        bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
        out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        t = nt.nodes.new('ShaderNodeBsdfTranslucent')
        t.name = 'through'
        g = nt.nodes.new('ShaderNodeMix')
        g.data_type = 'RGBA'
        g.blend_type = 'MULTIPLY'
        g.inputs['Factor'].default_value = 1.0
        g.inputs[7].default_value = (1.25, 1.35, 0.55, 1)
        src = bs.inputs['Base Color']
        if src.links:
            nt.links.new(src.links[0].from_socket, g.inputs[6])
        else:
            g.inputs[6].default_value = src.default_value
        nt.links.new(g.outputs[2], t.inputs['Color'])
        c = nt.nodes.new('ShaderNodeBsdfTransparent')
        a, b = nt.nodes.new('ShaderNodeMixShader'), nt.nodes.new('ShaderNodeMixShader')
        al = bs.inputs['Alpha']
        nt.links.new(t.outputs[0], a.inputs[2])
        nt.links.new(c.outputs[0], a.inputs[1])
        if al.links:
            nt.links.new(al.links[0].from_socket, a.inputs[0])
        else:
            a.inputs[0].default_value = 1
        b.inputs[0].default_value = 0.38
        nt.links.new(bs.outputs[0], b.inputs[1])
        nt.links.new(a.outputs[0], b.inputs[2])
        nt.links.new(b.outputs[0], out.inputs[0])


def picture(
    name: str, path: str, rough: float = 0.05, emit: float = 0.0, spec: float = 0.6, light: str | None = None
) -> bpy.types.Material:
    """image shown once over a pane (uses the kit's own UVs, see 'kuv' in main_tree.uv_group): opaque, glossy
    like the glass in front of it, optionally lit from inside (light: by another picture)"""
    m = cutout(name, path, rough=rough, double=True, clip=False, spec=spec)
    if emit:
        bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        im = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
        if light:
            im = m.node_tree.nodes.new('ShaderNodeTexImage')
            im.image = _img(light)
            im.location = (-500, -100)
        m.node_tree.links.new(im.outputs['Color'], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = emit
    return m


def decal(name: str, path: str, rough: float = 0.9, tint: Any = None) -> bpy.types.Material:
    """blended decal (glTF alphaMode BLEND): stains, grime, puddles"""
    m = cutout(name, path, rough=rough, double=False, clip=False, spec=0.3, tint=tint)
    bs = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    im = next(n for n in m.node_tree.nodes if n.type == 'TEX_IMAGE')
    m.node_tree.links.new(im.outputs['Alpha'], bs.inputs['Alpha'])
    m.surface_render_method = 'BLENDED'
    return m


# What the plain colours are made of (scripts/detail_textures.py): kind, metres per picture, beginnings of the names. The first that
# fits wins. Glass, water, lamps and polished metal are not listed: they really are smooth.
DETAIL = [
    ('lacquer', 1.6, ('Car_',)),
    ('rubber', 0.8, ('Rubber',)),
    ('cloth', 0.8, ('Cloth_', 'Sail_', 'Trailer_', 'Wear_')),
    ('hair', 1.0, ('Hair_',)),
    ('road', 1.6, ('Road_Paint',)),
    ('clay', 0.7, ('Clay_Pot',)),
    ('steel', 0.9, ('Galvanised', 'Zinc_', 'Water_Tank', 'Mullion_Silver', 'Sign_Back')),
    ('iron', 0.8, ('Iron_', 'Cast_Iron', 'Bronze', 'Fountain_Green', 'Metal_Trim', 'AC_Grille', 'Machine_')),
    ('paint', 0.9, ('Shopfront_', 'Frame_White', 'Frame_Green', 'Frame_Blue', 'Door_', 'Trim_White')),
    (
        'plastic',
        0.9,
        (
            'Container_B',
            'Frame_',
            'Mullion_',
            'Alu_',
            'Blind_',
            'AC_',
            'Igloo_',
            'Lid_',
            'Label_',
            'Junction_',
            'Bin_',
            'Plastic_',
            'Parking_',
            'Sign_',
            'Gas_Pipe',
        ),
    ),
    ('render', 1.6, ('Eave_Soffit', 'Bark_Birch', 'Render_Cardboard')),
]
LIT_SHARE = (0.04, 0.14, 0.28, 0.46)  # see M['pane_lit']; how often each one is used: scripts/facade.py, LIT
DETAIL_MEAN = 0.90  # linear mean of every detail picture


def flat(
    name: str, color: tuple[float, ...], rough: float = 0.5, metal: float = 0.0, uv: float = 1.0, plain: bool = False
) -> bpy.types.Material:
    """one colour, with the marks of what it is made of (plain: without)"""
    for kind, size, words in () if plain else DETAIL:
        if name.startswith(words):
            m = pbr(
                name,
                f'detail_{kind}',
                tint=tuple(min(1.0, c / DETAIL_MEAN) for c in color),
                uv=size,
                rough=rough,
                metal=metal,
            )
            m.diffuse_color = (*color, 1.0)
            return m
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
    """a picture of stripes in two colours"""
    path = os.path.join(TEX, f'{name}_diff.jpg')
    if not os.path.exists(path):
        w, h = 256, 16
        im = bpy.data.images.new(name, w, h)
        px = []
        for _y in range(h):
            for x in range(w):
                c = c1 if (x * n // w) % 2 == 0 else c2
                px += [c[0], c[1], c[2], 1.0]
        im.pixels = px
        im.filepath_raw = path
        im.file_format = 'JPEG'
        im.save()
    return name


def build():
    """every material of the town: name -> material, or a list of variants"""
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
    M['dado'] = (
        [pbr('Granite_Plinth', 'granite_wall', uv=1.5)]
        + [pbr(f'Azulejo_{i}', f'azulejo_{i}', uv=0.56) for i in range(3)]
        + [
            pbr('Limestone_Plinth', 'marble_01', uv=1.8),
            pbr('Granite_Polished', 'granite_tile_03', tint=(0.8, 0.8, 0.82), uv=1.8),
        ]
    )
    M['medianera'] = pbr('Medianera', 'grey_plaster_02', tint=(1.75, 1.62, 1.42), uv=4.5)
    M['granite'] = pbr(
        'Granite_Dressed', 'granite_tile_03', tint=(1.5, 1.6, 1.68), uv=2.6
    )  # steps, plinths, basins: sawn slabs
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
    M['frame'] = [
        flat('Frame_White', (0.85, 0.85, 0.83), 0.35),
        pbr('Frame_Wood', 'fine_grained_wood', tint=(2.1, 1.7, 1.35), uv=0.9),
        flat('Frame_Green', (0.05, 0.17, 0.09), 0.42),
        flat('Frame_Anthracite', (0.07, 0.075, 0.085), 0.4, 0.3),
        flat('Frame_Blue', (0.10, 0.19, 0.30), 0.45),
    ]
    M['blind'] = [
        flat('Blind_Beige', (0.75, 0.7, 0.6), 0.5),
        flat('Blind_White', (0.86, 0.86, 0.84), 0.45),
        flat('Blind_Green', (0.12, 0.28, 0.16), 0.5),
    ]
    M['pane'] = [picture(f'Window_Interior_{i}', os.path.join(GEN, f'pane_{i}.jpg')) for i in range(8)]
    # windows with somebody at home. LIT_SHARE: each pair of pictures goes dark when less than this share of a town's windows is
    # lit (glTF extras.lit_share; Iris' NightLights drives them by the hour). By day the light is too weak to notice
    M['pane_lit'] = [
        picture(
            f'Window_Interior_Lit_{i}',
            os.path.join(GEN, f'pane_{i}.jpg'),
            emit=0.05,
            light=os.path.join(GEN, f'pane_{i}_lit.jpg'),
        )
        for i in range(8)
    ]
    for i, m in enumerate(M['pane_lit']):
        m['lit_share'] = LIT_SHARE[i // 2]
    M['display'] = [
        picture(f'Shop_Display_{i}', os.path.join(GEN, f'display_{i}.jpg'), emit=0.35) for i in range(6)
    ]  # kiosks, adverts
    # shops: goods, furniture and walls share one picture, in four strengths of light (blender/shop_goods.py); the last one is for the street
    goods = os.path.join(GEN, 'shop_goods.jpg')
    M['shop'] = [
        picture(f'Store_Goods_{i}', goods, rough=0.55, emit=e, spec=0.3) for i, e in enumerate((0.60, 0.42, 0.27, 0.15))
    ] + [picture('Store_Goods_Outside', goods, rough=0.6, spec=0.3)]
    M['shop_cut'] = [cutout(f'Store_Flowers_{i}', os.path.join(GEN, 'shop_cut.png')) for i in range(2)]
    nt = M['shop_cut'][0].node_tree
    _e = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    nt.links.new(next(n for n in nt.nodes if n.type == 'TEX_IMAGE').outputs['Color'], _e.inputs['Emission Color'])
    _e.inputs['Emission Strength'].default_value = 0.40
    M['shop_view'] = picture('Shop_Display', os.path.join(ROOT, 'assets', 'shops', 'views.jpg'), emit=0.42)
    M['shop_lamp'] = flat('Store_Glow', (1.0, 0.95, 0.85), 0.3)
    _e = M['shop_lamp'].node_tree.nodes['Principled BSDF']
    _e.inputs['Emission Color'].default_value = (1.0, 0.90, 0.74, 1.0)
    _e.inputs['Emission Strength'].default_value = 2.0
    M['shop_bulb'] = flat('Shop_Lamp_Bulb', (1.0, 0.95, 0.85), 0.3)
    _e = M['shop_bulb'].node_tree.nodes['Principled BSDF']
    _e.inputs['Emission Color'].default_value = (1.0, 0.90, 0.74, 1.0)
    _e.inputs['Emission Strength'].default_value = 2.0  # Iris hangs a light on this one: one for each room
    M['shop_pane'] = flat('Glass_Shopfront', (0.05, 0.06, 0.06), rough=0.03)
    M['shop_pane'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.16
    M['shop_pane'].surface_render_method = 'BLENDED'
    M['front'] = {
        n: flat('Shopfront_' + n.title(), c, 0.42)
        for n, c in dict(
            black=(0.018, 0.018, 0.02),
            white=(0.78, 0.77, 0.72),
            cream=(0.68, 0.58, 0.40),
            bottle=(0.018, 0.075, 0.045),
            green=(0.05, 0.20, 0.09),
            sage=(0.27, 0.34, 0.25),
            navy=(0.015, 0.03, 0.085),
            blue=(0.03, 0.13, 0.34),
            sky=(0.25, 0.45, 0.58),
            wine=(0.13, 0.014, 0.025),
            red=(0.42, 0.03, 0.025),
            orange=(0.60, 0.20, 0.03),
            mustard=(0.52, 0.31, 0.05),
            pink=(0.60, 0.28, 0.32),
            violet=(0.13, 0.06, 0.20),
            grey=(0.16, 0.17, 0.18),
            brown=(0.10, 0.045, 0.02),
            teal=(0.02, 0.16, 0.17),
        ).items()
    }
    M['gilt'] = flat('Gilt_Letters', (0.62, 0.42, 0.13), 0.48, 0.5)
    M['neon'] = {}
    for n, c in dict(
        red=(1, 0.10, 0.06),
        blue=(0.12, 0.45, 1),
        green=(0.10, 1, 0.30),
        pink=(1, 0.16, 0.62),
        warm=(1, 0.62, 0.22),
        white=(1, 0.95, 0.86),
    ).items():
        m = M['neon'][n] = flat('Neon_' + n.title(), c, 0.3)
        _e = m.node_tree.nodes['Principled BSDF']
        _e.inputs['Emission Color'].default_value = (*c, 1.0)
        _e.inputs['Emission Strength'].default_value = 2.2
    M['grime_sill'] = decal('Grime_Sill', os.path.join(GEN, 'grime_sill.png'))
    M['grime_base'] = decal('Grime_Base', os.path.join(GEN, 'grime_base.png'))
    M['geranium'] = cutout('Geranium', os.path.join(GEN, 'geranium.png'))
    M['clay'] = flat('Clay_Pot', (0.50, 0.20, 0.10), 0.8)
    M['soil'] = pbr('Soil', 'park_dirt', tint=(0.30, 0.24, 0.20), uv=1.0)
    M['brass'] = flat('Brass', (0.62, 0.42, 0.14), 0.3, 1.0)
    M['rail_glass'] = flat('Glass_Rail', (0.42, 0.55, 0.54), rough=0.04)
    M['rail_glass'].node_tree.nodes['Principled BSDF'].inputs['Alpha'].default_value = 0.32
    M['rail_glass'].surface_render_method = 'BLENDED'
    M['solar'] = flat('Solar_Cell', (0.012, 0.02, 0.06), 0.12, 0.4)
    M['cloth'] = [
        flat('Cloth_White', (0.82, 0.82, 0.80), 0.9),
        flat('Cloth_Blue', (0.10, 0.20, 0.42), 0.9),
        flat('Cloth_Red', (0.52, 0.07, 0.07), 0.9),
        flat('Cloth_Yellow', (0.80, 0.55, 0.08), 0.9),
        flat('Cloth_Teal', (0.06, 0.32, 0.30), 0.9),
        flat('Cloth_Green', (0.02, 0.27, 0.10), 0.9),
    ]

    # what moves by itself: extras.motion and extras.motion_values of the glTF materials (docs of spain_tileset_generator,
    # guide/moving.md). Hung things are plain: their texture coordinates say how far each point swings
    def moving(m: bpy.types.Material, kind: str, *values: float) -> bpy.types.Material:
        m['motion'] = kind
        if values:
            m['motion_values'] = [float(v) for v in values]
        return m

    M['cloth_hung'] = [
        moving(flat('Cloth_Hung_' + n, c, 0.9, plain=True), 'hang', 8.0, 0.10, 1.0)
        for n, c in (
            ('White', (0.82, 0.82, 0.80)),
            ('Blue', (0.10, 0.20, 0.42)),
            ('Red', (0.52, 0.07, 0.07)),
            ('Yellow', (0.80, 0.55, 0.08)),
            ('Teal', (0.06, 0.32, 0.30)),
            ('Green', (0.02, 0.27, 0.10)),
        )
    ]
    M['cable_hung'] = moving(flat('Cable_Hung', (0.012, 0.012, 0.012), 0.6, plain=True), 'hang', 2.5, 0.0, 1.0)
    M['line_hung'] = moving(flat('Cable_Hung_White', (0.92, 0.9, 0.82), 0.35, plain=True), 'hang', 8.0, 0.0, 1.0)
    M['water_jet'] = moving(flat('Water_Jet', (0.80, 0.84, 0.85), 0.1, plain=True), 'jet', 1.3)
    M['flue'] = moving(flat('Concrete_Flue', (0.01, 0.01, 0.01), 0.95, plain=True), 'smoke', 0.6)
    M['flue_home'] = moving(flat('Concrete_Flue_Home', (0.01, 0.01, 0.01), 0.95, plain=True), 'smoke', 0.12, 1.0)
    # the lamps of traffic lights: red, amber, green, stop, walk. Without a client that switches them, red and walk are on
    M['signal_lamp'] = [
        moving(flat('Signal_Lamp_' + n, c, 0.25, plain=True), 'signal', i)
        for i, (n, c) in enumerate(
            (
                ('Red', (0.75, 0.03, 0.02)),
                ('Amber', (0.10, 0.045, 0.005)),
                ('Green', (0.004, 0.045, 0.02)),
                ('Stop', (0.07, 0.005, 0.004)),
                ('Walk', (0.01, 0.55, 0.20)),
            )
        )
    ]
    M['wear'] = {
        n: flat('Wear_' + n.title(), c, 0.9)
        for n, c in dict(
            white=(0.78, 0.77, 0.74),
            sky=(0.36, 0.48, 0.64),
            pink=(0.62, 0.34, 0.34),
            denim=(0.075, 0.13, 0.24),
            navy=(0.02, 0.035, 0.09),
            black=(0.018, 0.018, 0.02),
            anthracite=(0.05, 0.053, 0.06),
            grey=(0.26, 0.26, 0.27),
            sand=(0.46, 0.36, 0.24),
            olive=(0.10, 0.11, 0.05),
            brown=(0.13, 0.07, 0.035),
            wine=(0.20, 0.02, 0.035),
            red=(0.48, 0.04, 0.035),
            teal=(0.03, 0.19, 0.20),
            mustard=(0.55, 0.32, 0.04),
        ).items()
    }
    M['wear'].update(
        {
            'leather': flat('Rubber_Leather', (0.10, 0.045, 0.02), 0.5),
            'shoe_white': flat('Plastic_Sneaker', (0.72, 0.72, 0.70), 0.6),
            'sole_white': flat('Plastic_Sole', (0.70, 0.69, 0.66), 0.7),
        }
    )
    M['wear'].update(
        {
            f'{n}_hair': flat(f'Hair_{n.title()}', c, 0.5)
            for n, c in dict(
                black=(0.012, 0.010, 0.010),
                brown=(0.055, 0.028, 0.014),
                blond=(0.36, 0.22, 0.09),
                auburn=(0.13, 0.04, 0.015),
                grey=(0.42, 0.41, 0.39),
            ).items()
        }
    )
    M['skin'] = [
        cutout(
            f'Skin_{i}', os.path.join(ROOT, 'assets', 'people', f'skin_{i}.jpg'), rough=0.5, double=False, clip=False
        )
        for i in range(8)
    ]
    M['sail'] = [
        flat('Sail_Cream', (0.82, 0.76, 0.62), 0.9),
        flat('Sail_White', (0.86, 0.85, 0.82), 0.9),
        flat('Sail_Ochre', (0.74, 0.46, 0.16), 0.9),
    ]
    M['cross'] = flat('Pharmacy_Cross', (0.02, 0.5, 0.14), 0.3)
    _e = M['cross'].node_tree.nodes['Principled BSDF']
    _e.inputs['Emission Color'].default_value = (0.03, 1.0, 0.28, 1.0)
    _e.inputs['Emission Strength'].default_value = 2.5
    M['bulb'] = flat('Bulb_Lamp_Glass', (1.0, 0.85, 0.6), 0.2)
    _e = M['bulb'].node_tree.nodes['Principled BSDF']
    _e.inputs['Emission Color'].default_value = (1.0, 0.72, 0.38, 1.0)
    _e.inputs['Emission Strength'].default_value = 1.5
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
    M['sign'] = [
        flat('Sign_Red', (0.55, 0.06, 0.05), 0.4),
        flat('Sign_Green', (0.05, 0.3, 0.15), 0.4),
        flat('Sign_Blue', (0.05, 0.12, 0.35), 0.4),
    ]
    # ---- streets / terrain (site tree)
    M['road_asphalt'] = pbr('Road_Asphalt', 'pave_asphalt', tint=(0.94, 0.94, 0.95), uv=8.0)
    M['road_patch'] = pbr('Road_Patch', 'worn_asphalt', tint=(0.5, 0.52, 0.56), uv=3.0)
    M['road_gutter'] = pbr('Road_Gutter', 'asphalt_04', tint=(0.78, 0.77, 0.75), uv=1.5)
    M['road_curb'] = pbr('Road_Curb', 'granite_tile', tint=(2.3, 2.25, 2.15), uv=0.9)
    M['sidewalk'] = pbr('Pave_Tiles', 'pave_tiles', uv=8.0)
    # composed 8 m pavements, no visible repetition (scripts/paving_textures.py)
    M['setts'] = pbr('Pave_Fan_Setts', 'pave_fan', uv=8.0)
    M['slabs'] = pbr('Pave_Slabs', 'pave_slabs', uv=8.0)
    M['mosaic'] = pbr('Pave_Mosaic', 'pave_mosaic', uv=8.0)
    M['brickpave'] = pbr('Pave_Brick', 'pave_brick', uv=8.0)
    M['weather'] = [decal(f'Grime_Weather_{i}', os.path.join(GEN, f'weather_{i}.png'), rough=0.92) for i in range(8)]
    M['stain'] = [
        decal(f'Ground_Stain_{i}', os.path.join(GEN, f'stain_{i}.png'), rough=r)
        for i, r in enumerate((0.55, 0.8, 0.95))
    ]
    M['leaves'] = cutout('Fallen_Leaves', os.path.join(GEN, 'leaves.png'), rough=0.85)
    M['bronze'] = flat('Bronze', (0.16, 0.12, 0.07), 0.42, 0.9)
    M['water'] = moving(flat('Fountain_Water', (0.05, 0.12, 0.13), 0.03, 0.2), 'ripples')
    M['grass'] = pbr('Grass', 'leafy_grass', uv=3.0)
    M['dirt'] = pbr('Ground_Dirt', 'park_dirt', tint=(0.85, 0.8, 0.75), uv=4.0)

    # dirt and wear on the ground (scripts/wear.py says where, blender/ground_wear.py lays it)
    def W(name, pic, rough=0.9):
        return decal(name, os.path.join(GEN, f'wear_{pic}.png'), rough=rough)

    M['ground_wear'] = {
        'track': W('Asphalt_Wheel_Track', 'track', 0.62),
        'drip': W('Asphalt_Oil_Drops', 'drip', 0.5),
        'skid': W('Asphalt_Skid_Mark', 'skid', 0.7),
        'seal': W('Bitumen_Joint', 'seal', 0.42),
        'split': W('Asphalt_Crack', 'split'),
        'gutter': W('Ground_Dirt_Gutter', 'gutter', 0.95),
        'foot': W('Ground_Dirt_Wall_Foot', 'foot', 0.95),
        'moss': W('Grass_Joint_Moss', 'moss', 0.95),
        'gum': W('Concrete_Gum', 'gum', 0.8),
        'drift': cutout('Fallen_Leaves_Drift', os.path.join(GEN, 'wear_drift.png'), rough=0.85),
        'leaves': M['leaves'],
        'paint': cutout('Road_Paint_Worn', os.path.join(GEN, 'wear_paint.png'), rough=0.62),
        'paint_old': cutout('Road_Paint_Old', os.path.join(GEN, 'wear_paint_old.png'), rough=0.7),
        **{f'net_{i}': W(f'Asphalt_Crazing_{i}', f'net_{i}') for i in range(3)},
        **{f'oil_{i}': W(f'Asphalt_Oil_{i}', f'oil_{i}', 0.38) for i in range(3)},
        **{f'chip_{i}': W(f'Concrete_Cracks_{i}', f'chip_{i}') for i in range(3)},
        **{f'stain_{i}': M['stain'][i] for i in range(3)},
        **{
            f'patch_{i}': pbr(f'Road_Patch_{i}', t, tint=c, uv=1.0)
            for i, (t, c) in enumerate(
                (
                    ('asphalt_04', (0.30, 0.30, 0.31)),
                    ('asphalt_04', (0.46, 0.46, 0.46)),
                    ('pave_asphalt', (0.66, 0.66, 0.67)),
                )
            )
        },
        'patch_3': pbr('Concrete_Patch', 'concrete_floor_02', tint=(0.74, 0.73, 0.70), uv=1.0),
    }
    M['weed'] = [
        flat('Weed_Foliage_Green', (0.075, 0.135, 0.028), 0.8),
        flat('Weed_Foliage_Dry', (0.26, 0.21, 0.085), 0.85),
        flat('Weed_Foliage_Dark', (0.040, 0.085, 0.022), 0.75),
        flat('Weed_Petal', (0.78, 0.56, 0.03), 0.7),
    ]
    M['paint'] = flat('Road_Paint', (0.78, 0.78, 0.76), 0.65)
    M['iron_grate'] = flat('Iron_Grate', (0.05, 0.05, 0.05), 0.55, 0.7)
    M['bollard'] = flat('Cast_Iron', (0.03, 0.028, 0.026), 0.5, 0.7)
    M['bench_wood'] = pbr('Bench_Wood', 'brown_planks_03', uv=1.0)
    M['bin'] = flat('Bin_Green', (0.06, 0.16, 0.1), 0.5, 0.4)
    M['fountain'] = flat('Fountain_Green', (0.05, 0.18, 0.12), 0.45, 0.6)
    # ---- street props (blender/props_kits.py)
    M['igloo'] = [
        flat('Igloo_Glass_Green', (0.08, 0.3, 0.12), 0.45),
        flat('Igloo_Paper_Blue', (0.04, 0.16, 0.45), 0.45),
    ]
    M['cont_base'] = flat('Container_Base', (0.12, 0.12, 0.12), 0.7)
    M['cont_hole'] = flat('Container_Opening', (0.01, 0.01, 0.01), 0.9)
    M['cont_body'] = flat('Container_Body', (0.045, 0.06, 0.05), 0.55)
    M['cont_lid'] = [
        flat('Lid_Yellow', (0.85, 0.62, 0.03), 0.45),
        flat('Lid_Brown', (0.32, 0.17, 0.06), 0.5),
        flat('Lid_Grey', (0.3, 0.33, 0.31), 0.5),
    ]
    M['cont_label'] = [
        flat('Label_Yellow', (0.9, 0.7, 0.05), 0.5),
        flat('Label_Brown', (0.45, 0.25, 0.08), 0.5),
        flat('Label_Grey', (0.55, 0.57, 0.55), 0.5),
    ]
    M['rubber'] = flat('Rubber', (0.02, 0.02, 0.02), 0.85)
    M['steel'] = flat('Galvanised_Steel', (0.56, 0.57, 0.58), 0.38, 0.9)
    M['sign_face'] = [
        cutout('Sign_S13', os.path.join(GEN, 'sign_s13.png'), rough=0.35, double=False, clip=False),
        cutout('Sign_R308', os.path.join(GEN, 'sign_r308.png'), rough=0.35, double=False),
    ]
    M['sign_back'] = flat('Sign_Back', (0.5, 0.51, 0.52), 0.45, 0.8)
    M['meter'] = flat('Parking_Meter', (0.16, 0.18, 0.21), 0.45, 0.4)
    M['meter_top'] = flat('Parking_Meter_Top', (0.05, 0.24, 0.55), 0.4)
    M['context'] = pbr('Context_Plaster', 'beige_wall_001', tint=(0.95, 0.94, 0.92), uv=3.0)
    M['context_roof'] = pbr('Context_Roof', 'concrete_floor_02', tint=(0.75, 0.74, 0.72), uv=4.0)
    # woven acrylic canvas (diff / rough / normal) generated by scripts/make_textures.py
    M['awning'] = [
        pbr(f'Awning_{c.capitalize()}', f'awning2_{c}', uv=1.2)
        for c in ('green', 'orange', 'brown', 'blue', 'red', 'terracotta')
    ]
    # ---- everyday clutter (blender/clutter_kits.py; pictures drawn by scripts/clutter_textures.py)
    CLUTTER = os.path.join(ROOT, 'assets', 'clutter')
    M['graffiti'] = decal('Grime_Graffiti', os.path.join(CLUTTER, 'graffiti.png'), rough=0.6)
    M['posters'] = cutout('Poster_Paper', os.path.join(CLUTTER, 'posters.png'), rough=0.8, double=False)
    M['signs'] = cutout('Sign_Works', os.path.join(CLUTTER, 'signs.png'), rough=0.4, double=False)
    M['signs_back'] = cutout(
        'Sign_Works_Back', os.path.join(CLUTTER, 'signs.png'), rough=0.5, double=False, tint=(0.10, 0.10, 0.10)
    )
    M['net'] = decal('Plastic_Net', os.path.join(CLUTTER, 'net.png'), rough=0.8)
    M['net'].use_backface_culling = False  # one sheet seen from both sides
    M['bike'] = [
        flat(f'Car_Bike_{n}', c, 0.28, 0.2)
        for n, c in (
            ('Mint', (0.22, 0.50, 0.42)),
            ('Red', (0.45, 0.03, 0.025)),
            ('Black', (0.018, 0.018, 0.02)),
            ('Cream', (0.70, 0.62, 0.44)),
            ('Blue', (0.04, 0.14, 0.36)),
            ('Orange', (0.70, 0.22, 0.02)),
        )
    ]
    M['cardboard'] = flat('Render_Cardboard', (0.40, 0.265, 0.15), 0.85)
    M['tape'] = flat('Plastic_Tape', (0.50, 0.36, 0.20), 0.3)
    M['bottle'] = flat('Bottle_Glass', (0.10, 0.045, 0.012), 0.12)
    M['keg'] = flat('Galvanised_Keg', (0.40, 0.40, 0.39), 0.52, 0.55)
    M['butane'] = flat('Machine_Butane', (0.80, 0.24, 0.02), 0.4)
    M['works_red'] = flat('Plastic_Works_Red', (0.68, 0.09, 0.03), 0.5)
    M['deck_steel'] = flat('Galvanised_Deck', (0.46, 0.47, 0.48), 0.5, 0.8)
    M['pole_wood'] = pbr('Timber_Pole', 'medieval_wood', tint=(0.55, 0.47, 0.40), uv=1.4)
    import world_materials

    CLASSIC.update(UV_SCALE)
    return world_materials.extend(M, pbr, flat, picture, cutout, decal, GEN, UV_SCALE)
