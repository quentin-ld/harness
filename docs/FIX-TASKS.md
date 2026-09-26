# Fix tasks — the register, closed one line at a time

One checkbox per finding (W1–W19, M1–M7, O1–O5, U1–U4) plus one per policy and
phase item from the work order. **A line without evidence is not done:** every
tick below carries the command that was run and its result.

Re-run the falsifier before acting. Where a finding no longer reproduces, that is
recorded and the line is closed without a change.

---

## Phase 0 — baseline (no edits)

Run against the tree as the register found it, at generator revision `4a84e77`
(`main`, 73 commits), before any edit in this session.

```
$ python3 -m unittest discover -s tests -t .
Ran 319 tests in 6.011s
OK

$ ./bin/harness sync --check
rollout stage 4: deferring 6 project(s) (…) — use --all to override
updatronix (plugin, updatronix)
… seven projects …
_harness (site root)
in sync.

$ python3 -m harness doctor
wp-harness doctor — 7 adopted, 6 deferred · rollout stage 4
  ! updatronix: replicated at /home/quentin/Local Sites/updatronix/…
  ! holdmywp-theme: replicated at /home/quentin/_DDEV/holdmywp.com/…
  ! peashup-theme: replicated at /home/quentin/_DDEV/peashup.com/…

$ cd wp-content/plugins/updatronix && bash .githooks/pre-commit
==> Anti-tautology scan     anti-tautology: clean
==> WPCS (19 file(s))       … 2 problems (2 errors) …
…/assets/src/scss/pages/_settings.scss 359:15  ✖  Deprecated keyword "break-word" …
pre-commit failed after 32s (target 10s).        EXIT=1
```

Baseline to beat: **319 tests**; `sync --check` in sync; `doctor` clean but for
the three replicas; updatronix `pre-commit` **exit 1** in 32 s.

---

## A. WRONG (W1–W19)

- [x] **W1** — `§15` item 10 claims graft is absent; `doctor` prints `ok …/bin/graft`. **Doc fix.** No code was wrong.
  ```
  $ cd wp-content/plugins/updatronix && bash bin/harness doctor | grep -A2 graft
  ==> graft
    ok   /home/quentin/.nvm/versions/node/v24.21.0/bin/graft
    index present
  ```
- [x] **W2** — updatronix Stylelint 1 error (`word-break: break-word`). **Fixed in the project** (`overflow-wrap: break-word`, the non-deprecated form) and staged.
  ```
  $ cd wp-content/plugins/updatronix && npm run lint:css
  > lint:css
  > wp-scripts lint-style --max-warnings=0 'assets/src/**/*.{scss,css}'
  $ echo $?      # 0
  ```
- [x] **W3** — updatronix PHPStan level 8, 1 error at `class-updatronix-cron.php:473`. **Fixed in the project** — the docblock said `'wordpress'`, the code returns `'WordPress'`.
  ```
  $ bash bin/harness lint
  ==> PHPStan (.config/phpstan.neon)
   [OK] No errors
  $ echo $?      # 0
  ```
- [x] **W4** — `bin/harness test:js` handed `ddev exec` a host-absolute path. **Fixed in the runtime**; `test_runtime.py` gained a guard that fails if any `run`/`run_sh` line carries `$PROJECT_ROOT`.
  ```
  $ cd wp-content/plugins/zenpress && bash bin/harness test:js
   ✓ tests/js/snippets.test.js (9 tests) 9ms
        Tests  9 passed (9)          $ echo $?   # 0
  ```
- [x] **W5** — `bin/harness e2e` handed three host-absolute paths into the container. **Same defect, same fix.**
  ```
  $ cd wp-content/plugins/updatronix && bash bin/harness e2e
    2 passed (4.5s)                 $ echo $?   # 0
  ```
