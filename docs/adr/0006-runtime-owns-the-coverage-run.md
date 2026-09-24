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

**Resolved, and it is structural rather than a coverage gap.** The open question
was `inc/settings/options.php` — 20.4% covered, 0 mutants, and procedural. With a
report regenerated and verified in the same command, it has **57 covered lines of
unambiguously mutatable code**: `if`, `isset( … ) && is_array( … )`, `(string)`,
`(bool)`, `in_array( …, true )`, `preg_match`, `max( 0, min( 23, $h ) )`,
`return $merged` — and no uncovered code line at all. It yields zero mutants
while six class files yield 820.

The source says why. `ReflectionVisitor::enterNode`:

```php
// No need to traverse outside of classes
if (count($this->classScopeStack) === 0) {
    return null;
}
```

For a global function the class stack is empty, so `IS_INSIDE_FUNCTION_KEY` is
never set. `ExcludeNonMutableCodeVisitor` then marks the node ineligible:

```php
if (!$this->isOnFunctionSignature($node) && !$this->isInsideFunction($node)) {
    LabelNodesAsEligibleVisitor::markAsIneligible($node);
}
```

**Infection 0.35 builds mutants for class methods only.** A project written as
global functions produces none, whatever its coverage.

That matters beyond zenpress:

| project (source) | files | with a class |
|---|---|---|
| `updatronix/inc` | 33 | 23 (69%) |
| `updatronix-pro/inc` | 14 | 11 (78%) |
| `zenpress/inc` | 90 | **4 (4%)** |
| `holdmywp-theme` | 55 | 33 (60%) |
| the other **9 themes** | | **0** |

Nine of the ten projects still in stage 4 declare no class at all, so D7's
mutation gate is structurally unavailable to them. That is a decision about the
rollout, not a harness defect, and it is not one this ADR can make.

**A byproduct worth keeping, and it cost this round three separate wrong
answers.** Infection resolves config paths relative to the config file, not the
project root: `configDir: ".config"` inside `.cache/probe.json5` became
`.cache/.config`. And a probe can be silently invalid — a source file the
bootstrap never `require`s has no coverage, so it proves nothing. Every wrong
turn came from reading a number produced by an instrument that was not
measuring anything. Calibrating a probe against a known-good case *before*
trusting it is what finally worked.
