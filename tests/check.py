"""Everything that can be said about the code without running it: python tests/check.py [--fix]

  format   ruff format: one way to write it (--fix writes it so)
  lint     ruff check: mistakes and leftovers (rules in pyproject.toml)
  types    mypy: the types that are written down are used the right way

The tests themselves: python -m pytest tests
"""

import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    fix = '--fix' in sys.argv[1:]
    steps = {
        'format': ['ruff', 'format', *([] if fix else ['--check']), '.'],
        'lint': ['ruff', 'check', *(['--fix'] if fix else []), '.'],
        'types': ['mypy', 'scripts', 'blender'],
    }
    failed = []
    for name, call in steps.items():
        print(f'--- {name}', flush=True)
        if subprocess.run([sys.executable, '-m', *call], cwd=ROOT, check=False).returncode:
            failed.append(name)
    if failed:
        sys.exit(f'failed: {", ".join(failed)}')


if __name__ == '__main__':
    main()
