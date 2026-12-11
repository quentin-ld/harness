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
| `phpunit/phpunit` | `^9.6` | **pinned deliberately** — see below |
| `yoast/phpunit-polyfills` | `^2.0` | so one suite runs across PHPUnit versions |
| `infection/infection` | `^0.35` | the only objective detector of a tautological test |

### npm

| package | range | why |
|---|---|---|
| `@wordpress/scripts` | any | the bundle, lint, format and Vitest, all of it WordPress's — and the rules, which a project does **not** re-declare |
| `vitest` · `vite` · `jsdom` | as `@wordpress/scripts` needs | the JS unit suite; `test-unit-js` resolves them from the project |

### What is deliberately **not** declared, and why

`eslint`, `stylelint`, `prettier`, `@wordpress/eslint-plugin`,
`@wordpress/prettier-config` and `@wordpress/stylelint-config` — and the
`"prettier"` key that names the last one. Every one of them is something
`@wordpress/scripts` already ships, and a project's copy is the one that wins:
`wp-scripts` resolves `eslint` from the project, and `wp-scripts format` exits 1
unless the resolved package is named `wp-prettier`. A project pinning its own
`@wordpress/eslint-plugin` installs a second copy of the ruleset that the config
being used does not read.

Declaring them is not merely redundant, it is a resolution hazard. Both halves
were measured while applying ADR 0017, in that order:

```
# 1. the peer conflicts — three of them carry peers
npm error Found: @wordpress/stylelint-config@24.2.0
npm error dev @wordpress/stylelint-config@"^26.0.0" from the root project
npm error Conflicting peer dependency: stylelint@17.15.0
npm error   peer stylelint@"^17.14.1" from @wordpress/stylelint-config@26.0.0

# 2. and the one that does not still breaks `format`
$ npx wp-scripts format probe.js
Incompatible version of Prettier was found in your project
You need to install the 'wp-prettier' package to get code formatting compliant
with the WordPress coding standards.
```

The second one is the interesting one. `@wordpress/prettier-config` peers only on
`prettier >= 3`, which sounds harmless — but declaring it makes npm hoist a
**bare** `prettier` to the root to satisfy that peer, and a root `prettier` is
exactly what `wp-scripts format` refuses. Four projects failed the probe that
way. So `prettier` is on the removal list **and** the `"prettier"` key goes with
it: with neither, `wp-scripts format` passes `--config` to the
`@wordpress/prettier-config` its own tree resolves, which is the same config by
the same vendor, and there is nothing left to disagree.

They are all on the merge's removal list instead, and `harness/inspect.py`
reports one that comes back.

### Behind both

| | |
|---|---|
| PHPStan level | **8**, in a **generated** `.config/phpstan.neon` (ADR 0018); a project's exceptions go in `.config/phpstan-project.neon` |
| Container | DDEV, PHP 8.4, MariaDB 11.8, WP-CLI 2.12.0 |
| Composer plugins answered | `dealerdirect/phpcodesniffer-composer-installer: true` · `infection/extension-installer: false` |

### How to write a condition, and why the cast is the wrong default

`phpstan-strict-rules` reports a non-boolean operand in `if`, `elseif`, `?:`,
`while`, `do-while`, `!`, `&&` and `||` — eight rules that all say the same
thing: a value being truthy is not the value being `true`, and the code should
say which one it means. Two spellings satisfy every one of them. **Only one of
the two can be tested**, and that is the whole rule.

> **When the operand's type is known and is not string-like, the fix is the
> explicit comparison, never a bare `(bool)` cast. The cast is for a `mixed` or
> unknown operand — and even there, only where a test can reach a non-numeric
> string.**

| the operand is | write | and not |
|---|---|---|
| `int`, or anything numeric | `0 !== $x` | `(bool) $x` |
| `string` | `'' !== $x` | `(bool) $x` |
| nullable | `null !== $x` | `(bool) $x` |
| `array` | `count( $x ) > 0`, or `array() === $x` when the narrowing is the point | `(bool) $x` |
| `mixed` — a WordPress getter, an option, a superglobal | `(bool) $x`, or `isset( $x ) && '' !== $x` when the key may be absent | — |