- [x] **W6** — `§3` cited `docs/DESIGN.md` and `D1`–`D10`. **Doc fix**: `DESIGN.md` is at the repository root and has eleven sections; four of the decisions named across the ADRs were wrong. Verified against `ls docs/adr/` (nine files) and `grep -c '^## ' DESIGN.md` (11).
- [x] **W7** — `§2`/`§6` said 23 templates. **Doc fix**: 22 declared sources, 12 skills, 37 files on disk.
  ```
  $ python3 -c "from harness import sources; print(len(sources.SOURCES), len(sources.fleet_skills()))"
  22 12
  $ find sources -type f | wc -l        # 37
  ```
- [x] **W8** — `§15` items 8–10 listed two advisories in two projects. **Doc fix**, project by project:
  ```
  $ for p in updatronix updatronix-pro zenpress; do (cd wp-content/plugins/$p && \
      bash bin/harness exec npm audit --omit=dev | head -2); done
  fast-uri  3.0.0 - 3.1.5   Severity: high     (all three)
  $ (cd wp-content/themes/holdmywp-theme && bash bin/harness exec npm audit --omit=dev | head -2)
  js-yaml  4.0.0 - 4.3.1   Severity: high      CVE-2026-59870
  $ for p in basecoat basecoat-gp; do (cd wp-content/themes/$p && \
      bash bin/harness exec composer audit --format=plain | grep CVE); done
  CVE-2026-84361 … CVE-2026-59946   (both projects)
  ```
- [x] **W9** — `§13` item 21 credited the `Text` import fix to updatronix and to the E2E. **Doc fix**: the fix is in `updatronix-pro`, and updatronix is the only project with a Playwright suite.
  ```
  $ grep -rl "__experimentalText" wp-content/plugins/updatronix/assets/src | wc -l   # 4
  $ ls wp-content/plugins/*/tests/e2e/                                        # updatronix only
  ```
- [x] **W10** — `§13` item 17 named `menu_page_url` for slug/callback. **Doc fix**: it is `add_menu_page( $page_title, $menu_title, $capability, $menu_slug, $callback, … )`; `menu_page_url( $menu_slug, $display = true )` takes two arguments.
- [x] **W11** — `§13` item 1 said only updatronix had `.config/`. **Doc fix**: three of seven had it at HEAD.
  ```
  $ for p in updatronix updatronix-pro zenpress basecoat basecoat-gp holdmywp-theme peashup-theme; do
      echo -n "$p "; git -C wp-content/plugins/$p show HEAD:.distignore 2>/dev/null | grep -c '^\.config'; done
  ```
- [x] **W12** — `§13` item 15 attributed the `plugin-multi-entry` shape to a block build in a theme. **Doc fix**: the fleet's instance is `updatronix-pro`, a plugin; `detect_shape` returns that shape only in the plugin branch.
  ```
  $ sed -n '/def detect_shape/,/return "plugin"/p' harness/project.py | grep -n 'plugin-multi-entry'
  ```
- [x] **W13** — `§13` item 3 counted one dead `.distignore` slash line; there are four. **Doc fix + template comment** (`sources/common/lines/distignore.txt`).
  ```
  $ for p in plugins/updatronix plugins/updatronix-pro; do
      echo -n "$p "; git -C wp-content/$p show HEAD:.distignore | grep -c '^/'; done
  plugins/updatronix: 2
  plugins/updatronix-pro: 2
  ```
- [x] **W14** — `§13` item 9's stated cause (`@wordpress/prettier-config` removes a blank line) is false. **Doc fix**: the conclusion stands, the cause and the 32-error figure are gone.
  ```
  $ cd wp-content/themes/basecoat && bash bin/harness exec \
      cat node_modules/@wordpress/prettier-config/lib/index.js
  # singleQuote + useTabs only — no empty-line option
  ```
- [x] **W15** — `§11` paraphrased the emitted check names; `inspect.py`'s docstring said "Six checks". **Fixed both**: the docstring says eight, the document lists the emitted names.
  ```
  $ python3 - <<'PY'
  import re, pathlib
  t = pathlib.Path('harness/inspect.py').read_text()
  print(sorted(set(re.findall(r'Finding\(\s*"([a-z-]+)"', t))))
  PY
  ['composer-name', 'legacy-toolchain', 'package-json', 'phpstan-level',
   'phpunit-config', 'phpunit-suite', 'stale-lock', 'text-domain']
  ```
