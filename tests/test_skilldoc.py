"""Tests for the skill document format.

The transform from `.agents/skills/` to `.reasonix/skills/` is nearly an
identity, which makes it exactly the kind of code that looks obviously correct
and quietly is not. Every rule here is a way the generated skill could be
subtly wrong.
"""

from __future__ import annotations

import unittest

from harness.skilldoc import (
    DESCRIPTION_MAX,
    DESCRIPTION_WARN,
    SkillDoc,
    SkillDocError,
)

PLAIN = """---
name: architect
description: Full dev cycle. Start every change here.
---

# Architect

Body text.
"""

FOLDED = """---
name: qa
description: >-
  Offensive/hostile QA auditor.
  Assumes everything is wrong until proven otherwise.
---

# QA

Body.
"""


class ParseTest(unittest.TestCase):
    def test_plain_frontmatter(self) -> None:
        doc = SkillDoc.parse(PLAIN)
        self.assertEqual(doc.name, "architect")
        self.assertEqual(doc.description, "Full dev cycle. Start every change here.")
        self.assertEqual(doc.body, "# Architect\n\nBody text.")

    def test_folded_scalar_becomes_one_line(self) -> None:
        doc = SkillDoc.parse(FOLDED)
        self.assertEqual(
            doc.description,
            "Offensive/hostile QA auditor. Assumes everything is wrong until proven otherwise.",
        )

    def test_literal_scalar_preserves_newlines(self) -> None:
        doc = SkillDoc.parse("---\nname: x\ndescription: |\n  line one\n  line two\n---\n\nB\n")
        self.assertEqual(doc.description, "line one line two")

    def test_quoted_description_with_a_colon(self) -> None:
        doc = SkillDoc.parse('---\nname: x\ndescription: "Use when: the parser breaks"\n---\n\nB\n')
        self.assertEqual(doc.description, "Use when: the parser breaks")

    def test_plain_description_with_a_colon_is_not_truncated(self) -> None:
        doc = SkillDoc.parse("---\nname: x\ndescription: Use when: things break\n---\n\nB\n")
        self.assertIn("things break", doc.description)

    def test_extra_frontmatter_keys_are_kept(self) -> None:
        doc = SkillDoc.parse("---\nname: x\ndescription: y\ndisable-model-invocation: true\n---\n\nB\n")
        self.assertEqual(doc.extra.get("disable-model-invocation"), "true")

    def test_crlf_frontmatter(self) -> None:
        doc = SkillDoc.parse("---\r\nname: x\r\ndescription: y\r\n---\r\n\r\nB\r\n")
        self.assertEqual(doc.name, "x")
        self.assertEqual(doc.description, "y")

    def test_missing_frontmatter_raises(self) -> None:
        with self.assertRaises(SkillDocError):
            SkillDoc.parse("# Just a heading\n")

    def test_missing_description_raises(self) -> None:
        with self.assertRaises(SkillDocError):
            SkillDoc.parse("---\nname: x\n---\n\nB\n")

    def test_missing_name_uses_the_fallback(self) -> None:
        doc = SkillDoc.parse("---\ndescription: y\n---\n\nB\n", fallback_name="folder")
        self.assertEqual(doc.name, "folder")

    def test_missing_name_without_fallback_raises(self) -> None:
        with self.assertRaises(SkillDocError):
            SkillDoc.parse("---\ndescription: y\n---\n\nB\n")

    def test_broken_line_raises_instead_of_guessing(self) -> None:
        with self.assertRaises(SkillDocError):
            SkillDoc.parse("---\nname: x\ndescription: y\njust a line\n---\n\nB\n")

    def test_continuation_line_joins_the_previous_key(self) -> None:
        doc = SkillDoc.parse("---\nname: x\ndescription: first\n  second\n---\n\nB\n")
        self.assertEqual(doc.description, "first second")


