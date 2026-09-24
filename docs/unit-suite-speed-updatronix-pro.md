# updatronix-pro: a 36-second unit suite, and why it stays that way

Measured on 2026-09-24, under DDEV.

| | updatronix | updatronix-pro |
|---|---|---|
| tests | 194 | 146 |
| PHPUnit test time | **0.066 s** | **38.4 s** |
| per test | 0.0003 s | 0.26 s |

## Cause, confirmed

**Eight of the eleven unit test files carry `@runTestsInSeparateProcesses`.**

```
tests/Unit/DevModeTest.php
tests/Unit/LicenseApiTest.php
tests/Unit/LicenseRestTest.php
tests/Unit/LicenseStorageTest.php
tests/Unit/LicenseUpdaterMissingPackageNoticeTest.php
tests/Unit/LicenseUpdaterStatusTest.php
tests/Unit/SafeModeBulkShieldTest.php
tests/Unit/UpdateShieldRestTest.php
```

That is roughly a hundred PHP processes, one per test. A profile run names it
directly: `PHPUnit\Util\PHP\AbstractPhpProcess->runTestJob`, with
`DefaultPhpProcess->runJob` beneath it.

## The floor, measured

```bash
ddev exec bash -lc 'time (for i in $(seq 10); do php -r ""; done)'   # real 1.689s
ddev exec bash -lc 'time (for i in $(seq 10); do php -n -r ""; done)' # real 0.252s
php -m | wc -l                                                        # 71
```

- **174 ms per PHP start** with DDEV's 71 extensions, **25 ms** with none.
  Seven times the cost is the extension set.
- `opcache.enable_cli` is **already `1`**. Forcing it changes 1.736 s to 1.551 s
  on five tests — about ten per cent, not a fix.
- `vendor/bin/phpunit --version` alone is 0.203 s.

So ~0.26 s per isolated test is PHP startup plus PHPUnit plus the 1300-line
bootstrap, with nothing left to trim. The floor is the platform, not the tests.

## The experiment that settled it

Isolation granularity looked like the obvious lever: the tests' own `setUp`
already resets Safe Mode statics and the bootstrap globals, so surely one
process per *class* would do. `@runTestsInSeparateProcesses` was switched to
`@runClassInSeparateProcesses` across the eight files.

```
before:  Time: 00:38.436   OK (146 tests, 443 assertions)
after:   Time: 00:00.087   Tests: 146, Assertions: 375, Errors: 12, Failures: 21.
```

**440x faster and 33 tests broken.** The assertions count drops too, which means
failures were short-circuiting tests before they finished.

That is the answer: the per-test isolation is **load-bearing**. Something
persists across tests that the `setUp` resets do not cover — a constant, a
static outside the list, or a `require_once` side effect — and the suite needs a
fresh process to be honest.

The change was reverted; the suite is back to `OK (146 tests, 443 assertions)`.

## Candidates that were eliminated

Recorded so the next pass does not re-test them:

| candidate | verdict | how |
|---|---|---|
| network calls | **no** | `wp_remote_post` is stubbed at `tests/bootstrap.php:1260` |
| `get_plugins()` filesystem scan | **no** | the stub returns a global, no I/O (`tests/bootstrap.php:630`) |
| bootstrap size | **no** | `--list-tests` is 4.10 s for pro against 5.12 s for updatronix — the same, both dominated by the `ddev exec` round trip |
| test volume, data providers, loops | **no** | no providers in the slow files, one loop between them |
| a custom TestCase base class | **no** | every file extends PHPUnit's `TestCase` directly |
| `setUp` cost | **no** | nine `ReflectionProperty` writes and twelve global assignments |
| sleeps or throttling | **no** | no `sleep` or `usleep` in `inc/`, `tests/`, or the bootstrap |

## What this means for the gate

`pre-commit` carries a ten-second target and runs the unit suite. For this
project that target cannot hold, and lowering the target to fit would be the
wrong fix — the time is the price of a guarantee the suite genuinely needs.

The honest options are to exclude the unit suite from this project's
`pre-commit` and let `pre-push` carry it, or to keep it and accept forty
seconds. What is not acceptable is a hook that claims a budget it silently
misses, which is why `pre-commit` now prints its own elapsed time.
