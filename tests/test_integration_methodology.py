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


class SourcesRegistrationTest(unittest.TestCase):
    def test_new_runtime_files_are_registered(self) -> None:
        from harness.sources import SOURCES

        dests = {s.dest: s for s in SOURCES}
        self.assertIn("bin/layout-report.mjs", dests)
        self.assertIn("bin/css-audit.php", dests)
        self.assertEqual(dests["bin/layout-report.mjs"].src, "common/runtime/bin__layout-report.mjs")
        self.assertEqual(dests["bin/css-audit.php"].src, "common/runtime/bin__css-audit.php")
        # block themes only, like the contrast report
        for dest in ("bin/layout-report.mjs", "bin/css-audit.php"):
            self.assertIn("theme", dests[dest].scope)
            self.assertIsNotNone(dests[dest].condition)


if __name__ == "__main__":
    unittest.main()
