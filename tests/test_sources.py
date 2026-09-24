"""Integrity tests for the declared sources.

These are the tests that keep the generator honest: a template that does not
exist, a token nobody provides, or two sources claiming the same destination
all produce a *quiet* wrong result at sync time. Here they are loud.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness import render as R
from harness.project import Project
from harness.site import SITE_AGENTS_BLOCK, site_facts, site_sources
from harness.skilldoc import SkillDoc
from harness.sources import (
    ALL,
    BLOCK,
    CLASSES,
    MERGE,
    OWNED,
    SOURCES,
    SOURCES_DIR,
    SourceFile,
    by_class,
    for_project,
)

PLUGIN_FIXTURE = """<?php
/**
 * Plugin Name: Fixture
 * Requires PHP: 8.1
 * Requires at least: 6.2
 * Text Domain: fixture
 */
"""

THEME_FIXTURE = """/*
Theme Name: Fixture
Text Domain: fixture
*/
"""

EXECUTABLE = (
    "bin/harness",
    ".githooks/pre-commit",
    ".githooks/pre-push",
    ".githooks/pre-release",
)


class FixtureMixin(unittest.TestCase):
    """Builds throwaway projects, disposed of by the test runner."""

    def make_project(self, kind: str) -> Project:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)

        root = Path(tmp.name)
        (root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        if kind == "plugin":
            path = root / "wp-content/plugins/fixture"
            path.mkdir(parents=True)
            (path / "fixture.php").write_text(PLUGIN_FIXTURE, encoding="utf-8")
        else:
            path = root / "wp-content/themes/fixture"
            path.mkdir(parents=True)
            (path / "style.css").write_text(THEME_FIXTURE, encoding="utf-8")
        return Project.load(path)


class SourceIntegrityTest(FixtureMixin):
    def test_sources_are_declared(self) -> None:
        self.assertTrue(SOURCES, "the generator would produce nothing")

    def test_every_declared_class_is_implemented(self) -> None:
        for source in SOURCES:
            self.assertIn(source.klass, CLASSES, source.dest)

    def test_every_template_exists(self) -> None:
        # A missing template used to surface only at sync time, per project.
        # It belongs here, where it fails once and names the file.
        for source in SOURCES:
            path = SOURCES_DIR / source.src
            self.assertTrue(path.is_file(), f"missing template: {source.src}")

    def test_every_template_renders_for_a_plugin(self) -> None:
        facts = self.make_project("plugin").facts("0.0.0")
        for source in SOURCES:
            with self.subTest(source=source.src):
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
                )

    def test_every_template_renders_for_a_theme(self) -> None:
        facts = self.make_project("theme").facts("0.0.0")
        for source in SOURCES:
            with self.subTest(source=source.src):
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
                )

    def test_templates_leave_no_unrendered_placeholder(self) -> None:
        # Catches a token written in lowercase, which render_tokens ignores by
        # design and which would otherwise ship verbatim into every project.
        facts = self.make_project("plugin").facts("0.0.0")
        for source in SOURCES:
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            with self.subTest(source=source.src):
                self.assertNotIn("{{", rendered)

    def test_no_two_sources_target_the_same_destination_for_one_kind(self) -> None:
        for kind in ("plugin", "theme"):
            destinations = [s.dest for s in for_project(self.make_project(kind))]
            duplicates = {d for d in destinations if destinations.count(d) > 1}
            with self.subTest(kind=kind):
                self.assertEqual(duplicates, set())

    def test_executable_sources_declare_an_executable_mode(self) -> None:
        declared = {source.dest: source for source in SOURCES}
        for dest in EXECUTABLE:
            self.assertIn(dest, declared, dest)
            mode = declared[dest].mode
            self.assertIsNotNone(mode, dest)
            self.assertTrue(mode & 0o111, dest)

    def test_scopes_are_known(self) -> None:
        for source in SOURCES:
            for kind in source.scope:
                self.assertIn(kind, (ALL, "plugin", "theme"), source.dest)

    def test_merge_templates_are_json_objects(self) -> None:
        for source in by_class(MERGE):
            data = json.loads((SOURCES_DIR / source.src).read_text(encoding="utf-8"))
            self.assertIsInstance(data, dict, source.src)

    def test_block_templates_carry_no_markers_of_their_own(self) -> None:
        # The engine adds the markers. A template carrying its own would make
        # the block ambiguous on the second sync.
        for source in by_class(BLOCK):
            text = (SOURCES_DIR / source.src).read_text(encoding="utf-8")
            self.assertNotIn(R.BLOCK_START, text, source.src)
            self.assertNotIn(R.BLOCK_END, text, source.src)

    def test_owned_shell_templates_start_with_a_shebang(self) -> None:
        for source in by_class(OWNED):
            if not source.dest.endswith((".sh", "/harness")):
                continue
            text = (SOURCES_DIR / source.src).read_text(encoding="utf-8")
            self.assertTrue(text.startswith("#!"), source.src)

    def test_all_scope_matches_every_kind(self) -> None:
        source = SourceFile(klass=OWNED, src="x", dest="y", scope=frozenset({ALL}))
        for kind in ("plugin", "theme"):
            self.assertTrue(source.applies_to(self.make_project(kind)))

    def test_plugin_scope_excludes_themes(self) -> None:
        source = SourceFile(
            klass=OWNED, src="x", dest="y", scope=frozenset({"plugin"})
        )
        self.assertTrue(source.applies_to(self.make_project("plugin")))
        self.assertFalse(source.applies_to(self.make_project("theme")))


class SiteSourceIntegrityTest(unittest.TestCase):
    """The site control plane is generated too, and was uncovered.

    A block payload that carried literal harness markers shipped in
    `sources/site/blocks/AGENTS.site.md` and corrupted the file on the second
    sync. The integrity suite could not see it because it only walked `SOURCES`,
    which is static. The site sources are declared elsewhere, so they are
    checked separately here rather than trusted.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        (self.site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        (self.site / ".ddev").mkdir()
        (self.site / ".ddev/config.yaml").write_text(
            "name: fixture-site\ntype: wordpress\n", encoding="utf-8"
        )
        project = self.site / "wp-content/plugins/fixture"
        project.mkdir(parents=True)
        (project / ".git").mkdir()
        (project / "fixture.php").write_text(PLUGIN_FIXTURE, encoding="utf-8")

    def test_every_site_template_exists(self) -> None:
        for source in site_sources():
            self.assertTrue(
                (SOURCES_DIR / source.src).is_file(), f"missing template: {source.src}"
            )

    def test_every_site_template_renders(self) -> None:
        facts = site_facts(self.site)
        for source in site_sources():
            with self.subTest(source=source.src):
                R.render_tokens(
                    (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
                )

    def test_no_unrendered_placeholder_remains(self) -> None:
        facts = site_facts(self.site)
        for source in site_sources():
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            with self.subTest(source=source.src):
                self.assertNotIn("{{", rendered)

    def test_block_payloads_carry_no_markers(self) -> None:
        # The regression that motivated this class.
        facts = site_facts(self.site)
        for source in site_sources():
            if source.klass != BLOCK:
                continue
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            with self.subTest(source=source.src):
                self.assertNotIn(R.BLOCK_START, rendered)
                self.assertNotIn(R.BLOCK_END, rendered)

    def test_site_skill_frontmatter_names_match_their_folders(self) -> None:
        facts = site_facts(self.site)
        for source in site_sources():
            if ".reasonix/skills/" not in source.dest:
                continue
            folder = source.dest.split("/")[2]
            rendered = R.render_tokens(
                (SOURCES_DIR / source.src).read_text(encoding="utf-8"), facts
            )
            document = SkillDoc.parse(rendered, fallback_name=folder)
            with self.subTest(source=source.src):
                self.assertEqual(document.errors(folder=folder), [])

    def test_site_destinations_are_unique(self) -> None:
        destinations = [source.dest for source in site_sources()]
        self.assertEqual(len(destinations), len(set(destinations)))

    def test_the_fleet_table_reaches_the_agents_file(self) -> None:
        facts = site_facts(self.site)
        rendered = R.render_tokens(
            (SOURCES_DIR / SITE_AGENTS_BLOCK).read_text(encoding="utf-8"), facts
        )
        self.assertIn("fixture", rendered)
        self.assertIn("1", facts["FLEET_COUNT"])


if __name__ == "__main__":
    unittest.main()
