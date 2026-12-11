# Migration manifest

How to bring a plugin or a theme into the harness without leaving anything
behind. Read this before touching a project.

Three documents, three jobs:

| document | answers |
|---|---|
| **this one** | how to migrate a project, and what the migrations found |
| `REQUIREMENTS.md` | what the owner asked the harness to be, numbered, with provenance |
| `GAP-ANALYSIS.md` | each of those needs against the harness as it is, and what closing it costs |
| `DESIGN.md` | what the harness does now, and the ADR that decided each part |

Where they disagree, DESIGN.md wins and this file is a bug.

Every rule here came from a real migration. The defect table in section 5 is the
part worth reading twice: each entry was invisible to every gate the project had
until something finally ran.

---

## 1. The five shapes

Nothing about the migration differs by kind of project except where the table
says so. What differs is the *shape*, and there are five in this fleet:

| shape | example | what makes it different |
|---|---|---|
| plugin | updatronix, zenpress | one entry bundle, `readme.txt`, Plugin Check applies |
| plugin, extra entries | updatronix-pro | more than one bundle, so a webpack config is generated |
| standalone block theme | basecoat | `theme.json`, `templates/`, no parent |
| child theme, parent theme | basecoat-gp | `Template:`, parent handles to depend on |
| child theme, plain parent | peashup-theme | `Template:`, a hand-written JS file loaded as if it were a build output |

Identify the shape first. Everything below is the same for all five except the
enqueues and the test bootstrap's parent symlink.

**The generator does not classify these itself.** It knows `plugin` or `theme`
and nothing finer, so every shape-specific decision is expressed as a condition
on a file existing — `webpack.config.js` is generated when
`assets/src/js/safe-mode-augment.js` is present, which is true of Pro and of no
other plugin by coincidence rather than by rule. GAP-ANALYSIS.md calls this R9,
and it is the change that would let R5, R6 and R8 be built at all: a `shape`
field on the project, derived from files already present, that sources can
condition on directly.

Until then, a condition that names one file is a symptom. It means the
classification is missing, not that the file is special.

---

## 2. What `harness sync` writes

Thirty-seven sources, plus every skill under `sources/skills/` (twenty-two today). The
class determines what a hand edit means — see DESIGN.md section 2 for the
classes themselves.

The `scope` column is the project kind a source applies to. Where it says
`plugin` or `theme`, the source is one half of the plugin/theme split ADR 0009
records: a plugin carries a test layer and a theme does not.

| class | destination | scope | condition |
|---|---|---|---|
| owned | `bin/harness` | all | |
| owned | `bin/install-wp-tests.sh` | plugin | |
| owned | `bin/check-prose-drift.php` | all | |
| owned | `bin/check-test-antipatterns.php` | all | |
| owned | `bin/check-block-markup.php` | all | the files decide, never the shape |
| owned | `bin/check-block-roundtrip.php` | all | on demand; never a hook |
| owned | `bin/blocks-catalog.php` | all | the live registry as JSON; `.cache/`, never shipped (ADR 0053) |
| owned | `bin/check-block-validity.mjs` | all | the editor's save() comparison; on demand, never a hook (ADR 0054) |
| owned | `bin/check-contrast.php` | theme | `theme-block` shape |
| owned | `.stylelintrc.json` | theme | `theme-block` shape; extends `@wordpress/stylelint-config` |
| owned | `.config/stylelint/nesting.css` | theme | `theme-block` shape; the committed nesting fixture |
| owned | `.config/phpcs.xml` | all | |
| owned | `.config/phpstan.neon` | all | the level and the includes, not the project's parameters |
| owned | `.githooks/pre-commit`, `pre-push`, `pre-release` | all | |
| owned | `.agents/docs/DISTILLATION.md` | all | |
| owned | `.agents/docs/audit-checklists.md` | all | |
| owned | `.agents/skills/<name>/SKILL.md` | all | one per folder in `sources/skills/` |
| owned | `infection.json5` | plugin | project has a PHPUnit dir |
| block | `AGENTS.md` | all | |
| block | `workflow.md` | all | file already exists |
| seed | `README.md` | all | written once, then yours |
| block | `README.md` | all | runs after the seed, fills the markers |
| merge | `composer.json` | plugin | file already exists |
| merge | `composer.json` | theme | file already exists |
| merge | `package.json` | plugin | file already exists |
| merge | `package.json` | theme | file already exists |
| lines | `.distignore`, `.gitignore` | all | appends what is missing |
| seed | `.config/phpcs-project.xml` | all | written once, then yours |
| seed | `.config/phpstan-project.neon` | all | written once, then yours |

