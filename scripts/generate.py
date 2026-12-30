"""Everything for one or more styles: layout -> buildings -> streets -> Blender (GLB, photos) -> model for the web page.

usage: python scripts/generate.py <style ...|all> [--seed N] [--no-photos] [--draft] [--no-web]
  --draft: no export, one quick photo (to try out a style file)
Results: out/<style>.blend, out/<style>.glb (all levels of detail, for Godot), out/<style>_*.png, docs/models/<style>.glb (web),
         docs/styles/<style>.md, docs/photos/ and docs/assets/styles.json (scripts/make_docs.py)
"""

import argparse, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*a):
    print('+', *a, flush=True)
    subprocess.run([str(x) for x in a], cwd=ROOT, check=True)


def main():
    p = argparse.ArgumentParser(description='builds styles from their layout to the model of the web page')
    p.add_argument('styles', nargs='+', help='names of files in styles/, or all')
    p.add_argument('--seed', type=int, help='another crossing of the same style')
    p.add_argument('--draft', action='store_true', help='no export, one quick photo')
    p.add_argument('--no-photos', action='store_true')
    p.add_argument('--no-web', action='store_true', help='without the model and the page of the website')
    a = p.parse_args()
    known = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json'))
    names = known if a.styles == ['all'] else a.styles
    if wrong := [n for n in names if n not in known]:
        sys.exit(f'no style {", ".join(wrong)}; there are {", ".join(known)}')
    seed = [] if a.seed is None else ['--seed', a.seed]
    build = ['--no-export', '--draft'] if a.draft else []
    build += [] if a.no_photos else ['--shots']
    py = sys.executable
    for d in ('data/gen', 'out'):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)
    for n in names:
        b, s, i = f'data/gen/{n}_buildings.json', f'data/gen/{n}_streets.json', f'data/gen/{n}.json'
        run(py, 'scripts/layout.py', n, b, s, *seed)
        run(py, 'scripts/prep.py', b, 1e6, i, '--osm', s, '--ring', 0, '--style', n)
        run(py, 'scripts/prep_site.py', i, b, s, '-', f'data/gen/site_{n}.json')
        run(py, 'blender/build.py', '--', i, f'out/{n}', *build)
        if not a.draft and not a.no_web:
            run('node', 'web/optimize.mjs', f'out/{n}.glb', f'docs/models/{n}.glb')
            run(py, 'scripts/share_textures.py', f'docs/models/{n}.glb', '--prune')
            run(py, 'scripts/make_docs.py', n)


if __name__ == '__main__':
    main()
