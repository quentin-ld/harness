# ADR 0010 — `pre-push` lints the project, not the diff

Status: accepted
Relates to: DESIGN.md sections 4 and 5; `docs/TOOLCHAIN.md` section "What the
checks do with this"

## Context

`DESIGN.md` §4 fixes three stages, and the `pre-push` row reads:

| stage | budget | contents |
|---|---|---|
| `pre-push` | < 90 s | WPCS + PHPStan on the diff, full unit suite, Infection restricted to the diff |

The generated hook does not lint the diff:

```bash
# sources/common/hooks/pre-push
"$ROOT/bin/harness" lint || status=1     # cmd_lint → phpcs + phpstan over _code_paths
```

`cmd_lint` runs PHP_CodeSniffer and PHPStan over the project's own source roots
(`_code_paths`), and the diff scoping §4 describes is present next to it, where
it is the whole point: `mutation` runs Infection with `--git-diff-lines
--git-diff-base`, and `counterfactual` reads its targets from
`git diff -U0` against the same base.

A static analyser's finding is not local, and that is the reason. PHPStan
resolves types across the project: a run restricted to the changed files cannot
see the class, the return type or the WordPress stub that gives a changed line
its type, so it reports "cannot infer" for code that is fine, and it misses the
finding the change *caused* in a file the change did not touch. WPCS has the
same shape one level down — renaming a function is one line in the diff and a
call-site violation somewhere else. Measured on the fleet: `lint` takes 9–20 s
per project, which is not what the budget is spent on.

The budget is spent on the rest of the hook. `pre-push` for a plugin runs the
full unit suite, `mutation` and `counterfactual` as well; `updatronix-pro` — 146
unit tests, eight of them `@runInSeparateProcess` — measured 291 s. The 90 s
figure is §4's target for the shape the stage-2 pilots had, and `updatronix`
finishes in 66 s while the ten themes, whose `pre-push` is the full lint and
nothing else, finish in 13–21 s.

## Decision

**The `pre-push` gate lints the whole project; the diff scope lives in the
anti-tautology pair.**

- `lint` (WPCS + PHPStan, level 8) runs over `_code_paths`, unchanged.
- `mutation` stays diff-scoped (`--git-diff-lines`, `--git-diff-base`), and
  `counterfactual` stays diff-scoped, because there a diff-scoped question is
  the right one: "did the change to *these lines* leave the suite able to
  disagree with them?"
- The budget in §4 is a **target**, not a threshold. Like `pre-commit`, the
  hook does not fail when it is missed.

`pre-push` does **not** print what it cost, and that is accepted: the hook's
runtime is dominated by the suite and the mutation pair, whose cost is a
property of the project's tests rather than of the gate, and a number printed on
every push to say nothing failed is the kind of line people learn to skip. This
is the one place `pre-push` differs from `pre-commit`, which does report it.

## Consequences

- §4's `pre-push` row is accurate about the suite and the mutation pair and
  inaccurate about "on the diff". This ADR is the reconciliation; `DESIGN.md` is
  frozen and is not edited.
- A project below the PHPStan floor is caught by `lint` on every push, whatever
  the diff touches. That is the property the floor exists for
  (`docs/TOOLCHAIN.md`, "What the checks do with this").
- The gate is not a fast hook and does not pretend to be. `pre-commit` is the
  fast one, and it is where staged-file scoping belongs.

## Proof

```bash
$ grep -n 'bin/harness" lint' sources/common/hooks/pre-push
"$ROOT/bin/harness" lint || status=1
$ grep -n "_lint_paths" sources/common/runtime/bin__harness | head -2
$ grep -n "git-diff-lines\|git-diff-base" sources/common/runtime/bin__harness
		--git-diff-lines \
		--git-diff-base=${base@Q} \

$ cd wp-content/plugins/updatronix && time bash .githooks/pre-push     # 66 s
$ cd wp-content/themes/basecoat  && time bash .githooks/pre-push     # 13 s
```

`tests/test_runtime.py` asserts that `lint` resolves its targets from
`_lint_paths` and that `mutation` carries `--git-diff-lines`.

## Rejected alternatives

**Make `lint` diff-scoped to match §4.** Then a change to one file is judged
without the rest of the project, PHPStan reports types it cannot infer from what
it was given, and a caller broken by a rename three files away passes the push.
The revision would be cheaper to run and worse at the thing it exists for.

**Keep the diff scope for PHPStan only.** PHPStan is the analyser whose findings
cross file boundaries the most; that is the half where diff scoping costs the
most.

**Fail the hook when the budget is missed.** A gate that fails for being slow
teaches people to bypass it, and `updatronix-pro`'s 291 s is the tests' cost,
not a regression in the hook.
