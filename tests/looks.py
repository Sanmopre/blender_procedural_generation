"""Builds the test scenes with Blender, checks the result, and shows what looks different from before.

usage: python tests/looks.py [scene ...] [--against <folder|branch>] [--out out/looks] [--jobs N]
  scene      a style of styles/, "hill" (tests/hill.py: a place from map data, through scripts/district.py, with its GLB) or
             "airport" (tests/airport_case.py: the same through scripts/airport.py); default: all of them
  --against  what to compare with: the folder of an earlier run, or a branch that holds one. Default: origin/looks, which
             always has the pictures of main (.github/workflows/checks.yml renews it after every merge)

Look at your own change:   python tests/looks.py urban hill --out out/before       (without the change)
                           python tests/looks.py urban hill --against out/before   (with it) -> out/looks/report.html

The run fails when something is broken: a build that stops, walls that are missing, openings that are walled up, pieces that cut
each other, black or pink pictures, a GLB without some level of detail or picture. A different look is no failure, only reported:
changes are made on purpose, and nothing has to be updated by hand for them.
"""

import argparse, base64, concurrent.futures, glob, html, io, json, math, os, re, shutil, subprocess, sys, time

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, 'scripts'), os.path.join(ROOT, 'tests')]
import airport_case, hill

STYLES = sorted(f[:-5] for f in os.listdir(os.path.join(ROOT, 'styles')) if f.endswith('.json'))
HILL = {
    'aerial': [[44, 58, 52], [2, 0, 4], 30],
    'uphill': [[-40, -1.5, -1.6], [10, 3, 4.2], 22],
    'church': [[-14, 2.5, 1.0], [-29, -14, 4.5], 20],
    'corner': [[-7, -4, 1.2], [14, 9, 5.5], 20],
}
AIRPORT = {
    'aerial': [[-150, 5, 62], [-40, 85, 4], 24],
    'gate': [[-72, 38, 2.2], [-46, 84, 6], 22],
}
PLACES = {  # from map data: how the request is written, what reads it, which block is photographed
    'hill': (hill, 'scripts/district.py', '00_00', HILL),
    'airport': (airport_case, 'scripts/airport.py', '01_01', AIRPORT),
}
SCENES = STYLES + list(PLACES)
CHANGED = 12  # of 255: less is noise between processors


# ---------------------------------------------------------------- build and check
def build(scene, out):
    """builds one scene -> (its output, {view: path of the photo}, problems)"""
    t0 = time.time()
    work = os.path.join(out, 'work', scene)
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    problems, log, photos = [], '', {}

    def run(*a):
        nonlocal log
        r = subprocess.run(
            [sys.executable, *map(str, a)],
            check=False,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            errors='replace',
        )
        log += r.stdout
        with open(os.path.join(out, f'{scene}.log'), 'w', encoding='utf-8') as f:
            f.write(log)
        if r.returncode:
            problems.append(
                f'{os.path.basename(a[0])} stopped: ' + ' / '.join(r.stdout.strip().splitlines()[-3:])[-400:]
            )
        return not r.returncode

    if scene in PLACES:
        place, script, block, views = PLACES[scene]
        package = os.path.join(work, 'package')
        glb = os.path.join(package, 'blocks', f'{block}.glb')
        if run(script, place.write(work), package):
            for f in sorted(
                glob.glob(os.path.join(package, 'work', 'blocks', '*.log'))
            ):  # what Blender said about each block
                with open(f, encoding='utf-8') as g:
                    log += g.read()
            problems += check_package(package, place.request())
            if run('tests/glb_photos.py', '--', glb, os.path.join(work, scene), json.dumps(views)):
                photos = {v: os.path.join(work, f'{scene}_{v}.png') for v in views}
    else:
        with open(os.path.join(ROOT, 'styles', f'{scene}.json'), encoding='utf-8') as f:
            views = json.load(f)['shots']
        photos = {v: os.path.join(ROOT, 'out', f'{scene}_{v}.png') for v in views}
        for p in photos.values():
            if os.path.exists(p):
                os.remove(p)
        run('scripts/generate.py', scene, '--draft')
    for v, p in photos.items():
        if not os.path.exists(p):
            problems.append(f'no photo "{v}"')
            continue
        im = Image.open(p).convert('RGB')
        im.save(os.path.join(out, f'{scene}_{v}.jpg'), quality=92, subsampling=0)
        a = np.asarray(im)
        if a.mean() < 20 or a.std() < 12:
            problems.append(f'photo "{v}" is nearly empty or black')
        if ((a[..., 0] > 190) & (a[..., 1] < 70) & (a[..., 2] > 190)).mean() > 0.002:
            problems.append(f'photo "{v}" has pink surfaces: a picture is missing')
    facts, bad = read_log(log) if scene != 'airport' else ({}, [])  # (its pieces are not cut and counted that way)
    facts['seconds'] = round(time.time() - t0)
    return facts, photos, problems + bad


