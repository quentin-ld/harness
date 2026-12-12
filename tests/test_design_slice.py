"""The design slice, executed against a mockup the way a project meets one.

The structural checks in `test_runtime.py` can prove the command dispatches;
they cannot prove the slice answers. This module renders
`bin/design-slice.php` and runs it against a fixture mockup on the host's
PHP, and asserts what defines the slice: the sections are cut past the
wrapper chain (the `.page > .inner` dividers never become rows), the effects
table names every kind the mockup carries with the `needs` column pre-filled,
the repeats note appears where the design repeats a unit, and a filled table
is protected -- a second run without `--force` changes nothing and exits 0.

Skipped where PHP is absent from the host: the slice needs no WordPress, no
database and no Node, so the skip reasons are short and honest.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness.render import render_tokens

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "sources/common/runtime/bin__design-slice.php"

MOCKUP = """<!doctype html>
<html><head><meta charset="utf-8"><title>Home</title>
<style>
@keyframes marquee-slide { from { transform: translateX(0); } }
.site-header { position: sticky; top: 0; }
.promo { animation: marquee-slide 22s linear infinite; }
.card:hover { transition: transform .2s ease; }
@media (max-width: 768px) { .hero { flex-direction: column; } }
</style></head>
<body>
<div class="page"><div class="inner">
<header id="site-header" class="site-header"><nav><ul><li><a href="/">Home</a></li></ul></nav></header>
<section class="hero"><h1>Fresh flowers</h1><p>Seasonal stems.</p><img src="hero.jpg" alt=""></section>
<section class="usps"><div class="usp">One</div><div class="usp">Two</div><div class="usp">Three</div></section>
<section class="quotes"><div class="marquee-track"><div class="q">Great</div><div class="q">Wow</div></div></section>
<footer class="site-footer"><p>(c) 2026</p></footer>
</div></div>
</body></html>
"""


class DesignSliceShapeTest(unittest.TestCase):
    """Everything that can break silently, held by the source text."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = render_tokens(
            SOURCE.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "test"},
        )

    def test_the_plan_vocabulary_is_the_ladder_the_skills_teach(self) -> None:
        # The plan column accepts exactly the preference ladder, in order:
        # a plugin block sits between the pattern family and the template
        # part (a mockup's form is a plugin block, never a custom one), and
        # a custom block is a last resort the table names as one.
        self.assertIn(
            "native blocks · pattern · synced pattern · pattern+overrides · plugin block · template part · custom block (last resort)",
            self.text,
        )

    def test_the_sync_arbitration_is_linked_where_the_plan_is_chosen(self) -> None:
        # The sync terms are a decision the plan column implies, so the
        # rendered table points at the arbitration the wp-patterns skill
        # carries, and names the default term — the one a plan row falls
        # back to when nobody decides.
        self.assertIn("composition sync term", self.text)
        self.assertIn("file + overrides as the default", self.text)

    def test_the_table_is_a_map_not_a_gate(self) -> None:
        # The honest sentence: roundtrip and validate judge the markup the
        # plan produces, and a slice that forgot that would promise a check
        # it cannot make.
        self.assertIn("This file is a map, not a gate", self.text)
        self.assertIn("judge the markup this plan produces", self.text)

    def test_a_filled_table_is_work_the_slice_never_throws_away(self) -> None:
        self.assertIn("--force is the explicit way to throw it away", self.text)
        self.assertIn("already exists", self.text)

    def test_the_cache_is_a_cache(self) -> None:
        self.assertIn(".cache/design-slice.json", self.text)

    def test_sticky_needs_say_what_no_block_sets_it(self) -> None:
        # The pre-filled `needs` for sticky is the fact the plan column
        # starts from: no block setting sets position sticky, so the theme
        # ships a class. The same honesty covers fixed and the JS decisions.
        self.assertIn("no block setting sets position: sticky", self.text)
        self.assertIn("js decision (interactivity API) or drop", self.text)


