# Work order — a full plumbing and cleaning control of the harness and all thirteen projects

Paste this file into a fresh agent session. It is the job. The playbook it
enforces is `harness/docs/PLUMBING-CONTROL.md` — **read it before your first
command** — and the register you will produce is
`harness/docs/PLUMBING-TASKS.md`.

---

## The job

Re-run every claim this fleet makes about itself, repair the plumbing you can
prove is broken, delete the files you can prove are dead, and leave a register
where **every check carries the command that produced its verdict**. You are not
adding anything; you are finding out whether what is already there is still
sound, and cleaning what is not.

One check at a time. Nothing else.

---

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` — WordPress, DDEV,
  `https://harness.ddev.site`, **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`. It owns `sources/`, `harness/*.py`, `tests/` (342 cases), `docs/`,
  `rollout.toml`. It is a *sibling* of `wp-content/`, never below it.
- **Thirteen projects** under `wp-content/`: `updatronix`, `updatronix-pro`,
  `zenpress` (plugins); `anrh-theme`, `atelierdudome-theme`, `basecoat`,
  `basecoat-gp`, `holdmywp-theme`, `holidayinarles-theme`,
  `le-bal-des-temps-daeli-theme`, `peashup-theme`, `tdf-theme`,
  `trolinenn-theme` (themes). All at rollout stage 5.
- The host has **no PHP, no Node, no npm, no `wp`**. Never call them directly.
  Reach them through DDEV, and inside a project always through its own runtime:
  `bash bin/harness <command>`.
- The two playbooks are at `/home/quentin/_DDEV/_harness/.reasonix/skills/`:
  `harness/SKILL.md` (changing the generator) and `fleet/SKILL.md` (working across
  projects). Note the path: that is the *workspace* `.reasonix`, not the one
  inside the generator.

---

## Read before your first command, in this order

1. `harness/docs/PLUMBING-CONTROL.md` — **the work order.** Every check, its id,
   and the command that settles it.
2. `harness/AGENTS.md` — the generator's own rules and workflow.
3. `harness/DESIGN.md` — the frozen contract, sections 0–10. Frozen means a new
   ADR, never an edit in place.
4. `harness/docs/MANIFEST.md` — how a project is migrated, and section 5: the
   defects a green gate misses.
5. `harness/docs/ETAT-DES-LIEUX.md` — the fleet's own claim of health. Section 16
   is the verification section you re-run.
6. `harness/docs/FIX-TASKS.md` — the previous pass, with its evidence.
7. `harness/docs/TOOLCHAIN.md`, `REQUIREMENTS.md`, `GAP-ANALYSIS.md`.
8. The code: `harness/*.py`, `sources/**`, `tests/**`.

---

## The contract

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. Project-owned files are edited in the
project — that is not a violation.

**Evidence or it is not done.** One line per check id in
`docs/PLUMBING-TASKS.md`, with the command and its actual output pasted in.

**Re-run the falsifier before you act.** The playbook names two gaps it already
knows about, as calibration. Everything else is a question, not a finding.

**Never lower a gate.** No `--max-warnings` relaxed, no check deleted, no
threshold moved, no test skipped, no hook edited so that it finishes. If a gate is
wrong, fix the gate's *reasoning*, not its severity.

**Never bypass a hook.** `--no-verify` is a hard-rule violation, for this pass too.

**No new dependencies.** `pyproject.toml`'s `dependencies` stays empty. Stdlib
only.

**Deterministic output.** Two syncs of the same input are byte-identical.

**Tests first-class.** New behaviour gets new tests; a template you add or remove
is reflected in `tests/test_sources.py`.

**Commits.** The generator is committed in small commits, one problem each,
imperative subject, a body that says *why*, no tool footers. **Never commit
anything under `wp-content/`** — the owner reviews and commits those. At the end
of each project run `git add -A` so it is fully staged, nothing unstaged, nothing
untracked. `.cache/` and other ignored paths will not be added; that is correct.

**Language.** Everything written into the repository is US English.

---

## Your licence — the owner has decided

**You may repair, and you may delete what you prove is dead:**

- **Repair plumbing** — a wrong path, broken wiring, a command that does not
  dispatch, a template that renders what it should not. Fix it at its source, add
  the test that would have caught it, `sync`, prove it.
- **Delete provably dead files** — a file nothing references, an empty stub that
  compiles to nothing, commented-out code, a leftover of the removed toolchain.
  "Provably" means you ran something that shows nothing uses it, and you paste
  that output into the register.
- **Stage every project** and leave the staging for the owner.
- **Commit the generator** in small commits.

**You may not:**

- add a gate, a lint rule, a skill or a source the checks do not require;
- change what a generated file *does* just to make a check pass;
- touch a frozen decision (`DESIGN.md` §4, §5, §6 and everything else the file
  freezes) without writing the ADR first;
- delete or edit anything outside `/home/quentin/_DDEV/_harness`;
- touch a replica — nine replications of eight repositories live in other sites
  on this machine, and they are the owner's;
- bump a version, cut a release, or run a Plugin Check submission.

**If you meet a fork the playbook does not settle** — a file that may be
deliberate, a threshold, a decision that belongs to the site rather than the
harness — **ask once, with options**, and continue with something else while you
wait.

---

## Depth and scope — the owner has decided

