# mirrors/

Large upstream documentation mirrors, moved here out of the project repos
(`DESIGN.md` section 8).

These are **lookup-only**. An agent that opens a 2.2 MB mirror has destroyed its
own context, which is exactly why they are not in the projects any more.

```
mirrors/
  docs-library.md
      The WordPress.org handbook pages the fleet's `docs-library.md` files
      link to, fetched as Markdown. 2.2 MB. Every project keeps its curated
      half — the sections, the `### Key Resources` lists, the Agent Directives
      — and the page text lives here.
  wordpress-documentation-style-guide-consolidated.md
      The WordPress Documentation Style Guide and glossary, 1.0 MB.
  manifests/
      The URL lists the two rebuilders consume, one URL per line. This is the
      named input: the style guide's manifest used to live in a project's
      `.agents/tasks/` file, that file no longer exists anywhere on disk, and
      the mirror could not be rebuilt at all.
  tools/
      The two rebuilders, moved out of `updatronix/.agents/scripts/`. They run
      from a checkout and write the files above; `tests/test_docs.py` covers
      their parsing and assembly without a network.
```

## Look it up, never load it

```bash
./bin/harness docs find "nonce verification"        # ranked excerpts
./bin/harness docs find "theme.json" --limit 5 --json
```

Each result carries the `file:line` that proves where it came from, because an
excerpt without a reference cannot be checked. The command exits 1 when nothing
matched, so a script can tell a miss from an empty mirror.

## Rebuilding

```bash
python3 mirrors/tools/build_docs_library_consolidated.py
python3 mirrors/tools/build_style_guide_consolidated.py
```

Both are stdlib-only and both take `--manifest` and `--out`. A URL that could
not be fetched is written into the mirror as a visible `FETCH FAILED` section
rather than left out, so a short rebuild is never mistaken for a complete one.
A host with no Markdown export — GitHub, W3C, `web.dev` — gets a stub that says
so, because this does not scrape third-party HTML.

The mirrors are versioned. They are regenerable from upstream, but a lookup
service that changes under you is not a reference, and `git log` on a mirror is
how a stale claim is noticed.