`seed` then `block` on one destination is the only pair allowed to share a file,
and the order is the contract: the skeleton leaves empty markers and the block
fills them. `.config/phpstan.neon` and `.config/phpstan-project.neon` are two
destinations, not one file with two sources: the generated one *includes* the
seeded one, which is the same pair `phpcs.xml` and `phpcs-project.xml` make.

### What a theme does not receive

ADR 0009, and it is a shape rather than a flag: **a theme carries no test
layer.** It receives none of `tests/bootstrap.php`,
`.config/phpunit.integration.xml.dist`, `bin/install-wp-tests.sh` or
`infection.json5`, its generated scripts name no test command, and its hooks run
no test stage. Its `bin/harness test`, `integration`, `coverage`, `mutation`,
`counterfactual`, `test:js` and `e2e` each print one sentence and exit 0 — the
runtime says so in one place, `_require_test_layer`.

Everything else is identical: the runtime, the three hooks, the twenty-two skills,
`AGENTS.md`, `workflow.md`, `README.md`, the merges, `.distignore`, `.gitignore`,
both `.config/phpcs*` files, **both `.config/phpstan*` files**, both
`bin/check-*.php` scripts, the site control plane and every lint gate.

The two scaffolds were added for themes in stage 4 and removed here. The comment
that used to justify them is preserved in `harness/sources.py`, above the
declarations they left, with the reason it no longer holds.

### What the harness no longer generates, and why

Two sources were removed. Neither was replaced by anything that has to be kept
in agreement with something else.

| removed | replaced by | why it went |
|---|---|---|
| `.config/zip.js` | `wp dist-archive` | It was a second exclusion mechanism beside `.distignore`, kept in agreement by hand. `dist-archive` reads `.distignore` itself. It was believed uninstallable — true of v3, which needs WP-CLI ^3.0, and false of v2.0.1, which runs on the 2.12.0 DDEV ships. The constraint was checked against the wrong version and never revisited. |
| `.config/webpack.config.js` | entries in `npm run build` | `wp-scripts build` takes several positional entries, so more than one bundle never needed a config. The entry list is derived in `project.detect_build_targets`. |

The `package.json` merge gained the front-end scripts for the same reason: a
generated `lint`, `lint:css`, `format` and `build` cannot point at a private
ruleset, and a hand-written one could — and in two projects did.

---

### The scaffold: project content, written once

`harness scaffold <slug>` (ADR 0040) writes a block theme's first files from a
token configuration (ADR 0043), before anything on this page applies. It is a
third channel beside the sources table and the site control plane:

- the templates live under `sources/scaffold/` and are declared in
  `harness/scaffold.py`, never in the table above — a sync source ships on
  every run, a scaffold file ships once, and a test asserts the two
  declaration lists are disjoint;
- the output is content, not toolchain: `style.css`, `theme.json`, templates,
  parts, the five starter patterns (header, footer, hero, reassurance with
  pattern overrides, CTA), per-block stylesheets, `functions.php` with the
  cache-busting enqueue rule, and the `package.json` / `composer.json` the
  merges above need to find;
- every design value comes from `.config/tokens.json`, committed in the
  project; two scaffolds from the same tokens are byte-identical;
- the project carries `.harness/scaffold.json` — the tokens' hash and a hash
  per file — which only `scaffold --regen` reads: regeneration re-renders the
  files the project has not edited since and names the ones it has;
- the command creates no repository and commits nothing. Adoption is the
  owner's `git init`, first commit, then `harness sync --project <slug>` —
  detection reads the header, the shape is `theme-block`, and everything in
  the table above applies from there;
