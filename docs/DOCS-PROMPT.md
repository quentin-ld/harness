# Work order — every generated document stops naming the generator

Paste this file into a fresh agent session. It is the job. The register it runs is
`harness/docs/DOCS-TASKS.md` — **read it before your first command**; it carries
the findings, the ids (`D1`–`D14`) and each item's acceptance test.

---

## The job

Take the harness's own generator references out of the documents it writes into
its thirteen projects, and write the check that keeps them out. That is all: you
are not adding a feature, not a skill, not a source. You are finishing
`DESIGN.md` §0, which has said "not even in a message" since before either of
you got here.

Two halves, and the second is the one that will not sync:

1. **Seven edits in the generator's `sources/`** — 104 files across thirteen
   projects, from one Python string and five templates.
2. **Five hand edits and nine `README.md`** — in the projects' own repositories,
   where nothing generates them.
3. **One guard**, written so that putting any of it back fails the suite.

One item at a time. Nothing else.

---

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` — WordPress, DDEV,
  `https://harness.ddev.site`, **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`, at `51b9b3d` when this order was written. It owns `sources/`,
  `harness/*.py`, `tests/`, `docs/`, `rollout.toml`.
- **Thirteen projects** under `wp-content/`: `updatronix`, `updatronix-pro`,
  `zenpress`, `peashup-ai-product-manager` (plugins);
  `atelierdudome-theme`, `basecoat`, `basecoat-gp`, `holdmywp-theme`,
  `holidayinarles-theme`, `le-bal-des-temps-daeli-theme`, `peashup-theme`,
  `tdf-theme`, `trolinenn-theme` (themes). All at rollout stage 5.
- **Eleven are on `major/harness`, two on `main`** — `peashup-ai-product-manager`
  and `holdmywp-theme`. Commit in each project on the branch it is already on;
  never switch one.
- The host has **no PHP, no Node, no npm, no `wp`**. Never call them directly.
  Inside a project, always through its own runtime: `bin/harness <command>`.
- **Two files are called `bin/harness`.** `harness/bin/harness` is the launcher
  and runs the generator (`./bin/harness sync --check` from the generator).
  `wp-content/.../<slug>/bin/harness` is the **runtime** the project carries.
  This job uses both, and confusing them sends you to a five-line shell script
  looking for a gate.
- The two playbooks are at `/home/quentin/_DDEV/_harness/.reasonix/skills/`:
  `harness/SKILL.md` (changing the generator) and `fleet/SKILL.md` (working
  across projects). That is the *workspace* `.reasonix`, not the one inside the
  generator.

---

## Read before your first command, in this order

1. `harness/docs/DOCS-TASKS.md` — **the register. Every item, its `Done when`,
   and the seven sections that decide the scope.**
2. `harness/DESIGN.md` **§0** — the constraint you are enforcing, and the sentence
   that names this exact defect.
3. `harness/DESIGN.md` **§2** — the ownership classes. You will be choosing
   between "fix the source" and "fix the project" fourteen times, and §2 is the
   rule that decides it.
4. `harness/AGENTS.md` — the generator's own rules and workflow.
5. `harness/sources/common/blocks/README.skeleton.md` and
   `harness/sources/common/blocks/README.harness.md` — the seed and the block, for
   `D12`.
6. `harness/tests/test_doc_claims.py` — the precedent for `D13`: a document's
   claim read back from the code rather than trusted.
7. `harness/docs/MANIFEST.md` §2 — the source and skill counts your changes must
   not move.

---

## The contract

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. A file the generator **does not own**
— anything outside a `harness:start`/`harness:end` block, `.agents/notes/`,
`.agents/tasks/`, `.agents/templates/`, a seeded `README.md` — is edited in the
project, and that is not a violation, it is the only way.

**Tests before sources.** `_test_layer`'s two branches get their assertions
(`D1`) before the string changes. A template you touch is covered by
`tests/test_sources.py` already; a template you *add* is not done until it is.

**Evidence or it is not done.** One line per item in `docs/DOCS-TASKS.md`, with
the command and its actual output. A verdict you did not run is not a verdict.

**Run the guard in both directions.** `D13` is a guard, and a guard nobody has
watched fail is not a guard. Restore `D1`'s citation by hand, watch the suite go
red, revert, watch it go green. Paste both.

