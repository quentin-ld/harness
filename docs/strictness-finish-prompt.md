# Work order — finish the strictness round, then audit the whole harness plumbing

Paste this file into a fresh agent session. It is the job, and it is
self-contained: read `harness/docs/strictness-round.md` next (the record of the
round so far), then `DESIGN.md` §0–§2 and §6, `docs/TOOLCHAIN.md`, and
`docs/MANIFEST.md` §2–§4. The register you produce is
`harness/docs/strictness-finish-tasks.md`.

Two things to do, in this order: **finish the queue** (Part 1), then **audit the
plumbing, all of it** (Part 2). Part 2 is not ceremonial — it is the part that
decides whether Part 1 landed without breaking something else, and a claim in a
document is the single most likely thing to be wrong.

---

## The job

The owner's instructions that this queue exists to discharge, in his words:

- *Only native WordPress dev tools*, inheriting the tools' own rules, pushed to
  their maximum.
- Packaging is `wp dist-archive` for a plugin **and** a theme; never a custom zip.
- `automattic/vipwpcs` removed entirely — no opt-in, no leftovers.
- *We need to plumb and configure things right* — no two tools fighting, each
  tool told what it needs to know.
- The floor is **8.1**, the compatible window is **8.1 to 8.5**.
- PHP compatibility: use the newest PHPCompatibility available, alpha included,
  *and make it easy to update later*.
- Warnings: **harden exactly** — a PHP warning fails the gate, no exception.

## Starting state — verified 2026-09-26, falsify it before you change anything

| | |
|---|---|
| generator suite | **422 tests, OK** |
| generated output vs sources | `./bin/harness sync --check` → **in sync.** |
| `.config/phpcs.xml` `testVersion` | **`8.1-`**, in all thirteen |
| `.config/phpstan.neon` `phpVersion` | **`80100`**, in all thirteen |
| phpcs errors | **0**, in all thirteen |
| PHPStan strict | **0 in eleven**; `updatronix` **167**, `anrh-theme` **54** |
| generator tree | uncommitted: **16 modified, 8 new** (3 ADRs, `sources/php/phpstan{,-project}.neon`, and the three `docs/strictness-*.md`) |
| projects | fully staged; each carries one untracked `.config/phpstan-project.neon` |

Re-measure every one of those yourself before touching anything. A number here
that no command reproduces is a finding in its own right.

---

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` — WordPress under DDEV,
  `https://harness.ddev.site`, **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`. It owns `sources/`, `harness/*.py`, `tests/`, `docs/`, `rollout.toml`.
  A *sibling* of `wp-content/`, never below it.
- **Thirteen projects** under `wp-content/`: `updatronix`, `updatronix-pro`,
  `zenpress` (plugins); `anrh-theme`, `atelierdudome-theme`, `basecoat`,
  `basecoat-gp`, `holdmywp-theme`, `holidayinarles-theme`,
  `le-bal-des-temps-daeli-theme`, `peashup-theme`, `tdf-theme`,
  `trolinenn-theme` (themes).
- **The host has no PHP, no Node, no `wp`.** Everything goes through DDEV, and
  inside a project through its own runtime: `bash bin/harness <command>`.

## Hard rules

- **Change templates, not output.** Fix `sources/` or the engine, then
  `./bin/harness sync`. A generated file is never hand-edited.
- **Evidence or it is not done.** One line per id in the register, with the
  command and its output, marked `PASS` / `FIXED` / `RECORDED` / `QUESTION`.
- **Never lower a gate.** No relaxed `--max-warnings`, no deleted check, no
  narrowed pattern to make a finding disappear. The one exception is Part 1's
  F2, which *raises* a gate.
- **Never bypass a hook.** `--no-verify` is a hard-rule violation.
- **An exclusion is a decision**: it goes in the project's own
  `.config/phpcs-project.xml` or `.config/phpstan-project.neon`, with a comment
  saying why, and excludes the narrowest thing that covers the case.
- **No new dependency** without an ADR. `pyproject.toml`'s `dependencies` stays
  empty.
