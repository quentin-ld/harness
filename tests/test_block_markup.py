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


def _run(source: str, name: str = "pattern.php") -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        checker = root / "check.php"
        checker.write_text(
            R.render_tokens(CHECKER.read_text(encoding="utf-8"), FACTS),
            encoding="utf-8",
        )
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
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

    # A block whose markup is empty has nothing to reflect a className into:
    # a dynamic block's save() is null by design, so the class lives in the
    # attributes only and the editor does not call it invalid. Flagging it
    # would fail every legitimate dynamic block.
    def test_a_contentless_block_is_not_a_classname_finding(self) -> None:
        self.assert_clean(
            "<!-- wp:post-title {\"level\":1,\"className\":\"is-quiet\"} /-->\n"
        )
        self.assert_clean(
            "<!-- wp:shortcode {\"className\":\"is-quiet\"} -->[gallery]"
            "<!-- /wp:shortcode -->\n"
        )

    # `wp:more` and `wp:nextpage` are the two core blocks that save a comment
    # which is not a delimiter. A pattern carrying a more block is unusual, not
    # invalid.
    def test_the_two_non_delimiter_core_comments_are_allowed(self) -> None:
        self.assert_clean(
            "<!-- wp:paragraph --><p>a</p><!-- /wp:paragraph -->\n\n"
            "<!-- wp:more -->\n<!--more-->\n<!-- /wp:more -->\n"
        )

    def test_no_percent_width_attributes(self) -> None:
        self.assert_flagged(
            "<!-- wp:group {\"width\":\"50%\"} -->"
            "<div class=\"wp-block-group\"></div>\n<!-- /wp:group -->\n",
            "percentage-width-attr",
        )


class StructuralRuleTest(unittest.TestCase):
    """The eight failure modes of ``docs/ai-blocks/02-markup-failure-modes.md``.

    Each case is a committed fixture — the exact bytes that were posted to the
    7.1.5 site and parsed there — so this class pins the scanner to observed
    behaviour rather than to a description of it. A rule that cannot see its
    own fixture is a rule that reports coverage.
    """

    FIXTURES = Path(__file__).resolve().parent / "fixtures" / "ai-blocks"

    def run_fixture(self, name: str) -> subprocess.CompletedProcess[str]:
        source = (self.FIXTURES / name).read_text(encoding="utf-8")
        # The scanner keys its rules on the extension, so the fixture keeps
        # its own: a styles/*.json variation is judged for shape only.
        suffix = Path(name).suffix or ".html"
        return _run(source, name="pattern" + suffix)

    def assert_flagged(self, name: str, needle: str) -> None:
        result = self.run_fixture(name)
        self.assertEqual(
            result.returncode, 1, f"{name}: expected a finding, got clean:\n{result.stdout}"
        )
        self.assertIn(needle, result.stderr)

    def assert_clean(self, name: str) -> None:
        result = self.run_fixture(name)
        self.assertEqual(
            result.returncode, 0, f"{name}: expected clean, got:\n{result.stderr}"
        )

    # f1 -- the opener's attributes are not a JSON object. parse_blocks() drops
    # them silently and the attribute is lost on the next write.
    def test_non_json_attribute_object_is_a_finding(self) -> None:
        self.assert_flagged("f1-non-json-attrs.html", "invalid-block-attributes")

    # f2 -- className in the attributes, absent from the markup. The front end
    # omits the class and the editor calls the block invalid.
    def test_classname_must_appear_in_the_markup(self) -> None:
        self.assert_flagged("f2-classname-not-reflected.html", "classname-not-reflected")

    # f3 -- width/height on an <img> inside wp:image, which core's save() does
    # not emit.
    def test_image_dimensions_are_not_saved_in_markup(self) -> None:
        self.assert_flagged("f3-img-width-height.html", "image-dimensions-in-markup")

    # f4 -- freeform HTML between two top-level blocks becomes a Classic block
    # and is invisible to every block tool.
    def test_freeform_html_between_blocks_is_a_finding(self) -> None:
        self.assert_flagged("f4-freeform-between.html", "freeform-html")

    # f5 -- a block namespace the theme does not declare. The scan cannot know a
    # site's plugin blocks, so this reports rather than fails (exit 0); the
    # finding still names the block.
    def test_unknown_block_namespace_reports_without_failing(self) -> None:
        result = self.run_fixture("f5-unknown-block.html")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("unknown-block-namespace", result.stderr or result.stdout)

    # f6 -- an unbalanced delimiter is silently repaired by the parser: the open
    # paragraph is auto-closed at the next closer it meets.
    def test_unbalanced_delimiters_are_a_finding(self) -> None:
        self.assert_flagged("f6-unbalanced.html", "unbalanced-delimiters")

    # f7 -- Markdown in a markup file: one Classic block, characters shown
    # literally on the front end.
    def test_markdown_instead_of_blocks_is_a_finding(self) -> None:
        result = self.run_fixture("f7-markdown.md")
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertIn("markdown-instead-of-blocks", result.stderr)

    # f8 -- a PHP tag inside the attribute JSON. Inert in the database, included
    # and executed in a pattern file.
    def test_php_inside_a_delimiter_is_a_finding(self) -> None:
        self.assert_flagged("f8-php-in-attrs.html", "php-in-delimiter")

    # The canonical join is a clean file: rules 1-9 must not fire on it.
    def test_a_canonical_pattern_is_clean(self) -> None:
        self.assert_clean("f0-canonical.html")

    # A style variation is a design-value file: hex colours there are the
    # point, so the design-value rules must not read it. Only its JSON shape
    # and the absence of a PHP tag are judged.
    def test_a_style_variation_is_judged_for_shape_only(self) -> None:
        self.assert_clean("f0-variation.json")


