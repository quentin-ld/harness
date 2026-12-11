"""Tests for the declaration-versus-reality checks.

Each check exists because a real defect shipped past every other gate. So each
test here builds the defect and asserts the check finds it — and, just as
importantly, builds the *legitimate* version of the same shape and asserts it
does not. Two of these checks had false positives on their first run against the
fleet: `<exclude>` directories read as test suites, and `"type":
"wordpress-plugin"` read as an ES module declaration. A check that cries wolf is
worse than no check, so the negative cases carry as much weight as the positive.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from harness import inspect as I
from harness.project import Project
from harness.sync import sha256

PLUGIN_MAIN = """<?php
/**
 * Plugin Name:       Updatronix
 * Version:           1.0.3
 * Text Domain:       updatronix
 */
"""

THEME_STYLE = """/*
Theme Name:   Basecoat
Version:      1.0.1
Text Domain:  basecoat
Template:     generatepress
*/
"""


class InspectFixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def plugin(self, slug: str = "updatronix") -> Project:
        path = self.root / "wp-content/plugins" / slug
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{slug}.php").write_text(
            PLUGIN_MAIN.replace("updatronix", slug), encoding="utf-8"
        )
        return Project.load(path)

    def theme(self, slug: str = "basecoat") -> Project:
        path = self.root / "wp-content/themes" / slug
        path.mkdir(parents=True, exist_ok=True)
        (path / "style.css").write_text(
            THEME_STYLE.replace("basecoat", slug), encoding="utf-8"
        )
        return Project.load(path)

    def write(self, project: Project, relative: str, text: str) -> Path:
        path = project.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def checks(self, project: Project, name: str) -> list[I.Finding]:
        return [f for f in I.inspect(project) if f.check == name]


class PhpunitSuiteTest(InspectFixture):
    """A suite that names a directory with no test in it runs nothing and passes."""

    def test_a_suite_pointing_nowhere_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            ".config/phpunit.xml.dist",
            "<?xml version='1.0'?><phpunit><testsuites><testsuite name='unit'>"
            "<directory>../tests/Unit</directory></testsuite></testsuites></phpunit>",
        )
        found = self.checks(project, "phpunit-suite")
        self.assertEqual(len(found), 1)
        self.assertIn("does not exist", found[0].detail)

    def test_a_suite_naming_an_empty_directory_is_reported(self) -> None:
        project = self.theme()
        (project.root / "tests/Unit").mkdir(parents=True)
        self.write(
            project,
            ".config/phpunit.xml.dist",
            "<?xml version='1.0'?><phpunit><testsuites><testsuite name='unit'>"
            "<directory>../tests/Unit</directory></testsuite></testsuites></phpunit>",
        )
        found = self.checks(project, "phpunit-suite")
        self.assertEqual(len(found), 1)
        self.assertIn("no *Test.php", found[0].detail)

    def test_a_suite_with_a_test_is_not_reported(self) -> None:
        project = self.theme()
        self.write(project, "tests/Unit/ThingTest.php", "<?php\n")
        self.write(
            project,
            ".config/phpunit.xml.dist",
            "<?xml version='1.0'?><phpunit><testsuites><testsuite name='unit'>"
            "<directory>../tests/Unit</directory></testsuite></testsuites></phpunit>",
        )
        self.assertEqual(self.checks(project, "phpunit-suite"), [])

    def test_exclude_directories_are_not_mistaken_for_suites(self) -> None:
        # The false positive that made this check useless on its first run:
        # every <directory> under <coverage><exclude> was read as a suite.
        project = self.theme()
        self.write(project, "tests/Unit/ThingTest.php", "<?php\n")
        self.write(project, "build/.keep", "")
        self.write(
            project,
            ".config/phpunit.xml.dist",
            "<?xml version='1.0'?><phpunit>"
            "<testsuites><testsuite name='unit'>"
            "<directory>../tests/Unit</directory></testsuite></testsuites>"
            "<coverage><exclude>"
            "<directory>../node_modules</directory>"
            "<directory>../build</directory>"
            "<directory>../assets</directory>"
            "<directory>../.cache</directory>"
            "</exclude></coverage></phpunit>",
        )
        self.assertEqual(self.checks(project, "phpunit-suite"), [])


class ComposerNameTest(InspectFixture):
    """A composer.json named after a different project still validates."""

    def test_a_name_from_another_project_is_reported(self) -> None:
        project = self.theme("peashup-theme")
        self.write(
            project,
            "composer.json",
            json.dumps({"name": "holdmywp-theme/holdmywp-theme"}),
        )
        found = self.checks(project, "composer-name")
        self.assertEqual(len(found), 1)
        self.assertIn("holdmywp-theme", found[0].detail)

    def test_a_name_containing_the_slug_is_accepted(self) -> None:
        # `basecoat-gp-theme/basecoat-gp-theme` in a directory called
        # `basecoat-gp` is a naming choice, not a defect.
        project = self.theme("basecoat-gp")
        self.write(
            project,
            "composer.json",
            json.dumps({"name": "basecoat-gp-theme/basecoat-gp-theme"}),
        )
        self.assertEqual(self.checks(project, "composer-name"), [])

    def test_an_exact_name_is_accepted(self) -> None:
        project = self.plugin()
        self.write(
            project, "composer.json", json.dumps({"name": "updatronix/updatronix"})
        )
        self.assertEqual(self.checks(project, "composer-name"), [])


class PackageJsonTest(InspectFixture):
    """Fields the WordPress toolchain acts on, and the types it requires."""

    def test_a_numeric_version_is_reported(self) -> None:
        # basecoat shipped `"version": 2`, which crashed `read-pkg`.
        project = self.theme()
        self.write(project, "package.json", json.dumps({"version": 2}))
        found = self.checks(project, "package-json")
        self.assertEqual(len(found), 1)
        self.assertIn("must be a string", found[0].detail)

    def test_type_module_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project, "package.json", json.dumps({"version": "1.0.0", "type": "module"})
        )
        found = self.checks(project, "package-json")
        self.assertEqual(len(found), 1)
        self.assertIn("CommonJS", found[0].detail)

    def test_wordpress_plugin_type_is_not_reported(self) -> None:
        # The check's own false positive: three projects declare
        # `"type": "wordpress-plugin"` as a convention.
        project = self.plugin()
        self.write(
            project,
            "package.json",
            json.dumps({"version": "1.0.0", "type": "wordpress-plugin"}),
        )
        self.assertEqual(self.checks(project, "package-json"), [])


class TextDomainTest(InspectFixture):
    """The domain declared in style.css and the one passed to the loader."""

    def test_a_child_loading_the_parent_domain_is_reported(self) -> None:
        # basecoat-gp called `load_theme_textdomain( 'basecoat', … )`.
        project = self.theme("basecoat-gp")
        self.write(
            project,
            "inc/theme-supports.php",
            "<?php\nload_theme_textdomain( 'basecoat', get_stylesheet_directory() . '/languages' );\n",
        )
        found = self.checks(project, "text-domain")
        self.assertEqual(len(found), 1)
        self.assertIn("'basecoat'", found[0].detail)

    def test_the_declared_domain_is_accepted(self) -> None:
        project = self.theme("basecoat-gp")
        self.write(
            project,
            "inc/theme-supports.php",
            "<?php\nload_theme_textdomain( 'basecoat-gp', get_stylesheet_directory() . '/languages' );\n",
        )
        self.assertEqual(self.checks(project, "text-domain"), [])

    def test_plugins_are_not_subject_to_this_check(self) -> None:
        # A plugin's text domain and its slug are related by WordPress
        # convention but not enforced by it, and the check is theme-specific.
        project = self.plugin()
        self.write(
            project,
            "inc/loader.php",
            "<?php\nload_plugin_textdomain( 'something-else', false, '' );\n",
        )
        self.assertEqual(self.checks(project, "text-domain"), [])

    def test_a_loader_in_vendor_is_never_walked(self) -> None:
        # The whole point of the prune: `basecoat` carries thousands of `.php`
        # files under `vendor/` and nine of them are its own. A dependency's
        # loader is the dependency's business, and the walk must not descend
        # far enough to read one — filtering after the walk is what this
        # replaced.
        project = self.theme("basecoat")
        self.write(
            project,
            "vendor/some/dependency.php",
            "<?php\nload_theme_textdomain( 'a-dependency', '' );\n",
        )
        self.assertEqual(self.checks(project, "text-domain"), [])

    def test_a_symlinked_directory_is_not_descended(self) -> None:
        # The residual difference the register names: the old walk filtered by
        # path *component* and `rglob` does not follow a symlinked directory,
        # so the pruned walk must not either — or the check would start
        # reporting on a tree outside the project it was asked about.
        project = self.theme("basecoat")
        outside = Path(self._tmp.name) / "outside"
        outside.mkdir()
        (outside / "other.php").write_text(
            "<?php\nload_theme_textdomain( 'elsewhere', '' );\n", encoding="utf-8"
        )
        (project.root / "linked").symlink_to(outside, target_is_directory=True)
        self.assertEqual(self.checks(project, "text-domain"), [])

    @unittest.skipIf(os.geteuid() == 0, "root reads a 000 directory anyway")
    def test_an_unreadable_directory_does_not_abort_the_walk(self) -> None:
        # The other residual: a directory the walk cannot read. Both the old
        # walk and `os.walk` skip it — the old swallows the `PermissionError`,
        # `os.walk` leaves `onerror` at its default — but a check that died on
        # the way would take the finding on the other side of the tree with it.
        project = self.theme("basecoat")
        self.write(
            project,
            "inc/theme-supports.php",
            "<?php\nload_theme_textdomain( 'wrong-domain', '' );\n",
        )
        locked = project.root / "locked"
        locked.mkdir()
        (locked / "secret.php").write_text(
            "<?php\nload_theme_textdomain( 'hidden', '' );\n", encoding="utf-8"
        )
        os.chmod(locked, 0o000)
        try:
            found = self.checks(project, "text-domain")
        finally:
            os.chmod(locked, 0o755)
        self.assertEqual(len(found), 1)
        self.assertIn("inc/theme-supports.php", found[0].where)


class TestsWithoutConfigTest(InspectFixture):
    """The other direction: tests on disk, no config declaring a suite."""

    def test_tests_without_a_config_are_reported(self) -> None:
        project = self.plugin()
        (project.root / "tests/Integration").mkdir(parents=True)
        found = self.checks(project, "phpunit-config")
        self.assertEqual(len(found), 1)

    def test_tests_with_a_config_are_accepted(self) -> None:
        project = self.plugin()
        self.write(project, "tests/Unit/ThingTest.php", "<?php\n")
        self.write(
            project,
            ".config/phpunit.xml.dist",
            "<?xml version='1.0'?><phpunit><testsuites><testsuite name='unit'>"
            "<directory>../tests/Unit</directory></testsuite></testsuites></phpunit>",
        )
        self.assertEqual(self.checks(project, "phpunit-config"), [])

    def test_no_tests_directory_is_not_reported_here(self) -> None:
        # doctor reports a missing tests/ separately; this check is about the
        # pair being inconsistent, not about tests being absent.
        project = self.plugin()
        self.assertEqual(self.checks(project, "phpunit-config"), [])

    def test_a_theme_with_tests_and_no_config_is_not_reported(self) -> None:
        # ADR 0009. A theme carries no test layer, so its own `tests/` files
        # with no generated config are the decision rather than a gap. The
        # check fired on every theme the moment the generated config went, and
        # a false positive here is what would make `doctor` unusable for ten
        # projects.
        project = self.theme()
        self.write(project, "tests/Integration/SomeTest.php", "<?php\n")
        self.assertEqual(self.checks(project, "phpunit-config"), [])


class StaleLockTest(InspectFixture):
    """The lock's own statement that it records the manifest beside it.

    The check compared mtimes until 2026-09-27, when the fleet measured the two
    ways a clock is wrong at once: nine themes were reported for a clock (a
    `sync` had written the manifest later than the lock without changing
    anything the lock records) and `anrh-theme`, whose files share an mtime to
    the second, was stale and unreported. The vectors below are Composer
    2.10.1's own `Locker::getContentHash` output for the manifest beside them,
    not this module's arithmetic: a test that derives the expected hash the way
    the code does agrees with a wrong implementation.
    """

    VECTORS = (
        # A manifest with one requirement.
        ({"name": "updatronix/updatronix", "require": {"php": ">=8.1"}},
         "719f5c893229edd26db38c37fc3a84bc"),
        # An empty object is a PHP empty array: it encodes as `[]`, not `{}`.
        ({"name": "basecoat-theme/basecoat-theme", "require": {"php": ">=8.1"},
          "require-dev": {}, "extra": {}},
         "78051fad336efb278f718667cc1abdf5"),
        # `config.platform` is part of the hash, and PHP's compact encoding
        # escapes the slashes in a repository URL.
        ({"name": "updatronix/updatronix",
          "config": {"platform": {"php": ">=8.1"}},
          "repositories": [{"type": "composer", "url": "https://example.com/x"}]},
         "be33f3377f8c44bd29d708675cc0bc21"),
    )

    def lock(self, project: Project, manifest: dict, recorded: str) -> None:
        self.write(project, "composer.json", json.dumps(manifest))
        self.write(project, "composer.lock", json.dumps({"content-hash": recorded}))

    def test_the_hash_is_composers_own(self) -> None:
        for manifest, want in self.VECTORS:
            with self.subTest(manifest=manifest):
                self.assertEqual(I._composer_content_hash(manifest), want)

    def test_a_lock_that_does_not_record_the_manifest_is_reported(self) -> None:
        project = self.plugin()
        manifest = {"name": "updatronix/updatronix", "require": {"php": ">=8.1"}}
        self.lock(project, manifest, "0" * 32)
        found = self.checks(project, "stale-lock")
        self.assertEqual(len(found), 1)
        self.assertIn("content-hash", found[0].detail)
        self.assertIn("composer update --lock", found[0].detail)

    def test_a_lock_that_records_the_manifest_is_not_reported(self) -> None:
        project = self.plugin()
        manifest, expected = self.VECTORS[0]
        self.lock(project, manifest, expected)
        self.assertEqual(self.checks(project, "stale-lock"), [])

    def test_a_newer_manifest_that_changed_nothing_the_lock_records_is_silent(self) -> None:
        # The measured false positive: a `sync` rewrites the manifest, the lock
        # is older from that second on, and nothing the lock records changed.
        import os
        import time

        project = self.plugin()
        manifest, expected = self.VECTORS[0]
        self.lock(project, manifest, expected)
        older = time.time() - 3600
        os.utime(project.root / "composer.lock", (older, older))
        self.assertEqual(self.checks(project, "stale-lock"), [])

    def test_a_stale_lock_with_a_newer_mtime_is_reported(self) -> None:
        # The measured false negative: `anrh-theme`'s two files share an mtime
        # to the second, and its lock does not record its manifest.
        import os
        import time

        project = self.plugin()
        manifest, _ = self.VECTORS[0]
        self.lock(project, manifest, "0" * 32)
        newer = time.time() + 3600
        os.utime(project.root / "composer.lock", (newer, newer))
        self.assertEqual(len(self.checks(project, "stale-lock")), 1)

    def test_a_lock_without_a_content_hash_is_left_alone(self) -> None:
        # The format that predates `content-hash` has nothing to compare, and a
        # check that fires on a shape it cannot read is one that cries wolf.
        project = self.plugin()
        self.write(project, "composer.json", json.dumps({"name": "updatronix/updatronix"}))
        self.write(project, "composer.lock", json.dumps({"packages": []}))
        self.assertEqual(self.checks(project, "stale-lock"), [])

    def test_a_manifest_with_no_lock_is_not_this_checks_business(self) -> None:
        project = self.plugin()
        self.write(project, "composer.json", json.dumps({"name": "updatronix/updatronix"}))
        self.assertEqual(self.checks(project, "stale-lock"), [])

    def test_an_npm_lock_whose_root_maps_agree_is_not_reported(self) -> None:
        project = self.plugin()
        maps = {"devDependencies": {"@wordpress/scripts": "^30"}}
        self.write(project, "package.json", json.dumps({"version": "1.0.0", **maps}))
        self.write(
            project,
            "package-lock.json",
            json.dumps({"lockfileVersion": 3, "packages": {"": maps}}),
        )
        self.assertEqual(self.checks(project, "stale-lock"), [])

    def test_an_npm_lock_that_lost_a_dependency_is_reported(self) -> None:
        project = self.plugin()
        self.write(
            project,
            "package.json",
            json.dumps({"version": "1.0.0", "devDependencies": {"@wordpress/scripts": "^30"}}),
        )
        self.write(
            project,
            "package-lock.json",
            json.dumps({"lockfileVersion": 3, "packages": {"": {"devDependencies": {}}}}),
        )
        found = self.checks(project, "stale-lock")
        self.assertEqual(len(found), 1)
        self.assertIn("package-lock.json", found[0].detail)
        self.assertIn("npm install --package-lock-only", found[0].detail)

    def test_an_npm_lock_in_the_old_format_is_left_alone(self) -> None:
        project = self.plugin()
        self.write(project, "package.json", json.dumps({"version": "1.0.0"}))
        self.write(project, "package-lock.json", json.dumps({"name": "x", "version": "1.0.0"}))
        self.assertEqual(self.checks(project, "stale-lock"), [])


class PhpstanLevelTest(InspectFixture):
    """The floor is a number in docs/TOOLCHAIN.md and in one constant here."""

    def test_a_level_below_the_floor_is_reported(self) -> None:
        project = self.plugin()
        self.write(project, ".config/phpstan.neon", "parameters:\n\tlevel: 7\n")
        found = self.checks(project, "phpstan-level")
        self.assertEqual(len(found), 1)
        self.assertIn("floor is 8", found[0].detail)

    def test_the_floor_itself_is_accepted(self) -> None:
        project = self.plugin()
        self.write(project, ".config/phpstan.neon", "parameters:\n\tlevel: 8\n")
        self.assertEqual(self.checks(project, "phpstan-level"), [])

    def test_above_the_floor_is_accepted(self) -> None:
        project = self.plugin()
        self.write(project, ".config/phpstan.neon", "parameters:\n\tlevel: 10\n")
        self.assertEqual(self.checks(project, "phpstan-level"), [])

    def test_no_level_and_no_rules_is_reported(self) -> None:
        project = self.plugin()
        self.write(project, ".config/phpstan.neon", "parameters:\n\tmemoryLimit: 2G\n")
        self.assertEqual(len(self.checks(project, "phpstan-level")), 1)

    def test_a_config_setting_rules_instead_of_a_level_is_left_alone(self) -> None:
        project = self.plugin()
        self.write(
            project,
            ".config/phpstan.neon",
            "includes:\n\t- vendor/phpstan/phpstan-strict-rules/rules.neon\n",
        )
        self.assertEqual(self.checks(project, "phpstan-level"), [])

    def test_no_config_is_not_this_checks_business(self) -> None:
        self.assertEqual(self.checks(self.plugin(), "phpstan-level"), [])


class ToolchainFloorTest(InspectFixture):
    """The floor is files, and files drift (ADR 0017, ADR 0018, ADR 0019).

    Each of these four checks exists because the harness installed something and
    nothing compared the project to it: the strict rule packages were installed
    and included nowhere, the strict standards were installed and referenced
    nowhere, and a script naming a file the project does not have went unreported
    because a *reference* to a deleted file is not a file.
    """

    def test_a_phpstan_config_missing_the_rule_packages_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            ".config/phpstan.neon",
            "includes:\n"
            "    - ../vendor/szepeviktor/phpstan-wordpress/extension.neon\n"
            "\nparameters:\n    level: 8\n",
        )
        found = self.checks(project, "phpstan-floor")
        self.assertEqual(len(found), 2)
        self.assertTrue(all("rules.neon" in f.detail for f in found))

    def test_a_phpstan_config_carrying_the_floor_is_not_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            ".config/phpstan.neon",
            "includes:\n"
            + "".join(f"    - {include}\n" for include in I.PHPSTAN_FLOOR_INCLUDES)
            + "\nparameters:\n    level: 8\n",
        )
        self.assertEqual(self.checks(project, "phpstan-floor"), [])

    def test_no_phpstan_config_is_not_this_checks_business(self) -> None:
        self.assertEqual(self.checks(self.theme(), "phpstan-floor"), [])

    def test_a_phpcs_ruleset_missing_the_standards_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            ".config/phpcs.xml",
            '<?xml version="1.0"?>\n<ruleset name="x">\n\t<rule ref="WordPress"/>\n</ruleset>\n',
        )
        found = self.checks(project, "phpcs-floor")
        self.assertEqual(
            sorted(f.detail.split("'")[1] for f in found),
            ["PHPCompatibilityWP", "VariableAnalysis"],
        )

    def test_a_phpcs_ruleset_carrying_the_floor_is_not_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            ".config/phpcs.xml",
            '<?xml version="1.0"?>\n<ruleset name="x">\n'
            + "".join(f'\t<rule ref="{rule}"/>\n' for rule in I.PHPCS_FLOOR_RULES)
            + "</ruleset>\n",
        )
        self.assertEqual(self.checks(project, "phpcs-floor"), [])

    def test_a_wordpress_core_reference_does_not_satisfy_the_wordpress_rule(self) -> None:
        # The comparison keeps the closing quote for exactly this: `WordPress-Core`
        # is a different standard from `WordPress`, which is Core + Extra + Docs.
        project = self.theme()
        self.write(
            project,
            ".config/phpcs.xml",
            '<?xml version="1.0"?>\n<ruleset name="x">\n\t<rule ref="WordPress-Core"/>\n'
            "\t<rule ref=\"PHPCompatibilityWP\"/>\n"
            "\t<rule ref=\"VariableAnalysis\"/>\n</ruleset>\n",
        )
        found = self.checks(project, "phpcs-floor")
        self.assertEqual([f.detail.split("'")[1] for f in found], ["WordPress"])

    def test_a_script_naming_a_missing_config_file_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps(
                {
                    "name": "basecoat",
                    "scripts": {"build-js": "node .config/esbuild-js.js"},
                    "devDependencies": {},
                },
                indent=2,
            )
            + "\n",
        )
        found = self.checks(project, "script-target")
        self.assertEqual(len(found), 1)
        self.assertIn(".config/esbuild-js.js", found[0].detail)

    def test_a_script_naming_a_file_that_exists_is_not_reported(self) -> None:
        project = self.theme()
        self.write(project, ".config/esbuild-js.js", "// still here\n")
        self.write(
            project,
            "package.json",
            json.dumps(
                {"scripts": {"build-js": "node .config/esbuild-js.js"}}, indent=2
            )
            + "\n",
        )
        self.assertEqual(self.checks(project, "script-target"), [])

    def test_a_script_naming_a_config_directory_that_exists_is_not_reported(self) -> None:
        # The block theme's `lint:css` globs the committed stylelint fixture:
        # `.config/stylelint/**/*.css`. The regex cuts the reference at the
        # first glob star, so what it extracts is the *directory* -- and the
        # residue this check exists for was deleted files, not deleted
        # directories. An existing directory resolves; the fixture is real.
        project = self.theme()
        self.write(project, ".config/stylelint/nesting.css", "a { &:hover {} }\n")
        self.write(
            project,
            "package.json",
            json.dumps(
                {
                    "scripts": {
                        "lint:css": (
                            "wp-scripts lint-style --max-warnings=0 "
                            "'.config/stylelint/**/*.css'"
                        )
                    }
                },
                indent=2,
            )
            + "\n",
        )
        self.assertEqual(self.checks(project, "script-target"), [])

    def test_a_script_naming_a_config_directory_that_is_gone_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps(
                {
                    "scripts": {
                        "lint:css": (
                            "wp-scripts lint-style --max-warnings=0 "
                            "'.config/stylelint/**/*.css'"
                        )
                    }
                },
                indent=2,
            )
            + "\n",
        )
        found = self.checks(project, "script-target")
        self.assertEqual(len(found), 1)
        self.assertIn(".config/stylelint/", found[0].detail)

    def test_a_generated_script_is_not_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps(
                {
                    "scripts": {
                        "lint": "wp-scripts lint-js --max-warnings=0 assets/src",
                        "build": "wp-scripts build index=assets/src/index.js",
                        "harness": "bash bin/harness",
                        "make:pot": "composer run make:pot",
                    }
                },
                indent=2,
            )
            + "\n",
        )
        self.assertEqual(self.checks(project, "script-target"), [])

    def test_a_shadowing_devdependency_is_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps({"devDependencies": {"eslint": "^9.39.2"}}, indent=2) + "\n",
        )
        self.write(
            project,
            "node_modules/@wordpress/scripts/package.json",
            json.dumps(
                {"dependencies": {"@wordpress/eslint-plugin": "^27.0.0"}}, indent=2
            )
            + "\n",
        )
        found = self.checks(project, "front-end-shadow")
        self.assertEqual(len(found), 1)
        self.assertIn("eslint", found[0].detail)

    def test_the_peer_carrying_config_packages_are_shadows(self) -> None:
        # Declaring one installs a second copy of a ruleset the tool already
        # ships, and each carries a peer: `@wordpress/stylelint-config` wants
        # `stylelint` and `stylelint-scss` at the root. Measured — it makes
        # `npm install` fail with ERESOLVE against a lock holding stylelint 16,
        # and `@wordpress/prettier-config` makes npm hoist a *bare* prettier,
        # which is what stops `wp-scripts format` running at all.
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps(
                {
                    "devDependencies": {
                        "@wordpress/eslint-plugin": "^27.0.0",
                        "@wordpress/prettier-config": "^4.56.0",
                        "@wordpress/stylelint-config": "^26.0.0",
                    }
                },
                indent=2,
            )
            + "\n",
        )
        found = self.checks(project, "front-end-shadow")
        self.assertEqual(len(found), 3)

    def test_declaring_nothing_is_the_correct_shape(self) -> None:
        # `@wordpress/scripts` ships its own copies, so a project that declares
        # no front-end package at all is what "inherit the tool's rules" means.
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps({"devDependencies": {"@wordpress/scripts": "^36.0.0"}}, indent=2)
            + "\n",
        )
        self.assertEqual(self.checks(project, "front-end-shadow"), [])

    def test_a_shadow_is_reported_without_node_modules(self) -> None:
        # The shadow list is what the merge deletes, and it is knowable without
        # reading `node_modules` — so this fires on a fresh clone too.
        project = self.theme()
        self.write(
            project,
            "package.json",
            json.dumps({"devDependencies": {"eslint": "^9.0.0"}}, indent=2) + "\n",
        )
        self.assertEqual(len(self.checks(project, "front-end-shadow")), 1)


class PhpFloorDeclarationTest(InspectFixture):
    """One number, declared twice, nothing comparing them (check 13)."""

    def test_a_header_that_disagrees_with_composer_is_reported(self) -> None:
        project = self.theme()
        # PHP 5.7 has never existed, and the code uses `void` return types.
        self.write(
            project,
            "style.css",
            THEME_STYLE.replace(
                "Text Domain:  basecoat", "Requires PHP: 5.7\nText Domain:  basecoat"
            ),
        )
        project = Project.load(project.root)
        self.write(
            project,
            "composer.json",
            json.dumps({"require": {"php": ">=7.4"}}, indent=2) + "\n",
        )
        found = self.checks(Project.load(project.root), "php-floor")
        self.assertEqual(len(found), 1)
        self.assertIn("5.7", found[0].detail)
        self.assertIn("7.4", found[0].detail)
        self.assertEqual(found[0].where, "style.css")

    def test_the_two_agreeing_is_not_reported(self) -> None:
        project = self.theme()
        self.write(
            project,
            "style.css",
            THEME_STYLE.replace(
                "Text Domain:  basecoat", "Requires PHP: 7.4\nText Domain:  basecoat"
            ),
        )
        project = Project.load(project.root)
        self.write(
            project,
            "composer.json",
            json.dumps({"require": {"php": ">=7.4"}}, indent=2) + "\n",
        )
        self.assertEqual(self.checks(Project.load(project.root), "php-floor"), [])

    def test_a_project_with_only_one_declaration_is_not_reported(self) -> None:
        # Nothing to compare is not a contradiction.
        project = self.theme()
        self.write(
            project,
            "composer.json",
            json.dumps({"require": {"php": ">=7.4"}}, indent=2) + "\n",
        )
        self.assertEqual(self.checks(Project.load(project.root), "php-floor"), [])


class CounterfactualJournalTest(InspectFixture):
    """A killed run leaves a substituted line in a project's tree.

    `.cache/` is gitignored everywhere, so the journal never appears in
    `git status` and nothing but this check knows it is there. What the check
    reports has to name the file and the line: "a journal exists" sends the
    reader looking at thirteen projects, and the four-line journal already
    knows which one.
    """

    def seed(self, project: Project, where: str = "inc/core.php", line: str = "42") -> None:
        self.write(
            project,
            I.COUNTERFACTUAL_JOURNAL,
            # file, line number, the substituted line, the pre-image — the four
            # fields `cmd_counterfactual` writes.
            f"{where}\n{line}\n( (int) $v ? 1 : 0 )\n( (bool) $v ? 1 : 0 )\n",
        )

    def test_a_seeded_journal_is_reported(self) -> None:
        project = self.plugin()
        self.seed(project)
        found = self.checks(project, "counterfactual-journal")
        self.assertEqual(len(found), 1)
        self.assertIn("inc/core.php:42", found[0].detail)
        self.assertIn(I.COUNTERFACTUAL_JOURNAL, found[0].where)

    def test_the_report_names_the_command_that_repairs_it(self) -> None:
        project = self.plugin()
        self.seed(project)
        (found,) = self.checks(project, "counterfactual-journal")
        self.assertIn("bin/harness counterfactual", found.detail)

    def test_a_project_with_no_journal_is_not_reported(self) -> None:
        project = self.plugin()
        self.assertEqual(self.checks(project, "counterfactual-journal"), [])

    def test_a_truncated_journal_still_reports(self) -> None:
        # The runtime writes four lines and removes the file; a journal cut
        # short by a full disk says only that a run died there. That is still
        # worth saying, and it must not crash the check.
        project = self.plugin()
        self.write(project, I.COUNTERFACTUAL_JOURNAL, "inc/core.php\n")
        (found,) = self.checks(project, "counterfactual-journal")
        self.assertIn("inc/core.php", found.detail)

    def test_the_journal_path_is_the_runtime_s_own(self) -> None:
        # Two files, one name. The runtime writes it, this reads it, and a
        # disagreement is the report never firing.
        runtime = (
            Path(__file__).resolve().parent.parent
            / "sources/common/runtime/bin__harness"
        ).read_text(encoding="utf-8")
        self.assertIn(
            f'COUNTERFACTUAL_JOURNAL_REL="{I.COUNTERFACTUAL_JOURNAL}"', runtime
        )


if __name__ == "__main__":
    unittest.main()

class DiffBaseTest(InspectFixture):
    """A project whose two diff-scoped gates judge the branch, not the push.

    `origin/HEAD` resolves to `origin/main` in every project of this fleet, so a
    runtime that defaults to it reads a one-line edit as the whole
    `major/harness` migration — measured 2026-09-27, 94 substitutable changed
    lines for one changed line, and 130 s / 421 s of pre-push mostly for it.

    Read rather than resolved, and that is the point: nothing in a project can
    say which of two refs its own gates mean. `sync --check` needs a generator
    checkout, and `git diff` answers a question no one asked. The file the gates
    actually run is the declaration here.
    """

    OLD = '#!/usr/bin/env bash\nlocal base="${HARNESS_MUTATION_BASE:-origin/HEAD}"\n'
    NEW = '#!/usr/bin/env bash\nbase="$(_mutation_base)"\n'

    def test_a_runtime_that_still_reads_origin_head_is_reported(self) -> None:
        project = self.plugin()
        self.write(project, I.RUNTIME, self.OLD)
        (found,) = self.checks(project, "diff-base")
        self.assertEqual(found.where, I.RUNTIME)
        self.assertIn("counterfactual", found.detail)
        self.assertIn("origin/main", found.detail)

    def test_the_current_runtime_is_not_reported(self) -> None:
        project = self.plugin()
        self.write(project, I.RUNTIME, self.NEW)
        self.assertEqual(self.checks(project, "diff-base"), [])

    def test_a_project_with_no_runtime_is_not_reported(self) -> None:
        self.assertEqual(self.checks(self.plugin(), "diff-base"), [])

    def test_the_needle_is_the_generator_s_own_absent_default(self) -> None:
        # The check fires on a string the generator no longer writes. If the
        # runtime ever went back to that default, this check would report every
        # project in the fleet — so the two are asserted against each other.
        runtime = (
            Path(__file__).resolve().parent.parent
            / "sources/common/runtime/bin__harness"
        ).read_text(encoding="utf-8")
        self.assertNotIn("HARNESS_MUTATION_BASE:-origin/HEAD", runtime)
        self.assertIn("@{upstream}", runtime)


class TrackedButIgnoredTest(InspectFixture):
    """A file in version control that the repository's own rules exclude.

    Ten of the thirteen projects carried `.reasonix/` — twelve files each —
    while their `.gitignore` excluded it, so a declaration and its use disagreed
    in ten repositories at once. Nothing else looks: `git status` is clean, since
    a tracked file that is ignored is still tracked; `sync --check` is satisfied,
    because the files on disk are current; and the next sync regenerates them
    either way. This is the one place that says so.

    The fixture is a real repository, because the question is about the index.
    """

    def repo(self, slug: str = "updatronix") -> Project:
        project = self.plugin(slug)
        self.git(project, "init", "-q")
        return project

    def git(self, project: Project, *args: str) -> str:
        import subprocess

        result = subprocess.run(
            ["git", "-C", str(project.root), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def mirror(self, project: Project, tracked: bool = True) -> Path:
        """The state the ten projects were in: the file on disk, and in the index.

        `-f`, because `git add` refuses an ignored path — which is the whole
        point, and how a file comes to be tracked and ignored at once.
        """
        path = self.write(project, ".workspace/skills/mutation-testing/SKILL.md", "# local mirror\n")
        self.write(project, ".gitignore", "node_modules/\n.workspace/\n")
        self.git(project, "add", ".gitignore")
        if tracked:
            self.git(project, "add", "-f", ".workspace")
        return path

    def test_a_tracked_file_the_ignore_rules_exclude_is_reported(self) -> None:
        project = self.repo()
        self.mirror(project, tracked=True)
        (found,) = self.checks(project, "tracked-but-ignored")
        self.assertIn(".workspace/skills/mutation-testing/SKILL.md", found.detail)
        self.assertIn("git rm --cached", found.detail)
        self.assertEqual(found.where, ".workspace/skills/mutation-testing/SKILL.md")

    def test_the_same_file_untracked_is_not_reported(self) -> None:
        # The repair, as a state: on disk, current, and not in the index.
        project = self.repo()
        self.mirror(project, tracked=False)
        self.assertEqual(self.checks(project, "tracked-but-ignored"), [])

    def test_a_tracked_file_the_rules_keep_is_not_reported(self) -> None:
        project = self.repo()
        self.write(project, ".gitignore", "node_modules/\n")
        self.write(project, "inc/core.php", "<?php\n")
        self.git(project, "add", ".gitignore", "inc/core.php")
        self.assertEqual(self.checks(project, "tracked-but-ignored"), [])

    def test_not_a_repository_is_not_reported(self) -> None:
        # `doctor` runs in checkouts of every shape, and a directory that is not
        # a repository has no index to disagree with.
        project = self.plugin()
        self.write(project, ".gitignore", ".workspace/\n")
        self.write(project, ".workspace/skills/x/SKILL.md", "# x\n")
        self.assertEqual(self.checks(project, "tracked-but-ignored"), [])

    def test_the_report_names_how_many_there_are(self) -> None:
        # One finding per project, not twelve: what the reader needs is the rule
        # they broke and the size of the repair.
        project = self.repo()
        self.write(project, ".gitignore", ".workspace/\n")
        for name in ("a", "b", "c", "d"):
            self.write(project, f".workspace/skills/{name}/SKILL.md", "# x\n")
        self.git(project, "add", ".gitignore")
        self.git(project, "add", "-f", ".workspace")
        (found,) = self.checks(project, "tracked-but-ignored")
        self.assertIn("4 file(s)", found.detail)
        self.assertIn("and 1 more", found.detail)


class GeneratedFileManifestTest(InspectFixture):
    """A generated file that is not the one the project's own manifest records.

    `sync` writes a `sha256` per generated file into `.harness/manifest.json`,
    and the only reader was `sync --check` — which lives in the generator
    checkout. So a project whose `bin/harness` was hand-edited, half-written or
    left behind by an older round reported nothing, and the `diff-base` check
    reads one string out of that file rather than its identity: a runtime from
    two rounds ago is invisible unless it carries the string the check names.
    """

    RUNTIME = "bin/harness"

    def manifest(self, project: Project, files: dict) -> None:
        self.write(
            project,
            ".harness/manifest.json",
            json.dumps(
                {
                    "files": files,
                    "harness_version": "0.1.0",
                    "kind": project.kind,
                    "slug": project.slug,
                }
            ),
        )

    def entry(self, text: str, klass: str = "owned") -> dict:
        return {"class": klass, "sha256": sha256(text)}

    def test_a_hand_edited_generated_file_is_reported(self) -> None:
        project = self.plugin()
        self.write(project, self.RUNTIME, "#!/usr/bin/env bash\n# generated\n")
        self.manifest(project, {self.RUNTIME: self.entry("#!/usr/bin/env bash\n# generated\n")})
        # The hand edit the check exists for.
        self.write(project, self.RUNTIME, "#!/usr/bin/env bash\n# edited by hand\n")
        (found,) = self.checks(project, "generated-file")
        self.assertEqual(found.where, self.RUNTIME)
        self.assertIn("differ from it", found.detail)
        self.assertIn(self.RUNTIME, found.detail)

    def test_a_generated_file_that_matches_is_not_reported(self) -> None:
        project = self.plugin()
        text = "#!/usr/bin/env bash\n# generated\n"
        self.write(project, self.RUNTIME, text)
        self.manifest(project, {self.RUNTIME: self.entry(text)})
        self.assertEqual(self.checks(project, "generated-file"), [])

    def test_a_directory_with_no_manifest_is_silent(self) -> None:
        # A project nobody has synced has nothing to compare against.
        self.assertEqual(self.checks(self.plugin(), "generated-file"), [])

    def test_a_seed_the_project_edited_is_not_reported(self) -> None:
        # A seed is written once and then the project's, so a disagreement is a
        # decision. Comparing it would report every project with a decision.
        project = self.plugin()
        self.write(project, ".config/phpstan-project.neon", "parameters:\n  level: 9\n")
        self.manifest(
            project,
            {
                ".config/phpstan-project.neon": self.entry(
                    "parameters:\n  level: 9\n", klass="seed"
                )
            },
        )
        self.assertEqual(self.checks(project, "generated-file"), [])

    def test_a_generated_file_that_is_gone_is_reported(self) -> None:
        project = self.plugin()
        self.manifest(project, {self.RUNTIME: self.entry("#!/usr/bin/env bash\n")})
        (found,) = self.checks(project, "generated-file")
        self.assertIn("not on disk", found.detail)
        self.assertIn(self.RUNTIME, found.detail)

    def test_a_manifest_that_does_not_parse_is_reported(self) -> None:
        project = self.plugin()
        self.write(project, ".harness/manifest.json", "{ not json")
        (found,) = self.checks(project, "generated-file")
        self.assertIn("does not parse", found.detail)

    def test_the_check_uses_the_hash_sync_records(self) -> None:
        # Two spellings of the algorithm would be a second declaration to keep
        # in agreement with the first — so this reads its answer from `sync`.
        self.assertIs(I.sha256, sha256)


class CounterfactualLockReportTest(InspectFixture):
    """The lock around the journal, held or stale.

    R4 chose the lock and left the other half of its sentence unbuilt — "or to
    report that a run is in progress". So a held lock read as nothing and the
    silent takeover of a stale one passed unreported. Neither fails anything.
    """

    def lock(self, project: Project, pid: str | None) -> None:
        directory = project.root / I.COUNTERFACTUAL_LOCK
        directory.mkdir(parents=True, exist_ok=True)
        if pid is not None:
            (directory / "pid").write_text(pid + "\n", encoding="utf-8")

    def test_a_held_lock_is_reported_as_a_run_in_progress(self) -> None:
        import os

        project = self.plugin()
        self.lock(project, str(os.getpid()))
        (found,) = self.checks(project, "counterfactual-lock")
        self.assertEqual(found.where, I.COUNTERFACTUAL_LOCK)
        self.assertIn("is in progress", found.detail)
        self.assertIn(str(os.getpid()), found.detail)

    def test_a_stale_lock_names_the_takeover(self) -> None:
        project = self.plugin()
        self.lock(project, "99999999")
        (found,) = self.checks(project, "counterfactual-lock")
        self.assertIn("killed run left its lock", found.detail)
        self.assertIn("99999999", found.detail)
        self.assertIn("takes the lock over", found.detail)

    def test_a_lock_with_no_pid_is_still_reported(self) -> None:
        # The instant between the `mkdir` that won the lock and the write that
        # names the winner — left behind by a kill.
        project = self.plugin()
        self.lock(project, None)
        (found,) = self.checks(project, "counterfactual-lock")
        self.assertIn("no pid", found.detail)

    def test_no_lock_is_silent(self) -> None:
        self.assertEqual(self.checks(self.plugin(), "counterfactual-lock"), [])


if __name__ == "__main__":
    unittest.main()


class WordPressShimTest(InspectFixture):
    """C3 — a stub that answers more eagerly than Core.

    The shape measured while sweeping `updatronix-pro`: seven survivors on
    `is_object( $t ) && isset( $t->last_checked )` guards, invisible to the
    suite because the shim writes `last_checked` unconditionally where Core
    returns early on a recent one. The rule is already in
    `test-author/SKILL.md`; nothing read a bootstrap to see whether it held.
    """

    WRITES = """<?php
