"""README conformance: the facts a project announces, read back from its header.

A README states four things a project also declares in its plugin or theme
header — the WordPress floor, the WordPress version it was tested against, the
PHP floor, and the version it ships as — and so does `readme.txt`. Nothing
compared them. `docs/TEXT-TASKS.md` found the copies diverged (a README badge at
`1.1.5` while the plugin was `1.2.0`; five themes whose `readme.txt` declared a
PHP floor the code did not) and closed them **by hand**. This reads the
announcement back from the header, so the next one is a finding rather than a
review.

Two documents are in scope. `README.md` is the GitHub front page and the only
one the harness generates into; `readme.txt` is hand-written in every project
and is what WordPress.org parses. They must agree on facts without being
word-for-word copies.

This **reports** by default and exits 0: the fleet is mid-migration, nine
READMEs have no compatibility region yet on purpose, and a gate that fires on
every project before the work is finished is a gate people route around (ADR
0021). `--gate` turns a finding into a failure.

The check ids are the contract's (`docs/README-CONTRACT.md` section 12), which
marks each clause `enforced` or `specified`. Enforced here: `ST3`, `DR1`–`DR8`,
`LK2`. The rest are named in §12 with what blocks each one.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from harness import render as R
from harness.project import Project

README_NAME = "README.md"
README_TXT = "readme.txt"

# The region the generated compatibility facts live in.
COMPAT_REGION = "compat"

# A fact announced in the compatibility region. Rendered by
# `project._compat_rows`, so these patterns read the generator's own output.
_REGION_WP_MIN = re.compile(r"WordPress \*\*([0-9][0-9.]*)\+?\*\*")
_REGION_WP_TESTED = re.compile(r"tested up to \*\*([0-9][0-9.]*)\*\*")
_REGION_PHP_MIN = re.compile(r"PHP \*\*([0-9][0-9.]*)\+?\*\*")
_REGION_VERSION = re.compile(r"Version \*\*([^*]+?)\*\*")

# The same four facts as shields.io badges, which are hand-written markdown.
_BADGE_WP_REQUIRES = re.compile(r"badge/WordPress%20requires-([0-9][0-9.]*)")
_BADGE_WP_TESTED = re.compile(r"badge/WordPress%20tested-([0-9][0-9.]*)")
_BADGE_PHP = re.compile(r"badge/PHP-([0-9][0-9.]*)")
_BADGE_VERSION = re.compile(r"badge/version-([^-)\s]+)")

# The WordPress.org headers, one per line.
_TXT_STABLE = re.compile(r"^Stable tag:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_REQUIRES = re.compile(r"^Requires at least:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_TESTED = re.compile(r"^Tested up to:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_PHP = re.compile(r"^Requires PHP:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)

# A link with no target: `](` closed with nothing between. It renders as a link
# the reader can see and cannot follow, which is how one project's version badge
# pointed at nothing for its whole life.
_EMPTY_LINK = re.compile(r"\]\(\s*\)")


@dataclass(frozen=True)
class Finding:
    """One disagreement between an announcement and the header."""

    check: str
    message: str

    def __str__(self) -> str:
        return f"[{self.check}] {self.message}"


def _norm(value: str) -> str:
    """Compare versions, not spellings: `8.1+` and `8.1` are the same floor."""
    return value.strip().rstrip("+").strip()


def _announced(source: str, pattern: re.Pattern[str]) -> str | None:
    match = pattern.search(source)
    return match.group(1).strip() if match else None


def _compare(
    check: str, what: str, announced: str | None, header: str, where: str
) -> list[Finding]:
    """One announcement against one header fact, when both are present.

    Absent is not a finding: a project that states no `Tested up to` in its
    header has nothing to disagree with, and inventing a value for it is the
    failure this exists to prevent, not a repair.
    """
    if announced is None or not header:
        return []
    if _norm(announced) == _norm(header):
        return []
    return [
        Finding(
            check,
            f"{where} announces {what} {announced!r}; the header declares {header!r}",
        )
    ]


def check_project(project: Project) -> list[Finding]:
    """Every finding for one project. ``[]`` when it announces nothing wrong."""
    readme = project.root / README_NAME
    if not readme.is_file():
        return [Finding("ST3", f"{README_NAME} is missing")]

    text = readme.read_text(encoding="utf-8")
    findings: list[Finding] = []

    region = R.find_region(text, COMPAT_REGION)
    if region is None:
        # Not drift — the fleet is mid-migration and the markers are placed by
        # hand from the contract. Reported so the gap is visible, and kept apart
        # from the badges below, which are checked whether or not it exists.
        findings.append(
            Finding(
                "ST3",
                f"{README_NAME} has no '{COMPAT_REGION}' region; the announced "
                "requirements are hand-written or absent",
            )
        )
    else:
        findings += _compare(
            "DR1", "WordPress requires", _announced(region, _REGION_WP_MIN),
            project.wp_min, "the compatibility region",
        )
        findings += _compare(
            "DR2", "WordPress tested up to", _announced(region, _REGION_WP_TESTED),
            project.wp_tested, "the compatibility region",
        )
        findings += _compare(
            "DR3", "PHP requires", _announced(region, _REGION_PHP_MIN),
            project.php_min, "the compatibility region",
        )
        findings += _compare(
            "DR4", "version", _announced(region, _REGION_VERSION),
            project.version, "the compatibility region",
        )

    # The badges are hand-written markdown: the region cannot drift once synced,
    # but a badge is a number a person typed and left behind.
    findings += _compare(
        "DR6", "WordPress requires", _announced(text, _BADGE_WP_REQUIRES),
        project.wp_min, "a badge",
    )
    findings += _compare(
        "DR6", "WordPress tested up to", _announced(text, _BADGE_WP_TESTED),
        project.wp_tested, "a badge",
    )
    findings += _compare(
        "DR6", "PHP requires", _announced(text, _BADGE_PHP), project.php_min, "a badge"
    )
    findings += _compare(
        "DR5", "version", _announced(text, _BADGE_VERSION), project.version, "a badge"
    )

    findings += _readme_txt(project)

    # A link to nowhere. The badges are the population this was written for, and
    # `](` with nothing between is a defect wherever it appears.
    for match in _EMPTY_LINK.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        findings.append(
            Finding("LK2", f"README.md:{line} has a link with an empty target")
        )

    return findings


def _readme_txt(project: Project) -> list[Finding]:
    """`readme.txt` against the same header. Absent is not a finding."""
    path = project.root / README_TXT
    if not path.is_file():
        return []

    text = path.read_text(encoding="utf-8")
    findings: list[Finding] = []
    findings += _compare(
        "DR7", "the stable tag", _announced(text, _TXT_STABLE),
        project.version, README_TXT,
    )
    findings += _compare(
        "DR8", "WordPress requires", _announced(text, _TXT_REQUIRES),
        project.wp_min, README_TXT,
    )
    findings += _compare(
        "DR8", "WordPress tested up to", _announced(text, _TXT_TESTED),
        project.wp_tested, README_TXT,
    )
    findings += _compare(
        "DR8", "PHP requires", _announced(text, _TXT_PHP),
        project.php_min, README_TXT,
    )
    return findings


def check_fleet(projects: list[Project]) -> list[tuple[str, Finding]]:
    """Every finding, labelled with the slug it belongs to."""
    return [
        (project.slug, finding)
        for project in projects
        for finding in check_project(project)
    ]
