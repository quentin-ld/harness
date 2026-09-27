# Work order — verify the strictness round, and prove the plumbing is sound

> **Which file to use.** This one verifies only. If the session is also meant to
> *finish* the queue (the PHPCompatibility move, the warnings hardening, the two
> remaining PHPStan campaigns), use `docs/strictness-finish-prompt.md` instead —
> it contains this audit as its Part 2 and supersedes this file for that job.

Paste this file into a fresh agent session. It is the job. The record it
verifies is `harness/docs/strictness-round.md` — **read it first, with
`DESIGN.md` §2 and §6, `docs/TOOLCHAIN.md`, and `docs/MANIFEST.md` §3 and §4** —
and the register you produce is `harness/docs/strictness-tasks.md`.

---

## The job

A round of work has just landed in this workspace: three ADRs, two new generated
templates, a new capability in the merge engine, four new checks in
`harness/inspect.py`, a migration applied to thirteen projects, and a findings
campaign that is **partly finished on purpose** (two projects remain).

Your job is **not** to trust any of it. It is to re-run every claim
`strictness-round.md` makes, find out which are true, repair what is provably
broken, and leave a register where **every check carries the command that
produced its verdict**. One check at a time. Nothing else.

The single most likely failure in this round is not a crash — it is a **claim in
a document that the code does not support**, which is the exact class of defect
this fleet keeps finding. Assume the documents are wrong until a command says
otherwise, and pay special attention to the numbers, the file lists and the
"nothing was lost" arguments.

---

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` — WordPress under DDEV,
  `https://harness.ddev.site`, **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`. It owns `sources/`, `harness/*.py`, `tests/`, `docs/`, `rollout.toml`.
  It is a *sibling* of `wp-content/`, never below it.
- **Thirteen projects** under `wp-content/`: `updatronix`, `updatronix-pro`,
  `zenpress` (plugins); `anrh-theme`, `atelierdudome-theme`, `basecoat`,
  `basecoat-gp`, `holdmywp-theme`, `holidayinarles-theme`,
  `le-bal-des-temps-daeli-theme`, `peashup-theme`, `tdf-theme`,
  `trolinenn-theme` (themes).
- **The host has no PHP, no Node, no `wp`.** Every PHP or Node command goes
  through DDEV, and inside a project through its own runtime:
  `bash bin/harness <command>`.

The current uncommitted state is the thing you are auditing. In the generator it
is **16 modified files and 5 new ones** (`git -C harness status --short`). In the
projects it is the sync output plus the findings fixes, and each project carries
one **untracked** `.config/phpstan-project.neon`.

---

## The contract — hard rules for this pass too

- **Change templates, not output.** A generated file is never edited by hand:
  fix `sources/` or the engine, then `./bin/harness sync`.
- **Evidence or it is not done.** One line per check id in
  `docs/strictness-tasks.md`, with the command and its output.
- **Never lower a gate.** No relaxed `--max-warnings`, no deleted check, no
  filesystem pattern narrowed to make a finding disappear.
- **Never bypass a hook.** `--no-verify` is a hard-rule violation.
- **An exclusion is a decision.** If a finding must be suppressed, it goes in the
  project's own `.config/phpcs-project.xml` or `.config/phpstan-project.neon`,
  with a comment saying why, and it excludes the narrowest thing that covers the
  case — never a blanket pattern.
- **No new dependency.** `pyproject.toml`'s `dependencies` stays empty; Python
  stdlib only.
- **Deterministic output.** Two syncs of the same input are byte-identical.
- **Tests before sources.** New behaviour gets new tests. The suite is 421 cases;
  a number that moves must be explained.
- **Language.** Everything written into the repository is US English.
- **Scratch goes in `.cache/`.** It is gitignored everywhere and excluded from
  every archive. Clean it up.

---

## Your licence

**You may repair:** a bug in the generator, a template that does not do what
`strictness-round.md` says, a check that fires wrongly, a test that is wrong, a
figure in the documents that a command contradicts, and a genuinely dead file
you can prove is dead.

**You may not:** finish the two unfinished PHPStan campaigns as a *repair*
(§G). They are the owner's next step, not a defect in this round. You may
*count* them and confirm the record.

**If you meet a fork this order does not settle** — a claim you can neither
confirm nor refute, or a repair that would change a decision — record it as
`QUESTION` with the evidence and move on. Do not invent the answer.

