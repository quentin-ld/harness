# Toolchain floor

The tools every project in this fleet runs, and the versions below which it is
not that tool any more. This is a contract, not a suggestion: a project that
falls below it is running something the harness's gates do not describe, and the
gates will pass anyway because they only test what they were pointed at.

Before this existed the floor was real but unwritten. `@wordpress/scripts`, WPCS,
PHPStan and Plugin Check were uniform because four migrations were done by hand
the same way. Nothing declared it, and nothing stopped the next project arriving
with a different set — which is exactly what had already happened: the three
plugins were on PHPStan level 6 and the four themes on level 5, and no gate
noticed, because a level is a number in a file and nothing compares it to
anything.

Read with `REQUIREMENTS.md` R5 and R6, which is what this discharges.

---

## The floor

### Composer

| package | range | why it is the floor |
|---|---|---|
| `squizlabs/php_codesniffer` | `^3.11` | the engine WPCS runs on |
| `wp-coding-standards/wpcs` | `^3.1` | WordPress's own standard, not a house one |
| `phpstan/phpstan` | `^2.1` | static analysis |
| `szepeviktor/phpstan-wordpress` | `^2.0` | WordPress's types, so PHPStan sees the real API |
| `phpunit/phpunit` | `^9.6` | **pinned deliberately** — see below |
| `yoast/phpunit-polyfills` | `^2.0` | so one suite runs across PHPUnit versions |
| `infection/infection` | `^0.35` | the only objective detector of a tautological test |

### npm

| package | range | why |
|---|---|---|
| `@wordpress/scripts` | any | the bundle, lint, format and Jest, all of it WordPress's |
| `archiver` | `^7` | used by `.config/zip.js`; v8 dropped the callable API |

### Behind both

| | |
|---|---|
| PHPStan level | **6**, declared in `.config/phpstan.neon` |
| Container | DDEV, PHP 8.4, MariaDB 11.8, WP-CLI 2.12.0 |
| Composer plugins answered | `dealerdirect/phpcodesniffer-composer-installer: true` · `infection/extension-installer: false` |

---

## What is not on the floor, and why

**`friendsofphp/php-cs-fixer` is bespoke.** It was in every project and D8
replaces it with WPCS. The runtime warns rather than removes, because a project
may still be running it while it migrates.

**PHPUnit is pinned to `^9.6` on purpose.** The audit read that as out of date
and recommended 10/11/12. It is the version that supports the PHP 8.1 leg of the
matrix, and moving it is a decision about which PHP versions the fleet supports,
not a dependency bump. `yoast/phpunit-polyfills` is what makes that sustainable.

**`phpstan-strict-rules`, `deprecation-rules`, `bleedingEdge`,
`PHPCompatibilityWP`, `VariableAnalysis` and VIPWPCS are not on the floor yet.**
They are the audit's proposal and they are queued as the *next* round, after this
one. The order matters: the floor has to exist before it can be raised, and
raising it will generate findings in seven projects at once. Doing both together
makes it impossible to say which change caused which finding.

---

## The one thing that changed

The four themes were on PHPStan level 5 and the three plugins on 6. Nothing
compared them. The floor is 6, and the level is now one of the checks in
`harness/inspect.py`, so it cannot drift again without `doctor` saying so.

**Two projects are still at 5, and the raise is measured:**

| project | at level 6 |
|---|---|
| basecoat | passes, 0 findings |
| basecoat-gp | passes, 0 findings |
| holdmywp-theme | **34 findings**, all `missingType.return`, 28 functions |
| peashup-theme | **26 findings**, all `missingType.return`, 26 functions |

The first attempt at this raise was made on a bad measurement — a grep that
matched nothing and read as "0 findings" — and both configs were changed before
anyone checked. That is precisely the failure step 3 below exists to prevent,
and it happened while writing step 3. They are back at 5, and `doctor` reports
them: the checks report and never fail, so a floor violation is visible without
being a red gate.

The remaining work is 54 return types across two themes. Most are `: void`; a
function that returns a value needs reading before it gets a type, which is why
this is a separate pass and not a script run at the end of a long session.

---

## What the checks do with this

`harness/inspect.py` compares declarations against reality and `doctor` reports.
Three of its six checks are floor-related or become so:

- **`phpstan-level`** — a project below the floor. Added with this document.
- **`package-json`** — `version` that is not a string, or `type: module`, both of
  which stop `@wordpress/scripts` and `.config/zip.js` working.
- **`stale-lock`** — a lock older than the manifest it locks, while that manifest
  is settled.

The rest check declarations that have nothing to do with the toolchain but the
same failure mode: a PHPUnit suite naming a directory with no test in it, a
`composer.json` named after a different project, a theme loading its parent's
text domain, tests on disk with no config pointing at them.

---

## Raising the floor

A raise is a round of its own, in this order:

1. Add the tool or the level to this document, and to `HARNESS_DEV_REQUIREMENTS`
   or `HARNESS_NPM_REQUIREMENTS` in the runtime if it is installable.
2. Add or adjust the check in `harness/inspect.py`.
3. Measure it against all seven projects **before** changing any of them, and
   put the findings in the commit message.
4. Change the projects in one pass, with the measurement as the record of what
   it cost.

Step 3 is the one that gets skipped and the one that matters. Raising a level
across seven projects and fixing what it finds tells you nothing about what the
raise cost, and next time nobody can decide whether the next raise is cheap.