**Never lower a gate.** No threshold moved, no check deleted, no test skipped, no
hook edited so that it finishes. No `--no-verify`, ever.

**No new dependency.** `pyproject.toml`'s `dependencies` stays empty; stdlib only.

**Deterministic output.** Two syncs of the same input are byte-identical.

**Commits.** The generator is committed in small commits, one problem each,
imperative subject, a body that says *why*, no tool footers. **Never commit
anything under `wp-content/`** — the owner reviews and commits those. At the end
of each project run `git add -A`, on the branch that project is already on, so it
is fully staged: nothing unstaged, nothing untracked that should be tracked.

**Language.** Everything written into the repository is US English, and in this
fleet that means the `writing` skill's rules apply to `D12`'s nine paragraphs —
they are the only prose in this job a human will read for pleasure.

---

## Your licence — the owner has decided

**The owner has fixed four things. Do not re-open them.**

- **The deliverable is a register and this work order.** You are running both, not
  rewriting them. A finding that contradicts the register is a finding *about*
  the register: say so in it, with the evidence, and carry on.
- **Scope is the `.md` files an agent consumes** — `README.md`, `AGENTS.md`,
  `workflow.md`, and everything under `.agents/`, minus `.agents/notes/`,
  `.agents/tasks/` and `.reasonix/`, and minus `readme.txt`. §5.1 of the register
  lists what that leaves behind on purpose.
- **An ADR citation becomes the reason it stood for.** Inline it, drop the number
  and every path. Never keep a number "just in case" and never invent a
  project-local decision log.
- **Dated session records stay.** `.agents/notes/**` and `.agents/tasks/**` record
  what was true when they were written, `~/_DDEV/_harness` paths and all.
  Rewriting one is editing history.

**You may:**

- change `sources/**` and `harness/*.py` for `D1`–`D7`, with tests;
- add `tests/test_no_generator_leak.py` for `D13`;
- edit a project's own documents for `D8`–`D12` and stage it;
- fix a leak §1 of the register did not find, once the guard finds it — that is
  what the guard is for, and it goes in the register with its evidence;
- commit the generator in small commits.

**You may not:**

- close §5.1 — the runtime's and the hooks' own messages. It is a different round
  with different tests, and the register says why;
- touch `readme.txt`, a replica, or anything outside `~/_DDEV/_harness`;
- widen an ownership class, or add a source, to make a project's prose fixable by
  sync. `DESIGN.md` §2 exists to stop exactly that;
- commit under `wp-content/`, bump a version, cut a release, or run a Plugin
  Check submission.

**If you meet a fork the register does not settle** — a `README.md` whose project
you cannot describe from its own files, a leak whose fix would change what a
generated file *does* — **ask once, with options**, and continue with another
item while you wait.

---

## Order of work

**Phase 0 — baseline, no edits.** Read the list above. Confirm §0 of the register:
`python3 tools/run-tests.py`, `./bin/harness sync --check`, the nine
`README.md`, and the `grep`s in §1. Record the numbers you will have to beat.
If one of them has moved, that is your first register correction.

**Phase 1 — the marker table, as a probe, not yet a test.** Write §2.3's six
markers and its allow-list, run them over `sources/` and over the real fleet, and
**add every hit the register's §1 does not name.** The audit that produced this
register was six `grep`s; a marker table is not six `grep`s, and what it finds
first is what the register could not see.

**Phase 2 — the generator's sources (D1–D7), tests first.** `D1`'s two
assertions before `D1`'s string. `D6` is the only substantial rewrite: read the
four skills that point at `DISTILLATION.md` before you cut it, and diff the rule
lists after. `D7` is the same defect under another name — sweep the file for any
project's name, not just the two lines the register named.

**Phase 3 — the guard (D13).** Commit it green on the sources half and **red on
the fleet half**. Say so in the register. A check that is green before the work is
done is a check that is not checking.

**Phase 4 — sync.** `./bin/harness sync`, then `./bin/harness sync --check` →
`in sync` for thirteen and the site root. Read `D14`'s Done-when against
`.reasonix/` before you move on: the mirrors are gitignored, so git will not tell
you whether they moved.

