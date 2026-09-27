# The strictness round — what changed, and how to check it

Measured 2026-09-26. This is the record of one round of work, in the order it
happened. Everything it claims is a command a reader can re-run.

Read with `DESIGN.md` §2 and §6, `docs/TOOLCHAIN.md`, and `docs/MANIFEST.md`
§3 and §4. Where this document disagrees with `DESIGN.md`, `DESIGN.md` wins and
this is the bug.

The register that verifies this round is `docs/strictness-verify-prompt.md`; a
fresh agent runs it and fills in one line per check id.

---

## 1. What the owner asked for

Three instructions, in this order, and the last one is the constraint that
shaped everything worth doing here:

1. Only native WordPress dev tools. No bespoke build, lint, format, i18n or zip.
   Inherit the tools' own rules where that is possible, and push them to their
   maximum.
2. Packaging: `wp dist-archive` for a plugin **and** a theme; if that were
   impossible, `wp-scripts plugin-zip`; never a custom zip.
3. `automattic/vipwpcs` removed entirely — no opt-in, no leftovers.

And one process instruction: *check why something stays before changing it*.

## 2. What was actually true before

The design already promised the native toolchain, and the substance was mostly
there: no project carried an `esbuild*`, `gulpfile*`, `webpack.config*`,
`zip.js`, `i18n.js`, `eslint*` or `stylelint*` file. What the round found is the
four mechanisms by which a "removed" thing survives anyway, plus what a
never-referenced floor costs when you finally reference it.

| # | mechanism | the evidence |
|---|---|---|
| 1 | **`merge` could only add keys, never delete one** | `updatronix-pro`'s `package.json` still declared `lint-js`, `lint-scss`, `build-css`, `build-js`, `build-i18n`, `lint-php`, `watch`, `watch-scss`, `zip-theme`, `default` — every one pointing at a `.config/*.js` the migration had deleted (ADR 0019) |
| 2 | **npm devDependencies sat outside the merge contract** | the fleet ran **three majors** of `@wordpress/eslint-plugin` (22 / 25 / 27), **two** of `stylelint` (16.26.1 / 17.15.0), and **five** projects resolved a bare `prettier` |
| 3 | **The floor installed strict packages and referenced none of them** | `phpcs -i` listed `PHPCompatibilityWP` and `VariableAnalysis` in all thirteen while the generated ruleset named `WordPress` alone, so `testVersion` was inert; `phpstan-strict-rules` and `phpstan-deprecation-rules` were installed in all thirteen and included in none |
| 4 | **Two checks looked for *files*, not for references or drift** | `legacy-toolchain` finds a file; it cannot see eight scripts referring to deleted ones, or a `stylelint` major that disagrees with the tool that runs it |

## 3. The measurements, before anything was changed

Both gate columns are 0, which is the state the fleet was in.

| project | kind | phpcs gate | phpcs +strict | phpstan gate | phpstan +strict |
|---|---|---|---|---|---|
| updatronix | plugin | 0 | 2 | 0 | **167** |
| updatronix-pro | plugin | 0 | 0 | 0 | **58** |
| zenpress | plugin | 0 | 0 | 0 | **13** |
| anrh-theme | theme | 0 | **21** | 0 | **82** |
| atelierdudome-theme | theme | 0 | 0 | 0 | 0 |
| basecoat | theme | 0 | **4** | 0 | 0 |
| basecoat-gp | theme | 0 | **5** | 0 | 0 |
| holdmywp-theme | theme | 0 | 0 | 0 | **25** |
| holidayinarles-theme | theme | 0 | 0 | 0 | **6** |
| le-bal-des-temps-daeli-theme | theme | 0 | **25** | 0 | **17** |
| peashup-theme | theme | 0 | 0 | 0 | **43** |
| tdf-theme | theme | 0 | **8** | 0 | **66** |
| trolinenn-theme | theme | 0 | 0 | 0 | 0 |
| **total** | | **0** | **65** | **0** | **477** |

Methods: `phpcs --report=json` at the project's own lint paths against the
generated ruleset plus the two standards; `phpstan --error-format=json
--memory-limit=1024M` over `_phpstan_paths()` — **which excludes the test tree**,
a distinction that cost one wrong first measurement.