- the fonts a token configuration may embed ship in `sources/scaffold/fonts/`
  beside their licence (`OFL.txt` carries the Jost and Nunito copyright lines);
  a token naming a font the generator does not carry is an error, never a
  remote fetch. Token presets live in `sources/scaffold/presets/` — `default`,
  `solarized`, `peashup` (ADR 0051) — and a test validates every file there.

## 3. The migration, in order

Do these in sequence. Each one has a check next to it.

1. **Run `harness sync`.** The project is now a harness project. `harness doctor`
   should list it as adopted.
2. **Move the build to `@wordpress/scripts`.** Entry points under `assets/src/`,
   output to `assets/build/`, which is committed. Delete the bespoke toolchain
   (section 4).
3. **Point every enqueue at `assets/build/`**, and read the version and
   dependencies from `index.asset.php` rather than a constant.
4. **Write the scripts.** The merge files force the orchestration names; the
   project keeps its own entry points and globs. `npm run build`,
   `composer run lint:php`, and `npm run test:all` must all run.
5. **Clear WPCS.** `harness lint:fix` first, then the rest by hand. Zero, not
   "mostly zero": the pre-commit hook runs it.
6. **Move the project's PHPStan parameters, then clear PHPStan.** Do this one
   **before** the first `sync`, not after. `.config/phpstan.neon` is generated
   (ADR 0018), so the first sync replaces it and anything the project put there
   goes with it: its `ignoreErrors`, its `scanFiles`, its `scanDirectories`.
   Write them into `.config/phpstan-project.neon` first — the seed only writes a
   file that is absent, so a project that has one keeps it. `level` and
   `bootstrapFiles` stay behind: the generated file owns those two, and a plugin
   gets its bootstrap named for it because `Project` can see the file.

   Then `harness lint`. A third-party dependency's types get `scanFiles` stubs or
   a targeted `ignoreErrors` entry **in `.config/phpstan-project.neon`**, never a
   blanket exclusion, and never in the generated file.

   **How the strict findings are cleared, and the four traps in doing it.** The
   rules are `phpstan-strict-rules` (`empty`, truthiness, loose comparison) and
   PHPCompatibility, so the fix is an explicit comparison, and the shape of it
   depends on the type:

   | the value is | write |
   |---|---|
   | `array` | `array() === $x` / `array() !== $x` |
   | `int\|false`, `string\|false` | `false === $x` |
   | `string` | `'' !== $x` |
   | `mixed` | `(bool) $x`, or `isset( $x ) && '' !== $x` when the key may be absent |
   | `object\|false\|null` | `instanceof` the class — narrowing one branch leaves the others |
   | `preg_match()` | `1 === preg_match( … )` |

   And the four things that bite:

   1. **Wilful `(bool)` casts hide type information.** `! empty( $x )` narrowed a
      `mixed` to non-empty, and `foreach ( $x … )` was fine; `! (bool) $x` does not,
      and the loop then reports `foreach.nonIterable`. When a value is `mixed`
      because its helper is untyped, **type the helper** — a native return type is
      the fix the floor actually asks for, and it removes the finding and its
      consequences together.
   2. **A cast can become useless the moment you add the type.** Give the helper
      `: bool` and every `(bool) $helper()` beside it turns into `cast.useless`.
      Do both halves in one pass.
   3. **Replacing `empty()` on a superglobal turns a check into a read.** WPCS
      exempts `isset()`/`empty()` — they only *look*. An explicit read of
      `$_POST[…]` is then flagged twice (unslashed, unsanitized), so the fix is
      `sanitize_text_field( wp_unslash( … ) )` into a local, compared after — plus a
      `phpcs:ignore WordPress.Security.NonceVerification.Missing` that **says why**,
      on the line that reads. The same file usually has the precedent already.
   4. **`empty()` and `'' ===` are not the same test.** `empty( '0' )` is true and
      `empty( 0 )` is true, so `'' === $x` changes behavior for both. Where it
      matters — a version string, a timestamp, a flag — keep the `'0'` and `0`
      cases in the comparison rather than trading a gate for a subtle bug.
   5. **`! (bool) ( $x ?? null )` is the safe default, not the final answer.** It
      is exactly `empty( $x )` for every `$x`, including an absent one, which is
      why it is the right first move for a whole file. But where the value cannot
      be absent the `?? null` is *redundant* and `nullCoalesce.variable` says so,
      and where the type is already known the cast can be `useless`. Rewrite the
      `empty()`s first, then simplify what PHPStan names — one pass of each, in
      that order, is cheaper than guessing per site.

      For `$matches` out of `preg_match()`, use `array() === $matches`: the
      narrowing is the point, and it is what makes `$matches[1]` on the next line
      a known key again.

