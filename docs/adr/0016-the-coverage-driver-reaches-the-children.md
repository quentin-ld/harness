# ADR 0016 — the coverage driver reaches PHPUnit's isolated children

Status: accepted
Relates to: DESIGN.md section 6; supersedes the mechanism in ADR 0003

## Context

ADR 0003 decided how the coverage driver is chosen — pcov if loaded, xdebug if
loaded, otherwise `xdebug.so` for that invocation — and named the mechanism for
the third case:

> `-d zend_extension=xdebug.so -d xdebug.mode=coverage -d opcache.jit=disable`

`-d` reaches the process it is passed to and nothing else. PHPUnit runs a test
marked `@runInSeparateProcess` in a **fresh** `php`, with only its own fixed
`-d` flags, so the children had no driver at all:

```
$ cd wp-content/plugins/updatronix-pro && bash .githooks/pre-push
==> Coverage (.config/phpunit.xml.dist) — Infection will not run the tests itself
1) DevModeTest::test_is_dev_mode_false_when_constant_not_defined
PHPUnit\Framework\Exception: PHP Fatal error:  Uncaught
SebastianBergmann\CodeCoverage\NoCodeCoverageDriverAvailableException:
No code coverage driver available …
Tests: 146, Assertions: 38, Errors: 131.
the suite does not pass, so a surviving mutation would mean nothing.
```

`updatronix-pro` is the only project with isolated tests — eight test classes —
so it was the only one where the gate failed, and it failed in the one place
that made the failure look like the project's fault rather than the runtime's.
Its pre-push could not get past `mutation` at all.

## Decision

**The driver is named in an `.ini` on PHP's scan path, and `PHP_INI_SCAN_DIR` is
exported, so every child inherits it.**

- `_coverage_ini` writes `driver.ini` into the project's `.cache/coverage-ini/`
  — `.cache/` is gitignored everywhere and excluded from every archive — and
  exports `PHP_INI_SCAN_DIR` as the container's own scan directory **plus** that
  one.
- The scan directory is read from `php --ini` rather than assumed, because
  `PHP_INI_SCAN_DIR` *replaces* the default: hard-coding it would drop every
  extension the image loads from `/etc/php/8.4/cli/conf.d`.
- The `xdebug` branches no longer pass `-d` at all. The ini loads the extension,
  and naming a loaded extension twice is an error, not a no-op.
- The order ADR 0003 fixed is unchanged: pcov, then xdebug, then `xdebug.so` for
  that invocation. Only the mechanism for reaching the children is different.
- The pcov branch is untouched: a pcov that is loaded persistently is already
  there for the children.

## Consequences

- ADR 0003's mechanism sentence is superseded by this one. Its decision — the
  order, and that the driver is chosen at run time rather than loaded always —
  stands.
- A coverage run is slower with a dynamically loaded xdebug: 36 s to 85 s over
  updatronix-pro's 146 tests. That is the cost of the children being instrumented
  too, and it buys a gate that works.
- The project keeps the driver out of its own configuration. Nothing in a
  project names xdebug or pcov; the runtime decides, per invocation.

## Proof

```bash
$ cd wp-content/plugins/updatronix-pro && bash bin/harness coverage | tail -1
… Lines:  65.13% ( 493/ 757)          # rc=0 over 146 tests
$ cd wp-content/plugins/updatronix-pro && time bash .githooks/pre-push
  3 substitutable changed line(s), 2 of them executed by the suite
  2 checked of 2 executed changed line(s): 2 killed, 0 survived
real 4m51s                              # rc=0, against rc=1 at 2m13s before
```

`tests/test_runtime.py::test_the_coverage_driver_reaches_isolated_child_processes`
asserts that every coverage invocation carries the export, that the two helpers
exist, and that the extension is not named with `-d` as well.

## Rejected alternatives

**Pass `--initial-tests-php-options` to Infection.** That is where ADR 0003's
mechanism came from, and it is the wrong tool here: it affects Infection's
*initial* run, and this failure is in the coverage run the runtime performs
itself, before Infection is invoked at all.

**Run the isolated tests in-process.** `@runInSeparateProcess` exists because the
test needs a clean interpreter — the project marks those tests that way on
purpose, and a harness that quietly ran them together would change what they
assert.

**Turn isolated tests off in the projects.** The gate would pass by weakening the
project's own suite, which is the one thing this gate exists to prevent.