function wp_update_plugins(): bool {
	global $t;
	if ( isset( $t['update_plugins'] ) && is_object( $t['update_plugins'] ) ) {
		$t['update_plugins']->last_checked = time();
	}
	return true;
}
"""

    DELEGATING = """<?php
function helper_is_recent( string $key ): bool {
	global $t;
	$current = $t[ $key ] ?? null;
	return is_object( $current ) && isset( $current->last_checked );
}

function wp_update_plugins(): bool {
	if ( helper_is_recent( 'update_plugins' ) ) {
		return false;
	}
	$t['update_plugins']->last_checked = time();
	return true;
}
"""

    READS_FIRST = """<?php
function wp_update_plugins(): bool {
	$current = get_site_transient( 'update_plugins' );
	if ( isset( $current->last_checked ) && ( time() - $current->last_checked ) < 3600 ) {
		return false;
	}
	$current->last_checked = time();
	set_site_transient( 'update_plugins', $current );
	return true;
}
"""

    def test_a_shim_that_only_writes_last_checked_is_reported(self) -> None:
        project = self.plugin()
        self.write(project, "tests/bootstrap.php", self.WRITES)
        (found,) = self.checks(project, "wordpress-shim")
        self.assertEqual(found.where, "tests/bootstrap.php")
        self.assertIn("wp_update_plugins()", found.detail)
        self.assertIn("test-author/SKILL.md", found.detail)

    def test_a_shim_that_reads_it_first_is_not_reported(self) -> None:
        project = self.plugin()
        self.write(project, "tests/bootstrap.php", self.READS_FIRST)
        self.assertEqual(self.checks(project, "wordpress-shim"), [])

    def test_a_project_with_no_bootstrap_is_not_reported(self) -> None:
        self.assertEqual(self.checks(self.plugin(), "wordpress-shim"), [])

    def test_a_bootstrap_with_no_such_shim_is_not_reported(self) -> None:
        project = self.plugin()
        self.write(project, "tests/bootstrap.php", "<?php\nfunction wp_foo(): bool { return true; }\n")
        self.assertEqual(self.checks(project, "wordpress-shim"), [])

    def test_each_of_the_three_shims_is_named_separately(self) -> None:
        for name in I._WORDPRESS_SHIMS:
            with self.subTest(name=name):
                project = self.plugin()
                self.write(
                    project,
                    "tests/bootstrap.php",
                    self.WRITES.replace("wp_update_plugins", name),
                )
                (found,) = self.checks(project, "wordpress-shim")
                self.assertIn(f"{name}()", found.detail)

    def test_the_check_reads_a_read_of_last_checked_as_a_read(self) -> None:
        # The predicate, not the wording: one mention, one write. A second
        # mention that is not a write is the shim answering the guard.
        self.assertTrue(I._SHIM_WRITE.search("$t->last_checked = time();"))
        self.assertIsNone(I._SHIM_WRITE.search("isset( $t->last_checked )"))

    def test_a_read_in_a_called_helper_counts_as_a_read(self) -> None:
        # Measured on updatronix-pro: three shims call one guard,
        # `updatronix_test_update_is_recent( '<key>' )`, and the first version of
        # this check reported all three. A check that fires on code which reads
        # the value is a check that cries wolf.
        project = self.plugin()
        self.write(project, "tests/bootstrap.php", self.DELEGATING)
        self.assertEqual(self.checks(project, "wordpress-shim"), [])

    def test_a_called_helper_that_never_mentions_it_is_still_a_finding(self) -> None:
        # The one hop is not a blanket excuse: the helper has to be the thing
        # that reads it, or the shim is reported as before.
        project = self.plugin()
        self.write(
            project,
            "tests/bootstrap.php",
            self.DELEGATING.replace(
                "return is_object( $current ) && isset( $current->last_checked );",
                "return is_object( $current );",
            ),
        )
        (found,) = self.checks(project, "wordpress-shim")
        self.assertIn("wp_update_plugins()", found.detail)


class PlaceholderModifierTest(InspectFixture):
    """`holdmywp-theme`'s `card--cta` — a modifier a placeholder hides.

    The harness adoption converted `.card` into `%card` for
    `scss/at-extend-no-missing-placeholder` and rewrote the `@extend`s to match.
    A rule nested in a placeholder is a placeholder too, so `&--cta` became
    `%card--cta`, nothing extended it, and Sass emitted nothing: five classes
    the site's pages wear (`.card--no-tag` alone on 85 published posts) left a
    bundle where every gate — stylelint, the build, WPCS — stayed green.

    The same edit dropped two `@extend .card--cta` calls from
    `_block--query.scss`, which is why the check reads extenders rather than the
    compiled CSS: an unextended modifier placeholder is the signature of both
    halves.
    """

    PATTERN = """// The base declarations live in a placeholder.
