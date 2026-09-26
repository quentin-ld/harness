# Work order — fix every finding, split the harness by kind, migrate stage 5

Paste this whole file into a fresh agent session. It is the work order. The
task list it refers to is `harness/docs/ETAT-DES-LIEUX-FINDINGS.md`.

---

## The job

Make every claim in `harness/docs/ETAT-DES-LIEUX.md` true — by fixing the code
where the code is wrong and the document where the document is wrong — then
split the harness so a plugin and a theme no longer get the same test layer,
then migrate the six deferred themes so that split holds for all thirteen
projects.

One finding at a time, each one verified by a command before the next one
starts. Nothing else. You are not improving the harness; you are making it, and
the document that describes it, match reality for the first time.

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` is a WordPress install under DDEV
  and is **not** a git repository. It is reachable at `https://harness.ddev.site`.
- **The generator** `harness/` is a git repository (`main`). It owns `sources/`
  (every template), `harness/*.py` (the engine), `tests/` (319 unittest cases),
  `docs/`, `rollout.toml`. It is a *sibling* of `wp-content/`, never below it.
- **13 project repositories** live under `wp-content/`: 3 plugins and 10 themes.
  Seven are adopted (rollout stage 4). Six themes are deferred (stage 5).
- The host has **no PHP, no Node, no npm, no `wp`**. Never call them directly.
  Reach them through DDEV, and inside a project always through its own runtime:
  `bash bin/harness <command>` — that is the contract, and it is the same
  2307-line bash file in every migrated project.
- Two playbooks govern this work and are already loaded at the workspace root:
  `.reasonix/skills/harness/SKILL.md` (changing the generator) and
  `.reasonix/skills/fleet/SKILL.md` (working across projects). Follow them.

## Read before your first edit, in this order

1. `harness/AGENTS.md` — the generator's own rules and workflow.
2. `harness/DESIGN.md` — the frozen contract (sections 0–10).
3. `harness/docs/ETAT-DES-LIEUX-FINDINGS.md` — **the task list.** 35 verified
   findings, each with the command that falsifies it and its acceptance
   criterion.
4. `harness/docs/MANIFEST.md` — how a project is migrated, and the defects the
   four previous migrations found. Sections 3, 4 and 5 are your stage-5
   checklist.
5. `harness/docs/TOOLCHAIN.md`, `REQUIREMENTS.md`, `GAP-ANALYSIS.md`,
   `QUESTIONS.md`.
6. `harness/docs/adr/0001`–`0007` — the house format for a decision, and the
   decisions you are about to extend or supersede.
7. `harness/docs/theme-pilot-stage-4.md`, `zenpress-stage-3-assessment.md`,
   `mutation-baseline-updatronix-security.md`, `unit-suite-speed-updatronix-pro.md`,
   `integration-first-run-updatronix.md` — the measurements behind the numbers
   you will be re-stating.
8. `harness/docs/ETAT-DES-LIEUX.md` — the document you will finish by
   correcting.
9. The code: `harness/*.py`, `sources/**`, `tests/**`.

