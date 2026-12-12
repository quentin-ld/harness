"""ADR 0062 — the pattern methodology, the CSS arbitration, the gutters report.

Three commands landed together because they are one method: integrate a
mockup pattern by pattern (never page by page), put every custom rule where
the arbitration says, and prove the gutters against the mockup. The tests
here are structural, like the rest of the runtime's: they prove the commands
dispatch, that the sheet template carries the methodology's boxes, that the
pre-push gate actually refuses an unapproved pattern, and that the layout
report measures the design's two viewports and nothing else.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness.render import render_tokens

REPO = Path(__file__).resolve().parent.parent
RUNTIME = REPO / "sources/common/runtime/bin__harness"
LAYOUT = REPO / "sources/common/runtime/bin__layout-report.mjs"
CSS_AUDIT = REPO / "sources/common/runtime/bin__css-audit.php"


class PatternMethodologyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")

    def test_pattern_command_dispatches(self) -> None:
        self.assertIn('pattern) cmd_pattern "$@" ;;', self.text)
        self.assertIsNotNone(re.search(r"^cmd_pattern\(\) \{", self.text, re.MULTILINE))
        self.assertIsNotNone(re.search(r"^  bin/harness pattern ", self.text, re.MULTILINE))

    def test_unit_slugs_accept_underscores(self) -> None:
        # WooCommerce names its taxonomy templates with them:
        # templates/taxonomy-product_cat.html is a unit like any other, and
        # the sheet command must not refuse it as a bad slug.
        for cmd in ("new", "check"):
            self.assertIn(
                f"^[a-z0-9][a-z0-9_-]*$", self.text,
                f"pattern {cmd} must accept underscore unit names",
            )

    def test_sheet_template_carries_the_methodology_boxes(self) -> None:
        for label in (
            "- [ ] markup",
            "- [ ] roundtrip",
            "- [ ] validate",
            "- [ ] visual 1440x900",
            "- [ ] visual 390x844",
            "- [ ] gutters + alignment",
            "- [ ] back office parity",
            "- [ ] css arbitration",
            "- [ ] approved",
            "## Check log",
        ):
            self.assertIn(label, self.text, f"sheet template must carry {label!r}")

    def test_sheet_declares_its_sync_term_and_the_gate_requires_it(self) -> None:
        # ADR 0063's consequence: the sheet records which composition sync
        # term the unit ships as, and the gate refuses an undeclared term —
        # an arbitration nobody wrote down is an arbitration the next reader
        # re-argues.
        self.assertIn("Sync term: `", self.text)
        for term in ("file + reference", "file + overrides", "wp_block synced", "copy"):
            self.assertIn(term, self.text, f"sheet template must name {term!r}")
        gate = re.search(r"pattern_gate\(\) \{(.*?)^\}", self.text, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(gate)
        self.assertIn("Sync term", gate.group(1))

    def test_check_ticks_boxes_only_on_green_and_logs(self) -> None:
        self.assertIn('sed -i "0,/^- \\[ \\] ${tick}', self.text)
        self.assertIn("date -u +%Y-%m-%dT%H:%M:%SZ", self.text)
        self.assertIn("bin/check-block-markup.php", self.text)
        self.assertIn("bin/check-block-roundtrip.php", self.text)
        self.assertIn("bin/check-block-validity.mjs", self.text)

    def test_pre_push_gate_refuses_unapproved_patterns(self) -> None:
        verify = re.search(r"^cmd_verify\(\) \{(.*?)^\}", self.text, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(verify)
        body = verify.group(1)
        self.assertIn('docs/patterns', body)
        self.assertIn("cmd_pattern gate", body)

    def test_gate_fails_on_unticked_box_and_requires_a_check_log(self) -> None:
        gate = re.search(r"^_pattern_gate\(\) \{(.*?)^\}", self.text, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(gate)
        body = gate.group(1)
        self.assertIn("grep -q '^- \\[ \\]'", body)
        self.assertIn("grep -q '^- 20'", body)
        self.assertIn("fail \"pattern gate", body)


class CssArbitrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")
        # The audit carries the project's text domain in its file comment, the
        # same contract as the markup checker, so WPCS finds its @package.
        cls.audit = render_tokens(
            CSS_AUDIT.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "fixture"},
        )

    def test_css_command_dispatches(self) -> None:
        self.assertIn('css) cmd_css "$@" ;;', self.text)
        self.assertIsNotNone(re.search(r"^cmd_css\(\) \{", self.text, re.MULTILINE))
        self.assertIsNotNone(re.search(r"^  bin/harness css ", self.text, re.MULTILINE))

    def test_decide_prints_the_full_arbitration_table(self) -> None:
        for scope in ("token", "element", "block", "variation", "block-css", "chrome", "layout", "never"):
            self.assertIn(f"scope={scope}", self.text)
        self.assertIn("styles.elements", self.text)
        self.assertIn("styles.blocks", self.text)
        self.assertIn("assets/blocks/", self.text)
        self.assertIn("assets/css/global.css", self.text)
        self.assertIn("wp_enqueue_block_style", self.text)
        self.assertIn(".config/css-arbitration.md", self.text)

    def test_audit_enforces_the_block_styles_contract(self) -> None:
        self.assertIn("not in the wp_enqueue_block_style contract map", self.audit)
        self.assertIn("a second global stylesheet", self.audit)
        # A template-scoped sheet (the collections decision) is legitimate in
        # a subdirectory; the audit reports the scoped set, and a literal
        # scan cannot prove a conditional enqueue — functions.php composes
        # the sheet name, so the root-level ban is the provable rule.
        self.assertIn("template-scoped", self.audit)
        self.assertIn("<style", self.audit)
        self.assertIn("exit( 1 )", self.audit)

    def test_audit_skips_non_block_themes(self) -> None:
        self.assertIn("no theme.json", self.audit)

    def test_audit_inventory_sprintf_is_fully_bound(self) -> None:
        # regression: the inventory line once had 5 conversions and 4 args
        # (elements count and list merged), a fatal ArgumentCountError at run
        self.assertIn("count( $harness_elements ),", self.audit)
        self.assertIn("count( $harness_styleblocks ),", self.audit)

    def test_verify_runs_the_audit_when_synced(self) -> None:
        verify = re.search(r"^cmd_verify\(\) \{(.*?)^\}", self.text, re.MULTILINE | re.DOTALL)
        self.assertIn("bin/css-audit.php", verify.group(1))


class LayoutReportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = render_tokens(LAYOUT.read_text(encoding="utf-8"), {"HARNESS_VERSION": "0.0.0"})
        cls.runtime = RUNTIME.read_text(encoding="utf-8")

    def test_layout_command_dispatches_host_side(self) -> None:
        self.assertIn('layout) cmd_layout "$@" ;;', self.runtime)
        self.assertIn("\tvisual) ;;", self.runtime)
        self.assertIn("\tlayout) ;;", self.runtime, "layout must be host-exempt like visual (browser lives on the host)")
        self.assertIsNotNone(re.search(r"^  bin/harness layout ", self.runtime, re.MULTILINE))

    def test_the_two_viewports_and_no_others(self) -> None:
        self.assertIn("width: 1440, height: 900", self.text)
        self.assertIn("width: 390, height: 844", self.text)
        self.assertEqual(self.text.count("width: 1440"), 1)
        self.assertEqual(self.text.count("width: 390"), 1)

    def test_browser_discovered_never_downloaded(self) -> None:
        self.assertIn("HARNESS_CHROMIUM", self.text)
        self.assertIn("/usr/bin/chromium", self.text)

    def test_playwright_core_from_the_projects_own_tree(self) -> None:
        self.assertIn("createRequire", self.text)
        self.assertIn("playwright-core", self.text)
        self.assertIn("nothing is installed for you", self.text)

    def test_reads_themejson_targets_and_site_urls(self) -> None:
        self.assertIn("theme.json", self.text)
        self.assertIn(".config", self.text)
        self.assertIn("layout-targets.json", self.text)
        self.assertIn("site-urls.txt", self.text)
        self.assertIn("is-layout-constrained", self.text)

    def test_reports_never_fail_unless_asked(self) -> None:
        self.assertIn("--fail-gutter-delta", self.text)
        self.assertIn("process.exit(1)", self.text)

    def test_no_hook_calls_pattern_css_or_layout_directly(self) -> None:
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (REPO / "sources/common/hooks" / hook).read_text(encoding="utf-8")
            for token in ("cmd_pattern", "cmd_css", "cmd_layout", "pattern check", "layout --live"):
                self.assertNotIn(token, body, f"{hook} must not run {token} directly (verify wires the pattern gate)")


PHP_BIN = shutil.which("php")


@unittest.skipUnless(PHP_BIN, "php not on PATH (host has none by design; run in DDEV)")
class ClassReuseTest(unittest.TestCase):
    """ADR 0066 — the reuse report: single-unit global classes, dead ones,
    render-time ones, and the summary line. Executable, against a fixture
    theme built in a temp directory: the numbers are the point of the
    report, so the test asserts on the numbers, not on the strings that
    print them."""

    @staticmethod
    def _theme(root: Path) -> None:
        (root / "theme.json").write_text("{}", encoding="utf-8")
        (root / "assets" / "css").mkdir(parents=True)
        (root / "assets" / "css" / "global.css").write_text(
            "\n".join(
                [
                    "/* chrome the whole site shares */",
                    ".site-chrome { display: flex; }",
                    ".one-pattern-only { color: red; }",
                    ".never-referenced { color: blue; }",
                    ".php-render-time { color: green; }",
                    ".js-toggle-target { opacity: 0; }",
                    "@media (min-width: 768px) { .site-chrome { gap: 1rem; } }",
                ]
            ),
            encoding="utf-8",
        )
        (root / "assets" / "blocks").mkdir()
        (root / "assets" / "blocks" / "hero.css").write_text(
            ".hero-look { padding: 2rem; }\n", encoding="utf-8"
        )
        # A class only the view script names: the js half of the code scan.
        (root / "assets" / "js").mkdir()
        (root / "assets" / "js" / "view.js").write_text(
            "document.body.classList.toggle('js-toggle-target');\n", encoding="utf-8"
        )
        (root / "assets" / "css" / "collections").mkdir()
        (root / "assets" / "css" / "collections" / "collection-vetements.css").write_text(
            ".collection-card { border: 1px solid; }\n", encoding="utf-8"
        )
        (root / "patterns").mkdir()
        (root / "templates").mkdir()
        (root / "templates" / "index.html").write_text(
            '<!-- wp:template-part {"slug":"header"} /-->\n', encoding="utf-8"
        )
        (root / "parts").mkdir()
        (root / "parts" / "header.html").write_text(
            '<!-- wp:group {"className":"site-chrome"} -->\n'
            '<div class="site-chrome">nav</div>\n'
            "<!-- /wp:group -->\n",
            encoding="utf-8",
        )
        # hero.php references site-chrome too, so the class is genuinely
        # shared: two units, the right global.css tenant.
        (root / "patterns" / "hero.php").write_text(
            '<!-- wp:group {"className":"hero-look site-chrome"} -->\n'
            '<div class="hero-look one-pattern-only"><p>hi</p></div>\n'
            "<!-- /wp:group -->\n",
            encoding="utf-8",
        )
        (root / "functions.php").write_text(
            "<?php\n"
            "// The render-time class is named here, and only here: a JS\n"
            "// toggle target no markup file carries. hero.css is registered.\n"
            "wp_enqueue_block_style( 'fixture/hero', array( 'handle' => 'hero' ) ); // hero.css\n"
            "// .php-render-time is toggled by the interactivity script.\n",
            encoding="utf-8",
        )

    def _audit(self) -> subprocess.CompletedProcess[str]:
        facts = {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "fixture"}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checker = root / "css-audit.php"
            checker.write_text(
                render_tokens(CSS_AUDIT.read_text(encoding="utf-8"), facts),
                encoding="utf-8",
            )
            theme = root / "theme"
            theme.mkdir()
            self._theme(theme)
            return subprocess.run(
                [PHP_BIN, str(checker), str(theme)],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )

    def test_single_unit_global_class_is_reported_with_its_file(self) -> None:
        done = self._audit()
        self.assertIn(
            "single-unit classes in global.css: one-pattern-only (patterns/hero.php)",
            done.stdout,
        )

    def test_shared_global_class_is_not_a_candidate(self) -> None:
        # site-chrome lives in global.css and is referenced by two units
        # (parts/header.html and patterns/hero.php), so the report must not
        # name it — including through the media query, whose selector is
        # the same class.
        done = self._audit()
        self.assertNotIn("single-unit classes in global.css: site-chrome", done.stdout)

    def test_unreferenced_classes_split_into_code_named_and_carried_by_nothing(self) -> None:
        done = self._audit()
        # collection-card (the template-scoped sheet) is carried by nothing:
        # no markup, no php, no js names it. The report names both, sorted.
        self.assertIn(
            "carried by no markup and named by no code: collection-card, never-referenced",
            done.stdout,
        )
        # php-render-time is named in functions.php; js-toggle-target only in
        # the view script — both render-time, both sorted into the code line.
        self.assertIn(
            "markup-silent but named in code (php/js): js-toggle-target, php-render-time",
            done.stdout,
        )
        # A render-time class has no unit to move to, so it is never a
        # single-unit candidate.
        self.assertNotIn("single-unit classes in global.css: php-render-time", done.stdout)
        self.assertNotIn("single-unit classes in global.css: js-toggle-target", done.stdout)

    def test_the_summary_counts_sheets_and_usage(self) -> None:
        done = self._audit()
        # 5 classes in global.css (the media query re-defines site-chrome,
        # deduplicated), 1 in the block sheet, 1 in the scoped sheet: 7
        # defined across 3 sheets; 3 referenced by markup (site-chrome,
        # one-pattern-only, hero-look).
        self.assertIn(
            "class reuse: 7 class(es) defined across 3 sheet(s); 3 referenced by markup",
            done.stdout,
        )

    def test_the_report_never_fails_the_audit(self) -> None:
        # Dead classes and single-unit candidates are reports: the exit code
        # stays 0 with a fully mislaid fixture.
        self.assertEqual(self._audit().returncode, 0)


class SourcesRegistrationTest(unittest.TestCase):
    def test_new_runtime_files_are_registered(self) -> None:
        from harness.sources import SOURCES

        dests = {s.dest: s for s in SOURCES}
        self.assertIn("bin/layout-report.mjs", dests)
        self.assertIn("bin/css-audit.php", dests)
        self.assertIn("bin/render-blocks.php", dests)
        self.assertEqual(dests["bin/layout-report.mjs"].src, "common/runtime/bin__layout-report.mjs")
        self.assertEqual(dests["bin/css-audit.php"].src, "common/runtime/bin__css-audit.php")
        self.assertEqual(dests["bin/render-blocks.php"].src, "common/runtime/bin__render-blocks.php")
        # block themes only, like the contrast report
        for dest in ("bin/layout-report.mjs", "bin/css-audit.php", "bin/render-blocks.php"):
            self.assertIn("theme", dests[dest].scope)
            self.assertIsNotNone(dests[dest].condition)


if __name__ == "__main__":
    unittest.main()


class PatternGateChangedScopingTest(unittest.TestCase):
    """The pre-push gate must not block an incremental pattern.

    With docs/patterns/ holding one sheet per unit, a gate that fails on any
    unticked sheet would deadlock the whole methodology: no push could land
    until every pattern is approved. `--changed` scopes enforcement to the
    units the push actually touches.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")

    def test_gate_accepts_changed_and_skips_untouched_units(self) -> None:
        gate = re.search(r"^_pattern_gate\(\) \{(.*?)^\}", self.text, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(gate)
        body = gate.group(1)
        self.assertIn('"--changed"', body)
        self.assertIn("_pattern_unit_files", body)
        self.assertIn("|| continue", body)

    def test_gate_is_forwarded_args_from_cmd_pattern(self) -> None:
        self.assertIn("gate) _pattern_gate \"$@\" ;;", self.text)

    def test_verify_scopes_the_gate_to_the_pushed_files(self) -> None:
        verify = re.search(r"^cmd_verify\(\) \{(.*?)^\}", self.text, re.MULTILINE | re.DOTALL)
        body = verify.group(1)
        self.assertIn("_mutation_base", body)
        self.assertIn('cmd_pattern gate --changed "${pchanged[@]}"', body)
        self.assertIn("diff --name-only --diff-filter=ACMR", body)

    def test_sync_term_requirement_is_kept(self) -> None:
        self.assertIn("Sync term:", self.text)
