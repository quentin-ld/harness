"""Tests for project detection.

Detection is header-driven on purpose: the same theme is checked out under
different directory names in different sites, so a directory name is not an
identity.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness.project import (
    Project,
    ProjectError,
    build_command,
    detect_phpunit_dir,
    start_command,
)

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
            "PROJECT_PHPUNIT_DIR",
            "PROJECT_SOURCE_DIRS",
            "PROJECT_SOURCE_DIRS_JSON",
            "GRAFT_PACKAGE",
            "GRAFT_SPEC",
            "GRAFT_REQUIREMENT",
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


class BuildTargetTest(ProjectFixture):
    """How the `wp-scripts` invocations of a project are derived.

    One invocation covers every shape the fleet had until `holdmywp-theme`
    shipped a block with a `viewScriptModule`. `@wordpress/scripts` builds
    scripts and modules in two webpack passes, and a pass reads entry points
    from the command line only when it is the script pass: with `WP_ENTRY` set,
    the module pass is handed an empty entry set and the module is compiled by
    the other pass as a classic bundle, against `wp-interactivity` -- a handle
    WordPress stopped registering in 6.7. The block then prints a notice naming
    its script module and loads no JavaScript at all.

    Left to scan instead, the tool sees only what `block.json` declares and the
    theme's own bundle is absent from the output, so the entry list cannot
    simply be dropped either. Two targets are what covers both.
    """

    def make_assets(self, *, block: bool = True) -> Path:
        root = self.make_theme()
        source = root / "assets/src"
        source.mkdir(parents=True)
        (source / "index.js").write_text("import './index.scss';\n", encoding="utf-8")
        (source / "index.scss").write_text("body {}\n", encoding="utf-8")
        if not block:
            return root

        block_dir = source / "mega-menu-block"
        block_dir.mkdir()
        (block_dir / "index.js").write_text("export default 1;\n", encoding="utf-8")
        (block_dir / "view.js").write_text("export const view = 1;\n", encoding="utf-8")
        (block_dir / "render.php").write_text("<?php\n", encoding="utf-8")
        self.write_metadata(
            root,
            editorScript="file:./index.js",
            viewScript="file:./view.js",
            render="file:./render.php",
        )
        return root

    def write_metadata(self, root: Path, **fields: str) -> None:
        metadata: dict[str, object] = {"name": "basecoat/mega-menu-block"}
        metadata.update(fields)
        (root / "assets/src/mega-menu-block/block.json").write_text(
            json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
        )

    def make_module_assets(self) -> Path:
        """The same block, with its view script declared as a module."""
        root = self.make_assets()
        self.write_metadata(
            root,
            editorScript="file:./index.js",
            viewScriptModule="file:./view.js",
            render="file:./render.php",
        )
        return root

    def test_a_project_without_a_block_is_one_invocation(self) -> None:
        root = self.make_assets(block=False)
        self.assertEqual(
            ("index=assets/src/index.js",),
            Project.load(root).build_targets[0].entries,
        )
        self.assertEqual(
            "wp-scripts build index=assets/src/index.js --output-path=assets/build",
            build_command(Project.load(root).build_targets),
        )

    def test_a_classic_view_script_stays_in_the_entry_list(self) -> None:
        # `viewScript` is a classic bundle, so the entry list is the right way to
        # build it and the module pass is not wanted at all.
        targets = Project.load(self.make_assets()).build_targets
        self.assertEqual(1, len(targets))
        self.assertIn("mega-menu-block/view=mega-menu-block/view.js", targets[0].entries)
        self.assertNotIn("--experimental-modules", targets[0].flags)

    def test_a_script_module_is_built_by_its_own_scan(self) -> None:
        targets = Project.load(self.make_module_assets()).build_targets
        self.assertEqual(2, len(targets))
        self.assertEqual((), targets[1].entries)
        self.assertEqual(
            (
                "--webpack-copy-php",
                "--webpack-src-dir=assets/src",
                "--experimental-modules",
            ),
            targets[1].flags,
        )

    def test_the_module_is_never_built_as_a_classic_bundle(self) -> None:
        # The defect itself: a `viewScriptModule` listed as an entry is compiled
        # by the script pass, which is what produced the notice.
        targets = Project.load(self.make_module_assets()).build_targets
        listed = [entry for target in targets for entry in target.entries]
        self.assertNotIn("mega-menu-block/view=mega-menu-block/view.js", listed)
        self.assertNotIn("mega-menu-block/view", listed)

    def test_the_project_bundle_survives_the_split(self) -> None:
        targets = Project.load(self.make_module_assets()).build_targets
        self.assertEqual(("index=assets/src/index.js",), targets[0].entries)

    def test_the_invocation_that_may_clean_runs_first(self) -> None:
        # `--experimental-modules` is also what turns `output.clean` off, and
        # the flag belongs to the block's invocation. Declared in the other
        # order, the second one would be cleaned away by the first.
        command = build_command(Project.load(self.make_module_assets()).build_targets)
        first, second = command.split(" && ")
        self.assertTrue(first.startswith("wp-scripts build index=assets/src/index.js"))
        self.assertNotIn("--experimental-modules", first)
        self.assertIn("--experimental-modules", second)

    def test_start_watches_both_and_neither_watcher_cleans(self) -> None:
        # Two watchers share one `--output-path`. A watcher that cleans takes
        # the other one's files with it, and they stay missing until the next
        # edit.
        command = start_command(Project.load(self.make_module_assets()).build_targets)
        self.assertEqual(2, command.count("wp-scripts start"))
        self.assertEqual(2, command.count("--experimental-modules"))
        self.assertTrue(command.endswith(" & wait"))
        self.assertNotIn("&&", command)

    def test_one_target_is_watched_unchanged(self) -> None:
        command = start_command(Project.load(self.make_assets()).build_targets)
        self.assertEqual(1, command.count("wp-scripts start"))
        self.assertNotIn("& wait", command)


if __name__ == "__main__":
    unittest.main()
