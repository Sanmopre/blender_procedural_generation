"""Files are whole or not there; what a stop left broken is found and made again (scripts/files.py, stamps.py)."""

import os, time

import pytest
from PIL import Image

import files, stamps


def test_a_failed_write_keeps_the_old_file(tmp_path):
    p = tmp_path / 'plan.json'
    files.write_json(p, {'a': 1})
    with pytest.raises(TypeError):
        files.write_json(p, {'a': object()})
    with pytest.raises(UnicodeEncodeError):
        files.write_text(p, 'half \ud800')
    assert files.read_json(p) == {'a': 1}
    assert os.listdir(tmp_path) == ['plan.json']


def test_an_unchanged_file_keeps_its_date(tmp_path):
    p = tmp_path / 'block.json'
    assert files.write_if_new(p, 'ñ')
    os.utime(p, (1000, 1000))
    assert not files.write_if_new(p, 'ñ')
    assert os.path.getmtime(p) == 1000
    assert files.write_if_new(p, 'n')


def test_comments_and_line_breaks_do_not_change_the_hash(tmp_path):
    p = tmp_path / 'kit.py'

    def h(text):
        p.write_text(text, encoding='utf-8')
        return stamps.source_hash([str(p)])

    a = h('def f(x):\n    return x + 1\n')
    assert h('# a comment\ndef f(x):\n    """what it does"""\n    return (x +\n            1)\n') == a
    assert h('def f(x: int) -> int:\n    return x + 1\n') == a
    more = 'from typing import TYPE_CHECKING\n\nif TYPE_CHECKING:\n    import bpy\n\n'
    assert h(more + 'def f(x: bpy.types.Mesh) -> int:\n    return x + 1\n') == a
    assert h('n: int = 1\n') == h('n = 1\n') != h('n = 2\n')
    assert h('def f(x):\n    return x + 2\n') != a
    assert h('def f(x):\n    return "a"\n') != h('def f(x):\n    return "b"\n')
    q = tmp_path / 'list.json'
    q.write_text('{}')
    assert stamps.source_hash([str(q)]) != stamps.source_hash([])


def test_half_pictures_are_removed(tmp_path):
    for name in ('old', 'whole', 'half'):
        Image.effect_noise((64, 64), 40).save(tmp_path / f'{name}.png')
    for name in ('old', 'half'):
        data = (tmp_path / f'{name}.png').read_bytes()
        (tmp_path / f'{name}.png').write_bytes(data[: len(data) // 2])
    os.utime(tmp_path / 'old.png', (1000, 1000))
    gone = stamps.drop_broken(str(tmp_path), time.time() - 60)
    assert [os.path.basename(p) for p in gone] == ['half.png']  # (the old one is not from the run that was stopped)
    assert (tmp_path / 'whole.png').exists()


def test_pictures_are_made_once_and_again_after_a_stop(tmp_path, monkeypatch):
    import district

    calls = []
    monkeypatch.setattr(district, 'ROOT', str(tmp_path))
    stamp = str(tmp_path / 'textures' / 'generated' / 'made_for.txt')

    def make(*a):
        calls.append(a)
        Image.effect_noise((64, 64), 40).save(tmp_path / 'textures' / 'b.png')
        if a == ('stopped',):
            data = (tmp_path / 'textures' / 'b.png').read_bytes()
            (tmp_path / 'textures' / 'b.png').write_bytes(data[:200])
            raise KeyboardInterrupt

    monkeypatch.setattr(district, 'run', make)
    with pytest.raises(KeyboardInterrupt):
        district.make_once(stamp, 'v1', [['stopped']])
    assert not os.path.exists(stamp)
    monkeypatch.setattr(district, 'run', lambda *a: calls.append((a, os.path.exists(tmp_path / 'textures' / 'b.png'))))
    district.make_once(stamp, 'v1', [['again']])
    assert calls[-1] == (('again',), False)  # the half picture was gone before the second run
    district.make_once(stamp, 'v1', [['never']])
    assert calls[-1] == (('again',), False)
    assert os.listdir(tmp_path / 'textures' / 'generated') == ['made_for.txt']
