# ADR 0066 — the CSS audit measures class reuse, the number the placement arbitration needs

Status: accepted
Relates to: `sources/common/runtime/bin__css-audit.php`; `tests/test_integration_methodology.py` (`ClassReuseTest`); ADR 0062 (the arbitration), ADR 0065 (the sheet classes); the 2026-12-12 grilling record (T-3); the second pass's M-6 finding

## Context

The CSS audit (ADR 0062, 0065) judges **placement**: which sheet a rule
lives in, and whether that sheet is the one the arbitration allows. It
says nothing about **reuse** — so the arbitration's own vocabulary is
unmeasurable. The table says `assets/css/global.css` is for "global
chrome + layout primitives", and a look one unit uses belongs in that
unit's own sheet; but a class can sit in `global.css` serving exactly
one pattern, and nothing reports that the generality is false. The
second pass kept the finding (M-6, reduced) for exactly this: placement
without reuse is half the arbitration.

## Decision

The audit grows a **class reuse report** — a report, never a failure,
like the inventory it joins. For every class a selector of the theme's
own sheets defines (`assets/css/global.css`, the template-scoped
subdirectories, `assets/blocks/*.css`), the audit counts the markup
files (`templates/`, `parts/`, `patterns/`) that reference it, from
`class="…"` attributes and `"className"` block attributes, and reports:

- **single-unit classes in `global.css`** — referenced by exactly one
  markup file: the primary candidates to move into that unit's own
  sheet, because the global sheet loads them on every page that never
  uses them;
- **classes no markup references** — read against the theme's code:
  named in PHP or JS they are **render-time** (a class list in
  `blocks.php`, a toggle in a view script), reported as such, never
  judged; named by no markup and no code, the line says **carried by
  nothing** — delete, or document the state hook it serves: `is-menu-open`
  is core's overlay state, styled through `:not(.is-menu-open)` and
  carried by no file this theme owns, and a scan that reported it dead
  would be wrong, so the report states what it measured, never the
  verdict a person cannot check;
- a **summary line** — how many classes are defined across how many
  sheets, and how many the markup references at all.

Selector classes are extracted from the text before each `{` that is
not an at-rule — a comment-stripped line scan, the same fidelity class
as the rest of the audit. The interpretation stays with the person:
the report gives the number the arbitration needs to be argued with,
not a verdict.

## Consequences

- The single-unit report makes the false generality of `global.css`
  visible at commit time: a class that serves one pattern is a line in
  the audit, with the file that uses it.
- Classes nothing carries become a line a person can act on (delete,
  or document the hook) rather than bytes every page downloads for
  nothing — with the code escape widened to JS, because a toggle class
  lives in a view script more often than in PHP. The block-styles
  contract check still reads PHP only: a minified script naming a css
  file must not satisfy `wp_enqueue_block_style`.
- The audit stays a file scan: it cannot see classes a foreign runtime
  (core's view scripts, a plugin's JS) toggles, which is why the
  carried-by-nothing line names the measurement and not a verdict, and
  why the report never exits 1.
