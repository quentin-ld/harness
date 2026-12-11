"""Tests for the rendering engine.

These are the assertions that matter most: every file the generator writes goes
through this module, so a bug here corrupts many repositories at once.
"""

from __future__ import annotations

import json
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


class RenderTokensJsonTest(unittest.TestCase):
    """Facts on their way into a JSON merge template, escaped at the boundary.

    A merge template is parsed as JSON the moment it is rendered, so a fact
    carrying a double quote -- a shell-quoted build command -- breaks the
    parse outright, and one carrying a backslash -- a printf sentence with
    `\\n` -- parses into a document that is not the fact that was rendered.
    The first shipped as `template is not JSON` on the first block theme the
    scaffold ever adopted; the second is quieter and worse, and only the
    round-trip tells them apart.
    """

    def test_a_quoted_command_round_trips(self) -> None:
        fact = 'postcss "assets/css/*.css" --use cssnano'
        rendered = R.render_tokens_json(
            '{"build": "{{PROJECT_BUILD_CMD}}"}', {"PROJECT_BUILD_CMD": fact}
        )
        self.assertEqual(json.loads(rendered)["build"], fact)

    def test_a_backslash_in_a_fact_is_not_read_as_an_escape(self) -> None:
        fact = "printf 'nothing to lint\\n'"
        rendered = R.render_tokens_json('{"lint": "{{LINT}}"}', {"LINT": fact})
        # Unescaped, the template's \n parses as a newline and the script the
        # merge writes is not the sentence the fact states.
        self.assertEqual(json.loads(rendered)["lint"], fact)

    def test_plain_facts_render_byte_identically(self) -> None:
        # The manifest's sha256 is over the rendered template, so escaping
        # must not restyle what never needed it: the three plugins' manifests
        # are byte-identical before and after this class existed.
        template = '{"name": "{{PROJECT_SLUG}}"}'
        facts = {"PROJECT_SLUG": "zenpress"}
        self.assertEqual(
            R.render_tokens_json(template, facts), R.render_tokens(template, facts)
        )

    def test_unknown_token_is_still_an_error(self) -> None:
        with self.assertRaises(R.RenderError):
            R.render_tokens_json("{{NOPE}}", {})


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


