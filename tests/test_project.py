"""Tests for project detection.

Detection is header-driven on purpose: the same theme is checked out under
different directory names in different sites, so a directory name is not an
identity.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import project as project_module
from harness import registry as registry_module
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


class PublicFactTest(ProjectFixture):
    """`public` is declared, not inferred.

    Three plugins carry `.wordpress-org/` assets and only two are public, so an
    asset directory is not evidence. `.harness/public` is the same kind of
    declaration as `.harness/shape` and `.harness/archive`.
    """

    def test_absent_means_private(self) -> None:
        self.assertFalse(Project.load(self.make_plugin()).public)

    def test_an_empty_file_means_public(self) -> None:
        path = self.make_plugin()
        (path / ".harness").mkdir()
        (path / ".harness/public").write_text("", encoding="utf-8")
        self.assertTrue(Project.load(path).public)

    def test_false_means_private(self) -> None:
        path = self.make_plugin()
        (path / ".harness").mkdir()
        (path / ".harness/public").write_text("false\n", encoding="utf-8")
        self.assertFalse(Project.load(path).public)

    def test_the_banner_prefers_the_wordpress_org_banner(self) -> None:
        path = self.make_plugin()
        (path / ".wordpress-org").mkdir()
        (path / ".wordpress-org/banner-1544x500.png").write_bytes(b"png")
        self.assertEqual(
            Project.load(path).facts("0.0.0")["PROJECT_BANNER"],
            ".wordpress-org/banner-1544x500.png",
        )

    def test_a_public_plugin_gets_the_downloads_badge(self) -> None:
        path = self.make_plugin()
        (path / ".harness").mkdir()
        (path / ".harness/public").write_text("1\n", encoding="utf-8")
        badge = Project.load(path).facts("0.0.0")["PROJECT_DOWNLOADS_BADGE"]
        self.assertIn("wordpress/plugin/dt/updatronix", badge)


class CompatFactsTest(ProjectFixture):
    """The facts the README's compatibility region renders.

    All from the header, so an announced version cannot diverge from the code,
    and omitted rather than guessed when the header is silent — a fabricated
    `Tested up to` is what WordPress.org's readme parser rejects.
    """

    def test_the_version_comes_from_the_header(self) -> None:
        self.assertEqual(
            Project.load(self.make_plugin()).facts("0.0.0")["PROJECT_VERSION"],
            "1.0.3",
        )

    def test_the_tested_version_comes_from_the_header(self) -> None:
        path = self.make_plugin()
        style = path / "updatronix.php"
        style.write_text(
            PLUGIN_MAIN.replace(
                "Requires PHP:", "Tested up to:      6.7\n * Requires PHP:"
            ),
            encoding="utf-8",
        )
        self.assertEqual(
            Project.load(path).facts("0.0.0")["PROJECT_WP_TESTED"], "6.7"
        )

    def test_the_licence_falls_back_to_the_fleet_licence(self) -> None:
        self.assertEqual(
            Project.load(self.make_plugin()).facts("0.0.0")["PROJECT_LICENSE"],
            "GPL-2.0-or-later",
        )

    def test_the_licence_comes_from_the_header_when_it_is_there(self) -> None:
        path = self.make_plugin()
        style = path / "updatronix.php"
        style.write_text(
            PLUGIN_MAIN.replace("Text Domain:", "License: MIT\n * Text Domain:"),
            encoding="utf-8",
        )
        self.assertEqual(
            Project.load(path).facts("0.0.0")["PROJECT_LICENSE"], "MIT"
        )

    def test_the_rows_name_the_floors_and_the_version(self) -> None:
        rows = Project.load(self.make_plugin()).facts("0.0.0")["PROJECT_COMPAT_ROWS"]
        self.assertIn("- WordPress **6.2+**", rows)
        self.assertIn("- PHP **8.1+**", rows)
        self.assertIn("- Version **1.0.3**", rows)

    def test_a_silent_header_adds_no_guessed_row(self) -> None:
        # The fixture declares no `Tested up to`, so the row must not appear.
        rows = Project.load(self.make_plugin()).facts("0.0.0")["PROJECT_COMPAT_ROWS"]
        self.assertNotIn("tested up to", rows)

    def test_a_theme_gets_the_facts_its_header_declares(self) -> None:
        # The theme fixture declares a version and a PHP floor, and no
        # WordPress floor — so there is no WordPress line to render.
        facts = Project.load(self.make_theme()).facts("0.0.0")
        self.assertEqual(facts["PROJECT_VERSION"], "2")
        self.assertIn("- PHP **8.2+**", facts["PROJECT_COMPAT_ROWS"])
        self.assertNotIn("WordPress", facts["PROJECT_COMPAT_ROWS"])

    def test_a_header_that_declares_no_floor_renders_no_line_for_it(self) -> None:
        # `peashup-theme` and `holidayinarles-theme` declare `Version` in
        # `style.css` and no floors at all. A requirements block that filled in
        # a default would announce a WordPress version the project never
        # claimed — the defect `docs/TEXT-TASKS.md` P10 found five themes
        # carrying in `readme.txt`.
        path = self.make_theme()
        (path / "style.css").write_text(
            "/*\nTheme Name: Bare\nVersion: 1.0\n*/\n", encoding="utf-8"
        )
        rows = Project.load(path).facts("0.0.0")["PROJECT_COMPAT_ROWS"]
        self.assertEqual(rows, "- Version **1.0**")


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


class ShipsVendorTest(ProjectFixture):
    """Does the project's archive have to carry a `vendor/` directory?

    Derived from `composer.json`'s `require`, because the alternative is a
    thirteen-project exclusion list that was correct by coincidence. Every
    `require` in the fleet was `{"php": ">=8.1"}` until one project needed a
    dependency, and `.distignore` -- append-only -- cannot be walked back for the
    one project that changes.

    The distinction is platform versus package. `php`, `ext-*` and the two
    `composer-*-api` entries are declarations about the interpreter and about the
    tool reading the manifest; they are satisfied without a `vendor/` directory,
    and they are why "is `require` non-empty" is the wrong question.
    """

    def with_manifest(self, manifest: dict, name: str = "basecoat") -> Path:
        path = self.make_theme(name)
        (path / "composer.json").write_text(json.dumps(manifest), encoding="utf-8")
        return path

    def test_php_alone_is_not_a_dependency(self) -> None:
        path = self.with_manifest({"require": {"php": ">=8.1"}})
        project = Project.load(path)
        self.assertFalse(project.ships_vendor)
        self.assertEqual("0", project.facts("0.1.0")["PROJECT_SHIPS_VENDOR"])

    def test_extensions_and_the_composer_api_are_not_dependencies(self) -> None:
        path = self.with_manifest(
            {
                "require": {
                    "php": ">=8.1",
                    "ext-json": "*",
                    "lib-curl": "*",
                    "composer-runtime-api": "^2",
                    "composer-plugin-api": "^2",
                }
            }
        )
        self.assertFalse(Project.load(path).ships_vendor)

    def test_a_runtime_package_is_a_dependency(self) -> None:
        path = self.with_manifest(
            {
                "require": {
                    "php": ">=8.1",
                    "yahnis-elsts/plugin-update-checker": "^5.7",
                }
            }
        )
        project = Project.load(path)
        self.assertTrue(project.ships_vendor)
        self.assertEqual("1", project.facts("0.1.0")["PROJECT_SHIPS_VENDOR"])

    def test_a_development_package_is_not(self) -> None:
        # PHPStan, PHPCS and PHPUnit all live in `require-dev`, and none of them
        # belongs in a release archive. Reading `require-dev` here is how a
        # project would end up publishing 176 MB of static analysis.
        path = self.with_manifest(
            {"require": {"php": ">=8.1"}, "require-dev": {"phpstan/phpstan": "^2.1"}}
        )
        self.assertFalse(Project.load(path).ships_vendor)

    def test_a_project_with_no_manifest(self) -> None:
        self.assertFalse(Project.load(self.make_theme()).ships_vendor)

    def test_a_malformed_manifest_is_read_as_absent(self) -> None:
        path = self.make_theme()
        (path / "composer.json").write_text("{ not json", encoding="utf-8")
        self.assertFalse(Project.load(path).ships_vendor)


class ArchiveNameTest(ProjectFixture):
    """What the release archive, and the directory inside it, is called.

    `wp dist-archive` makes those one string: it roots the archive at
    `basename(realpath($path))` and takes the file name as its second argument,
    with no flag for either. So a project whose archive must be rooted somewhere
    else has to say so, and `.harness/archive` is that -- the same shape as
    `.harness/shape`, and in the directory the harness owns and never ships.

    It is not a defect being papered over. The live site's theme directory is
    `holdmywp`, the updater's asset filter names `holdmywp.zip`, and this
    repository is checked out under two different directory names depending on
    which site it is in. The archive has to match the deployed name, not the
    checkout name.
    """

    def with_archive_name(self, declared: str) -> Path:
        path = self.make_theme()
        (path / ".harness").mkdir(parents=True, exist_ok=True)
        (path / ".harness/archive").write_text(declared, encoding="utf-8")
        return path

    def test_a_project_that_declares_nothing_is_named_after_its_directory(self) -> None:
        path = self.make_theme("holdmywp-theme")
        project = Project.load(path)
        self.assertEqual("", project.archive_name)
        self.assertEqual("holdmywp-theme", project.facts("0.1.0")["PROJECT_ARCHIVE_NAME"])

    def test_a_declared_name_wins(self) -> None:
        path = self.with_archive_name("holdmywp\n")
        project = Project.load(path)
        self.assertEqual("holdmywp", project.archive_name)
        self.assertEqual("holdmywp", project.facts("0.1.0")["PROJECT_ARCHIVE_NAME"])

    def test_a_declaration_with_a_separator_is_ignored(self) -> None:
        # The value becomes a directory name and an argument to `zip`, so a path
        # in it is refused outright rather than resolved.
        path = self.make_theme()
        (path / ".harness").mkdir(parents=True, exist_ok=True)
        override = path / ".harness/archive"
        for declared in ("../elsewhere", "a/b", "..", "."):
            with self.subTest(declared=declared):
                override.write_text(declared, encoding="utf-8")
                self.assertEqual("", Project.load(path).archive_name)

    def test_an_empty_declaration_is_ignored(self) -> None:
        path = self.make_theme()
        (path / ".harness").mkdir(parents=True, exist_ok=True)
        (path / ".harness/archive").write_text("   \n", encoding="utf-8")
        self.assertEqual("", Project.load(path).archive_name)


class PcpExcludeDirsTest(ProjectFixture):
    """`.harness/pcp-exclude` declares extra dirs `wp plugin check` must not scan.

    The value renders into the runtime's `--exclude-directories` comma list,
    so it has to be plain directory names — a hand edit of the generated
    `bin/harness` was how updatronix first got `docs` excluded, and an `owned`
    file is overwritten by the next sync.
    """

    def with_declaration(self, declared: str) -> Path:
        path = self.make_plugin()
        (path / ".harness").mkdir(parents=True, exist_ok=True)
        (path / ".harness/pcp-exclude").write_text(declared, encoding="utf-8")
        return path

    def test_absent_declaration_renders_an_empty_suffix(self) -> None:
        project = Project.load(self.make_plugin())
        self.assertEqual((), project.pcp_exclude_dirs)
        self.assertEqual("", project.facts("0.1.0")["PROJECT_PCP_EXCLUDE_DIRS"])

    def test_declared_dirs_render_with_their_leading_comma(self) -> None:
        project = Project.load(self.with_declaration("docs\n"))
        self.assertEqual(("docs",), project.pcp_exclude_dirs)
        self.assertEqual(",docs", project.facts("0.1.0")["PROJECT_PCP_EXCLUDE_DIRS"])

    def test_comma_and_newline_separated(self) -> None:
        project = Project.load(self.with_declaration("docs, screenshots\nassets\n"))
        self.assertEqual(("docs", "screenshots", "assets"), project.pcp_exclude_dirs)

    def test_entries_with_separators_are_dropped(self) -> None:
        project = Project.load(self.with_declaration("../evil\na/b\n..\ndocs\n"))
        self.assertEqual(("docs",), project.pcp_exclude_dirs)


class GitMemoisationTest(unittest.TestCase):
    """`_git` spawns once per `(root, args)`, not once per caller.

    `Project.load` reads `origin` and `HEAD` with two `git` calls, and a single
    generator command runs discovery more than once, so the same two processes
    were spawned for the same directory over and over. "Two calls agree" would
    prove nothing here — that is already true without a cache — so these count
    the spawns, and pin the case a cache can get wrong: a failure that must stay
    a failure, cached as `None` (and so as `""`) rather than retried.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_a_failure_is_cached_rather_than_retried(self) -> None:
        # Not a git repository, so both calls fail. Without the cache the second
        # one spawns `git` again and fails again — for every later caller too.
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as run:
            first = project_module._git(self.root, "rev-parse", "--short", "HEAD")
            second = project_module._git(self.root, "rev-parse", "--short", "HEAD")
        self.assertIsNone(first)
        self.assertIsNone(second)
        self.assertEqual(run.call_count, 1)

    def test_an_answer_is_cached_too(self) -> None:
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        subprocess.run(
            [
                "git",
                "-C",
                str(self.root),
                "remote",
                "add",
                "origin",
                "git@example.invalid:fixture.git",
            ],
            check=True,
        )
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as run:
            first = project_module._git(self.root, "remote", "get-url", "origin")
            second = project_module._git(self.root, "remote", "get-url", "origin")
        self.assertEqual(first, "git@example.invalid:fixture.git")
        self.assertEqual(first, second)
        self.assertEqual(run.call_count, 1)

    def test_the_registry_copy_is_memoised_as_well(self) -> None:
        # `registry` carries its own copy of `_git` and answers the same question
        # about the same directories during the replica scan.
        with mock.patch.object(subprocess, "run", wraps=subprocess.run) as run:
            first = registry_module._git(self.root, "remote", "get-url", "origin")
            second = registry_module._git(self.root, "remote", "get-url", "origin")
        self.assertIsNone(first)
        self.assertIsNone(second)
        self.assertEqual(run.call_count, 1)


