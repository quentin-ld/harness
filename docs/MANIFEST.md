# Migration manifest

How to bring a plugin or a theme into the harness without leaving anything
behind. Read this before touching a project.

Three documents, three jobs:

| document | answers |
|---|---|
| **this one** | how to migrate a project, and what the migrations found |
| `REQUIREMENTS.md` | what the owner asked the harness to be, numbered, with provenance |
| `GAP-ANALYSIS.md` | each of those needs against the harness as it is, and what closing it costs |
| `DESIGN.md` | why the harness is shaped the way it is — the frozen decisions |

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

Twenty-two sources, plus every skill under `sources/skills/` (twelve today). The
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
| owned | `.config/phpcs.xml` | all | |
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

`seed` then `block` on one destination is the only pair allowed to share a file,
and the order is the contract: the skeleton leaves empty markers and the block
fills them.

### What a theme does not receive

ADR 0009, and it is a shape rather than a flag: **a theme carries no test
layer.** It receives none of `tests/bootstrap.php`,
`.config/phpunit.integration.xml.dist`, `bin/install-wp-tests.sh` or
`infection.json5`, its generated scripts name no test command, and its hooks run
no test stage. Its `bin/harness test`, `integration`, `coverage`, `mutation`,
`counterfactual`, `test:js` and `e2e` each print one sentence and exit 0 — the
runtime says so in one place, `_require_test_layer`.

Everything else is identical: the runtime, the three hooks, the twelve skills,
`AGENTS.md`, `workflow.md`, `README.md`, the merges, `.distignore`, `.gitignore`,
both `.config/phpcs*` files, both `bin/check-*.php` scripts, the site control
plane and every lint gate.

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
6. **Clear PHPStan.** `harness lint`. Add `scanFiles` stubs or a targeted ignore
   in `.config/phpstan.neon` for a third-party dependency's types, never a blanket
   exclusion.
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

The generated scripts are the same kind of removal. A merge only adds or
overrides the keys it declares, so a theme whose `package.json` or
`composer.json` still names `test:js`, `test:e2e`, `test`, `test:integration`
or `harness:mutation` keeps those keys through a sync. They exit 0 (the runtime
guard), but a generated script is a statement that the project has the thing it
runs, so the migration deletes them.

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

Two of these are general lessons rather than one-off mistakes:

**A declaration and its use are two things, and nothing compares them.** The text
domain appears in `style.css` and again in `load_theme_textdomain()`. The version
appears in a header, a constant, and two manifests. The package name appears in a
docblock. Disagreement is silent everywhere.

**A config file can describe something that does not exist.** A PHPUnit suite
pointing at a missing directory, an esbuild entry pointing at a missing file.
Both look like configuration, so both look deliberate.

---

## 6. Checks worth encoding

`harness doctor` reports drift, replicas and gaps today. These are the checks the
defect table implies, in the order they would catch the most:

1. A PHPUnit config whose `<directory>` holds no `*Test.php`.
2. `composer.json` `name` not matching the project's own slug.
3. `package.json` `version` not a string, or `type` present.
4. `load_theme_textdomain()`'s domain not matching `style.css`'s `Text Domain:`.
5. A `composer.lock` older than its `composer.json`.
6. `phpunit_dir` detected but no test config anywhere.

None of these is implemented yet. They are cheap, they are all readable without
running anything, and each one would have caught something in section 5.

They are also the shortest path to the one requirement with no mechanism behind
it. The owner's stated goal is to express a need and be confident in the result
(`REQUIREMENTS.md` R28), and confidence is a property of coverage of the failure
modes. Section 5 is the failure modes, measured. Six checks would close six of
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
