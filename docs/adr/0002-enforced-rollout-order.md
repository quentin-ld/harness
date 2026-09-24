# ADR 0002 — the rollout order is enforced, not documented

Status: accepted
Relates to: DESIGN.md section 10

## Context

DESIGN.md section 10 fixes the order in which projects adopt the harness:

1. the generator,
2. `updatronix` and `updatronix-pro`,
3. `zenpress`,
4. the ten themes,
5. other sites and the LocalWP checkouts.

The stated reason: applying the generator fleet-wide before the first projects
are green is how a fleet ends up with an extra maturity tier instead of an
aligned one.

The first full run of `harness sync`, with no arguments, synced **all thirteen
projects**. Nothing in the tooling disagreed, because nothing in the tooling
knew. The rule was prose, and prose lost on first contact with a command that
had a convenient default.

The blast radius was recoverable — every change is additive, and the eleven
unintended repositories were restored from their manifests — but only because
the change happened to be additive. A generator whose worst case is "recoverable
this time" is not a generator you run unattended.

## Decision

**Encode the rollout in `rollout.toml`, and make the generator respect it.**

- `harness sync` with no `--project` syncs only the projects in the current
  stage, plus the site control plane, and says on stderr how many it deferred.
- `--project <slug>` overrides it, because naming a project is a deliberate act.
- `--all` overrides the order entirely, and exists so that the escape hatch is
  a decision rather than an accident.
- `--check` applies the same filter. A pre-commit hook that reports eleven
  deferred projects as stale forever would simply be turned off.
- `harness doctor` reports adopted and deferred separately, and does not raise
  findings against projects the rollout has deliberately not reached. A report
  that cries about everything stops being read.
- A slug that appears in no stage is **not** blocked. New work must not require
  a rollout edit before it can use the harness; only a deliberate deferral
  stops a sync.

## Consequences

- Adding a project to the fleet is: create the repository, run `harness sync
  --project <slug>`. Adding it to a *later* stage is what defers it.
- Moving a stage forward is a one-line change to `rollout.toml` plus a bump of
  `current`, which is a reviewable diff rather than a remembered intention.
- `tests/test_rollout.py` asserts the real file parses, that no slug appears
  twice, and that stage 2 still names the two projects it is supposed to name.
- `tests/test_cli.py::RolloutGuardTest` covers the guard itself: a deferred
  project is skipped, an unscheduled one is not, `--all` and `--project` both
  override, and `--check` uses the same filter.

## Rejected alternatives

**A confirmation prompt before a fleet-wide sync.** It protects the interactive
case only, and the owner's whole goal is unattended agent operation.

**Per-project opt-in flags in each repository.** Then the rollout lives in
thirteen places and drifts, which is the problem the harness exists to remove.

**Leaving it as documentation and relying on discipline.** That is what was
already tried, and it failed on the first attempt.