---

## Order of work

**Phase 0 — baseline, no edits.** Read `strictness-round.md` end to end, then
`DESIGN.md` §0–§2 and §6, `docs/TOOLCHAIN.md`, `docs/MANIFEST.md` §2–§4, and
ADRs 0017, 0018, 0019. Write the claim list: every factual assertion the record
makes, as a numbered line, so the checks below have something to attach to. Run
A1–A3 and record them before touching anything.

**Phase 1 — the generator (A).** Its own plumbing, before the projects.

**Phase 2 — the two new generated sources (B).** The heart of ADR 0017/0018.

**Phase 3 — the merge and its removals (C).** ADR 0019, where the subtle bugs
live.

**Phase 4 — the fleet's gates (D).** One project at a time, all thirteen.

**Phase 5 — cleaning (E).** Nothing dead, nothing stray.

**Phase 6 — the documents (F).** Every claim and every figure.

**Phase 7 — the deliberate remainder (G), then the closing run.** Then write the
register and the report to the owner.

---

## A — the generator's plumbing

| id | command | expect |
|---|---|---|
| A1 | `cd ~/_DDEV/_harness/harness && python3 -m unittest discover -s tests -t .` | `OK`, and the count matches `strictness-round.md` §5 (421). A different number is not automatically wrong — but it must be explained. |
| A2 | `./bin/harness sync --check` | `in sync.` Anything else means sources and output disagree. |
| A3 | `bash .githooks/pre-commit` | exit 0. It runs the suite and `sync --check`. |
| A4 | `ls docs/adr/ \| wc -l` and `grep -n "0017\|0018\|0019" DESIGN.md` | 19 ADRs; all three new ones named in `DESIGN.md`'s section map (§2 row for 0018/0019, §6 row for 0017). |
| A5 | `grep -n "^PHPCS_FLOOR_RULES\|^PHPSTAN_FLOOR_INCLUDES\|^FRONT_END_SHADOWS\|^FRONT_END_PACKAGES" harness/inspect.py` | the four constants exist; `FRONT_END_PACKAGES` is **gone**. If it is back, someone re-declared a front-end package (see C4). |
| A6 | `./bin/harness doctor --all` | no traceback; thirteen adopted; only the known replicas as noise. |
| A7 | `grep -A2 "^dependencies" pyproject.toml` | empty. |
| A8 | `grep -rn "/home/quentin\|/var/www/html" sources/ \| grep -v "^Binary"` | **nothing in a template.** A generated file must never name a host path (DESIGN §0). |
| A9 | `grep -c "custom\\\|bespoke" DESIGN.md docs/TOOLCHAIN.md docs/MANIFEST.md` | every hit is explicitly about the past or about "what is not on the floor". §F1 checks the worst offender. |
| A10 | `./bin/harness inspect --help 2>&1; grep -c "def _[a-z_]*check\|^    for check in (" harness/inspect.py` | the docstring's count matches the number of checks registered in `inspect()`. |

## B — the two new generated sources

Run B1–B5 over all thirteen; the loop is in `db` below.

| id | command | expect |
|---|---|---|
| B1 | per project: `grep -c '<rule ref=' .config/phpcs.xml` and the three names | `WordPress`, `PHPCompatibilityWP`, `VariableAnalysis` all present, each exactly once. |
| B2 | per project: the three includes + `phpstan-project.neon` in `.config/phpstan.neon` | present; `level: 8`; and **no** `level:` anywhere else in that file. |
| B3 | per project: `grep -c "bootstrapFiles" .config/phpstan.neon` | `1` for the three plugins (they have `.config/phpstan-bootstrap.php`), `0` for the ten themes. A theme naming a file it does not have is a defect. |
| B4 | per project: `grep -n "phpstan-project.neon" .harness/manifest.json` | present, with `"class": "seed"`. If it says `owned`, a project's own parameters will be destroyed on the next sync. |
| B5 | **the regression proof.** Per project: analyse with level 8 + the WordPress extension + `.config/phpstan-project.neon` and **no** strict rules | **0 findings.** This is the claim that the migration lost nothing. If any project is non-zero, ADR 0018's migration dropped something and that is the finding of the pass. |
| B6 | `grep -rn "strict-rules\\\|deprecation-rules" .config/phpstan.neon` | both, in all thirteen. An installed rule package that nothing includes is what this round exists to end. |

