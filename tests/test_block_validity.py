"""The save() oracle, executed against the real site's own block library.

The structural checks in `test_runtime.py` can prove the command dispatches;
they cannot prove the oracle answers. This module runs the rendered
`bin/check-block-validity.mjs` against a WordPress install that exists on this
machine and a project whose `node_modules` carries jsdom, and asserts the two
outcomes that define the gate: a template that saves cleanly reports 0
invalid and exits 0, and a `core/button` hand-written with a `<p>` in place of
the anchor reports `core/button` invalid and exits 1 -- the exact failure the
editor renders as "This block contains unexpected or invalid content".

Skipped, with the reason printed, wherever the pieces are absent: a fresh
clone with no site checked out above it, no Node, or no `npm install` run.
The skip is the gate's own contract (a heavy check that cannot run reports,
never fails), honoured here rather than worked around.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness.registry import DEFAULT_SITE, load_projects
from harness.render import render_tokens

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "sources/common/runtime/bin__check-block-validity.mjs"
FIXTURES = REPO / "tests/fixtures/block-validity"

#: The site the fleet lives inside, whose `wp-includes/js/dist` is the oracle.
WP_ROOT = DEFAULT_SITE


def jsdom_project() -> Path | None:
    """The first fleet project whose `node_modules` carries jsdom, or None.

    jsdom is a transitive dependency of `@wordpress/scripts`, so the first
    project that ran `npm install` answers; the oracle is tied to no project
    in particular on purpose.
    """
    if not (WP_ROOT / "wp-config.php").exists():
        return None
    try:
        projects, _skipped = load_projects()
    except Exception:
        return None
    for project in projects:
        if (project.root / "node_modules" / "jsdom").is_dir():
            return project.root
    return None


JSDOM_PROJECT = jsdom_project()


@unittest.skipUnless(shutil.which("node"), "node is not on this machine")
@unittest.skipUnless(
    (WP_ROOT / "wp-includes/js/dist/blocks.js").is_file(),
    "no WordPress site at the fleet root",
)
@unittest.skipUnless(JSDOM_PROJECT is not None, "no project in the fleet carries jsdom under node_modules")
class BlockValidityGateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        script = render_tokens(SOURCE.read_text(encoding="utf-8"), {"HARNESS_VERSION": "0.0.0"})
        (root / "check-block-validity.mjs").write_text(script, encoding="utf-8")
        for name in ("valid.html", "broken.html"):
            shutil.copyfile(FIXTURES / name, root / name)
        cls.root = root

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def run_gate(self, *files: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["node", str(self.root / "check-block-validity.mjs"), *files],
            capture_output=True,
            text=True,
            cwd=JSDOM_PROJECT,
            timeout=120,
            check=False,
        )

    def test_a_template_that_saves_cleanly_passes(self) -> None:
        result = self.run_gate(str(self.root / "valid.html"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("0 invalid", result.stdout)
        self.assertIn("types from", result.stdout, "the report names the library it loaded")

    def test_a_button_written_as_a_paragraph_is_invalid(self) -> None:
        result = self.run_gate(str(self.root / "broken.html"))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("[invalid]", result.stdout)
        self.assertIn("core/button", result.stdout)
        # The two paragraphs save cleanly, so they appear in neither verdict:
        # a report that failed everything would be a report that proved
        # nothing. The invalid lines are the report's own list, read back.
        invalid_lines = [line for line in result.stdout.splitlines() if "[invalid]" in line]
        self.assertEqual([line.split("[invalid]")[1].strip().split(" ")[0] for line in invalid_lines], ["core/button"])
