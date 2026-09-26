# Findings — review of `docs/ETAT-DES-LIEUX.md`

What a verification pass over the state-of-play document found, at generator
revision `4a84e77` (`main`, 73 commits), with the seven adopted projects in the
state the document describes. Every finding names the command that falsifies it
and the criterion that closes it.

**How this was produced.** Read-only. Each claim was exercised rather than
reasoned about: `python3 -m harness doctor`, `sync --check`, the 319-case
unittest suite, per-project `doctor` / `lint` / `lint:wpcs` / `lint:css` /
`test:js` / `e2e` / `.githooks/pre-commit`, rebuilds byte-diffed against the
committed output, seven real `wp dist-archive` runs on container-side copies,
and git archaeology on both the generator and the projects. Nothing in the
workspace was modified; the tree is as the document found it.

**How to use it.** This file is a map; the commands are the territory. Re-run
every falsifier before you act on it. Where a finding no longer reproduces,
record that in the task file and move on — do not "fix" something that is not
broken. Where a finding is marked **OWNER DECISION**, do not choose: the answer
is recorded in the decisions section below or must be asked.

Register: **35 findings — 19 WRONG, 7 MISSING, 5 OVERSTATED, 4 UNSUPPORTED.**

---

## A. WRONG — the document states something the repository contradicts

### W1 · `§15` item 10 — "graft est absent — « nvm Node toolchain not found ». `doctor` le rapporte."
- **Falsifier** `bash wp-content/<any project>/bin/harness doctor`
- **Observed** all seven print `==> graft` → `ok   /home/quentin/.nvm/versions/node/v24.21.0/bin/graft`
- **Fix** the document. Nothing in the code is wrong.
- **Acceptance** no section claims graft is missing; the `doctor` output quoted is the real one.

### W2 · `§14` — updatronix `Stylelint 0`
- **Falsifier** `ddev exec "cd /var/www/html/wp-content/plugins/updatronix && npm run lint:css"`
- **Observed** exit 2 — `assets/src/scss/pages/_settings.scss 359:15  ✖  Deprecated keyword "break-word" for property "word-break"  declaration-property-value-keyword-no-deprecated`; `1 problem (1 error)`. The other six are 0. `bash .githooks/pre-commit` in updatronix consequently exits 1.
- **Fix** the project's SCSS (`word-break: break-word` → the non-deprecated form), in the project, then stage it.
- **Acceptance** `npm run lint:css` exit 0 in updatronix, and `bash .githooks/pre-commit` exit 0.

### W3 · `§13` cost table — "PHPStan palier 8, findings sur le fleet | 144 | 0"
- **Falsifier** `bash wp-content/plugins/updatronix/bin/harness lint`
- **Observed** exit 1 — `[ERROR] Found 1 error`: `inc/classes/class-updatronix-cron.php:473`, `return.type`, declared `'updatronix'|'WordPress'` but returns `'updatronix'|'wordpress'`. The level was raised `6 → 8` in the project's staged `.config/phpstan.neon`, which is when it appeared.
- **Fix** the docblock or the return value in the project; then re-measure the table.
- **Acceptance** `bin/harness lint` exit 0 in all seven; the table's numbers come from a command the document prints.

### W4 · `§5` command table `test:js`, and `§14` "tests JS | zenpress 9 / peashup 10"
- **Falsifier** `bash wp-content/plugins/zenpress/bin/harness test:js`
- **Observed** exit 1 — `Error: Build failed with 1 error: [UNRESOLVED_ENTRY] Cannot resolve entry module ../../../../../../home/quentin/_DDEV/_harness/wp-content/plugins/zenpress/tests/js/vitest.config.js`. Cause: `bin/harness:452` is the **only** `run` call in a 2307-line runtime that passes a host-absolute `"$PROJECT_ROOT/…"` path into `ddev exec`, which sets the working directory to `$PROJECT_CONTAINER_DIR` (`/var/www/html/<rel>`). Run directly in the container it passes: `npx --no-install vitest run --config tests/js/vitest.config.js` → 9/9 (zenpress), 10/10 (peashup).
- **Fix** pass a path valid inside the container; grep the runtime for every other occurrence while you are there.
- **Acceptance** `bash bin/harness test:js` exit 0 with 9 and 10 tests in zenpress and peashup.