7. **Write the tests — for a plugin.** An integration suite at minimum,
   asserting something that could actually fail. A config pointing at a
   directory with no test in it is worse than no config — see section 5. A
   theme carries no test layer (ADR 0009): there is nothing to write here, and
   a `tests/` directory it already has stays in its repository and is simply
   not run.
8. **Run `harness suite`, `build`, `zip`.** Then the pre-push hook end to end.
   For a theme, `suite` prints one sentence and exits 0 — see section 2.
9. **Stage everything.** The index must equal the working tree, so a commit is a
   coherent snapshot rather than a half-state.

---

## 4. What the migration removes

The pre-harness toolchain, all of it. A project that keeps half of it keeps the
half that breaks:

- `.config/esbuild*.js`, `build.js`, `i18n.js`, `terminal.js` — the build
- `.config/php-cs-fixer.php` and `friendsofphp/php-cs-fixer` from `require-dev`
- `.config/eslint.js`, `prettier.config.js` — `@wordpress/scripts` owns these
- the npm dependencies only those used: `esbuild`, `esbuild-sass-plugin`,
  `chokidar`, `chalk`, `autoprefixer`, `postcss`, `postcss-combine-media-query`,
  `postcss-merge-rules`, `postcss-sort-media-queries`, `css-declaration-sorter`,
  `sass`
- `automattic/vipwpcs` from `require-dev` (ADR 0017). It is written for
  WordPress.com VIP hosting rather than for a project that ships anywhere, and it
  fired on a plain GeneratePress child theme. Nothing references the standard, so
  the package leaves the floor list and the manifest together — installed and
  unreferenced is the state the removal exists to end.
- `"type": "module"` from `package.json`, left over from the ESM build scripts
- the old output directory (`assets/css/`, `assets/js/` when it only held output)

Four bespoke PostCSS plugins have no `@wordpress/scripts` equivalent —
media-query combining, rule merging, media-query sorting, declaration sorting.
Dropping them is deliberate: `@wordpress/scripts` supplies autoprefixer, which is
the one that changes what browsers accept, and rebuilding the rest means
hand-writing a `postcss.config.js`, which is the same class of bespoke as the
chain being removed. Output is slightly larger. Say so when you do it.

One more removal, and it is not the pre-harness toolchain. The four themes
adopted before stage 5 also carry files the harness no longer generates —
`tests/bootstrap.php` and `.config/phpunit.integration.xml.dist`, and with them
`bin/install-wp-tests.sh` and `infection.json5`. A generated source's absence
does not delete a file already on disk, so the migration removes them by hand.
The project's **own** test files stay: peashup-theme's `tests/js/` and the four
themes' `tests/Integration/` are the project's work, and the split removes the
layer, not the files.

**The superseded script names are now the merge's job, not a hand step** (ADR
0019). Adding keys was all a merge could do, so `tdf-theme` kept `lint-js`,
`lint-scss`, `build-css`, `build-js`, `build-i18n`, `lint-php`, `watch`,
`watch-scss`, `zip-theme` and `default` pointing at `.config/*.js` files the
migration had deleted — and one of thirteen projects is where "the migration
deletes them" stops being true. `x-harness.remove` in the package.json merge
deletes them, on a list of names rather than a pattern, and reports each one.

The same list carries the front-end devDependencies that shadow what
`@wordpress/scripts` ships — `eslint`, `stylelint`, `prettier`,
`@wordpress/eslint-plugin`, `@wordpress/stylelint-config`, and the
`eslint-plugin-*` and `eslint-config-prettier` a project declared for itself.
Removing the shadow is what makes the project use the tool's own rules: measured
before the change, the fleet ran three majors of `@wordpress/eslint-plugin` and
two of `stylelint` behind one command name, and five projects resolved a bare
`prettier`, which makes `wp-scripts format` exit 1 rather than format.

