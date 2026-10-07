"""`tools/run-tests.py` — the pool that runs the unittest modules side by side.

The runner is a gate, so what is checked here is the contract that makes it one
rather than the speed: one process per module (so a module that patches
`subprocess.run` cannot count another module's calls), each module's output
attributable to the module that printed it, no two modules sharing a temporary
path, and a red module still failing the whole run.

They are driven against a fake suite by `--tests-dir`, which is why that flag
exists: pointing the pool at two three-line modules costs milliseconds, where
pointing it at the real fifteen would cost the thing being measured.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNNER = ROOT / "tools/run-tests.py"

GREEN = """\
import os
import tempfile
import unittest


class T(unittest.TestCase):
    def test_runs(self):
        with open(os.path.join(os.environ["PROBE_DIR"], "{name}.pid"), "w") as fh:
            fh.write(str(os.getpid()))
        with open(os.path.join(os.environ["PROBE_DIR"], "{name}.tmp"), "w") as fh:
            fh.write(tempfile.mkdtemp())
        print("output-from-{name}")
"""

RED = """\
import unittest


class T(unittest.TestCase):
    def test_fails(self):
        self.assertEqual(1, 2, "deliberately red")
"""


class RunTestsRunnerTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        # `run_module` imports each module as `tests.<stem>`, so the directory
        # has to be importable under that name.
        self.tests = self.root / "tests"
        self.tests.mkdir()
        (self.tests / "__init__.py").write_text("", encoding="utf-8")
        self.probe = self.root / "probe"
        self.probe.mkdir()
        self.env = dict(os.environ, PROBE_DIR=str(self.probe))

    def write(self, name: str, body: str) -> None:
        (self.tests / f"test_{name}.py").write_text(body, encoding="utf-8")

    def green(self, name: str) -> None:
        self.write(name, GREEN.format(name=name))

    def pool(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(RUNNER), "--tests-dir", str(self.tests), *args],
            capture_output=True,
            text=True,
            timeout=120,
            env=self.env,
        )

    def test_each_module_runs_in_its_own_process(self) -> None:
        # The whole reason this is processes and not threads: `test_project.py`
        # patches `subprocess.run` globally to count `_git`'s spawns, and
        # `test_runtime.py` spawns bash for a living. In one interpreter the
        # count one test asserts is another test's call.
        self.green("alpha")
        self.green("beta")
        result = self.pool()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        pids = {
            name: (self.probe / f"{name}.pid").read_text()
            for name in ("alpha", "beta")
        }
        self.assertNotEqual(pids["alpha"], pids["beta"], "the modules shared an interpreter")

    def test_no_two_modules_share_a_temporary_path(self) -> None:
        self.green("alpha")
        self.green("beta")
        result = self.pool()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        temps = {
            name: (self.probe / f"{name}.tmp").read_text()
            for name in ("alpha", "beta")
        }
        self.assertNotEqual(temps["alpha"], temps["beta"])
        for path in temps.values():
            self.assertTrue(Path(path).is_dir(), path)

    def test_each_modules_output_is_attributable(self) -> None:
        self.green("alpha")
        self.green("beta")
        result = self.pool("--verbose")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        for name in ("alpha", "beta"):
            with self.subTest(module=name):
                self.assertIn(f"tests.test_{name} ", result.stdout)
                self.assertIn(f"output-from-{name}", result.stdout)

    def test_the_whole_run_is_timed_and_counted(self) -> None:
        # The wall clock is the number this exists to move, so it is measured
        # and printed rather than inferred from the longest module.
        self.green("alpha")
        self.green("beta")
        result = self.pool()
        self.assertRegex(result.stdout, r"2 module\(s\), 2 test\(s\), \d+\.\d+s with 4 worker\(s\)")

    def test_a_red_module_fails_the_whole_run(self) -> None:
        # A parallel runner that swallows a worker's failure is a gate that has
        # stopped gating.
        self.green("alpha")
        self.write("beta", RED)
        result = self.pool()
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAILED: tests.test_beta", result.stderr)
        # And the red module's own output is there to read, under its own name.
        self.assertIn("deliberately red", result.stdout)

    def test_sequential_is_the_thing_it_is_measured_against(self) -> None:
        self.green("alpha")
        self.green("beta")
        result = self.pool("--sequential")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("with 1 worker(s)", result.stdout)