### The phpcs 65 was not a cost

63 of them were **one declaration**: six themes carried `Requires PHP: 5.7` in
`style.css` — a PHP release that has never existed — beside `"php": ">=7.4"` in
`composer.json`. `testVersion` follows the header, so PHPCompatibilityWP reported
every `void` return type, every nullable type and every `mb_chr()` call against a
floor those themes could not have run on. The other 2 were real: one
left-associative ternary in `updatronix`, deprecated in PHP 7.4 and removed in
8.0, now parenthesised.

Fix: seven one-word declarations, plus `php-floor` — a check that compares the
header to `composer.json`, which is the check that would have caught it in a
second. **phpcs is now 0 errors in all thirteen.**

## 4. The decisions, and where they are recorded

`DESIGN.md` changes by ADR **and** an edit in the same commit (ADR 0015), so each
of these is a new ADR plus the section it decides.

| ADR | decides | touches |
|---|---|---|
| **0017** | the toolchain is pushed to its published maximum: PHPCS gains `PHPCompatibilityWP` + `VariableAnalysis`; PHPStan gains `+strict-rules` + `deprecation-rules` at level 8. `bleedingEdge` off, level 9 off (measured, 228 errors). VIP is **out** — written for WordPress.com VIP hosting, fired on a plain child theme — so `automattic/vipwpcs` leaves the floor list and every `composer.json` | DESIGN §6, TOOLCHAIN floor |
| **0018** | `.config/phpstan.neon` becomes `owned` and **generated**, with a seeded `.config/phpstan-project.neon` as the escape hatch — the same pair `phpcs.xml` / `phpcs-project.xml` already make. The plugin `bootstrapFiles:` line comes from a `Project` fact | DESIGN §2, MANIFEST §2/§3 |
| **0019** | a `merge` template may declare keys to delete, under the reserved `x-harness` key, including `.` for the document root. Named keys only, never a pattern; reported; idempotent; a template may not write and delete one key | DESIGN §2, MANIFEST §4 |

## 5. The generator changes

| file | what |
|---|---|
| `sources/php/phpstan.neon` | **new** — `owned`; three includes, `level: 8`, a conditional `bootstrapFiles:` |
| `sources/php/phpstan-project.neon` | **new** — `seed`; the project's own parameters, with the rules of thumb in its header |
| `sources/php/config__phpcs.xml` | references `WordPress` + `PHPCompatibilityWP` + `VariableAnalysis` |
| `sources/common/merge/package.scripts.{plugin,theme}.json` | declares **no** front-end package; carries the `x-harness.remove` list |
| `sources/common/runtime/bin__harness` | `automattic/vipwpcs` off `HARNESS_DEV_REQUIREMENTS` |
| `harness/render.py` | `HARNESS_KEY`, `ROOT`; `split_harness_directives`, `remove_keys`, `outstanding_removals`, `_as_object`, `_dump` |
| `harness/sync.py` | `_apply_merge` pops the reserved key, applies deletions, reports `removed:` |
| `harness/project.py` | `has_phpstan_bootstrap`; `header_php_min` **and** `composer_php_min` kept apart; `PROJECT_PHPSTAN_BOOTSTRAP` |
| `harness/sources.py` | the two new sources declared |
| `harness/inspect.py` | 8 checks → **13**: `phpstan-floor`, `phpcs-floor`, `script-target`, `front-end-shadow`, `php-floor`; `front-end-version` deleted (nothing is declared, so nothing can disagree) |
| `tests/test_{sources,sync,render,inspect}.py` | **+52 cases**, 369 → 421 |

### Why nothing front-end is declared — measured, not argued

The first version of the merge declared `@wordpress/eslint-plugin`,
`@wordpress/stylelint-config`, `@wordpress/prettier-config` and a `wp-prettier`
alias, at the versions `@wordpress/scripts` pins. Both halves of that turned out
to be actively harmful, and both were caught by running it:

