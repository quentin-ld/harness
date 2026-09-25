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
| `phpstan/phpstan-strict-rules` | `^2.0` | the extra strictness PHPStan leaves optional |
| `phpstan/phpstan-deprecation-rules` | `^2.0` | calls to deprecated WordPress and PHP API |
| `phpcompatibility/phpcompatibility-wp` | `^2.1` | the declared PHP floor, enforced |
| `sirbrillig/phpcs-variable-analysis` | `^2.11` | unused and undefined variables |
| `automattic/vipwpcs` | `^3.0` | WordPress.com VIP's standard, the strictest published |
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
| PHPStan level | **8**, declared in `.config/phpstan.neon` |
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

**The audit's additions are on the floor now.** The owner's instruction was
unambiguous — *"all linters should be pushed to max, because it's agent that need
to solve it"* — so the tools are installed everywhere and the level is 8.

`bleedingEdge` is **not** on, and that is a measurement rather than a preference.
Levels were costed against updatronix, the reference project, before any of this
was applied to the fleet:

| level | errors |
|---|---|
| 7 | 25 |
| 8 | **28** |
| 9 | **228** |

Level 9's cliff is the step where PHPStan starts demanding a `mixed` be narrowed
before every call, which WordPress's own API cannot satisfy — `$wpdb->prefix` is
a dynamic property, `get_option()` returns `mixed` by design. Eight is the
highest level that describes this codebase rather than WordPress's. The 228 are
recorded here so the decision is revisitable: if the owner wants 9, that is the
number it costs, and the fix is type narrowing at every call site rather than a
config change.

---

## The one thing that changed

The four themes were on PHPStan level 5 and the three plugins on 6. Nothing
compared them. The floor is 8 and the level is one of the checks in
`harness/inspect.py`, so it cannot drift again without `doctor` saying so.

**Measured at 8 across the whole fleet.** Three are already there; four are the
work queue. This is a queue, not a problem: the owner's instruction is that the
agent solves what the linters find.

| project | at 8 | state |
|---|---|---|
| zenpress | **0** | at the floor, `[OK] No errors` |
| basecoat | **0** | at the floor |
| basecoat-gp | **0** | at the floor |
| updatronix-pro | 25 | queued |
| updatronix | 28 | queued — 14 `property.notFound`, 8 `return.type`, 3 `argument.type`, 1 `cast.string`, 1 `method.notFound` |
| peashup-theme | 32 | queued |
| holdmywp-theme | 52 | queued — the expensive one, as predicted |

137 findings, and three of seven projects are already clean at a level none of
them was at a week ago. zenpress went from 1 to 0 by correcting two docblocks:
`array<string>` where the code passes `ZenPress_Autoptimize::class` and hands it
to `ReflectionClass`, which wants a `class-string`. Two words, and PHPStan had
been unable to see through the class it was being given.

The pattern in updatronix's 28 is worth naming before anyone starts on the other
three, because it is likely to repeat. Three of the categories are not defects:

- **14 `property.notFound`** on `object::$something`. These come from `(object)`
  casts, where PHPStan honestly reports that a bare `object` has no properties.
  The fix is to type the variable rather than to cast it, which is a real
  improvement but not a bug being caught.
- **8 `return.type`** are docblocks that disagree with the code —
  `'updatronix'|'WordPress'` against `'updatronix'|'wordpress'`, `array<string,
  string>` against `array<string, array<string>|string>`. The docblock is wrong,
  and one of the two has been lying for a while.
- **3 `argument.type`** and **1 `cast.string`** are genuine null-handling gaps:
  `basename()` and `explode()` being handed a `string|null`.

So of the 28, roughly a third are real, a third are the type system asking to be
told something it cannot infer, and a third are documentation that drifted.

An earlier attempt at this raise was made on a bad measurement — a grep that
matched nothing, read as "0 findings" — and two configs were changed before
anyone checked. That is the failure step 3 below exists to prevent, and it
happened while writing step 3. Nothing is changed on an unmeasured project now.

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