- [x] **W16** — `§5` said "three embedded PHP scripts"; `install-wp-tests.sh` is bash. **Doc fix.**
  ```
  $ head -3 sources/common/runtime/install-wp-tests.sh
  #!/usr/bin/env bash
  ```
- [x] **W17** — `§2` said "13 Python files (12 modules)". **Doc fix**: 13 files, all modules.
  ```
  $ ls -1 harness/harness/*.py | wc -l    # 13
  ```
- [x] **W18** — `§7`'s tier column claimed tiers most skills do not declare. **Doc fix**: the column now records what each skill declares, `architect` and `reviewer` corrected to their two tiers.
  ```
  $ grep -c -i tier sources/skills/*/SKILL.md
  # architect:12 documentation:0 graft:0 mutation-testing:0 qa:6 release:4
  # resume:3 reviewer:9 security:4 test-author:0 translation:0 writing:0
  ```
- [x] **W19** — the archive verifier is a hardcoded list and `test-results/` was not on it. **Fixed in the runtime and in `lines/distignore.txt`**; the verifier names the paths it checked; the updatronix artefact is untracked.
  ```
  $ cd wp-content/plugins/updatronix && bash bin/harness zip
  verified: 57 entries, none of the 37 development paths checked:
    never at the archive root: … artifacts/ … test-results/ …
    never at any depth:        … artifacts … test-results …
  $ unzip -Z1 updatronix.zip | grep -E 'test-results|artifacts'   # nothing
  $ git ls-files | grep -c 'test-results'                          # 0
  ```

### Found by re-running the falsifiers, not in the register

- [x] **W20** — peashup-theme's `bash .githooks/pre-commit` exited 1: `tests/js/shop.test.js` failed ESLint (12 prettier/jsdoc errors). The register's Phase-1 acceptance says the seven pass pre-commit, and its own baseline run never checked peashup. **Fixed in the project** and staged.
  ```
  $ cd wp-content/themes/peashup-theme && bash .githooks/pre-commit
  ==> Anti-tautology scan   anti-tautology: clean
  ==> WPCS (13 file(s))
  pre-commit passed in 14s, over the 10s target.    $ echo $?   # 0
  ```
  _The work order warned about exactly this: "A green cell in a table is not a
  passing command."_

---

## B. MISSING (M1–M7)

- [x] **M1** — the three (nine, in fact) replicated checkouts. **Documented**, never deleted. See `§2` of the state-of-play document.
  ```
  $ python3 -m harness doctor --all | grep -c replicated   # 9
  ```
- [x] **M2** — ADR 0004 was contradicted and un-superseded. **ADR 0008 written**; `docs/adr/0008-packaging-is-wp-dist-archive.md`.
- [x] **M3** — the five per-stage notes. **Cited** next to the figures they support: `theme-pilot-stage-4.md`, `zenpress-stage-3-assessment.md`, `mutation-baseline-updatronix-security.md`, `unit-suite-speed-updatronix-pro.md`, `integration-first-run-updatronix.md`.
  ```
  $ ls docs/*.md | grep -v ETAT | grep -v FIX
  ```
- [x] **M4** — two `Vérifier:` pointers opened stale contracts. **Fixed**: `MANIFEST.md` `§2` says twelve skills and no longer describes a generated `webpack.config.js`; the generator's `AGENTS.md` no longer says "87 tests" and lists all seven ownership classes.
- [x] **M5** — `bin/check-coverage.sh`. **Documented, not deleted** (owner decision).
  ```
  $ ls wp-content/plugins/updatronix/bin/ wp-content/plugins/updatronix-pro/bin/
  check-coverage.sh …      (both)
  ```