```
# 1. three of them carry peers
npm error dev @wordpress/stylelint-config@"^26.0.0" from the root project
npm error Conflicting peer dependency: stylelint@17.15.0
npm error   peer stylelint@"^17.14.1" from @wordpress/stylelint-config@26.0.0

# 2. the one whose peer looks harmless still breaks `format`
$ npx wp-scripts format probe.js
Incompatible version of Prettier was found in your project
```

Declaring `@wordpress/prettier-config` makes npm hoist a **bare** `prettier` to
the root to satisfy its peer, and a root `prettier` is exactly what
`wp-scripts format` refuses. Four projects failed that probe. So the merge
declares `@wordpress/scripts` and nothing else, and **deletes** the shadows.

## 6. The migration, and its order

The ordering is the part that matters, and it is in `docs/MANIFEST.md` §3 step 6
as a procedure rather than a story.

1. **Before the first sync**, each project's own PHPStan parameters
   (`ignoreErrors` ×13, `scanFiles` ×3, `scanDirectories` ×1, `paths` ×1,
   `treatPhpDocTypesAsCertain` ×3) were moved into `.config/phpstan-project.neon`.
   The seed writes only a file that is absent, so a project that has one keeps
   it. `level` and `bootstrapFiles` stay behind — the generated file owns those.
2. `harness sync` — 52 files written across the thirteen projects.
3. `composer remove --dev automattic/vipwpcs` and `npm install` in each.
4. Three projects whose lock still pinned a bare `prettier` needed a clean
   re-resolve (`rm -rf node_modules package-lock.json && npm install`).

**The proof that nothing was lost** — level 8 + the WordPress extension + each
project's *own* parameters, with no strict rules, on all thirteen:

```
plugins/updatronix               0      themes/atelierdudome-theme       0
plugins/updatronix-pro           0      themes/basecoat                  0
plugins/zenpress                 0      themes/basecoat-gp               0
themes/anrh-theme                0      themes/holdmywp-theme            0
themes/holidayinarles-theme      0      themes/le-bal-des-temps-…        0
themes/peashup-theme             0      themes/tdf-theme                 0
themes/trolinenn-theme           0
```

## 7. What the newly-wired rules found

Four defects, none of which any gate could have reported the day before.

1. **`Requires PHP: 5.7`** in six themes' `style.css` (see §3). The corrected
   `php_min` propagated: the `PHP **5.7+**` line in each README corrected itself
   on the next sync.
2. **Four projects' JS was formatted by plain Prettier, not WordPress's fork.**
   They resolved a bare `prettier`, so the linter agreed with itself. The moment
   `wp-prettier` won, `prettier/prettier` reported **105 problems in
   `peashup-theme` alone** — the WordPress space-inside-parentheses style the
   linter had been claiming to enforce all along. `npm run format` applied it in
   zenpress, peashup-theme, holdmywp-theme and tdf-theme.
3. **`updatronix-pro` called a static method on an instance, seven times** —
   `$this->normalize_domain( … )` and `$this->api->normalize_domain( … )`, where
   `normalize_domain` is `public static`. PHP tolerates it; now `self::` and
   `Updatronix_Pro_License_API::`.
4. **Two themes advertised PHP 7.4 compatibility while their `style.css`
   headers said `5.7`** — the same defect as (1), seen from the documented side.

## 8. Clearing the findings: the conventions

The rules are `phpstan-strict-rules` and PHPCompatibility, so the fix is an
explicit comparison, and its shape depends on the type. The message names the
type, which is the whole reason to read it rather than the line.

| the value is | write |
|---|---|
| `array` | `array() === $x` / `array() !== $x` |
| `int\|false`, `string\|false` | `false === $x` |
| `string` | `'' !== $x` |
| `mixed` | `(bool) $x`, or `isset( $x ) && '' !== $x` when the key may be absent |
| `object\|false\|null` | `instanceof` the class — narrowing one branch leaves the others |
| `preg_match()` | `1 === preg_match( … )` |

Three provably-safe passes are **mechanically iterated to a fixpoint**, each
driven by PHPStan's own output for that line, so a step that is not safe there is
never taken:

1. `empty( X )` → `! (bool) ( X ?? null )` — exact for every `X`, including an
   absent one, which is why it is the right first move.
2. drop a `?? null` PHPStan calls redundant (`nullCoalesce.variable` /
   `.property`);