def read_log(log):
    """what blender/build.py says about its own work -> (numbers, problems)"""
    facts, bad = {}, []
    for text, name in (
        ('buildings with missing walls', 'walls missing'),
        ('buildings with walled-up openings', 'openings walled up'),
        ('pieces that still cut each other', 'pieces cut each other'),
    ):
        m = re.search(re.escape(text) + r': *(.*)', log)
        if not m:
            bad.append(f'the build says nothing about "{text}"')
        elif m[1].strip() != 'none':
            bad.append(f'{name}: {m[1].strip()[:300]}')
    tris = {}
    for group, n in re.findall(r'^\[ *[\d.]+s\] (\w+?) +tris +(\d+)', log, re.MULTILINE):
        tris[group] = tris.get(group, 0) + int(n)
    for lv in '012':
        facts[f'triangles, level {lv}'] = sum(n for g, n in tris.items() if g.endswith(f'LOD{lv}')) + tris.get(
            'Site_Ground', 0
        )
    return facts, bad


def check_package(folder, request):
    """district.json and its GLB, as the tileset pipeline reads them"""
    import share_textures

    bad = []
    with open(os.path.join(folder, 'district.json'), encoding='utf-8') as f:
        d = json.load(f)
    asked, got = {b['ref'] for b in request['buildings']}, {b['ref'] for b in d['buildings']}
    whole = {r.rpartition('-')[0] or r for r in got}  # (long terminals are built in pieces: t1, t1-1, t1-2...)
    if asked != whole:
        bad.append(f'district.json: buildings {sorted(asked ^ whole)} missing or unknown')
    names, materials = set(), set()
    for block in d['blocks']:
        path = os.path.join(folder, block['uri'])
        g, _blob = share_textures.read_glb(path)
        names |= {n['name'] for n in g['nodes']}
        materials |= {m['name'] for m in g['materials']}
        lost = [
            i['uri']
            for i in g.get('images', [])
            if 'uri' in i and not os.path.exists(os.path.join(os.path.dirname(path), i['uri']))
        ]
        if lost:
            bad.append(f'{len(lost)} pictures of {block["uri"]} do not exist')
        if any(
            not math.isfinite(v) or abs(v) > 1000 for a in g['accessors'] for v in a.get('min', []) + a.get('max', [])
        ):
            bad.append(f'{block["uri"]}: points far away or not a number')
        if any(a.get('count', 0) == 0 for a in g['accessors']):
            bad.append(f'{block["uri"]}: empty meshes')
        lost = [
            m['name']
            for m in g['materials']
            if not (made_of := m.get('extras', {}).get('surface_material')) or made_of != d['materials'][m['name']]
        ]
        if lost:
            bad.append(
                f'{block["uri"]}: materials that lost what they are made of (extras.surface_material): {", ".join(lost[:6])}'
            )
        lost = [m['name'] for m in g['materials'] if '"texCoord": -1' in json.dumps(m)]
        if lost:
            bad.append(f'{block["uri"]}: pictures on meshes without texture coordinates: {", ".join(lost[:6])}')
    missing = [n for r in got for n in (f'B_{r}', *(f'B_{r}_LOD{i}' for i in range(4))) if n not in names] + [
        n for n in ('Site_Ground',) if n not in names
    ]
    if missing:
        bad.append(f'the GLB lacks {", ".join(missing[:6])}')
    if materials - set(d['materials']):
        bad.append(f'materials without a surface: {sorted(materials - set(d["materials"]))[:6]}')
    return bad


# ---------------------------------------------------------------- comparison
class Before:
    """an earlier run: a folder, or a branch"""

    def __init__(self, where):
        self.where = where
        self.folder = os.path.isdir(where)
        self.facts = json.loads(self.read('facts.json') or b'{}')

    def read(self, name):
        if self.folder:
            p = os.path.join(self.where, name)
            if not os.path.exists(p):
                return None
            with open(p, 'rb') as f:
                return f.read()
        r = subprocess.run(['git', 'show', f'{self.where}:{name}'], check=False, cwd=ROOT, capture_output=True)
        return r.stdout if r.returncode == 0 else None


def difference(old, new):
    """share of the picture that looks different, and a map of it"""
    a, b = (np.asarray(Image.open(io.BytesIO(p)).convert('RGB')).astype(np.int16) for p in (old, new))
    if a.shape != b.shape:
        return 1.0, None
    d = np.abs(a - b).max(2)
    m = Image.fromarray(np.uint8(np.clip(d * 3, 0, 255)))
    return float((d > CHANGED).mean()), m


def jpeg(im):
    b = io.BytesIO()
    im.save(b, 'JPEG', quality=80)
    return b.getvalue()


STYLE = """body{background:#0e1319;color:#e5e9ee;font:15px/1.5 system-ui,sans-serif;margin:0 auto;padding:24px;max-width:1500px}h1{font-size:24px}h2{margin:40px 0 8px;font-size:19px}
table{border-collapse:collapse;margin:8px 0}td,th{padding:3px 16px 3px 0;text-align:left;font-variant-numeric:tabular-nums}th{color:#96a3b2;font-weight:500}.bad{color:#ff8f80}.row{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}
figure{margin:0}figcaption{color:#96a3b2;font-size:13px}img{width:100%;display:block;border-radius:4px}a{color:#8fc4ff}"""


