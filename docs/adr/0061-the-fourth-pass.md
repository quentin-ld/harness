# ADR 0061 — the fourth pass: the rehearsal, from the agent's side

Status: accepted
Relates to: `sources/skills/ai-block-integration/SKILL.md`; `sources/skills/gutenberg-content/SKILL.md`; ADR 0055, ADR 0058, ADR 0060; `docs/ai-blocks/09-hostile-audit.md`

## Context

The first pass built from the research, the second closed the research's
gaps, the third audited what both built. None of them answered the
question the harness exists for: **can an agent that knows only what the
skills and docs say actually run the loop?** The fourth pass is that
rehearsal — a dress rehearsal that follows the synced skill files as an
agent would, with no session knowledge beyond them, on the real stack
(peashup-theme-v2, WordPress 7.1.5, WP-CLI 2.12, the MCP Adapter not
active), and records every place the instruction dead-ends.

## The rehearsal, and what it found

**The content loop passes its acceptance test.** A fixture mockup sliced
cleanly (sticky pre-filled as a css class, the card repeat named
`repeats ×3`), the plan column led to a pattern written per
`gutenberg-content` and `wp-patterns`, and the gates behaved as teachers:
the markup scan named the exact line of the glue violation, the fix
landed, and the result measured **clean / 0 drift / 0 invalid** — an
agent following the skills produces editor-valid markup, with the gates
correcting it by line number. Three iterations, each finding pointing
at the byte that was wrong.

**The write loop dead-ended at the skill.** `ai-block-integration` named
three transports for the bridge's abilities — `wp ability run`, the MCP
Adapter, REST — and on the fleet's actual stack all three are absent or
refuse writes: `'ability' is not a registered wp command` on WP-CLI 2.12,
the adapter inactive, REST carrying the public half only. The skill
taught the contract beautifully and gave no runnable invocation: an
agent following it had nowhere to go. The rehearsal's fix is the
section the skill lacked — **"How an agent actually calls them"** —
naming what each transport needs and giving the one that always answers:
`wp eval-file`, because the registry is a plain PHP call, with the whole
round as a copy-pasteable snippet (read → markdown → dry-run → commit →
the replay note → the guarded rollback).

**The rehearsal audited its own snippet.** Run verbatim, the round
worked — and exposed a first-write trap: a post's first commit has no
pre-write revision (`rollback_revision_id = 0`), the snippet's restore of
`0` was a silent `WP_Error`, and the round "completed" without a
rollback. The hardened snippet checks the target before restoring and
checks every call for `WP_Error` — *an ability that answers WP_Error has
not done the work* — and says what a first write honestly means. Proven
live, verbatim, on a post with history: commit created revision 64 and
named rollback target 63, the restore executed, the content returned to
its pre-write state.

**"Glued" was doing more work than the word carried.** The rehearsal
misread the glue rule twice (a newline satisfies neither the gate nor the
editor's expectations) before reading the scaffold's own formatting.
`gutenberg-content` now defines it: *glued means zero whitespace* — the
child's delimiter comment starts on the parent's own line, the last
child's closer shares the parent's closing line, and the finding the
gate names is the exact one to look up.

## Considered and recorded, not changed

**Doctor does not report the visual gate's host tools** (chromium,
imagemagick). It cannot: doctor runs in the project's container and the
browser lives on the host — a container-side probe would false-negative
by design, and the graft round already retired host-path guessing from
container code. The visual command reports its own missing pieces with a
sentence, which is the honest place for that fact; recorded here so the
next person looking for a doctor line knows why there isn't one.

## Decision

The two skills move, and nothing else: `ai-block-integration` gains the
invocation section (transports, their requirements, the `wp eval-file`
round with the guarded rollback), and `gutenberg-content` defines the
glue. No code, no gate, no source change — the fourth pass's finding was
that the loop was already sound, and the friction was in the last mile
between the contract and the call.

## Proof

- The rehearsal's pattern: `markup` clean, `roundtrip` 0 drift,
  `validate` 0 invalid — produced by following the synced skills, with
  the gates naming each correction by line.
- The skill's snippet, extracted verbatim and run live with only the
  post id swapped: the full round — structure, markdown, dry-run (nothing
  stored), commit (one revision, its id, the rollback target), the
  guarded restore (executed, the pre-write state back), on WordPress
  7.2, then again for the first-write case (guard: no rollback target,
  no silent error).
- Rehearsal hygiene: the fixture mockup, the slice, the scratch pattern
  and the probe posts were deleted; the theme carries only the synced
  files it carried before.
- The full suite is green after the sync.
