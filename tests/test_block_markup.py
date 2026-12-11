"""Behavioural tests for the canonical block-markup scanner.

Requirement 11 wrote the rules down after a production defect on a live site,
and ADR 0041 pinned the scanner to generator-side tests "with fixtures cut
from real ``serialize()`` output". The scanner is a gate: its correctness is
verified by running it, not by reading it.

PHP is not installed on this host by design (DESIGN section 3 — everything
runs in DDEV). Where PHP is absent these tests skip; inside the container
they run.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import render as R

CHECKER = (
    Path(__file__).resolve().parent.parent
    / "sources/common/runtime/bin__check-block-markup.php"
)

FACTS = {
    "HARNESS_VERSION": "0.0.0",
    "PROJECT_TEXT_DOMAIN": "fixture",
    "PROJECT_SLUG": "fixture",
}

PHP = shutil.which("php")


def _run(source: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        checker = root / "check.php"
        checker.write_text(
            R.render_tokens(CHECKER.read_text(encoding="utf-8"), FACTS),
            encoding="utf-8",
        )
        target = root / "pattern.php"
        target.write_text(source, encoding="utf-8")
        return subprocess.run(
            [PHP, str(checker), str(target)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )


@unittest.skipUnless(PHP, "php not on PATH (host has none by design; run in DDEV)")
class BlockMarkupScannerTest(unittest.TestCase):
    # The glue rule and its boundary. A parent's HTML is glued to its first
    # child comment -- that is the production defect this scanner exists
    # for -- but a pattern file hands over from PHP first: `?>` then one
    # newline then the first block comment is Twenty Twenty-Four's shape
    # and the scaffold's. The scanner's first honest run flagged all five
    # scaffolded patterns on exactly that boundary, because `?>` ends with
    # `>` and the rule read the PHP closer as parent HTML.
    def assert_flagged(self, source: str, needle: str) -> None:
        result = _run(source)
        self.assertEqual(
            result.returncode, 1, f"expected a finding, got:\n{result.stderr}"
        )
        self.assertIn(needle, result.stderr)

    def assert_clean(self, source: str) -> None:
        result = _run(source)
        self.assertEqual(
            result.returncode, 0, f"expected clean, got:\n{result.stderr}"
        )

    def test_the_php_handover_is_not_parent_html(self) -> None:
        self.assert_clean(
            "<?php\n/**\n * Title: Fixture\n */\n\n?>\n"
            "<!-- wp:group {\"layout\":{\"type\":\"constrained\"}} -->\n"
            "<div class=\"wp-block-group\"><!-- wp:paragraph -->\n"
            "<p>Français.</p>\n<!-- /wp:paragraph --></div>\n"
            "<!-- /wp:group -->\n"
        )

    def test_a_parent_must_be_glued_to_its_first_child(self) -> None:
        self.assert_flagged(
            "<!-- wp:group --><div class=\"wp-block-group\">\n"
            "<!-- wp:paragraph --><p>x</p><!-- /wp:paragraph --></div>\n"
            "<!-- /wp:group -->\n",
            "parent-html-not-glued",
        )

    def test_the_sibling_join_is_not_a_parent_either(self) -> None:
        # The closing comment also ends with `>`, and the canonical join
        # between siblings is one blank line between two comments. The
        # scanner's first honest pass over the real patterns flagged all
        # five on this boundary until the rule learned that a parent is an
        # opening tag, never a comment.
        self.assert_clean(
            "<!-- wp:heading --><h2>A</h2><!-- /wp:heading -->\n\n"
            "<!-- wp:paragraph --><p>B</p><!-- /wp:paragraph -->\n"
        )

    def test_a_glued_parent_is_clean(self) -> None:
        self.assert_clean(
            "<!-- wp:group --><div class=\"wp-block-group\">"
            "<!-- wp:paragraph --><p>x</p><!-- /wp:paragraph --></div>\n"
            "<!-- /wp:group -->\n"
        )

    def test_siblings_are_joined_with_exactly_one_blank_line(self) -> None:
        self.assert_flagged(
            "<!-- wp:paragraph --><p>a</p><!-- /wp:paragraph -->\n\n\n"
            "<!-- wp:paragraph --><p>b</p><!-- /wp:paragraph -->\n",
            "blank-line-run",
        )

    def test_layout_classes_never_appear_in_saved_markup(self) -> None:
        self.assert_flagged(
            "<!-- wp:group --><div class=\"wp-block-group is-layout-constrained\">"
            "<!-- wp:paragraph --><p>x</p><!-- /wp:paragraph --></div>\n"
            "<!-- /wp:group -->\n",
            "layout-class-in-markup",
        )

    def test_no_raw_hex_in_templates(self) -> None:
        self.assert_flagged(
            "<!-- wp:paragraph --><p style=\"color:#123456\">x</p>\n"
            "<!-- /wp:paragraph -->\n",
            "raw-hex-colour",
        )

    def test_no_percent_width_attributes(self) -> None:
        self.assert_flagged(
            "<!-- wp:group {\"width\":\"50%\"} -->"
            "<div class=\"wp-block-group\"></div>\n<!-- /wp:group -->\n",
            "percentage-width-attr",
        )