- **Deterministic output.** Two syncs of the same input are byte-identical.
- **Tests before sources.** New behaviour gets new tests, and a moving test count
  is explained.
- **Language.** Everything written into the repository is US English.
- **Scratch goes in `.cache/`** (gitignored everywhere) and is cleaned up.

## Your licence

**Part 1, you may:** change the generator and the projects for the queue below,
each with its measurement recorded first.

**Part 2, you may:** repair a bug you can prove, correct a figure a command
contradicts, and delete a file you can prove is dead.

**You may not:** commit a project (the owner does), add a dependency, change a
decision listed at the end of this file, or treat an unfinished campaign as an
audit failure — that is Part 1's job, not Part 2's.

**If you meet a fork this order does not settle**, record it as `QUESTION` with
the evidence and move on.

---

# Part 1 — finish the queue

Order matters: F1 and F2 change what the gates report, so do them before
measuring F3 and F4.

## F1 — PHPCompatibility to the newest, and keep it updatable

Measured by dry run, nothing installed: the alpha pair **resolves**, and it
resolves *without touching any project's `minimum-stability`* if each constraint
carries a stability flag.

```
$ composer require --dev --dry-run --with-all-dependencies \
    "phpcompatibility/phpcompatibility-wp:3.0.0-alpha2@alpha" \
    "phpcompatibility/php-compatibility:10.0.0-alpha2@alpha" \
    "phpcompatibility/phpcompatibility-paragonie:2.0.0-alpha2@alpha"
Package operations: 0 installs, 3 updates, 0 removals
  - Upgrading phpcompatibility/php-compatibility      (9.3.5 => 10.0.0-alpha2)
  - Upgrading phpcompatibility/phpcompatibility-paragonie (1.3.4 => 2.0.0-alpha2)
  - Upgrading phpcompatibility/phpcompatibility-wp    (2.1.8 => 3.0.0-alpha2)
```

Why it exists at all, measured: the installed `php-compatibility 9.3.5` is from
**2019** and its data **stops before PHP 8.0**. Under a deliberately impossible
`testVersion 5.7-`, `mb_str_split()` (7.4) is flagged and `str_contains()` (8.0),
`enum_exists()` (8.1), `ini_parse_quantity()` (8.2), `json_validate()` (8.3),
`array_find()` (8.4) are all **silent**. So a project could call an 8.3 function
and pass every gate in the fleet.

**Do this in the order `docs/TOOLCHAIN.md`'s "Raising the floor" already
prescribes:**

1. Add the three constraints to `HARNESS_DEV_REQUIREMENTS` in
   `sources/common/runtime/bin__harness`. **One place.** Use a caret on the
   prerelease (`^3.0.0-alpha2`, `^10.0.0-alpha2`, `^2.0.0-alpha2`) so the stable
   release is picked up automatically the day it is tagged — that is the owner's
   "make it easy to update later", and it must be one edit, not thirteen.
2. Record the method in `docs/TOOLCHAIN.md`'s floor table, and **an ADR** for the
   dependency move (`DESIGN.md` changes by ADR + edit, ADR 0015).
3. Install it in the thirteen (`bash bin/harness setup` is the documented path;
   confirm it does the upgrade and not just an install).
4. **Measure before fixing**, per the floor rule: run phpcs at each project's
   paths and record the delta. Expect *new* findings — that is the entire point
   of moving.
5. **Look at `phpcs-project.xml` exclusions and any sniff codes in docs.** 10.x
   **renamed error codes**; an exclusion naming a 9.x code silently stops
   applying. `phpcs -s` prints the source of every finding.

**Trap:** `phpcompatibility-wp 3.0.0-alpha2` requires
`phpcompatibility/phpcompatibility-paragonie ^2.0@dev`, which is what failed the
first attempt (`does not match your minimum-stability`). The `@alpha` flag on
each constraint is the fix; do **not** relax `minimum-stability` in a project.

## F2 — make a PHP warning fail the gate

The owner chose *harden exactly, no exception*. Today the generated
`.config/phpcs.xml` carries:

