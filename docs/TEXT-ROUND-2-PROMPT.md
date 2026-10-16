# Work order — the text a project carries in the files that are not documents

Paste this file into a fresh agent session. It is the job. It continues the text
control whose register is `harness/docs/TEXT-TASKS.md` — **read §10, §11 and §12
before your first command**; those three sections are the list of what this round
exists for.

---

## The job

Round one audited the `.md` a project carries and the generator's own documents.
It left three surfaces, each for a stated reason, and each is now a defect:

1. **The text a project carries in its non-document files.** `bin/harness`'s own
   messages, the three git hooks, and the generated config files still name this
   repository — `_DDEV`, `wp-harness`, `docs/TOOLCHAIN.md`, "the generator".
   `tests/test_no_generator_leak.py` says so itself at line 33: *"The scope is the
   documents, not the code"*. A project must not depend on this repository
   (`AGENTS.md`), and a message printed in a project that names it is that
   dependency in prose.
2. **The skill descriptions against the index convention.** `S10` turned nineteen
   paragraphs into trigger sentences, but `doctor` warns only above roughly 400
   characters and the host's index shows a one-liner. Several are still over 120.
3. **The parts round one recorded and left.** `P14`'s missing integration-table
   row, `P39`'s generated `l10n.php`, `P22`'s role labels, and the unchecked
   figures in `sources/site/**` that §10 names.

One surface at a time. Nothing else.

---

## Where you are

