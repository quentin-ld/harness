"""`harness docs find` — the documentation lookup.

`DESIGN.md` section 8 fixes access to the mirrors as lookup, never load, and
names the interface. Two things go wrong quietly: a ranking that puts a term
match above the phrase someone typed, and an excerpt without the `file:line`
that lets a reader check it.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from harness import docs

REPO = Path(__file__).resolve().parent.parent


class DocsFindTest(unittest.TestCase):
    """The lookup itself, on fixtures rather than on the 3.2 MB mirrors."""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "one.md").write_text(
            "# Guide\n"
            "\n"
            "A nonce is a number used once.\n"
            "\n"
            "Verification of the nonce happens on the server, and the nonce is\n"
            "checked again later.\n"
            "\n"
            "## Nonce verification\n"
            "\n"
            "Unrelated closing paragraph.\n",
            encoding="utf-8",
        )
        (self.root / "nested").mkdir()
        (self.root / "nested" / "two.md").write_text(
            "Nothing to see here.\nA nonce alone.\n", encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_a_heading_match_outranks_a_paragraph_match(self) -> None:
        got = docs.find("nonce verification", root=self.root, limit=5)
        self.assertEqual(got[0].line, 8)
        self.assertIn("## Nonce verification", got[0].text)

    def test_every_term_must_appear_before_the_fallback(self) -> None:
        # No line carries both terms *and* the phrase is absent, so the terms
        # match; a query with a term that appears nowhere falls back to the
        # lines that carry the rest rather than returning nothing.
        got = docs.find("nonce verification", root=self.root, limit=5)
        self.assertTrue(all("nonce" in e.text.lower() for e in got))
        fallback = docs.find("nonce zzzznotpresent", root=self.root, limit=5)
        self.assertTrue(fallback)
        self.assertTrue(all("nonce" in e.text.lower() for e in fallback))

    def test_the_reference_points_at_the_matching_line(self) -> None:
        got = docs.find("used once", root=self.root, limit=1)
        self.assertEqual(got[0].path, f"{self.root.name}/one.md")
        lines = (self.root / "one.md").read_text(encoding="utf-8").splitlines()
        self.assertIn("used once", lines[got[0].line - 1])

    def test_nested_mirrors_are_searched_too(self) -> None:
        got = docs.find("nothing to see", root=self.root, limit=5)
        self.assertEqual(got[0].path, f"{self.root.name}/nested/two.md")

    def test_an_empty_query_returns_nothing(self) -> None:
        self.assertEqual(docs.find("   ", root=self.root), [])
        self.assertEqual(docs.find("!!!", root=self.root), [])

    def test_the_limit_is_honoured(self) -> None:
        self.assertEqual(len(docs.find("nonce", root=self.root, limit=1)), 1)

    def test_the_mirror_files_are_the_two_mirrors(self) -> None:
        names = {p.name for p in docs.mirror_files()}
        self.assertIn("docs-library.md", names)
        self.assertIn("wordpress-documentation-style-guide-consolidated.md", names)


class DocsCliTest(unittest.TestCase):
    """`harness docs find` — the interface `DESIGN.md` section 8 names."""

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, "-m", "harness", *args],
            cwd=REPO,
            capture_output=True,
            text=True,
        )

    def test_find_prints_a_reference_and_an_excerpt(self) -> None:
        result = self._run("docs", "find", "nonce", "--limit", "2")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--- mirrors/", result.stdout)

    def test_find_json_is_machine_readable(self) -> None:
        result = self._run("docs", "find", "nonce", "--limit", "2", "--json")
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertTrue(payload)
        for entry in payload:
            self.assertIn("line", entry)
            self.assertIn("file", entry)
            self.assertTrue(entry["file"].startswith("mirrors/"))

    def test_a_miss_exits_non_zero_so_a_shell_can_tell(self) -> None:
        result = self._run("docs", "find", "zzzznotpresentanywhere")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no excerpt", result.stderr)
