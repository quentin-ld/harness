# ADR 0065 — the template-scoped sheet is a class the CSS audit reports, never judges

Status: accepted
Relates to: `sources/common/runtime/bin__css-audit.php`; `tests/test_integration_methodology.py`; `docs/adr/0062-pattern-methodology-css-arbitration-gutters.md`; DESIGN.md section 11; peashup-theme-v2's locked template-scoped assets rule (docs/peashup-theme-v2/open-decisions.md, 2026-12-11); the 2026-12-12 GP-AI round

## Context

ADR 0062's audit flagged every sheet in `assets/css/` whose name was not
`global.css` as "a second global stylesheet". Its first run against the
real project flagged five: the peashup collections, which are **template-
scoped by a locked owner decision** (2026-12-11) — `assets/css/
collections/collection-<slug>.css`, enqueued only on its template,
deliberately never merged into `global.css`. The gate and the project's
locked decision disagreed, and a gate that contradicts a locked decision
is a gate that gets bypassed.

The scoped sheets are also invisible to a literal enqueue check: the
project's PHP composes the name (`'collection-' . $slug . '.css'`), so no
text scan can prove a conditional enqueue exists.

## Decision

The audit recognises **three classes** in `assets/css/`:

- `global.css` — the one global sheet;
- a sheet in a **subdirectory** — the template-scoped class: **reported,
  never judged**, because a conditional enqueue is composed in PHP, not
  spelled out, and a literal scan that cannot prove it must not pretend
  to;
- a loose sheet at the **root** of `assets/css/` that is not `global.css`
  — a second global stylesheet: the provable violation.

The audit also gains the WPCS compliance its first real staging demanded
(`@package {{PROJECT_TEXT_DOMAIN}}`, the paired `EscapeOutput` exemption
with check-block-markup.php's justification, snake_case, full ternaries),
and it now reports the `style=""` attribute total it used to compute and
throw away.

## Consequences

- The collections pass `bin/harness css audit` (measured: "none — every
  rule lives where the arbitration says"), so `verify` no longer fails a
  tree that obeys a locked decision.
- A future theme that ships a loose sheet at `assets/css/` root still
  fails, which is the ban the audit can prove.
- The docblock of the template and DESIGN section 11 both carry the
  scoped class and the reason a scan must not judge it.