### W5 · `§5` command table `e2e`, and `§14` "(E2E 2/2)"
- **Falsifier** `bash wp-content/plugins/updatronix/bin/harness e2e`
- **Observed** exit 1 — `Error: /home/quentin/_DDEV/_harness/wp-content/plugins/updatronix/tests/e2e/playwright.config.js does not exist`, after the site URL and the `harness-e2e` account resolve correctly. Same cause as W4, in `cmd_e2e` (three host paths: `--config`, `STORAGE_STATE_PATH`, `WP_ARTIFACTS_PATH`). The suite itself did pass once — `test-results/.last-run.json` says `{"status": "passed", "failedTests": []}`.
- **Fix** as W4.
- **Acceptance** `bash bin/harness e2e` exit 0, two tests passing.

### W6 · `§3` — "`docs/DESIGN.md` porte dix décisions (`D1`–`D10`) ; sept ont un ADR."
- **Falsifier** `ls harness/docs/ ; ls harness/DESIGN.md ; grep -rn "\bD1\b…\bD10\b" --include=*.md . ; head -6 harness/docs/adr/000{4,5}*.md`
- **Observed** three errors. (a) There is no `docs/DESIGN.md`; the file is `DESIGN.md` at the repository root — `§4` of the same document uses the correct path. (b) `DESIGN.md` contains no `D1`–`D10` labels at all; it has sections `0`–`10`, and the labels survive only inside the ADRs. (c) The table assigns an ADR to three decisions (D2→0005, D7→0006, D10→0007) while the prose says seven, then calls the remainder "les quatre autres ADRs"; and two `—` cells are wrong — ADR 0005 is filed "Relates to: … D2 **and D5**", ADR 0004 "section 6 (**D8**)".
- **Fix** the document: state that `DESIGN.md` holds eleven sections, that four of the decisions named across the ADRs have one, and list 0001–0007 by their real titles.
- **Acceptance** the cited path exists and the counts match `ls docs/adr/`.

### W7 · `§6` and `§2` — "23 templates"
- **Falsifier** `python3 -c "from harness import sources; print(len(sources.SOURCES), len(sources.fleet_skills()))" ; find sources -type f | wc -l`
- **Observed** 22 declared project sources + 12 skills + 3 site sources; 37 files on disk. `MANIFEST.md` §2 says "Twenty-two sources, plus every skill under `sources/skills/`". No reading yields 23.
- **Fix** the document. Every other count in that list is exact.
- **Acceptance** the number equals what the command prints.

### W8 · `§15` items 8 and 9 — advisory scope
- **Falsifier** `for p in <the seven>; do bash wp-content/$p/bin/harness doctor; done`
- **Observed** `fast-uri` (high) in **updatronix, updatronix-pro and zenpress**; `composer/composer` CVE-2026-84361 in **basecoat and basecoat-gp**; and a high-severity `js-yaml` advisory in **holdmywp-theme** that the document never mentions. Four projects carry advisories, not two.
- **Fix** the document, item by item, with the package and the project.
- **Acceptance** the advisory section lists every project `doctor` reports, and nothing more.

### W9 · `§13` item 21 — attribution of the `Text` import bug
- **Falsifier** `ls wp-content/*/*/tests/e2e/ ; grep -rn "from '@wordpress/ui'" wp-content/plugins/*/assets/src ; git -C wp-content/plugins/updatronix-pro diff --cached -U0 -- assets/src | grep '@wordpress/ui' ; grep -rl "__experimentalText" wp-content/plugins/updatronix/assets/src | wc -l`
- **Observed** the fix — `-__experimentalText as Text` / `+import { Text } from '@wordpress/ui'` with a comment naming React error #130 — is in **updatronix-pro** (`LicensePanel.js`, `Updatronix3000Panel.js`). updatronix still imports `__experimentalText as Text` in four files with six `eslint-disable` comments, and updatronix is the **only** project with a Playwright suite, so the E2E the item credits could not have found it. The underlying facts are right: `@wordpress/components` exports it only as `__experimentalText` (`src/index.ts:165`), and `@wordpress/ui` does export `Text` (`src/index.ts:21`).
- **Fix** the document: name the project the fix landed in, and say how it was found.
- **Acceptance** the item names `updatronix-pro` and does not claim the E2E found it.

### W10 · `§13` item 17 — "`menu_page_url` prend le slug en 4ᵉ position et le callback en 5ᵉ"
- **Falsifier** `ddev exec grep -n "function add_menu_page" -A2 …/wp-admin/includes/plugin.php ; … "function menu_page_url" -A2 …`
- **Observed** `menu_page_url( $menu_slug, $display = true )` — two arguments. It is `add_menu_page( $page_title, $menu_title, $capability, $menu_slug, $callback, … )` (line 1398) that takes slug fourth and callback fifth. Commit `1280d85` has it right.
- **Fix** the document.
- **Acceptance** the function named takes those arguments.