class TestLayerProseTest(unittest.TestCase):
    """The one generated paragraph every project shares, read back from the source.

    `_test_layer` returns the tests-and-anti-tautology section that `README.md`,
    `AGENTS.md` and `workflow.md` all carry — thirty-nine files from two returns —
    and until this test existed nothing read it. The theme branch cited
    `(ADR 0009)`: a decision that lives in the generator's `docs/adr/` and in no
    project, so a name with no log behind it for the only reader who ever sees it,
    which `DESIGN.md` §0 forbids.

    The assertion is on the *text*, not on a marker, because the marker is the
    guard's job (`tests/test_no_generator_leak.py`) and this test's job is saying
    what the sentence has to say. Drop a command name and the guard stays green.
    """

    def test_a_plugin_names_the_commands_it_has(self) -> None:
        text = project_module._test_layer("plugin")
        for command in (
            "bin/harness test",
            "bin/harness integration",
            "bin/harness coverage",
            "bin/harness test:js",
            "bin/harness e2e",
            "bin/check-test-antipatterns.php",
        ):
            with self.subTest(command=command):
                self.assertIn(command, text)

    def test_a_theme_names_the_commands_that_do_nothing(self) -> None:
        text = project_module._test_layer("theme")
        for command in (
            "test",
            "integration",
            "coverage",
            "mutation",
            "counterfactual",
            "test:js",
            "e2e",
        ):
            with self.subTest(command=command):
                self.assertIn(command, text)
        self.assertIn("exit 0", text)

    def test_neither_branch_cites_a_decision_number(self) -> None:
        # The rule the branch broke, stated where it broke: a number with nothing
        # behind it is not traceability, it is a broken pointer that looks like
        # one. Say the reason; the generator's ADR log is the generator's.
        for kind in ("plugin", "theme"):
            with self.subTest(kind=kind):
                self.assertNotIn("ADR", project_module._test_layer(kind))