**The reason is not style, it is that a cast has no twin.** On an `int`, a
`bool`, an `array`, `null` and a numeric string, `(bool) $x` and `(int) $x` have
exactly the same truthiness. `bin/harness counterfactual` substitutes the one
for the other — `(bool)` → `(int)` is the first pattern an affected line matches
— and Infection's `CastBool` deletes the cast outright. Both are **equivalent
mutations** on those operands: no test can kill either without asserting
something untrue about the type. So the cast is not a weaker fix than the
comparison, it is an *unsatisfiable* one: the line can never go green, and the
person who wrote it will look for the fault in their test.

An explicit comparison does not have this property. `0 !== $days` and
`0 === $days` take different branches, `'' !== $clean` and `'' === $clean` take
different branches, `count( $x ) > 0` and `array() === $x` are not the same
question — so a test that reaches the operand kills the twin, and the gate means
something. `(bool) preg_match( … )` has its own canonical spelling, `1 ===
preg_match( … )`, for the same reason.

**Where the cast is right, and it is a narrow place.** A cast is killable when
the operand can hold a **non-numeric string**, because `(bool) 'v1'` is `true`
while `(int) 'v1'` is `0`. That is the only shape where the twin differs, and it
is the shape a faithful test can supply. It is why `updatronix`'s
`sanitize_version()` keeps its cast — see the fourth line below — and why the
fixture feeding it has to carry a letter-leading version rather than a numeric
one.

Four lines were reformed in the round that raised the floor, one per shape, and
they are the worked example:

| shape | the line, as it now reads |
|---|---|
| `int` | `updatronix` `class-updatronix-autoupdatedelay.php:123` — `max( 1, min( 365, 0 !== $days ? $days : 1 ) )`, not `(bool) $days` |
| `string` | `updatronix` `class-updatronix-security.php:147` — `mb_substr( (bool) $clean ? $clean : '', 0, 64 )`, where the fixture carries `v1.2.3`, so the cast is killable |
| `array` | `updatronix-pro` `class-updatronix-pro-license-handler.php:117` — `! is_array( $raw_option )` and then `count( $raw_option ) < 1`, two returns, because `! (bool) ( $x ?? null ) \|\| ! is_array( $x )` sends both cases down one silent exit |
| `mixed` | `updatronix-pro` `class-updatronix-pro-license-storage.php:125` — `! (bool) ( $data ?? null ) \|\| ! is_array( $data )`, which is the cast doing the job it is for: the first narrowing of a `get_site_option()` result |

`docs/MANIFEST.md` section 3 carries the same table from the other side — what
to write once PHPStan has named the finding — and
`.agents/skills/test-author/SKILL.md` links here from the step where you write
the test that has to kill it. The two are one rule: the comparison is what makes
a test possible, and the test is what makes the floor worth having.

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
*Installed* was all they were until ADR 0017: the generated ruleset referenced
none of them. See "The raise to the published maximum" below.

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

**All seven are at zero.** 144 findings closed, and every project passes all
seven gates: `lint:wpcs`, `lint`, `antipatterns`, `test`, `integration`,
`build`, `zip`.

A theme passes four of them (ADR 0009): `lint:wpcs`, `lint`, `build` and `zip`.
It runs no `antipatterns`, `test` or `integration` — those belong to the test
layer a theme does not carry. The table below is measured on the seven adopted
projects as they were before the split; the PHPStan figure is unchanged by it.

| project | at 8 | what it was |
|---|---|---|
| updatronix | **0** | 28 |
| updatronix-pro | **0** | 25 |
| zenpress | **0** | 1 |
| basecoat | **0** | 0 |
| basecoat-gp | **0** | 0 |
| holdmywp-theme | **0** | 53 |
| peashup-theme | **0** | 32 |

**What the 144 actually were.** Roughly a third real, a third the type system
asking to be told what it cannot infer, and a third documentation that had
drifted — and the third category is the one to remember, because it is the one
no gate was looking for:

| kind | count | example |
|---|---|---|
| real defect | ~30 | `get_term_link()` returning `string\|WP_Error` passed to `esc_url()`; `preg_match()` offsets indexed without checking the match; `wc_get_order()` typed `WC_Order\|WC_Order_Refund` where `get_order_number()` is not on the refund class |
| type declaration | ~80 | `object` where `$wpdb` returns `stdClass`; 132 missing return types; 17 iterable value types on WordPress payloads |
| documentation drift | ~34 | `'WordPress'` where the code returns `'wordpress'`; `array<string, string>` where the values can be arrays; a fixed array shape a failure path contradicts; `int[]` for a function returning `WP_Post` |

