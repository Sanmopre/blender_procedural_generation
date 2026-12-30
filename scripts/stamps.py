"""What has to be made again: hashes of the code that something was made with, and a look for files that a stop left broken."""

import ast, hashlib, os, zipfile
from collections.abc import Iterable


class _Bare(ast.NodeTransformer):
    """takes descriptions and types out of a program"""

    def generic_visit(self, node: ast.AST) -> ast.AST:
        super().generic_visit(node)
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
        if isinstance(node, ast.ImportFrom) and node.module in ('__future__', 'typing', 'collections.abc'):
            return ast.Pass()
        if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == 'TYPE_CHECKING':
            return ast.Pass()
        if isinstance(node, ast.FunctionDef):
            node.returns = None
        if isinstance(node, ast.arg):
            node.annotation = None
        if isinstance(node, ast.AnnAssign) and node.value is not None:
            return ast.Assign(targets=[node.target], value=node.value, type_comment=None)
        return node


def source_hash(paths: Iterable[str]) -> str:
    """one hash of these files. Of Python code only what it does counts: a comment, a description, a type or another line break
    changes nothing, so it does not make a city be built again"""
    h = hashlib.sha256()
    for p in paths:
        if not os.path.exists(p):
            continue
        with open(p, 'rb') as f:
            data = f.read()
        if p.endswith('.py'):
            tree = _Bare().visit(ast.parse(data))
            tree.body = [node for node in tree.body if not isinstance(node, ast.Pass)]
            data = ast.dump(tree).encode()
        h.update(os.path.basename(p).encode() + b'\0' + hashlib.sha256(data).digest())
    return h.hexdigest()


def says(path: str, text: str) -> bool:
    """is this in the file?"""
    if not os.path.exists(path):
        return False
    with open(path, encoding='utf-8') as f:
        return f.read() == text


def is_whole(path: str) -> bool:
    """can this picture, or archive of numbers, be read to its end?"""
    from PIL import Image

    end = os.path.splitext(path)[1].lower()
    try:
        if end in ('.jpg', '.png', '.webp'):
            with Image.open(path) as im:
                im.load()
        elif end == '.npz':
            with zipfile.ZipFile(path) as z:
                return z.testzip() is None
    except (OSError, SyntaxError, zipfile.BadZipFile):
        return False
    return True


def drop_broken(folder: str, since: float) -> list[str]:
    """removes the pictures written after that time that are not whole -> their paths"""
    gone = []
    for d, _, names in os.walk(folder):
        for p in (os.path.join(d, n) for n in names):
            if os.path.getmtime(p) >= since and not is_whole(p):
                os.remove(p)
                gone.append(p)
    return gone