%card {
	background-color: red;

	&::before {
		content: "<card/>";
	}

	&--cta {
		border-bottom-width: 4px;
	}

	&--special {
		border-color: blue;
	}
}
"""

    KEEPS_THE_COMPOUND = """%card {
	color: red;

	&:hover {
		color: blue;
	}

	&::before {
		content: "";
	}

	&.is-open {
		color: green;
	}

	& > .child {
		color: teal;
	}

	& .child {
		color: navy;
	}
}

.card {
	@extend %card;
}
"""

    def test_a_modifier_nothing_extends_is_reported(self) -> None:
        project = self.theme()
        self.write(project, "assets/src/scss/components/_card.scss", self.PATTERN)
        found = self.checks(project, "placeholder-modifier")
        self.assertEqual(len(found), 2)
        self.assertIn("%card--cta", found[0].detail)
        self.assertIn("%card--special", found[1].detail)
        self.assertEqual(
            found[0].where, "assets/src/scss/components/_card.scss"
        )

    def test_extending_the_modifier_is_the_fix(self) -> None:
        # The shape `holdmywp-theme` carries now: each modifier is extended back
        # onto the class the markup wears.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_card.scss",
            self.PATTERN
            + """
.card {
	@extend %card;

	&--cta {
		@extend %card--cta;
	}

	&--special {
		@extend %card--special;
	}
}
""",
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])

    def test_an_extender_in_another_file_counts(self) -> None:
        # `_block--query.scss` extends a modifier the card file declares; the
        # check reads the project, not the file.
        project = self.theme()
        self.write(project, "assets/src/scss/components/_card.scss", self.PATTERN)
        self.write(
            project,
            "assets/src/scss/components/_query.scss",
            "// The query's post items are cta cards (holdmywp-theme does this).\n"
            ".wp-block-post {\n\t@extend %card--cta;\n}\n",
        )
        (found,) = self.checks(project, "placeholder-modifier")
        self.assertIn("%card--special", found.detail)

    def test_nesting_that_keeps_the_compound_is_left_alone(self) -> None:
        # `&:hover`, `&::before`, `&.is-open`, `& > .child` and `& .child` all
        # resolve to selectors that still contain `%card`, so extenders reach
        # them. Only a new compound is a placeholder of its own.
        project = self.theme()
        self.write(
            project, "assets/src/scss/components/_card.scss", self.KEEPS_THE_COMPOUND
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])

    def test_a_placeholder_with_no_nesting_is_not_this_checks_business(self) -> None:
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_plain.scss",
            "%card {\n\tcolor: red;\n}\n\n.card {\n\t@extend %card;\n}\n",
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])

    def test_an_interpolated_extend_silences_the_check(self) -> None:
        # `@extend %#{$name}` can reach a modifier no reader can name, so there
        # is nothing to compare against and the check says nothing rather than
        # guessing.
        project = self.theme()
        self.write(project, "assets/src/scss/components/_card.scss", self.PATTERN)
        self.write(
            project,
            "assets/src/scss/components/_dynamic.scss",
            '$name: "cta";\n\n.whoever {\n\t@extend %card--#{$name};\n}\n',
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])

    def test_a_commented_placeholder_is_not_a_placeholder(self) -> None:
        # The card pattern's own comment names `%card--cta`; braces in prose are
        # not blocks, and a check that read them would report a modifier that
        # does not exist.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_card.scss",
            "// `%card--cta` is extended at the bottom of this file.\n"
            "/* %ghost { &--nothing { color: red; } } */\n"
            "%card {\n\tcolor: red;\n}\n\n.card {\n\t@extend %card;\n}\n",
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])

    def test_a_stylesheet_in_node_modules_is_not_read(self) -> None:
        # A dependency's dead modifier is the dependency's business, and walking
        # it costs a second per project.
        project = self.theme()
        self.write(
            project,
            "node_modules/some-package/parts/_dead.scss",
            self.PATTERN,
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])

    # The four below are the shapes Sass reads as a *list* and the check used to
    # read as a single name, plus the one nesting the walk must still stop at.
    # Each was measured with the project's own `sass` before it was written
    # down: the compiled stylesheet keeps nothing of the modifier in any of them.

    def test_a_selector_list_names_a_placeholder_per_item(self) -> None:
        # `&--cta, &--special` is two compounds, and Sass gives each its own
        # placeholder. Extending the first one says nothing about the second, so
        # a reader that stops at the front of the string reports the list only
        # when *neither* is extended — the silent half is the one that matters.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_card.scss",
            """%card {
	color: red;

	&--cta, &--special {
		color: blue;
	}
}

