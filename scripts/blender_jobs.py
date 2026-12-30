"""Starts Blender for the blocks of a district or an airport, several at a time, and notices when one fails."""

import concurrent.futures, importlib.util, os, shutil, subprocess, sys, sysconfig, time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
from files import read_json, write_text

MEMORY = 6.5  # GB that one Blender with a block of 100 m needs at most


def at_once() -> int:
    """how many Blenders this computer takes: two processors and MEMORY for each"""
    try:
        free = os.sysconf('SC_PAGE_SIZE') * os.sysconf('SC_PHYS_PAGES') / 1e9
    except (AttributeError, ValueError):  # Windows
        import ctypes

        class Status(ctypes.Structure):
            _fields_ = [('length', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [
                (k, ctypes.c_ulonglong)
                for k in ('total', 'free', 'page', 'page_free', 'virtual', 'virtual_free', 'extended')
            ]

        s = Status()
        s.length = ctypes.sizeof(Status)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))  # type: ignore[attr-defined]
        free = s.total / 1e9
    return max(1, min((os.cpu_count() or 2) // 2, int(free / MEMORY)))


def command(script: str, blender: str | None = None) -> list[str]:
    """the call that runs a script of blender/, without its own arguments: with that Blender, else with the package bpy, else with
    the Blender that is installed. A Python error inside Blender counts as a failure too"""
    if not blender and importlib.util.find_spec('bpy') is None:
        blender = shutil.which('blender')
        if not blender:
            sys.exit('Blender is missing: --blender <executable>, or Python with the bpy package')
    if not blender:
        return [sys.executable, script]
    if not shutil.which(blender):
        sys.exit(f'{blender} is no program: --blender <executable>')
    return [blender, '-b', '--factory-startup', '--python-exit-code', '1', '--python', script]


@dataclass
class Job:
    """one block: its plan and the model it becomes"""

    id: str
    plan: str
    glb: str
    stamp: str  # what the model depends on; kept beside it, so the same is not built twice
    size: float = 0.0  # the fullest are built first
    failed: str = ''  # why there is no model

    @property
    def done(self) -> str:
        return f'{os.path.splitext(self.plan)[0]}.done'

    @property
    def log(self) -> str:
        return f'{os.path.splitext(self.plan)[0]}.log'

    def built(self) -> bool:
        if not (os.path.exists(self.done) and os.path.exists(self.glb)):
            return False
        with open(self.done, encoding='utf-8') as f:
            return f.read() == self.stamp


def last_error(log: str) -> str:
    """the line of a log that says best what went wrong"""
    with open(log, encoding='utf-8', errors='replace') as f:
        lines = [q.strip() for q in f if q.strip()]
    named = [q for q in lines if q.partition(':')[0].endswith(('Error', 'Exception', 'Exit'))]
    return (named or lines or ['nothing in its log'])[-1][:300]


def build_one(start: Sequence[str], job: Job) -> None:
    """the old model goes first, and the stamp comes last: a stop in between leaves nothing that looks finished"""
    base = os.path.splitext(job.glb)[0]
    for f in (job.glb, job.done, base + '.report.json'):
        if os.path.exists(f):
            os.remove(f)
    with open(job.log, 'w', encoding='utf-8') as log:
        # (the pictures as they are: whoever makes the tiles compresses them once)
        r = subprocess.run(
            [*start, '--', job.plan, base, '--no-webp'],
            cwd=ROOT,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=False,
            env={**os.environ, 'GENERATOR_PACKAGES': sysconfig.get_path('platlib')},  # (runner.packages)
        )
    for f in (base + '.blend', base + '.blend1'):
        if os.path.exists(f):
            os.remove(f)
    if r.returncode or not os.path.exists(job.glb):
        why = last_error(job.log)
        job.failed = f'{job.id}: {why} (exit code {r.returncode}, {job.log})'
        if os.path.exists(job.glb):  # half of one is worse than none
            os.remove(job.glb)
        return
    write_text(job.done, job.stamp)


def warnings(job: Job) -> list[str]:
    """what the build reports about a model that was made nevertheless; the report goes to the plan"""
    path = os.path.splitext(job.glb)[0] + '.report.json'
    if not os.path.exists(path):
        return []
    report = read_json(path)
    os.replace(path, f'{os.path.splitext(job.plan)[0]}.report')
    return [
        f'{job.id}: {name.replace("_", " ")}: {report[name]}'
        for name in ('missing_walls', 'walled_up')
        if report.get(name)
    ]


def build(
    start: Sequence[str], jobs: Sequence[Job], n: int, say: Callable[[str], None] = lambda s: print(s, flush=True)
) -> None:
    """the models, n at a time; those that are there already stay. Ends the program when one of them could not be made"""
    todo = sorted((j for j in jobs if not j.built()), key=lambda j: -j.size)
    say(f'{len(jobs)} blocks, {len(jobs) - len(todo)} of them already built; {n} at a time')
    t0 = time.time()
    with concurrent.futures.ThreadPoolExecutor(max(1, n)) as pool:
        running = {pool.submit(build_one, start, j): j for j in todo}
        for i, r in enumerate(concurrent.futures.as_completed(running), 1):
            r.result()
            say(f'  block {i}/{len(todo)}, {time.time() - t0:.0f} s')
            for line in warnings(running[r]):
                say(f'  WARNING {line}')
    failed = [j.failed for j in todo if j.failed]
    if failed:
        sys.exit(
            'Blender could not build:\n  ' + '\n  '.join(failed) + '\nThe same call again builds only what is missing.'
        )