```xml
<!-- Warnings are informational; only errors fail the gate. -->
<config name="ignore_warnings_on_exit" value="1"/>
```

Remove it from `sources/php/config__phpcs.xml` — that is a **raise**, and it is
the only gate change this file sanctions.

Then clear what it exposes. Measured, 121 warnings fleet-wide; the sampled ones:

| project | warnings | what they are |
|---|---|---|
| updatronix | 22 | `UnusedVariable` 20 · `UndefinedVariable` 2 |
| updatronix-pro | 5 | `UnusedVariable` 5 |
| zenpress | 0 | — |
| anrh-theme | 23 | `UnusedVariable` 8 · `FoundAfterLastUsed` 7 · `classFound` 4 · `MissingVersion` 2 |
| tdf-theme | 15 | `FoundAfterLastUsed` 4 · `UnusedVariable` 4 · `DirectQuery` 2 · `NoCaching` 2 |
| holdmywp-theme | 21 | `UnusedVariable` 18 · `UndefinedVariable` 3 |

**The unused ones are mostly WordPress hook callbacks declaring parameters they
never read — and PHP lets a callback accept *fewer* parameters than the hook
passes.** So the fix is deleting them from the signature, not an exception, and
it is mechanical. `UndefinedVariable` is not cosmetic: it is a real bug class
(one instance in this fleet was a variable used before assignment).

## F3 — `anrh-theme`: 54 left

The three mechanical passes have **already** run here, so what remains is the
judgement set, and each finding's message already names the type:

```
booleanNot 17 · if 15 · ternary 12 · booleanOr 3 · arrayFilter.strict 2 ·
booleanAnd 2 · cast.useless 2 · elseif 1
```

Write the comparison from the type: `array` → `array() === $x`; `int` → `0 !== $x`;
`mixed` → `(bool) $x` (or `isset( $x ) && '' !== $x` when the key may be absent);
`WP_Post|null` / `DOMElement|null` / `DOMNode|null` → `null === $x`;
`object|false|null` → `instanceof`; `preg_match()` → `1 === …`. `docs/MANIFEST.md`
§3 step 6 is the full table.

## F4 — `updatronix`: 167 left

```
cast.useless 76 · empty.notAllowed 30 · ternary 25 · if 12 · booleanNot 7 ·
booleanAnd 8 · arrayFilter.strict 4 · varTag.type 3 · property.notFound 2
```

**106 of those fall to the mechanical layer** before any hand work. Re-implement
it if `/tmp` is empty — it is small, and it must be driven by PHPStan's own
output so a step that is not safe on a line is never taken there:

1. `empty( X )` → `! (bool) ( X ?? null )`, then collapse `! ! (bool)` to `(bool)`;
2. drop a `?? null` PHPStan calls redundant (`nullCoalesce.variable` / `.property`);
3. drop a cast PHPStan calls useless (`cast.useless`).

Iterate to a fixpoint, then hand-fix what is left (`varTag.type` and
`property.notFound` are documentation and type facts, not truthiness).
**Watch for new non-strict identifiers appearing after a pass** —
`nullCoalesce.*`, `offsetAccess.notFound`, `foreach.nonIterable`,
`method.nonObject` mean a pass removed information rather than a finding.

## F5 — the documents

- **The floor change (7.4 → 8.1) is a decision**: an ADR, plus the edits in
  `DESIGN.md` §6 and `docs/TOOLCHAIN.md`'s floor table. State the fleet floor
  (**8.1**), the compatible window (**8.1–8.5**), and that PHPStan is now told
  the floor rather than left at the container's PHP.
- **The window's encoding:** the generated value is `testVersion = 8.1-` —
  open-ended, "8.1 and every version after". If the owner wants the upper bound
  pinned it is the closed form `8.1-8.5`; **record which one is in force and
  why**, because the design currently generates the open form.
- **`phpVersion` is wired** (§ below) — record it in the floor table with the
  measurement that it cost nothing, and why: at a 7.4 floor PHPStan missed
  `str_contains()`, and at 8.1 that call is legal, so there is nothing to miss.