### W11 · `§13` item 1 — "Seul `updatronix` l'avait, ajouté à la main."
- **Falsifier** `git -C wp-content/plugins/<p> show HEAD:.distignore | grep -n "^\.config"` for all seven; `git show 06e7415^:sources/common/lines/distignore.txt | grep config`
- **Observed** at the projects' committed HEAD, three of seven already carried it: updatronix (`.config/`, `.config`), updatronix-**pro** (`.config/`, `.config`, since its first commit), zenpress (`.config`, since `2.2.0`). The harness template gained the entries only in `06e7415`, so it cannot have supplied them.
- **Fix** the document: "three projects already had it, four did not".
- **Acceptance** the count matches `git show`.

### W12 · `§13` item 15 — "le build de bloc était la seule raison d'avoir une forme `plugin-multi-entry` dans le fleet"
- **Falsifier** `python3 -c "…Project.load(…).shape…"` over the seven; `git show e839cbd^:harness/project.py | sed -n '/def detect_shape/,+58p'`
- **Observed** `detect_shape` returns `plugin-multi-entry` only in the **plugin** branch (a top-level module under `assets/src/js/`). The fleet's instance is updatronix-pro, a plugin; holdmywp-theme is a theme and can never take that shape; no `.harness/shape` override exists. The same sentence appears in `e839cbd`'s message.
- **Fix** the document. Do not rewrite history in git; the commit message stands as written.
- **Acceptance** the item attributes the shape to updatronix-pro.

### W13 · `§13` item 3 — dead `.distignore` line count
- **Falsifier** `for p in <the seven>; do git -C wp-content/$p show HEAD:.distignore | grep -c "^/"; done`
- **Observed** four such lines: `/build/` and `/build` in updatronix, and the same two in updatronix-pro. The text says one, the template comment says "the three lines".
- **Fix** the document, and make the template comment agree with the projects.
- **Acceptance** the number matches `grep -c`.

### W14 · `§13` item 9 — Prettier/Stylelint SCSS mechanism
- **Falsifier** `ddev exec cat …/@wordpress/prettier-config/lib/index.js ; sed -n '55,62p' …/@wordpress/stylelint-config/index.js ; printf … > /tmp/probe.scss ; npx prettier --config node_modules/@wordpress/prettier-config/lib/index.js --write /tmp/probe.scss ; npx wp-scripts lint-style /tmp/probe.scss`
- **Observed** the stylelint half is right (`'rule-empty-line-before': [ 'always', { ignore: [ 'after-comment' ] } ]`). The prettier half is not: `@wordpress/prettier-config` has **no empty-line option at all**, and it left a blank line before a nested rule `(unchanged)`. The two cannot be fighting over that blank line it removes.
- **Fix** the document: keep the conclusion (Prettier owns the scripts, Stylelint the stylesheets — the resolution is visible in `package.json`), drop the stated cause, and mark the 32-error observation as unverifiable.
- **Acceptance** no claim that `@wordpress/prettier-config` removes an empty line.

### W15 · `§11` — check names in the eight-row table
- **Falsifier** AST scan of the `Finding(...)` first arguments in `harness/inspect.py`, or read the `doctor` output
- **Observed** the emitted names are `phpunit-suite`, `composer-name`, `package-json`, `text-domain`, `stale-lock`, `phpunit-config`, `phpstan-level`, `legacy-toolchain`. The table says `phpunit-suite-without-tests` and `tests-without-a-config`, which are paraphrases of private function names.
- **Fix** the document; also fix `inspect.py`'s module docstring, which still says "Six checks".
- **Acceptance** the names in the table appear as written in `doctor` output.

### W16 · `§5` — "### Trois scripts PHP embarqués", listing `bin/install-wp-tests.sh`
- **Falsifier** `head -3 harness/sources/common/runtime/install-wp-tests.sh`
- **Observed** `#!/usr/bin/env bash`. Two PHP scripts and one shell script.
- **Fix** the document.
- **Acceptance** the heading and the file types agree.

### W17 · `§2` — "13 fichiers Python (12 modules)"
- **Falsifier** `ls -1 harness/harness/*.py | wc -l`
- **Observed** 13 files, all of them modules.
- **Fix** the document.
- **Acceptance** the number matches.

