"""Tests for the README conformance check.

The check reads an announcement back from the header, so the fixtures state the
four facts in both places and the cases move one of them.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness import readme as readme_mod
from harness import render as R
from harness.project import Project

PLUGIN = """<?php
/**
 * Plugin Name:       Fixture
 * Description:       A fixture.
 * Version:           1.2.0
 * Requires at least: 6.2
 * Tested up to:      7.1
 * Requires PHP:      8.1
 * License:           GPL-2.0-or-later
 * Text Domain:       fixture
 */
"""

# The region body the generator produces from the header above.
ROWS = (
    "### Requirements\n\n"
    "- WordPress **6.2+** (tested up to **7.1**)\n"
    "- PHP **8.1+**\n"
    "- Version **1.2.0**\n\n"
    "### License\n\nGPL-2.0-or-later\n"
)

READMES_TXT = """=== Fixture ===
Contributors: quentinldd
Stable tag: 1.2.0
Requires at least: 6.2
Tested up to: 7.1
Requires PHP: 8.1
"""


class Fixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        self.dir = self.root / "wp-content/plugins/fixture"
        self.dir.mkdir(parents=True)
        (self.dir / "fixture.php").write_text(PLUGIN, encoding="utf-8")

    def project(self) -> Project:
        return Project.load(self.dir)

    def document(self, rows: str = ROWS, badges: str = "") -> str:
        start, end = R.region_markers("compat")
        return (
            f"# Fixture\n\n{badges}\n\n"
            f"## Compatibility\n\n{start}\n{rows}\n{end}\n\n"
            "## Installation\n\n1. Install it.\n"
        )

    def write_readme(self, text: str) -> None:
        (self.dir / "README.md").write_text(text, encoding="utf-8")

    def write_readme_txt(self, text: str) -> None:
        (self.dir / "readme.txt").write_text(text, encoding="utf-8")

    def checks(self) -> list[str]:
        return [finding.check for finding in readme_mod.check_project(self.project())]

    def messages(self) -> str:
        return "\n".join(
            str(finding) for finding in readme_mod.check_project(self.project())
        )


class AlignedReadmeTest(Fixture):
    def test_a_project_that_agrees_with_itself_is_silent(self) -> None:
        self.write_readme(self.document())
        self.write_readme_txt(READMES_TXT)
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_a_project_with_no_readme_is_reported(self) -> None:
        self.assertEqual(self.checks(), ["ST3"])

    def test_an_absent_readme_txt_is_not_a_finding(self) -> None:
        # Two projects in the fleet have none; that is a decision, not drift.
        self.write_readme(self.document())
        self.assertEqual(readme_mod.check_project(self.project()), [])


class CompatRegionTest(Fixture):
    def test_a_missing_region_is_reported_but_is_not_drift(self) -> None:
        self.write_readme("# Fixture\n\n## Installation\n\n1. Install it.\n")
        self.assertEqual(self.checks(), ["ST3"])
        self.assertIn("no 'compat' region", self.messages())

    def test_a_region_that_names_the_wrong_wordpress_floor(self) -> None:
        self.write_readme(self.document(rows=ROWS.replace("6.2+", "6.0+")))
        self.assertIn("DR1", self.checks())

    def test_a_region_that_names_the_wrong_tested_version(self) -> None:
        self.write_readme(self.document(rows=ROWS.replace("7.1", "6.8")))
        self.assertIn("DR2", self.checks())

    def test_a_region_that_names_the_wrong_php_floor(self) -> None:
        self.write_readme(self.document(rows=ROWS.replace("8.1+", "7.4+")))
        self.assertIn("DR3", self.checks())

    def test_a_region_that_names_the_wrong_version(self) -> None:
        self.write_readme(self.document(rows=ROWS.replace("1.2.0", "1.1.5")))
        self.assertIn("DR4", self.checks())

    def test_a_missing_tested_version_in_the_header_is_not_a_finding(self) -> None:
        # The header states none, so a region that repeats the default is fine.
        (self.dir / "fixture.php").write_text(
            PLUGIN.replace(" * Tested up to:      7.1\n", ""), encoding="utf-8"
        )
        self.write_readme(self.document(rows=ROWS.replace(" (tested up to **7.1**)", "")))
        self.assertEqual(readme_mod.check_project(self.project()), [])


class BadgeTest(Fixture):
    def badge(self, slug: str, value: str) -> str:
        return (
            f"[![x](https://img.shields.io/badge/{slug}-{value}-21759b)]"
            "(https://example.test/)"
        )

    def test_a_link_with_an_empty_target_is_a_finding(self) -> None:
        # A badge a reader can see and cannot follow. `updatronix-pro`'s version
        # badge pointed at nothing, and `[LK2]` is the check that finds it.
        self.write_readme(
            self.document(
                badges="[![x](https://img.shields.io/badge/version-1.2.0-2E77BC)]()"
            )
        )
        self.assertIn("LK2", self.checks())
        self.assertIn("empty target", self.messages())

    def test_a_version_badge_at_the_wrong_version_is_drift(self) -> None:
        # The defect TEXT-TASKS P11 found: the badge said 1.1.5 while the plugin
        # was 1.2.0, and nothing compared them.
        self.write_readme(
            self.document(badges=self.badge("version", "1.1.5"))
        )
        self.assertIn("DR5", self.checks())
        self.assertIn("1.1.5", self.messages())

    def test_a_version_badge_at_the_right_version_is_silent(self) -> None:
        self.write_readme(self.document(badges=self.badge("version", "1.2.0")))
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_a_wordpress_requires_badge_is_compared(self) -> None:
        self.write_readme(
            self.document(badges=self.badge("WordPress%20requires", "6.0%2B"))
        )
        self.assertIn("DR6", self.checks())

    def test_a_tested_badge_is_compared(self) -> None:
        self.write_readme(self.document(badges=self.badge("WordPress%20tested", "6.8")))
        self.assertIn("DR6", self.checks())

    def test_a_php_badge_is_compared(self) -> None:
        self.write_readme(self.document(badges=self.badge("PHP", "7.4%2B")))
        self.assertIn("DR6", self.checks())

    def test_badges_are_checked_even_without_the_region(self) -> None:
        # The two are independent: a project that has not placed the markers
        # still has hand-written badges that can drift.
        self.write_readme(
            "# Fixture\n\n"
            + self.badge("version", "0.9.0")
            + "\n\n## Installation\n\n1. Install it.\n"
        )
        self.assertEqual(sorted(self.checks()), ["DR5", "ST3"])


class ReadmeTxtTest(Fixture):
    def test_a_stable_tag_that_disagrees_is_drift(self) -> None:
        self.write_readme(self.document())
        self.write_readme_txt(READMES_TXT.replace("Stable tag: 1.2.0", "Stable tag: 1.1.0"))
        self.assertIn("DR7", self.checks())

    def test_a_php_floor_that_disagrees_is_drift(self) -> None:
        self.write_readme(self.document())
        self.write_readme_txt(READMES_TXT.replace("Requires PHP: 8.1", "Requires PHP: 7.4"))
        self.assertIn("DR8", self.checks())

    def test_a_missing_stable_tag_is_not_a_finding(self) -> None:
        # Six themes carry no `Stable tag`; DR7 needs an announcement to
        # compare, and an absent one is a gap the structure check owns.
        self.write_readme(self.document())
        self.write_readme_txt(
            "\n".join(
                line for line in READMES_TXT.splitlines()
                if not line.startswith("Stable tag")
            )
        )
        self.assertEqual(readme_mod.check_project(self.project()), [])


class FleetTest(Fixture):
    def test_the_fleet_check_labels_each_finding_with_its_slug(self) -> None:
        self.write_readme("# Fixture\n\nNothing else.\n")
        findings = readme_mod.check_fleet([self.project()])
        self.assertTrue(findings)
        self.assertTrue(all(slug == "fixture" for slug, _ in findings))


if __name__ == "__main__":
    unittest.main()