.card {
	@extend %card;
	@extend %card--cta;
}
""",
        )
        (found,) = self.checks(project, "placeholder-modifier")
        self.assertIn("%card--special", found.detail)

    def test_an_item_that_keeps_the_compound_does_not_hide_the_rest(self) -> None:
        # `&:hover` keeps `%card`, so its own item is not this check's business
        # — but it is the *first* item here, and stopping at it hid `&--no-tag`,
        # which compiles away: measured, the extender of `%card` produced
        # `.card`, `.card:hover` and no `.card--no-tag` rule at all.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_card.scss",
            """%card {
	color: red;

	&:hover, &--no-tag {
		color: blue;
	}
}

.card {
	@extend %card;
}
""",
        )
        (found,) = self.checks(project, "placeholder-modifier")
        self.assertIn("&--no-tag", found.detail)
        self.assertIn("%card--no-tag", found.detail)

    def test_a_list_of_placeholders_gives_every_name_the_block(self) -> None:
        # `%pink,\n%white { … }` declares two placeholders with one block, and
        # the brace sits on the second name's line. Measured: with only `%pink`
        # extended, the nested `&--cta` reaches neither — the output is the
        # bare `%pink` declarations and nothing else. `peashup-theme` carries
        # this shape, which is where the reading comes from.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_buttons.scss",
            """%pink,