### W18 · `§7` — model-tier column
- **Falsifier** `grep -n -i "tier" harness/sources/skills/*/SKILL.md ; grep -n -i audit harness/sources/skills/architect/SKILL.md`
- **Observed** `architect` declares "Single skill, two model tiers: **Planning tier** (Phases 1–3) … **Worker tier** (Phases 4–5)"; its two `audit` mentions are instructions to invoke *other* skills that way. `reviewer` declares audit **and** planning. `mutation-testing`, `test-author`, `documentation`, `writing`, `translation` and `graft` declare no tier at all (`grep -c tier` → 0). Only `qa`, `security`, `release` and `resume` are exactly as the table says.
- **Fix** either declare the tier in each skill that lacks one (a one-line change per skill, no behaviour change) or show `—`; correct `architect` and `reviewer` regardless.
- **Acceptance** every row of the column is either declared in the skill or marked as not declared.

### W19 · `§14` — "archive | vérifiée" (all seven)
- **Falsifier** `wp dist-archive` on a container-side copy of each project, then `unzip -Z1 <archive> | cut -d/ -f2 | sort -u`
- **Observed** all seven build and verify mechanically, and every archive correctly carries `assets/build/*`. But updatronix's archive ships `updatronix/test-results/.last-run.json` — a **tracked, staged** Playwright artefact whose own content is `{"status":"passed"}` — and neither `.distignore` nor either verifier list (`_ARCHIVE_NEVER_AT_ROOT`, `_ARCHIVE_NEVER_ANYWHERE`) names `test-results/` or `artifacts/`. The verifier therefore reports `verified: … no development files.` while shipping it.
- **Fix** add `test-results/`, `test-results`, `artifacts/`, `artifacts` (and the stray entries below) to `sources/common/lines/distignore.txt` **and** to the verifier lists; untrack the artefact in updatronix.
- **Acceptance** a fresh archive of updatronix contains no `test-results/`, and the verifier names the paths it checked.

---

## B. MISSING — material the document does not mention

### M1 · the three replicated checkouts
`python3 -m harness doctor` reports `updatronix` replicated at `~/Local Sites/updatronix/…`, `holdmywp-theme` at `~/_DDEV/holdmywp.com/…`, `peashup-theme` at `~/_DDEV/peashup.com/…`. `registry.find_replicas` / `default_search_roots` is an unmentioned subsystem, and `§5`'s `doctor` row lists five of its six functions.
**Fix** document it. **Never delete a replica** — they are outside the workspace and the owner's.

### M2 · ADR 0004 is contradicted and un-superseded
Its decision is "**Generate `.config/zip.js` (class `owned`)**"; the session removed that source and moved to `wp dist-archive`; `DESIGN.md` says changing a frozen decision requires a new entry in `docs/adr/`. None was written.
**Fix** write the superseding ADR (see the ADR section of the work order).

### M3 · the five per-stage notes in `docs/`
`theme-pilot-stage-4.md`, `zenpress-stage-3-assessment.md`, `mutation-baseline-updatronix-security.md`, `unit-suite-speed-updatronix-pro.md`, `integration-first-run-updatronix.md`. `§2` describes `docs/` as "spécification + ADRs + notes de palier" and never names one; they are the only artefacts behind several figures `§13` re-asserts.
**Fix** cite them, next to the numbers they support.

### M4 · two `Vérifier:` pointers open stale contracts
`MANIFEST.md` §2 says "nine" skills (twelve) and still describes a generated `webpack.config.js`; the generator's `AGENTS.md` says "87 tests" (319) and lists four ownership classes plus `mirror`.
**Fix** both documents, so the pointers in `§6` verify against something true.

### M5 · `bin/check-coverage.sh`
Present in updatronix and updatronix-pro, referenced by nothing the document describes.
**OWNER DECISION — taken:** document it, do not delete it. It is the project's file.

### M6 · the 153 MB archive
`sources/common/lines/distignore.txt` records that a theme's first `zip` shipped `node_modules` wholesale. Same class as `§13` item 1 and unmentioned.
**Fix** document it.

### M7 · four files that ship unreported
`peashup-theme/generatepress-settings-all-2025-06-12.json`, `holdmywp-theme/screenshot-min.png`, `tdf-theme/generatepress-settings-all-2025-11-26.json` (all tracked, referenced by no theme file, in neither ignore list) plus the updatronix Playwright artefact of W19.
**OWNER DECISION — taken:** exclude all of them from release archives, keep every file in its repository.

