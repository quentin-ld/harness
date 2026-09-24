"""Tests for project detection.

Detection is header-driven on purpose: the same theme is checked out under
different directory names in different sites, so a directory name is not an
identity.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.project import Project, ProjectError

PLUGIN_MAIN = """<?php
/**
 * Plugin Name:       Updatronix
 * Description:       Update manager.
 * Version:           1.0.3
 * Requires at least: 6.2
 * Requires PHP:      8.1
 * Text Domain:       updatronix
 * @package updatronix
 */

define( 'UPDATRONIX_VERSION', '1.0.3' );
"""

THEME_STYLE = """/*
Theme Name: Basecoat
Theme URI: https://example.test
Template: generatepress
Version: 2
Requires PHP: 8.2
Text Domain: basecoat
*/
"""


class ProjectFixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def make_plugin(self, directory: str = "updatronix") -> Path:
        path = self.root / "wp-content/plugins" / directory
        path.mkdir(parents=True)
        (path / "index.php").write_text("<?php\n", encoding="utf-8")
        (path / f"{directory}.php").write_text(PLUGIN_MAIN, encoding="utf-8")
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        return path

    def make_theme(self, directory: str = "basecoat") -> Path:
        path = self.root / "wp-content/themes" / directory
        path.mkdir(parents=True)
        (path / "style.css").write_text(THEME_STYLE, encoding="utf-8")
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        return path


class DetectionTest(ProjectFixture):
    def test_detects_a_plugin_from_its_header(self) -> None:
        project = Project.load(self.make_plugin())
        self.assertEqual(project.kind, "plugin")
        self.assertEqual(project.name, "Updatronix")
        self.assertEqual(project.main_file, "updatronix.php")
        self.assertEqual(project.text_domain, "updatronix")
        self.assertEqual(project.php_min, "8.1")
        self.assertEqual(project.wp_min, "6.2")
        self.assertEqual(project.version_const, "UPDATRONIX_VERSION")

    def test_detects_a_theme_from_style_css(self) -> None:
        project = Project.load(self.make_theme())
        self.assertEqual(project.kind, "theme")
        self.assertEqual(project.name, "Basecoat")
        self.assertEqual(project.main_file, "style.css")
        self.assertEqual(project.text_domain, "basecoat")
        self.assertEqual(project.php_min, "8.2")

    def test_slug_comes_from_the_directory_not_the_header(self) -> None:
        project = Project.load(self.make_theme("holdmywp-theme"))
        self.assertEqual(project.slug, "holdmywp-theme")
        self.assertEqual(project.text_domain, "basecoat")

    def test_relative_web_root(self) -> None:
        root = self.make_plugin()
        project = Project.load(root)
        self.assertEqual(project.rel_web_root, "wp-content/plugins/updatronix")

    def test_rejects_a_directory_that_is_neither(self) -> None:
        empty = self.root / "not-a-project"
        empty.mkdir()
        (empty / "index.php").write_text("<?php\n", encoding="utf-8")
        with self.assertRaises(ProjectError):
            Project.load(empty)

    def test_rejects_a_missing_directory(self) -> None:
        with self.assertRaises(ProjectError):
            Project.load(self.root / "nope")

    def test_text_domain_falls_back_to_the_directory(self) -> None:
        root = self.make_plugin("anon-plugin")
        (root / "anon-plugin.php").write_text(
            "<?php\n/**\n * Plugin Name: Anon\n */\n", encoding="utf-8"
        )
        self.assertEqual(Project.load(root).text_domain, "anon-plugin")


class FactsTest(ProjectFixture):
    def test_facts_cover_every_token_used_by_the_templates(self) -> None:
        project = Project.load(self.make_plugin())
        facts = project.facts("9.9.9")
        for token in (
            "HARNESS_VERSION",
            "PROJECT_KIND",
            "PROJECT_SLUG",
            "PROJECT_NAME",
            "PROJECT_TEXT_DOMAIN",
            "PROJECT_MAIN_FILE",
            "PROJECT_PHP_MIN",
            "PROJECT_WP_MIN",
            "PROJECT_VERSION_CONST",
            "PROJECT_REMOTE",
            "PROJECT_WEB_ROOT_REL",
            "PROJECT_GRAFT_SCOPE",
            "PROJECT_PHPUNIT_DIR",
            "PROJECT_SOURCE_DIRS",
            "PROJECT_SOURCE_DIRS_JSON",
        ):
            self.assertIn(token, facts)

    def test_harness_version_is_passed_through(self) -> None:
        project = Project.load(self.make_plugin())
        self.assertEqual(project.facts("9.9.9")["HARNESS_VERSION"], "9.9.9")

    def test_php_min_defaults_when_absent(self) -> None:
        root = self.make_theme("bare")
        (root / "style.css").write_text(
            "/*\nTheme Name: Bare\nText Domain: bare\n*/\n", encoding="utf-8"
        )
        self.assertEqual(Project.load(root).facts("0")["PROJECT_PHP_MIN"], "8.1")


if __name__ == "__main__":
    unittest.main()