if __name__ == "__main__":
    unittest.main()


class StyleDirsTest(ProjectFixture):
    """The stylesheet roots: what the lint globs and the build minifies.

    The block theme's committed stylelint fixture is a stylesheet root like
    any other (ADR 0041): `npm run lint:css` globs `PROJECT_STYLE_GLOBS`, so a
    fixture the detection does not name stops being linted the day the merge
    rewrites `lint:css` -- and the fixture is the one file whose whole job is
    to be linted on every run. The scaffold ships it in its own `lint:css`;
    the detection must agree with the scaffold or adoption is a regression.
    """

    def block_theme(self, directory: str = "validation-block") -> Path:
        path = self.make_theme(directory)
        (path / "theme.json").write_text("{}\n", encoding="utf-8")
        (path / "assets/css").mkdir(parents=True)
        (path / "assets/css/global.css").write_text(":root{}\n", encoding="utf-8")
        (path / "assets/blocks").mkdir()
        (path / "assets/blocks/core-button.css").write_text(":root{}\n", encoding="utf-8")
        return path

    def test_the_stylelint_fixture_is_a_stylesheet_root(self) -> None:
        path = self.block_theme()
        (path / ".config/stylelint").mkdir(parents=True)
        (path / ".config/stylelint/nesting.css").write_text("a{&:hover{}}\n", encoding="utf-8")
        project = Project.load(path)
        self.assertEqual(
            project.style_dirs, ("assets/css", "assets/blocks", ".config/stylelint")
        )
        self.assertIn(".config/stylelint/**/*.{scss,css}", project.facts("0")["PROJECT_STYLE_GLOBS"])

    def test_a_theme_without_the_fixture_names_nothing_new(self) -> None:
        self.assertEqual(
            Project.load(self.block_theme()).style_dirs, ("assets/css", "assets/blocks")
        )

    def test_a_plugin_without_css_roots_has_none(self) -> None:
        # The docstring's promise: for every project without the block theme's
        # directories the answer equals `detect_asset_dirs`, byte-for-byte.
        path = self.make_plugin()
        project = Project.load(path)
        self.assertEqual(project.style_dirs, project.asset_dirs)


