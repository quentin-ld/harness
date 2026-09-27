# Running gate round two — the playbook

Paste this file into a fresh agent session. It is the job. The register it runs
is `docs/GATES-ROUND-2-TASKS.md` — **read it before your first command**, and
read `docs/GATES-TASKS.md` §0 and §1 as well: that is the round you are
following, and its argument is the one your items are measured against.

You are working in the generator, `~/_DDEV/_harness/harness`. Everything under
`wp-content/` in the site root is generated *from* it. You do not edit generated
files; you edit their sources and sync.

---

## 1. Where you are, before anything else

Three facts about this machine, because each one has cost a session:

1. **The workspace root is the site, not the generator.** It is
   `/home/quentin/_DDEV/_harness`, a WordPress install with thirteen git
   repositories under `wp-content/`. The generator is the `harness/`
   subdirectory, and it is the only repository whose own sources you edit. If a
   request does not name a project, name it before touching anything — the
   `fleet` skill carries the routing rules, and the site's `AGENTS.md` carries
   the fleet table.
2. **The host has no Node and no PHP.** Every project command runs through that
   project's `bin/harness`, which resolves DDEV, then LocalWP, then the host.
   `ddev exec` is the backend for every one of the thirteen; do not call `php`,
   `composer`, `node`, `npm` or `wp` directly, and do not trust a tool being
   absent from your own `PATH` as evidence it is absent — `bin/harness doctor`
   is the answer to that question.
3. **The environment blocks some shell commands outright.** A command whose text
   contains `publish`, `git push` or `push origin` is refused before it runs.
   Commit messages are the usual casualty: write one to a file and pass it with
   `git commit -F <file>`, or word it without those strings. `pre-push` as a
   filename is fine.

## 2. Read first

| what | why |
|---|---|
| `docs/GATES-ROUND-2-TASKS.md` | the register; each item's *Done when* is its acceptance test |
| `docs/GATES-TASKS.md` | the round before, §0 the verdict and §1 the evidence — the shape this whole area is about |
| `DESIGN.md` §4, §5, §6 | the gates, the anti-tautology rules, the toolchain |
| `docs/TOOLCHAIN.md` | "The floor", "How to write a condition…", "Raising the floor", "The one notch the floor did not take" |
| `sources/common/runtime/bin__harness` | `cmd_counterfactual` and its helpers, `_covering_tests`, `_run_covering_tests` |
| `sources/common/hooks/pre-push` | the budget and how it is reported |
| `tests/test_runtime.py` | `CounterfactualRecoveryBehaviourTest`, `CoveringTestsReportTest`, `CoveringTestsFallbackTest`, `CounterfactualMarkerBehaviourTest` — the four ways this code is already driven |
| `docs/MANIFEST.md` §2, §3, §5 | what a source owns, and the defect table you may be adding to |

## 3. Order

1. **R1–R5** — the `counterfactual` items. They are all one command, and they
   are the only items here where a defect makes a *gate pass wrongly*. Do them
   first and do them together: R1 and R2 are both "the decision is taken on the
   wrong evidence", R4 and R5 are both "the journal assumes one writer and one
   layout".
2. **R6** — the diff base. Nothing else can be measured honestly until the two
   diff-scoped gates read the diff someone is actually pushing, and R7 and R12
   both depend on the measurement.
3. **R8** — the `.reasonix/` tracking defect, in ten projects at once.
4. **R9, R10** — the documents. Cheap, and they change what the next person
   writes.
5. **R7, R11, R12** — a project's tests, the unpushed commits, and the cap
   policy. R7 belongs in `updatronix` and is not a harness change; R11 may be
   blocked by the environment.

## 4. Rules that are not negotiable here

- **Sources, never outputs.** `bin/harness`, `sources/common/hooks/*`,
  `sources/php/*`, `sources/skills/*` and the fenced blocks are the sources;
  everything under `wp-content/` is generated. Fix the source, run
  `./bin/harness sync`, commit the source and the regenerated trees together.
- **The generator's own gate.** Before every commit:
  `python3 -m unittest discover -s tests -t .` and `./bin/harness sync --check`,
  both run by `.githooks/pre-commit`. Green, or the commit does not happen. Note
  what this implies: **every generator commit needs a full sync first**, so the
  projects are dirty while you work and the sync is the last thing before the
  commit.
- **No `--no-verify`.** If a gate is wrong, the gate's source is the fix, in a
  commit of its own, and the commit message says out loud that the gate was
  wrong.
- **Measure before and after, and put the numbers in the commit message.** A
  budget or a threshold without a measurement is the defect this whole area
  keeps producing — the `pre-push` header said `< 90 s` for as long as it existed
  while the fleet's slowest project spent seven minutes.
- **One concern per commit**, message in the house voice: what was wrong, what
  the evidence was, what changed, what was measured.
- **Probe, do not assume.** Where the register says a behaviour is right, run it
  and watch it. Where a probe cannot be made cheaply, say so in the commit
  message rather than implying you ran it.

## 5. How a round actually gets done here

The sequence that worked, in the order that matters:

1. **Establish the baseline before changing anything**, and put it in the first
   commit message: `python3 -m unittest discover -s tests -t .`,
   `./bin/harness sync --check`, and `./bin/harness lint` for the fleet. If any
   of the three is not green, that is the first item, not a footnote.