3. drop a cast PHPStan calls useless (`cast.useless` — the target type is
   already its type).

Then the judgement cases by hand. `docs/MANIFEST.md` §3 step 6 carries all five
traps; the three that cost the most time here:

- **Replacing `empty()` on a superglobal turns a *check* into a *read.*** WPCS
  exempts `isset()`/`empty()` because they only look; an explicit read of
  `$_POST[…]` is then flagged twice. The fix is
  `sanitize_text_field( wp_unslash( … ) )` into a local, plus a
  `phpcs:ignore …NonceVerification.Missing` that says why, on the reading line.
- **`(bool)` casts hide type information.** `! empty( $x )` narrowed a `mixed`;
  `! (bool) $x` does not, and `foreach` then reports `foreach.nonIterable`. Where
  a value is `mixed` because its helper is untyped, **type the helper** — a
  native return type removed 8 findings *and* the 4 consequences in
  `peashup-theme`, and turned the casts beside it into `cast.useless`.
- **For `$matches` out of `preg_match()`, use `array() === $matches`** — the
  narrowing is the point, and it is what makes `$matches[1]` a known key again.

## 9. Where the campaign stands

| project | phpstan strict before | after |
|---|---|---|
| zenpress | 13 | **0** |
| le-bal-des-temps-daeli-theme | 17 | **0** |
| holdmywp-theme | 25 | **0** |
| peashup-theme | 43 | **0** |
| updatronix-pro | 58 | **0** |
| tdf-theme | 66 | **0** |
| anrh-theme | 82 | **54** |
| updatronix | 167 | 167 |
| atelierdudome-theme · basecoat · basecoat-gp · holidayinarles-theme · trolinenn-theme | 0 | 0 |

**phpcs errors: 0 in all thirteen. PHPStan strict: 0 in eleven of thirteen.**
Remaining: **anrh-theme 54** (the mechanical passes ran; the judgement cases are
left) and **updatronix 167** (untouched).

The remainder is one procedure applied file by file, and it changes no generator
source. It is Step 5 of the plan in the design, not a defect.

## 10. Verification already run

| what | command | result |
|---|---|---|
| the generator's suite | `python3 -m unittest discover -s tests -t .` | **421 tests, OK** |
| generated output matches sources | `./bin/harness sync --check` | **in sync.** |
| phpcs, all thirteen | per-project `phpcs --standard=.config/phpcs.xml` | **0 errors** |
| behaviour, a plugin | `updatronix-pro/bin/harness test` | **146 tests, 443 assertions, OK** |
| behaviour, a plugin (DB) | `zenpress/bin/harness integration` | **10 tests, 185 assertions, OK** |
| the front end, all thirteen | `npm run lint` · `npm run lint:css` · the `format` probe | **green** |
| the build and the archive | `npm run build` · `bin/harness zip` (basecoat) | build byte-identical; **30 entries verified** |
| no legacy toolchain, all thirteen | `find` for the twelve legacy names | **nothing** |
| every script's first word | `package.json` scan | `wp-scripts` 91 · `bash` 84 · `composer` 13 · `npm` 13 |
| the two checks that would catch it | `inspect.py` `legacy-toolchain` + `script-target` | **0 findings, fleet-wide** |
| the level-8 baseline, all thirteen | phpstan with own parameters, no strict rules | **0** |
| no stray artefacts | `git status --porcelain` per project | only the 13 new `.config/phpstan-project.neon` |

## 11. What this round did not do

- **anrh-theme's remaining 54 and updatronix's 167** (§9).
- **`docs/ETAT-DES-LIEUX.md` is stale on purpose.** Its own header says it is
  dated and carries the command that produced each figure; several have moved.
- **`docs/PLUMBING-TASKS.md` and `PLUMBING-CONTROL.md`** are the register and
  playbook of an earlier pass. Their quoted figures were true when taken.
- **Nothing is committed.** The generator's tree carries 16 modified files and 5
  new ones; every project is left fully staged for the owner, as ADR 0002's
  workflow requires.
- **The archives were regenerated** — `basecoat.zip` during the `zip` smoke test.
  It is not tracked, so nothing entered git.
