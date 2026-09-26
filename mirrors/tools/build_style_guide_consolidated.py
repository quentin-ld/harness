#!/usr/bin/env python3
"""Rebuild ``mirrors/wordpress-documentation-style-guide-consolidated.md``.

Moved here out of `updatronix/.agents/scripts/` (DESIGN.md section 8), with its
input named rather than implied: the old script read a URL manifest out of a
project's `.agents/tasks/` file, and that file no longer exists anywhere on
disk, so the mirror could not be rebuilt at all. The manifest is
``mirrors/manifests/style-guide.urls`` now, next to the file it builds.

Every URL is WordPress.org, so every page has a Markdown export and no stub
path is needed. Stdlib only; `assemble()` is pure so the layout can be tested
without a network.
"""
from __future__ import annotations

import argparse
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from build_docs_library_consolidated import (
    extract_title_and_body,
    md_fetch_url,
    parse_manifest,
    slug_anchor,
)

MIRRORS = Path(__file__).resolve().parent.parent
MANIFEST = MIRRORS / "manifests" / "style-guide.urls"
OUT = MIRRORS / "wordpress-documentation-style-guide-consolidated.md"

USER_AGENT = (
    "wp-harness-style-guide/1.0 "
    "(local doc mirror; https://github.com/quentin-ld/wp-harness)"
)
SLEEP_SEC = 0.75

HEADING = "# WordPress Documentation Style Guide — consolidated Markdown"

WRAPPER = """This file aggregates **official** WordPress Documentation Style Guide
pages listed in `mirrors/manifests/style-guide.urls`. Each block is fetched as
Markdown via WordPress.org (`output_format=md`). **Canonical sources** are the
live URLs on each `**Source:**` line. For **PHPDoc/JSDoc tag rules and block
structure**, use [Inline Documentation Standards](https://developer.wordpress.org/coding-standards/inline-documentation-standards/)
(see each project's `.agents/docs/docs-library.md` → WordPress Coding
Standards). Regenerate with:

```bash
python3 mirrors/tools/build_style_guide_consolidated.py
```"""


def frontmatter(generated_at: str) -> str:
    return "\n".join(
        [
            "---",
            'title: "WordPress Documentation Style Guide (consolidated mirror)"',
            f"generated_at: {generated_at}",
            "source: make.wordpress.org/docs/style-guide + wordpress.org/documentation (WordPress Glossary)",
            "generator_note: mirrors/tools/build_style_guide_consolidated.py — urllib, upstream ?output_format=md",
            "copyright_notice: Convenience mirror for the fleet; canonical sources are the live URLs cited per section.",
            "---",
        ]
    )


def assemble(
    urls: list[str],
    fetched: dict[str, tuple[str, str]],
    generated_at: str,
) -> str:
    """The whole mirror. A URL that was not fetched gets a visible failure note."""
    sections: list[tuple[str, str, str, str]] = []
    for index, canonical in enumerate(urls):
        if canonical in fetched:
            title, body = fetched[canonical]
        else:
            title = canonical
            body = f"\n> **FETCH FAILED** ({generated_at[:10]}): `{canonical}`\n"
        sections.append((slug_anchor(title, canonical, index), title, canonical, body or ""))

    lines: list[str] = [
        frontmatter(generated_at),
        "",
        HEADING,
        "",
        WRAPPER,
        "",
        "## Table of contents",
        "",
    ]
    for anchor, display, canonical, _body in sections:
        lines.append(f"- [{display}](#{anchor}) — `{canonical}`")
    lines.extend(["", "---", ""])
    for anchor, display, canonical, body in sections:
        lines.extend(
            [
                f'<span id="{anchor}"></span>',
                f"## {display}",
                "",
                f"**Source:** {canonical}",
                "",
                body,
                "",
                "---",
                "",
            ]
        )
    return "\n".join(lines)


def parse_style_urls(text: str) -> list[str]:
    """The manifest, restricted to the hosts this mirror is allowed to hold.

    The consolidation is of `make.wordpress.org/docs/style-guide` and the
    WordPress glossary article, and the upstream Markdown export only exists
    for WordPress.org. A manifest that names anything else is a mistake worth
    reporting — `report_foreign` does — rather than a page worth stubbing.
    """
    return [
        url
        for url in parse_manifest(text)
        if urllib.parse.urlsplit(url).netloc.lower().endswith("wordpress.org")
    ]


def report_foreign(text: str, accepted: list[str]) -> list[str]:
    """Manifest URLs the build ignored, so the log can say so."""
    accepted_set = set(accepted)
    return [u for u in parse_manifest(text) if u not in accepted_set]


def fetch(url: str, ctx: ssl.SSLContext) -> tuple[str, str]:
    request = urllib.request.Request(md_fetch_url(url), headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120, context=ctx) as response:
        raw = response.read().decode("utf-8", errors="replace")
    if "Title:" not in raw[:800]:
        raise ValueError("response missing 'Title:' (not the Markdown export?)")
    return extract_title_and_body(raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)

    if not args.manifest.is_file():
        print(f"ERROR: no manifest at {args.manifest}", file=sys.stderr)
        return 1
    text = args.manifest.read_text(encoding="utf-8")
    urls = parse_style_urls(text)
    foreign = report_foreign(text, urls)
    for url in foreign:
        print(f"ignored (not a WordPress.org page): {url}", file=sys.stderr)
    if not urls:
        print(f"ERROR: {args.manifest} names no WordPress.org page", file=sys.stderr)
        return 1

    ctx = ssl.create_default_context()
    fetched: dict[str, tuple[str, str]] = {}
    for index, url in enumerate(urls, 1):
        try:
            fetched[url] = fetch(url, ctx)
            print(f"[{index}/{len(urls)}] {fetched[url][0][:60]}… ok")
        except urllib.error.HTTPError as exc:
            print(f"[{index}/{len(urls)}] {url[:70]}… HTTP {exc.code}")
        except Exception as exc:  # noqa: BLE001 — reported, not raised
            print(f"[{index}/{len(urls)}] {url[:70]}… {type(exc).__name__}: {exc}")
        time.sleep(SLEEP_SEC)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args.out.write_text(assemble(urls, fetched, generated_at), encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size // 1024} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