`db` — the loop the per-project checks use. It reproduces the path lists the
runtime uses (`_code_paths` for PHPStan, that plus the test tree for PHPCS):

```bash
cd ~/_DDEV/_harness
for rel in plugins/updatronix plugins/updatronix-pro plugins/zenpress \
           themes/anrh-theme themes/atelierdudome-theme themes/basecoat \
           themes/basecoat-gp themes/holdmywp-theme themes/holidayinarles-theme \
           themes/le-bal-des-temps-daeli-theme themes/peashup-theme \
           themes/tdf-theme themes/trolinenn-theme; do
  ddev exec -- bash -c "cd /var/www/html/wp-content/$rel && \
    vendor/bin/phpcs --standard=.config/phpcs.xml --report=json \$(ls functions.php */index.php 2>/dev/null; echo inc) 2>/dev/null | head -c 200"
done
```

or, more faithfully, ask the generator for the facts and build the list from
`Project.source_dirs` the way `strictness-round.md` §3 describes.

## C — the merge and its removals

| id | command | expect |
|---|---|---|
| C1 | `grep -rn '"x-harness"' wp-content/*/*/package.json` | **nothing.** The reserved key is consumed by `sync` and must never reach a file. |
| C2 | per project, `python3 -c` over `package.json` | no `eslint`, `stylelint`, `prettier`, `@wordpress/eslint-plugin`, `@wordpress/prettier-config`, `@wordpress/stylelint-config`, and no `"prettier"` key. The whole front end is `@wordpress/scripts` plus each project's own test tooling. |
| C3 | `python3 -c` over `wp-content/themes/tdf-theme/package.json` | none of `lint-js`, `lint-scss`, `build-css`, `build-js`, `build-i18n`, `lint-php`, `watch`, `watch-scss`, `zip-theme`, `default`. This is the residue ADR 0019 was written for. |
| C4 | `cd harness && ./bin/harness sync && ./bin/harness sync --check` | the second run reports `UNCHANGED` for every `package.json` and `in sync.` A merge that keeps re-deleting or re-adding is a bug. |
| C5 | add a script of your own to one project's `package.json`, sync, confirm it survives, then remove it | a key the project wrote is never on the removal list. **Restore the file exactly** (`git -C <project> checkout -- package.json` is not available — the projects are staged; capture the hash first and restore by hand). |
| C6 | `grep -rn "remove_keys\|outstanding_removals\|split_harness_directives" harness/` | the three exist and `_apply_merge` calls all three; `json_contains` is still used only where a removal is not declared. |
| C7 | `python3 -m unittest tests.test_render tests.test_sync -v 2>&1 \| grep -c "ok$"` | the removal tests run, including the guard "a template cannot write and delete one key". |

## D — the fleet's gates, per project

For each of the thirteen, in this order:

| id | check | expect |
|---|---|---|
| D1 | `bash bin/harness lint:wpcs` | **0 errors** in all thirteen. Warnings are expected and do not fail. |
| D2 | `bash bin/harness lint` (WPCS + PHPStan) | plugins fail only on the two campaigns in §G. The eleven finished projects must be **clean**. |
| D3 | `npm run lint` and `npm run lint:css` | clean (`--max-warnings=0` is in the scripts). |
| D4 | the `format` probe — **never `npm run format` on the real tree**, it writes: `printf 'const a = {b:1}\n' > .cache/fe/probe.js && npx wp-scripts format .cache/fe/probe.js && rm -rf .cache/fe` | succeeds. If it prints *"Incompatible version of Prettier was found in your project"*, a bare `prettier` has been hoisted to the root again and D5 will fail too. |
| D5 | `node -e 'console.log(require("prettier/package.json").name)'` | `wp-prettier`, in all thirteen. |
| D6 | `npm run build` then `git status --porcelain \| wc -l` before and after | the build succeeds and the committed output does not change. |
| D7 | `bash bin/harness zip` | the archive is written and its verifier prints the entry count and the path lists it checked. Nothing development-only inside. |
| D8 | `bash .githooks/pre-commit` | exit 0 for the eleven finished projects. |
| D9 | `bash .githooks/pre-push` for **one** plugin and **one** theme | the plugin fails only on D2's campaign; the theme passes. A theme carries no test layer, so its pre-push is the full lint and nothing more. |
| D10 | behaviour, not just gates: `cd wp-content/plugins/updatronix-pro && bash bin/harness test`, and `cd wp-content/plugins/zenpress && bash bin/harness integration` | both pass. These two had real code changed; the record claims 146/443 and 10/185. |

