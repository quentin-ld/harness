"""The visual diff gate: its shape, and its honesty about placement.

The structural checks in `test_runtime.py` prove the command dispatches and
that no hook calls it. What this module holds is everything else that can
break silently:

- the checker resolves `playwright-core` from the project's own tree (the
  transitive-dependency rule: nothing installed, pinned or vendored);
- the browser is discovered, never downloaded: `HARNESS_CHROMIUM` first,
  then the machine's own executable paths -- and a machine without one is a
  skip with a sentence;
- the two viewports are the design's pair, 1440x900 and 390x844, and they
  are the only ones;
- determinism is applied to both sides of a pair: animations paused,
  transitions disabled, so a pair differs only when the page does;
- the report never fails unless `--fail-above` names the threshold that
  makes it one -- a screenshot diff that blocks without a decision behind
  it is a flake wearing a gate's name.

The captures themselves are run live by the fleet's own checkouts, not by
this suite: a browser session per test would pay seconds for what the
structural guarantees already hold.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from harness.render import render_tokens

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "sources/common/runtime/bin__visual-check.mjs"
RUNTIME = REPO / "sources/common/runtime/bin__harness"


class VisualGateShapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = render_tokens(
            SOURCE.read_text(encoding="utf-8"), {"HARNESS_VERSION": "0.0.0"}
        )
        cls.runtime = RUNTIME.read_text(encoding="utf-8")

    def test_playwright_core_comes_from_the_projects_own_tree(self) -> None:
        self.assertIn("playwright-core", self.text)
        self.assertIn("nothing is installed for you", self.text)

    def test_the_browser_is_discovered_never_downloaded(self) -> None:
        self.assertIn("HARNESS_CHROMIUM", self.text)
        self.assertIn("/usr/bin/chromium", self.text)
        self.assertIn("no browser found", self.text)

    def test_the_two_viewports_and_no_others(self) -> None:
        self.assertIn("'1440x900'", self.text)
        self.assertIn("'390x844'", self.text)
        self.assertEqual(self.text.count("{ label:"), 2)

    def test_determinism_is_applied_to_both_sides_of_a_pair(self) -> None:
        self.assertIn("animation-play-state: paused", self.text)
        self.assertIn("transition: none", self.text)

    def test_the_report_never_fails_unless_asked(self) -> None:
        self.assertIn("--fail-above=", self.text)
        self.assertIn("Exit: 0 always, unless", self.text)

    def test_the_urls_come_from_the_project_or_the_arguments(self) -> None:
        self.assertIn(".config", self.text)
        self.assertIn("visual-urls.txt", self.text)

    def test_the_baseline_and_current_pair(self) -> None:
        self.assertIn("baseline", self.text)
        self.assertIn("current", self.text)

    def test_the_command_lives_host_side(self) -> None:
        # The browser executable exists only where the user is -- the DDEV web
        # image carries no chromium -- so the runtime keeps this one command
        # on the host, and the dispatch that re-enters the container skips
        # it by name. A visual command that re-entered the container would
        # answer "no browser found" on every project in the fleet.
        self.assertIn("cmd_visual() {", self.runtime)
        self.assertIn('\tvisual) cmd_visual "$@" ;;', self.runtime)
        self.assertIn("\tvisual) ;;", self.runtime)
        self.assertIn("the one host-side exemption", self.runtime)
        self.assertIn("_host_exec \"$node_bin\" bin/visual-check.mjs", self.runtime)

    def test_node_is_resolved_with_an_nvm_fallback(self) -> None:
        # The host's node lives under nvm; a command that only trusted PATH
        # would skip on the one machine the fleet runs on.
        self.assertIn(".nvm/versions/node", self.runtime)

    def test_no_hook_calls_the_visual_gate(self) -> None:
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (REPO / "sources/common/hooks" / hook).read_text(encoding="utf-8")
            self.assertNotIn("cmd_visual", body, f"{hook} must not run the visual gate")
            self.assertNotIn("visual-check", body, f"{hook} must not run the visual gate")