---

## C. OVERSTATED — true in substance, presented as more than it is

### O1 · `§13` header — "Chacun a été **reproduit**, pas déduit."
Reproduced: items 1 (partly), 3, 5, 6, 7, 11, 12, 14, 15 (partly), 16, 18, 19, 20, 21 (facts), 22. Not reproducible from the repository: **item 4** (`36 s`; the 69 787-file walk is real), **item 8** (649/650), **item 9** (32 — see W14), **item 10** (649/650), **item 13** ("défini nulle part"), **§15.1** (34→0, 9→0, 67→0). For those the only evidence is the author's own commit prose.
**Fix** say which items were reproduced and by what; re-measure where cheap (item 4 during the packaging work), and mark the rest as recorded-not-reproduced.

### O2 · `§8` — pre-commit row and budget
The row lists anti-tautology, WPCS, ESLint, Stylelint; the hook also runs the suite when PHP is staged (194 tests in updatronix). A run over the current all-staged index cost **32 s** against a 10 s target; `18 s` / `8,5 s` are not reproducible from this state.
**Fix** describe all four steps; re-measure the budget honestly and say on what index.

### O3 · `§14` — `tests JS` and `(E2E 2/2)` as reproducible claims
The counts are real (9, 10; `{"status":"passed"}`) and the commands that produce them are not (W4, W5).
**Fix** with W4/W5, then regenerate the column from a run.

### O4 · `§13` item 16 — "référencés par rien d'autre qu'eux-mêmes"
34 references at HEAD: `composer.json` (`test:integration`, `lint:pcp`, `make:pot`, `setup`), `package.json` (`setup`), `bin/install-wp-tests.sh`, `.config/wp-tests-env.example`, `workflow.md` throughout. What made them unreferenced was the harness's own `merge` rewriting `composer.json` and `package.json` in the same session.
**Fix** the document: the merge is what orphaned them; the deletion is the cleanup, not the discovery.

### O5 · `§8` — pre-release row "PO, build, zip"
The hook runs `lint`, `test`, `integration` (if `tests/Integration`), `pot`, `package` and `pcp` for plugins. `build` is not a step in it.
**Fix** describe what the hook actually runs — which the plugin/theme split will change again.

---

## D. UNSUPPORTED — cannot be confirmed or denied from this workspace

### U1 · `§13` item 18 — the manifest carried stale entries
`.harness/manifest.json` is a **staged new file** in all seven projects (`git show HEAD:.harness/manifest.json` → "exists on disk, but not in 'HEAD'"), so there is no revision to inspect. The prune itself is confirmed: every manifest matches `sources.for_project()` exactly.
**Fix** the document: state the prune as the verified fact and mark the historical claim as recorded, not verified.

### U2 · `§15.1` — "34→0, 9→0, 67→0"
No artefact for the three counts; only the end state (all seven lint clean) is checkable.
**Fix** state the end state and mark the counts as recorded.

### U3 · `§13` item 4 — "36 secondes"
Reproducing it means moving `node_modules` aside on a live checkout. The mechanism is confirmed by reading (`_prune_before_packaging`, `trap … EXIT INT TERM`, sibling stash) and the tree size matches (69 787 files under `basecoat/`).
**Fix** re-measure once during the packaging work if it costs nothing, otherwise mark it recorded.

### U4 · `§13` item 5 — "`composer remove` échouait sur un conflit de lock"
The `require-dev` entries are confirmed at HEAD of the three projects; the removal path is not re-runnable.
**Fix** mark it recorded.

---

## E. `§13` — the twenty-two problems, item by item

