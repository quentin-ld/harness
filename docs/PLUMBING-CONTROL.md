# Plumbing and cleaning control — the harness and all thirteen projects

A **verification** pass with a limited licence to repair. It re-runs every claim
the fleet makes about itself, fixes the plumbing it can prove is broken, deletes
the files it can prove are dead, and leaves a signed-off register so the owner can
see what was checked rather than be told everything is fine.

It is the follow-up to `docs/ETAT-DES-LIEUX-FINDINGS.md` and
`docs/FIX-TASKS.md`: those closed the *document's* contradictions. This one asks
whether the **machinery** underneath is still sound, and whether anything has
rotted since.

---

## 1. Where you are

- **The site** `/home/quentin/_DDEV/_harness` — a WordPress install under DDEV,
  reachable at `https://harness.ddev.site`, and **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`, 89 commits at the time of writing. It owns `sources/` (every template),
  `harness/*.py` (the engine, 13 modules), `tests/` (342 unittest cases),
  `docs/`, `rollout.toml`. It is a *sibling* of `wp-content/`, never below it.
- **Thirteen projects** under `wp-content/`: three plugins and ten themes, all
  at rollout stage 5.

| slug | kind | text domain |
|---|---|---|
| `updatronix` | plugin | `updatronix` |
| `updatronix-pro` | plugin | `updatronix-pro` |
| `zenpress` | plugin | `zenpress` |
| `anrh-theme` | theme | `basecoat-gp` |
| `atelierdudome-theme` | theme | `atelierdudome` |
| `basecoat` | theme | `basecoat` |
| `basecoat-gp` | theme | `basecoat-gp` |
| `holdmywp-theme` | theme | `holdmywp` |
| `holidayinarles-theme` | theme | `homey` |
| `le-bal-des-temps-daeli-theme` | theme | `lbdt` |
| `peashup-theme` | theme | `peashup` |
| `tdf-theme` | theme | `tdf-gp` |
| `trolinenn-theme` | theme | `trolinenn` |

```bash
cd /home/quentin/_DDEV/_harness/harness
python3 -m harness projects --json | python3 -c "
import json,sys
for p in json.load(sys.stdin): print(p['slug'], p['kind'], p['text_domain'])
"
```

- The host has **no PHP, no Node, no npm, no `wp`**. Never call them directly.
  Reach them through DDEV, and inside a project always through its own runtime:
  `bash bin/harness <command>`.
- Two playbooks govern the work and are already loaded at the workspace root:
  `.reasonix/skills/harness/SKILL.md` (changing the generator — note the path is
  `/home/quentin/_DDEV/_harness/.reasonix/skills/`) and
  `.reasonix/skills/fleet/SKILL.md` (working across projects). Follow them.

---

## 2. Read before your first command

1. `harness/AGENTS.md` — the generator's own rules and workflow.
2. `harness/DESIGN.md` — the contract, sections 0–10. **Frozen when this pass
   ran**: a decision was changed by a new ADR in `docs/adr/`, never in place.
   *Lifted afterwards by ADR 0015 — `DESIGN.md` is the current design now, and
   the ADRs are the log.*
3. `harness/docs/MANIFEST.md` — how a project is migrated, and the defects the
   migrations found. Section 5 is the catalogue of what a green gate misses.
4. `harness/docs/ETAT-DES-LIEUX.md` — the fleet's own claim of health. Its §16 is
   the verification section you will re-run.
5. `harness/docs/FIX-TASKS.md` — the previous pass, line by line, with evidence.
6. `harness/docs/TOOLCHAIN.md`, `REQUIREMENTS.md`, `GAP-ANALYSIS.md`.
7. The code: `harness/*.py`, `sources/**`, `tests/**`.

---

## 3. The contract

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. The manifest at
`<project>/.harness/manifest.json` says what is generated. Project-owned files
(SCSS, theme PHP, a project's own `package.json` keys) are edited in the project
— that is not a violation.

**One check at a time.** Keep the register at `harness/docs/PLUMBING-TASKS.md`,
one line per check id, and paste the command and its actual output before you
tick it. A line without evidence is not done.

**Re-run the falsifier before you act on anything.** This document names two gaps
it already knows about, as calibration. Everything else is a question, not a
finding: verify, then decide. Where a claim no longer reproduces, record that and
move on.

**Never lower a gate.** No `--max-warnings` relaxed, no check deleted, no
threshold moved, no test skipped, no hook edited to make it finish. If a gate is
wrong, that is a finding — say so and fix the gate's *reasoning*, not its
severity. Same rule for ownership classes: never widen one to make a sync
simpler.

**Never bypass a hook.** `--no-verify` is a hard-rule violation, not a
convenience, and it applies to this pass too.

**No new dependencies.** `pyproject.toml`'s `dependencies` list is empty and
stays empty. Stdlib only, in the engine and in the runtime.

**Deterministic output.** Two syncs of the same input produce byte-identical
files. `tests/test_sync.py` asserts it; keep it true.

**Tests first-class.** New behaviour gets new tests. A template you add or remove
is reflected in `tests/test_sources.py`.

**Commits.** The generator is committed in small commits, one problem each, in the
style of the existing log: imperative subject, a body that says *why*, no tool
footers. **Never commit anything under `wp-content/`** — projects are staged,
reviewed and committed by the owner. At the end of a project's work run
`git add -A` in it so it is fully staged with nothing unstaged and nothing
untracked. `.cache/` and other ignored paths will not be added; that is correct.

**Language.** Everything written into the repository is US English. Chat replies
to the owner may follow the owner's language.

---

## 4. Your licence, and its limit

The owner has decided this pass may:

- **Repair plumbing** — a wrong path, a broken wiring, a command that does not
  dispatch, a template that renders something it should not. Fix it at the
  source, add or extend the test that would have caught it, `sync`, prove it.
- **Delete provably dead files** — a file nothing references, an empty stub that
  compiles to nothing, a commented-out block, a leftover of the removed
  toolchain. "Provably" means you ran something that shows nothing uses it, and
  you paste that output.
- **Stage every project** (`git add -A`) and **leave the staging for the owner**.
- **Commit the generator** in small commits.

It may **not**:

- add a gate, a lint rule, a skill or a source the checks do not require;
- change what a generated file *does* to make a check pass;
- touch `DESIGN.md` §4, §5, §6 or any frozen decision without writing the ADR
  first *(the freeze was lifted by ADR 0015 after this pass — see
  `docs/PLUMBING-TASKS.md`)*;
- delete or edit anything outside `/home/quentin/_DDEV/_harness`;
- touch a replica (see §8);
- bump a version, cut a release, or submit a Plugin Check report.

**If you meet a fork that is not settled here** — a file that may be deliberate, a
threshold, a decision that belongs to the site rather than the harness — ask once,
with options, and continue with something else while you wait.

---

## 5. The checks

Each id is a line in `docs/PLUMBING-TASKS.md`. Run it, paste the command and its
output, then mark it `PASS`, `FIXED`, `RECORDED` (it was true, it cannot be
re-checked from this tree, and you said so) or `QUESTION` (it belongs to the
owner).

### P — the generator's plumbing

- **P1** The generator's own suite passes.
  `python3 -m unittest discover -s tests -t .` → `OK (342 tests)` — the count may
  have moved; the *verdict* is what matters.
- **P2** Generated output matches its sources.
  `./bin/harness sync --check` → `in sync.`
- **P3** The fleet is what `rollout.toml` says.
  `python3 -m harness doctor --all` → `13 adopted, 0 deferred · rollout stage 5`,
  and every finding line is a replica.
- **P4** The declared sources are what the code declares.
  `python3 -c "from harness import sources; print(len(sources.SOURCES), len(sources.fleet_skills()))"`
  → `22 12`; `find sources -type f | wc -l` → `37`. Every declared template
  exists, renders for a plugin *and* a theme, and leaves no `{{` — the suite
  asserts it; confirm the cases are green rather than trusting the file.
- **P5** Determinism: `./bin/harness sync` twice, then `sync --check` → `in sync.`
  and `git status --porcelain` → empty.
- **P6** Every project's manifest lists exactly the destinations
  `sources.for_project()` produces — no stale entry, no missing one. Write the
  probe; it is ten lines and it is the check the register said was never
  implemented.
- **P7** No generated file contains a host-absolute path. Search every project's
  `bin/harness`, `.githooks/*`, `AGENTS.md`, `workflow.md`, `README.md`,
  `.config/*`, `composer.json`, `package.json` for `/home/` and `_DDEV`; expect
  **nothing outside a comment**. Exactly one such string exists today: a comment
  in the runtime that quotes the Playwright failure W5 was. Confirm it is still a
  comment, and confirm there is no second one.
- **P8** Stdlib only, and `dependencies` stays empty.
  `python3 -c "import tomllib;print(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies'])"`
  → `[]`, and no import in `harness/*.py` is outside the stdlib and the engine.
- **P9** The runtime's command table is complete: every command in its `usage`
  dispatches, every command that dispatches is documented, and every `cmd_*`
  called is defined. `tests/test_runtime.py` asserts all three.
- **P10** `rollout.toml` is **enforced**, not documented: `current` matches what
  `doctor` reports, and `--all` is the only bypass that exists.
- **P11** The generator's own `.githooks/` and its `.githooks/pre-commit`
  behaviour. See the known gaps in §7.
- **P12** The generator's tree is clean and its log is a sequence of small
  commits: `git status --porcelain` → empty; read the last twenty subjects and
  say whether each names one problem.

### Q — the site control plane (not a git repository)

- **Q1** `_harness/AGENTS.md` exists, its managed block matches
  `sources/site/blocks/AGENTS.site.md`, and its fleet table names all thirteen
  projects.
- **Q2** `.reasonix/skills/fleet/SKILL.md` and `.reasonix/skills/harness/SKILL.md`
  are the rendered copies of `sources/site/reasonix/{fleet,harness}/SKILL.md`,
  and the fleet table in them matches `rollout.toml`.
- **Q3** The site sync is idempotent: `./bin/harness sync --site-only` then
  `sync --check` → `in sync.`
- **Q4** The site is up: `ddev describe` reports the `web` service `OK`.
- **Q5** The site root is **not** a git repository, and this pass commits nothing
  under it.

### R — project plumbing, run in each of the thirteen

- **R1** `bash bin/harness doctor` resolves a backend, reports the tools, graft,
  the manifest and the hooks, and its only findings are advisories you already
  know (see §8).
- **R2** `bin/harness` and the three hooks are the rendered templates:
  `./bin/harness sync --check --project <slug>` shows no drift line for them.
- **R3** `.githooks/pre-commit`, `pre-push`, `pre-release` exist, are executable,
  and `core.hooksPath` is `.githooks`. All thirteen were wired at the last check;
  confirm rather than assume.
- **R4** `bash .githooks/pre-commit` exits **0**.
- **R5** `bash .githooks/pre-push` exits **0**. For a theme this is the full lint;
  for a plugin it is lint, the suite, `mutation` and `counterfactual`. See the
  note on the anti-tautology diff in §9 — run it, record how long it took and
  what it decided, and **do not edit the hook to make it finish**.
- **R6** The gates `docs/ETAT-DES-LIEUX.md` prints: `bash bin/harness lint`,
  `npm run lint`, `npm run lint:css`, `npm run build`, `bash bin/harness zip` —
  each exit 0.
- **R7** The kind contract holds. For a theme:
  ```
  for c in test integration suite coverage mutation counterfactual test:js e2e; do
    bash bin/harness "$c"; echo "$c -> $?"
  done
  ```
  → one sentence each, eight times, exit 0. For a plugin `bash bin/harness suite`
  answers `test` or `integration`, and that command runs the suite the project
  has.
- **R8** The test layer the project carries actually runs: `test` (PHPUnit),
  `integration` where a config and a `tests/Integration` exist, `test:js` where a
  `tests/js/` exists, `e2e` for `updatronix`.
- **R9** Every enqueue resolves. For each `wp_enqueue_style`, `wp_enqueue_script`
  and `add_editor_style`, the path is a file that exists on disk; and every file
  under `assets/build/` is either enqueued or a documented extra. An enqueue
  pointing at a file that is not there is the defect class `MANIFEST.md` §5
  catalogues.
- **R10** The bundle's version and dependencies come from the generated
  `index.asset.php`, not from a constant nobody maintains.
- **R11** `.config/phpcs.xml` and `.config/phpcs-project.xml` exist; the escape
  hatch holds only narrow, commented exceptions, one rule per reason.
- **R12** The merged scripts resolve: `composer run lint:php`, `npm run lint`,
  `npm run lint:css`, `npm run build`, and `npm run test:all` for the kind — a
  theme's names no test command.
- **R13** `.distignore` and `.gitignore` contain every line the template
  declares, and no line is **dead**: a leading slash compiles to a zip pattern
  that matches nothing, and a bare `build` swallows `assets/build/`. Both have
  shipped before.
- **R14** `bash bin/harness zip` builds, then **verifies what it built**: the
  archive holds no development path, and the verifier names the paths it checked.
  Unzip it and look.
- **R15** *(optional, network)* `bash bin/harness setup` does not fail on an
  already-provisioned project. Record what it did; do not chase a registry
  outage.

### S — cleaning

- **S1** No leftover of the pre-harness toolchain anywhere, in any project:
  `.config/esbuild*`, `.config/build.js`, `.config/i18n.js`, `.config/terminal.js`,
  `.config/zip.js`, `.config/local.js`, `.config/esbuild-watch.js`,
  `gulpfile.js`, `.config/php-cs-fixer.php`, `.config/eslint.js`,
  `.config/.eslintrc.js`, `.config/prettier.config.js`, `.config/stylelint*.js`,
  `.eslintrc*`, `.eslintignore`, `.config/local-wp-cli.sh`, `bin/setup-dev.sh`.
- **S2** No bespoke tool in any manifest: `friendsofphp/php-cs-fixer` in no
  `composer.json`; `esbuild`, `gulp`, `archiver`,
  `postcss-combine-media-query`, `postcss-merge-rules`,
  `postcss-sort-media-queries`, `css-declaration-sorter`, `sass`, `chokidar` in
  no `package.json` devDependencies.
- **S3** No `"type": "module"` in any `package.json`.
- **S4** A theme carries no test scaffold: no `tests/bootstrap.php`, no
  `.config/phpunit.integration.xml.dist`, no `bin/install-wp-tests.sh`, no
  `infection.json5` — in any of the ten themes. A plugin keeps all four where it
  has them.
- **S5** No empty source file under `assets/src/` or `inc/`: a zero-byte SCSS
  partial or PHP file is a stub that ships nothing.
- **S6** No commented-out code block. A `// wp_dequeue_style(...)` run, a
  `// return sprintf(...)`, a `/* ... */` around a function: all gone or all
  explained.
- **S7** Nothing ships that nothing references — with one exception the owner
  named: `peashup-theme/generatepress-settings-all-2025-06-12.json`,
  `holdmywp-theme/screenshot-min.png`,
  `tdf-theme/generatepress-settings-all-2025-11-26.json` stay in their
  repositories and out of every archive. Anything *else* unreferenced is a
  finding.
- **S8** No stale lock: no `composer.lock` older than its `composer.json`, no
  `package-lock.json` older than its `package.json` while the manifest is settled.
- **S9** No test cache is tracked: `.phpunit.result.cache` (and
  `.config/.phpunit.result.cache`) is untracked and ignored.
- **S10** No duplicate line in a `.gitignore` or `.distignore`. One of these files
  was 400 lines long with repeats in it.
- **S11** Playwright's artefacts are untracked and ignored: `test-results/`,
  `artifacts/`, and no staged `.last-run.json`.
- **S12** No `*.zip` is staged or committed in any project.
- **S13** The four bespoke PostCSS plugins are gone (media-query combining, rule
  merging, media-query sorting, declaration sorting) and the migration notes say
  so out loud, as `MANIFEST.md` §4 requires.
- **S14** `assets/build/` is committed (it ships) and byte-identical to a fresh
  build — rebuild and diff.

### T — cross-project consistency

- **T1** The fleet skills: ten of the twelve are byte-identical across all
  thirteen projects; `architect` and `release` render per project. Record the
  fingerprint count per skill.
- **T2** The merge scripts differ between kinds in the test keys and nothing else.
- **T3** The blocks render: each project's `AGENTS.md`, `workflow.md` and
  `README.md` carry the kind's test and gate prose, and no `{{` survives.
- **T4** Each project has the twelve skills under `.agents/skills/`, and
  `.reasonix/skills/` mirrors them.
- **T5** A sync never reverts a hand edit outside the managed markers.
- **T6** The thirteen `bin/harness` files are identical after rendering, apart
  from the per-project facts at the top.

### U — the documents

- **U1** Every command in `docs/ETAT-DES-LIEUX.md` §16 runs green on the tree as
  it stands.
- **U2** Every figure in that document is what its own command prints. Re-run
  them; the numbers move as the tree moves, and a document that carries its
  commands is only as good as its last run.
- **U3** The document is US English.
- **U4** `docs/MANIFEST.md` §2's sources table lists exactly what
  `sources.SOURCES` declares — class, destination, scope — and its "what a theme
  does not receive" section is true.
- **U5** `DESIGN.md` §4–§6 and `docs/TOOLCHAIN.md` agree with the hooks, the
  merges and the real `HARNESS_DEV_REQUIREMENTS` / `HARNESS_NPM_REQUIREMENTS`.
- **U6** The generator's `AGENTS.md` counts and lists match reality.
- **U7** Each ADR's decision matches the code: 0008 is `wp dist-archive`, 0009 is
  the split, 0002's rollout is enforced.
- **U8** Where a **frozen** section contradicts the code, that is a finding, and
  the fix is the code or a new ADR — never a silent edit of `DESIGN.md`.

### V — git hygiene

- **V1** The generator's tree is clean; its new commits are small and each says
  one problem.
- **V2** Each of the thirteen projects is fully staged: nothing unstaged, nothing
  untracked (`git status --porcelain` shows only `A`/`M`/`D`/`R` entries).
- **V3** Nothing under `wp-content/` was committed by this pass.
- **V4** No hook was bypassed with `--no-verify`.

---

## 6. Method

1. Run the check. Paste the command and its output into
   `docs/PLUMBING-TASKS.md`.
2. If it passes, mark `PASS`.
3. If it fails, decide **which side is wrong** — the code or the claim — and say
   so in the line. Repair the wrong side at its source.
4. After **any** repair: re-run **P1**, **P2** and **P3**. A repair that breaks
   determinism or the fleet check is worse than the defect.
5. At the end: the closing run in §10, then a report to the owner naming each
   check, its verdict, and the command that proves it.

The register is a map, not a substitute for the command. **A green cell in a
table is not a passing command** — this fleet has already shipped eight green
columns on a tree where two of the document's own commands exited 1.

---

## 7. Two gaps already known — calibration, not the answer key

Both were verified on the tree this document was written against. They are here
to show the *class*: a document describing something the code does not have.

**G1 — `harness docs find` does not exist.** `DESIGN.md` §8 says "Access is by
lookup, never by load: `harness docs find "<query>"` returns ranked excerpts with
line references", and `mirrors/` holds only a README that calls the interface
"Planned".

> **Closed since this control was written.** `harness docs find` was built:
> `python3 -m harness docs find x` now returns ranked hits from `mirrors/`. The
> paragraph below is how it stood then, and is left as the record.

```bash
cd /home/quentin/_DDEV/_harness/harness
python3 -m harness docs find x     # error: invalid choice: 'docs'
ls mirrors/                        # README.md only
```

Decide which side is wrong. `DESIGN.md` §8 is frozen, so *editing it is not the
fix*: either the mechanism is built, or the gap is recorded as one the owner has
not asked to close. Do not invent the feature on the strength of a sentence.

**G2 — the generator has one hook and generates three.** `DESIGN.md` §9 says the
generator gets "`.githooks/` identical in shape to the ones it generates", and it
has `pre-commit` only.

```bash
ls .githooks/                      # pre-commit
bash .githooks/pre-commit          # suite + sync --check, exit 0
```

Adding a `pre-push` to the generator is a change to *its own* gate set, not a
repair of plumbing. Either find the sentence that licenses it and act, or record
it as a decision for the owner. Do not add a gate because a sentence could be
read as asking for one.

---

## 8. Decisions the owner has already taken — do not re-litigate

1. **The replicas are never deleted.** `doctor` reports nine replications of
   **eight** repositories in other sites on this machine (`anrh-theme` twice).
   They are outside the workspace and they are the owner's.
2. **`bin/check-coverage.sh` is documented, not deleted.** It is present in
   `updatronix` and `updatronix-pro` and referenced by nothing the generator
   describes. It is the project's own file.
3. **The stray files stay in their repositories** and out of every release
   archive (see S7).
4. **The advisories are reported, not fixed.** `npm audit` flags `fast-uri` in
   `updatronix`, `updatronix-pro` and `zenpress`, and `js-yaml` in
   `holdmywp-theme`; `composer audit` flags two CVEs on Composer itself in
   `basecoat` and `basecoat-gp`. A dependency bump is the owner's decision.
5. **Out of scope, and named so they are not mistaken for gaps:** the
   `inspect.py` docblock-versus-code check, Rector, activating `import/named`, and
   a JS docblock pass. The owner has deferred all four.
6. **Plugins and themes do not share a test layer** (ADR 0009). A theme's test
   commands print one sentence and exit 0 by design. That is not a broken gate.

---

## 9. Traps, collected

- **Host path, container command.** `_ddev_exec` sets the working directory to
  `/var/www/html/<rel>`. Anything passed to `run` / `run_sh` must be valid there.
  Grep before you trust the rest.
- **The archive verifier is a hardcoded list.** Anything not on it ships
  silently. It has been wrong once, and it now names the paths it checked — read
  that output rather than its exit status alone.
- **`lines` is append-only.** The generator appends to `.distignore` and
  `.gitignore` and never rewrites them. Deleting a line from a project's file is
  a hand edit and needs a reason.
- **The anti-tautology pair is diff-based.** `mutation` and `counterfactual` ask
  about the lines in the diff against `origin/HEAD`. On a tree where the whole
  migration is staged and nothing is committed, that diff is enormous: expect a
  long run, or a decision that the base is meaningless here. `HARNESS_MUTATION_BASE`
  is the documented lever; editing the hook is not.
- **`.cache/` is gitignored everywhere.** Use it for probes; clean up after.
- **`canonical` is `.agents/skills/`, `mirror` is `.reasonix/skills/`.** Edit the
  canonical copy, then sync.
- **The generator is at `~/_DDEV/_harness/harness`; the *skills* at
  `~/_DDEV/_harness/.reasonix/skills/`.** Two different `.reasonix` directories in
  one workspace; check which one you are reading.
- **Numbers move as you work.** Restate them from the tree as it then is, never
  copied forward.

---

## 10. The closing run

```bash
cd /home/quentin/_DDEV/_harness/harness
python3 -m unittest discover -s tests -t .        # OK
./bin/harness sync --check                        # in sync.
python3 -m harness doctor --all | head -3         # 13 adopted, 0 deferred, replicas only

cd /home/quentin/_DDEV/_harness
for p in plugins/updatronix plugins/updatronix-pro plugins/zenpress \
         themes/basecoat themes/basecoat-gp themes/holdmywp-theme \
         themes/peashup-theme themes/anrh-theme themes/atelierdudome-theme \
         themes/holidayinarles-theme themes/le-bal-des-temps-daeli-theme \
         themes/tdf-theme themes/trolinenn-theme; do
  ( cd "wp-content/$p" || exit
    ok=1
    bash bin/harness lint >/dev/null 2>&1 || ok=0
    npm run lint          >/dev/null 2>&1 || ok=0
    npm run lint:css      >/dev/null 2>&1 || ok=0
    npm run build         >/dev/null 2>&1 || ok=0
    bash bin/harness zip  >/dev/null 2>&1 || ok=0
    bash .githooks/pre-commit >/dev/null 2>&1 || ok=0
    [ $ok -eq 1 ] && echo "$p ok" || echo "$p FAIL" )
done

for p in wp-content/plugins/* wp-content/themes/*; do
  [ -d "$p/.git" ] || continue
  printf '%s: staged=%s untracked=%s\n' "$p" \
    "$(git -C "$p" status --porcelain | wc -l)" \
    "$(git -C "$p" status --porcelain | grep -c '^??')"
done
```

---

## 11. Definition of done

1. `docs/PLUMBING-TASKS.md` exists, and **every check id has a line with its
   command and its output** — `PASS`, `FIXED`, `RECORDED` or `QUESTION`.
2. `python3 -m unittest discover -s tests -t .` passes.
3. `./bin/harness sync --check` → `in sync.`
4. `python3 -m harness doctor --all` → 13 adopted, 0 deferred, and nothing but
   the replicas.
5. All thirteen projects pass `bin/harness lint`, `npm run lint`,
   `npm run lint:css`, `npm run build`, `bin/harness zip` and
   `bash .githooks/pre-commit`; and `pre-push` per R5, with its outcome recorded.
6. Every repair is at its source (a template or the engine), carries a test, and
   has been synced and proven.
7. Every deletion says what proved the file dead.
8. The generator's tree is clean, its new commits are small, and **nothing under
   `wp-content/` is committed** — all thirteen projects fully staged instead.
9. Every figure quoted anywhere in the repository is one a command produced, or
   is marked as recorded.
10. A report to the owner: each check, its verdict, and the command that proves
    it.
