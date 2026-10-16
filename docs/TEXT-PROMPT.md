# Work order — the correction of the text control

Paste this file into a fresh agent session. It is the job. The findings it acts on
are in `harness/docs/TEXT-TASKS.md` — **read it before your first command** — and the
rule it enforces is `harness/docs/TEXT-CONTROL.md`. The audit is already done; this
order **corrects** what it found.

---

## The job

Close the findings in `docs/TEXT-TASKS.md`. Every one is a claim the fleet's text makes
that the code, the config or the file it describes contradicts. Fix each at its
source — a template's fact is fixed in `sources/**` and carried by one `sync`; a
project's own fact is fixed in the project, staged, and left for the owner. Add no
feature, no skill, no source: you are making the text true, not the fleet bigger.

One item at a time. Nothing else.

---

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` — WordPress, DDEV,
  `https://harness.ddev.site`, **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`, at `1eb2b93` when the audit ran. It owns `sources/`, `harness/*.py`,
  `tests/`, `docs/`, `rollout.toml`. It is a *sibling* of `wp-content/`, never below it.
- **Twelve projects** under `wp-content/`. Read the list from
  `./bin/harness projects`; do not carry a count from any document — that is the
  defect the register opens with.
- The host has **no PHP, no Node, no npm, no `wp`**. Never call them directly. Reach a
  project's tools through its `bin/harness`; the generator's `./bin/harness` runs
  `python3 -m harness`.
- The two playbooks are at `/home/quentin/_DDEV/_harness/.reasonix/skills/`:
  `harness/SKILL.md` (changing the generator) and `fleet/SKILL.md` (working across
  projects). Note the path — that is the *workspace* `.reasonix`, not the one below the
  generator.

---

## Read before your first command, in this order

1. `harness/docs/TEXT-TASKS.md` — **the register.** Family `G` is the generator's own
   documents, `S` the `sources/**` templates, `P` the projects, `X` the site control
   plane. §2 lists the three mechanisms already here, so a new guard goes beside them
   and not instead of them.
2. `harness/docs/TEXT-CONTROL.md` — the six dimensions and the four surfaces, and §7's
   calibration corpus.
3. `harness/AGENTS.md` — the ownership classes, and the one rule: a project must never
   depend on this repository.
4. `harness/DESIGN.md` §2 — the ownership rule every DRIFT item turns on.
5. `harness/docs/MANIFEST.md` §2 and §5 — what `sync` writes, and the defect catalogue.
6. `harness/tests/test_doc_claims.py` — the precedent for a claim read back from the
   code, which is where any new guard belongs.

---

## The contract

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. A file the generator does not own — a
`readme.txt`, a `style.css`, a project's `.agents/` extras — is edited in the project,
and that is the only way.

**Read every claim back from its source.** A figure, a version, a slug, a path or a
link is checked against the code or the config that carries the fact. Do not trust the
register either: where a probe contradicts an item, say so in the item and fix the
register's line.

**Evidence or it is not done.** One line per item with the command and its actual
output. A verdict you did not run is not a verdict.

**Distinguish a live instruction from a dated record.** `*-PROMPT.md` and
`*-CONTROL.md` are re-run against the fleet as it is, so a stale count there is a
defect. `*-TASKS.md` and `ETAT-DES-LIEUX*.md` record what was true when written; leave
them (register §3, `G2`).

**Never lower a gate.** No check deleted, no threshold moved, no test skipped, no hook
edited so that it finishes. No `--no-verify`, ever.

**No new dependency.** `pyproject.toml`'s `dependencies` stays empty. Stdlib only.

**A guard's proof is watching it fire.** If an item earns a new check, break the thing
it guards, watch the check report it, put it back. A guard whose subject is clean passes
for a reason you have not tested.

**Commits.** The generator is committed in small commits, one problem each, imperative
subject, a body that says *why*, no tool footers. **Never commit anything under
`wp-content/`** — the owner reviews and commits those. At the end of each project run
`git add -A` so it is fully staged.

**Language.** Everything written into the repository is US English — and that is half
of what this round is about (register `G15`, `S13`).

---

## Your licence — the owner has decided

**You may:**

- change `sources/**` and `harness/*.py` for the `S` items, with tests, then `sync`;
- edit the generator's own documents for the `G` items — except a **frozen**
  `DESIGN.md` section, which changes by an ADR first (ADR 0015);
- edit a project's own documents for the `P` project-own items and stage the project;
- add a guard beside `tests/test_doc_claims.py` where an item says a check should hold
  it, and prove it fires;
