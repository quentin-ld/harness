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

    def test_the_mirror_names_the_manifest_it_is_built_from(self) -> None:
        # The old script read its URL list from a project's `.agents/tasks/`
        # file, which no longer exists anywhere: the mirror could not be
        # rebuilt at all. The input is named, and it is in the repository.
        doc = self.builder.assemble([], {}, "2026-01-01T00:00:00Z")
        self.assertIn("mirrors/manifests/style-guide.urls", doc)
        self.assertTrue((REPO / "mirrors" / "manifests" / "style-guide.urls").is_file())
