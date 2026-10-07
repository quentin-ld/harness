#!/usr/bin/env python3
"""Run the unittest modules side by side, one process each.

`python3 -m unittest discover -s tests -t .` runs fifteen modules in one
interpreter, one after another, and the suite is the generator's whole gate — so
its wall clock is the gate's. The modules are independent of each other, so they
can run at once, and this does that.

**One process per module, not one thread.** `tests/test_project.py` patches
`subprocess.run` globally to count the spawns `_git` makes, and
`tests/test_runtime.py` spawns bash for a living; in one interpreter those two
race, and the count a test asserts is another test's call. A process each makes
the modules actually independent: their globals are their own, their temporary
directories come from `tempfile` as before, and every module's output is
attributable to the module that printed it.

Usage:
    python3 tools/run-tests.py [--workers N] [-v]

Exit status is 0 only when every module passed, so this is a gate and not a
convenience. `--sequential` runs them the way `unittest discover` does, which is
how the speedup is measured against the thing it replaces.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"

# Four is this fleet's machine: four physical cores — `cpu0`-`cpu3` are one
# thread of each, `cpu4`-`cpu7` their siblings — where `nproc` reports 8. It is
# a constant for the same reason `PHPCS_PARALLEL` is: a pool is sized once, and
# reading `nproc` here would size it from a number the register has measured as
# not mattering.
DEFAULT_WORKERS = 4

RAN_RE = re.compile(r"^Ran (\d+) tests?", re.MULTILINE)


def modules(tests_dir: Path) -> list[str]:
    """Every `tests/test_*.py` under `tests_dir`, by dotted module name, sorted.

    The dotted name assumes `tests_dir` is `tests/` in this repository — which
    is what `main` passes unless `--tests-dir` says otherwise, and what the test
    for this runner uses to point it at a fake suite.
    """
    return [f"tests.{path.stem}" for path in sorted(tests_dir.glob("test_*.py"))]


def run_module(name: str, tests_dir: Path) -> tuple[str, int, float, str]:
    """One module in its own interpreter. Returns (name, exit, seconds, output)."""
    started = time.perf_counter()
    # The module is named `tests.<stem>`, so the directory it lives in has to be
    # importable as `tests` — which is `ROOT` for the real suite and the fake
    # suite's parent otherwise.
    parent = tests_dir.parent
    result = subprocess.run(
        [sys.executable, "-m", "unittest", name],
        cwd=parent,
        capture_output=True,
        text=True,
        env=dict(os.environ, PYTHONPATH=str(parent)),
    )
    elapsed = time.perf_counter() - started
    return name, result.returncode, elapsed, result.stdout + result.stderr


def tests_run(output: str) -> int:
    match = RAN_RE.search(output)
    return int(match.group(1)) if match else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help=f"modules to run at once (default {DEFAULT_WORKERS})",
    )
    parser.add_argument(
        "--sequential",
        action="store_true",
        help="one at a time, the way `unittest discover` runs them",
    )
    parser.add_argument(
        "--tests-dir",
        default=str(TESTS),
        help="the directory holding tests/test_*.py (default tests/)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="print each module's output")
    args = parser.parse_args()

    tests_dir = Path(args.tests_dir).resolve()
    names = modules(tests_dir)
    if not names:
        print(f"no test modules found under {tests_dir}", file=sys.stderr)
        return 2

    started = time.perf_counter()
    if args.sequential:
        results = [run_module(name, tests_dir) for name in names]
    else:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            results = list(pool.map(lambda name: run_module(name, tests_dir), names))
    wall = time.perf_counter() - started

    # Sorted back into the order the modules were named, so two runs print the
    # same thing however the pool happened to schedule them.
    results.sort(key=lambda row: names.index(row[0]))

    failed = []
    total = 0
    for name, code, elapsed, output in results:
        total += tests_run(output)
        if code != 0:
            failed.append(name)
        if args.verbose or code != 0:
            # The module's own output, under its own name: a failure has to be
            # readable here without going back to run the module by itself.
            print(f"\n===== {time.strftime('%H:%M:%S')} {name} "
                  f"({elapsed:.1f}s, exit {code}) =====")
            print(output.rstrip())

    workers = 1 if args.sequential else max(1, args.workers)
    print(
        f"\n{len(results)} module(s), {total} test(s), {wall:.1f}s "
        f"with {workers} worker(s)"
    )
    if failed:
        print(f"FAILED: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