## E — cleaning

| id | command | expect |
|---|---|---|
| E1 | `find` for `esbuild*`, `gulpfile*`, `webpack.config*`, `zip.js`, `i18n.js`, `build.js`, `*stylelint*`, `.eslintrc*`, `eslint.config*`, `*prettier*`, `*php-cs-fixer*`, `Gruntfile*` under `wp-content/*/*` minus `node_modules`, `vendor`, `.cache`, `.git` | **nothing.** |
| E2 | `grep -l "automattic/vipwpcs" wp-content/*/*/composer.json wp-content/*/*/composer.lock` | **nothing** in a project. (`wp-content/plugins/plugin-check` is a vendored third-party plugin, not a fleet project — it is allowed to have its own.) |
| E3 | `python3 -c` over every `package.json`: the first word of every script | only `wp-scripts`, `bash`, `composer`, `npm`. Never `node`, `eslint`, `prettier`, `gulp`. |
| E4 | per project `git status --porcelain \| grep '^??'` | only `.config/phpstan-project.neon`. |
| E5 | `find wp-content -name "probe*" -o -name "harness-probe" -o -path "*/.cache/fe/*"` | nothing. |
| E6 | `./bin/harness inspect` over the fleet | `legacy-toolchain` and `script-target` report **0 findings**. They are the two checks that would catch what E1–E3 check by hand. |
| E7 | `ls wp-content/*/*.zip` and `git -C <project> ls-files --error-unmatch <project>.zip` | any archive present is **untracked**. `basecoat.zip` was regenerated during a smoke test; nothing may have entered git. |

## F — the documents

| id | check | expect |
|---|---|---|
| F1 | `grep -n "replaces\\\|custom .esbuild\\\|custom .eslint\\\|custom .stylelint\\\|custom .zip\\\|custom .i18n" DESIGN.md` | **nothing.** §6's table is `need \| tool`; its third column read as an inventory of live tools and was misread twice, which is why it is gone. A `custom …` cell in `DESIGN.md` is a bug in `DESIGN.md`. |
| F2 | `grep -n "vipwpcs" docs/TOOLCHAIN.md DESIGN.md harness/inspect.py` | only where it is explained as **removed**, never as installed or on the floor. |
| F3 | `grep -n "Twenty-four sources" docs/MANIFEST.md` and the table beneath | 24, and both new destinations listed with the right class (`owned` for `phpstan.neon`, `seed` for `phpstan-project.neon`). |
| F4 | read ADR 0018's Decision, then run B3 and B5 | the code does what the ADR says. Same exercise for 0017 (B1, B2, B6, F2) and 0019 (C1–C4). |
| F5 | every figure in `strictness-round.md` §3, §9, §10 and `docs/TOOLCHAIN.md`'s cost table | either reproduced by your own command, or marked as a record taken at a time. A number with neither is a finding. |
| F6 | `grep -n "None of these is implemented yet" docs/MANIFEST.md` | **nothing.** §6's checks are all implemented now; the sentence was stale and was corrected. |
| F7 | `docs/strictness-round.md` §6's claim that the seed wrote only where the file was absent | spot-check one project: `git -C wp-content/themes/holdmywp-theme diff -- .config/phpstan-project.neon` shows the file is new and carries the project's own `ignoreErrors`/`scanFiles`/`scanDirectories`. |

## G — the deliberate remainder

| id | check | expect |
|---|---|---|
| G1 | per project, `bash bin/harness lint \| tail -3` | **anrh-theme 54** and **updatronix 167**; the other eleven at zero. A different number is not automatically wrong — but it must be *counted and explained*, never assumed. |
| G2 | `python3 -m msgs`-style dump of the two remaining projects' findings | every identifier is a `phpstan-strict-rules` one (`cast.useless`, `empty.notAllowed`, the `*NotBoolean` family) or `arrayFilter.strict`. If a **non-strict** identifier appears — `method.nonObject`, `offsetAccess.notFound`, `foreach.nonIterable`, `nullCoalesce.*` — then a partial fix left a *new* problem behind, and that one **is** a finding for this pass. |
| G3 | confirm no project is half-edited | every changed `.php` file passes `php -l`, and `phpcs` is 0 for that project. A project mid-campaign must still be clean on everything except G1's count. |