- Correct any figure in `docs/strictness-round.md` that your measurements
  contradict. It is a record, so figures may be *dated* — but a claim that is
  simply wrong is a bug.

## F6 — re-run and re-state

Every count in `strictness-round.md` §9 and §10 and in `TOOLCHAIN.md`'s cost
table, from the tree as it then is.

---

# Part 2 — audit the plumbing

Not just the strictness round. The whole harness. Grouped, one check at a time.

## A — the generator's own plumbing

| id | command | expect |
|---|---|---|
| A1 | `python3 -m unittest discover -s tests -t .` | `OK`; the count is explained if it moved |
| A2 | `./bin/harness sync --check` | `in sync.` |
| A3 | `bash .githooks/pre-commit` | exit 0 (it runs A1 and A2) |
| A4 | `./bin/harness doctor --all` | no traceback; thirteen adopted; only the nine known replicas as noise |
| A5 | `grep -c "dependencies" pyproject.toml` and the empty list | stdlib only |
| A6 | `grep -rn "/home/quentin\|/var/www/html" sources/` | **nothing** — a template may never name a host path (DESIGN §0) |
| A7 | `ls docs/adr \| wc -l` and `grep -n "0017\|0018\|0019" DESIGN.md` | every ADR referenced from the section map that its decision touches |
| A8 | `grep -n "_phpstan_version\|PROJECT_PHPSTAN_VERSION" harness/project.py tests/` | the fact and at least one test asserting it agrees with `PROJECT_PHP_MIN` |
| A9 | `python3 -c "import harness.inspect as I; print(len(I.…))"` or read `inspect()` | the docstring's check count equals the number of checks registered |

## B — the generated sources

Per project, over all thirteen:

| id | check | expect |
|---|---|---|
| B1 | `.config/phpcs.xml` references | `WordPress` + `PHPCompatibilityWP` + `VariableAnalysis`, each once; `testVersion` = the project's declared floor |
| B2 | `.config/phpstan.neon` | three includes + `phpstan-project.neon`; `level: 8`; **`phpVersion` equal to the floor**; no second `level:` |
| B3 | `bootstrapFiles` | present for the three plugins, absent for the ten themes |
| B4 | `.harness/manifest.json` | `.config/phpstan.neon` is `owned`, `.config/phpstan-project.neon` is `seed` |
| B5 | **the lossless-migration proof**: analyse with level 8 + the WordPress extension + the project's own `.config/phpstan-project.neon`, **no** strict rules | **0 findings** in all thirteen. Non-zero means ADR 0018's migration dropped something — the finding of the pass |
| B6 | `phpversion` agreement | `phpVersion` in the generated config equals `PROJECT_PHP_MIN` as digits. Two tools disagreeing about the language is the defect this round was about |

`phpVersion`'s shape: `8.1` → `80100`. PHPStan accepts a value above the PHP it
runs on (verified: `80500` on the 8.4 container is accepted silently), but it
only *knows* up to the data it ships — so the check is "nothing newer than the
floor", which is what the floor means.

## C — the merge

| id | check | expect |
|---|---|---|
| C1 | `grep -rn '"x-harness"' wp-content/*/*/package.json` | **nothing** — the reserved key is consumed by `sync` |
| C2 | per project, the front-end devDependencies | no `eslint`, `stylelint`, `prettier`, `@wordpress/eslint-plugin`, `@wordpress/prettier-config`, `@wordpress/stylelint-config`, and no `"prettier"` key |
| C3 | `wp-content/themes/tdf-theme/package.json` | none of the ten pre-harness script names (`lint-js`, `lint-scss`, `build-css`, `build-js`, `build-i18n`, `lint-php`, `watch`, `watch-scss`, `zip-theme`, `default`) |
| C4 | `./bin/harness sync` twice | the second reports `UNCHANGED` for every `package.json` and `in sync.` |
| C5 | a script of your own, added, synced, restored | a key the project wrote is never on the removal list |
| C6 | `grep -n "remove_keys\|outstanding_removals\|split_harness_directives" harness/*.py` | all three exist and are used by `_apply_merge` |

## D — the fleet's gates

