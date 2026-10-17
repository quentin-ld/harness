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
License: GPLv2 or later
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
        (self.dir / "LICENSE").write_text(
            "GNU GENERAL PUBLIC LICENSE\nVersion 2, June 1991\n", encoding="utf-8"
        )
        (self.dir / "banner.png").write_bytes(b"png")
        (self.dir / "readme.txt").write_text(READMES_TXT, encoding="utf-8")

    def project(self) -> Project:
        return Project.load(self.dir)

    def badge(self, slug: str, value: str) -> str:
        return (
            f"[![x](https://img.shields.io/badge/{slug}-{value}-21759b)]"
            "(https://example.test/)"
        )

    def document(self, rows: str = ROWS, badges: str = "", extra: str = "") -> str:
        start, end = R.region_markers("compat")
        row = [
            self.badge("WordPress%20requires", "6.2%2B"),
            self.badge("PHP", "8.1%2B"),
            self.badge("version", "1.2.0"),
            self.badge("license", "GPL--2.0--or--later"),
        ]
        if badges:
            for slug in ("WordPress%20requires", "PHP", "version", "license"):
                if f"badge/{slug}-" in badges:
                    row = [item for item in row if f"badge/{slug}-" not in item]
            row.append(badges)
        return (
            f"# Fixture\n\n"
            '<img src="banner.png" alt="Fixture banner" width="100%" />\n\n'
            + "\n".join(row)
            + f"\n\n## Compatibility\n\n{start}\n{rows}\n{end}\n\n"
            "## Installation\n\n1. Install it.\n"
            f"{extra}"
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

    def test_an_absent_readme_txt_is_a_finding(self) -> None:
        # Every rollout project ships a WordPress.org readme, including the
        # private themes. The check used to skip an absent file.
        self.write_readme(self.document())
        (self.dir / "readme.txt").unlink()
        self.assertEqual(self.checks(), ["ST7"])
        self.assertIn("readme.txt is missing", self.messages())


class CompatRegionTest(Fixture):
    def test_a_missing_region_is_reported_but_is_not_drift(self) -> None:
        self.write_readme("# Fixture\n\n## Installation\n\n1. Install it.\n")
        self.assertIn("ST3", self.checks())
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
        self.assertIn("DR5", self.checks())
        self.assertIn("ST3", self.checks())


class ReadmeTxtTest(Fixture):
    def test_a_stable_tag_that_disagrees_is_drift(self) -> None:
        self.write_readme(self.document())
        self.write_readme_txt(READMES_TXT.replace("Stable tag: 1.2.0", "Stable tag: 1.1.0"))
        self.assertIn("DR7", self.checks())

    def test_a_php_floor_that_disagrees_is_drift(self) -> None:
        self.write_readme(self.document())
        self.write_readme_txt(READMES_TXT.replace("Requires PHP: 8.1", "Requires PHP: 7.4"))
        self.assertIn("DR8", self.checks())

    def test_a_missing_stable_tag_is_a_finding(self) -> None:
        # `readme.txt` is the file WordPress.org parses, and the tag is part of
        # its header block. Six themes carried none, and the comparison could
        # not say so, because an absent announcement was skipped.
        self.write_readme(self.document())
        self.write_readme_txt(
            "\n".join(
                line for line in READMES_TXT.splitlines()
                if not line.startswith("Stable tag")
            )
        )
        self.assertIn("DR7", self.checks())
        self.assertIn("no 'Stable tag'", self.messages())


class OpeningTest(Fixture):
    """`[ST1]` and `[ST2]` — title, then banner, then badges."""

    BANNER = '<img src="banner.png" alt="Fixture banner" width="100%" />'

    def test_a_readme_that_does_not_start_with_an_h1_is_a_finding(self) -> None:
        self.write_readme("Fixture\n\n" + self.document())
        self.assertIn("ST1", self.checks())

    def test_a_missing_banner_is_a_finding(self) -> None:
        self.write_readme(self.document().replace(self.BANNER + "\n\n", ""))
        self.assertIn("ST2", self.checks())

    def test_a_badge_row_before_the_banner_is_a_finding(self) -> None:
        text = self.document().replace(self.BANNER + "\n\n", "")
        text = text.replace(
            "\n\n## Compatibility", f"\n\n{self.BANNER}\n\n## Compatibility", 1
        )
        self.write_readme(text)
        self.assertIn("ST2", self.checks())

    def test_prose_between_the_banner_and_badges_is_a_finding(self) -> None:
        text = self.document().replace(
            self.BANNER + "\n\n", self.BANNER + "\n\nSome prose.\n\n", 1
        )
        self.write_readme(text)
        self.assertIn("ST2", self.checks())


class BadgeMinimumTest(Fixture):
    """`[ST6]` — the minimum row, plus the public-plugin extras."""

    def test_a_missing_license_badge_is_a_finding(self) -> None:
        self.write_readme(
            self.document().replace(
                self.badge("license", "GPL--2.0--or--later"), ""
            )
        )
        self.assertIn("ST6", self.checks())
        self.assertIn("license", self.messages())

    def test_a_public_plugin_needs_the_tested_and_downloads_badges(self) -> None:
        self.write_readme(self.document())
        (self.dir / ".harness").mkdir()
        (self.dir / ".harness/public").write_text("1\n", encoding="utf-8")
        self.assertIn("ST6", self.checks())
        self.assertIn("WordPress tested", self.messages())
        self.assertIn("WordPress downloads", self.messages())

    def test_a_public_plugin_with_both_is_silent(self) -> None:
        downloads = (
            "[![d](https://img.shields.io/wordpress/plugin/dt/fixture)]"
            "(https://wordpress.org/plugins/fixture/)"
        )
        self.write_readme(
            self.document(badges=self.badge("WordPress%20tested", "7.1")
                          + "\n" + downloads)
        )
        (self.dir / ".harness").mkdir()
        (self.dir / ".harness/public").write_text("1\n", encoding="utf-8")
        self.assertEqual(readme_mod.check_project(self.project()), [])


class LicenseTest(Fixture):
    """`[LIC1]` — GPLv2 in the file, the header and the package metadata."""

    def test_a_missing_license_file_is_a_finding(self) -> None:
        self.write_readme(self.document())
        (self.dir / "LICENSE").unlink()
        self.assertIn("LIC1", self.checks())
        self.assertIn("LICENSE is missing", self.messages())

    def test_a_gplv3_file_beside_a_gplv2_header_is_a_finding(self) -> None:
        self.write_readme(self.document())
        (self.dir / "LICENSE").write_text(
            "GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007\n", encoding="utf-8"
        )
        self.assertIn("LIC1", self.checks())
        self.assertIn("version 2", self.messages())

    def test_a_gplv3_header_is_a_finding(self) -> None:
        self.write_readme(self.document())
        (self.dir / "fixture.php").write_text(
            PLUGIN.replace("GPL-2.0-or-later", "GPL-3.0-or-later"), encoding="utf-8"
        )
        self.assertIn("LIC1", self.checks())
        self.assertIn("not GPLv2", self.messages())


class TableTest(Fixture):
    """`[ST5]` — every table has a header row and a separator row.

    Without the alignment row GitHub renders the pipes as a paragraph, so the
    table a writer meant is the text a reader gets.
    """

    def test_a_table_with_a_separator_row_is_silent(self) -> None:
        self.write_readme(self.document(extra="\n| a | b |\n|---|---|\n| 1 | 2 |\n"))
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_a_table_without_a_separator_row_is_a_finding(self) -> None:
        self.write_readme(self.document(extra="\n| a | b |\n| 1 | 2 |\n"))
        self.assertIn("ST5", self.checks())

    def test_a_lone_table_row_is_a_finding(self) -> None:
        self.write_readme(self.document(extra="\n| a | b |\n"))
        self.assertIn("ST5", self.checks())

    def test_a_pipe_inside_a_fence_is_not_a_table(self) -> None:
        # The generated Development block carries bash fences, and a line in one
        # of them is not markdown however it starts.
        self.write_readme(self.document(extra="\n```\n| not | a table |\n```\n"))
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_the_separator_row_may_carry_an_alignment(self) -> None:
        self.write_readme(
            self.document(extra="\n| a | b | c |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n")
        )
        self.assertEqual(readme_mod.check_project(self.project()), [])


class ImageTest(Fixture):
    """`[LK1]` — every relative image path resolves inside the project.

    An image the reader cannot load is worse than no image: a broken icon and
    the alt text stand where the project's icon was meant to be.
    """

    def resolving_image(self, extra: str) -> None:
        (self.dir / "assets").mkdir(exist_ok=True)
        (self.dir / "assets" / "icon-256x256.png").write_bytes(b"png")
        self.write_readme(self.document(extra=extra))

    def test_a_markdown_image_that_resolves_is_silent(self) -> None:
        self.resolving_image("\n![icon](assets/icon-256x256.png)\n")
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_an_html_image_that_resolves_is_silent(self) -> None:
        # `updatronix` centers its banner with `<img>`, so the check has to read
        # that spelling as well as the markdown one.
        self.resolving_image('\n<img src="assets/icon-256x256.png" alt="icon" />\n')
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_a_markdown_image_that_does_not_resolve_is_a_finding(self) -> None:
        self.resolving_image("\n![icon](assets/missing.png)\n")
        self.assertIn("LK1", self.checks())
        self.assertIn("assets/missing.png", self.messages())

    def test_an_html_image_that_does_not_resolve_is_a_finding(self) -> None:
        self.resolving_image('\n<img src="assets/gone.png" height="160" />\n')
        self.assertIn("LK1", self.checks())

    def test_an_image_at_a_url_is_not_checked(self) -> None:
        # A shields.io badge is an image with an absolute target: the network's
        # problem, and verification here is local.
        self.write_readme(
            self.document(badges="[![x](https://img.shields.io/badge/version-1.2.0-a)]"
                                 "(https://example.test/)")
        )
        self.assertEqual(readme_mod.check_project(self.project()), [])


class BoldLeadInTest(Fixture):
    """`[PR2]` — a features or docs bullet opens with a bold lead-in.

    The one prose rule that is a gate, because it is structural: a bullet that
    does not open with `**` is detectable without judging the sentence.
    """

    def test_a_features_bullet_with_a_bold_lead_in_is_silent(self) -> None:
        self.write_readme(
            self.document(extra="\n## Features\n\n- **Update Flow.** Chains edits.\n")
        )
        self.assertEqual(readme_mod.check_project(self.project()), [])

    def test_a_features_bullet_without_one_is_a_finding(self) -> None:
        self.write_readme(
            self.document(extra="\n## Features\n\n- Update Flow chains edits.\n")
        )
        self.assertIn("PR2", self.checks())

    def test_the_synonym_heading_is_the_same_block(self) -> None:
        self.write_readme(
            self.document(extra="\n## What it does\n\n- no lead-in here\n")
        )
        self.assertIn("PR2", self.checks())

    def test_a_docs_block_bullet_is_checked(self) -> None:
        self.write_readme(
            self.document(extra="\n## Documentation\n\n- see the handbook\n")
        )
        self.assertIn("PR2", self.checks())

    def test_a_subheading_does_not_close_the_block(self) -> None:
        # `updatronix-pro` lists its roadmap bullets under a `###` inside
        # Features; the block ends at the next H1 or H2, not at any heading.
        self.write_readme(
            self.document(
                extra="\n## Features\n\n### Roadmap\n\n- **One.** Done.\n"
                      "\n- no lead-in\n"
            )
        )
        self.assertIn("PR2", self.checks())

    def test_a_bullet_outside_those_blocks_is_not_checked(self) -> None:
        # `updatronix`'s table of contents is a bullet list of links. It is not a
        # features or docs block, and a link has no lead-in to be bold.
        self.write_readme(
            self.document(
                extra="\n## Table of Contents\n\n- [Features](#features)\n"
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
