"""Tests for project detection.

Detection is header-driven on purpose: the same theme is checked out under
different directory names in different sites, so a directory name is not an
identity.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.project import Project, ProjectError, detect_phpunit_dir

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

# No `Template:` line: this is a plain theme. The child cases append the header,
# which is what makes them read as child cases rather than as an accident of the
# shared fixture.
THEME_STYLE = """/*
Theme Name: Basecoat
Theme URI: https://example.test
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

    def make_child(self, directory: str = "basecoat-gp") -> Path:
        path = self.make_theme(directory)
        style = path / "style.css"
        style.write_text(
            style.read_text(encoding="utf-8").replace(
                "Theme URI:", "Template:     generatepress\nTheme URI:"
            ),
            encoding="utf-8",
        )
        return path

    def make_theme(self, directory: str = "basecoat") -> Path:
        path = self.root / "wp-content/themes" / directory
        path.mkdir(parents=True)
        (path / "style.css").write_text(THEME_STYLE, encoding="utf-8")
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        return path


class ShapeTest(ProjectFixture):
    """Which of the fleet's five shapes a project is.

    Derived rather than declared, so a project added tomorrow is classified
    without anyone remembering to classify it. It replaced a condition on one
    named file existing -- `assets/src/js/safe-mode-augment.js` -- which was true
    of updatronix-pro and of no other plugin by accident, and would have stopped
    being true the day a second plugin added a second entry.
    """

    def test_a_plugin_with_one_entry(self) -> None:
        self.assertEqual("plugin", Project.load(self.make_plugin()).shape)

    def test_a_plugin_with_a_second_entry(self) -> None:
        path = self.make_plugin()
        (path / "assets/src/js").mkdir(parents=True)
        (path / "assets/src/js/safe-mode-augment.js").write_text("", encoding="utf-8")
        self.assertEqual("plugin-multi-entry", Project.load(path).shape)

    def test_a_plugin_with_only_subdirectories_is_single_entry(self) -> None:
        # updatronix and zenpress both have assets/src/js/, but only
        # subdirectories -- components, hooks, pages. Those are modules, not
        # entries, and a top-level glob is what separates them.
        path = self.make_plugin()
        (path / "assets/src/js/hooks").mkdir(parents=True)
        (path / "assets/src/js/hooks/thing.js").write_text("", encoding="utf-8")
        self.assertEqual("plugin", Project.load(path).shape)

    def test_a_plain_theme(self) -> None:
        self.assertEqual("theme", Project.load(self.make_theme()).shape)

    def test_a_block_theme_by_theme_json(self) -> None:
        path = self.make_theme()
        (path / "theme.json").write_text("{}", encoding="utf-8")
        self.assertEqual("theme-block", Project.load(path).shape)

    def test_a_block_theme_by_templates(self) -> None:
        path = self.make_theme()
        (path / "templates").mkdir()
        self.assertEqual("theme-block", Project.load(path).shape)

    def test_a_child_theme(self) -> None:
        self.assertEqual("theme-child", Project.load(self.make_child()).shape)

    def test_a_child_wins_over_block(self) -> None:
        # peashup-theme is a child AND has no theme.json; basecoat-gp is a child
        # of GeneratePress. A child that also shipped a theme.json would still
        # be a child, because the parent relationship changes more.
        path = self.make_child()
        (path / "theme.json").write_text("{}", encoding="utf-8")
        self.assertEqual("theme-child", Project.load(path).shape)

    def test_an_override_settles_it(self) -> None:
        path = self.make_plugin()
        (path / ".harness").mkdir()
        (path / ".harness/shape").write_text("plugin-multi-entry\n", encoding="utf-8")
        self.assertEqual("plugin-multi-entry", Project.load(path).shape)

    def test_the_shape_reaches_the_templates(self) -> None:
        path = self.make_plugin()
        (path / "assets/src/js").mkdir(parents=True)
        (path / "assets/src/js/second.js").write_text("", encoding="utf-8")
        self.assertEqual(
            "plugin-multi-entry", Project.load(path).facts("0.0.0")["PROJECT_SHAPE"]
        )


class PhpunitDirTest(ProjectFixture):
    """Which directory holds the PHPUnit configuration.

    A theme receives `phpunit.integration.xml.dist` and a plugin
    `phpunit.xml.dist`. Matching on names rather than on the pattern reported a
    theme as having no config, which silently skipped every gate conditioned on
    it -- including the one that generates `infection.json5`, so a theme could
    never satisfy its own pre-push.
    """

    def touch(self, relative: str) -> None:
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("<phpunit/>\n", encoding="utf-8")

    def test_finds_a_config_under_config(self) -> None:
        self.touch(".config/phpunit.xml.dist")
        self.assertEqual(".config", detect_phpunit_dir(self.root))

    def test_finds_an_integration_config_under_config(self) -> None:
        self.touch(".config/phpunit.integration.xml.dist")
        self.assertEqual(".config", detect_phpunit_dir(self.root))

    def test_finds_a_root_config(self) -> None:
        self.touch("phpunit.xml.dist")
        self.assertEqual("", detect_phpunit_dir(self.root))

    def test_config_wins_over_a_stray_root_file(self) -> None:
        self.touch(".config/phpunit.xml.dist")
        self.touch("phpunit.xml.dist")
        self.assertEqual(".config", detect_phpunit_dir(self.root))

    def test_none_is_empty(self) -> None:
        self.assertEqual("", detect_phpunit_dir(self.root))

    def test_a_theme_project_reports_its_config(self) -> None:
        path = self.make_theme()
        self.touch("wp-content/themes/basecoat/.config/phpunit.integration.xml.dist")
        self.assertEqual(".config", Project.load(path).phpunit_dir)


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