| id | check | expect |
|---|---|---|
| D1 | `bash bin/harness lint:wpcs` per project | **0 errors** in all thirteen |
| D2 | `bash bin/harness lint` per project | clean except Part 1's two campaigns |
| D3 | `npm run lint`, `npm run lint:css` | clean (`--max-warnings=0` is in the scripts) |
| D4 | the `format` probe — **never `npm run format` on the real tree**, it writes: `printf 'const a = {b:1}\n' > .cache/fe/p.js && npx wp-scripts format .cache/fe/p.js && rm -rf .cache/fe` | succeeds. The message *"Incompatible version of Prettier"* means a bare `prettier` was hoisted to the root again |
| D5 | `node -e 'console.log(require("prettier/package.json").name)'` | `wp-prettier`, in all thirteen |
| D6 | `npm run build`, `git status --porcelain \| wc -l` before/after | succeeds and the committed output is unchanged |
| D7 | `bash bin/harness zip` | archive written, verifier prints its entry count and the path lists it checked |
| D8 | `bash .githooks/pre-commit` per project | exit 0 except where Part 1's campaigns remain |
| D9 | `bash .githooks/pre-push` for one plugin and one theme | plugin fails only on the campaign; theme passes (a theme carries no test layer, ADR 0009) |
| D10 | `cd wp-content/plugins/updatronix-pro && bash bin/harness test`; `cd wp-content/plugins/zenpress && bash bin/harness integration` | 146/443 and 10/185, as the record claims |
| D11 | `git -C <project> config --get core.hooksPath` | `.githooks` — the hooks are wired, not merely generated |

## E — linters that might fight

The class the owner asked about. It is designed out; prove it still is.

| id | check | expect |
|---|---|---|
| E1 | the only PHP rewriter is `phpcbf`, and no gate calls it | `grep -rn "phpcbf\|lint:fix" sources/common/hooks/ bin/ .githooks/` returns nothing from a gate |
| E2 | `phpcs --report=diff` per project | prints what `phpcbf` *would* write, without writing. Differs from nothing? That is a finding about the fixer, not the gate |
| E3 | `sources/php/config__phpcs.xml` | `<arg name="extensions" value="php"/>` — PHPCS must never open a `.js` or `.css`, and a test asserts that line |
| E4 | the generated scripts' globs | `format` and `lint` glob scripts only; `lint:css` globs `{scss,css}` only. They cannot claim one file |
| E5 | prettier against a real stylesheet, on a **copy**: `cp <scss> .cache/x.scss && npx wp-scripts format .cache/x.scss && diff` | changed nothing. Measured on basecoat: **0 of 16** stylesheets changed — the "each undoes the other" story about `@wordpress/prettier-config` and `stylelint` is dead, and `DESIGN.md`/`TOOLCHAIN.md` should not still imply it |
| E6 | WPCS vs PHPStan on deprecation: both judge it, from different lists | record that they agree today (both report 0) and that nothing keeps them in agreement |

## F — cleaning

| id | check | expect |
|---|---|---|
| F1 | `find` for `esbuild*`, `gulpfile*`, `webpack.config*`, `zip.js`, `i18n.js`, `build.js`, `*stylelint*`, `.eslintrc*`, `eslint.config*`, `*prettier*`, `*php-cs-fixer*`, `Gruntfile*` under `wp-content/*/*` minus `node_modules`, `vendor`, `.cache`, `.git` | **nothing** |
| F2 | `grep -l "automattic/vipwpcs" wp-content/*/*/composer.json wp-content/*/*/composer.lock` | **nothing** in a fleet project (`wp-content/plugins/plugin-check` is a vendored third-party plugin and may keep its own) |
| F3 | the first word of every `package.json` script | only `wp-scripts`, `bash`, `composer`, `npm` — never `node`, `eslint`, `prettier`, `gulp` |
| F4 | per project `git status --porcelain \| grep '^??'` | only `.config/phpstan-project.neon` |
| F5 | `find wp-content -name "probe*" -o -name "harness-probe"` and `.cache/*/` | nothing you left |
| F6 | `harness/inspect.py`'s `legacy-toolchain` and `script-target`, over the fleet | **0 findings** |
| F7 | archives (`basecoat.zip` and friends) | present is fine, **untracked** is required |
| F8 | `git -C <project> diff --stat` before you finish | your edits are the ones you meant, and nothing else |

