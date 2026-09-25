"""Rendering engine: token substitution, managed blocks, structured merges.

Pure functions, no filesystem. Everything the generator writes goes through
here, so this is where correctness is worth the most.
"""

from __future__ import annotations

import json
import re
from typing import Any

TOKEN_RE = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")
BLOCK_START = "<!-- harness:start -->"
BLOCK_END = "<!-- harness:end -->"

# Headings that end a document's body. A README without a managed region gets
# one inserted before the earliest of these it has, so the section lands with
# the other reference material instead of after the colophon. Nothing depends
# on a project using any of them: with no match the block is appended, which is
# the only correct answer for a file that is prose all the way down.
BLOCK_ANCHORS = (
    "## Support",
    "## Contributing",
    "## License",
    "## Changelog",
)
_BLOCK_RE = re.compile(
    re.escape(BLOCK_START) + r".*?" + re.escape(BLOCK_END), re.DOTALL
)


class RenderError(Exception):
    """Raised when a template or target cannot be rendered safely."""


def render_tokens(template: str, facts: dict[str, Any]) -> str:
    """Substitute ``{{TOKEN}}`` placeholders from ``facts``.

    An unknown token is an error, never an empty string: a silently dropped
    placeholder produces a file that looks right and is not.
    """

    def _sub(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in facts:
            raise RenderError(f"unknown token {{{{{name}}}}} in template")
        return str(facts[name])

    return TOKEN_RE.sub(_sub, template)


def find_block(document: str) -> str | None:
    """Return the body between the harness markers, or ``None`` when absent."""
    match = _BLOCK_RE.search(document)
    return match.group(0) if match else None


def replace_block(document: str, block: str) -> str:
    """Insert or replace the one marked region in ``document``.

    Exactly one region per file: two regions make "which one wins" ambiguous,
    and ambiguity in a generator is a silent data-loss bug.
    """
    # A payload that carries its own markers turns the second sync into
    # corruption: the regex finds the marker *inside* the content and starts
    # replacing from there. It is a quiet failure and it compounds, so it is
    # refused up front rather than repaired.
    if BLOCK_START in block or BLOCK_END in block:
        raise RenderError(
            "the block payload contains harness markers; a template must not "
            "carry its own — refer to them in prose without the literal syntax"
        )

    has_start = BLOCK_START in document
    has_end = BLOCK_END in document
    if has_start != has_end:
        raise RenderError(
            "unbalanced harness markers: exactly one of start/end is present"
        )

    body = f"{BLOCK_START}\n{block.strip()}\n{BLOCK_END}"
    existing = _BLOCK_RE.findall(document)

    if has_start and not existing:
        raise RenderError("harness markers are present but out of order")

    if not existing:
        if document == "":
            return body + "\n"

        # Before the footer, when the file has one. Appending is right for a
        # document that is prose all the way down and wrong for one that ends
        # in a colophon: the managed section would land after "Support &
        # Contribution" and read as an afterthought. Matched at the start of a
        # line, because these words appear in prose far more often than they
        # appear as headings, and the earliest real heading is the one that
        # ends the body.
        positions = []
        for anchor in BLOCK_ANCHORS:
            match = re.search(rf"^{re.escape(anchor)}", document, re.MULTILINE)
            if match:
                positions.append(match.start())

        if positions:
            at = min(positions)
            head = document[:at].rstrip("\n") + "\n\n"
            return head + body + "\n\n" + document[at:]

        if document.endswith("\n\n"):
            separator = ""
        elif document.endswith("\n"):
            separator = "\n"
        else:
            separator = "\n\n"
        return document + separator + body + "\n"

    if len(existing) > 1:
        raise RenderError(f"expected one harness block, found {len(existing)}")

    return _BLOCK_RE.sub(lambda _m: body, document, count=1)


def detect_indent(document: str) -> str:
    """Infer the indentation of a JSON document so merges do not restyle it."""
    match = re.match(r"\{\r?\n([ \t]+)", document)
    return match.group(1) if match else "\t"


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in patch.items():
        current = out.get(key)
        if isinstance(value, dict) and isinstance(current, dict):
            out[key] = _deep_merge(current, value)
        else:
            out[key] = value
    return out


def _deep_contains(haystack: dict[str, Any], needle: dict[str, Any]) -> bool:
    for key, value in needle.items():
        if key not in haystack:
            return False
        current = haystack[key]
        if isinstance(value, dict) and isinstance(current, dict):
            if not _deep_contains(current, value):
                return False
        elif current != value:
            return False
    return True


def merge_json(document: str, patch: dict[str, Any]) -> str:
    """Deep-merge ``patch`` into a JSON object, preserving everything else.

    Existing key order is preserved and new keys are appended, so a synced file
    keeps a reviewable diff instead of a reshuffle.
    """
    if document.strip():
        try:
            data = json.loads(document)
        except json.JSONDecodeError as exc:
            raise RenderError(f"target is not valid JSON: {exc}") from exc
    else:
        data = {}

    if not isinstance(data, dict):
        raise RenderError("merge target must be a JSON object")

    merged = _deep_merge(data, patch)
    indent = detect_indent(document)
    trailing = "\n" if document.endswith("\n") or not document else ""
    return json.dumps(merged, indent=indent, ensure_ascii=False) + trailing


def json_contains(document: str, patch: dict[str, Any]) -> bool:
    """True when every key in ``patch`` is already present with that value."""
    if not document.strip():
        return False
    try:
        data = json.loads(document)
    except json.JSONDecodeError:
        return False
    if not isinstance(data, dict):
        return False
    return _deep_contains(data, patch)