The documentation third is why `documentation` is a skill now. WPCS checks that
a docblock is shaped right and nothing checks that it is true, so these had been
wrong for releases with every gate green.

**One gate is still missing and it is the one that would have caught them.**
`harness/inspect.py` has twenty-four checks and none compares a docblock to the code
it describes. `bin/harness prose` reports a comment-only diff, which is the other
half of the same problem. zenpress went from 1 to 0 by correcting two docblocks:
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
Nine of its twenty-four checks are floor-related or become so:

- **`phpstan-level`** — a project below the floor. Added with this document.
- **`package-json`** — `version` that is not a string, or `type: module`, both of
  which stop `@wordpress/scripts` working.
- **`stale-lock`** — a lock that does not record the manifest beside it:
  Composer's `content-hash` is not the hash of `composer.json`, or an npm lock's
  root dependency maps disagree with `package.json`. It compared mtimes until
  2026-09-27, when the fleet showed a clock is wrong in both directions at once
  — nine themes reported for a `sync` that had changed nothing a lock records,
  and `anrh-theme` stale and unreported because its two files share an mtime to
  the second.
- **`legacy-toolchain`** — a private ESLint, Stylelint or Prettier config, a
  gulp or esbuild file, PHP-CS-Fixer, or a `webpack.config.js`, sitting beside
  the WordPress tooling. Added when the front-end scripts moved under the merge
  (section 8). It matters most for the six deferred projects: they are deferred
  *because* they carry this, and adoption should say so rather than sync a
  harness on top of a toolchain that ignores it.
- **`phpstan-floor`** and **`phpcs-floor`** — the generated config no longer
  names what the floor installs. Added with ADR 0017, and they are the checks
  that would have caught the whole problem: `phpcs -i` listed `PHPCompatibilityWP`
  and `VariableAnalysis` in every project while the generated ruleset referenced
  `WordPress` alone, and `phpstan-strict-rules` was installed in all thirteen and
  included in none.
- **`php-floor`** — the PHP floor declared twice, in the header and in
  `composer.json`, with the two disagreeing. Six themes carried `Requires PHP:
  5.7`, a version that has never existed; the cost stayed invisible until ADR
  0017 referenced `PHPCompatibilityWP`, whose `testVersion` is built from the
  header.
- **`script-target`** — a `package.json` script naming a `.config/` file the
  project does not have. `legacy-toolchain` looks for the *files*; the residue
  ADR 0019 was written for is the *references* to files a migration deleted, and
  a reference is not a file.
- **`front-end-shadow`** and **`front-end-version`** — one check, two reports: a
  front-end devDependency that shadows what `@wordpress/scripts` ships, or one
  that disagrees with the range `@wordpress/scripts` pins. Measured before ADR 0017: three majors of
  `@wordpress/eslint-plugin`, two of `stylelint`, and five projects resolving a
  bare `prettier`, which stops `wp-scripts format` outright.

The rest check declarations that have nothing to do with the toolchain but the
same failure mode: a PHPUnit suite naming a directory with no test in it, a
`composer.json` named after a different project, a theme loading its parent's
text domain, tests on disk with no config pointing at them, and — the other
direction from `script-target` — **`script-reference`**, a file that tells a
reader to run an `npm` script the project does not declare. ADR 0019 made the
merge delete the keys it supersedes; this is the reference that outlives the
script it names, and it is the one of the twenty-four that failed a pipeline.

**`graft-block`** is the same family one step further out: a project whose
`AGENTS.md` never tells the agent that a code graph exists — or that the command
which builds one is `bin/harness graft`, not a bare `graft`. `graft init` owns
that region and the harness only reads it (ADR 0026), because a rule an agent is
never told about is a rule that is skipped silently, which is what twelve of
fourteen projects did while every gate was green.

**`theme-json-matches-schema`** and **`inline-budget`** are the block theme's pair
(ADR 0041): the first validates `theme.json` against the trunk schema vendored
through `mirrors/` — the project's own `$schema` gives a standalone editor the
same answer live — and the second sums `assets/blocks/*.css` against the
~40 KB page budget core inlines before falling back to external files. The
schema check gates; the budget reports, because crossing it triggers the
designed fallback rather than a defect.

---

## Front-end tooling: one tool per language

`@wordpress/scripts` owns lint, format and build for every project, and the
scripts that drive it are **generated** into `package.json` by the merge. A
generated script cannot point at a private config, and a hand-written one could:
zenpress's `lint` ran `eslint --config .config/.eslintrc.js`, its `format` ran
`prettier --config .config/.prettierrc.js`, and its ruleset reported **649**
problems where the WordPress preset reports **650**. The looser config was the
one enforcing the standard, which is the whole failure mode this section exists
to close.

