# ADR 0073 — the pattern gate is scoped to the pushed files

Status: accepted
Relates to: ADR 0062; `sources/common/runtime/bin__harness` (`_pattern_gate`, `cmd_verify`); `tests/test_integration_methodology.py` (`PatternGateChangedScopingTest`)

## Context

ADR 0062 wired `pattern gate` into `verify` with the rule "fail if any sheet
in `docs/patterns/` has an unticked box". Once a project creates one sheet per
unit up front — peashup-theme-v2 has 28 — that rule deadlocks the
methodology: no push can land until every pattern in the theme is approved,
which is exactly the page-at-once workflow the methodology exists to prevent.

## Decision

`pattern gate` takes an optional `--changed <files…>`. With it, only sheets
whose unit files (or the sheet itself) appear in the list are enforced;
untouched patterns never block. Without it, the manual/release form stays
strict over every sheet. `cmd_verify` computes the pushed file list the same
way `lint:changed` does (`git diff --name-only --diff-filter=ACMR
"${_mutation_base}...HEAD"`) and calls `cmd_pattern gate --changed …`, so the
pre-push hook enforces: **a push that touches a pattern's files requires that
pattern's sheet to be fully ticked, logged, and carrying its sync term** —
while an incremental pattern can land on its own.

## Consequences

- The implementer commits one approved pattern at a time; other open sheets
  do not block.
- The strict form remains available for assembly/release: `bin/harness
  pattern gate` with no arguments checks every sheet.
