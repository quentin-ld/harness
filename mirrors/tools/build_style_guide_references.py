#!/usr/bin/env python3
"""Cut the style-guide mirror into the `writing` skill's references.

Four fleet skills name the WordPress Documentation Style Guide as their standard
and not one rule from it is reachable from a project. That is the variance bug
`documentation` itself describes: a must-have target behind a pointer that holds
nothing. The guide is 417 KB of rules and the dictionary another 420 KB, so it
cannot be inlined into a skill — it has to become files the skill opens on
demand, which is what this tool cuts.

Two rules decide the cut:

- **A page's URL decides which file it lands in, never its position.** The
  mirror is assembled from a manifest and rebuilt from upstream: page order is
  not a fact about a page, and the next rebuild may reorder it. Each
  `**Source:**` line carries the canonical URL, and its path names the category.
- **A page that matches no category is an error, not a drop.** A rebuild that
  quietly produced six files where the guide has a seventh must not look
  complete — the same rule `mirrors/README.md` states for a page that failed to
  fetch.

The export's chrome goes as it is cut: the `## In this article` block, the
`[↑ Back to top]` links, the `<span id=…>` anchors, the tag characters
(U+E0001/U+E007F) it wraps round a heading's link text, and the U+2060 the
dictionary uses to force two entries into sort order. Each `**Source:**` line
survives, so any rule can still be traced to the live page it came from.

Stdlib only, `--mirror` and `--out`, no network. Two runs are byte-identical.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

MIRRORS = Path(__file__).resolve().parent.parent
MIRROR = MIRRORS / "wordpress-documentation-style-guide-consolidated.md"
OUT = MIRRORS.parent / "sources" / "skills" / "writing" / "references"

# The guide's six rule categories: the first path segment under `/style-guide/`,
# and the file and title each becomes. Six files is a routing table; the
# seventy-odd pages behind them are not.
CATEGORIES: dict[str, tuple[str, str]] = {
    "general-guidelines": ("general-guidelines.md", "General guidelines"),
    "language-grammar": ("language-and-grammar.md", "Language and grammar"),
    "punctuation": ("punctuation.md", "Punctuation"),
    "formatting": ("formatting.md", "Formatting"),
    "linking": ("linking.md", "Linking"),
    "developer-content": ("developer-content.md", "Developer content"),
}

# The seventh group is the usage dictionary: the same guide's material, a
# different job, and the part a writer reaches for mid-sentence. Split per first
# letter, so a spelling lookup loads one small file instead of 420 KB.
WORD_LIST = "word-list"
WORD_LIST_TITLE = "Word list and usage dictionary"
WORD_LIST_INDEX = "index.md"

# Pages the mirror holds that are not rules, each named with why. The exclusion
# is a decision written down rather than a page that quietly disappeared:
# `reference_for` raises for anything else.
NOT_RULES: dict[str, str] = {
    "https://make.wordpress.org/docs/style-guide/": "the guide's landing page",
    "https://make.wordpress.org/docs/style-guide/welcome/changelog/": (
        "the guide's own changelog"
    ),
    "https://make.wordpress.org/docs/style-guide/welcome/highlights/": (
        "a synopsis of the rules, which are cut in full here"
    ),
    "https://wordpress.org/documentation/article/wordpress-glossary/": (
        "the WordPress Glossary, not a writing rule"
    ),
}

# One page of the consolidated mirror: the anchor, the display title, and the
# `**Source:**` line that names the canonical URL.
PAGE_RE = re.compile(
    r'<span id="(?P<anchor>[^"]+)"></span>\n'
    r"## (?P<display>[^\n]+)\n\n"
    r"\*\*Source:\*\* (?P<url>\S+)\n"
)

# Invisible characters the Markdown export carries. The tag pair wraps a
# heading's link text; U+2060 appears four times in the dictionary, where it
# forces `leave out` and `override` into sort order ahead of their neighbours.
# A no-break space is deliberately absent from this class: the guide has a rule
# about it, and stripping one would corrupt the rule's own example.
INVISIBLE = re.compile(
    "[\u2060\ufeff\u200b\u200c\u200d\U000E0000-\U000E007F]"
)

HEADING_LINK_RE = re.compile(
    r"^(?P<hashes>#{1,6})\s+\[(?P<text>[^\]]+)\]\((?P<link>[^)\s]+)\)\s*$"
)
BACK_TO_TOP_RE = re.compile(r"^\[[^\]]*Back to top[^\]]*\]\([^)]*\)\s*$")
IN_THIS_ARTICLE = "In this article"


class BuildError(Exception):
    """The mirror cannot be cut into the reference set."""


class UnmappedPage(BuildError):
    """A page in the mirror that no reference file claims."""


def reference_for(url: str) -> str | None:
    """The reference file a page belongs in, or ``None`` if it is not a rule.

    The URL path is the only input. A page is a rule because of where it sits in
    the guide, and it sits there in the manifest — not because of where the
    export happened to place it.
    """
    if url in NOT_RULES:
        return None

    parts = [part for part in urlsplit(url).path.split("/") if part]
    if "style-guide" not in parts:
        raise UnmappedPage(f"{url} is not a style-guide page")

    tail = parts[parts.index("style-guide") + 1 :]
    if not tail:
        raise UnmappedPage(f"{url} is the guide root, which no reference claims")

    head = tail[0]
    if head in CATEGORIES:
        return CATEGORIES[head][0]
    if head == WORD_LIST:
        leaf = WORD_LIST_INDEX if len(tail) == 1 else f"{tail[1]}.md"
        return f"{WORD_LIST}/{leaf}"
    raise UnmappedPage(f"{url} matches no guide category")


def file_title(reference: str) -> str:
    """What a reference file calls itself, from the path alone."""
    for name, title in CATEGORIES.values():
        if name == reference:
            return title
    leaf = Path(reference).stem
    if leaf == Path(WORD_LIST_INDEX).stem:
        return WORD_LIST_TITLE
    return f"{WORD_LIST_TITLE}: {leaf.capitalize()}"


def file_header(reference: str) -> str:
    return (
        f"# WordPress Documentation Style Guide — {file_title(reference)}\n"
        "\n"
        "Cut from `mirrors/wordpress-documentation-style-guide-consolidated.md` by\n"
        "`mirrors/tools/build_style_guide_references.py`. Each page below keeps the\n"
        "live URL it came from on its `**Source:**` line; the canonical text is\n"
        "upstream. This file is generated — fix the mirror or the tool, not the file.\n"
    )


def split_pages(text: str) -> list[tuple[str, str]]:
    """Every page in the mirror, as ``(url, body)``, in mirror order."""
    matches = list(PAGE_RE.finditer(text))
    pages: list[tuple[str, str]] = []
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        pages.append((match.group("url"), text[match.end() : end]))
    return pages


def clean(body: str) -> str:
    """One page's body with the export's chrome removed."""
    text = INVISIBLE.sub("", body).rstrip()
    # Every page in the mirror ends with the `---` the assembler puts between
    # them. That is the mirror's separator, not the page's content.
    if text.endswith("---"):
        text = text[: -3].rstrip()

    lines = _drop_in_this_article(text.split("\n"))
    lines = [
        line.rstrip() for line in lines if not BACK_TO_TOP_RE.match(line.strip())
    ]
    lines = [_unwrap_heading_link(line) for line in lines]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    return text.strip("\n")


def _drop_in_this_article(lines: list[str]) -> list[str]:
    """Drop the `## In this article` heading and the link list under it."""
    kept: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.startswith("#") and line.lstrip("#").strip() == IN_THIS_ARTICLE:
            index += 1
            while index < len(lines) and (
                not lines[index].strip() or lines[index].lstrip().startswith("* ")
            ):
                index += 1
            continue
        kept.append(line)
        index += 1
    return kept


def _unwrap_heading_link(line: str) -> str:
    """`## [Title](url)` is an export artefact: a heading is just its title."""
    match = HEADING_LINK_RE.match(line)
    if not match:
        return line
    return f"{match.group('hashes')} {match.group('text')}"


def assemble(pages: list[tuple[str, str]]) -> dict[str, str]:
    """Every reference file, as ``{relative path: text}``.

    A page whose URL names no category raises rather than being skipped, and a
    category with no page at all raises too: both are the same failure — a
    reference set that is short and looks whole.
    """
    grouped: dict[str, list[str]] = {}
    for url, body in pages:
        reference = reference_for(url)
        if reference is None:
            continue
        grouped.setdefault(reference, []).append(f"**Source:** {url}\n\n{clean(body)}")

    missing = sorted(name for name, _ in CATEGORIES.values() if name not in grouped)
    if missing:
        raise BuildError("no page mapped to: " + ", ".join(missing))

    return {
        reference: "\n\n---\n\n".join(
            [file_header(reference).rstrip("\n")] + grouped[reference]
        )
        + "\n"
        for reference in sorted(grouped)
    }


def empty_pages(pages: list[tuple[str, str]]) -> list[str]:
    """Rule pages whose body is empty in the mirror, so the log can say so.

    The mirror holds pages the export rendered with nothing in them. A cut that
    shipped one silently would look like a rule that says nothing; naming it
    makes a mirror defect visible instead of invisible. It is a report, not an
    error: the page is where it belongs, and the repair is a re-fetch.
    """
    return [
        url for url, body in pages if reference_for(url) is not None and not clean(body)
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mirror", type=Path, default=MIRROR)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    if not args.mirror.is_file():
        print(f"ERROR: no mirror at {args.mirror}", file=sys.stderr)
        return 1

    pages = split_pages(args.mirror.read_text(encoding="utf-8"))
    if not pages:
        print(
            f"ERROR: {args.mirror} holds no page — is it the consolidated mirror?",
            file=sys.stderr,
        )
        return 1

    try:
        output = assemble(pages)
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    for url in empty_pages(pages):
        print(f"warning: {url} has no body in the mirror", file=sys.stderr)

    held = {url for url, _ in pages}
    for url in sorted(held & set(NOT_RULES)):
        print(f"not a rule, not cut: {url} — {NOT_RULES[url]}")

    for reference in sorted(output):
        path = args.out / reference
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output[reference], encoding="utf-8")
        print(f"wrote {path} ({len(output[reference]) // 1024} KiB)")

    print(f"{len(pages)} page(s) in, {len(output)} reference(s) out")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