| # | verdict | note |
|---|---|---|
| 1 | mixed | leak and fix confirmed end to end; "seul updatronix l'avait" wrong (W11) |
| 2 | confirmed | `dev-main` requires `wp-cli/wp-cli ^3.0`, `v2.0.1` requires `^2`; v2.0.1 installs on WP-CLI 2.12.0 and built seven archives. The parenthetical "`dev-main`/v3" is imprecise: the tagged `v3.0.0` also requires `^2` |
| 3 | mechanism confirmed, count wrong | `*//build/*` excludes nothing; four dead lines, not one or three (W13) |
| 4 | mechanism confirmed, figure recorded | trap, stash, 69 787-file walk; 36 s not re-run (U3) |
| 5 | half confirmed | `require-dev` confirmed; removal detail recorded (U4) |
| 6 | **confirmed** | at `d567b70^`, `core.hooksPath` appears only in `DESIGN.md`, `REQUIREMENTS.md` and the two generated instruction blocks — nothing in runtime or generator |
| 7 | **confirmed** | the pre-`541263d` pre-push runs lint, suite, mutation, counterfactual — no front-end check |
| 8 | diagnosis confirmed, figures recorded | zenpress HEAD ran `eslint --config .config/.eslintrc.js`; 649/650 come only from the commit |
| 9 | falsified as stated | W14 |
| 10 | **confirmed** | `wp-scripts format` formatted files when handed `--help` |
| 11 | **confirmed** | the pre-fix file scores 6 errors + 5 warnings against both the old and the current ruleset |
| 12 | **confirmed literally** | a bogus named import lints with RC=0; `'import/named': 'off'` at `recommended.js:81` |
| 13 | half confirmed | the two `@extend .card--cta` lines are in the staged diff; "defined nowhere" is unrecoverable |
| 14 | **confirmed** | `theme.js` 0 bytes, `jquery.single-product.js` wholly commented, both `wp_enqueue_script`ed |
| 15 | half confirmed | the two builds are real; the attribution is wrong (W12) |
| 16 | overstated | O4 |
| 17 | **confirmed, and the command it produced still fails** | all five sub-claims verified from `1280d85^` (no `cmd_e2e`, no `e2e` reference, no `WP_BASE_URL`, no `skip-email`, `globalSetup` added in the staged config); W5 |
| 18 | unsupported | U1 |
| 19 | **confirmed** | the hook's `case` skips `assets/build/` |
| 20 | confirmed as history, broken as outcome | correct about the pre-`5ab4871` state; the command it settles on is W4 |
| 21 | facts confirmed, story wrong | W9 |
| 22 | **confirmed** | no `--skip-email` in WP-CLI; the fix's own comment tells the same story |

Eighteen of twenty-two stand; four do not.

## F. `§14` — column by column

| column | verdict |
|---|---|
| ESLint 0 | confirmed 7/7 (`npm run lint` exit 0) |
| Stylelint 0 | **wrong** — updatronix 1 error, six at 0 (W2) |
| build OK | confirmed 7/7, **byte-identical** to the committed output; "2 bundles" for holdmywp is accurate |
| WPCS 0 | confirmed 7/7 (`lint:wpcs` rc=0) |
| archive vérifiée | **wrong as read** — all seven build and verify, updatronix ships a staged Playwright artefact (W19) |
| hooks câblés | confirmed 7/7 — `core.hooksPath=.githooks`, 21 hook files |
| tests JS 9 / 10 | overstated — counts real, command exits 1 (W4) |
| (E2E 2/2) | overstated — pass real, command exits 1 (W5) |

## G. Decisions the owner has already taken

Do not re-litigate these; implement them.

1. **Plugins and themes stop sharing a test layer.** A plugin keeps the full harness — lint, the twelve skills, integration tests, E2E, JS unit tests, mutation and counterfactual. A theme keeps lint and the twelve skills and **no test layer at all**: no `tests/bootstrap.php`, no `.config/phpunit.integration.xml.dist`, no `tests/js/`, no `tests/e2e/`, no mutation, no counterfactual.
2. **All thirteen projects are in scope.** The six deferred themes are migrated to stage 5 in the same pass.
3. **Only these findings.** Section 15's deferred mechanisms — the `inspect.py` docblock-vs-code check, Rector (AR8), activating `import/named` — are out of scope. Do not build them.
4. **`docs/ETAT-DES-LIEUX.md` is converted to English**, as `AGENTS.md` requires of repository prose.
5. **The stray files are excluded from release archives and kept in their repositories** (M7).
6. **`bin/check-coverage.sh` is documented, not deleted** (M5).
7. **The three replicas are documented, never deleted** (M1).

## H. State of the tree this register describes

The review ran read-only, so the baseline is exactly what the document claims: seven adopted projects fully staged, 0 unstaged, 0 untracked; `sync --check` → `in sync`; the generator on `main` at `4a84e77` with only `docs/ETAT-DES-LIEUX.md` and `docs/ETAT-DES-LIEUX-REVIEW.md` untracked. If any of that has changed by the time you read this, re-run the falsifiers.

Container state after the review: `wp-cli/dist-archive-command` installed and uninstalled (WP-CLI's package list is empty), all scratch removed from `/tmp` on host and container.