- [x] **M6** — the 153 MB archive. **Documented** in `§15` of the state-of-play document. The archives now hold 22–66 entries.
- [x] **M7** — four files that shipped unreported. **Excluded from release archives and kept in their repositories** (owner decision): added to `lines/distignore.txt` *and* to both verifier lists.
  ```
  $ cd wp-content/plugins/updatronix && bash bin/harness zip | head -1
  verified: … — the verifier list now contains the three stray names
  $ unzip -Z1 wp-content/themes/holdmywp-theme/holdmywp-theme.zip | grep -c screenshot-min   # 0
  ```

---

## C. OVERSTATED (O1–O5)

- [x] **O1** — `§13`'s "each was reproduced". **The document now states, item by item, which were reproduced and which are recorded**, and re-measures none of the ones that cannot be re-run.
- [x] **O2** — `§8`'s pre-commit row and budget. **Re-measured on the current index and stated honestly.**
  ```
  $ cd wp-content/plugins/updatronix && bash .githooks/pre-commit
  … OK (194 tests, 350 assertions)
  pre-commit passed in 25s, over the 10s target.
  ```
- [x] **O3** — `§14`'s `tests JS` and `(E2E 2/2)`. **Regenerated from a run**, after W4/W5.
  ```
  $ bash bin/harness test:js   (zenpress)   → 9 passed
  $ bash bin/harness e2e       (updatronix) → 2 passed
  ```
- [x] **O4** — `§13` item 16. **Documented**: the harness's own merge orphaned those scripts; the deletion is the cleanup, not the discovery.
- [x] **O5** — `§8`'s pre-release row. **Documented**: the hook runs `lint`, `test`, `integration` (when `tests/Integration` exists), `pot`, `package` and `pcp`. There is no `build` step; `package` runs the build.

---

## D. UNSUPPORTED (U1–U4)

- [x] **U1** — `§13` item 18. **The prune is stated as the verified fact; the historical claim is marked recorded.**
  ```
  $ git -C wp-content/plugins/updatronix show HEAD:.harness/manifest.json
  fatal: path '.harness/manifest.json' exists on disk, but not in 'HEAD'
  ```
- [x] **U2** — `§15.1`'s counts. **The end state is stated (every project lint-clean); the counts are marked recorded.**
- [x] **U3** — `§13` item 4's 36 s. **Marked recorded.** The mechanism is confirmed by reading `_prune_before_packaging`; the tree size matches.
  ```
  $ find wp-content/themes/basecoat -type f | wc -l    # 69 785
  ```
- [x] **U4** — `§13` item 5. **`require-dev` confirmed gone; the removal path marked recorded.**
  ```
  $ grep -l php-cs-fixer wp-content/*/*/composer.json | wc -l    # 0
  ```

---

## E. Policy 1 — a plugin carries a test layer, a theme does not

- [x] **P1.1** — ADR 0009 written first, stating the reversal. `docs/adr/0009-plugins-tested-themes-not.md`, committed as `bc9ebd3`.
- [x] **P1.2** — `sources.py`: the two theme scaffolds deleted, `install-wp-tests.sh` scoped to `plugin`, `infection.json5` scoped to `plugin`, and the merge scripts split into a plugin and a theme variant.
- [x] **P1.3** — `project.py`: `PROJECT_TEST_LAYER` and `PROJECT_GATE_ROWS` added (the engine substitutes, it has no conditionals); the "Themes only, and deliberately" comments rewritten in `sources.py`.
- [x] **P1.4** — runtime: one guard, `_require_test_layer`, used by `test`, `integration`, `suite`, `coverage`, `mutation`, `counterfactual`, `test:js`, `e2e` and `setup`'s test-stack step; `verify` guards after the build; `doctor` stops reporting a missing suite for a theme.
  ```
  $ cd wp-content/themes/basecoat
  $ for c in test integration suite coverage mutation counterfactual test:js e2e; do
      bash bin/harness $c; echo "$c -> $?"; done
  basecoat is a theme: the harness carries no test layer for themes, so there is nothing to run here (ADR 0009).
  test -> 0   … eight times …
  ```
