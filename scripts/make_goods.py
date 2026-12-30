"""The scanned things in the shops: fruit, bread, lamps, chairs, tools... Poly Haven models (CC0) reduced to a few hundred triangles, their
colours together in one picture. The result is in the repository; run this only to change the list.

usage: python scripts/make_goods.py <folder for the downloads>     (needs bpy) -> assets/shops/goods.npz, goods.jpg, assets/shops/goods.json
  goods.npz   <name>_<level>_v (metres, foot on z 0, middle on x = y = 0), _f triangles, _uv per corner (in goods.jpg), _n normals per corner (int8)
"""

import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
import bpy
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'assets', 'shops')
SIZE, ROWS = 4096, 2432  # (the rest of the finished picture is drawn: shop_textures.py)
# name: (asset, parts whose name contains one of these, triangles, pixels of its picture, scale)
GOODS = {
    'apple': ('food_apple_01', '', 90, 128, 1),
    'avocado': ('food_avocado_01', '', 90, 128, 1),
    'ginger': ('food_ginger_01', '', 200, 128, 0.45),
    'kiwi': ('food_kiwi_01', '', 70, 128, 1),
    'lime': ('food_lime_01', '', 70, 128, 1),
    'lychee': ('food_lychee_01', '', 60, 128, 1),
    'pear': ('food_pears_asian_01', '_b', 90, 128, 1.3),
    'pomegranate': ('food_pomegranate_01', '', 110, 128, 1),
    'lemon': ('lemon', '', 80, 128, 1),
    'sweet_potato': ('sweet_potato', '', 80, 128, 1.5),
    'onion': ('yellow_onion', '', 90, 128, 1),
    'bananas': ('bananas', 'bunch', 420, 256, 1),
    'croissant': ('croissant', '', 220, 256, 1),
    'carrot_cake': ('carrot_cake', '', 500, 256, 1),
    'berry_cake': ('strawberry_chocolate_cake', '', 700, 256, 1),
    'bun': ('hamburger_buns', '_01', 130, 128, 1),
    'cheese_box': ('CheeseBox_01', '', 60, 128, 1),
    'can_beans': ('long_life_food', 'beans', 80, 128, 1),
    'carton_milk': ('long_life_food', 'milk', 60, 128, 1),
    'can_sardines': ('long_life_food', 'sardines', 60, 128, 1),
    'can_tomatoes': ('long_life_food', 'tomatoes', 80, 128, 1),
    'basket_flat': ('wicker_basket_01', '', 700, 256, 1),
    'basket_lid': ('wicker_basket_02', '', 700, 256, 1.3),
    'crate_wood': ('wooden_crate_02', 'crate_02_crate', 420, 256, 0.55),
    'crate_plastic': ('plastic_crate_02', '', 420, 256, 1),
    'bowl_wood': ('wooden_bowl_01', '', 260, 256, 1),
    'bowl_small': ('wooden_bowl_02', '', 160, 128, 1),
    'jug': ('jug_01', '', 320, 256, 1),
    'brass_pot': ('brass_pot_01', '', 320, 256, 1),
    'brass_pan': ('brass_pan_01', '', 220, 128, 1),
    'enamel_pot': ('pot_enamel_01', '', 400, 256, 1),
    'vase_1': ('ceramic_vase_01', '', 220, 256, 1),
    'vase_2': ('ceramic_vase_02', '', 220, 256, 1),
    'vase_3': ('ceramic_vase_03', '', 200, 256, 1),
    'vase_4': ('ceramic_vase_04', '', 200, 256, 1),
    'vase_old': ('antique_ceramic_vase_01', '', 300, 256, 1),
    'vase_brass': ('brass_vase_01', '', 360, 256, 1),
    'vase_slim': ('brass_vase_03', '', 160, 128, 1),
    'goblet': ('brass_goblets', '_01', 220, 128, 1),
    'cup': ('tea_set_01', 'cup_small_01', 130, 128, 1),
    'plate': ('tea_set_01', 'large_circular_03', 70, 128, 1.2),
    'teapot': ('tea_set_01', 'teapot', 420, 128, 1),
    'wine_1': ('wine_bottles_01', 'alsace', 110, 128, 1),
    'wine_2': ('wine_bottles_01', 'bordeaux', 110, 128, 1),
    'wine_3': ('wine_bottles_01', 'burgundy', 110, 128, 1),
    'wine_4': ('wine_bottles_01', 'champagne', 110, 128, 1),
    'barrel': ('wine_barrel_01', '', 520, 256, 1),
    'cash_register': ('CashRegister_01', '', 900, 256, 0.8),
    'barber_chair': ('BarberShopChair_01', '', 2000, 512, 1),
    'bar_stool': ('bar_chair_round_01', '', 700, 256, 1),
    'metal_stool': ('metal_stool_01', '', 500, 256, 0.9),
    'wood_stool': ('wooden_stool_01', '', 500, 256, 1),
    'round_table': ('round_wooden_table_01', '', 700, 256, 0.72),
    'chair_wicker': ('gallinera_chair', '', 1100, 256, 0.92),
    'chair_dining': ('dining_chair_02', '', 1000, 256, 0.92),
    'chair_wood': ('painted_wooden_chair_01', '', 500, 256, 0.92),
    'chair_plastic': ('plastic_monobloc_chair_01', '', 700, 256, 0.92),
    'book_a': ('book_encyclopedia_set_01', 'book01', 24, 256, 1),
    'book_b': ('book_encyclopedia_set_01', 'book07', 24, 256, 1),
    'coffee_cart': ('CoffeeCart_01', '', 2600, 512, 1),
    'armchair': ('modern_arm_chair_01', '', 1200, 512, 1),
    'armchair_old': ('ArmChair_01', '', 1200, 512, 1),
    'lounge_chair': ('mid_century_lounge_chair', '', 1200, 512, 0.9),
    'sofa': ('sofa_02', '', 700, 512, 1),
    'ottoman': ('Ottoman_01', '', 600, 256, 1),
    'side_table': ('side_table_tall_01', '', 400, 256, 1),
    'desk_lamp': ('desk_lamp_arm_01', '', 800, 128, 1),
    'pillow_1': ('throw_pillows_01', 'pillow01', 260, 256, 1),
    'pillow_2': ('throw_pillows_01', 'pillow02', 260, 256, 1),
    'mirror': ('ornate_mirror_01', '', 700, 256, 1),
    'tv_old': ('Television_01', '', 500, 256, 1),
    'boombox': ('boombox', '', 700, 256, 0.8),
    'suitcase': ('vintage_suitcase', '_01_', 600, 256, 0.9),
    'ukulele': ('Ukulele_01', '', 500, 256, 1),
    'elephant': ('carved_wooden_elephant', '', 320, 128, 1.6),
    'horse': ('horse_statue_01', '', 500, 256, 1.4),
    'bust': ('marble_bust_01', '', 900, 256, 1),
    'mantel_clock': ('mantel_clock_01', '', 700, 256, 1),
    'camera': ('Camera_01', '01', 700, 128, 1),
    'chess': ('chess_set', '', 1600, 128, 1),
    'console': ('ClassicConsole_01', '', 900, 256, 0.8),
    'grandfather_clock': ('vintage_grandfather_clock_01', '', 1100, 512, 0.95),
    'alarm_clock': ('alarm_clock_01', 'alarm', 420, 128, 1),
    'picture_frame': ('fancy_picture_frame_01', '', 200, 256, 1),
    'cassette': ('cassette_player', '', 300, 128, 1),
    'laptop': ('classic_laptop', '', 500, 256, 0.6),
    'drill': ('Drill_01', '', 320, 256, 1),
    'hammer': ('wooden_hammer_01', '', 160, 128, 1),
    'pein_hammer': ('cross_pein_hammer', '', 160, 128, 1),
    'handsaw': ('handsaw_wood', '', 200, 128, 1),
    'toolbox': ('metal_toolbox', '', 600, 256, 1),
    'ladder': ('wooden_ladder_02', '', 500, 256, 1),
    'broom': ('plastic_broom', '', 500, 256, 1),
    'bucket_wood': ('wooden_bucket_02', '', 400, 256, 0.7),
    'hose': ('garden_hose_wall_mounted_01', '', 900, 256, 1),
    'watering_can': ('watering_can_metal_01', '', 600, 256, 1),
    'spray_can': ('spray_paint_bottles', '', 90, 128, 1),
    'clay_pot': ('planter_pot_clay', '', 180, 128, 1),
    'gloves': ('garden_gloves_01', '', 260, 128, 1),
    'bulb': ('lightbulb_01', '', 120, 128, 1),
    'wrench': ('combination_wrench', '', 90, 128, 1),
    'trowel': ('trowel_01', '', 160, 128, 1),
    'tape': ('measuring_tape_01', '', 110, 128, 1),
    'screwdriver': ('screwdrivers_02', '_a', 80, 128, 1),
    'pliers': ('pliers', '', 160, 128, 1),
    'hatchet': ('hatchet', '', 140, 128, 1),
    'cleaner_1': ('all_purpose_cleaner', '', 160, 128, 1),
    'cleaner_2': ('bleach_bottle', '', 140, 128, 1),
    'cleaner_3': ('multi_cleaner_bottle', '', 180, 128, 1),
    'gnome': ('garden_gnome', '', 900, 256, 0.8),
    'football': ('football', 'inflated', 200, 256, 1),
    'rugby_ball': ('american_football', '', 180, 128, 0.7),
    'duck': ('rubber_duck_toy', '', 400, 128, 0.7),
    'bat': ('baseball_bat', '', 100, 128, 1),
    'gamepad': ('gamepad', '', 300, 128, 0.45),
    'boots': ('rubber_boots', 'boots_', 700, 256, 1),
    'hat': ('fishermans_hat', '', 260, 128, 1),
    'lamp_modern': ('modern_ceiling_lamp_01', '', 420, 128, 1),
    'lamp_industrial': ('hanging_industrial_lamp', '', 420, 128, 0.75),
    'lantern_chandelier': ('lantern_chandelier_01', '', 900, 256, 0.8),
    'chandelier': ('Chandelier_03', '', 2200, 256, 0.8),
    'kettle': ('vintage_electric_kettle', '', 420, 128, 1),
    'microwave': ('vintage_microwave', '', 420, 256, 0.5),
    'shell': ('lambis_shell', '', 260, 128, 1.3),
    'plate_carved': ('carved_wooden_plate', '', 160, 128, 1),
    'box': ('cardboard_box_01', '', 260, 256, 1),
    'commode': ('chinese_commode', '', 700, 512, 0.32),
    'coffee_table': ('modern_coffee_table_01', '', 300, 256, 0.8),
}
HEAD = {'User-Agent': 'procedural-buildings-asset-fetch/1.0'}


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=HEAD)).read()