## G — the documents

| id | check | expect |
|---|---|---|
| G1 | `grep -n "replaces\|custom .esbuild\|custom .eslint\|custom .stylelint\|custom .zip\|custom .i18n" DESIGN.md` | **nothing.** §6's table is `need \| tool`; its third column read as an inventory of live tools and was misread twice. A `custom …` cell in `DESIGN.md` is a bug in `DESIGN.md` |
| G2 | `grep -n "vipwpcs" DESIGN.md docs/TOOLCHAIN.md harness/inspect.py` | only where it is explained as **removed** |
| G3 | `grep -n "Twenty-four sources" docs/MANIFEST.md` and the table | the count and both new destinations, with the right class |
| G4 | every figure in `strictness-round.md` and `TOOLCHAIN.md`'s cost table | reproduced by a command you ran, or marked as a record taken at a time. A number with neither is a finding |
| G5 | `grep -n "None of these is implemented yet" docs/MANIFEST.md` | **nothing** — that sentence was stale and was corrected |
| G6 | `docs/MANIFEST.md` §3 step 6's trap list | it matches what the code does now, including any trap you had to add |
| G7 | read each ADR's Decision against the code | the code does what the ADR says. Same exercise for every ADR this round touched |

## H — the site control plane and the rollout

| id | check | expect |
|---|---|---|
| H1 | `~/_DDEV/_harness/.reasonix/skills/{fleet,harness}/SKILL.md` and the site `AGENTS.md` block | generated, in sync, and the fleet table's counts and PHP floors match reality |
| H2 | per project `.agents/skills/` → `.reasonix/skills/` | mirrors identical, frontmatter names equal to folder names |
| H3 | `rollout.toml` | `current = 5`; the generator defers anything past it and says how many |
| H4 | `./bin/harness sync --site-only` then `--check` | the site root is a sync target too, and stays in sync |

---

## Decisions already taken — do not re-litigate

1. **The floor is 8.1**, fleet-wide. The themes moved from 7.4; their `phpVersion`
   and `testVersion` followed from the declaration.
2. **`phpVersion` is wired** to the declared floor, in a generated config.
3. **PHPCompatibility goes to the newest available, alpha included**, with a
   caret constraint so the stable release lands by itself (F1).
4. **A PHP warning fails the gate**, no exception (F2).
5. **`WordPressVIPMinimum` and `automattic/vipwpcs` are out**, permanently.
6. **The merge declares no front-end package.** Declaring one is not a milder
   mistake: three carry peers (it fails `npm install`), and
   `@wordpress/prettier-config` makes npm hoist a *bare* `prettier`, which is
   exactly what stops `wp-scripts format`.
7. **`.config/phpstan.neon` is `owned`**; a project's parameters live in
   `.config/phpstan-project.neon`.
8. **The merge may delete declared keys** (ADR 0019) — names only, reported,
   idempotent.
9. **Nothing is committed.** The owner reviews and commits; the generator never
   commits a project.
10. **Level stays 8**, `bleedingEdge` stays off — both measured.

---

## Traps, collected

- **PHPStan's path list excludes the test tree.** `_phpstan_paths()` is
  `_code_paths()` and does not include `tests/`; PHPCS's does. Analysing the test
  tree inflates `updatronix` from 167 to 632 — the mistake that produced a wrong
  first baseline.
- **`ddev exec` wraps your command in `set -eu` and re-parses quotes.** A `$f` or
  `!` in a double-quoted `bash -c` will bite. Write the script first
  (`cat > /tmp/x.sh <<'EOF' … EOF`), then `bash /tmp/x.sh </dev/null`. The
  `</dev/null` matters: a PHP or Node child will otherwise eat the rest of a
  script piped on stdin.