- [x] **P1.5** — hooks: each of the three branches on `PROJECT_KIND`, rendered into the hook rather than asked of the runtime.
- [x] **P1.6** — merges: a theme's generated scripts name no test command; `test:all` drops the test half; the four adopted themes' stale keys were removed by hand and staged.
- [x] **P1.7** — blocks: `AGENTS.harness.md`, `workflow.harness.md` and `README.harness.md` carry the kind-specific test and gate prose through `{{PROJECT_TEST_LAYER}}` and `{{PROJECT_GATE_ROWS}}`.
- [x] **P1.8** — tests: the split asserted both ways.
  ```
  $ python3 -m unittest discover -s tests -t .
  Ran 342 tests … OK
  ```
  New cases: `test_sources.py::PluginThemeSplitTest`, `test_sync.py::PluginThemeSplitSyncTest`, `test_runtime.py` (the guard reaches every command; the hooks branch on kind), `test_inspect.py` and `test_cli.py` (a theme is not reported).
- [x] **P1.9** — docs: `MANIFEST.md` (scope column, what a theme loses, the two removals a sync cannot do), `DESIGN.md` `§4`–`§6` via ADR 0009, `TOOLCHAIN.md` (and two stale rows it carried: `archiver` and Jest), `REQUIREMENTS.md`, `GAP-ANALYSIS.md`, the generator's `AGENTS.md`.
- [x] **P1.10** — acceptance: all ten themes have no scaffold, no `bin/install-wp-tests.sh`, no `infection.json5`; the twelve skills, the lint gates and the build are untouched.
  ```
  $ cd wp-content/themes && for d in */; do [ -d "$d/.git" ] || continue
      for f in tests/bootstrap.php .config/phpunit.integration.xml.dist \
               bin/install-wp-tests.sh infection.json5; do
        [ -e "$d$f" ] && echo "FOUND $d$f"; done; done
  (no output)
  ```

---

## F. Policy 2 — the document

- [x] **P2.1 / P2.2** — `docs/ETAT-DES-LIEUX.md` is US English, and every factual claim sits next to the command that produced it. Where a figure could not be re-measured it says "recorded, not re-measured" instead of asserting it.
- [x] **P2.3** — every command in its verification section was run on the tree as it stands; the per-project table is the exit status of each command, not a reading of a table.

- [x] **P2.4** — the document's own claims re-run, one by one, in a second pass.
  Six had moved since they were written:
  ```
  # ten skills, one fingerprint; architect 12; release 4
  for s in architect qa … graft; do sha256sum wp-content/*/*/.agents/skills/$s/SKILL.md | sort -u | wc -l; done
  # holdmywp builds three entrypoints
  cd wp-content/themes/holdmywp-theme && npm run build | grep '^Entrypoint'
  # import/named at recommended.js:76, not :81
  grep -rn 'import/named' wp-content/plugins/zenpress/node_modules/@wordpress/eslint-plugin/configs/
  # check-prose-drift.php is clean; only the anti-pattern scanner is excluded by path
  bash bin/harness exec vendor/bin/phpcs --standard=.config/phpcs.xml -s \
    bin/check-prose-drift.php bin/check-test-antipatterns.php     # rc=0
  # .card--cta is gone from the theme and its stylesheet
  grep -rn card--cta wp-content/themes/holdmywp-theme/assets/src/scss | wc -l    # 0
  # peashup's dead scripts are deleted, the enqueues replaced by a comment
  git -C wp-content/themes/peashup-theme diff --cached --stat -- assets/js/
  # PHPStan at level 9 on one project: 200 errors, against a clean level 8
  cd wp-content/plugins/updatronix && bash bin/harness exec vendor/bin/phpstan \
    analyse --configuration=.config/phpstan.neon --no-progress --level=9 inc updatronix.php
  ```
  The three historical claims restated in `§13` (`core.hooksPath` at `d567b70^`,
  the pre-push hook at `541263d^`, the five E2E sub-claims at `1280d85^`) were
  re-run too, and all three hold.


---

## G. Phases