---

## Decisions already taken — do not re-litigate

1. **`WordPressVIPMinimum` and `automattic/vipwpcs` are out**, permanently. The
   owner's instruction was to clear it, not to leave an opt-in.
2. **The merge declares no front-end package.** The measurement is in
   `strictness-round.md` §5 and ADR 0019: declaring one fails `npm install` on a
   peer, or hoists a bare `prettier` that stops `wp-scripts format`. "Declare the
   devDeps" was the owner's first instinct and the measurement overruled it.
3. **`.config/phpstan.neon` is `owned`.** A project's parameters go in
   `.config/phpstan-project.neon`. Do not move them back.
4. **The merge may delete declared keys** (ADR 0019). It is not destroying work:
   it deletes only names the harness generated or superseded, reports each one,
   and never a pattern.
5. **The two unfinished campaigns are Step 5, not a defect** (G1).
6. **Nothing is committed.** The owner reviews and commits; the generator never
   commits a project.
7. Level stays 8 and `bleedingEdge` stays off — both measured, in
   `docs/TOOLCHAIN.md`.

---

## Traps, collected

- **`ddev exec` for everything.** The host has no PHP and no Node; a bare
  `php -l` or `npx` will either fail or silently use the wrong thing.
- **PHPStan's test-tree exclusion.** `_phpstan_paths()` is `_code_paths()` and
  **does not include `tests/`**; PHPCS's does. Measuring PHPStan over the test
  tree inflates `updatronix` from 167 to 632 and is the mistake that produced a
  wrong first baseline in this round.
- **`ddev exec -- bash -c '...'` and quoting.** A heredoc inside the command is
  cheaper than escaping; `$` and `!` need care. Have the container write a script
  to `/tmp` and run it with `</dev/null` — a PHP or Node child will otherwise eat
  the rest of a piped script on stdin.
- **`composer remove` needs `--no-interaction`**, and an ERESOLVE on `npm
  install` in a project with a lock pinning an older `stylelint` is expected and
  cured by a clean re-resolve.
- **`.cache/` is gitignored everywhere.** Use it for probes; remove them.
- **The two `.reasonix` directories.** `~/_DDEV/_harness/.reasonix/skills/` is the
  site control plane; `~/_DDEV/_harness/harness/.reasonix/` does not exist. The
  project mirrors are inside each project.
- **`wp-scripts format` always writes.** Never run it as a check on the real
  tree; probe a throwaway file (§D4).
- **Whole-file rewrites reflow.** A `merge` re-renders a document when it changes
  anything, so a diff that looks like a reshuffle may be the merge doing its job.
  Check the *content*, not the line order.
- **Numbers move as you work.** Restate every figure from the tree as it then is;
  never copy one forward from a document.

---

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
    npm run lint        >/dev/null 2>&1 && printf ' lint:ok'     || printf ' lint:FAIL'
    npm run lint:css    >/dev/null 2>&1 && printf ' css:ok'      || printf ' css:FAIL'
    npm run build       >/dev/null 2>&1 && printf ' build:ok'    || printf ' build:FAIL'
    bash bin/harness zip >/dev/null 2>&1 && printf ' zip:ok'     || printf ' zip:FAIL'
    echo )
done
```

## Definition of done

1. `docs/strictness-tasks.md` exists and **every id has a line with its command
   and its output**, marked `PASS`, `FIXED`, `RECORDED` or `QUESTION`.
2. Every claim in `docs/strictness-round.md` is either confirmed by a command you
   ran or listed as a `QUESTION` with the evidence.
3. `python3 -m unittest discover -s tests -t .` passes.
4. `./bin/harness sync --check` says `in sync.`
5. B5 holds: the level-8 baseline is **0** in all thirteen projects.
6. phpcs errors are **0** in all thirteen; PHPStan strict is 0 in eleven, and the
   remaining two match G1 exactly.
7. No `x-harness` key, no front-end shadow dependency and no `vipwpcs` reference
   survives anywhere (C1, C2, E2).
8. Every repair is at its source, carries a test, and has been synced and proven.
9. Nothing under `wp-content/` is committed; every project is left fully staged.
10. A report to the owner: each check, its verdict, and the command that proves
    it — and, separately, the list of anything you found that the record got
    wrong.
