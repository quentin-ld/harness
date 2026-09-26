#!/usr/bin/env python3
"""Rebuild ``mirrors/docs-library.md`` — the WordPress handbook mirror.

Moved here out of `updatronix/.agents/scripts/` (DESIGN.md section 8): the
mirror is the fleet's, not one project's, so the generator that builds it lives
with the mirror instead of inside a project that happens to cite it.

Input is ``mirrors/manifests/docs-library.urls``, one URL per line. Each
WordPress.org family URL is fetched as Markdown via ``?output_format=md`` and
written under its own heading; every other host becomes a stub, because this
does not scrape third-party HTML.

The file it writes is looked up, never loaded — `../bin/harness docs find
"<query>"` reads it and returns line references. Nothing else may depend on its
bytes.

Stdlib only. `assemble()` is pure so the layout can be tested without a network;
only `main()` fetches.
"""
from __future__ import annotations

import argparse
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

MIRRORS = Path(__file__).resolve().parent.parent
MANIFEST = MIRRORS / "manifests" / "docs-library.urls"
OUT = MIRRORS / "docs-library.md"

MARKER_START = "<!-- harness:handbook-mirror:start -->"
MARKER_END = "<!-- harness:handbook-mirror:end -->"

USER_AGENT = (
    "wp-harness-docs-library/1.0 "
    "(local doc mirror; https://github.com/quentin-ld/wp-harness)"
)
SLEEP_SEC = 0.75

FRONT = """# WordPress handbook mirror

The generated appendix of the fleet's `docs-library.md`, moved out of the
projects and into the generator — `DESIGN.md` section 8. It is **looked up,
never loaded**: an agent that opens a 2.2 MB mirror has destroyed its own
context, which is why it is not in the projects any more.

```bash
./bin/harness docs find "<query>"     # ranked excerpts with line references
```

Every project keeps the part it wrote — the sections, the `### Key Resources`
lists, the Agent Directives — and this file holds the page text those links
point at. Rebuild it with `mirrors/tools/build_docs_library_consolidated.py`,
whose input is `mirrors/manifests/docs-library.urls`.
"""

#: Hosts whose HTML this does not scrape. A stub names the URL and says so,
#: which is more useful than a section that looks empty because it was skipped.
_SKIP_NETLOCS = frozenset(
    {
        "github.com",
        "www.w3.org",
        "w3.org",
        "web.dev",
        "php.net",
        "phpunit.de",
        "playwright.dev",
        "docs.google.com",
    }
)

_WORDPRESS_NETLOCS = frozenset(
    {"developer.wordpress.org", "make.wordpress.org", "wordpress.org"}
)


def normalize_url(raw: str) -> str:
    """Strip the punctuation a link collects, and any fragment.

    A URL reaches here from a Markdown link, from a manifest line, or from a
    parenthesised citation, and each leaves its own debris: `[x](url)`, `<url>`,
    a trailing full stop, a `#section` that the canonical page does not have.
    """
    cleaned = raw.strip().strip("<([").strip().rstrip(">").rstrip(").,;\"'")
    parts = urllib.parse.urlsplit(cleaned)
    if parts.scheme not in ("http", "https"):
        return cleaned
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc, parts.path, parts.query, "")
    )


def netloc_key(netloc: str) -> str:
    host = netloc.lower()
    return host[4:] if host.startswith("www.") else host


def fetch_mode(url: str) -> str:
    """``wordpress_md`` for a host with a Markdown export, else ``external_stub``."""
    host = netloc_key(urllib.parse.urlsplit(url).netloc)
    if host in _SKIP_NETLOCS:
        return "external_stub"
    if host in _WORDPRESS_NETLOCS:
        return "wordpress_md"
    return "external_stub"


def parse_manifest(text: str) -> list[str]:
    """URLs from a manifest file: one per line, ``#`` starts a comment."""
    found: list[str] = []
    seen: set[str] = set()
    for raw in text.splitlines():
        # A `#` ends the line: it is a comment, and any fragment it introduced
        # is stripped by `normalize_url` anyway.
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        url = normalize_url(line)
        if not url.startswith("https://") or url in seen:
            continue
        seen.add(url)
        found.append(url)
    return found


def md_fetch_url(canonical: str) -> str:
    base = canonical.rstrip("/")
    return f"{base}{'&' if '?' in base else '?'}output_format=md"


def slug_anchor(title: str, url: str, index: int) -> str:
    tail = urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-1] or "page"
    slug = re.sub(r"[^a-z0-9]+", "-", f"{title}-{tail}-{index}".lower()).strip("-")
    return slug[:120] or f"section-{index}"


