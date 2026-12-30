"""How the scripts that run inside Blender start and end, with the program ("blender -b --python <script> -- ...") and with the
package bpy ("python <script> -- ..."). Blender itself ends with 0 when a script fails, so the exit code is set here."""

import importlib, importlib.util, os, sys, time, traceback
from collections.abc import Callable

T0 = time.time()


def log(*a: object) -> None:
    """a line with the seconds since the start"""
    print(f'[{time.time() - T0:7.1f}s]', *a, flush=True)


def packages(name: str) -> None:
    """lets a script import a package that the program Blender does not bring, from the Python that called it (blender_jobs.py). At the
    end of the search path, so Blender's own packages stay in use"""
    if importlib.util.find_spec(name) is None and (folder := os.environ.get('GENERATOR_PACKAGES')):
        sys.path.append(folder)
    try:
        importlib.import_module(name)
    except ImportError as e:
        v = '.'.join(map(str, sys.version_info[:2]))
        sys.exit(
            f'{name}: {e}. Call the script through scripts/, with a Python {v} (the one of this Blender) that has it'
        )


def arguments() -> list[str]:
    """the command line after "--" """
    return sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []


def run(main: Callable[[], None]) -> None:
    """runs main and ends the program: 0 when it came to its end, 1 (or its own code) when not. Without taking the scene apart, which
    takes longer than the build for 50,000 objects"""
    code = 0
    try:
        main()
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
    except BaseException:  # noqa: BLE001 (every one of them has to end the program with 1)
        traceback.print_exc()
        code = 1
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
