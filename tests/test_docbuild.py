"""The two documentation-mirror rebuilders.

`DESIGN.md` section 8 moves the large upstream mirrors out of the projects and
moves the generators that build them here, "and gain tests". A rebuilder can go
wrong quietly: a manifest with a host it cannot fetch would ship a mirror that
looks complete and is not; a page that failed to fetch would vanish from the
file instead of being visible in it; and a mirror's marker or table of contents
going missing is the lookup returning nothing for a file that is all there.

The rebuilders are loaded by path: they live in `mirrors/tools/`, next to the
mirrors they build, and they run standalone.
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOOLS = REPO / "mirrors" / "tools"


def _load(name: str):
    """Import one of `mirrors/tools/*.py` by path.

    They are not package modules — they run from a checkout, next to the mirror
    they rebuild — so the suite loads them the way the shell does.
    """
    if str(TOOLS) not in sys.path:
        sys.path.insert(0, str(TOOLS))
    spec = importlib.util.spec_from_file_location(name, TOOLS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


class DocsLibraryBuilderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.builder = _load("build_docs_library_consolidated")

    def test_manifest_parses_lines_and_ignores_comments(self) -> None:
        urls = self.builder.parse_manifest(
            "# a comment\n\nhttps://developer.wordpress.org/plugins/\n"
            "https://developer.wordpress.org/plugins/\n"
            "not-a-url\nhttp://insecure.example/x\n"
            "https://developer.wordpress.org/themes/  # trailing note\n"
        )
        self.assertEqual(
            urls,
            [
                "https://developer.wordpress.org/plugins/",
                "https://developer.wordpress.org/themes/",
            ],
        )

    def test_only_wordpress_hosts_are_fetched(self) -> None:
        self.assertEqual(
            self.builder.fetch_mode("https://developer.wordpress.org/plugins/"),
            "wordpress_md",
        )
        self.assertEqual(self.builder.fetch_mode("https://wordpress.org/x"), "wordpress_md")
        self.assertEqual(self.builder.fetch_mode("https://github.com/a/b"), "external_stub")
        self.assertEqual(self.builder.fetch_mode("https://example.com/x"), "external_stub")

    def test_normalising_strips_the_link_punctuation(self) -> None:
        self.assertEqual(
            self.builder.normalize_url("https://developer.wordpress.org/x/#section"),
            "https://developer.wordpress.org/x/",
        )
        self.assertEqual(self.builder.normalize_url("(https://wordpress.org/a)"), "https://wordpress.org/a")

    def test_the_export_url_is_the_canonical_one_plus_a_format(self) -> None:
        self.assertEqual(
            self.builder.md_fetch_url("https://developer.wordpress.org/plugins/"),
            "https://developer.wordpress.org/plugins?output_format=md",
        )
        self.assertTrue(
            self.builder.md_fetch_url("https://x.org/a?b=1").endswith("&output_format=md")
        )

    def _assemble(self, urls, fetched):
        return self.builder.assemble(urls, fetched, "2026-01-01T00:00:00Z")

    def test_the_mirror_keeps_its_markers_and_its_table_of_contents(self) -> None:
        doc = self._assemble(
            ["https://developer.wordpress.org/plugins/"],
            {"https://developer.wordpress.org/plugins/": ("Plugin Handbook", "Body.")},
        )
        self.assertIn(self.builder.MARKER_START, doc)
        self.assertIn(self.builder.MARKER_END, doc)
        self.assertIn("### Mirror table of contents", doc)
        self.assertIn("**Source:** https://developer.wordpress.org/plugins/", doc)
        self.assertLess(doc.index(self.builder.MARKER_START), doc.index(self.builder.MARKER_END))

    def test_a_stub_host_says_it_is_a_stub(self) -> None:
        doc = self._assemble(["https://github.com/a/b"], {})
        self.assertIn("External URL (not mirrored here)", doc)
        self.assertIn("**Mirror:** stub only (`external_stub`)", doc)

    def test_a_page_that_was_not_fetched_is_visible_in_the_file(self) -> None:
        # A rebuild that could not reach a page must not produce a mirror that
        # looks complete. The section is written, and it says what happened.
        doc = self._assemble(["https://developer.wordpress.org/plugins/"], {})
        self.assertIn("**FETCH FAILED** (2026-01-01)", doc)
        self.assertIn("**Source:** https://developer.wordpress.org/plugins/", doc)

    def test_the_title_and_the_chrome_are_split(self) -> None:
        raw = (
            "Title: Plugin Basics\n\n---\n\n# Plugin Basics\n\nReal body.\n\n"
            "## Was this article helpful?\n\nYes/No\n"
        )
        title, body = self.builder.extract_title_and_body(raw)
        self.assertEqual(title, "Plugin Basics")
        self.assertIn("Real body.", body)
        self.assertNotIn("Was this article helpful", body)


class StyleGuideBuilderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.builder = _load("build_style_guide_consolidated")

    def test_only_wordpress_pages_are_kept_and_the_rest_are_reported(self) -> None:
        text = (
            "https://make.wordpress.org/docs/style-guide/\n"
            "https://github.com/example/repo\n"
        )
        self.assertEqual(
            self.builder.parse_style_urls(text),
            ["https://make.wordpress.org/docs/style-guide/"],
        )
        self.assertEqual(
            self.builder.report_foreign(text, self.builder.parse_style_urls(text)),
            ["https://github.com/example/repo"],
        )

    def test_the_mirror_carries_its_frontmatter_and_its_contents(self) -> None:
        url = "https://make.wordpress.org/docs/style-guide/"
        doc = self.builder.assemble([url], {url: ("Introduction", "Text.")}, "2026-01-01T00:00:00Z")
        self.assertTrue(doc.startswith("---\n"))
        self.assertIn("generated_at: 2026-01-01T00:00:00Z", doc)
        self.assertIn("## Table of contents", doc)
        self.assertIn("**Source:** ", doc)

    def test_a_page_that_was_not_fetched_is_visible_in_the_file(self) -> None:
        url = "https://make.wordpress.org/docs/style-guide/"
        doc = self.builder.assemble([url], {}, "2026-01-01T00:00:00Z")
        self.assertIn("**FETCH FAILED** (2026-01-01)", doc)

    def test_an_empty_export_is_named_rather_than_left_blank(self) -> None:
        # `formatting/headings/` and `formatting/obsolete-content/`, both last
        # modified April 2021, export their frontmatter and nothing else, while
        # the live HTML page carries the whole article. A section with nothing
        # under it reads as a fetch that was silently dropped, and a re-fetch
        # never changes it — so the empty body says what it is instead.
        url = "https://make.wordpress.org/docs/style-guide/formatting/headings/"
        doc = self.builder.assemble(
            [url], {url: ("Headings and titles", "")}, "2026-01-01T00:00:00Z"
        )
        self.assertIn("**EMPTY UPSTREAM EXPORT**", doc)
        self.assertIn(url, doc.split("**EMPTY UPSTREAM EXPORT**", 1)[1])
        # The distinction is the point: this is not a fetch that failed.
        self.assertNotIn("**FETCH FAILED**", doc)

    def test_a_body_that_arrived_is_left_alone(self) -> None:
        url = "https://make.wordpress.org/docs/style-guide/"
        doc = self.builder.assemble(
            [url], {url: ("Introduction", "Real text.")}, "2026-01-01T00:00:00Z"
        )
        self.assertIn("Real text.", doc)
        self.assertNotIn("**EMPTY UPSTREAM EXPORT**", doc)
        self.assertNotIn("**FETCH FAILED**", doc)

    def test_the_mirror_names_the_manifest_it_is_built_from(self) -> None:
        # The old script read its URL list from a project's `.agents/tasks/`
        # file, which no longer exists anywhere: the mirror could not be
        # rebuilt at all. The input is named, and it is in the repository.
        doc = self.builder.assemble([], {}, "2026-01-01T00:00:00Z")
        self.assertIn("mirrors/manifests/style-guide.urls", doc)
        self.assertTrue((REPO / "mirrors" / "manifests" / "style-guide.urls").is_file())


def _tree(root: Path) -> dict[str, str]:
    """Every Markdown file under ``root``, keyed by its relative path."""
    return {
        path.relative_to(root).as_posix(): path.read_text(encoding="utf-8")
        for path in root.rglob("*.md")
    }


class StyleGuideReferencesTest(unittest.TestCase):
    """The references the `writing` skill opens, cut from the style-guide mirror.

    `writing` names the WordPress Documentation Style Guide as its standard and,
    until this existed, carried none of it. The cut is a projection of the
    mirror, so the failures worth a test are the ones a projection hides: a page
    that silently went nowhere, and a checked-in file that stopped matching what
    the tool produces.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.tool = _load("build_style_guide_references")
        cls.references = REPO / "sources" / "skills" / "writing" / "references"

    def page(self, url: str, body: str = "# Title\n\nText.\n") -> str:
        return f'<span id="x"></span>\n## Title\n\n**Source:** {url}\n\n{body}\n---\n\n'

    def test_a_page_is_routed_by_its_url_and_not_by_its_place(self) -> None:
        mirror = self.page(
            "https://make.wordpress.org/docs/style-guide/language-grammar/verbs/"
        )
        pages = self.tool.split_pages(mirror)
        self.assertEqual(len(pages), 1)
        self.assertEqual(self.tool.reference_for(pages[0][0]), "language-and-grammar.md")

    def test_the_dictionary_is_split_per_letter(self) -> None:
        cases = {
            "https://make.wordpress.org/docs/style-guide/word-list/a/": "word-list/a.md",
            "https://make.wordpress.org/docs/style-guide/word-list/z/": "word-list/z.md",
            "https://make.wordpress.org/docs/style-guide/word-list/numbers/": "word-list/numbers.md",
            "https://make.wordpress.org/docs/style-guide/word-list/": "word-list/index.md",
        }
        for url, expected in cases.items():
            with self.subTest(url=url):
                self.assertEqual(self.tool.reference_for(url), expected)

    def test_an_unmapped_page_is_a_hard_error(self) -> None:
        with self.assertRaises(self.tool.UnmappedPage):
            self.tool.reference_for(
                "https://make.wordpress.org/docs/style-guide/marketing/"
            )

    def test_the_non_rules_are_named_rather_than_dropped(self) -> None:
        self.assertTrue(self.tool.NOT_RULES)
        for url in self.tool.NOT_RULES:
            with self.subTest(url=url):
                self.assertIsNone(self.tool.reference_for(url))

    def test_a_category_with_no_page_is_a_hard_error(self) -> None:
        pages = [
            (
                "https://make.wordpress.org/docs/style-guide/linking/link-text/",
                "# Link text\n\nText.\n---\n",
            )
        ]
        with self.assertRaises(self.tool.BuildError):
            self.tool.assemble(pages)

    def test_the_export_chrome_is_cut_and_the_heading_survives(self) -> None:
        body = (
            "# Hyphens\n\n"
            "## In this article\n\n"
            " * [Compound words](https://example.invalid/x)\n\n"
            "[↑ Back to top](https://example.invalid/x)\n\n"
            "## \U000E0001[Compound words](https://example.invalid/x)\U000E007F\n\n"
            "Text.\n\n"
            "---\n"
        )
        cleaned = self.tool.clean(body)
        self.assertIn("# Hyphens", cleaned)
        self.assertIn("## Compound words", cleaned)
        self.assertIn("Text.", cleaned)
        for gone in ("In this article", "Back to top", "\U000E0001", "\U000E007F"):
            with self.subTest(gone=gone):
                self.assertNotIn(gone, cleaned)

    def test_every_page_keeps_the_url_that_proves_where_it_came_from(self) -> None:
        urls = [
            "https://make.wordpress.org/docs/style-guide/general-guidelines/accessibility/",
            "https://make.wordpress.org/docs/style-guide/language-grammar/verbs/",
            "https://make.wordpress.org/docs/style-guide/punctuation/dashes/",
            "https://make.wordpress.org/docs/style-guide/formatting/headings/",
            "https://make.wordpress.org/docs/style-guide/linking/link-text/",
            "https://make.wordpress.org/docs/style-guide/developer-content/placeholders/",
            "https://make.wordpress.org/docs/style-guide/word-list/a/",
        ]
        files = self.tool.assemble(
            self.tool.split_pages("".join(self.page(url) for url in urls))
        )
        self.assertEqual(
            sorted(files),
            [
                "developer-content.md",
                "formatting.md",
                "general-guidelines.md",
                "language-and-grammar.md",
                "linking.md",
                "punctuation.md",
                "word-list/a.md",
            ],
        )
        whole = "".join(files.values())
        for url in urls:
            with self.subTest(url=url):
                self.assertIn(f"**Source:** {url}", whole)

    def test_the_build_is_deterministic(self) -> None:
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            self.assertEqual(self.tool.main(["--out", one]), 0)
            self.assertEqual(self.tool.main(["--out", two]), 0)
            self.assertEqual(_tree(Path(one)), _tree(Path(two)))

    def test_main_fails_loudly_on_an_unmapped_page(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            mirror = Path(tmp) / "mirror.md"
            mirror.write_text(
                self.page("https://make.wordpress.org/docs/style-guide/marketing/copy/"),
                encoding="utf-8",
            )
            self.assertEqual(
                self.tool.main(
                    ["--mirror", str(mirror), "--out", str(Path(tmp) / "out")]
                ),
                1,
            )

    def test_the_checked_in_references_are_byte_identical_to_a_fresh_build(self) -> None:
        # The references are generated, so this comparison is the only thing
        # between an upstream revision and thirteen projects running last
        # year's rules. It also makes a hand-edited reference a failure.
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(self.tool.main(["--out", tmp]), 0)
            built = _tree(Path(tmp))
        self.assertEqual(sorted(built), sorted(_tree(self.references)))
        for name, text in sorted(built.items()):
            with self.subTest(reference=name):
                self.assertEqual(text, (self.references / name).read_text("utf-8"))

    def test_the_reference_set_is_the_six_categories_and_the_dictionary(self) -> None:
        self.assertEqual(
            sorted(path.name for path in self.references.glob("*.md")),
            [
                "developer-content.md",
                "formatting.md",
                "general-guidelines.md",
                "language-and-grammar.md",
                "linking.md",
                "punctuation.md",
            ],
        )
        self.assertEqual(
            sorted(path.name for path in (self.references / "word-list").glob("*.md")),
            sorted(
                [f"{letter}.md" for letter in "abcdefghijklmnopqrstuvwxyz"]
                + ["index.md", "numbers.md", "symbols.md"]
            ),
        )

    def test_no_reference_carries_frontmatter_or_the_export_chrome(self) -> None:
        for path in sorted(self.references.rglob("*.md")):
            text = path.read_text("utf-8")
            with self.subTest(reference=path.name):
                self.assertFalse(text.startswith("---\n"))
                self.assertNotIn("{{", text)
                self.assertNotIn("\U000E0001", text)
                self.assertNotIn("[↑ Back to top]", text)
                self.assertNotIn("## In this article", text)
                self.assertIn("**Source:** https://", text)
