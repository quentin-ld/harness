# ADR 0021 — a lock is read by content, and the checks are gates or reports

Status: accepted
Relates to: DESIGN.md sections 4 and 6; docs/TOOLCHAIN.md ("What the checks do with this"); docs/AUDIT-TASKS.md (`A1`, `C5`)

## Context

The audit in `docs/AUDIT-TASKS.md` was run at `00c40cb`. Two of its items are
decisions rather than repairs, and both are about what a check *is* rather than
what it reads.

**`A1`.** `doctor` reported twenty-one findings and every project's own gates were
green. Nine of them were `stale-lock`, and the check compared mtimes: `sync` had
last written `composer.json` at 21:05:33 and the lock beside it at 19:26:06 in
nine themes, so it reported the order two files were written in. The register's
own explanation — "`composer.json` is rewritten by every `sync`" — is wrong, and
measuring it is what changed the answer: `_write_generated` and `_apply_merge`
return `UNCHANGED` without writing when the render matches. What the clock did
was narrower and worse than that. It was wrong in both directions at once:

- nine themes reported for a clock, because a sync had written the manifest later
  than the lock without changing anything the lock records;
- `anrh-theme` **stale and unreported**, because its two files share an mtime to
  the second (09:13:14).

Measured with Composer's own `Locker::getContentHash` over the thirteen
projects: **three match, ten differ**, and the ten are exactly the projects whose
`composer.json` requires `php: >=8.1` while the lock records, in `platform`, the
`>=7.4` it was resolved for — the ADR 0017 floor raise with no
`composer update --lock` after it.

**`C5`.** The generator's gate ran the suite and `sync --check`, and neither can
see a project: `git show HEAD:.githooks/pre-commit | grep -c doctor` was `0`, and
`doctor` was the only caller of `harness/inspect.py`'s checks. That is what the
twenty-one findings cost — the declaration-versus-reality checks that caught
every defect `docs/MANIFEST.md` section 5 lists ran only when a human typed a
command.

## Decision

**1. `stale-lock` reads what the lock says about itself.**

A Composer lock carries a `content-hash` — Composer's own statement that it
records this manifest, and what `composer install` compares before it warns — so
the check computes that hash from `composer.json` and compares. npm has no such
hash, so its half compares the four dependency maps the lock's root entry
mirrors, which is what `npm ci` refuses on. Both halves stay silent on a shape
they cannot read: a lock without `content-hash`, and a `lockfileVersion` 1 npm
lock.

**2. `inspect.py`'s checks are one partition: gates, and reports.**

`GATE_CHECKS` is what a commit is held to; `REPORT_CHECKS` is what `doctor`
prints and no gate fails on. The generator's suite runs the gates over every
project `load_projects` returns and asserts no findings
(`tests/test_fleet_state.py`), so a declaration that disagrees with reality is a
failing commit rather than a line nobody read. The two tuples and `CHECKS` are
one partition, and a test asserts that rather than leaving a reader to infer
which side a check is on.

Two checks are reports, and for one reason: they describe a **moment** rather
than a state. `counterfactual-journal` is a killed run's substitution still in
the tree and `counterfactual-lock` is a run in progress or a lock the next run
takes over; each is repaired by the next `counterfactual` run, and a gate over
them would fail a fleet that is doing the right thing.

## Rejected, and why

**A clock with a better tolerance.** The problem is not the threshold. A lock can
be stale with a newer mtime and current with an older one, which is what
`anrh-theme` measured, and no window fixes a comparison of two unrelated facts.

**Skipping a file the merge owns** — the register's other reading of `A1`. The
merge owns three `scripts` keys of `composer.json` and the hash covers the whole
manifest, including the `require` the harness itself raised. Skipping the file
would have been the one answer that cannot see the defect the check was built
for.

**`composer update --lock` from inside the check.** `composer` is a project
command that needs the project's backend, and a check that writes is not a check.
It reports; the project runs `bin/harness exec composer update --lock`.

**`doctor` itself in the generator's `pre-commit`** — the register's first
option for `C5`. `doctor` reports and never fails deliberately: a check that
fires wrongly in front of thirteen repositories is worse than no check, and that
judgement is what the fleet's trust in it rests on. It also carries the
replication scan, which walks `~/Local Sites`. The suite test is cheaper and
cannot be skipped by a `--no-verify` on a project.

**A list of exempted checks in the fleet test.** A new check would then be a gate
or a report by accident, which is exactly the silence `C5` is about.

## Consequences

- `harness/inspect.py` gains `_composer_content_hash` (Composer's
  `Locker::getContentHash`, verified against Composer 2.10.1 and re-derivable
  with one `php -r` in the comment), the npm maps, `GATE_CHECKS` and
  `REPORT_CHECKS`.
- The ten locks were refreshed in their own projects with
  `bin/harness exec composer update --lock --no-plugins`, which rewrote exactly
  two lines of each — `content-hash` and `platform.php` — and changed no package.
- `tests/test_fleet_state.py` runs the gates over the registry: measured **15.3 s**
  against a **28 s** suite, most of it the two git calls per project that
  `tracked-but-ignored` makes. The generator's gate now fails, without anyone
  running `doctor`, when a project's generated PHPStan config loses an include.
- `wordpress-shim` (C3) began as a report, because a gate over it would ask the
  generator to rewrite a project's oracle, and moved to a gate once the fleet was
  clean: measured afterwards, the fleet had exactly three such findings, all
  `updatronix-pro`'s, and that project reads `last_checked` first now. A
  regression there goes red rather than being reported.
- `docs/MANIFEST.md` section 6 and `docs/TOOLCHAIN.md`'s list describe the check
  the way it now reads.
