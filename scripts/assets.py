"""Third-party asset manager: downloads what assets/manifest.json lists (Poly Haven, CC0) and writes
the attribution records assets/credits.json + CREDITS.md (source URL, authors, licence, what it is used for).

usage: python scripts/assets.py            (fetch missing + regenerate credits)
       python scripts/assets.py --credits  (credits only, no downloads)
"""

import argparse, datetime, json, os, shutil, sys, time, urllib.error, urllib.request
from collections.abc import Callable, Iterable
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from files import read_json, write_json, write_text

API = 'https://api.polyhaven.com'
AGENT = {'User-Agent': 'procedural-buildings-asset-fetch/1.0'}
TRIES = 4
MAPS = (('Diffuse', 'diff'), ('nor_gl', 'nor'), ('Rough', 'rough'))  # name at Poly Haven, name here


def fetch(url: str, take: Callable[[Any], Any]) -> Any:
    """take(the open answer); again after a pause when the network fails"""
    for i in range(TRIES):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as r:
                return take(r)
        except (urllib.error.URLError, OSError) as e:
            refused = isinstance(e, urllib.error.HTTPError) and e.code < 500 and e.code != 429
            if refused or i == TRIES - 1:
                sys.exit(f'cannot download {url}: {e}')
            time.sleep(2 ** (i + 1))


def get(url: str) -> Any:
    return fetch(url, json.load)


def download(url: str, path: str) -> bool:
    """-> was it missing? The file gets its name when it is whole: half a picture would count as there the next time"""
    if os.path.exists(path):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)

    def save(r):
        with open(path + '.part', 'wb') as f:
            shutil.copyfileobj(r, f)
        size, told = os.path.getsize(path + '.part'), r.headers.get('Content-Length')
        if told and int(told) != size:
            raise OSError(f'{size} of {told} bytes arrived')

    try:
        fetch(url, save)
        os.replace(path + '.part', path)
    finally:
        if os.path.exists(path + '.part'):
            os.remove(path + '.part')
    print('downloaded', path, flush=True)
    return True


def relative(paths: Iterable[str]) -> list[str]:
    return [os.path.relpath(p, ROOT).replace('\\', '/') for p in paths]


class Assets:
    """what the manifest lists, on the disk and in the records"""

    def __init__(self, manifest: dict, only_credits: bool = False, known: Iterable[dict] = ()):
        self.manifest, self.only_credits = manifest, only_credits
        self.old = {c['id']: c for c in known}
        self.records: list[dict] = []

    def record(self, aid: str, kind: str, use: str, files: list[str]) -> None:
        """remembers author, licence and files for CREDITS.md"""
        rec = dict(self.old.get(aid, {}))
        if not self.only_credits or not rec.get('authors'):
            info = get(f'{API}/info/{aid}')
            day = info.get('date_published')
            rec = {
                'id': aid,
                'name': info.get('name', aid),
                'authors': info.get('authors', {}),
                'date_published': datetime.date.fromtimestamp(day).isoformat() if day is not None else None,
            }
        rec |= {
            'id': aid,
            'type': kind,
            'source': 'Poly Haven',
            'url': f'https://polyhaven.com/a/{aid}',
            'license': 'CC0-1.0',
            'license_url': 'https://creativecommons.org/publicdomain/zero/1.0/',
            'used_for': use,
            'files': files,
        }
        rec.setdefault('retrieved', datetime.date.today().isoformat())
        self.records.append(rec)

    def textures(self) -> None:
        """colour, bumps and roughness"""
        res = self.manifest['polyhaven_textures']['res']
        for aid, use in self.manifest['polyhaven_textures']['items'].items():
            there = {} if self.only_credits else get(f'{API}/files/{aid}')
            files = []
            for theirs, ours in MAPS:
                out = os.path.join(ROOT, 'textures', f'{aid}_{ours}.jpg')
                f = there.get(theirs, {}).get(res, {}).get('jpg')
                if f:
                    download(f['url'], out)
                if os.path.exists(out):
                    files.append(out)
            self.record(aid, 'texture', use, relative(files))

    def models(self) -> None:
        """glTF with its pictures"""
        res = self.manifest['polyhaven_models']['res']
        for aid, use in self.manifest['polyhaven_models']['items'].items():
            d = os.path.join(ROOT, 'models', aid)
            main = os.path.join(d, f'{aid}.gltf')
            if not self.only_credits and not os.path.exists(main):
                g = get(f'{API}/files/{aid}')['gltf'][res]['gltf']
                for rel, f in g.get('include', {}).items():
                    path = os.path.normpath(os.path.join(d, rel))
                    if not path.startswith(d + os.sep):
                        sys.exit(f'{aid}: a file outside its folder: {rel}')
                    download(f['url'], path)
                download(g['url'], main)  # last: when it is there, the model is complete
            self.record(aid, 'model', use, sorted(relative(os.path.join(p, f) for p, _, fs in os.walk(d) for f in fs)))

    def single_maps(self) -> None:
        """single pictures of models (leaf scans)"""
        source = os.path.join(ROOT, 'textures', 'source')
        res = self.manifest['polyhaven_model_maps']['res']
        for aid, spec in self.manifest['polyhaven_model_maps']['items'].items():
            there = {} if self.only_credits else get(f'{API}/files/{aid}')
            files = []
            for m in spec['maps']:
                out = os.path.join(source, f'{aid}_{m}.jpg')
                if there:
                    f = there[m][res].get('jpg') or there[m][res]['png']
                    out = os.path.splitext(out)[0] + '.' + f['url'].rsplit('.', 1)[1]
                    download(f['url'], out)
                elif os.path.isdir(source):
                    out = next(
                        (os.path.join(source, x) for x in os.listdir(source) if x.startswith(f'{aid}_{m}.')), out
                    )
                files.append(out)
            self.record(aid, 'model texture maps', spec['use'], relative(files))

    def shop_goods(self) -> None:
        """the scanned things in the shops, which are in the repository already (scripts/make_goods.py)"""
        there = {r['id'] for r in self.records}
        for aid in dict.fromkeys(v[0] for v in read_json(os.path.join(ROOT, 'assets', 'shops', 'goods.json')).values()):
            if aid not in there:
                self.record(
                    aid,
                    'shop goods',
                    'things in the shops, reduced to a few hundred triangles',
                    ['assets/shops/goods.npz', 'assets/shops/goods.jpg'],
                )


