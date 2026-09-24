# ADR 0006 — the runtime produces the coverage, Infection consumes it

Status: accepted
Relates to: DESIGN.md section 5, D7

## Context

**D7** says the anti-tautology gate is Infection on the diff, with MSI ≥ 70. On
two of the three adopted projects it worked. On the third it could not run at
all, and the way it failed was misleading.

Infection runs the initial tests itself, using the PHPUnit config it locates
through `phpUnit.configDir` in `infection.json5`. This fleet keeps the unit and
integration configs side by side in `.config/`, so Infection takes
`phpunit.xml.dist` — the unit one — whatever the project's tests actually are.
For zenpress, whose tests are all integration, that config points at a directory
that does not exist, and Infection reports **invalid coverage** rather than the
config conflict that caused it.

A workaround was tried and does not work: passing the integration config through
`--test-framework-extra-args` lands *after* Infection's own `--configuration`,
PHPUnit honours the last one, and the report Infection is waiting for is never
written. Verified twice, on two different projects.

## Decision

**`bin/harness mutation` runs the suite and produces the coverage report itself,
then hands Infection the directory. Infection never runs the tests.**

- The suite is chosen by `_config_with_tests`, which picks the config whose
  declared directories *contain test files* — not the first config that exists.
- The report is written to `.cache/infection-coverage/`, as `index.xml` plus
  `junit.xml` in one directory, because Infection looks for both side by side.
- Infection is invoked with `--coverage` and `--skip-initial-tests`.
- `--initial-tests-php-options` is **not** passed. It is mutually exclusive with
  `--skip-initial-tests`, and the pair fails with `The "-d" option does not
  exist`, which points at the flags rather than at the conflict. The mutant runs
  need no coverage driver, so they are faster without one.
- A config with no `<coverage>` section is refused up front, because PHPUnit
  writes no report without one and Infection reports that as invalid coverage.

`cmd_test`'s empty-suite guard was reading `<directory>` from the project root.
PHPUnit resolves it from the config's own directory, so `.config` plus
`../tests/Unit` meant `wp-content/plugins/tests/Unit` — a directory that never
exists. The guard counted zero tests in a 194-test suite. Both callers now share
`_suite_dirs()`, which resolves the path the way PHPUnit does.

## Consequences

**The safety property is preserved, and this is the part that matters.**
Infection warns that skipping the initial run is dangerous — "mutations may
report as caught when they are not". The runtime performs that run itself, and
`set -e` means a failing suite stops the command before Infection starts. A
mutation run therefore cannot report a killed mutant that a broken test suite
merely absorbed. Verified: with one assertion deliberately broken,
`bin/harness mutation` exited 1 at the coverage step and Infection's banner
never appeared.

The gate is also faster. Infection no longer re-runs the suite before mutating;
for updatronix the initial 194-test run now happens once instead of being
duplicated.

For a project whose tests are all integration, mutation becomes possible at all
— that was the point — at the cost of a `<coverage><include>` section in that
project's integration config, which zenpress now has.

**The case that looked like a bug was the gate working.** zenpress produced **0
mutants**, and it was recorded here as unresolved. It is now explained, and the
explanation is that Infection generates mutants only for lines the coverage
report marks as *executed*.

Measured on updatronix, which produces 820 mutants from 33 source files:

| file | coverage | mutants |
|---|---|---|
| `class-updatronix-export-body-builder.php` | 85.2% | 446 |
| `class-updatronix-autoupdatedelay.php` | 72.8% | 244 |
| `class-updatronix-security.php` | 100.0% | 76 |
| `class-updatronix-core-update-log-versions.php` | 100.0% | 25 |
| `class-updatronix-automatic-update-result-notes.php` | 100.0% | 18 |
| `class-updatronix-settings.php` | 1.8% | 11 |
| the other **27 files** | **0.0%** | **0** |

zenpress's ten integration tests execute two files. Its other 88 sit at 0%
coverage. Zero covered diff lines is therefore the correct output, not a
defect — and `--min-msi=70` failing at 0% is the right direction to fail in.

The message was the actual problem: Infection reports *"Improve your tests!"*,
which blames the tests for a coverage gap they cannot express. `cmd_mutation`
now reads `build/infection-summary.log` after a non-zero exit and, when it says
`Total: 0`, states what really happened — the gate cannot protect code the suite
never runs.

**Still open, and not guessed at:** `inc/settings/options.php` is the one file
that breaks the correlation — 20.4% covered, 0 mutants. It is a file of global
functions, which suggests Infection may additionally skip global functions in
favour of class methods. Three attempts to test that each failed on a different
confound (a probe file with no coverage, a test extending a class the unit
bootstrap does not load, and a source file the bootstrap never requires), so the
question is recorded rather than answered.

Two byproducts of the investigation, both worth remembering: **Infection
resolves config paths relative to the config file, not the project root** —
`configDir: ".config"` in `.cache/probe.json5` became `.cache/.config` — and
**a probe can silently be invalid**. Every wrong turn this round came from
reading a number produced by an instrument that was not measuring anything.