- **Depth:** the gates `docs/ETAT-DES-LIEUX.md` prints **plus `pre-push` end to
  end in every project**, because the hooks are the plumbing. Read the note on the
  anti-tautology diff in the playbook's §9 before you run it: `mutation` and
  `counterfactual` ask about the diff against `origin/HEAD`, and on a fully staged
  tree that diff is the whole migration.
- **Scope:** the generator, the site control plane, all thirteen projects, **and
  the claims in `docs/ETAT-DES-LIEUX.md`** — that document is currently the
  fleet's own statement of health, so it is re-verified, not trusted.

---

## Order of work

**Phase 0 — baseline (no edits).** Read the list above. Run P1, P2, P3 and write
`docs/PLUMBING-TASKS.md` from the playbook's check list — every id, one line,
empty until it has evidence. Record the baseline numbers you will have to beat.

**Phase 1 — the generator's plumbing (P1–P12).** The engine first: if the
generator is wrong, every project is wrong in the same way and you will chase it
thirteen times. P6 (manifest ↔ sources) and P7 (no host path in generated output)
are the two the previous pass flagged as never implemented — write the probes.

**Phase 2 — the site control plane (Q1–Q5).** The workspace root: its `AGENTS.md`,
its two skills, and that its sync is idempotent. It is not a git repository.

**Phase 3 — project plumbing (R1–R15), one project at a time.** Three plugins
first, then the ten themes, in the order `python3 -m harness doctor --all` prints.
Per project: R1–R15 with the commands the playbook gives, then `git add -A`. A
theme's R7 is the kind contract — eight commands, one sentence each, exit 0 — and
that is by design (ADR 0009), not a broken gate.

**Phase 4 — cleaning (S1–S14).** Toolchain leftovers, dead files, dead ignore
lines, stale locks, test caches, artefacts, zips, the four PostCSS plugins. Each
deletion says what proved it dead.

**Phase 5 — cross-project consistency (T1–T6).** The skills, the merge variants,
the blocks, the runtime. This is the phase that catches a project that drifted
from the fleet while every one of its own gates was green.

**Phase 6 — the documents (U1–U8).** Re-run `docs/ETAT-DES-LIEUX.md`'s own
commands, then its counts; then `MANIFEST.md` §2 against `sources.SOURCES`;
`DESIGN.md` §4–§6 and `TOOLCHAIN.md` against the hooks and the toolchain; the
generator's `AGENTS.md`; each ADR against the code. **A frozen section that
contradicts the code is a finding, and the fix is the code or a new ADR — never a
silent edit of `DESIGN.md`.**

**Phase 7 — git hygiene and close (V1–V4, then §10 of the playbook).** Then the
report.

---

## Acceptance

1. `docs/PLUMBING-TASKS.md` exists and **every check id carries its command and
   its output**, marked `PASS`, `FIXED`, `RECORDED` or `QUESTION`.
2. `python3 -m unittest discover -s tests -t .` passes.
3. `./bin/harness sync --check` → `in sync.`
4. `python3 -m harness doctor --all` → 13 adopted, 0 deferred, nothing but the
   replicas.
5. All thirteen projects pass `bash bin/harness lint`, `npm run lint`,
   `npm run lint:css`, `npm run build`, `bash bin/harness zip` and
   `bash .githooks/pre-commit`; and `pre-push`, with its outcome recorded.
6. Every repair is at its source, carries a test, and has been synced and proven.
7. Every deletion says what proved the file dead.
8. The generator's tree is clean, its new commits are small, and **nothing under
   `wp-content/` is committed** — all thirteen projects fully staged instead.
9. Every number you quote is one a command produced, or is marked as recorded.
10. A report to the owner: each check, its verdict, and the command that proves
    it.

---

## Out of scope — do not build these

- New gates, new lint rules, new skills, new sources.
- The four mechanisms the owner has deferred: the `inspect.py`
  docblock-versus-code check, Rector, activating `import/named`, and a JS
  docblock pass.
- Dependency bumps for the advisories (`fast-uri` ×3 projects, `js-yaml` ×1, two
  Composer CVEs ×2 projects). Report them; the owner decides.
- Deleting `bin/check-coverage.sh`, the three stray files, or any replica.
- Version bumps, releases, Plugin Check submissions.
- Rewriting the git history of the generator or of any project.

---

## Traps, collected

- **Host path, container command.** `_ddev_exec` sets the working directory to
  `/var/www/html/<rel>`. Anything handed to `run` / `run_sh` must be valid there.
  This shipped twice.
- **The archive verifier is a hardcoded list.** Read the paths it *names*, not
  just its exit status.
- **`lines` is append-only.** Removing a line from a project's `.distignore` is a
  hand edit and needs a reason.
- **`mutation` and `counterfactual` are diff-based.** On a fully staged tree the
  diff is the whole migration. `HARNESS_MUTATION_BASE` is the documented lever;
  editing the hook is not.
- **`.cache/` is gitignored everywhere.** Use it for probes and clean up.
- **`canonical` skills are `.agents/skills/`; the `mirror` is
  `.reasonix/skills/`.** Edit the canonical copy, then sync.
- **Two `.reasonix` directories in one workspace** — one at the site root, one
  below the generator directory. Check which one you are reading.
- **A green cell in a table is not a passing command.** Every verdict in the
  register is an exit status you produced.
