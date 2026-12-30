"""Third-party asset manager: downloads what assets/manifest.json lists (Poly Haven, CC0) and writes
the attribution records assets/credits.json + CREDITS.md (source URL, authors, licence, what it is used for).

usage: python scripts/assets.py            (fetch missing + regenerate credits)
       python scripts/assets.py --credits  (credits only, no downloads)
"""

import json, os, sys, urllib.request, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAN = json.load(open(os.path.join(ROOT, 'assets', 'manifest.json')))
CRED = os.path.join(ROOT, 'assets', 'credits.json')
API = 'https://api.polyhaven.com'
opener = urllib.request.build_opener()
opener.addheaders = [('User-Agent', 'procedural-buildings-asset-fetch/1.0')]
urllib.request.install_opener(opener)
ONLY_CREDITS = '--credits' in sys.argv


def get(u):
    return json.load(urllib.request.urlopen(u))


def dl(url, path):
    if os.path.exists(path):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    urllib.request.urlretrieve(url, path)
    return True


old = {c['id']: c for c in json.load(open(CRED))['assets']} if os.path.exists(CRED) else {}
records = []


def record(aid, kind, use, files):
    rec = old.get(aid, {})
    if not ONLY_CREDITS or not rec.get('authors'):
        info = get(f'{API}/info/{aid}')
        rec = {
            'id': aid,
            'name': info.get('name', aid),
            'authors': info.get('authors', {}),
            'date_published': datetime.date.fromtimestamp(info['date_published']).isoformat()
            if 'date_published' in info
            else None,
        }
    rec.update(
        {
            'id': aid,
            'type': kind,
            'source': 'Poly Haven',
            'url': f'https://polyhaven.com/a/{aid}',
            'license': 'CC0-1.0',
            'license_url': 'https://creativecommons.org/publicdomain/zero/1.0/',
            'used_for': use,
            'files': files,
        }
    )
    rec.setdefault('retrieved', datetime.date.today().isoformat())
    records.append(rec)


# ---------------------------------------------------------------- textures (diff / nor_gl / rough)
res = MAN['polyhaven_textures']['res']
for aid, use in MAN['polyhaven_textures']['items'].items():
    files = []
    fl = None if ONLY_CREDITS else get(f'{API}/files/{aid}')
    for m, key in [('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough')]:
        out = os.path.join(ROOT, 'textures', f'{aid}_{key}.jpg')
        if fl is not None and m in fl:
            f = fl[m].get(res, {}).get('jpg')
            if f and dl(f['url'], out):
                print('downloaded', out)
        if os.path.exists(out):
            files.append(os.path.relpath(out, ROOT).replace('\\', '/'))
    record(aid, 'texture', use, files)

# ---------------------------------------------------------------- models (glTF + textures)
res = MAN['polyhaven_models']['res']
for aid, use in MAN['polyhaven_models']['items'].items():
    d = os.path.join(ROOT, 'models', aid)
    if not ONLY_CREDITS and not os.path.exists(os.path.join(d, f'{aid}.gltf')):
        g = get(f'{API}/files/{aid}')['gltf'][res]['gltf']
        dl(g['url'], os.path.join(d, f'{aid}.gltf'))
        for rel, f in g.get('include', {}).items():
            dl(f['url'], os.path.join(d, rel))
        print('downloaded model', aid)
    files = [os.path.relpath(os.path.join(dp, f), ROOT).replace('\\', '/') for dp, _, fs in os.walk(d) for f in fs]
    record(aid, 'model', use, sorted(files))

# ---------------------------------------------------------------- single maps of models (leaf scans)
res = MAN['polyhaven_model_maps']['res']
for aid, spec in MAN['polyhaven_model_maps']['items'].items():
    files = []
    fl = None if ONLY_CREDITS else get(f'{API}/files/{aid}')
    for m in spec['maps']:
        out = os.path.join(ROOT, 'textures', 'source', f'{aid}_{m}.jpg')
        if fl is not None:
            f = fl[m][res].get('jpg') or fl[m][res].get('png')
            out = os.path.splitext(out)[0] + '.' + f['url'].rsplit('.', 1)[1]
            if dl(f['url'], out):
                print('downloaded', out)
        else:
            out = next(
                (
                    os.path.join(ROOT, 'textures', 'source', x)
                    for x in os.listdir(os.path.join(ROOT, 'textures', 'source'))
                    if x.startswith(f'{aid}_{m}.')
                ),
                out,
            )
        files.append(os.path.relpath(out, ROOT).replace('\\', '/'))
    record(aid, 'model texture maps', spec['use'], files)

json.dump({'generated': datetime.date.today().isoformat(), 'assets': records}, open(CRED, 'w'), indent=1)

# the scanned things in the shops are in the repository already (scripts/make_goods.py)
with open(os.path.join(ROOT, 'assets', 'shops', 'goods.json'), encoding='utf-8') as _f:
    for _a in dict.fromkeys(v[0] for v in json.load(_f).values()):
        if _a not in {r['id'] for r in records}:
            record(
                _a,
                'shop goods',
                'things in the shops, reduced to a few hundred triangles',
                ['assets/shops/goods.npz', 'assets/shops/goods.jpg'],
            )

