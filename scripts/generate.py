"""Everything for one or more styles: layout -> buildings -> streets -> Blender (GLB, photos) -> model for the web page.

usage: python scripts/generate.py <style ...|all> [--seed N] [--no-photos] [--draft] [--no-web]
  --draft: no export, one quick photo (to try out a style file)
Results: out/<style>.blend, out/<style>.glb (all levels of detail, for Godot), out/<style>_*.png, docs/models/<style>.glb (web),
         docs/styles/<style>.md, docs/photos/ and docs/assets/styles.json (scripts/make_docs.py)
"""

import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*a):
    print('+', *a, flush=True)
    subprocess.run([str(x) for x in a], cwd=ROOT, check=True)


def main():
    a = sys.argv[1:]
    seed = []
    if '--seed' in a:
        i = a.index('--seed')
        seed = a[i : i + 2]
        del a[i : i + 2]
    flags = {x for x in a if x.startswith('--')}
    names = [x for x in a if not x.startswith('--')]
    if names == ['all']:
        names = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json'))
    py = sys.executable
    for n in names:
        b, s, i = f'data/gen/{n}_buildings.json', f'data/gen/{n}_streets.json', f'data/gen/{n}.json'
        os.makedirs(os.path.join(ROOT, 'data/gen'), exist_ok=True)
        os.makedirs(os.path.join(ROOT, 'out'), exist_ok=True)
        run(py, 'scripts/layout.py', n, b, s, *seed)
        run(py, 'scripts/prep.py', b, 1e6, i, '--osm', s, '--ring', 0, '--style', n)
        run(py, 'scripts/prep_site.py', i, b, s, '-', f'data/gen/site_{n}.json')
        run(
            py,
            'blender/build.py',
            '--',
            i,
            f'out/{n}',
            *([] if '--draft' not in flags else ['--no-export']),
            *([] if '--no-photos' in flags else ['--shots']),
            *(['--draft'] if '--draft' in flags else []),
        )
        if not flags & {'--draft', '--no-web'}:
            run('node', 'web/optimize.mjs', f'out/{n}.glb', f'docs/models/{n}.glb')
            run(py, 'scripts/share_textures.py', f'docs/models/{n}.glb', '--prune')
            run(py, 'scripts/make_docs.py', n)


if __name__ == '__main__':
    main()
