"""Tests for the rendering engine.

These are the assertions that matter most: every file the generator writes goes
through this module, so a bug here corrupts many repositories at once.
"""

from __future__ import annotations

import unittest

from harness import render as R


class RenderTokensTest(unittest.TestCase):
    def test_substitutes_known_tokens(self) -> None:
        self.assertEqual(
            R.render_tokens("slug={{PROJECT_SLUG}}", {"PROJECT_SLUG": "zenpress"}),
            "slug=zenpress",
        )

    def test_unknown_token_is_an_error_not_an_empty_string(self) -> None:
        with self.assertRaises(R.RenderError):
            R.render_tokens("{{NOPE}}", {})

    def test_lowercase_braces_are_left_alone(self) -> None:
        text = "{{project_slug}}"
        self.assertEqual(R.render_tokens(text, {}), text)

    def test_repeated_tokens(self) -> None:
        self.assertEqual(
            R.render_tokens("{{A}}-{{A}}", {"A": "x"}),
            "x-x",
        )


class ReplaceBlockTest(unittest.TestCase):
    def test_appends_when_absent(self) -> None:
        result = R.replace_block("# Title\n\nBody\n", "payload")
        self.assertIn("Body", result)
        self.assertIn(R.BLOCK_START, result)
        self.assertIn("payload", result)
        self.assertLess(result.index("Body"), result.index(R.BLOCK_START))

    def test_inserts_before_a_footer_heading(self) -> None:
        # A document that ends in a colophon gets the managed region with the
        # other reference material, not after "Support & Contribution".
        document = "# Title\n\nBody.\n\n## Support & Contribution\n\nAsk away.\n"
        result = R.replace_block(document, "payload")
        self.assertLess(result.index(R.BLOCK_START), result.index("## Support"))
        self.assertIn("## Support & Contribution", result)

    def test_inserts_before_the_earliest_footer_heading(self) -> None:
        document = "# T\n\n## License\n\nMIT.\n\n## Support\n\nAsk.\n"
        result = R.replace_block(document, "payload")
        self.assertLess(result.index(R.BLOCK_START), result.index("## License"))

    def test_a_heading_named_in_prose_is_not_an_anchor(self) -> None:
        # These words appear in prose far more often than they appear as
        # headings, so the match is anchored to the start of a line.
        document = "# T\n\nSee the ## Support section below.\n\nMore prose.\n"
        result = R.replace_block(document, "payload")
        self.assertLess(result.index("More prose."), result.index(R.BLOCK_START))

    def test_a_document_without_a_footer_is_still_appended(self) -> None:
        result = R.replace_block("# T\n\nProse all the way down.\n", "payload")
        self.assertTrue(result.startswith("# T"))
        self.assertLess(result.index("Prose all the way"), result.index(R.BLOCK_START))

    def test_replaces_in_place(self) -> None:
        document = f"# Title\n\n{R.BLOCK_START}\nold\n{R.BLOCK_END}\n\nfooter\n"
        result = R.replace_block(document, "new")
        self.assertNotIn("old", result)
        self.assertIn("new", result)
        self.assertIn("footer", result)

    def test_idempotent(self) -> None:
        once = R.replace_block("body\n", "payload")
        twice = R.replace_block(once, "payload")
        self.assertEqual(once, twice)

    def test_preserves_text_around_the_block(self) -> None:
        document = f"before\n\n{R.BLOCK_START}\nold\n{R.BLOCK_END}\n\nafter\n"
        result = R.replace_block(document, "new")
        self.assertTrue(result.startswith("before\n\n"))
        self.assertTrue(result.endswith("\n\nafter\n"))

    def test_unbalanced_markers_raise(self) -> None:
        with self.assertRaises(R.RenderError):
            R.replace_block(f"x\n{R.BLOCK_START}\n", "payload")

    def test_out_of_order_markers_raise(self) -> None:
        with self.assertRaises(R.RenderError):
            R.replace_block(f"{R.BLOCK_END}\nmid\n{R.BLOCK_START}", "payload")

    def test_duplicate_blocks_raise(self) -> None:
        block = f"{R.BLOCK_START}\nx\n{R.BLOCK_END}"
        with self.assertRaises(R.RenderError):
            R.replace_block(f"{block}\n{block}", "payload")

    def test_a_payload_carrying_its_own_markers_is_refused(self) -> None:
        # Without this guard the second sync finds the marker *inside* the
        # content and starts replacing from there, silently corrupting the file
        # and compounding on every subsequent run.
        for payload in (
            f"prose mentioning {R.BLOCK_START} inline",
            f"prose mentioning {R.BLOCK_END} inline",
        ):
            with self.subTest(payload=payload):
                with self.assertRaises(R.RenderError):
                    R.replace_block("body\n", payload)

    def test_does_not_confuse_similarly_named_markers(self) -> None:
        document = "<!-- harness:start-notes -->keep<!-- harness:end-notes -->\n"
        result = R.replace_block(document, "payload")
        self.assertIn("keep", result)
        self.assertIn("payload", result)


class MergeJsonTest(unittest.TestCase):
    def test_adds_missing_keys_and_keeps_existing_ones(self) -> None:
        document = '{\n\t"require": {},\n\t"custom": 1\n}\n'
        merged = R.merge_json(document, {"scripts": {"harness": "bash bin/harness"}})
        self.assertIn('"custom": 1', merged)
        self.assertIn('"harness"', merged)

    def test_deep_merges_without_dropping_siblings(self) -> None:
        document = '{\n\t"scripts": {\n\t\t"test": "phpunit"\n\t}\n}\n'
        merged = R.merge_json(document, {"scripts": {"harness": "bash bin/harness"}})
        self.assertIn('"test": "phpunit"', merged)
        self.assertIn('"harness"', merged)

    def test_preserves_tab_indentation(self) -> None:
        merged = R.merge_json('{\n\t"a": 1\n}\n', {"b": 2})
        self.assertIn("\n\t\"a\"", merged)

    def test_preserves_two_space_indentation(self) -> None:
        merged = R.merge_json('{\n  "a": 1\n}\n', {"b": 2})
        self.assertIn("\n  \"a\"", merged)

    def test_handles_empty_document(self) -> None:
        merged = R.merge_json("", {"a": 1})
        self.assertIn('"a"', merged)

    def test_rejects_invalid_json(self) -> None:
        with self.assertRaises(R.RenderError):
            R.merge_json("{not json", {"a": 1})

    def test_rejects_non_object_document(self) -> None:
        with self.assertRaises(R.RenderError):
            R.merge_json("[1, 2]", {"a": 1})

    def test_scalar_overwrites(self) -> None:
        merged = R.merge_json('{\n\t"a": 1\n}\n', {"a": 2})
        self.assertIn('"a": 2', merged)
        self.assertNotIn('"a": 1', merged)


class JsonContainsTest(unittest.TestCase):
    def test_true_when_every_key_matches(self) -> None:
        self.assertTrue(R.json_contains('{"a": {"b": 1}}', {"a": {"b": 1}}))

    def test_false_on_missing_key(self) -> None:
        self.assertFalse(R.json_contains('{"a": 1}', {"b": 1}))

    def test_false_on_different_value(self) -> None:
        self.assertFalse(R.json_contains('{"a": 1}', {"a": 2}))

    def test_false_on_invalid_json(self) -> None:
        self.assertFalse(R.json_contains("{broken", {"a": 1}))


if __name__ == "__main__":
    unittest.main()