Three rules, each one learned the hard way.

**No `--config`.** The paths differ per project and are derived, not configured:
`project.detect_asset_dirs` walks for front-end sources and
`project.detect_build_targets` derives the entries. Adding a bundle is a change
to the tree, not to the generator.

**`--max-warnings=0` on both linters.** A warning is a failure. A linter that
reports and exits 0 is a linter nobody reads.

**One tool per language.** Prettier owns the scripts; Stylelint owns the
stylesheets. They cannot both own SCSS — `@wordpress/prettier-config` removes
the blank line before a nested rule and `@wordpress/stylelint-config` requires
it, so running both makes each undo the other. Measured on zenpress: `format`
reintroduced all 32 errors `lint:css:fix` had just cleared, in both orders.

### `wp-scripts` has no format check, and does not need one

`@wordpress/scripts/scripts/format.js` passes `--write` to Prettier
unconditionally and accepts no `--check`. So `npm run format` is a **fixer**, and
it is deliberately **not** in the pre-push gate — a gate must not edit the tree
it is judging.

It does not need to be. `@wordpress/eslint-plugin` runs `prettier/prettier` as
an **error**, so `npm run lint` already fails on unformatted code. That is not
inference: 649 of the 650 problems the native config found in zenpress were that
one rule.

### Packaging

`bin/harness zip` runs `wp dist-archive`, the official command, which reads
`.distignore`. It installs the command on demand — `wp-cli/dist-archive-command`
v3 needs WP-CLI ^3.0 and v2.0.1 does not, so the pin is `v2.0.1` and
`HARNESS_DIST_ARCHIVE` overrides it — because the package lands in the container
user's home, which `ddev restart` does not preserve.

Two `.distignore` rules, both learned by shipping a broken archive:

- **No leading slash.** `dist-archive` compiles each line to
  `zip --exclude '*/<line>'`. `/build` becomes `*//build/*` and matches nothing;
  three Infection artifacts shipped that way with the command reporting success.
- **No bare `build`.** In a zip pattern `*` crosses `/`, so an unanchored
  `build` matches `assets/build/index.js` as readily as `build/infection.json`.
  Adding it to stop the reports shipping also stopped the compiled CSS and JS.
  The reports moved to `.cache/` instead.

`cmd_zip` therefore **verifies the archive it just built**, anchored to the
archive root, and fails on a leak. It is the only reason the second rule was
caught — nothing about the command's exit status said so.

## The raise to the published maximum (ADR 0017, 0018, 0019)

The floor above installed the strict packages from the day it was written, and
the generated configuration referenced none of them. `.config/phpcs.xml` named
`WordPress` alone, so its `testVersion` was inert — PHPCompatibility is a
standard that has to be referenced, not a config that switches on — and
`.config/phpstan.neon` included only `szepeviktor/phpstan-wordpress`. The
packages were on the floor and nothing ran them.

ADR 0017 wires them in: `PHPCompatibilityWP` and `VariableAnalysis` into the
generated PHPCS ruleset, `phpstan-strict-rules` and
`phpstan-deprecation-rules` into a generated `.config/phpstan.neon` (ADR 0018).
`WordPressVIPMinimum` is **out**, and `automattic/vipwpcs` with it: it is written
for WordPress.com VIP hosting and it fires on a plain child theme, so the package
leaves the floor list and every `composer.json` rather than sitting installed and
referenced by nothing.

### What the raise costs, measured before anything was changed

This is step 3 of "Raising the floor" below, run on all thirteen. The gate
columns are the fleet's state and they are green — the WPCS `WordPress` ruleset
reports 0 errors everywhere and PHPStan level 8 reports 0 everywhere.

| project | kind | phpcs gate | phpcs +strict | phpstan gate | phpstan +strict |
|---|---|---|---|---|---|
| updatronix | plugin | 0 | **2** | 0 | **167** |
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
| **total** | | **0** | **65** → **0** | **0** | **477** → **221** |

The 221 is a dated reading, not a threshold: measured 2026-09-26, `anrh-theme`
at 54 and `updatronix` at 167, the other eleven at zero.
`docs/strictness-round.md` carries the per-project record and the method.