- **The site** `/home/quentin/_DDEV/_harness` — WordPress, DDEV, **not a git
  repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`, at `91fe3cb` when this order was written. It owns `sources/`,
  `harness/*.py`, `tests/`, `docs/`, `rollout.toml`.
- **Twelve projects** under `wp-content/`, all committed and clean, all on
  `main`. Read the list from `./bin/harness projects`; never carry a count.
- The host has **no PHP, no Node, no npm, no `wp`**. Inside a project, only
  `bin/harness`. The generator's `./bin/harness` runs `python3 -m harness`.
- The two playbooks are at `/home/quentin/_DDEV/_harness/.reasonix/skills/`:
  `harness/SKILL.md` and `fleet/SKILL.md`.

---

## Read before your first command

1. `docs/TEXT-TASKS.md` §10, §11, §12 — **the findings this round exists for.**
2. `tests/test_no_generator_leak.py` — the marker table, the allow-list, and the
   sentence at line 33 that defines the scope you are widening. Its `leaks()` and
   `project_slugs()` are what you extend, not re-implement.
3. `docs/DOCS-TASKS.md` §5.1 — the round that deferred the runtime's and the
   hooks' own messages, and why it drew the line where it did.
4. `harness/AGENTS.md` and `DESIGN.md` §0 — "a project must never depend on this
   repository".
5. `docs/MANIFEST.md` §2 — which files `sync` writes, and their ownership class.
6. `sources/common/runtime/bin__harness`, `sources/common/hooks/*`,
   `sources/php/*` — the four files this round is mostly about.

---

## The contract

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. The twelve projects are committed
now, so a sync leaves them dirty again — that is expected, and you commit them
at the end the way round one did (each on its own branch).

**Tests before sources, and a guard's proof is watching it fire.** The leak
guard's subject is currently clean *because its scope excludes the code*. Widen
the scope first, watch it fail on the untouched templates, paste that, then fix
what it found.

**A message is not a test.** The runtime prints what it prints; before you reword
one, run the command that prints it and read it. `bin/harness help` is the whole
usage block; `bash .githooks/pre-commit` prints the hook's own lines.

**Never lower a gate.** No check deleted, no threshold moved, no test skipped, no
`--no-verify`.

**No new dependency.** `pyproject.toml`'s `dependencies` stays empty. Stdlib only.

**Evidence or it is not done.** One line per item with the command and its
actual output.

**Commits.** Small commits, one problem each, imperative subject, a body that
says why, no tool footers. The generator's own gate runs the suite and
`sync --check` on every commit, so a commit implies a sync.

**Language.** Everything written into the repository is US English.

---

## Your licence — the owner has decided

**You may:**

- change `sources/**` and `harness/*.py` for items 1 and 3, with tests, then
  `sync`, then commit the twelve projects on the branch each is on;
- rewrite the skill `description` values for item 2, in `sources/skills/*` and
  `sources/site/reasonix/*`, keeping each one's leading word and its branches;
- widen `tests/test_no_generator_leak.py` to the code, and extend
  `tests/test_doc_claims.py` where an item says a figure should be held;
- edit `docs/**` for the records this round closes.

**You may not:**

- touch `sources/site/**` where it names the generator. The site control plane
  is *allowed* to name it (ADR 0001, ADR 0012) — that is the whole reason it
  exists at the site root. Check which file you are in before you "fix" it.
- change what a generated file *does* to make a message cleaner. A check's
  reasoning changes in a commit of its own, saying the gate was wrong.
- touch a dated record, a replica, or anything outside `~/_DDEV/_harness`.
- commit anything under `wp-content/` without committing it per project as above.

**If you meet a fork this order does not settle** — a message that must name the
path it was rendered from, a description that cannot go under 120 without losing
a branch — **ask once, with options**, and continue with another item.

---

## Order of work

**Phase 0 — baseline.** `python3 tools/run-tests.py`,
`./bin/harness sync --check`, `./bin/harness doctor --all`,
`./bin/harness projects`. Record the numbers. Round one left the suite green at
756 tests.

**Phase 1 — the code the leak guard does not read (item 1).** The live list, from
the sources, not from this sentence:

```bash
grep -rn '_DDEV\|wp-harness\|docs/TOOLCHAIN\|the generator' \
  sources/common/runtime sources/common/hooks sources/php
```

At the time of writing that is `sources/php/phpstan.neon:3,7,8`,
`sources/php/phpstan-project.neon:8`, `sources/php/config__phpcs.xml:3,14,63`
and `sources/php/infection.json5:3` — the generated config files every project
carries. Each needs a decision, not a blanket edit: a `Generated by wp-harness`
banner is provenance a reader may need, where `docs/TOOLCHAIN.md` is a path that
does not exist in the project. Decide per line, then make the guard hold the
decision.

**Phase 2 — the runtime's and the hooks' messages (item 1).** `bin/harness help`,
every `fail`/`info`/`step` string that names a file the project does not have, and
the three hooks. Run each command rather than reading it.

**Phase 3 — the descriptions (item 2).** Measure first; the `awk` one-liner round
one used over-reads any skill that also carries a `source:` key. A description is
read on every turn, so this is the item where the writing matters more than the
truth.

**Phase 4 — the recorded leftovers (item 3).** `P14`'s integration row (take the
description from the test's own docblock, do not invent one), `P39`'s
`l10n.php` (`bin/harness pot` in the project), `P22`'s role labels (decide), and
the `sources/site/**` figures §10 names.

**Phase 5 — green, and close.** The suite, `sync --check`, `doctor --all`, the
twelve projects committed, then the report.

---

## Acceptance

1. `python3 tools/run-tests.py` green, with the widened guard's two failure
   probes recorded — the guard must fail on the untouched templates and pass
   afterwards, and both pasted.
2. `./bin/harness sync --check` → `in sync.` for twelve and the site root.
3. Every message a project prints names only files that project has, or says
   where the file is without naming this repository.
4. Every `description` is a trigger sentence; record which ones still exceed 120
   characters and why, rather than dropping a branch to reach the number.
5. Every item in `docs/TEXT-TASKS.md` §10, §11 and §12 is closed or recorded
   again, in the register, in place.
6. The generator tree is clean and the twelve projects are committed, each on
   its own branch.
7. A report to the owner: each item, its verdict, and the command that proves it.

---

## Out of scope — do not build these

- `sources/site/**`'s naming of the generator: allowed, and deliberate.
- A new gate beyond widening the two that exist.
- The `pre-commit` budget question your hooks will print (a plugin's takes 88 s
  against a 10 s target). The block calls the budgets targets; the fix is a
  design decision about which stage runs the suite, not a text edit.
- `readme.txt`, version bumps, releases, Plugin Check.
- Rewriting history: the twelve projects' round-one commits stay as they are.

---

## Traps, collected

- **`grep` is line-based.** A claim wrapped across two lines will not match a
  one-line pattern; confirm before calling a file clean.
- **A `Generated by` banner may be provenance, not a leak.** `sync` writes the
  manifest hash; the banner says which tool wrote the file. Read what the guard
  already allow-lists (`ALLOWED` in `test_no_generator_leak.py`) before widening.
- **The mirror is not the source.** `.reasonix/skills/**` is gitignored and
  regenerated; edit `.agents/skills/**` or `sources/**`, then sync.
- **Two files are called `bin/harness`.** The generator's is a launcher; a
  project's is the runtime.
- **A suite in a hook is slow.** `updatronix-pro`'s `pre-commit` runs 179 tests
  and takes about 88 s. Do not read that as a failure; read the hook's own line.
- **The count moves as you work.** Re-derive every figure; never carry one
  forward from this order or from the register.