## The contract you are working under

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. The manifest at
`<project>/.harness/manifest.json` says what is generated. Project-owned files
(SCSS, theme PHP, the project's own `package.json` keys) are edited in the
project — that is not a violation.

**One finding at a time.** Keep a task file at `harness/docs/FIX-TASKS.md` with
one checkbox line per finding (W1–W19, M1–M7, O1–O5, U1–U4) plus one line per
policy/phase item below. Before you tick a line, paste the command you ran and
its actual output into the task file: the failure first, the pass after. A line
without evidence is not done.

**Re-run the falsifiers.** The register is a map, not a substitute for the
command. Where a finding no longer reproduces, record that and move on — do not
invent a fix for something that is not broken.

**Never lower a gate to make something green.** No `--max-warnings` relaxed, no
check deleted, no threshold moved, no test skipped. If a gate is wrong, that is
a finding — say so and fix the gate's reasoning, not its severity. Same rule for
ownership classes: never widen one to make a sync simpler.

**No new dependencies.** `pyproject.toml`'s `dependencies` list is empty and
stays empty. Stdlib only, in the engine and in the runtime.

**Deterministic output.** Two syncs of the same input produce byte-identical
files. `tests/test_sync.py` asserts it; keep it true.

**Tests first-class.** New behaviour gets new tests. Every template you add or
remove is reflected in `tests/test_sources.py`, which asserts that each declared
template exists, renders for a plugin and for a theme, and leaves no `{{` behind.

**Commits.** The generator is committed in small commits, one finding or one
policy step each, in the style of the existing log: imperative subject, a body
that says *why*, no tool footers. **Never commit anything under `wp-content/`** —
projects are staged, reviewed and committed by the owner. At the end of a
project's work run `git add -A` in it so it is fully staged with nothing
unstaged and nothing untracked, exactly as the document describes the fleet
today. (`.cache/` and other ignored paths will not be added; that is correct.)

**Language.** Everything written into the repository is US English —
`AGENTS.md` says so and the document under repair currently breaks that rule.
Chat replies to the owner may follow the owner's language.

**Ask, do not guess.** The register marks what the owner already decided. If you
meet a fork that is not in it — a file that may be deliberate, a threshold, a
decision that belongs to the site rather than to the harness — ask once, with
options, and continue with something else while you wait.

---

## Policy 1 you are implementing — a plugin and a theme are not the same harness

The owner's decision, verbatim: a plugin gets the full harness — lint,
specialised agents, contextual tests. A theme gets everything too, **except the
contextual tests**: no generated test scaffolds, no anti-tautology gates, no E2E
or JS suites.

### What a plugin keeps (unchanged)

WPCS + PHPStan (level 8 floor) + ESLint + Stylelint + the build; the twelve fleet
skills; `bin/install-wp-tests.sh`; `infection.json5`; the integration suite, the
E2E suite, the JS unit suite; `mutation` and `counterfactual` in `pre-push`.

The three plugins' `tests/bootstrap.php` are **hand-written project files** — the
generator never wrote them and must not start. Only the *theme* scaffold is
retired.

### What a theme loses

- `tests/bootstrap.php` and `.config/phpunit.integration.xml.dist` — stop
  generating them (they are theme-scoped sources today).
- `tests/js/` and `tests/e2e/` — never scaffolded, never required.
- `mutation` and `counterfactual` in `pre-push`.
- The WordPress test stack in `setup`, and therefore `bin/install-wp-tests.sh`.
- `infection.json5` — it is conditioned on a PHPUnit directory, and a theme will
  no longer have one. Verify that, do not assume it.
- The `test:js` / `test:e2e` / test halves of `test:all` in the generated
  `package.json` and `composer.json` scripts: no generated script in a theme may
  fail for the sole reason that there is no test layer.

### What a theme keeps

The runtime, the three git hooks (kind-aware), the twelve skills, `AGENTS.md`,
`workflow.md`, `README.md`, the merges, `.distignore`, `.gitignore`,
`.config/phpcs.xml`, `.config/phpcs-project.xml`, both `bin/check-*.php` scripts,
the site control plane, and every lint gate.

### Touchpoints you will need

- `harness/sources.py` — delete the two theme scaffolds; scope
  `install-wp-tests.sh` to plugins; make the `infection.json5` condition
  kind-aware.
- `harness/project.py` — the facts and detectors the templates branch on. The
  comments in `sources.py` currently argue the *opposite* decision ("Themes only,
  and deliberately"): they are contract text and must be rewritten, not left
  contradicting the code.
- `sources/common/runtime/bin__harness` — one guard used by `test`,
  `integration`, `suite`, `coverage`, `mutation`, `counterfactual`, `test:js`,
  `e2e` and by `setup`'s test-stack step, so that exactly one place in the
  runtime says "a theme carries no test layer" and returns success. `doctor`
  must stop reporting a missing suite as a finding for a theme.
- `sources/common/hooks/pre-commit|pre-push|pre-release` — kind-aware steps.
- `sources/common/merge/*.json` — the generated scripts.
- `sources/common/blocks/AGENTS.harness.md`, `workflow.harness.md` — the gate and
  test prose.
- `tests/` — the split, asserted both ways.
- `DESIGN.md` §4 (the gate table), §5 (anti-tautology), §6 (the toolchain) are
  **frozen**: changing them requires a new ADR, written *first*.

## Policy 2 — the document becomes English and true

`docs/ETAT-DES-LIEUX.md` is converted to US English in the same pass, and every
claim in it becomes verifiable. The rule for the rewrite: **every factual claim
must be produced by a command you ran in this session, and the command belongs
in the document next to the claim.** Where you could not run it, the document
says so instead of asserting.

## ADRs you must write (house format: Status, Supersedes, Relates to, Context,
Decision, Consequences, Proof, Rejected alternatives)

- **0008** — packaging is `wp dist-archive`, and ADR 0004's "generate
  `.config/zip.js`" decision is superseded. The work was done in the previous
  session without an ADR; this closes the record (finding M2).
- **0009** — a plugin carries a test layer and a theme does not. It must state
  the reversal explicitly: the theme test scaffolds were added deliberately in
  stage 4 for a stated reason, and stage 4's reasoning is in `sources.py` and
  `MANIFEST.md` — say why it no longer holds.

---

## Order of work

### Phase 0 — baseline (no edits)

Read the list above. Run `python3 -m unittest discover -s tests -t .`,
`./bin/harness sync --check`, `python3 -m harness doctor`, and
`bash .githooks/pre-commit` in updatronix. Write `docs/FIX-TASKS.md` from the
register. Record the baseline numbers you will have to beat.

### Phase 1 — the seven adopted projects are green (W2, W3, W4, W5, W19, M7)

1. W4 and W5 first: they are the same defect in two places — a host-absolute
   path handed to a command that runs in the container — and they are what makes
   `§16` of the document fail. Fix the runtime, add a test, re-sync, prove both
   commands run.
2. W2, W3: two project-level errors. Fix them in the projects, stage them.
3. W19, M7: the archive leaks. Add the entries to
   `sources/common/lines/distignore.txt` **and** to `_ARCHIVE_NEVER_AT_ROOT` /
   `_ARCHIVE_NEVER_ANYWHERE` (a verifier that only knows a hardcoded list is how
   this shipped), untrack `test-results/.last-run.json` in updatronix, and make
   a fresh archive prove it is gone.
4. Re-run every command the document's verification section prints. All of them
   must pass before Phase 2 — stage 4 is supposed to be green, and two of its
   columns are not.

**Acceptance:** the seven pass `bin/harness lint`, `npm run lint`,
`npm run lint:css`, `bin/harness test:js` (9 and 10), `bin/harness e2e` (2/2),
`bin/harness zip` (verified, no stray artefact), `bash .githooks/pre-commit`;
`doctor` reports nothing but the three replicas.

### Phase 2 — the split (Policy 1)

Write ADR 0009 first, then change the generator, in this order: sources → facts
→ runtime guard → hooks → merges → blocks → tests → docs. Then update the
documents the split invalidates: `MANIFEST.md` (the sources table, the migration
steps, what a theme no longer receives), `DESIGN.md` §4–§6 via the ADR,
`TOOLCHAIN.md`, `REQUIREMENTS.md`, `GAP-ANALYSIS.md`, and the generator's
`AGENTS.md` (finding M4: it says "87 tests" and lists four ownership classes).

**Acceptance:** `sync --check` in sync for the seven; a theme's `bin/harness
test`, `mutation`, `counterfactual`, `test:js` and `e2e` each print one sentence
and exit 0; the two scaffolds are gone from all ten themes; the twelve skills,
the lint gates and the build are untouched in every project; the unittest suite
passes with new cases covering both kinds.

### Phase 3 — stage 5, the six deferred themes

Raise `rollout.toml`'s `current` to 5 **only after** Phase 1's acceptance is met —
the rollout is enforced, not documented, and `--all` skips the guard the design
put there. Then migrate, one project at a time, in this order:
`atelierdudome-theme`, `trolinenn-theme` (gulp), then `anrh-theme`,
`holidayinarles-theme`, `le-bal-des-temps-daeli-theme`, `tdf-theme` (esbuild +
PHP-CS-Fixer + private ESLint/Prettier/Stylelint).

Per project: `MANIFEST.md` §3 in order, with §4's removal list and §5's defect
table as the checklist — text domain of the parent, `@package`, a numeric
`"version"`, `"type": "module"`, an entry point for a file that never existed, a
`<directory>` pointing nowhere, a stale `composer.lock`, a `composer.json` named
after another project, an unignored `.phpunit.result.cache`, duplicate
`.gitignore` lines. PHPStan to level 8. `local-wp-cli.sh` → the runtime. The four
bespoke PostCSS plugins have no equivalent: drop them and say so, out loud, as
`MANIFEST.md` §4 requires. No test layer, per Policy 1.

**Acceptance, per theme:** `sync --check` in sync; `doctor --all` clean for it;
`npm run lint`, `npm run lint:css` and `bin/harness lint` exit 0; `npm run build`
succeeds; `bin/harness zip` verified; nothing under `wp-content/` committed.

### Phase 4 — the document

Rewrite `docs/ETAT-DES-LIEUX.md`: English, every claim run, every command at the
claim. Specifically — §2 and §6's counts (W7, W17), §3 (`DESIGN.md`'s real path,
eleven sections, four decisions with ADRs — W6), §4 (seven classes in the code
against five in the frozen section, and say so), §5 (W16, W4, W5), §7 (W18), §8
(O2, O5, plus the new kind-aware gates), §11 (W15), §13's twenty-two items
(W9–W14, O1, O4, U1–U4), §14's table regenerated from runs, §15 corrected and
re-counted (W1, W8, revised item 8/9/10), §16 verified as written, §12's commit
count restated **at the new revision**, and the document's own header line
updated. Cite the five stage notes (M3). Mention the replicas (M1),
`bin/check-coverage.sh` (M5), the 153 MB archive (M6), and the stray-file policy
(M7). Add the plugin/theme split, with both ADR numbers.

**Acceptance:** the document is English; no claim in it is asserted without
either the command that produced it or an explicit "not re-measured"; every
command in its verification section runs green on the tree as it stands.

### Phase 5 — close

Full suite, `sync --check`, `doctor --all`, `git status` in all thirteen
projects, and one final pass over `docs/FIX-TASKS.md` with every line ticked and
every line carrying evidence. Report, in the task file and to the owner: each
finding, its verdict now, and the command that proves it.

---

## Definition of done

1. `python3 -m unittest discover -s tests -t .` passes, with new cases covering
   the split and the two repaired commands.
2. `./bin/harness sync --check` → `in sync`.
3. `python3 -m harness doctor --all` → nothing but the three replicas.
4. The seven adopted projects: every command in the document's verification
   section exit 0, including `test:js` (9, 10), `e2e` (2/2) and a verified,
   clean archive.
5. The six migrated themes: the same, minus the test layer, and with their
   bespoke toolchain gone.
6. Every finding is fixed or re-marked with the reason. No silent drops.
7. ADRs 0008 and 0009 exist, and `DESIGN.md`, `MANIFEST.md`, `TOOLCHAIN.md`,
   `REQUIREMENTS.md` and the generator's `AGENTS.md` no longer contradict them.
8. `docs/ETAT-DES-LIEUX.md` is English, true, and its own commands prove it.
9. Nothing under `wp-content/` is committed; every project is fully staged.
10. The generator's log is a sequence of small commits, one problem each.

## Out of scope — do not build these

Section 15's deferred mechanisms: the `inspect.py` docblock-vs-code check,
Rector (AR8), activating `import/named`. Any new gate, new lint rule, new skill
or new source that the findings do not require. Version bumps, releases,
`Plugin Check` submissions. Deleting the three replicas or anything outside
`/home/quentin/_DDEV/_harness`. Rewriting the existing git history of the
generator or of any project.

## Traps, collected

- **Host path, container command.** `_ddev_exec` sets the working directory to
  `/var/www/html/<rel>`. Anything passed to `run` / `run_sh` must be valid
  there. This is W4 and W5; grep for the pattern before you trust the rest.
- **The archive verifier is a hardcoded list.** Anything not on it ships
  silently. W19 is that, one list over from where the document says it was
  fixed.
- **`lines` is append-only.** You add entries to
  `sources/common/lines/distignore.txt`; the generator never rewrites a
  project's file. Deleting a line from a project's `.distignore` is a hand edit
  and needs a reason.
- **`.cache/` is gitignored everywhere.** Use it for probes; clean up after.
- **`canonical` is `.agents/skills/`, `mirror` is `.reasonix/skills/`.** Edit
  the canonical copy, then sync.
- **The document's numbers move as you work.** Its commit counts and its tables
  are restated at the end, from the tree as it then is — never copied forward.
- **A green cell in a table is not a passing command.** The document you are
  repairing reported eight green columns on the same tree where two of its own
  commands exit 1. Verify by running the command, never by reading a table —
  including the tables you will write in Phase 4.
