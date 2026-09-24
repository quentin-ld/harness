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

**One case is unresolved.** For zenpress, Infection generates **0 mutants**
even with a valid report (91 files, `sanitize.php` at
`executable="5" executed="5" percent="100.00"`), a config identical in shape to
updatronix's, and with the diff filter removed. It reports zero *source files*
processed, not zero mutated lines. Ruled out by experiment: the coverage report,
the generated config, the positional path, `--git-diff-lines`. The gate
therefore fails with "MSI 0%" rather than passing silently, which is the correct
direction to fail in, but the cause is not yet known and is not guessed at here.
