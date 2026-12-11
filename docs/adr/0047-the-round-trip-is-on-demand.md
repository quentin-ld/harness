# ADR 0047 — the round-trip gate is on demand, never a hook

Status: accepted
Relates to: DESIGN.md sections 0 and 4; `sources/common/runtime/bin__check-block-roundtrip.php`; `sources/common/runtime/bin__harness` (`cmd_roundtrip`); `tests/test_runtime.py`; `docs/ai-blocks/03-roundtrip-gate.md`; ADR 0010, ADR 0046

## Context

The structural scan (ADR 0046) reads markup for the rules a tokenizer cannot
break. It cannot answer the one question only WordPress can: *does this
content survive a parse and a re-serialization?* The catalogue measured the
answer for three of its eight cases — `parse_blocks()` drops attributes it
cannot decode (f1), auto-closes an opener at the next closer it meets (f6), and
re-encodes `<`/`>` inside attribute values (f8) — and in each case the
re-serialized text is the version the next editor save stores.

The check itself is a `wp eval-file` away: four lines of PHP around
`parse_blocks()` and `serialize_blocks()`. The design question is not how to
compute it but where it lives, and the three hook stages have budgets
(`pre-commit` < 10 s, `pre-push` < 270 s, `pre-release` unbounded) that a
WordPress bootstrap plus a database round trip does not fit.

## Decision

**`bin/harness roundtrip` is a runtime command, on demand, and no hook calls
it.**

1. **The engine is `wp eval-file`.** `bin/check-block-roundtrip.php` is an owned
   source, run through the backend like every other tool (ADR 0037), with the
   project's own WordPress. `wp post block *` — the documented recipe — is not
   registered in WP-CLI 2.12; the commands live in the `wp-cli/block-command`
   package, whose short-id install is unreliable. `wp eval-file` is always
   present, which is what makes the gate work on a client's box.
2. **The exit code is drift, and only drift.** 0 when every subject re-serialized
   identically, 1 otherwise, with the first differing line and both versions
   printed. Freeform runs, non-core block names and content with no block at all
   are reported on stderr and never change the exit: the first two are
   legitimate shapes, and the third is a writing problem the agent contract
   addresses (ADR 0048), not a build failure.
3. **No hook stage runs it.** `tests/test_runtime.py` asserts the absence, the
   way `test_every_project_fact_a_command_reads_is_defined` asserts a fact's
   presence — the placement is a decision, and a decision that can drift back
   into `pre-commit` is a budget regression nobody notices until a slow
   checkout. The command also refuses to be a gate for another reason: it needs
   a running WordPress, and `pre-release` already has one only when the
   packaging step asks for it.
4. **The report is the artifact.** The gate answers "what does WordPress do to
   these bytes", so its output is the evidence a releaser reads: per subject the
   block inventory and the verdict, then the first difference. Both recorded
   runs live in `docs/ai-blocks/03-roundtrip-gate.md`.

## Consequences

- `SOURCES` gains one owned file (`bin/check-block-roundtrip.php`, scope all):
  a plugin's dev site can round-trip post content too, and its `pre-release`
  lint covers the file like every other `bin/*.php`.
- The runtime gains one command, one help line and one dispatch arm; its
  `HARNESS_*` knob list is untouched (no knob), so the re-entry contract is
  unchanged.
- The script carries **no** `declare( strict_types=1 )`: `wp eval-file` wraps the
  file in an `eval()` where PHP refuses the declaration, and the gate would die
  before reading a block. The reason is a comment in the file, because the next
  reader's instinct is to add it back.
- `docs/MANIFEST.md` section 2 gains the row; the count moves from thirty-four
  sources to thirty-five.
- Five of the eight catalogue failures are invisible to this gate, by
  measurement, and that is not a defect to repair: it is why ADR 0046 exists.

## Rejected alternatives

**Run it in `pre-release`.** Unbounded budget, so it would fit — but
`pre-release` runs on the developer's machine against the same WordPress the
gate needs, and the gate's whole value is *before* writing content, not before
packaging. A gate that runs after the archive is built is a post-mortem.

**Run it in `pre-push`.** A WordPress bootstrap per push, against a 270 s
budget already carrying WPCS, PHPStan, the suite, mutation and counterfactual —
and for findings that are mostly reports. Rejected on the budget, not on value.

**`wp post block *` as the documented recipe.** It does not exist in the
WP-CLI the fleet runs (2.12), and the package that carries it is an optional
install with an unreliable short-id path. A recipe that fails on a fresh
machine is not a recipe.

**A generator-side (Python) implementation.** Section 0: a standalone clone
must be able to run the gate, and the generator's host has no WordPress. The
runtime is where a project's own WordPress is reachable.

## Proof

- The real theme: 9 subjects, 0 drift, exit 0 (`docs/ai-blocks/03-roundtrip-gate.md`).
- The catalogue's drift cases: f1, f6 and f8 report precisely and exit 1; f7
  reports "no block at all" and stays 0 — the asymmetry the two gates exist for.
- WPCS clean (the theme's own `lint:files` passes over the new script), and the
  suite is green at 968 tests.