2. **Measure the thing you are about to change, before you change it.** For R6
   that means the current pre-push cost per project; for R12 the current
   per-substitution cost. Run it in the background (`run_in_background`) — the
   counterfactual on `updatronix-pro` is minutes, not seconds — and write the
   code while it runs.
3. **One item at a time: source, test, sync, commit.** When one file carries
   several items' edits and you want a commit per item, reconstruct the
   intermediate version with a script rather than by hand: save the finished
   file, splice the blocks back out, and assert the splice reproduces the
   original. Same for a test file: move it out of the tree
   (`mv tests/test_x.py /tmp/`) while committing an item that the suite would
   otherwise see half of, then move it back.
4. **Prove the dangerous paths with a real probe**, not with a test that asserts
   the shape of the code:
   - a killed run: start the command in the background, poll for
     `.cache/counterfactual-journal`, `kill -9` the process group, then look at
     `git diff` in the project and at `bin/harness doctor`;
   - a repair: start the command again, poll for the journal to disappear, and
     kill it before it reaches the coverage phase — the repair is the first thing
     it does;
   - the covering-tests path: drive `_run_covering_tests` with a stubbed
     `run_sh`/`cmd_test` in a sourced runtime, which is how
     `CoveringTestsFallbackTest` does it;
   - a bash helper: `source` the rendered runtime with its last line removed
     (`text.rpartition('main "$@"')`) — that is how the marker and the report
     readers are unit-tested without PHPUnit. Set `PROJECT_ROOT` **after**
     sourcing; the template assigns it from its own location.
5. **Sync, then commit per item, then the fleet**, and only commit a project's
   tree once the generator's source is committed: the project commit's message
   names the generator's tip, so it has to exist first.
6. **Report the measurements, and keep the scratch out of the repository.** All
   of it lives in `/tmp` — probes, backups, logs — and the projects' `.cache/`
   is gitignored, so a leftover there is invisible rather than harmless.

## 6. Traps that cost time, with the mechanism

- **`bin/harness suite` prints the suite's name; it does not run it.** Use
  `bin/harness test` (or the integration one). A `time bin/harness suite` that
  returns in 1.6 s has measured nothing.
- **The diff base defaults to `origin/HEAD`, which is `origin/main` here.** A
  measurement with the default base reads the whole branch. Use
  `HARNESS_MUTATION_BASE=HEAD` to scope a run to your own edit — and note that
  `git diff <base>` includes *unstaged* edits, so a temp edit is enough to make
  a candidate, and `git checkout -- <file>` is enough to take it back.
- **A SIGTERM is caught; only SIGKILL leaves a journal.** Kill with `-9` when
  the point is to leave a tree mutated, and poll for
  `.cache/counterfactual-journal` rather than sleeping a fixed time.
- **The container's `/tmp` is not the host's.** A `--log-junit=` path outside
  the project is written inside the container and invisible to you; keep such
  paths project-relative (`.cache/…`).
- **The PHPUnit XML coverage report has two `<line …>` vocabularies.** The
  `<source>` section writes one `<line no="…">` per token of the file, and those
  also close with `</line>`. Reading it without the `<coverage>` boundary emits
  the last coverage line's tests over and over — 4678 rows for 1152 covered lines
  on a real report, which is how the bug was found.
- **A project's `.cache/` is gitignored**, so an artefact left there does not
  show up in `git status`. `git status --porcelain --ignored` is the way to see
  it.
- **`.reasonix/` is ignored by all thirteen projects and tracked in ten** (R8),
  so a change to a skill shows up in `git status` in ten projects and silently in
  three.
- **A grep for the word `publish` never reaches the shell** (§1.3). Write commit
  messages with `git commit -F -` and a heredoc, and re-word anything containing
  it.
- **The subagent reviewer did not finish in this environment** — three attempts,
  `subagent_error`/`max_steps`. Do not wait on it: make the falsification pass
  yourself, in writing, against the specific risks you would have asked it about,
  and say plainly which are verified and which are not. Every finding in the
  register marked "verified by probe" was produced that way, and the probes are
  reproducible in the commit messages.

## 7. Where to stop and ask

- **A change to the floor** — the level, the packages, or
  `strictRules.booleansInConditions` — is the user's decision. Bring the
  measurement and the two options, not a preference. `docs/TOOLCHAIN.md` records
  the last such decision and the numbers under it.
- **Anything that would alter a project's *runtime behaviour* rather than its
  toolchain.** This register is about gates. R7 is the exception and it is a
  project's *tests*, not its shipped code.
- **Rewriting history, pushing, or untracking files** (R8, R11): say what you
  intend, and ask once, early. The last round was asked before it synced, because
  a sync writes into thirteen working trees and the answer is a choice between
  committing per project and waiting for a merge.
- **If an item's acceptance test passes on the untouched tree**, the item is
  either already done or the register is wrong. Say which; do not invent a
  failing case to justify the work.

## 8. When you are done

Report, in the register's item order:

- for each item: what changed, where, and the command that proves it;
- the measurements §2 of the register asks for, before and after, each in the
  commit message that made the change;
- anything you found that the register does not contain — the last round's report
  carried eight such findings, of which five became items in this register,
  two changed the skill's documentation and one set a budget;
- `git log --oneline` for the generator, and every project's branch by name:
  clean or dirty, how many commits ahead of its remote, and whether the remote
  matches.