def report(scenes, result, before, out):
    """report.html (one file, with the pictures inside) and summary.md"""
    page, lines = [], []

    def img(data):
        return f'<img loading="lazy" src="data:image/jpeg;base64,{base64.b64encode(data).decode()}">'

    most = {}
    for s in scenes:
        facts, _, problems = result[s]
        old = before.facts.get(s, {})
        page.append(f'<h2 id="{s}">{s}</h2>' + ''.join(f'<p class="bad">{html.escape(p)}</p>' for p in problems))
        page.append(
            '<table><tr><th></th><th>before</th><th>now</th></tr>'
            + ''.join(
                f'<tr><td>{k}</td><td>{old[k]:,}</td><td>{v:,}</td></tr>'
                if k in old
                else f'<tr><td>{k}</td><td>-</td><td>{v:,}</td></tr>'
                for k, v in facts.items()
            )
            + '</table>'
        )
        for f in sorted(os.listdir(out)):
            if not (f.startswith(f'{s}_') and f.endswith('.jpg')):
                continue
            with open(os.path.join(out, f), 'rb') as g:
                new = g.read()
            was, view = before.read(f), f[len(s) + 1 : -4]
            if was is None:
                page.append(
                    f'<p>{view}: nothing to compare with</p><div class="row"><figure>{img(new)}<figcaption>now</figcaption></figure></div>'
                )
                continue
            share, where = difference(was, new)
            most[s] = max(most.get(s, 0), share)
            page.append(f'<p>{view}: {share:.1%} of the picture is different</p>')
            if share > 0.001:
                page.append(
                    f'<div class="row"><figure>{img(was)}<figcaption>before</figcaption></figure><figure>{img(new)}<figcaption>now</figcaption></figure>'
                    + (f'<figure>{img(jpeg(where))}<figcaption>where</figcaption></figure>' if where else '')
                    + '</div>'
                )
        k = 'triangles, level 0'
        tri = f'{facts.get(k, 0):,}' + (f' ({facts.get(k, 0) / old[k] - 1:+.0%})' if old.get(k) else '')
        look = (
            'nothing to compare with'
            if s not in most
            else 'the same'
            if most[s] <= 0.001
            else f'up to {most[s]:.0%} of a photo is different'
        )
        lines.append(
            f'| {s} | {"**" + "; ".join(problems).replace("|", "/") + "**" if problems else "ok"} | {look} | {tri} | {facts.get("seconds")} s |'
        )
    with open(os.path.join(out, 'report.html'), 'w', encoding='utf-8') as f:
        f.write(
            f'<!doctype html><meta charset="utf-8"><title>Before and now</title><style>{STYLE}</style><h1>Before and now</h1><p>Before: {html.escape(before.where)}. '
            + ' · '.join(f'<a href="#{s}">{s}</a>' for s in scenes)
            + '</p>'
            + '\n'.join(page)
        )
    table = (
        '| Scene | Check | Look | Triangles, closest level | Build |\n|---|---|---|---|---|\n' + '\n'.join(lines) + '\n'
    )
    with open(os.path.join(out, 'summary.md'), 'w', encoding='utf-8') as f:
        f.write(table)
    print('\n' + table)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('scenes', nargs='*', metavar='scene')
    p.add_argument('--against', default='origin/looks')
    p.add_argument('--out', default=os.path.join(ROOT, 'out', 'looks'))
    p.add_argument('--jobs', type=int, default=max(1, (os.cpu_count() or 2) // 2))
    a = p.parse_args()
    scenes = a.scenes or SCENES
    if set(scenes) - set(SCENES):
        p.error(f'scenes: {", ".join(SCENES)}')
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    if os.path.isdir(a.against) and os.path.samefile(a.against, out):
        p.error('--against and --out are the same folder')
    if a.against == 'origin/looks':
        subprocess.run(
            ['git', 'fetch', '-q', '--depth', '1', 'origin', '+looks:refs/remotes/origin/looks'],
            check=False,
            cwd=ROOT,
            capture_output=True,
        )
    for f in os.listdir(out):
        if f.endswith('.jpg') and f.split('_')[0] in scenes:
            os.remove(os.path.join(out, f))
    before = Before(a.against)
    result = {}
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        jobs = {pool.submit(build, s, out): s for s in scenes}
        for j in concurrent.futures.as_completed(jobs):
            s = jobs[j]
            result[s] = j.result()
            print(f'{s}: {result[s][0]["seconds"]} s, {"; ".join(result[s][2]) or "ok"}', flush=True)
    known = {}
    if os.path.exists(os.path.join(out, 'facts.json')):
        with open(os.path.join(out, 'facts.json'), encoding='utf-8') as f:
            known = json.load(f)
    with open(os.path.join(out, 'facts.json'), 'w', encoding='utf-8') as f:
        json.dump({**known, **{s: r[0] for s, r in result.items()}}, f, indent=1)
    report(scenes, result, before, out)
    print(os.path.join(out, 'report.html'))
    sys.exit(any(r[2] for r in result.values()))


if __name__ == '__main__':
    main()
