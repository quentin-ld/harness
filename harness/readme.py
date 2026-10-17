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
marks each clause `enforced` or `specified`. Enforced here: `ST3`, `ST5`,
`DR1`–`DR8`, `LK1`, `LK2`, `PR2`. The rest are named in §12 with what blocks
each one.

The structure, link and prose clauses are the same kind of question as the
drift ones — a fact about the file, read with no judgement — so they live here
rather than in a second pass: a table with no separator row, an image path that
resolves to nothing, and a bullet that does not open with a bold lead-in are
each a finding a reader would call a defect.
"""

from __future__ import annotations

import json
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
_BADGE_LICENSE = re.compile(r"badge/license-([^)\s]+)")
_BADGE_DOWNLOADS = re.compile(r"img\.shields\.io/wordpress/plugin/dt/")

# The WordPress.org headers, one per line.
_TXT_STABLE = re.compile(r"^Stable tag:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_REQUIRES = re.compile(r"^Requires at least:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_TESTED = re.compile(r"^Tested up to:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_PHP = re.compile(r"^Requires PHP:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)
_TXT_LICENSE = re.compile(r"^License:\s*(.+?)\s*$", re.MULTILINE | re.IGNORECASE)

# A link with no target: `](` closed with nothing between. It renders as a link
# the reader can see and cannot follow, which is how one project's version badge
# pointed at nothing for its whole life.
_EMPTY_LINK = re.compile(r"\]\(\s*\)")

# A GitHub table is a run of lines that start with a pipe, and the second line
# of the run is the separator row. A run of one line, or a second line that is
# not a separator, is a table the reader sees as text: the alignment row is what
# turns the pipes into cells (`[ST5]`).
_TABLE_ROW = re.compile(r"^\s*\|")
_TABLE_SEPARATOR = re.compile(r"^\s*\|[\s:|-]*\|?\s*$")
# A fenced code block: its lines are not markdown, however they start.
_FENCE = re.compile(r"^\s*(```|~~~)")

# The two anchors `[PR2]` reads: a features bullet and a documentation bullet.
# The headings are the contract's synonym set (§4), because a project may spell
# the block `## What it does` and still mean Features.
_PR_HEADINGS = ("## Features", "## What it does",
                "## Documentation", "## Docs", "## Documentation index")

# A bullet, with the text that follows the marker.
_BULLET = re.compile(r"^\s*[-*+] +(\S.*)$")

# An image the reader is asked to load, in the two spellings a README uses:
# markdown, and the `<img src=…>` HTML that centres a banner.
_MARKDOWN_IMAGE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)")
_HTML_IMAGE = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"']([^\"']+)[\"']", re.IGNORECASE)
# A target that is not a path inside the project: a scheme (`https:`), a
# protocol-relative or root-absolute URL, or a bare fragment.
_ABSOLUTE = re.compile(r"^(?:[a-z][a-z0-9+.\-]*:|//|/|#)", re.IGNORECASE)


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


def _line_of(text: str, index: int) -> int:
    """The 1-based line an offset falls on, so a finding can be opened."""
    return text.count("\n", 0, index) + 1


def _table_findings(text: str) -> list[Finding]:
    """`[ST5]` — every table has a header row and a separator row.

    A run of lines that start with a pipe is one table, and the second line of
    that run has to be the alignment row. Without it GitHub renders the pipes as
    a paragraph, so the table a writer meant is the text a reader gets. Lines
    inside a fenced code block are not tables however they start.
    """
    findings: list[Finding] = []
    lines = text.splitlines()
    index = 0
    fenced = False
    while index < len(lines):
        line = lines[index]
        if _FENCE.match(line):
            fenced = not fenced
            index += 1
            continue
        if fenced or not _TABLE_ROW.match(line):
            index += 1
            continue
        start = index
        while index < len(lines) and _TABLE_ROW.match(lines[index]):
            index += 1
        rows = lines[start:index]
        if len(rows) < 2:
            findings.append(
                Finding("ST5", f"{README_NAME}:{start + 1} is a table row with no "
                                "header and separator row above it")
            )
        elif not (
            _TABLE_SEPARATOR.match(rows[1]) and "-" in rows[1]
        ):
            findings.append(
                Finding("ST5", f"{README_NAME}:{start + 1} opens a table whose "
                                "second row is not a separator row")
            )
    return findings


def _image_findings(project: Project, text: str) -> list[Finding]:
    """`[LK1]` — every relative image path resolves inside the project.

    An image the reader cannot load is worse than no image: the alt text and a
    broken icon stand where the project's icon was meant to be. Absolute URLs
    are the network's problem and out of scope — verification here is local
    (`DESIGN.md` §4) — so only a path that means "inside this project" is
    resolved, against the project root the README lives in.
    """
    findings: list[Finding] = []
    for match in list(_MARKDOWN_IMAGE.finditer(text)) + list(
        _HTML_IMAGE.finditer(text)
    ):
        raw = match.group(1)
        if _ABSOLUTE.match(raw):
            continue
        path = raw.split("#", 1)[0].split("?", 1)[0]
        if not path or (project.root / path).exists():
            continue
        findings.append(
            Finding(
                "LK1",
                f"{README_NAME}:{_line_of(text, match.start())} references "
                f"{raw!r}, which is not in the project",
            )
        )
    return findings


def _prose_findings(text: str) -> list[Finding]:
    """`[PR2]` — a features or docs bullet opens with a bold lead-in.

    The one prose rule that is a gate (`docs/README-CONTRACT.md` §11), because
    it is structural: a bullet that does not open with `**` is detectable
    without judging the sentence. The block is found by its heading, from the
    contract's synonym set, and ends at the next heading the same size or
    larger — so a `###` inside the block does not close it.
    """
    findings: list[Finding] = []
    inside = False
    fenced = False
    for number, line in enumerate(text.splitlines(), start=1):
        if _FENCE.match(line):
            fenced = not fenced
            continue
        if fenced:
            continue
        if re.match(r"^#{1,2} ", line):
            inside = line.strip() in _PR_HEADINGS
            continue
        if not inside:
            continue
        match = _BULLET.match(line)
        if match and not match.group(1).startswith("**"):
            findings.append(
                Finding(
                    "PR2",
                    f"{README_NAME}:{number} opens a features or docs bullet "
                    f"without a bold lead-in: {line.strip()!r}",
                )
            )
    return findings


def _is_gpl2(value: str) -> bool:
    """Whether a licence declaration means GPL version 2 (or later)."""
    low = value.lower()
    if "gpl" not in low and "general public license" not in low:
        return False
    if re.search(r"(?:gpl[- ]?v?3|version\s*3|v3\b)", low):
        return False
    return bool(re.search(r"(?:gpl[- ]?v?2|version\s*2|v2\b|gpl-2)", low))


def _opening_findings(text: str) -> list[Finding]:
    """`[ST1]` and `[ST2]` — title, then banner, then the badge row.

    The README's first non-blank line is the project's H1. The first image is
    the banner, and the first shields.io line is the badge row; the row has to
    follow the banner directly, because a reader who scrolls past prose to find
    it is looking at a product page that starts in the middle.
    """
    findings: list[Finding] = []
    lines = text.splitlines()
    first = next(
        ((number, line) for number, line in enumerate(lines, start=1) if line.strip()),
        None,
    )
    if first is None or not re.match(r"^#\s+\S", first[1]):
        findings.append(
            Finding(
                "ST1",
                "README.md does not start with an H1 title"
                + (f" (first non-blank line {first[0]} is {first[1].strip()!r})" if first else ""),
            )
        )

    image_line = None
    badge_line = None
    for number, line in enumerate(lines, start=1):
        is_badge = "img.shields.io" in line
        if badge_line is None and is_badge:
            badge_line = number
        if image_line is None and not is_badge and (
            _MARKDOWN_IMAGE.search(line) or _HTML_IMAGE.search(line)
        ):
            image_line = number

    if image_line is None:
        findings.append(Finding("ST2", "README.md has no banner image"))
        return findings
    if badge_line is None:
        findings.append(Finding("ST2", "README.md has no badge row after its banner"))
        return findings
    if image_line > badge_line:
        findings.append(
            Finding("ST2", "README.md puts the badge row before its banner")
        )
        return findings

    between = lines[image_line:badge_line - 1]
    if any(
        line.strip() and not line.strip().startswith("<!--")
        for line in between
    ):
        findings.append(
            Finding(
                "ST2",
                f"README.md:{image_line} banner is not followed directly by the badge row",
            )
        )
    return findings


def _badge_findings(project: Project, text: str) -> list[Finding]:
    """`[ST6]` — the minimum badge row, and the public-plugin extras.

    Every project states the WordPress floor, the PHP floor, the shipped
    version and the licence. A plugin distributed through WordPress.org adds
    the tested version and the live downloads count. The row is hand-written
    (the contract keeps the licence badge out of the generated region), so the
    check reads it back rather than trusting it.
    """
    required: list[tuple[str, re.Pattern[str]]] = [
        ("WordPress requires", _BADGE_WP_REQUIRES),
        ("PHP", _BADGE_PHP),
        ("version", _BADGE_VERSION),
        ("license", _BADGE_LICENSE),
    ]
    if project.public:
        required += [
            ("WordPress tested", _BADGE_WP_TESTED),
            ("WordPress downloads", _BADGE_DOWNLOADS),
        ]
    return [
        Finding("ST6", f"README.md has no {name} badge")
        for name, pattern in required
        if pattern.search(text) is None
    ]


def _license_findings(project: Project) -> list[Finding]:
    """`[LIC1]` — GPLv2, in the file, the header and the package metadata."""
    findings: list[Finding] = []
    license_path = project.root / "LICENSE"
    if not license_path.is_file():
        findings.append(Finding("LIC1", "LICENSE is missing"))
    else:
        text = license_path.read_text(encoding="utf-8", errors="replace")
        if not (
            "GNU GENERAL PUBLIC LICENSE" in text.upper()
            and re.search(r"Version\s+2\b", text, re.IGNORECASE)
        ):
            findings.append(
                Finding("LIC1", "LICENSE does not carry the GNU GPL version 2 text")
            )

    if not project.license:
        findings.append(Finding("LIC1", "the plugin/theme header declares no License"))
    elif not _is_gpl2(project.license):
        findings.append(
            Finding(
                "LIC1",
                f"the header declares {project.license!r}, which is not GPLv2",
            )
        )

    declared = _announced(
        (project.root / README_TXT).read_text(encoding="utf-8", errors="replace")
        if (project.root / README_TXT).is_file()
        else "",
        _TXT_LICENSE,
    )
    if declared is not None and not _is_gpl2(declared):
        findings.append(
            Finding("LIC1", f"{README_TXT} declares {declared!r}, which is not GPLv2")
        )

    for name in ("composer.json", "package.json"):
        path = project.root / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        value = data.get("license") if isinstance(data, dict) else None
        if isinstance(value, str) and value and not _is_gpl2(value):
            findings.append(
                Finding("LIC1", f"{name} declares {value!r}, which is not GPLv2")
            )
    return findings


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

    # The opening shape and the licence: title, banner, badges; GPLv2 in the
    # file, the header and the package metadata.
    findings += _opening_findings(text)
    findings += _badge_findings(project, text)
    findings += _license_findings(project)

    # Structure, links and prose: the file read back against its own rules.
    findings += _table_findings(text)
    findings += _image_findings(project, text)
    findings += _prose_findings(text)

    # A link to nowhere. The badges are the population this was written for, and
    # `](` with nothing between is a defect wherever it appears.
    for match in _EMPTY_LINK.finditer(text):
        line = text.count("\n", 0, match.start()) + 1
        findings.append(
            Finding("LK2", f"README.md:{line} has a link with an empty target")
        )

    return findings


def _readme_txt(project: Project) -> list[Finding]:
    """`readme.txt` against the same header.

    Two clauses, and they differ in how they treat an absence. The comparison
    (`DR8`, and `DR7` where the tag is present) skips a field the file does not
    declare — a project that announces no WordPress floor has nothing to
    disagree with. The stable tag is the exception: `readme.txt` is the file
    WordPress.org parses and the tag is part of its header block, so a
    `readme.txt` without one is a gap rather than a silence. Reporting only what
    is present is what let the six themes' missing tag pass a check marked
    enforced.
    """
    path = project.root / README_TXT
    if not path.is_file():
        return [Finding("ST7", f"{README_TXT} is missing")]

    text = path.read_text(encoding="utf-8")
    findings: list[Finding] = []
    if _announced(text, _TXT_STABLE) is None:
        declared = f"; the header declares {project.version!r}" if project.version else ""
        findings.append(Finding("DR7", f"{README_TXT} declares no 'Stable tag'{declared}"))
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