@unittest.skipUnless(shutil.which("php"), "php is not on this machine")
class DesignSliceRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        (root / "bin").mkdir()
        script = render_tokens(
            SOURCE.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "test"},
        )
        (root / "bin" / "design-slice.php").write_text(script, encoding="utf-8")
        (root / "mockups").mkdir()
        (root / "mockups" / "home.html").write_text(MOCKUP, encoding="utf-8")
        cls.root = root
        # One slice before the assertions: every test then reads a state the
        # fixture alone produced, and no test depends on another's alphabet.
        result = subprocess.run(
            ["php", "bin/design-slice.php", "mockups/"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    def run_slice(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["php", "bin/design-slice.php", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def fresh_table(self) -> str:
        """The table as the fixture alone writes it, whatever ran before."""
        result = self.run_slice("--force", "mockups/")
        assert result.returncode == 0, result.stdout + result.stderr
        return (self.root / "docs" / "design-slice.md").read_text(encoding="utf-8")

    def test_the_sections_are_cut_past_the_wrapper_chain(self) -> None:
        table = self.fresh_table()
        # The `.page > .inner` wrappers are the design's packaging, not rows.
        self.assertNotIn("`div.inner`", table)
        self.assertIn("`header#site-header.site-header`", table)
        self.assertIn("`section.hero`", table)
        self.assertIn("`footer.site-footer`", table)

    def test_every_effect_kind_the_mockup_carries_is_a_row(self) -> None:
        table = self.fresh_table()
        self.assertIn("| sticky |", table)
        self.assertIn("| keyframes |", table)
        self.assertIn("| transition |", table)
        self.assertIn("| js-behaviour |", table)

    def test_the_repeating_unit_is_named(self) -> None:
        table = self.fresh_table()
        self.assertIn("repeats ×3: div.usp", table)

    def test_the_breakpoints_and_the_reality_are_reported(self) -> None:
        table = self.fresh_table()
        self.assertIn("Breakpoints: 768px", table)
        self.assertIn("1 `<style>` block(s)", table)

    def test_the_inventory_lands_in_the_cache(self) -> None:
        self.fresh_table()
        inventory = json.loads(
            (self.root / ".cache" / "design-slice.json").read_text(encoding="utf-8")
        )
        mockup = inventory["mockups"]["mockups/home.html"]
        self.assertEqual(len(mockup["sections"]), 5)
        kinds = {effect["kind"] for effect in mockup["effects"]}
        self.assertIn("sticky", kinds)
        self.assertIn("keyframes", kinds)
        self.assertIn("js-behaviour", kinds)

    def test_hidden_directories_are_tooling_never_mockups(self) -> None:
        # The real peashup export (2026-12-12) shipped its pages beside a
        # .file-versions archive holding 146 historical versions of them;
        # the first slice of that folder read 152 mockup files and 1566
        # sections. A hidden directory is the design tool's own storage:
        # slicing it slices pages that no longer exist.
        archive = self.root / "mockups" / ".file-versions"
        archive.mkdir()
        (archive / "0001-home-v1.html").write_text(MOCKUP, encoding="utf-8")
        table = self.fresh_table()
        self.assertNotIn(".file-versions", table)
        inventory = json.loads(
            (self.root / ".cache" / "design-slice.json").read_text(encoding="utf-8")
        )
        self.assertEqual(list(inventory["mockups"]), ["mockups/home.html"])

    def test_the_check_reads_the_plan_against_the_catalogue(self) -> None:
        # A filled plan names block slugs; the check is the plan's
        # proofreading: every ns/name in the plan and notes cells must
        # exist in the live catalogue, and a remembered-from-another-
        # machine name is a finding, not a failure.
        self.fresh_table()
        (self.root / ".cache").mkdir(exist_ok=True)
        (self.root / ".cache" / "blocks-catalog.json").write_text(
            '{"blocks": {"core/group": {}, "core/heading": {}}}',
            encoding="utf-8",
       	)
        table = (self.root / "docs" / "design-slice.md").read_text(encoding="utf-8")
        first_row = table.split("\n")[-1]  # the last line is the empty-tail row
        lines = table.split("\n")
        for i, line in enumerate(lines):
            if line.startswith("| 1 |"):
                cells = line.split("|")
                cells[-3] = " native blocks: core/group core/heading woocommerce/price "
                lines[i] = "|".join(cells)
                break
        (self.root / "docs" / "design-slice.md").write_text("\n".join(lines), encoding="utf-8")

        result = self.run_slice("--check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1 plan row(s), 3 block name(s) against 2 catalogue type(s)", result.stdout)
        self.assertIn("NOT IN CATALOGUE: woocommerce/price", result.stdout)
        self.assertNotIn("NOT IN CATALOGUE: core/group", result.stdout)

    def test_the_check_without_a_catalogue_says_so(self) -> None:
        self.fresh_table()
        (self.root / ".cache" / "blocks-catalog.json").unlink(missing_ok=True)
        result = self.run_slice("--check")
        self.assertEqual(result.returncode, 0)
        self.assertIn("run: bin/harness blocks", result.stderr)

    def test_dotdot_in_the_subject_is_a_path_not_a_hidden_directory(self) -> None:
        # The hidden-directory rule first matched `..` too, so a relative
        # subject (`../../../mockups`, the way a theme inside wp-content
        # names a folder at the docroot) found no mockup at all and the
        # slice reported "nothing to slice" on a folder full of pages.
        result = self.run_slice("--force", "mockups/../mockups/")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1 mockup file(s)", result.stdout)

    def test_a_second_run_without_force_changes_nothing(self) -> None:
        table = self.root / "docs" / "design-slice.md"
        table.write_text("# filled by the integration\n", encoding="utf-8")
        result = self.run_slice("mockups/")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(
            table.read_text(encoding="utf-8"), "# filled by the integration\n"
        )

    def test_force_is_the_explicit_regeneration(self) -> None:
        result = self.run_slice("--force", "mockups/")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        table = (self.root / "docs" / "design-slice.md").read_text(encoding="utf-8")
        self.assertIn("| sticky |", table)

    def test_a_missing_path_is_misuse_not_a_silent_green(self) -> None:
        result = self.run_slice("nope/")
        self.assertEqual(result.returncode, 1)
        self.assertIn("does not exist", result.stderr)

    def test_no_arguments_is_misuse(self) -> None:
        result = self.run_slice()
        self.assertEqual(result.returncode, 1)
        self.assertIn("usage:", result.stderr)