%white {
	color: red;

	&--cta {
		color: blue;
	}
}

.a {
	@extend %pink;
}
""",
        )
        found = self.checks(project, "placeholder-modifier")
        self.assertEqual(len(found), 2)
        self.assertIn("%pink--cta", found[0].detail)
        self.assertIn("%white--cta", found[1].detail)

    def test_a_modifier_nested_in_an_at_rule_is_reported(self) -> None:
        # An at-rule carries no selector, so `&` inside it still resolves
        # against the placeholder: `%grid { @include bp-up { &--wide { … } } }`
        # compiles to `%grid--wide`. Measured with the mixin in this test: the
        # extender of `%grid` produced `.x` and nothing under the media query.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_grid.scss",
            """@mixin bp-up {
	@media (min-width: 1px) {
		@content;
	}
}

%grid {
	color: red;

	@include bp-up {
		&--wide {
			color: blue;
		}
	}
}

.x {
	@extend %grid;
}
""",
        )
        (found,) = self.checks(project, "placeholder-modifier")
        self.assertIn("%grid--wide", found.detail)

    def test_a_rule_nested_in_a_rule_is_still_left_alone(self) -> None:
        # The walk stops at a nested *rule* and not at an at-rule: here `&` is
        # `.child`, so the selector is `%card .child--x`, which still contains
        # the placeholder and is reached by an extender of it. Reporting this
        # would be the false positive the check cannot afford.
        project = self.theme()
        self.write(
            project,
            "assets/src/scss/components/_card.scss",
            """%card {
	color: red;

	.child {
		&--x {
			color: blue;
		}
	}
}

