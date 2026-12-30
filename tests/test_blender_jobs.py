"""Blender's failures are noticed: no model, half a model, an exit code, a stop (scripts/blender_jobs.py, blender/runner.py). A small Python
script takes Blender's place."""

import os, subprocess, sys

import pytest

import blender_jobs
from conftest import ROOT
from files import write_text

BUILD = """
import sys, os, json
plan, out = sys.argv[sys.argv.index('--') + 1:][:2]
what = open(plan).read()
print('building', what)
if what != 'nothing':
    open(out + '.glb', 'w').write('model of ' + what)
if what == 'gap':
    json.dump({'missing_walls': ['B7'], 'walled_up': [], 'triangles': {}}, open(out + '.report.json', 'w'))
if what == 'crash':
    raise ValueError('no such kit')
"""


@pytest.fixture
def place(tmp_path):
    write_text(tmp_path / 'build.py', BUILD)
    (tmp_path / 'out').mkdir()
    lines = []

    def build(**plans):
        jobs = []
        for name, text in plans.items():
            write_text(tmp_path / f'{name}.json', text)
            jobs.append(
                blender_jobs.Job(name, str(tmp_path / f'{name}.json'), str(tmp_path / 'out' / f'{name}.glb'), text)
            )
        lines.clear()
        blender_jobs.build([sys.executable, str(tmp_path / 'build.py')], jobs, 2, lines.append)

    build.lines, build.out = lines, tmp_path / 'out'
    return build


def test_models_are_built_once(place):
    place(a='one', b='two')
    assert (place.out / 'a.glb').read_text() == 'model of one'
    assert place.lines[0] == '2 blocks, 0 of them already built; 2 at a time'
    place(a='one', b='three')
    assert place.lines[0] == '2 blocks, 1 of them already built; 2 at a time'
    assert (place.out / 'b.glb').read_text() == 'model of three'


@pytest.mark.parametrize('how, words', [('crash', 'ValueError: no such kit (exit code 1'), ('nothing', '(exit code 0')])
def test_a_failed_block_is_named_and_built_again(place, how, words):
    with pytest.raises(SystemExit) as e:
        place(a='one', b=how)
    assert 'b: ' in str(e.value)
    assert words in str(e.value)
    assert (place.out / 'a.glb').exists()
    assert not (place.out / 'b.glb').exists()  # (what the crash left behind is no model)
    place(a='one', b='fine')
    assert place.lines[0] == '2 blocks, 1 of them already built; 2 at a time'


def test_missing_walls_are_told(place):
    place(a='gap')
    assert "  WARNING a: missing walls: ['B7']" in place.lines
    assert os.listdir(place.out) == ['a.glb']


def test_a_wrong_blender_is_refused():
    with pytest.raises(SystemExit) as e:
        blender_jobs.command('blender/build.py', '/no/such/blender')
    assert 'is no program' in str(e.value)


@pytest.mark.parametrize(
    'body, code', [('pass', 0), ('raise ValueError', 1), ('sys.exit(3)', 3), ('sys.exit("no")', 1), ('sys.exit()', 0)]
)
def test_exit_codes_of_the_scripts_inside_blender(tmp_path, body, code):
    write_text(
        tmp_path / 's.py',
        f'import sys\nsys.path.insert(0, {os.path.join(ROOT, "blender")!r})\nimport runner\ndef main():\n    {body}\nrunner.run(main)\n',
    )
    assert subprocess.run([sys.executable, tmp_path / 's.py'], capture_output=True, check=False).returncode == code
