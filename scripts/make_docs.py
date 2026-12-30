"""The pages of the documentation that show the styles: docs/styles/<style>.md, docs/photos/*.jpg and docs/assets/styles.json
(what the 3D viewer reads).   usage: python scripts/make_docs.py [style ...]     (all styles without arguments)
Styles that were not generated on this computer keep the numbers and photos of the last time.
"""

import json, math, os, re, shutil, sys
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, 'docs')
ORDER = ['andalusian', 'urban', 'business', 'suburb', 'village', 'medieval', 'industrial', 'seaside']
VIEW = {'aerial': 'From above', 'street': 'Down the street', 'corner': 'At the corner'}
PAGE = """---
title: {title}
hide: [toc]
---

# {title}

{about}

<div class="viewer" data-styles="../assets/styles.json" data-style="{name}"></div>

{photos}
## What is in this model

{facts}

## Build it

```bash
python scripts/generate.py {name}            # the same model as above
python scripts/generate.py {name} --seed 7   # another one of the same kind
```

Everything that makes this style is in [`styles/{name}.json`](https://github.com/Sanmopre/blender_procedural_generation/blob/main/styles/{name}.json);
[Make your own style](../make-a-style.md) explains the file. For Godot, use `out/{name}.glb`: it has three levels of detail and
full-size textures. The model on this page is a light copy with the closest level only.
"""


def load(*p):
    try:
        with open(os.path.join(ROOT, *p), encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return None


def facts(name):
    """numbers of the generated model, None if it was not generated here"""
    d, s, b = (
        load('data/gen', f'{name}.json'),
        load('data/gen', f'site_{name}.json'),
        load('data/gen', f'{name}_buildings.json'),
    )
    if not (d and s and b):
        return None
    return {
        'buildings': len(d['buildings']),
        'openings': len(d['openings']),
        'pieces': len(d['decor']) + len(d['trims']),
        'kinds': len({r['k'] for r in d['decor']}),
    }


def page(e):
    """the page of one style"""
    photos = ''.join(
        f'![{e["title"]}: {t.lower()}](../photos/{e["name"]}_{k}.jpg){{ loading=lazy }}\n'
        for k, t in VIEW.items()
        if os.path.exists(os.path.join(DOCS, 'photos', f'{e["name"]}_{k}.jpg'))
    )
    f = e.get('facts') or {}
    rows = [
        f'| {t} | {f[k]:,} |'
        for k, t in (
            ('buildings', 'Buildings'),
            ('openings', 'Windows, doors and shopfronts cut into the walls'),
            ('pieces', 'Pieces on the façades and roofs'),
            ('kinds', 'Different kinds of piece'),
        )
        if k in f
    ]
    if e.get('triangles'):
        rows += [
            f'| Triangles in the web model | {e["triangles"]:,} |',
            f'| Download size of the web model | {e["bytes"] / 1e6:.1f} MB |',
        ]
    photos = f'<div class="photos" markdown>\n\n{photos}\n</div>\n\n' if photos else ''
    return PAGE.format(
        title=e['title'], name=e['name'], about=e['about'], photos=photos, facts='| | |\n|---|---:|\n' + '\n'.join(rows)
    )


def credits_page() -> None:
    """CREDITS.md as a page of the site: what is not in docs/ is linked on GitHub"""
    os.makedirs(os.path.join(DOCS, 'assets/fonts'), exist_ok=True)
    shutil.copy(os.path.join(ROOT, 'assets/fonts/LICENSES.txt'), os.path.join(DOCS, 'assets/fonts/LICENSES.txt'))
    with open(os.path.join(ROOT, 'CREDITS.md'), encoding='utf-8') as f:
        text = re.sub(
            r'\]\((LICENSES?\b|NOTICE\b|assets/vehicles\b)',
            r'](https://github.com/Sanmopre/blender_procedural_generation/blob/main/\1',
            f.read(),
        )
    with open(os.path.join(DOCS, 'credits.md'), 'w', encoding='utf-8') as g:
        g.write(text)


def main():
    names = sorted(
        (f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json')),
        key=lambda n: (ORDER.index(n) if n in ORDER else 99, n),
    )
    for d in ('styles', 'photos', 'assets', 'models'):
        os.makedirs(os.path.join(DOCS, d), exist_ok=True)
    old = {e['name']: e for e in load('docs/assets/styles.json') or []}
    todo, out = sys.argv[1:] or names, []
    for n in names:
        st, e = load('styles', f'{n}.json'), old.get(n, {})
        if n in todo:
            for k in VIEW:
                p = os.path.join(ROOT, 'out', f'{n}_{k}.png')
                if os.path.exists(p):
                    Image.open(p).convert('RGB').save(
                        os.path.join(DOCS, 'photos', f'{n}_{k}.jpg'), quality=86, optimize=True, progressive=True
                    )
            e = {**e, 'facts': facts(n) or e.get('facts')}
        e = {
            **e,
            'name': n,
            'title': st['title'],
            'about': st['about'],
            'shots': st['shots'],
            **(load('docs/models', f'{n}.json') or {}),
        }
        away = [
            ((c[0] - t[0]) / math.hypot(c[0] - t[0], c[1] - t[1]), (c[1] - t[1]) / math.hypot(c[0] - t[0], c[1] - t[1]))
            for c, t, *_ in st['shots'].values()
        ]
        e['sun'] = st.get(
            'sun', round(math.degrees(math.atan2(sum(v[1] for v in away), sum(v[0] for v in away))) + 38)
        )  # as in blender/build.py
        out.append(e)
        if n in todo:
            with open(os.path.join(DOCS, 'styles', f'{n}.md'), 'w', encoding='utf-8') as f:
                f.write(page(e))
    with open(os.path.join(DOCS, 'assets', 'styles.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    credits_page()
    print('documentation pages:', ', '.join(todo))


if __name__ == '__main__':
    main()
