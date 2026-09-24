# zenpress at rollout stage 3

Assessed on 2026-09-24, under DDEV. Stage 2 (`updatronix`, `updatronix-pro`) was
green, so the rollout moved to stage 3.

## What it looked like

| | |
|---|---|
| PHP | 90 files under `inc/`, 2 at the root |
| `.config/phpcs.xml` | **absent** — WordPress Coding Standards were never wired |
| `wp-coding-standards/wpcs` | **not installed**; `friendsofphp/php-cs-fixer` was, and D8 removes it |
| `composer.json` `config.allow-plugins` | `{}` — the standards installer had never run |
| `tests/` | `bootstrap.php` only, and `phpunit.xml.dist` pointed at a `tests/Unit` that did not exist |
| skills | `executor/` declaring `name: resume` |

That last one is the drift the mirror validator exists for, and it caught it on
the first sync:

```
x .reasonix/skills/executor/SKILL.md [mirror] error
  (frontmatter name 'resume' does not match folder 'executor'; Reasonix resolves
   the skill by folder and would report the wrong name)
```

The folder was renamed to `resume`. The file had been copied from `resume` and
never corrected; every other project has it under the right name.

## What the harness did

1. Generated `.config/phpcs.xml` — a new `sources/plugin/` template, so WPCS is
   now a gate in every plugin rather than only where somebody wired it by hand.
2. Installed `wp-coding-standards/wpcs:^3.1` and enabled
   `dealerdirect/phpcodesniffer-composer-installer`, which had been blocked by
   the empty `allow-plugins`.
3. Renamed the misfiled skill and mirrored the canonical set.
4. `bin/harness setup` for the dependencies and the WordPress test stack.

`composer` also reported **2 security vulnerability advisories** in the
dependency set. Worth an audit pass of its own.

## WPCS, before and after

```
before:  4193 errors, of which ~4200 violations auto-fixable
after:    204 errors across 90 files
```

`bin/harness lint:fix` changed 108 files. Verification, because zenpress has no
test suite to catch a regression:

- `php -l` on every changed file — all clean.
- The plugin still loads: `wp plugin list` shows `zenpress active`, and
  `wp eval` resolves `ZENPRESS_VERSION=2.2.7`.

The rule breakdown before the fix was entirely mechanical — 1,487 indentation
(spaces where WordPress requires tabs), 643×2 spacing inside function calls, 205
array alignments, 163 short array syntax. Nothing in it was a logic finding,
which is what made a four-thousand-change diff safe to apply.

## Why the remaining 204 were left

They are **semantic**, not mechanical:

| rule | count |
|---|---|
| missing `@package` tag | 45 |
| missing file comment | 40 |
| file name not hyphenated-lowercase | 39 |
| variable not snake_case | 21 |
| spacing after the file comment | 12 |
| Yoda conditions | 10 |
| inline comment ending | 8 |
| missing docblock summary | 8 |
| missing function comment | 5 |

Renaming `$shortName` to `$short_name` across a file, renaming files to match a
class, adding file headers and flipping conditions are edits whose correctness
cannot be checked here: **there is no test suite**. A mechanical formatting pass
can be verified by `php -l` and a smoke load; a rename cannot.

That is the line this round stopped at, and it is worth stating plainly rather
than presenting the 204 as done or as somebody else's problem.

## The hole this exposed in the harness

`phpunit.xml.dist` pointed at a directory that did not exist, and PHPUnit
answered `Test directory ".config/../tests/Unit" not found`. Loud, and correctly
so. But had the directory existed and been empty, PHPUnit 9 reports
**`No tests executed!` and exits 0** — and PHPUnit 9 has no
`--fail-on-empty-test-suite` to prevent it.

A suite that runs nothing would have reported OK forever. That is the tautology
these gates exist to catch, one level up, and `bin/harness test` now refuses it:

```
zenpress declares a PHPUnit suite but contains no *Test.php file.
  A suite that runs nothing reports OK, so this gate would pass forever
  without testing anything. Add tests, or remove the suite configuration.
```

## First tests, and the skill that should have written them

zenpress now has ten tests, 185 assertions, against real WordPress. Two files:
`tests/Integration/SnippetOptionTest.php` and `SnippetMetadataTest.php`, covering
`zenpress_sanitize_snippets_option()` and `zenpress_extract_snippet_metadata()`.

Integration, not unit, and deliberately: both functions are largely WordPress's
behaviour. A stub for `sanitize_file_name()` would have had to re-implement it,
and the tests would have been checking the stub — the oracle problem.

The bootstrap had to come first. It was sixteen lines that loaded three source
files and stubbed none of the WordPress functions they call, so no test could
ever have run. It now branches on `ZENPRESS_INTEGRATION_TESTS`, which its own
`.config/phpunit.integration.xml.dist` had been setting all along.

**Verified by hand, mutation-style, one change at a time:**

| mutation | verdict |
|---|---|
| `array_values()` removed | killed |
| `array_merge( $defaults, … )` replaced by `$data` | killed |
| `(int)` removed from `weight` | survived — equivalent |
| `sanitize_text_field()` removed from `title` | survived — equivalent |

Two of four survived. Both survivors are equivalent mutations rather than weak
assertions: every metadata file declares the literal `0` for `weight`, and no
shipped title contains anything the sanitiser would change. Each survivor is
classified in the test's own docblock, with the reason, so nobody re-litigates
it later.

This produced `sources/skills/test-author/`, the fleet's playbook for writing a
test that can fail. The step it insists on — break the source, watch the test
fail, restore — is exactly what found the two equivalent mutations, and it is
the step a suite grown by asserting shapes never performs.

## Mutation testing is blocked here, for a reason worth recording

`bin/harness mutation` cannot run against zenpress yet. Infection takes the
PHPUnit config from `phpUnit.configDir`, which is `.config`, and that directory
holds both `phpunit.xml.dist` and `phpunit.integration.xml.dist` — so it always
takes the unit one, which here is empty.

Passing the integration config through `--test-framework-extra-args` was tried
and **does not work**: it lands after Infection's own `--configuration`, PHPUnit
honours the last one, and the coverage report Infection is waiting for is never
written. The failure is misleading — it reports invalid coverage rather than a
config conflict.

Supporting this case means running coverage in the runtime and handing Infection
`--coverage`, so it never runs the initial tests itself. That is a change to
`cmd_mutation` affecting every project, and it belongs in its own pass rather
than being bolted on here.

## Two defects introduced and fixed in the same round

Both were caught by running the whole fleet rather than the project at hand:

1. **`_lint_paths` added `tests/` wholesale**, which pulled in
   `tests/stubs/` — WordPress doubles, not plugin code — and broke
   `updatronix`, whose hand-written ruleset had listed only `tests/Unit/` and
   `tests/Integration/`. Fixed to match that intent, with `*/tests/stubs/*`
   excluded explicitly.
2. **`cmd_lint_fix` passed no paths.** It had relied on the ruleset's `<file>`
   list, which the generated ruleset deliberately does not have, so it silently
   fixed nothing. It now derives the same paths as the check.
3. The generated `.config/phpcs.xml` also overwrote two hand-written rulesets.
   The diff was reviewed: the content is equivalent, the exclusions are broader,
   and the only regression — a ruleset `name` rendered from the plugin header
   instead of the slug — was fixed.