phpcs counts are errors. The strict ruleset also raises warnings — 121 across the
fleet — and a warning does not fail the gate, because `ignore_warnings_on_exit`
is 1.

**The phpcs column turned out not to be a cost at all.** 63 of the 65 were one
declaration: six themes carried `Requires PHP: 5.7` in `style.css` — a PHP
release that has never existed — beside `"php": ">=7.4"` in `composer.json`, and
`testVersion` follows the header. PHPCompatibilityWP reported every `void` return
type, every nullable type and every `mb_chr()` call against a floor those themes
never claimed to support and could not have run on. The fix was to correct seven
one-word declarations, not to rewrite 63 call sites. The remaining 2 were real:
one left-associative ternary in `updatronix`, deprecated in PHP 7.4 and removed
in 8.0, now parenthesised — the sniff's own advice.

Both halves are now **0 across all thirteen**, and the check that would have
caught the declaration is `php-floor` in `harness/inspect.py`.

Measured with `phpcs --report=json` over each project's own lint paths against
the generated ruleset plus the two standards, and `phpstan --error-format=json
--memory-limit=1024M` over its own analysis paths against a temporary config
including the two rule packages. Both gate columns are 0, which is the fleet's
current state.

**The 477 is one shape, not 477 defects.** Every finding carries a
`phpstan-strict-rules` identifier, and seven of them are almost the whole story:

| identifier | fleet | what it is |
|---|---|---|
| `empty.notAllowed` | 139 | `empty()` is asked what it means; the strict rule wants an explicit comparison |
| `cast.useless` | 107 | a cast the type system already knows the answer to |
| `booleanNot.exprNotBoolean` | 74 | a value that is truthy rather than `true`, negated |
| `ternary.condNotBoolean` | 48 | the same, in a ternary |
| `if.condNotBoolean` | 47 | the same, in an `if` |
| `booleanAnd.leftNotBoolean` · `.rightNotBoolean` | 19 · 15 | the same, in a conjunction |
| the remaining nine identifiers | 28 | `arrayFilter.strict`, `staticMethod.dynamicCall`, `varTag.type`, `property.notFound`, `elseif.condNotBoolean`, `booleanOr.left`/`.rightNotBoolean`, `notEqual.notAllowed`, `function.strict` |

**`phpstan-deprecation-rules` contributed zero findings in all thirteen
projects.** That is worth knowing on its own: nothing in this fleet calls a
deprecated WordPress or PHP API today. It stays on the floor because the first
such call should fail a gate rather than be found later.

### The same pass, on the front-end side

`@wordpress/scripts` is uniform at **36.0.0** in all thirteen. What it resolves
underneath it is not:

| | plugins | themes |
|---|---|---|
| `eslint` | 9.39.5, 9.39.5, **8.57.1** (`zenpress`) | 9.39.2 · 9.39.4 · 9.39.5 |
| `@wordpress/eslint-plugin` | 25.9.0, 25.9.0, **22.22.0** (`zenpress`) | 27.0.0 |
| `stylelint` | **16.26.1** | **17.15.0** |
| `@wordpress/stylelint-config` | 24.2.0, 24.2.0, **23.42.0** (`zenpress`) | 26.0.0 |
| `prettier` | `wp-prettier@3.9.6` | `wp-prettier@3.9.6` in five, **bare `prettier`** in five |

Three major versions of `@wordpress/eslint-plugin` and two of `stylelint` in one
fleet is three rulesets and two stylelint majors wearing one command name,
depending on which copy resolved first in each project.

The fix is the npm half of the floor doing **less**, not more: those packages are
what `@wordpress/scripts` already ships, and a project's own copy is the one that
wins. So they are on the merge's removal list rather than in its
`devDependencies` — measured above, five projects resolved a bare `prettier`,
which makes `wp-scripts format` exit 1 rather than format, and declaring
`@wordpress/stylelint-config` back fails `npm install` outright. See "What is
deliberately not declared" above.

What the fleet keeps declaring is `@wordpress/scripts`, and one pointer beside
it: `@wordpress/prettier-config` plus the `"prettier"` key that names it.

The leftovers are ADR 0019's: `tdf-theme`'s `package.json` declared `build-js`,
`build-css`, `build-i18n`, `zip-theme` and `lint-js`, each pointing at a
`.config/*.js` the migration deleted, and the `merge` class could not remove
them. It can now.

---

## Raising the floor

A raise is a round of its own, in this order:

