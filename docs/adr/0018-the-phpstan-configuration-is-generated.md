# ADR 0018 — the PHPStan configuration is generated

Status: accepted
Relates to: DESIGN.md sections 2 and 6; ADR 0013 (the ownership classes); ADR 0017

## Context

`.config/phpstan.neon` is the only toolchain file the harness does not write.
Every project hand-wrote one, and the fleet drifted twice with nothing comparing
them: three plugins at level 6 and four themes at level 5, which ADR 0013's
`adopt` class could only report.

`harness/inspect.py` reads the `level:` line and nothing else, so the file's
`includes` were never checked at all — which is exactly how the floor's strict
packages came to be installed everywhere and referenced nowhere (ADR 0017).

Every one of the thirteen files also carries something the project put there:
`ignoreErrors` in all thirteen, `bootstrapFiles` in the three plugins,
`scanFiles` in three themes, `scanDirectories` in `holdmywp-theme`. So a
generated file has to leave somewhere for those to live.

## Decision

**`.config/phpstan.neon` is `owned`** — generated from `sources/php/phpstan.neon`,
carrying `level: 8` and the three includes of ADR 0017.

**A project's deliberate parameters live in `.config/phpstan-project.neon`**,
class `seed`: written once, then the project's, included from the generated file
and never rewritten. It is the same shape as `.config/phpcs.xml` /
`.config/phpcs-project.xml`, which the harness already relies on for the same
job.

- `bootstrapFiles: phpstan-bootstrap.php` is emitted only for a project that has
  the file, through a fact on `Project`. A theme's generated config does not name
  a bootstrap that does not exist.
- The seed is written in the same sync pass as the owned file, so the include is
  never dangling after a sync.
- A project whose `.config/phpstan.neon` is hand-written receives the generated
  one, which the manifest reports as a replaced hand-edited copy. Its own
  parameters move to the project file **first** — an ordered migration step, in
  `docs/MANIFEST.md`, because those parameters are the project's work.

**Rejected: leaving the file the project's and reporting drift only.** That is
the state that drifted twice, and a report nobody acts on is the state the level
check already was.

**Rejected: a generated base plus the project's `.config/phpstan.neon` included
from it.** Two files whose difference is only ownership, sharing one name's worth
of meaning, is harder to reason about than one generated file and one seed.

**Rejected: a new ownership class.** The vocabulary is frozen at seven, and this
is `owned` plus an existing `seed`, which is the pair `README.md` already
demonstrates.

## Consequences

- `harness/inspect.py`'s `phpstan-level` check now reads a generated file, and
  gains an include check: a config that has lost the strict rules is a finding,
  not a silent weakening.
- `docs/MANIFEST.md`'s migration gains the step that moves a project's
  `ignoreErrors`, `scanFiles` and `scanDirectories` into
  `.config/phpstan-project.neon` before the first sync that replaces the file —
  and step 6's advice to add `scanFiles` *to `.config/phpstan.neon`* is corrected,
  because that file is now overwritten on every sync.
- The migration touches thirteen files once. After it, the level and the includes
  cannot drift again, which is the whole point: raising either is now a change to
  one generator source rather than thirteen project files.
- `harness/project.py` gains the bootstrap fact; a project that adds
  `phpstan-bootstrap.php` later is not rewritten until the next sync, which is
  the same behaviour every other `owned` file has.
