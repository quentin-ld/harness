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

# A **named** region: `<!-- harness:<name>:start -->` … `<!-- harness:<name>:end -->`.
# The default region stays unnamed so every marker already in a project keeps
# working; a name is added only where a second region has to share one file.
REGION_NAME_RE = re.compile(r"[a-z][a-z0-9-]*")

# Any harness marker, of either form. A payload carrying one is refused: the
# engine adds the markers, and a template that brings its own makes the region
# ambiguous on the second sync — a quiet failure that compounds instead of
# failing. `harness:start-notes` is deliberately not a marker: the name slot is
# only a marker when a second colon closes it.
_HARNESS_MARKER_RE = re.compile(
    r"<!--\s*harness:(?:[a-z][a-z0-9-]*:)?(?:start|end)\s*-->"
)

# The one top-level key a merge template may use for *instructions* rather than
# for content. It is consumed by the sync engine and never reaches a project
# file, which is why it is reserved: a project's own key with this name would be
# deleted on the next sync.
HARNESS_KEY = "x-harness"

# The removal path that names the document itself rather than an object inside
# it, for a key like `prettier` that sits at the top level.
ROOT = "."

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


def render_tokens_json(template: str, facts: dict[str, Any]) -> str:
    """Substitute placeholders into a template that is parsed as JSON next.

    A merge template is ``json.loads``-ed the moment it is rendered, so a fact
    rendered raw is JSON source, not a JSON value: a double quote in a
    shell-quoted command breaks the parse outright, and a backslash -- a
    ``printf`` sentence carrying ``\\n`` -- is read as an escape the fact never
    wrote. Escaping each value with ``json.dumps`` and stripping the quotes it
    adds is the exact inverse of the parse that follows, so what ``json.loads``
    hands the merge is the fact that was rendered, byte for byte.
    """

    def _sub(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in facts:
            raise RenderError(f"unknown token {{{{{name}}}}} in template")
        return json.dumps(str(facts[name]))[1:-1]

    return TOKEN_RE.sub(_sub, template)


def region_markers(name: str | None = None) -> tuple[str, str]:
    """The start and end marker of a region. ``None`` is the default region."""
    if name is None:
        return BLOCK_START, BLOCK_END
    if not REGION_NAME_RE.fullmatch(name):
        raise RenderError(f"invalid harness region name: {name!r}")
    return f"<!-- harness:{name}:start -->", f"<!-- harness:{name}:end -->"


def _region_pattern(name: str | None) -> re.Pattern[str]:
    start, end = region_markers(name)
    return re.compile(re.escape(start) + r".*?" + re.escape(end), re.DOTALL)


def find_region(document: str, name: str | None = None) -> str | None:
    """The marked region, markers included, or ``None`` when it is absent."""
    match = _region_pattern(name).search(document)
    return match.group(0) if match else None


def find_block(document: str) -> str | None:
    """Return the body between the harness markers, or ``None`` when absent."""
    return find_region(document)


def replace_block(document: str, block: str) -> str:
    """Insert or replace the default region in ``document``.

    Exactly one region per file: two make "which one wins" ambiguous, and
    ambiguity in a generator is a silent data-loss bug.
    """
    return _write_region(document, block, None, create=True)


def replace_region(document: str, name: str, block: str) -> str:
    """Replace a **named** region that is already in the document.

    Absent is an error, not an insert. Placement is a decision about the
    document rather than about the payload: the generator cannot tell whether a
    requirements table belongs under `## Compatibility` or under the hero, so a
    document without the region gets its markers placed once, by hand, from
    `docs/README-CONTRACT.md`. The default region is the one exception, and only
    because its position is defined -- before the colophon.
    """
    return _write_region(document, block, name, create=False)


def _write_region(
    document: str, block: str, name: str | None, *, create: bool
) -> str:
    start, end = region_markers(name)

    # A payload that carries its own markers turns the second sync into
    # corruption: the regex finds the marker *inside* the content and starts
    # replacing from there. It is a quiet failure and it compounds, so it is
    # refused up front rather than repaired.
    if _HARNESS_MARKER_RE.search(block):
        raise RenderError(
            "the block payload contains harness markers; a template must not "
            "carry its own — refer to them in prose without the literal syntax"
        )

    has_start = start in document
    has_end = end in document
    if has_start != has_end:
        raise RenderError(
            "unbalanced harness markers: exactly one of start/end is present"
        )

    body = f"{start}\n{block.strip()}\n{end}"
    pattern = _region_pattern(name)
    existing = pattern.findall(document)

    if has_start and not existing:
        raise RenderError("harness markers are present but out of order")

    if not existing:
        if not create:
            raise RenderError(
                f"no {name!r} region in the document; place its markers first"
            )
        return _insert_default(document, body)

    if len(existing) > 1:
        raise RenderError(f"expected one harness block, found {len(existing)}")

    return pattern.sub(lambda _m: body, document, count=1)


def _insert_default(document: str, body: str) -> str:
    """Where the default region lands when the document has none.

    Before the footer, when the file has one. Appending is right for a
    document that is prose all the way down and wrong for one that ends
    in a colophon: the managed section would land after "Support &
    Contribution" and read as an afterthought. Matched at the start of a
    line, because these words appear in prose far more often than they
    appear as headings, and the earliest real heading is the one that
    ends the body.
    """
    if document == "":
        return body + "\n"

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
    data = _as_object(document)
    merged = _deep_merge(data, patch)
    return _dump(merged, document)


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


def _as_object(document: str) -> dict[str, Any]:
    """The document as a JSON object, or ``{}`` when it is empty."""
    if not document.strip():
        return {}
    try:
        data = json.loads(document)
    except json.JSONDecodeError as exc:
        raise RenderError(f"target is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise RenderError("merge target must be a JSON object")
    return data


def _dump(data: dict[str, Any], document: str) -> str:
    """Re-render a merged document in the target's own indentation."""
    indent = detect_indent(document)
    trailing = "\n" if document.endswith("\n") or not document else ""
    return json.dumps(data, indent=indent, ensure_ascii=False) + trailing


def split_harness_directives(
    patch: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, list[str]]]:
    """Separate what a merge template writes from what it asks to be deleted.

    ``{ "scripts": {...}, "x-harness": { "remove": { "scripts": ["lint-js"] } } }``
    becomes the patch to merge, and ``{"scripts": ["lint-js"]}``. The reserved
    key never reaches the target file.

    A template that writes and deletes the same key is refused rather than
    resolved by ordering: it is a mistake in the template, and silently picking
    a winner is how the mistake reaches thirteen projects.
    """
    body = dict(patch)
    directives = body.pop(HARNESS_KEY, None)
    if directives is None:
        return body, {}
    if not isinstance(directives, dict):
        raise RenderError(f"{HARNESS_KEY} must be an object")

    unknown = sorted(set(directives) - {"remove"})
    if unknown:
        raise RenderError(
            f"unknown {HARNESS_KEY} directive(s): {', '.join(unknown)}"
        )

    declared = directives.get("remove", {})
    if not isinstance(declared, dict):
        raise RenderError(f"{HARNESS_KEY}.remove must be an object")

    remove: dict[str, list[str]] = {}
    for path, names in declared.items():
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise RenderError(
                f"{HARNESS_KEY}.remove.{path} must be a list of key names"
            )
        # `.` is the document itself, for a key that sits at the top level rather
        # than inside a named object — `prettier` is the one that mattered: it
        # names a package, and the merge no longer declares that package, so the
        # key has to go with it or Prettier resolves a config that is not there.
        written = body.get(path) if path != ROOT else body
        if isinstance(written, dict):
            both = sorted(set(names) & set(written))
            if both:
                raise RenderError(
                    f"{HARNESS_KEY}.remove.{path} and the merge both name "
                    f"{', '.join(both)}; a template cannot write and delete one key"
                )
        remove[str(path)] = list(names)
    return body, remove


def _node_for(data: dict[str, Any], path: str) -> dict[str, Any] | None:
    """The object a removal path names, or ``None``. `.` is the document."""
    node = data if path == ROOT else data.get(path)
    return node if isinstance(node, dict) else None


def outstanding_removals(document: str, remove: dict[str, list[str]]) -> list[str]:
    """Which declared deletions the document still needs. ``[]`` when none do."""
    if not remove or not document.strip():
        return []
    data = _as_object(document)
    still: list[str] = []
    for path in sorted(remove):
        node = _node_for(data, path)
        if node is None:
            continue
        still.extend(f"{path}.{name}" for name in remove[path] if name in node)
    return still


def remove_keys(document: str, remove: dict[str, list[str]]) -> tuple[str, list[str]]:
    """Delete exactly the named keys. Returns ``(text, deleted)``.

    Untouched when there is nothing to delete, so a merge that only writes does
    not reformat the file that was already right.
    """
    if not remove or not document.strip():
        return document, []
    data = _as_object(document)
    deleted: list[str] = []
    for path in sorted(remove):
        node = _node_for(data, path)
        if node is None:
            continue
        for name in remove[path]:
            if name in node:
                del node[name]
                deleted.append(f"{path}.{name}")
    if not deleted:
        return document, []
    return _dump(data, document), deleted
