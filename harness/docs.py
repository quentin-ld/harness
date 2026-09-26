"""Look up excerpts in the documentation mirrors.

``DESIGN.md`` section 8 keeps the large upstream documentation mirrors out of the
projects, under ``mirrors/``, and fixes how they are reached:

    Access is by lookup, never by load: ``harness docs find "<query>"`` returns
    ranked excerpts with line references. An agent that opens a 2 MB mirror has
    destroyed its own context.

So this module reads the mirrors, ranks the lines a query matches, and returns
the handful that answer it — each carrying the ``file:line`` that proves where
it came from, because an excerpt without a reference cannot be checked.

It is a lookup, not a search engine. There is no index file to go stale, no
stemming, and no ranking that cannot be explained: a line is a candidate when
every term is in it, and a candidate scores higher for carrying the query as a
phrase, for being a heading, and for carrying the terms more than once.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

MIRRORS_DIR = Path(__file__).resolve().parent.parent / "mirrors"

#: What a query's term is made of. Anything else is a separator, so
#: ``docs find "theme.json"`` looks for the two terms rather than for a literal
#: with a dot in it.
TERM_RE = re.compile(r"[A-Za-z0-9_]+")

PHRASE_BONUS = 1000
HEADING_BONUS = 120
PER_OCCURRENCE = 10

#: Excerpts this close together in one file are one hit, not two: a match in a
#: heading and a match in the paragraph under it are the same answer.
MERGE_DISTANCE = 6


@dataclass(frozen=True)
class Excerpt:
    """One ranked hit. ``line`` is 1-based and points inside ``text``."""

    path: str
    line: int
    text: str
    score: int

    @property
    def label(self) -> str:
        return f"{self.path}:{self.line}"


def terms(query: str) -> list[str]:
    return TERM_RE.findall(query.lower())


def mirror_files(root: Path | None = None) -> list[Path]:
    """Every markdown file under ``mirrors/``, in a stable order."""
    base = root or MIRRORS_DIR
    if not base.is_dir():
        return []
    return sorted(p for p in base.rglob("*.md") if p.is_file())


def _score(line: str, query: str, parts: list[str]) -> int:
    lowered = line.lower()
    if not all(part in lowered for part in parts):
        return 0
    score = sum(lowered.count(part) for part in parts) * PER_OCCURRENCE
    if query.lower() in lowered:
        score += PHRASE_BONUS
    if line.lstrip().startswith("#"):
        score += HEADING_BONUS
    return score


def _excerpt(lines: list[str], index: int, context: int) -> str:
    start = max(0, index - context)
    end = min(len(lines), index + context + 1)
    return "\n".join(lines[start:end]).strip("\n")


def _relative(path: Path, base: Path) -> str:
    """A reference a reader can act on: ``mirrors/docs-library.md:1234``.

    Prefixed with the mirror directory's own name, so the label is the same
    whether the caller passed the default ``mirrors/`` or a fixture root.
    """
    return f"{base.name}/{path.relative_to(base)}"


def find(
    query: str,
    *,
    root: Path | None = None,
    limit: int = 10,
    context: int = 1,
) -> list[Excerpt]:
    """Ranked excerpts for ``query``, best first.

    A line is a candidate when every term is in it. When nothing carries all of
    them — a phrase that spans two sentences, two terms from different sections
    — the search falls back to lines carrying any term, so a query that is
    merely wrong is told so by a weak result rather than by an empty one.
    """
    parts = terms(query)
    if not parts:
        return []

    base = root or MIRRORS_DIR
    best: list[Excerpt] = []
    for path in mirror_files(base):
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        hits = [
            (score, number)
            for number, line in enumerate(lines, 1)
            if (score := _score(line, query, parts))
        ]
        if not hits:
            hits = [
                (sum(line.lower().count(p) for p in parts), number)
                for number, line in enumerate(lines, 1)
                if any(p in line.lower() for p in parts)
            ]
        if not hits:
            continue

        # Merge neighbouring hits, keeping the best line of the run as the
        # reference and the run's highest score as the excerpt's. An entry is
        # `[best score, best line, last line]`.
        merged: list[list[int]] = []
        for score, number in sorted(hits, key=lambda item: item[1]):
            if merged and number - merged[-1][2] <= MERGE_DISTANCE:
                merged[-1][2] = number
                if score > merged[-1][0]:
                    merged[-1][0], merged[-1][1] = score, number
            else:
                merged.append([score, number, number])

        for score, number, _last in merged:
            best.append(
                Excerpt(
                    path=_relative(path, base),
                    line=number,
                    text=_excerpt(lines, number - 1, max(context, 0)),
                    score=score,
                )
            )

    best.sort(key=lambda e: (-e.score, e.path, e.line))
    return best[: max(limit, 1)]