class NamedRegionTest(unittest.TestCase):
    """A second region in one file, named. The default region stays unnamed.

    A project's markers are already committed in twelve repositories, so the
    default region may not change shape. The name is added only where a second
    region has to share the file, which is the README's requirements table.
    """

    def setUp(self) -> None:
        self.start_c, self.end_c = R.region_markers("compat")

    def region(self, name: str, body: str) -> str:
        start, end = R.region_markers(name)
        return f"{start}\n{body}\n{end}"

    def test_the_default_region_is_still_unnamed(self) -> None:
        self.assertEqual(R.region_markers(), (R.BLOCK_START, R.BLOCK_END))

    def test_a_named_region_closes_its_name_with_a_second_colon(self) -> None:
        self.assertEqual(self.start_c, "<!-- harness:compat:start -->")
        self.assertEqual(self.end_c, "<!-- harness:compat:end -->")

    def test_an_invalid_name_is_refused(self) -> None:
        for bad in ("Compat", "com pat", "", "a:b", "1x", "a_b", "a b"):
            with self.subTest(name=bad):
                with self.assertRaises(R.RenderError):
                    R.region_markers(bad)

    def test_a_named_region_is_replaced_in_place(self) -> None:
        document = f"# T\n\n{self.region('compat', 'old')}\n\ntail\n"
        result = R.replace_region(document, "compat", "new")
        self.assertNotIn("old", result)
        self.assertIn("new", result)
        self.assertIn("tail", result)
        self.assertIn(self.start_c, result)

    def test_a_named_region_is_never_inserted(self) -> None:
        # Placement is the document's decision, not the payload's: the
        # generator cannot know where a requirements table belongs.
        with self.assertRaises(R.RenderError):
            R.replace_region("# T\n\nBody\n", "compat", "payload")

    def test_the_two_regions_are_isolated(self) -> None:
        compat = self.region("compat", "req")
        default = f"{R.BLOCK_START}\ndev\n{R.BLOCK_END}"
        document = f"# T\n\n{compat}\n\n{default}\n"
        self.assertEqual(R.find_region(document, "compat"), compat)
        self.assertEqual(R.find_region(document), default)

    def test_the_default_region_does_not_match_a_named_one(self) -> None:
        # `<!-- harness:start -->` is not a substring of
        # `<!-- harness:compat:start -->`, so the default region stays absent
        # in a document that only carries the named one.
        document = f"# T\n\n{self.region('compat', 'req')}\n"
        self.assertIsNone(R.find_region(document))
        self.assertIsNone(R.find_block(document))

    def test_editing_one_region_leaves_the_other_byte_identical(self) -> None:
        default = f"{R.BLOCK_START}\ndev\n{R.BLOCK_END}"
        document = f"# T\n\n{self.region('compat', 'req')}\n\n{default}\n"
        after = R.replace_region(document, "compat", "REQ")
        self.assertIn(default, after)
        self.assertIn(self.region("compat", "REQ"), after)

    def test_duplicate_named_regions_raise(self) -> None:
        document = f"{self.region('compat', 'a')}\n{self.region('compat', 'b')}\n"
        with self.assertRaises(R.RenderError):
            R.replace_region(document, "compat", "new")

    def test_unbalanced_named_markers_raise(self) -> None:
        with self.assertRaises(R.RenderError):
            R.replace_region(f"x\n{self.start_c}\n", "compat", "payload")

    def test_a_payload_carrying_a_named_marker_is_refused(self) -> None:
        # The guard is not limited to the default markers: a compat payload that
        # brought its own would corrupt the file on the next sync.
        with self.assertRaises(R.RenderError):
            R.replace_block("body\n", f"prose {self.start_c} inline")

    def test_replacing_a_named_region_is_idempotent(self) -> None:
        once = R.replace_region(f"# T\n\n{self.region('compat', 'x')}\n", "compat", "P")
        self.assertEqual(once, R.replace_region(once, "compat", "P"))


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


class SplitHarnessDirectivesTest(unittest.TestCase):
    """The reserved key is instruction, not content — and never reaches a file."""

    PATCH = {
        "scripts": {"lint": "wp-scripts lint-js"},
        "x-harness": {
            "remove": {"scripts": ["lint-js"], "devDependencies": ["eslint"]}
        },
    }

    def test_the_directive_is_not_part_of_the_patch(self) -> None:
        body, _ = R.split_harness_directives(self.PATCH)
        self.assertNotIn(R.HARNESS_KEY, body)
        self.assertEqual(body, {"scripts": {"lint": "wp-scripts lint-js"}})

    def test_the_removals_are_returned_by_object(self) -> None:
        _, remove = R.split_harness_directives(self.PATCH)
        self.assertEqual(
            remove, {"scripts": ["lint-js"], "devDependencies": ["eslint"]}
        )

    def test_a_template_without_the_key_is_all_body(self) -> None:
        body, remove = R.split_harness_directives({"a": 1})
        self.assertEqual(body, {"a": 1})
        self.assertEqual(remove, {})

    def test_the_patch_is_not_mutated(self) -> None:
        R.split_harness_directives(self.PATCH)
        self.assertIn(R.HARNESS_KEY, self.PATCH)

    def test_a_template_cannot_write_and_delete_one_key(self) -> None:
        # A guard rather than an ordering rule: which half would win is exactly
        # the kind of question that reaches thirteen projects if it is answered
        # by accident.
        with self.assertRaises(R.RenderError):
            R.split_harness_directives(
                {
                    "scripts": {"lint-js": "x"},
                    "x-harness": {"remove": {"scripts": ["lint-js"]}},
                }
            )

    def test_an_unknown_directive_is_refused(self) -> None:
        with self.assertRaises(R.RenderError):
            R.split_harness_directives({"x-harness": {"retire": {}}})

    def test_the_directive_must_be_an_object(self) -> None:
        with self.assertRaises(R.RenderError):
            R.split_harness_directives({"x-harness": ["scripts"]})

    def test_the_removals_must_be_a_list_of_names(self) -> None:
        for bad in ("lint-js", {"lint-js": True}, [1, 2]):
            with self.subTest(bad=bad):
                with self.assertRaises(R.RenderError):
                    R.split_harness_directives(
                        {"x-harness": {"remove": {"scripts": bad}}}
                    )