HEAD = [
    '# Credits and licences',
    '',
    '## This project',
    '',
    'By [Sanmopre](https://github.com/Sanmopre). Please give credit when you use it:',
    '',
    '- **The code** is under the [Apache License 2.0](LICENSE). Copies and changed versions keep the file [NOTICE](NOTICE), which names the author.',
    '- **The models it makes, and its pictures,** are under [CC BY 4.0](LICENSES/CC-BY-4.0.txt): also for models you make with it. When you share them, or something made with them such as a game, a video or a tileset, write:',
    '',
    '> Buildings and streets made with "Procedural towns" by Sanmopre, CC BY 4.0, https://github.com/Sanmopre/blender_procedural_generation',
    '',
    'What others made keeps its own licence, and what is marked CC0 below stays CC0 when taken by itself. The rest of this page lists it.',
    '',
    '## Made by others',
    '',
    'Third-party assets used by the generator and embedded in the exported GLB files.',
    'All but the vehicles (see below) are **CC0 1.0 Universal (public domain dedication)** from [Poly Haven](https://polyhaven.com):',
    'no attribution is legally required, it is given here anyway. Full licence text: [LICENSES/CC0-1.0.txt](LICENSES/CC0-1.0.txt).',
    'Machine-readable list: `assets/credits.json` (generated by `scripts/assets.py` from `assets/manifest.json`).',
    '',
]
KINDS = [
    ('texture', 'Textures (PBR)'),
    ('model', '3D models'),
    ('model texture maps', 'Texture maps taken from 3D models'),
    ('shop goods', 'Things in the shops'),
]
TAIL = [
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
    '| all buildings, streets, trees, street furniture kits | procedural Geometry Nodes in `blender/`, by Sanmopre | the code Apache 2.0, the models CC BY 4.0 |',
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


def credits_page(records: list[dict]) -> str:
    """CREDITS.md"""
    lines = list(HEAD)
    for kind, title in KINDS:
        lines += [f'## {title}', '', '| Asset | Authors | Licence | Used for |', '|---|---|---|---|']
        for r in records:
            if r['type'] == kind:
                who = ', '.join(f'{a} ({w})' if w and w != 'All' else a for a, w in r['authors'].items())
                lines.append(f'| [{r["name"]}]({r["url"]}) | {who} | [CC0 1.0]({r["license_url"]}) | {r["used_for"]} |')
        lines.append('')
    return '\n'.join(lines + TAIL)


def main() -> None:
    p = argparse.ArgumentParser(description='downloads the pictures and models of assets/manifest.json')
    p.add_argument('--credits', action='store_true', help='credits only, no downloads')
    a = p.parse_args()
    path = os.path.join(ROOT, 'assets', 'credits.json')
    known = read_json(path)['assets'] if os.path.exists(path) else []
    assets = Assets(read_json(os.path.join(ROOT, 'assets', 'manifest.json')), a.credits, known)
    assets.textures()
    assets.models()
    assets.single_maps()
    assets.shop_goods()
    write_json(path, {'generated': datetime.date.today().isoformat(), 'assets': assets.records}, indent=1)
    write_text(os.path.join(ROOT, 'CREDITS.md'), credits_page(assets.records))
    print('credits:', len(assets.records), 'assets -> assets/credits.json + CREDITS.md')


if __name__ == '__main__':
    main()