- **`empty()` is exactly `! (bool) ( X ?? null )`**, including for an absent key
  — which is why it is the right *first* pass. But where the value cannot be
  absent the coalesce is redundant (`nullCoalesce.*`), and where the type is
  already known the cast is useless. Two passes, in that order.
- **Replacing `empty()` on a superglobal turns a *check* into a *read.*** WPCS
  exempts `isset()`/`empty()` because they only look; an explicit read of
  `$_POST[…]` is then flagged twice. The fix is
  `sanitize_text_field( wp_unslash( … ) )` into a local, plus a
  `phpcs:ignore …NonceVerification.Missing` that says why.
- **`(bool)` hides type information.** `! empty( $x )` narrowed a `mixed`;
  `! (bool) $x` does not, and a `foreach` then reports `foreach.nonIterable`.
  Where a value is `mixed` because its helper is untyped, **type the helper**.
- **For `$matches` from `preg_match()`, use `array() === $matches`** — the
  narrowing is the point, and it is what keeps `$matches[1]` a known key.
- **`object|false|null` needs `instanceof`.** Narrowing one branch
  (`false !== $x`) leaves the others, and `wc_get_product()` returns all three.
- **The generator is at `~/_DDEV/_harness/harness`; the skills at
  `~/_DDEV/_harness/.reasonix/skills/`.** Two `.reasonix` directories in one
  workspace.
- **`.cache/` is gitignored everywhere.** Probes go there; clean them.
- **Numbers move as you work.** Restate every figure from the tree as it then is;
  never copy one forward.

## The closing run

```bash
cd ~/_DDEV/_harness/harness
python3 -m unittest discover -s tests -t .        # OK
./bin/harness sync --check                        # in sync.
bash .githooks/pre-commit                         # exit 0
./bin/harness doctor --all | head -5              # thirteen adopted, nothing unexpected

cd ~/_DDEV/_harness
for p in plugins/updatronix plugins/updatronix-pro plugins/zenpress \
         themes/anrh-theme themes/atelierdudome-theme themes/basecoat \
         themes/basecoat-gp themes/holdmywp-theme themes/holidayinarles-theme \
         themes/le-bal-des-temps-daeli-theme themes/peashup-theme \
         themes/tdf-theme themes/trolinenn-theme; do
  ( cd "wp-content/$p" || exit
    printf '%-36s' "$p"
    bash bin/harness lint:wpcs >/dev/null 2>&1 && printf ' wpcs:ok' || printf ' wpcs:FAIL'
    npm run lint          >/dev/null 2>&1 && printf ' lint:ok'   || printf ' lint:FAIL'
    npm run lint:css      >/dev/null 2>&1 && printf ' css:ok'    || printf ' css:FAIL'
    npm run build         >/dev/null 2>&1 && printf ' build:ok'  || printf ' build:FAIL'
    bash bin/harness zip  >/dev/null 2>&1 && printf ' zip:ok'    || printf ' zip:FAIL'
    echo )
done
```

## Definition of done

1. `docs/strictness-finish-tasks.md` exists, and **every id has a line with its
   command and its output**, marked `PASS` / `FIXED` / `RECORDED` / `QUESTION`.
2. Part 1 is finished, or every unfinished item is a `QUESTION` with the evidence
   and the exact count.
3. `python3 -m unittest discover -s tests -t .` passes;
   `./bin/harness sync --check` says `in sync.`
4. B5 holds: the level-8 baseline is 0 in all thirteen.
5. phpcs errors are 0 in all thirteen, and — after F2 — phpcs *warnings* are 0 in
   all thirteen too.
6. `phpVersion` equals the declared floor, and `testVersion` matches it, in all
   thirteen.
7. No `x-harness` key, no shadow dependency, no `vipwpcs` reference and no legacy
   toolchain file survives anywhere.
8. Every repair is at its source, carries a test, and has been synced and proven.
9. Nothing under `wp-content/` is committed; every project is left fully staged.
10. A report to the owner: each check, its verdict, the command that proves it,
    and — separately — **every claim you found in a document that the code did
    not support**. That list is the most valuable thing you will produce.