def extract_title_and_body(raw: str) -> tuple[str, str]:
    """The page title, and the article with the WordPress chrome cut off."""
    title = "Untitled"
    for line in raw.splitlines():
        if line.startswith("Title:"):
            title = line.split(":", 1)[1].strip()
            break
    body = raw.split("\n---\n", 1)[1] if "\n---\n" in raw else raw
    for marker in ("\n## Was this article helpful?", "\nFirst published\n", "\nEdit article\n"):
        if marker in body:
            body = body.split(marker)[0]
    return title, body.strip()


def assemble(
    urls: list[str],
    fetched: dict[str, tuple[str, str]],
    generated_at: str,
) -> str:
    """The whole mirror, from the URL list and whatever was fetched.

    ``fetched`` maps a URL to ``(title, body)``. A URL that is not in it — a
    stub host, or a fetch that failed — gets a section that says which it was,
    so a rebuild that could not reach a page is visible in the file rather than
    silently short.
    """
    sections: list[tuple[str, str, str, str, str]] = []
    for index, canonical in enumerate(urls):
        mode = fetch_mode(canonical)
        if mode == "external_stub":
            title = f"(external) {urllib.parse.urlsplit(canonical).path or canonical}"
            body = (
                "\n> **External URL (not mirrored here).** Open in browser — this "
                "project does not scrape third-party HTML.\n"
            )
            sections.append((slug_anchor("external", canonical, index), title, canonical, mode, body))
            continue
        if canonical in fetched:
            title, body = fetched[canonical]
            sections.append((slug_anchor(title, canonical, index), title, canonical, mode, body or ""))
        else:
            failed = (
                f"\n> **FETCH FAILED** ({generated_at[:10]}): `{canonical}`\n"
            )
            sections.append((slug_anchor(canonical, canonical, index), canonical, canonical, mode, failed))

    lines: list[str] = [
        FRONT.rstrip(),
        "",
        MARKER_START,
        "",
        f"## Appendix: WordPress handbook sources (generated {generated_at})",
        "",
        "This section is **machine-generated**. Do not edit it by hand — rebuild it with:",
        "",
        "```bash",
        "python3 mirrors/tools/build_docs_library_consolidated.py",
        "```",
        "",
        "- **WordPress.org family** URLs are fetched as Markdown via `?output_format=md`.",
        "- **Other hosts** (GitHub, W3C, `web.dev`, …) appear as **stubs** only.",
        "",
        "Each project keeps its own **curated tables, Agent Directives and project",
        "pointers** in `.agents/docs/docs-library.md`; only the fetched page text lives",
        "here.",
        "",
        "### Mirror table of contents",
        "",
    ]
    for anchor, display, canonical, _mode, _body in sections:
        lines.append(f"- [{display}](#{anchor}) — `{canonical}`")
    lines.extend(["", "---", ""])
    for anchor, display, canonical, mode, body in sections:
        lines.extend(
            [
                f'<span id="{anchor}"></span>',
                f"### {display}",
                "",
                f"**Source:** {canonical}",
            ]
        )
        if mode == "external_stub":
            lines.extend(["", f"**Mirror:** stub only (`{mode}`)."])
        lines.extend(["", body, "", "---", ""])
    lines.extend([MARKER_END, ""])
    return "\n".join(lines)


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
    urls = parse_manifest(args.manifest.read_text(encoding="utf-8"))
    if not urls:
        print(f"ERROR: {args.manifest} names no URL", file=sys.stderr)
        return 1

    ctx = ssl.create_default_context()
    fetched: dict[str, tuple[str, str]] = {}
    for index, url in enumerate(urls, 1):
        if fetch_mode(url) != "wordpress_md":
            print(f"[{index}/{len(urls)}] {url[:70]}… stub")
            continue
        try:
            fetched[url] = fetch(url, ctx)
            print(f"[{index}/{len(urls)}] {fetched[url][0][:60]}… ok")
        except urllib.error.HTTPError as exc:
            print(f"[{index}/{len(urls)}] {url[:70]}… HTTP {exc.code}")
        except Exception as exc:  # noqa: BLE001 — reported, not raised: a rebuild
            print(f"[{index}/{len(urls)}] {url[:70]}… {type(exc).__name__}: {exc}")
        time.sleep(SLEEP_SEC)

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    args.out.write_text(assemble(urls, fetched, generated_at), encoding="utf-8")
    print(f"wrote {args.out} ({args.out.stat().st_size // 1024} KiB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