def download(folder, a):
    d = os.path.join(folder, a)
    if os.path.exists(os.path.join(d, 'ok')):
        return
    f = json.loads(get(f'https://api.polyhaven.com/files/{a}'))['gltf']['1k']['gltf']
    for rel, u in [('m.gltf', f['url'])] + [(r, x['url']) for r, x in f['include'].items()]:
        p = os.path.join(d, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as g:
            g.write(get(u))
    open(os.path.join(d, 'ok'), 'w').close()


def colour(m, folder):
    """(picture or None, factor) of a material"""
    b = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    todo, seen = [l.from_node for l in b.inputs['Base Color'].links] if b else [], set()
    while todo:
        n = todo.pop()
        if n.type == 'TEX_IMAGE' and n.image:
            return Image.open(bpy.path.abspath(n.image.filepath)).convert('RGB') if n.image.filepath else None, (
                1,
                1,
                1,
            )
        for i in n.inputs:
            todo += [l.from_node for l in i.links if l.from_node.name not in seen]
        seen.add(n.name)
    return None, tuple(b.inputs['Base Color'].default_value[:3]) if b else (0.5, 0.5, 0.5)


def load(folder, a, parts):
    """a downloaded model as one mesh, of the objects whose name contains `parts`"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=os.path.join(folder, a, 'm.gltf'))
    obs = [
        o
        for o in bpy.data.objects
        if o.type == 'MESH' and parts in o.name and 'deflated' not in o.name and '_dirt' not in o.name
    ]
    if a == 'tea_set_01' and parts == 'teapot':
        obs = [o for o in bpy.data.objects if o.type == 'MESH' and ('teapot' in o.name or 'tea_pot' in o.name)] or [
            max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: o.dimensions.z)
        ]
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(obs) > 1:
        bpy.ops.object.join()
    return bpy.context.view_layer.objects.active


def reduced(ob, n):
    """arrays of a decimated copy, with the normals of the full model"""
    from mathutils.kdtree import KDTree

    full = ob.data
    tris = sum(len(p.vertices) - 2 for p in full.polygons)
    c = ob.copy()
    c.data = full.copy()
    bpy.context.scene.collection.objects.link(c)
    for name, kw in (('WELD', dict(merge_threshold=0.0004)), ('DECIMATE', dict(ratio=min(1, n / tris)))):
        m = c.modifiers.new(name, name)
        for k, v in kw.items():
            setattr(m, k, v)
    me = bpy.data.meshes.new_from_object(c.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    me.calc_loop_triangles()
    tree = KDTree(len(full.polygons))
    for p in full.polygons:
        tree.insert(p.center, p.index)
    tree.balance()
    uv = me.uv_layers.active.data if me.uv_layers else None
    V = np.array([v.co for v in me.vertices], np.float32)
    F, U, N, K = [], [], [], []
    for t in me.loop_triangles:
        F.append(t.vertices[:])
        U.append([uv[l].uv[:] if uv else (0, 0) for l in t.loops])
        K.append(t.material_index)
        fn = t.normal
        row = []
        for v in t.vertices:
            s = np.zeros(3)
            for _, i, d in tree.find_n(me.vertices[v].co, 6):
                q = full.polygons[i].normal
                if q.dot(fn) > 0.45:
                    s += np.array(q) / (d + 0.002)
            l = np.linalg.norm(s)
            row.append(s / l if l > 0 else np.array(fn))
        N.append(row)
    bpy.data.objects.remove(c)
    return V, np.array(F), np.array(U, np.float32), np.array(N, np.float32), np.array(K)


def main():
    folder = os.path.abspath(sys.argv[1])
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(8) as p:
        list(p.map(lambda a: download(folder, a), dict.fromkeys(g[0] for g in GOODS.values())))
    atlas = Image.new('RGB', (SIZE, SIZE), (128, 128, 128))
    data, cells, info = {}, {}, {}
    x = y = row = 0

    def place(px):
        nonlocal x, y, row
        if x + px > SIZE:
            x, y, row = 0, y + row, 0
        q = (x, y)
        x += px
        row = max(row, px)
        assert y + px <= ROWS, 'goods.jpg is full'
        return q

    for name in sorted(GOODS, key=lambda k: -GOODS[k][3]):
        a, parts, n, px, scale = GOODS[name]
        ob = load(folder, a, parts)
        at = []
        for m in ob.data.materials:
            key = (a, m.name.split('.')[0], px)
            if key not in cells:
                im, f = colour(m, folder)
                small = im is None
                q = 32 if small else px
                sx, sy = place(q)
                pic = (
                    Image.new('RGB', (q, q), tuple(int(255 * min(1, c) ** (1 / 2.2)) for c in f))
                    if small
                    else im.resize((q, q), Image.LANCZOS)
                )
                atlas.paste(pic, (sx, sy))
                cells[key] = (sx, sy, q)
            at.append(cells[key])
        co = np.array([v.co for v in ob.data.vertices]) * scale
        lo, hi = co.min(0), co.max(0)
        for lod, k in enumerate((n, max(12, n // 5))):
            V, F, U, N, K = reduced(ob, k)
            V = V * scale - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]
            U -= np.floor(U.min(1, keepdims=True) + 1e-4)
            U = np.clip(U, 0, 1)
            c = np.array([at[i] for i in K], np.float32)[:, None]
            e = 1.0 / c[..., 2:]  # (half a pixel inside)
            q = np.clip(U, e, 1 - e)
            uv = np.stack(
                [(c[..., 0] + q[..., 0] * c[..., 2]) / SIZE, 1 - (c[..., 1] + (1 - q[..., 1]) * c[..., 2]) / SIZE], -1
            )
            data |= {
                f'{name}_{lod}_v': V.astype(np.float16),
                f'{name}_{lod}_f': F.astype(np.uint16),
                f'{name}_{lod}_uv': uv.astype(np.float32),
                f'{name}_{lod}_n': (N * 127).round().astype(np.int8),
            }
        info[name] = [a, [round(float(v), 3) for v in hi - lo], len(data[f'{name}_0_f'])]
        print(name, info[name], flush=True)
    np.savez_compressed(os.path.join(OUT, 'goods.npz'), **data)
    atlas.crop((0, 0, SIZE, ROWS)).save(os.path.join(OUT, 'goods.jpg'), quality=90)
    with open(os.path.join(OUT, 'goods.json'), 'w') as f:
        json.dump(info, f, indent=0)
    print('rows used', y + row)


if __name__ == '__main__':
    main()