**Phase 5 — the projects' own prose (D8–D12), one project at a time.** The five
hand-written fixes, in the four projects that have them, then the nine
`README.md`. Per project: make the edit, read it back against the project's own
`style.css`, plugin header or `readme.txt`, then `git add -A`. `D12` is writing,
not repair — take the facts from the project, the shape from `peashup-theme`,
`updatronix` or `updatronix-pro`, and do not invent a paragraph about a project
you have not read.

**Phase 6 — green, and close.** `D13`'s fleet half goes green; its two failure
probes are run and pasted; §3 of the register is answered item by item.

---

## Acceptance

1. `python3 tools/run-tests.py` — 17 modules, **≥736** tests (D1 adds two), `OK`.
2. `./bin/harness sync --check` — `in sync` for thirteen and the site root.
3. `tests/test_no_generator_leak.py` green on both halves, with both failure
   probes recorded.
4. `grep -rn 'ADR [0-9]\|docs/adr\|_DDEV\|the generator\|wp-harness' sources/
   harness/project.py` — empty.
5. `grep -l 'One paragraph on what this is' wp-content/{plugins,themes}/*/README.md`
   — empty, and no `README.md` still ends on `3. …`.
6. Every project with an edit is fully staged on its own branch; **nothing under
   `wp-content/` is committed**.
7. `tests/test_doc_claims.py` green — `docs/MANIFEST.md`'s counts did not move,
   because the round adds no source and no skill.
8. `docs/DOCS-TASKS.md` carries a verdict and the command behind it, for every
   item `D1`–`D14`.
9. A report to the owner: each item, its verdict, and the command that proves it.

---

## Out of scope — do not build these

- **The runtime's and the hooks' own messages** (register §5.1). They are code,
  they are the same violation, and they are the next round.
- `readme.txt`, replicas, version bumps, releases, Plugin Check.
- `.agents/notes/**`, `.agents/tasks/**` — dated records.
- The generator's own `docs/`, `DESIGN.md` and `docs/adr/`: the generator may name
  itself, and `docs/PLUMBING-TASKS.md:968,970` quotes `D1`'s old sentence as the
  previous round's evidence. Leave it.
- The site control plane — `/home/quentin/_DDEV/_harness/AGENTS.md` and
  `.reasonix/skills/{harness,fleet}/SKILL.md`. Naming the generator is their job
  (ADR 0001, ADR 0012).
- A generated paragraph for the nine `README.md`. They are `SEED` class; a
  generated paragraph would be a new source, a new ownership decision, and a
  paragraph about a project written by something that has never seen it.
- Any new gate beyond `D13`, any new skill, any new source.

---

## Traps, collected

- **`.reasonix/` is gitignored.** `git ls-files .reasonix` is `0` in all
  thirteen, so a hand edit there is invisible to `git status` and dies at the
  next sync. Edit `.agents/skills/**`, the canonical copy, and sync.
- **`README.md` is two sources on one destination.** The skeleton is `SEED`
  (written once, then the project's); the block is `BLOCK` (kept current). Edit
  only outside the markers, and only in the project — a sync will never write the
  front half again.
- **`the generator` is not always a leak.** `mutation-testing/SKILL.md` says "no
  code coverage generator has been", and it is Xdebug's; `TASK_NEW_FEATURE_EXAMPLE.md`
  has a heading `## Optional — rollout` and it is feature rollout. Both are why
  `D13`'s allow-list is keyed by path **and** line, and why each marker needs a
  fixture it rejects and one it accepts.
- **`ADR 0009` is in seven more places than `D1` fixes.** Measured:
  `grep -c 'ADR 0009' sources/common/runtime/bin__harness
  sources/common/hooks/{pre-commit,pre-push,pre-release}` — `3, 2, 1, 1`. Six are
  comments and one is the sentence a theme's `bin/harness test` prints. §5.1
  decided which of those this round leaves; do not "tidy" one on the way past.
- **The nine `README.md` are found, not remembered.** Get the list from
  `grep -l 'One paragraph on what this is'`, not from the register: you will fix
  one and the count will move under you.
- **`peashup-ai-product-manager` and `holdmywp-theme` are on `main`.** Eleven
  projects are on `major/harness`. `git add -A` on the wrong branch stages the
  right files onto the wrong history.
- **A green cell in a table is not a passing command.** Every verdict in the
  register is an exit status you produced.