class CssBuildTest(ProjectFixture):
    """The zero-JS build, pinned to the invocation postcss-cli accepts.

    This command had never been run when it was written: the fleet's three
    plugins all build JavaScript, so the css case shipped unexercised until
    the first scaffolded theme asked for it -- and postcss-cli refused
    (`--ext` and `--base` both imply `--dir`). The command is derived, so
    this test pins it to the exact string the container proved, and the
    scaffold template's own package.json ships the same one, which is what
    keeps adoption from changing a value it did not come to change.
    """

    def test_the_build_minifies_in_place(self) -> None:
        self.assertEqual(
            build_command((), css=True),
            'postcss "assets/css/*.css" "assets/blocks/*.css"'
            ' "!assets/**/*.min.css"'
            " --base . --dir . --no-map --use cssnano --ext .min.css",
        )

    def test_the_start_watches_the_same_inputs(self) -> None:
        self.assertEqual(
            start_command((), css=True),
            'postcss "assets/css/*.css" "assets/blocks/*.css"'
            ' "!assets/**/*.min.css"'
            " --base . --dir . --no-map --use cssnano --ext .min.css --watch",
        )

    def test_the_scaffold_ships_the_same_invocations(self) -> None:
        template = (
            Path(__file__).resolve().parent.parent
            / "sources/scaffold/package.json"
        ).read_text(encoding="utf-8")
        for command in (
            build_command((), css=True),
            start_command((), css=True),
        ):
            self.assertIn(json.dumps(command)[1:-1], template)
