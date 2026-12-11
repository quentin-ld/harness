# ADR 0057 — the rendered page weight: the budget's delivery half, as a report

Status: accepted
Relates to: `sources/common/runtime/bin__check-page-weight.php`; `sources/common/runtime/bin__harness` (`cmd_perf`); `tests/test_page_weight.py`; `tests/test_runtime.py`; `docs/ai-blocks/08-page-weight.md`; ADR 0041 (inline-budget), ADR 0056 (renames the page list), DESIGN.md section 4

## Context

The fleet has a page budget on the books: the `inline-budget` check (ADR
0041) sums `assets/blocks/*.css` against the ~40 KB line core inlines
before it externalizes. It reads the build. What nobody reads is the
delivery: the HTML the URL answers with, the inline `<style>` bytes
actually shipped, the linked stylesheets' real weight, and the script
count — the row the zero-JS default answers to. A theme can pass its
build-side budget and still deliver a page whose inline CSS doubled through
a plugin's wp_add_inline_style, or carry eight scripts nobody counted,
and every gate would stay green because none of them fetches a page.

The second fact is placement. Weight is not a defect: crossing the line
triggers the designed fallback (core externalizes the CSS), which is a
trade, not a failure. A weight check that blocks is a lint gate wearing a
budget's name — the exact sentence the contrast report and the
inline-budget check already live by. So this is a report, on demand, like
its siblings.

The third fact is a rename ADR 0056 left behind: the visual gate shipped
`.config/visual-urls.txt`, and the page-weight report wants the same list
— the pages that matter are one question. The file becomes
`.config/site-urls.txt`, read by both, and 0056's first printing is amended
by this ADR's rename rather than by a second file that would drift from
the first.

## Decision

**`bin/harness perf [urls…]` reports what the delivered page weighs. A
report, never a failure; on demand, never a hook.**

A pure-PHP checker (curl when the machine carries it, streams otherwise,
redirects followed, timeouts on both) that for each URL reports:

- the HTML bytes delivered;
- the inline CSS bytes, in how many `<style>` blocks, as a share of the
  ~40 KB inline line (the same line `inline-budget` reads at build time —
  the pair is the honesty: one reads the build, the other the delivery);
- the linked stylesheets, each fetched and weighed, with the ones that
  could not be fetched named;
- the script count, inline and external — the zero-JS default answers to
  this row on every report.

URLs come from the arguments or from `.config/site-urls.txt`, the
project-owned page list the visual gate reads; a project with neither gets
a sentence on stderr and exit 0, because "nothing to weigh" is not a
failure either.

## Consequences

- `sync` writes one more owned file (`bin/check-page-weight.php`), and the
  source count moves to forty; the MANIFEST and the site skill move with
  it, as always.
- ADR 0056's `.config/visual-urls.txt` is renamed `.config/site-urls.txt`
  by this ADR: the visual gate, its tests and its documentation read the
  new name, and a project that already wrote the old file renames one line
  of one project-owned file.
- The report runs in the project's container (it is an HTTP fetch and a
  DOM parse — both portable), unlike the visual gate's host-side browser.
- No hook calls it, asserted by test; it joins `contrast` and the
  round-trip in the on-demand tier.

## Rejected alternatives

**A blocking budget gate.** Rejected twice already (contrast, inline-
budget): weight crossing the line is a designed fallback, and the report
exists to inform the trade, not to prevent it.

**Measuring through the browser.** The visual gate already pays a browser
session for its question; the weight question needs no rendering, and a
report that requires a browser to run is a report a plugin project never
runs. The fetch is honest about what it measures: delivered bytes, not
computed layout.

**Extending the visual checker to report both.** Two questions, two
checkers, one page list: the visual gate is a host-side Node process and
this is a container-side PHP one, and merging them would make a project
without a browser unable to weigh its pages.

## Proof

- `tests/test_page_weight.py` runs the rendered checker against a real
  PHP built-in server serving a fixture page: the report names the inline
  block ("1 `<style>` block(s)"), the fetched stylesheet
  ("linked stylesheets 1 file(s)"), the script counts
  ("0 inline, 1 external"), an unfetchable URL is a line not a failure,
  and no URLs at all is a sentence with exit 0. The shape half holds the
  ~40 KB line, the never-fails contract, the shared page list and the
  build-side sibling by their strings.
- `tests/test_runtime.py` holds the dispatch, the usage line, the checker
  name in the command body, and the no-hook rule.
- The full suite is green.