They are **removed rather than re-declared**, and the merge declares no
front-end package at all beside `@wordpress/scripts`. Declaring one is not a
milder version of the same mistake: three of them carry a peer (`eslint`;
`stylelint` and `stylelint-scss`; `prettier`), so re-declaring one against a lock
holding an older major fails `npm install` outright — and the one whose peer is
harmless, `@wordpress/prettier-config`, still makes npm hoist a **bare**
`prettier` to the root, which is what stops `wp-scripts format` running. The
`"prettier"` key goes with it, since it names a package the project no longer
has.

---

## 5. Defects the migrations found

Each of these shipped in a project that had WPCS, PHPStan and a test suite
passing. None was visible to a gate. They are the reason to read this file.

| defect | shape | why it was invisible | where it belongs |
|---|---|---|---|
| `load_theme_textdomain( 'basecoat', … )` — the parent's domain | child theme | untranslated strings are not an error | step 2, and the child-theme test |
| `@package Basecoat` in the child | child theme | WPCS reads the tag, not its truth | step 5 |
| `"version": 2` — a number in `package.json` | block theme | the old toolchain never read it; `read-pkg` demands a string | step 2 |
| `"type": "module"` | both themes | broke `zip` only, and only after everything else passed | step 2 |
| entry point for `block-variations.js`, which never existed in git | child theme | the old JS step only linted, never resolved entries | step 2 |
| `<directory>../tests/Unit</directory>` with no `tests/` at all | plugin | a config is not a test; PHPUnit reported it as a missing directory | step 7 |
| `composer.lock` out of date | plugin | nothing reads the lock until `composer install` warns | step 4 |
| `composer.json` named after a different project | theme | hand-copied during a pilot; `composer validate` passes | step 1 |
| `.config/.phpunit.result.cache` untracked and unignored | themes | it is a cache, so it looks intentional | step 9 |
| a `.gitignore` with duplicate entries across 400 lines | several | nobody reads a gitignore | step 9 |
| `Requires PHP: 5.7` in `style.css`, beside `"php": ">=7.4"` in `composer.json` | six themes | PHP 5.7 has never existed, so nothing could be incompatible with it, and nothing compared the header to `composer.json`. It reported 63 findings the moment the generated ruleset referenced PHPCompatibilityWP — every one of them a construct the code legitimately uses on 7.4 | step 6, and `php-floor` in `harness/inspect.py` |
| JS formatted by a plain `prettier`, not WordPress's fork | four projects | the project resolved a bare `prettier`, so the files matched what the project had and the linter agreed with itself. The moment `wp-prettier` won, `prettier/prettier` reported 105 problems in one project alone — the WordPress space-inside-parentheses style the linter had been claiming to enforce all along | step 4, `npm run format` |
| a `wp_parse_args()` stub answering a non-array with `$defaults` | plugin, unit bootstrap (`updatronix-pro`) | core runs `parse_str()` over a non-array and merges the result, so the stub made a malformed license option look harmless — the branch two guards exist for was unreachable *through the stub*, and `counterfactual` reported the guard's own line as a survivor, which reads exactly like a weak test | step 7, and the stub rule in `.agents/skills/test-author/SKILL.md` |
| `%card`'s nested modifiers — `card--cta` and four more — compiled to placeholders nothing extended, so the five classes the pages wear, and the `@extend .card--cta` the query blocks relied on, left the bundle | standalone block theme (`holdmywp-theme`) | stylelint, the build and WPCS were all green: the loss is only in the *compiled* CSS, which no gate in the fleet reads, and the stylelint rule the conversion was answering — `at-extend-no-missing-placeholder` — is what asked for the placeholder in the first place | step 2, and `placeholder-modifier` in `harness/inspect.py` (ADR 0023) |
| `npm run zip-theme` in `.github/workflows/build-release.yml`, and the same command in four themes' own prose, after the merge deleted `zip-theme` | themes, one of them with a hand-written release workflow (`holdmywp-theme`) | the workflow is not a harness source, is in no manifest, and is read by GitHub rather than by anything here; the prose sits above the generated block, which is the project's own text. `script-target` reads the opposite direction — a script naming a file that is missing | step 4, and `script-reference` in `harness/inspect.py` (ADR 0024) |
| every release uploaded as `holdmywp-theme.zip` while the updater filtered for `holdmywp.zip`, so the updater rejected every release it was meant to see | `holdmywp-theme`, whose deployed directory is `holdmywp` | `REQUIRE_RELEASE_ASSETS` is not a preference: with no asset matching the filter, `GitHubApi::getLatestRelease()` does `return null`, and a null reference renders as "you have the latest version". The regex was written in 1.4.0 and was right; the *packager* was wrong. `cmd_zip` named the archive `${PROJECT_SLUG}.zip`, which is the checkout directory, and nothing compared that name to the one the code was filtering on — the same shape as ADR 0024, one artifact further out | ADR 0029 |
| `inc/plugin-update-checker/vendor/` in the archive, and the same 17 entries refused, depending on which of two mechanisms had last run | `holdmywp-theme` | `.distignore` compiled `vendor` to `*/vendor/*` only while a root `vendor/` existed, and the root `vendor/` was moved aside before the pattern was read — so the exclusion and the pruning each hid the other's absence, and both archives reported success. `HARNESS_ZIP_KEEP=1`, which the release workflow set, is the branch where the second mechanism does not run | ADR 0028 |