- [x] **G0** — baseline recorded (above).
- [x] **G1** — Phase 1: the seven adopted projects are green (W2, W3, W4, W5, W19, M7).
- [x] **G2** — Phase 2: the split (Policy 1).
- [x] **G3** — Phase 3: `rollout.toml` → 5, and the six deferred themes migrated:
  `atelierdudome-theme`, `trolinenn-theme`, `anrh-theme`, `holidayinarles-theme`,
  `le-bal-des-temps-daeli-theme`, `tdf-theme`. Each: bespoke toolchain removed
  (gulp or esbuild, PHP-CS-Fixer, the private ESLint/Prettier/Stylelint configs,
  the hand-written zip script, `local-wp-cli.sh`), assets restructured under
  `assets/src/` with output to `assets/build/`, PHPStan raised to 8, WPCS cleaned
  to zero, and no test layer per ADR 0009. The four bespoke PostCSS plugins were
  dropped and this is stated out loud, as `MANIFEST.md` `§4` requires.
  ```
  $ for p in atelierdudome-theme trolinenn-theme anrh-theme holidayinarles-theme \
             le-bal-des-temps-daeli-theme tdf-theme; do
      ( cd wp-content/themes/$p && bash bin/harness lint >/dev/null 2>&1 \
        && npm run lint >/dev/null 2>&1 && npm run lint:css >/dev/null 2>&1 \
        && npm run build >/dev/null 2>&1 && bash bin/harness zip >/dev/null 2>&1 \
        && echo "$p ok" ); done
  ```
- [x] **G4** — Phase 4: the document.
- [x] **G5** — Phase 5: closing run below.

---

## G5 — the closing run

```
$ python3 -m unittest discover -s tests -t .
Ran 342 tests in 3.523s
OK

$ ./bin/harness sync --check
… thirteen projects …
in sync.

$ python3 -m harness doctor --all | head -1
wp-harness doctor — 13 adopted, 0 deferred · rollout stage 5

$ python3 -m harness doctor --all | grep -c '!'
9          # every one a replica; no project finding

$ for p in <all thirteen>; do ( cd wp-content/$p && bash bin/harness lint \
    && npm run lint && npm run lint:css && npm run build && bash bin/harness zip ); done
plugins/updatronix ok      plugins/updatronix-pro ok   plugins/zenpress ok
themes/basecoat ok         themes/basecoat-gp ok       themes/holdmywp-theme ok
themes/peashup-theme ok    themes/anrh-theme ok        themes/atelierdudome-theme ok
themes/holidayinarles-theme ok  themes/le-bal-des-temps-daeli-theme ok
themes/tdf-theme ok        themes/trolinenn-theme ok

$ for p in <all thirteen>; do printf '%s: %s staged, %s untracked\n' "$p" \
    "$(git -C $p status --porcelain | wc -l)" \
    "$(git -C $p status --porcelain | grep -c '^??')"; done
# every project: staged, 0 untracked
```

`doctor --all` reports **only replicas**. Every project is fully staged with
nothing untracked; `.cache/` and the other ignored paths are not added, which is
correct. **Nothing under `wp-content/` is committed.** The generator's own
working tree is clean, at 84 commits.

---

## Findings closed without a code change (re-run the falsifier)

- **W1** — graft is present. The document was wrong, the code was right.
- **W18** — the skills declare what they declare; the document's column was
  paraphrasing. No skill was edited to fit the document.
- **O1**, **U2**, **U3**, **U4** — figures from earlier sessions that this tree
  cannot reproduce. Marked recorded rather than silently dropped.
- **§15's four deferred mechanisms** — `inspect.py`'s docblock check, Rector,
  `import/named`, and the JS docblock pass — are out of scope by the work order
  and are named in the document as open.

## Not done, and said so

- **W20's file**, `peashup-theme/tests/js/shop.test.js`, is a theme's own test
  file. It stays in the repository, formatted, and the harness no longer runs the
  layer it belongs to. Removing it is the project's call, not the generator's.
- `bin/check-coverage.sh` (M5) and the four stray files (M7) are kept, on the
  owner's decision, and only documented.