.card {
	@extend %card;
}
""",
        )
        self.assertEqual(self.checks(project, "placeholder-modifier"), [])


class ScriptReferenceTest(InspectFixture):
    """A reference to a script the merge deleted, in a file the harness does not own.

    `holdmywp-theme`'s release workflow called `zip-theme` after the merge had
    deleted that key, and four themes' `workflow.md`/`README.md` described seven
    scripts that no longer existed. `script-target` reads the other direction — a
    script naming a file that is gone — so both shipped.
    """

    def setUp(self) -> None:
        super().setUp()
        self.project = self.theme()
        self.write(
            self.project, "package.json", json.dumps({"scripts": {"lint": "x"}})
        )

    def test_a_workflow_calling_a_deleted_script_is_reported(self) -> None:
        self.write(
            self.project,
            ".github/workflows/build-release.yml",
            "steps:\n  - run: npm run zip-theme\n",
        )
        found = self.checks(self.project, "script-reference")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].where, ".github/workflows/build-release.yml")
        self.assertIn("'zip-theme'", found[0].detail)
        self.assertIn("line 2", found[0].detail)

    def test_a_script_that_exists_is_not_reported(self) -> None:
        self.write(self.project, "README.md", "Run `npm run lint` before pushing.\n")
        self.assertEqual(self.checks(self.project, "script-reference"), [])

    def test_the_runtime_and_the_hooks_are_surfaces(self) -> None:
        # Files with no suffix: `bin/harness` and `.githooks/*` are what a
        # project has, and both tell a reader what to run.
        self.write(self.project, ".githooks/pre-commit", "npm run zip-theme\n")
        self.write(self.project, "bin/harness", "run npm run zip-theme\n")
        names = {f.where for f in self.checks(self.project, "script-reference")}
        self.assertEqual(names, {".githooks/pre-commit", "bin/harness"})

    def test_a_php_string_is_not_a_surface(self) -> None:
        # The command reaches a user through a translated string rather than
        # through this project's own instructions.
        self.write(
            self.project, "inc/admin/enqueue.php", "<?php\n// npm run zip-theme\n"
        )
        self.assertEqual(self.checks(self.project, "script-reference"), [])

    def test_a_vendored_tree_is_not_read(self) -> None:
        # `vendor` ships READMEs of its own, and a finding inside one is a
        # finding nobody can act on.
        self.write(self.project, "vendor/pkg/README.md", "npm run zip-theme\n")
        self.write(self.project, "node_modules/pkg/README.md", "npm run zip-theme\n")
        self.assertEqual(self.checks(self.project, "script-reference"), [])

    def test_run_script_is_the_same_reference(self) -> None:
        self.write(self.project, "Makefile", "all:\n\tnpm run-script zip-theme\n")
        found = self.checks(self.project, "script-reference")
        self.assertEqual([f.where for f in found], ["Makefile"])

    def test_a_script_body_invoking_a_deleted_script_is_reported(self) -> None:
        # `package.json` is both the declaration and, in a compound script, a
        # reference: `build:all` runs other scripts by name.
        self.write(
            self.project,
            "package.json",
            json.dumps({"scripts": {"lint": "x", "build:all": "npm run zip-theme"}}),
        )
        found = self.checks(self.project, "script-reference")
        self.assertEqual([f.where for f in found], ["package.json"])

    def test_the_colon_is_part_of_the_name(self) -> None:
        # `test:all` is one key. Reading it as a prefix of `test` would report a
        # reference that resolves.
        self.write(
            self.project, "package.json", json.dumps({"scripts": {"test:all": "x"}})
        )
        self.write(self.project, "README.md", "npm run test:all\n")
        self.assertEqual(self.checks(self.project, "script-reference"), [])

    def test_one_reference_is_reported_once(self) -> None:
        self.write(
            self.project, "README.md", "npm run zip-theme\nnpm run zip-theme\n"
        )
        self.assertEqual(len(self.checks(self.project, "script-reference")), 1)

    def test_a_project_without_a_manifest_says_nothing(self) -> None:
        bare = self.theme(slug="bare")
        self.write(bare, "README.md", "npm run anything\n")
        self.assertEqual(self.checks(bare, "script-reference"), [])


class ThemeJsonSchemaTest(InspectFixture):
    """The trunk-schema gate, on the project side (ADR 0041).

    `tests/test_themejson.py` holds the validator to its subset; this class
    holds the check to the project it reads. The failure mode being guarded
    is not a wrong verdict but a silent one: a theme.json nobody compared,
    which is what a theme without this gate ships.
    """

    def test_a_theme_json_the_trunk_schema_rejects_is_a_finding(self) -> None:
        # `version` is the one key the trunk schema pins to a type, and the
        # shape a hand edit produces: "3" pasted where 3 belongs. Unknown
        # `settings` keys are *allowed* upstream, so a rejection built on one
        # would test the validator's strictness rather than the schema's.
        project = self.theme(slug="validation-block")
        self.write(
            project,
            "theme.json",
            json.dumps(
                {
                    "$schema": "https://schemas.wp.org/trunk/theme.json",
                    "version": "3",
                }
            ),
        )
        findings = self.checks(project, "theme-json-matches-schema")
        self.assertEqual(len(findings), 1)
        self.assertIn("$.version: expected integer, found str", findings[0].detail)

    def test_a_theme_json_that_does_not_parse_is_one_finding_not_a_crash(self) -> None:
        project = self.theme(slug="validation-block")
        self.write(project, "theme.json", "{not json")
        findings = self.checks(project, "theme-json-matches-schema")
        self.assertEqual(len(findings), 1)
        self.assertIn("does not parse", findings[0].detail)

    def test_a_theme_json_the_schema_accepts_says_nothing(self) -> None:
        project = self.theme(slug="validation-block")
        self.write(project, "theme.json", json.dumps({"version": 3}))
        self.assertEqual(self.checks(project, "theme-json-matches-schema"), [])

    def test_a_project_without_a_theme_json_says_nothing(self) -> None:
        self.assertEqual(self.checks(self.theme(slug="validation-block"), "theme-json-matches-schema"), [])


class InlineBudgetTest(InspectFixture):
    """The advisory ceiling over `assets/blocks/*.css` (ADR 0041).

    The check reports rather than gates, so the negative controls matter more
    than the positive: a fleet under budget must read as silent, and the
    `.min.css` artifacts the build writes must not double the sum a second
    build's output would.
    """

    def budget(self, project: Project) -> list[I.Finding]:
        return self.checks(project, "inline-budget")

    def test_under_the_budget_reads_as_silent(self) -> None:
        project = self.theme(slug="validation-block")
        self.write(project, "assets/blocks/core-button.css", ":root{--x:1}")
        self.assertEqual(self.budget(project), [])

    def test_over_the_budget_reports_the_sum_in_bytes(self) -> None:
        project = self.theme(slug="validation-block")
        self.write(project, "assets/blocks/core-button.css", "x" * (40 * 1024 + 1))
        findings = self.budget(project)
        self.assertEqual(len(findings), 1)
        self.assertIn(str(40 * 1024 + 1), findings[0].detail)
        self.assertEqual(findings[0].where, "assets/blocks")

    def test_min_css_artifacts_are_not_part_of_the_sum(self) -> None:
        project = self.theme(slug="validation-block")
        self.write(project, "assets/blocks/core-button.css", ":root{--x:1}")
        self.write(project, "assets/blocks/core-button.min.css", "x" * (40 * 1024 + 1))
        self.assertEqual(self.budget(project), [])

    def test_a_project_without_block_stylesheets_says_nothing(self) -> None:
        self.assertEqual(self.budget(self.theme(slug="validation-block")), [])
