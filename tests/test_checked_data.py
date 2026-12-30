"""Files with mistakes stop the step that reads them, and the message says where the mistake is (scripts/plans.py)."""

import copy, glob, json, os, subprocess, sys

import pytest

import plans
from conftest import ROOT
from files import read_json, write_json, write_text


def style():
    return read_json(os.path.join(ROOT, 'styles', 'suburb.json'))


def test_the_styles_of_the_repository_are_right():
    for f in glob.glob(os.path.join(ROOT, 'styles', '*.json')):
        assert plans.problems(read_json(f), plans.Style) == [], f


def change(path, value):
    """a style with one thing changed; None: without it"""
    d = style()
    *way, last = path
    q = d
    for k in way:
        q = q[k]
    if value is None:
        del q[last]
    else:
        q[last] = value
    return d


@pytest.mark.parametrize(
    'path, value, words',
    [
        (['street', 'peeple'], 2, '.street.peeple: there is no such key (did you mean people?)'),
        (['street', 'cars'], 'many', ".street.cars: 'many' is no number"),
        (['street', 'trees'], ['oka'], ".street.trees[0]: there is no species 'oka' (did you mean oak?)"),
        (['street', 'clutter'], {'graffitti': 1}, '.street.clutter.graffitti: there is no such key'),
        (['buildings', 'families'], {'hous': 1}, ".buildings.families.hous: there is no family 'hous'"),
        (['buildings', 'trades'], {'pubs': 1}, ".buildings.trades.pubs: there is no trade 'pubs' (did you mean pub?)"),
        (['buildings', 'all'], {'wall_matt': 3}, '.buildings.all.wall_matt: there is no such key'),
        (['look'], {'asfalt': 'setts'}, ".look.asfalt: there is no surface 'asfalt' (did you mean asphalt?)"),
        (['layout', 'corners', 'ne', 'things'], [{'kit': 'fontain', 'at': [1, 2]}], "there is no kit 'fontain'"),
        (
            ['layout', 'corners', 'ne', 'things'],
            [{'kit': 'mailbox', 'at': [1, 2], 'nmu': 3}],
            'the kit mailbox has no parameter nmu',
        ),
        (['name'], None, '.name: is missing'),
        (['shots'], [1], '.shots: [1] is no object'),
    ],
)
def test_a_mistake_in_a_style_is_found_and_named(path, value, words):
    found = plans.problems(change(path, value), plans.Style)
    assert len(found) == 1
    assert words in found[0]


def test_pieces_are_compared_with_the_code_of_the_kits():
    ok = {'bid': 0, 'k': 'mailbox|{"num": 3}', 'p': [0, 0, 0], 's': [1, 1, 1], 'yaw': 0.0}
    assert plans.problems(ok, plans.Decor) == []
    for k, words in (
        ('mailbx|{}', "there is no kit 'mailbx' (did you mean mailbox?)"),
        ('mailbox|{"number": 3}', 'the kit mailbox has no parameter number'),
        ('mailbox|{"num": 3', "'mailbox|{"),
    ):
        assert words in plans.problems({**ok, 'k': k}, plans.Decor)[0]


def test_every_kit_of_the_library_is_known():
    """names and parameters come from the code; a kit that is registered in another way would be refused"""
    assert len(plans.kits()) > 200
    assert {'model', 'tree', 'street_tree', 'cutter', 'person', 'sitter', 'shop_room', 'pane'} <= set(plans.kits())
    every, needed, _ = plans.kits()['cutter']
    assert {'w', 'h', 'z'} <= every
    assert {'w', 'h'} <= needed


def test_the_lists_of_names_are_those_of_the_planners():
    import facade, families, landmarks, shops

    assert plans.names('family') == {*families.DEFAULTS, *facade.WALLS, *landmarks.FAMILIES}
    assert plans.names('trade') == set(shops.TRADES)
    assert {'asphalt', 'lawn', 'sidewalk'} <= plans.names('surface')


def test_the_check_needs_nothing_that_blender_lacks():
    """Blender's own Python has numpy, but no shapely, scipy or Pillow"""
    code = (
        'import sys; sys.path.insert(0, "scripts")\n'
        'for m in ("shapely", "scipy", "PIL"): sys.modules[m] = None\n'
        'import plans\n'
        'for k in ("family", "trade", "species", "surface", "kit", "look"): assert plans.names(k), k\n'
    )
    assert step('-c', code).stderr == ''


def step(*a):
    return subprocess.run(
        [sys.executable, *map(str, a)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=False
    )


def test_a_step_stops_at_a_wrong_style(tmp_path):
    f = tmp_path / 'mine.json'
    write_json(f, change(['street', 'peeple'], 2))
    r = step('scripts/layout.py', f, tmp_path / 'b.json', tmp_path / 's.json')
    assert r.returncode == 1
    assert 'street.peeple: there is no such key (did you mean people?)' in r.stderr
    assert not (tmp_path / 'b.json').exists()


def test_a_step_stops_when_its_input_is_missing_or_broken(tmp_path):
    r = step('scripts/layout.py', 'subrub', tmp_path / 'b.json', tmp_path / 's.json')
    assert r.returncode == 1
    assert 'there is no style subrub' in r.stderr
    assert step('scripts/prep.py', tmp_path / 'none.json', 10, tmp_path / 'out.json').returncode != 0
    write_text(tmp_path / 'half.json', '{"buildings": [')
    assert step('scripts/prep.py', tmp_path / 'half.json', 10, tmp_path / 'out.json').returncode != 0
    assert not (tmp_path / 'out.json').exists()


def test_a_place_without_buildings_says_so(tmp_path):
    write_json(tmp_path / 'b.json', {'center': [0, 0], 'buildings': []})
    r = step('scripts/prep.py', tmp_path / 'b.json', 40, tmp_path / 'out.json')
    assert r.returncode == 1
    assert 'no building with floors within 40 m' in r.stderr


def test_requests_name_what_is_wrong_and_take_newer_keys(capsys):
    import hill

    q = hill.request()
    assert plans.problems(q, plans.Request) == []
    more = {**q, 'colour_of_the_sky': 'green'}
    assert plans.check(more, plans.Request, 'request.json', lenient=True) is more
    assert 'WARNING request.json: colour_of_the_sky: there is no such key' in capsys.readouterr().out
    wrong = copy.deepcopy(q)
    del wrong['buildings'][0]['parts'][0]['floors_above']
    wrong['radius'] = '45'
    with pytest.raises(SystemExit) as e:
        plans.check(wrong, plans.Request, 'request.json', lenient=True)
    assert 'buildings[0].parts[0].floors_above: is missing' in str(e.value)
    assert "radius: '45' is no number" in str(e.value)


def test_airport_requests_follow_their_description():
    import test_airport

    q = json.loads(json.dumps(test_airport.request()))
    assert plans.problems(q, plans.AirportRequest) == []


def test_every_type_can_be_checked():
    """no annotation in plans.py that the check cannot read"""
    for name, t in vars(plans).items():
        if plans.is_typeddict(t):
            fields, needed = plans._keys(t)
            assert needed <= set(fields), name
            for k, a in fields.items():
                for v in (None, 1, 'x', [1], {'x': 1}):
                    plans.problems(v, a, k)  # (raises TypeError for a type that it does not know)
