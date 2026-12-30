"""JSON files between the steps. A file is written beside its place and moved there when it is whole, so that a stop, or a full
disk, never leaves half of one for the next step."""

import json, os
from typing import Any


def read_json(path: str | os.PathLike) -> Any:
    """what a JSON file holds"""
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def write_text(path: str | os.PathLike, text: str) -> None:
    """the whole file or none"""
    part = f'{os.fspath(path)}.part'
    try:
        with open(part, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(part, path)
    except BaseException:
        if os.path.exists(part):
            os.remove(part)
        raise


def write_json(path: str | os.PathLike, data: Any, **how: Any) -> None:
    """how: as for json.dumps"""
    write_text(path, json.dumps(data, **how))


def write_if_new(path: str | os.PathLike, text: str) -> bool:
    """keeps the file, and its date, when it says the same already; -> was it written?"""
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return False
    write_text(path, text)
    return True