1. Add the tool or the level to this document, and to `HARNESS_DEV_REQUIREMENTS`
   or `HARNESS_NPM_REQUIREMENTS` in the runtime if it is installable.
2. Add or adjust the check in `harness/inspect.py`.
3. Measure it against all three projects **before** changing any of them, and
   put the findings in the commit message.
4. Change the projects in one pass, with the measurement as the record of what
   it cost.
5. **Re-measure the fleet after the pass**, with the same command step 3 used by
   hand:

   ```bash
   ./bin/harness lint          # in the generator: every project, one loop
   ```

   It runs each project's own `bin/harness lint`, in the project, and reports
   per project with the elapsed time. It exits non-zero on any finding, and it
   covers the whole registry rather than the projects the rollout has reached —
   the ones a raise breaks are the ones nobody is looking at.

Step 3 is the one that gets skipped and the one that matters. Raising a level
across three projects and fixing what it finds tells you nothing about what
the raise cost, and next time nobody can decide whether the next raise is cheap.

**Step 5 is the one that did not exist, and that is why the last raise reported
itself finished with two projects unfinished.** Step 3 measured all thirteen
before the pass, and the cost table above is that measurement: 477 PHPStan
findings and 65 PHPCS ones. Nothing measured after it. A day later `updatronix`
still carried 167 of those findings and `anrh-theme` 54; `bin/harness lint` had
never been run on either, so only `pre-push` found them — one project at a time,
while someone was pushing. A raise is finished when the command that measures it
says so, and it has to exist before the pass starts, not after.

### The one notch the floor did not take

`strictRules.booleansInConditions` and `strictRules.booleansInLoopConditions`
are the only two parameters in the floor whose canonical fix is a cast with an
unobservable twin: on an `int`, a `bool`, an `array`, `null` or a numeric
string, `(bool) $x` and `(int) $x` are the same test, so the strict rules'
answer to the finding is a line no honest test can kill. The floor is level 8
plus the four packages and it stays there — **the two parameters stay on**, and
the decision is written here rather than left implicit, which is how
`updatronix` reached 167 findings with nothing saying what the right answer was.

It stays satisfiable on two conditions, and both are now in place:

1. **the idiom is written down** — "How to write a condition, and why the cast
   is the wrong default", above: a known non-string operand gets the comparison
   (`0 !== $x`, `'' !== $x`, `null !== $v`, `count( $x ) > 0`);
2. **the gates accept a classified equivalent** — `bin/harness counterfactual`
   reads `// counterfactual: equivalent — <reason>` on the changed line, and
   `DESIGN.md` section 5 records what the mutation gate's MSI floor is expected
   to absorb, and where the classification lives.

The alternative — one notch off, and nothing else needs to move, because those
two parameters gate the eight rules in
`vendor/phpstan/phpstan-strict-rules/src/Rules/BooleansInConditions/` — is **not
taken**. The measurements that decided it:

- **the fleet is at 0 findings with the rule on.** `./bin/harness lint` in the
  generator, thirteen projects, after this round: nothing. A rule that costs
  nothing today is not the rule to give up.
- **the shape is handleable, measured rather than argued.** On `updatronix`'s
  `class-updatronix-autoupdatedelay.php:123`, put back as
  `(bool) $days ? $days : 1` — the form the rule pushes toward —
  `counterfactual` reports `SURVIVED` and the gate exits 1; the same line with
  the marker reports `CLASSIFIED equivalent` and exits 0; and the idiom's own
  answer, `0 !== $days`, passes both gates with nothing to classify.
- **what the notch would buy back is 203 of the 477 findings** the raise above
  produced (43 %): `booleanNot.exprNotBoolean` 74, `ternary.condNotBoolean` 48,
  `if.condNotBoolean` 47, `booleanAnd.leftNotBoolean` 19, `.rightNotBoolean`
  15, plus `elseif.condNotBoolean` inside the remaining 28. That is the size of
  the strictness being kept, and giving it up deletes checks rather than fixing
  lines.
- **the idiom is a live occurrence, not a hypothesis.** The thirteen projects
  carry **270 `(bool)` casts** in their own source today, in conditions the
  rules accept. The next line of that shape is a real line rather than a thought
  experiment, which is why the rule needed a documented answer instead of a
  quieter configuration.

Nothing changed in `sources/php/phpstan.neon`, so no generated file moved for
this decision and there is no ADR beside 0017/0018: the floor is unaltered, and
what changed is that the reason it is the maximum is written down.