class RemoveKeysTest(unittest.TestCase):
    DOCUMENT = (
        "{\n"
        '\t"scripts": {\n'
        '\t\t"lint": "wp-scripts lint-js",\n'
        '\t\t"build-js": "node .config/esbuild-js.js"\n'
        "\t},\n"
        '\t"devDependencies": {\n'
        '\t\t"eslint": "^9.0.0",\n'
        '\t\t"@wordpress/scripts": "^36.0.0"\n'
        "\t},\n"
        '\t"name": "updatronix"\n'
        "}\n"
    )

    def test_deletes_only_the_named_keys(self) -> None:
        text, deleted = R.remove_keys(
            self.DOCUMENT, {"scripts": ["build-js"], "devDependencies": ["eslint"]}
        )
        self.assertEqual(deleted, ["devDependencies.eslint", "scripts.build-js"])
        data = json.loads(text)
        self.assertNotIn("build-js", data["scripts"])
        self.assertNotIn("eslint", data["devDependencies"])
        self.assertIn("lint", data["scripts"])
        self.assertIn("@wordpress/scripts", data["devDependencies"])
        self.assertEqual(data["name"], "updatronix")

    def test_a_name_that_is_not_there_deletes_nothing(self) -> None:
        text, deleted = R.remove_keys(self.DOCUMENT, {"scripts": ["zip-theme"]})
        self.assertEqual(deleted, [])
        self.assertEqual(text, self.DOCUMENT)

    def test_an_absent_object_deletes_nothing(self) -> None:
        text, deleted = R.remove_keys(self.DOCUMENT, {"composer": ["lint-php"]})
        self.assertEqual(deleted, [])
        self.assertEqual(text, self.DOCUMENT)

    def test_removal_preserves_tab_indentation_and_key_order(self) -> None:
        text, _ = R.remove_keys(self.DOCUMENT, {"scripts": ["build-js"]})
        self.assertIn('\n\t"scripts"', text)
        # `name` was last and stays last: keys are never reordered.
        self.assertTrue(text.rstrip().endswith('"updatronix"\n}'))

    def test_several_names_at_once(self) -> None:
        _, deleted = R.remove_keys(
            self.DOCUMENT,
            {"scripts": ["lint", "build-js"], "devDependencies": ["eslint"]},
        )
        self.assertEqual(
            sorted(deleted),
            ["devDependencies.eslint", "scripts.build-js", "scripts.lint"],
        )

    def test_rejects_a_non_object_document(self) -> None:
        with self.assertRaises(R.RenderError):
            R.remove_keys("[1]", {"scripts": ["lint"]})

    def test_empty_document_is_left_alone(self) -> None:
        self.assertEqual(R.remove_keys("", {"scripts": ["lint"]}), ("", []))


class OutstandingRemovalsTest(unittest.TestCase):
    def test_reports_only_what_is_still_present(self) -> None:
        document = '{"scripts": {"lint-js": "x"}, "devDependencies": {}}'
        self.assertEqual(
            R.outstanding_removals(
                document, {"scripts": ["lint-js", "zip-theme"], "devDependencies": ["eslint"]}
            ),
            ["scripts.lint-js"],
        )

    def test_empty_when_everything_is_gone(self) -> None:
        document = '{"scripts": {"lint": "x"}}'
        self.assertEqual(
            R.outstanding_removals(document, {"scripts": ["lint-js"]}), []
        )

    def test_empty_list_when_nothing_was_declared(self) -> None:
        self.assertEqual(R.outstanding_removals('{"a": 1}', {}), [])

    def test_invalid_json_is_an_error_not_a_pass(self) -> None:
        # A document that cannot be read is not a document that is in sync.
        with self.assertRaises(R.RenderError):
            R.outstanding_removals("{broken", {"scripts": ["lint-js"]})


if __name__ == "__main__":
    unittest.main()