- commit the generator in small commits.

**You may not:**

- touch a dated record, a replica, or anything outside `~/_DDEV/_harness`;
- widen an ownership class, or add a source, to make a fix land by `sync`;
- change what a generated file *does* to make a claim true;
- bump a version, cut a release, or run a Plugin Check submission;
- commit under `wp-content/`.

**If you meet a fork the register does not settle** — a British spelling that may be a
deliberate house term, a pointer that may be a convention, a figure you cannot
re-derive — **ask once, with options**, and continue with another item while you wait.
The register already marks these `QUESTION`; honour the marking.

---

## Order of work

**Phase 0 — baseline, no edits.** `python3 tools/run-tests.py`,
`./bin/harness sync --check`, `./bin/harness doctor --all`, and
`./bin/harness projects`. Record the numbers. The suite is red at the audit's commit
(register §7); decide whether that is in scope (it is a project's, not a text defect)
and say so.

**Phase 1 — the templates (`S`), then one sync.** The `S` items are a dozen and every
one of them is wrong in twelve projects at once, so the templates come first: if you
edit a project first, the next sync reverts it. `S2`, `S1`, `S6`, `S9`, `S10` are the
high ones. For `S10` decide the shape of a trigger sentence before rewriting sixteen of
them — a `description` is read on every turn, so it is the one item where the writing
matters more than the truth. Then `./bin/harness sync` and `sync --check` → `in sync.`

**Phase 2 — the generator's documents (`G`).** `G1` is the largest: the fleet count in
every re-runnable order. Take the number from `./bin/harness projects` in the same run.
Leave `G2`'s dated registers alone. `G15`'s British spellings are one pass with the
guide open. `G3` and `G4` are the two where a *document* is the thing that went stale,
and the fix is the sentence, not the code.

**Phase 3 — the site control plane (`X`).** `X1` is `S2` rendered; fixing `S2` and
syncing closes it. `X4` and `X5` are the two `DESIGN.md` questions — answer them in
`§2` or `§8` with an ADR if a class or a convention moves.

**Phase 4 — the projects (`P`), one project at a time.** The template-carried items are
already closed by Phase 1; the project-own items are not. Per project: make the edit,
read it back against the project's own header, `style.css` or `composer.json`, then
`git add -A`. `P10` (five `readme.txt` PHP floors) and `P11`/`P15` (two version badges)
are the ones a reader hits first.

**Phase 5 — green, and close.** The suite, `sync --check`, `doctor --all`, then the
report.

---

## Acceptance

1. Every `G`, `S`, `P`, `X` item in `docs/TEXT-TASKS.md` carries a verdict and the
   command behind it; the register is updated in place, not rewritten.
2. `python3 tools/run-tests.py` is green, or its red is recorded as the planner's fleet
   defect rather than a text one.
3. `./bin/harness sync --check` → `in sync.` for twelve and the site root.
4. Any new guard fires on a broken copy and is silent on the fixed tree, both pasted.
5. Every project with an edit is fully staged on its own branch; nothing under
   `wp-content/` is committed.
6. `grep -rl thirteen docs/*.md DESIGN.md README.md` names only dated records.
7. A report to the owner: each family, what changed, and the command that proves it.

---

## Out of scope — do not build these

- New gates, lint rules, skills or sources, beyond a guard an item explicitly earns.
- The dated registers, the replicas, `graft/**`'s generated cards.
- The Word-List mirror artefacts in `sources/skills/writing/references/**`.
- Dependency advisories; version bumps; releases; Plugin Check.
- Rewriting the git history of the generator or of any project.

---

## Traps, collected

- **Two files are called `bin/harness`.** The generator's is a launcher; a project's is
  the runtime. Confusing them sends you to a five-line shell script looking for a gate.
- **`sync` reverts a hand edit to a generated file.** Edit `sources/**`; a fix applied
  in a project and lost at the next sync is a fix that never happened.
- **`.reasonix/**` is gitignored.** `git ls-files .reasonix` is `0` in every project, so
  a hand edit there is invisible and dies at the next sync.
- **A `grep` is line-based.** A claim split across two lines will not match a one-line
  pattern; confirm the line count before calling a document false.
- **The count moves as you work.** Re-derive every figure; never carry one forward from
  the register or from this order.
- **A `readme.txt` is the project's**; the same staleness in five projects is five edits
  and not one, because `sync` does not write it.
- **The suite is diff-scoped for `mutation` and `counterfactual`.** `HARNESS_MUTATION_BASE`
  is the documented lever; editing the hook is not.
