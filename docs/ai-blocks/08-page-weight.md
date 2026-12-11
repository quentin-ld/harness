# The rendered page weight — the budget's delivery half

The fleet's page budget is on the books: `inline-budget` sums
`assets/blocks/*.css` against the ~40 KB line core inlines before it
externalizes. That check reads the **build**. This one reads the
**delivery**:

```bash
bin/harness perf https://example.com/   # named URLs
bin/harness perf                        # .config/site-urls.txt
```

Per URL, the report gives:

- **the HTML bytes** the URL answered with;
- **the inline CSS** — bytes, `<style>` block count, and the share of the
  ~40 KB inline line (the same line `inline-budget` reads at build time;
  the pair is the honesty: build and delivery, each named for what it
  reads);
- **the linked stylesheets**, each fetched and weighed, the unfetchable
  ones named;
- **the script count**, inline and external — the row the zero-JS default
  answers to on every report.

URLs come from the arguments or `.config/site-urls.txt` — the
project-owned page list the visual gate reads, because the pages that
matter are one question, asked in pixels and in weight.

## What it is not

It is a report, never a failure: weight crossing the line triggers the
designed fallback (core externalizes the CSS), which is a trade, not a
defect — a weight check that blocks is a lint gate wearing a budget's
name, the same sentence the contrast report and the build-side budget
live by. It never enters a hook (asserted by test); it joins `contrast`
and `roundtrip` in the on-demand tier. And it measures delivered bytes,
not computed layout: no browser is involved, so a plugin project without
one still gets its answer.