@unittest.skipUnless(PHP, "php not on PATH (host has none by design; run in DDEV)")
class ExecutableConstructTest(unittest.TestCase):
    """The browser-side execution the serialization rules cannot see.

    The scanner knew the PHP half (php-in-delimiter: a tag inert in the
    database, executed in a pattern file) and nothing of the browser half.
    The rule and these fixtures come from GeneratePress AI's pattern library
    (``docs/ai-blocks/10-gp-ai-analysis.md`` section f): forbidden elements,
    inline handlers and script URLs, matched on markup already decoded for
    entities and percent escapes — an HTML parser decodes attribute values
    before it acts on them, so the scanner must too. Each case is a
    committed fixture, the same discipline as the failure modes above.
    """

    FIXTURES = Path(__file__).resolve().parent / "fixtures" / "ai-blocks"

    def run_fixture(self, name: str) -> subprocess.CompletedProcess[str]:
        return _run(
            (self.FIXTURES / name).read_text(encoding="utf-8"),
            name="pattern" + (Path(name).suffix or ".html"),
        )

    def assert_rule(self, name: str, kind: str) -> None:
        result = self.run_fixture(name)
        self.assertEqual(
            result.returncode, 1, f"{name}: expected a finding, got:\n{result.stdout}"
        )
        self.assertIn("[executable-construct]", result.stderr)
        self.assertIn(kind, result.stderr)

    def test_a_script_element_is_a_finding(self) -> None:
        # A mockup bought as a template ships its analytics snippet.
        self.assert_rule("f9-executable-script.html", "forbidden element")

    def test_an_inline_handler_is_a_finding(self) -> None:
        self.assert_rule("f10-executable-handler.html", "inline event handler")

    def test_an_entity_encoded_script_url_is_a_finding(self) -> None:
        # href="&#106;avascript:…" carries no literal scheme; the browser
        # decodes the entity before it resolves the URL.
        self.assert_rule("f11-executable-js-url.html", "script URL")

    def test_an_smil_svg_is_a_finding(self) -> None:
        # SMIL animation and foreignObject execute without a script tag;
        # animation belongs in the theme's CSS, under the zero-JS rule.
        self.assert_rule("f12-executable-svg.html", "svg script-capable element")

    def test_a_percent_encoded_handler_is_a_finding(self) -> None:
        # The percent half is defense in depth, not browser behaviour: a
        # browser does not percent-decode attribute names, but a pipeline
        # that URL-decodes before parsing would run it. The scan decodes so
        # it can over-match an inert construct, never under-match a live
        # one — the f14/f16 fixtures carry the half a browser does decode.
        self.assert_rule(
            "f13-executable-percent-handler.html", "inline event handler"
        )

    def test_an_intra_tab_scheme_is_a_finding(self) -> None:
        # href="jav&#x09;ascript:…" decodes to an intra-URL tab; browsers
        # strip tab/LF/CR throughout a URL before scheme detection, so it
        # runs. The scheme rules read a copy with those characters removed.
        self.assert_rule("f14-executable-intratab-scheme.html", "script URL")

    def test_a_slash_separator_handler_is_a_finding(self) -> None:
        # <svg/onload= is the classic filter-evasion shape: the HTML
        # tokenizer accepts / as an attribute separator, so the handler
        # prefix class must accept it.
        self.assert_rule("f15-executable-slash-separator.html", "inline event handler")

    def test_a_leading_c0_scheme_is_a_finding(self) -> None:
        # href="&#1;javascript:…" decodes to a leading C0; URL parsing
        # strips leading C0 and space before scheme detection.
        self.assert_rule("f16-executable-leading-c0.html", "script URL")

    def test_a_wp_block_reference_is_reported_with_its_ref(self) -> None:
        # ADR 0063's wp_block term: a reference block ties the unit to a
        # wp_block post -- a database dependency no file gate can prove. The
        # scan reports it (never fails) with the ref, so the unit sheet's
        # sync-term line has the number to declare.
        result = self.run_fixture("f17-synced-block-reference.html")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("synced-block-reference", result.stderr or result.stdout)
        self.assertIn("ref 42", result.stderr or result.stdout)

    def test_a_pattern_media_id_is_reported_but_a_templates_is_not(self) -> None:
        # A media id is a fact of one site's media library: a pattern that
        # ships one renders broken on every other site, so the scan reports
        # it in patterns/ -- and a template (the site's own file) is left
        # alone, which is the same boundary the rule's scope draws.
        with open(
            self.FIXTURES / "f18-pattern-media-id.html", encoding="utf-8"
        ) as handle:
            source = handle.read()
        done = _run(source, "patterns/hero.php")
        self.assertEqual(done.returncode, 0, "a report, never a failure")
        self.assertIn("hardcoded-attachment-id", done.stderr or done.stdout)
        self.assertIn("id 1234", done.stderr or done.stdout)

        done = _run(source, "templates/front-page.html")
        self.assertNotIn("hardcoded-attachment-id", done.stderr or done.stdout)

    def test_canonical_inline_style_attributes_stay_clean(self) -> None:
        # The false-positive guard, inline because it is a guard and not a
        # failure mode: core's save() emits style="…" on covers and groups,
        # and the rule bans the style ELEMENT, never the attribute a
        # serializer wrote.
        result = _run(
            "<!-- wp:cover {\"dimRatio\":50,\"minHeight\":80} -->\n"
            '<div class="wp-block-cover" style="min-height:80vh">'
            "<span class=\"wp-block-cover__background\"></span>"
            '<div class="wp-block-cover__inner-container"><!-- wp:paragraph -->\n'
            "<p>Bannière.</p>\n"
            "<!-- /wp:paragraph --></div></div>\n"
            "<!-- /wp:cover -->\n"
        )
        self.assertEqual(
            result.returncode, 0, f"expected clean, got:\n{result.stderr}"
        )