# ---------------------------------------------------------------- CREDITS.md
L = [
    '# Credits and licences',
    '',
    'Third-party assets used by the generator and embedded in the exported GLB files.',
    'All but the vehicles (see below) are **CC0 1.0 Universal (public domain dedication)** from [Poly Haven](https://polyhaven.com):',
    'no attribution is legally required, it is given here anyway. Full licence text: [LICENSES/CC0-1.0.txt](LICENSES/CC0-1.0.txt).',
    'Machine-readable list: `assets/credits.json` (generated by `scripts/assets.py` from `assets/manifest.json`).',
    '',
]
for kind, title in [
    ('texture', 'Textures (PBR)'),
    ('model', '3D models'),
    ('model texture maps', 'Texture maps taken from 3D models'),
    ('shop goods', 'Things in the shops'),
]:
    L += [f'## {title}', '', '| Asset | Authors | Licence | Used for |', '|---|---|---|---|']
    for r in records:
        if r['type'] == kind:
            au = ', '.join(f'{a} ({w})' if w and w != 'All' else a for a, w in r['authors'].items())
            L.append(f'| [{r["name"]}]({r["url"]}) | {au} | [CC0 1.0]({r["license_url"]}) | {r["used_for"]} |')
    L.append('')
L += [
    '## Derived and generated assets (this project)',
    '',
    '| Asset | Made from | Licence |',
    '|---|---|---|',
    '| `textures/generated/leaf_*`, `textures/generated/trees/*` leaves and trees | leaf and twig scans of Poly Haven *Jacaranda Tree*, *Island Tree 02*, *Fir Tree 01* (CC0) laid out as sprays, the other leaves drawn, by `scripts/foliage.py`; stems and boughs grown by `scripts/make_trees.py` | CC0 1.0 (derived from CC0) |',
    '| `textures/generated/wear_*` dirt, cracks, tyre marks and paint on the ground; `textures/pave_asphalt_*` | drawn by `scripts/wear_textures.py`; the asphalt from the Poly Haven *Worn Asphalt* scan, the fallen leaves from *Island Tree 02* (CC0) | CC0 1.0 (derived from CC0) |',
    '| `textures/air_*`, `textures/generated/air_*` pavements, worn paint, tyre marks, skins of aircraft, screens and signs of airports | drawn by `scripts/airport_textures.py`; the airlines are invented | CC0 1.0 |',
    '| `textures/generated/sign_*` traffic signs | drawn by `scripts/make_textures.py` after the public Spanish road sign catalogue (Reglamento General de Circulacion) | CC0 1.0 |',
    '| `textures/awning_*` awning stripes | generated in `blender/materials.py` | CC0 1.0 |',
    '| `assets/people/*` people in the streets | base mesh, morphs and skeleton of [MakeHuman](https://github.com/makehumancommunity/makehuman) (MakeHuman team, assets CC0 1.0); clothes, hair, poses and skins by `scripts/make_people.py` | CC0 1.0 (derived from CC0) |',
    '| `assets/clutter/*` graffiti, posters, works signs, safety net | drawn by `scripts/clutter_textures.py`, all names and slogans invented; lettering with [Google Fonts](https://github.com/google/fonts): Permanent Marker, Rock Salt (Apache 2.0), Sedgwick Ave Display, Bungee, Anton, Bangers, Oswald (OFL 1.1) | CC0 1.0 |',
    '| `textures/detail_*`, `textures/aged_*`, `textures/generated/weather_*` wear on small surfaces and walls | generated by `scripts/detail_textures.py`; aged walls from the plaster and brick scans above | CC0 1.0 (derived from CC0) |',
    '| `assets/fonts/*` lettering of the shop signs | 18 typefaces by their authors, see [assets/fonts/LICENSES.txt](assets/fonts/LICENSES.txt) | SIL Open Font License 1.1, two of them Apache 2.0 |',
    '| `textures/generated/shop_*`, `assets/shops/views.jpg` goods, books, posters, flowers, pictures of the rooms | drawn by `scripts/shop_textures.py` and rendered by `tests/take_shop_views.py`; all names and labels are invented | CC0 1.0 (derived from CC0) |',
    '| `assets/vehicles/*` parked cars, vans, lorries, the apron bus | [OpenX Assets](https://github.com/vevalabs/openx-assets) by Dogan Ulus after models by Daniel Zhabotinsky, razor24, Armored Wave, wintrez, mk2design, myedsu, kekomag and mormphy; the bus from [3dcity-assets](https://github.com/mvb78/3dcity-assets) by Michael van Bonn, 3dcity.live; thinned out by `scripts/make_vehicles.py`. Who made which: [assets/vehicles/README.md](assets/vehicles/README.md) | MPL-2.0 AND CC-BY-4.0, the bus CC BY 4.0 |',
    '| all buildings, streets, trees, street furniture kits | procedural Geometry Nodes in `blender/` | same licence as this repository |',
    '',
    '## Data',
    '',
    '| Data | Source | Licence |',
    '|---|---|---|',
    '| Building footprints, floors, year | Spanish Cadastre INSPIRE buildings (Direccion General del Catastro) | Catastro open data licence: free use with attribution "Direccion General del Catastro" |',
    '| Streets, crossings, street furniture points | OpenStreetMap contributors | ODbL 1.0, "(c) OpenStreetMap contributors" |',
    '| Terrain | MDT05 digital terrain model, (c) Instituto Geografico Nacional (CNIG) | CC BY 4.0 (scne.es) |',
    '',
]
open(os.path.join(ROOT, 'CREDITS.md'), 'w', encoding='utf-8').write('\n'.join(L))
print('credits:', len(records), 'assets ->', os.path.relpath(CRED, ROOT), '+ CREDITS.md')