class RenderTest(unittest.TestCase):
    def test_round_trip_preserves_everything_that_matters(self) -> None:
        original = SkillDoc.parse(FOLDED)
        again = SkillDoc.parse(original.render())
        self.assertEqual(again.name, original.name)
        self.assertEqual(again.description, original.description)
        self.assertEqual(again.body, original.body)

    def test_render_is_idempotent(self) -> None:
        doc = SkillDoc.parse(FOLDED)
        self.assertEqual(doc.render(), SkillDoc.parse(doc.render()).render())

    def test_description_lands_on_one_line(self) -> None:
        rendered = SkillDoc.parse(FOLDED).render()
        self.assertIn("description: Offensive/hostile QA auditor.", rendered)
        self.assertNotIn(">-\n", rendered)

    def test_quotes_only_when_yaml_would_misread(self) -> None:
        plain = SkillDoc(name="x", description="Use when things break", body="B")
        self.assertIn("description: Use when things break\n", plain.render())
        colon = SkillDoc(name="x", description="Use when: things break", body="B")
        self.assertIn('description: "Use when: things break"\n', colon.render())

    def test_quotes_are_escaped(self) -> None:
        doc = SkillDoc(name="x", description='Use when: say "hi"', body="B")
        self.assertIn('\\"hi\\"', doc.render())

    def test_extra_keys_survive_the_round_trip(self) -> None:
        source = "---\nname: x\ndescription: y\ndisable-model-invocation: true\n---\n\nB\n"
        rendered = SkillDoc.parse(source).render()
        self.assertIn("disable-model-invocation: true", rendered)

    def test_document_ends_with_exactly_one_newline(self) -> None:
        rendered = SkillDoc(name="x", description="y", body="Body").render()
        self.assertTrue(rendered.endswith("Body\n"))
        self.assertFalse(rendered.endswith("\n\n"))


class ProblemsTest(unittest.TestCase):
    def doc(self, **kwargs) -> SkillDoc:
        base = {"name": "x", "description": "Use when things break", "body": "Body"}
        base.update(kwargs)
        return SkillDoc(**base)

    def test_clean_document_has_no_problems(self) -> None:
        self.assertEqual(self.doc().problems(folder="x"), [])

    def test_folder_mismatch_is_an_error(self) -> None:
        problems = self.doc(name="architect").problems(folder="resume")
        self.assertTrue(any(p.level == "error" and "folder" in p.message for p in problems))

    def test_invalid_identifier_is_an_error(self) -> None:
        for bad in ("_leading", "Uppercase", "with space", "", "a" * 65):
            with self.subTest(name=bad):
                problems = self.doc(name=bad).problems()
                self.assertTrue(any(p.level == "error" for p in problems))

    def test_a_terse_description_is_not_flagged(self) -> None:
        # A previous, removed check demanded a literal trigger phrase and fired
        # on every skill in the fleet. Guard the removal: a short description
        # that plainly states its purpose must stay clean.
        for text in (
            "Full dev cycle. Start every change here.",
            "Continue dev work on worker tier.",
            "Release cycle. Owner authorizes the version bump.",
        ):
            with self.subTest(text=text):
                self.assertEqual(self.doc(description=text).problems(), [])

    def test_long_description_warns_then_errors(self) -> None:
        warn = self.doc(description="Use when " + "x" * DESCRIPTION_WARN).problems()
        self.assertTrue(any(p.level == "warn" for p in warn))
        error = self.doc(description="Use when " + "x" * DESCRIPTION_MAX).problems()
        self.assertTrue(any(p.level == "error" for p in error))

    def test_empty_body_is_an_error(self) -> None:
        problems = self.doc(body="   \n").problems()
        self.assertTrue(any(p.level == "error" and "empty" in p.message for p in problems))

    def test_unresolved_token_is_an_error(self) -> None:
        problems = self.doc(body="Body with {{LEFT_OVER}} inside").problems()
        self.assertTrue(any(p.level == "error" and "token" in p.message for p in problems))

    def test_errors_helper_filters_warnings_out(self) -> None:
        doc = self.doc(description="Use when " + "x" * DESCRIPTION_WARN)
        self.assertEqual(doc.errors(folder="x"), [])
        self.assertTrue(doc.problems(folder="x"))

    def test_title_falls_back_to_the_name(self) -> None:
        self.assertEqual(self.doc(body="No heading here").title, "x")
        self.assertEqual(self.doc(body="## Second\n").title, "x")
        self.assertEqual(self.doc(body="# Real Title\n").title, "Real Title")


if __name__ == "__main__":
    unittest.main()