Two of these are general lessons rather than one-off mistakes:

**A declaration and its use are two things, and nothing compares them.** The text
domain appears in `style.css` and again in `load_theme_textdomain()`. The version
appears in a header, a constant, and two manifests. The package name appears in a
docblock. Disagreement is silent everywhere. The sharpest instance is not a
declaration at all: `holdmywp-theme`'s release workflow called a `package.json`
script the merge had deleted. It is not a file the harness owns and it is in no
manifest, so the key and its one consumer were never compared — and the release
went out with no archive attached rather than with a wrong line in a document.

**A config file can describe something that does not exist.** A PHPUnit suite
pointing at a missing directory, an esbuild entry pointing at a missing file.
Both look like configuration, so both look deliberate.

---

## 6. Checks worth encoding

`harness doctor` reports these. All six are implemented — `harness/inspect.py`
runs them, and check names in its output match the list:

1. A PHPUnit config whose `<directory>` holds no `*Test.php`.
2. `composer.json` `name` not matching the project's own slug.
3. `package.json` `version` not a string, or `type` present.
4. `load_theme_textdomain()`'s domain not matching `style.css`'s `Text Domain:`.
5. A `composer.lock` that does not record its `composer.json`.
6. `phpunit_dir` detected but no test config anywhere.

They are cheap, they are all readable without running anything, and each one
caught something in section 5. Seven more have joined them, for the same reason —
a declaration and its use are two things and nothing compared them: the standards
the generated PHPCS ruleset references, the rule packages the generated PHPStan
config includes, a script naming a file the project does not have, a front-end
package that shadows or disagrees with `@wordpress/scripts`, a `.config/` entry
pointing at a file that no longer exists, a `%placeholder` modifier no
`@extend` reaches, so the class it would have emitted is simply absent from the
compiled stylesheet, and a file that tells a reader to run an `npm` script the
project does not declare — the same residue one file further out from
`package.json`, and the only one of the seven that cost a release.

That is the shortest path to the one requirement with no mechanism behind it. The
owner's stated goal is to express a need and be confident in the result
(`REQUIREMENTS.md` R28), and confidence is a property of coverage of the failure
modes. Section 5 is the failure modes, measured. Thirteen checks close a dozen of
them in an afternoon; a new platform would not close any.

---

## 7. Project-specific surfaces

The harness writes the baseline. What a project adds belongs in its own
`AGENTS.md`, which every generated skill points at for exactly this reason:
capability names, REST namespaces, custom tables, licensing, updater endpoints,
block bindings. Nothing generated names them, because nothing generated should
know them.

A skill that needs a project fact uses a token — `{{PROJECT_PREFIX}}`,
`{{PROJECT_MAIN_FILE}}`, `{{PROJECT_VERSION_CONST}}` — and `harness/harness/project.py`
is the list. A generated file that names one project is the bug, not the fix.
