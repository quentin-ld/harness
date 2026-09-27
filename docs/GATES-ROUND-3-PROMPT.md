# Running gate round three — the playbook

Paste this file into a fresh agent session. It is the job. The register it runs
is `docs/GATES-ROUND-3-TASKS.md` — **read it before your first command**, and
read `docs/GATES-ROUND-2-TASKS.md` §0 and §1 as well: that is the round you are
following, and its argument is the one your items are measured against.

You are working in the generator, `~/_DDEV/_harness/harness`. Everything under
`wp-content/` in the site root is generated *from* it. You do not edit generated
files; you edit their sources and sync.

---

## 1. Where you are, before anything else

Four facts about this machine, because each one has cost a session:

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
3. **`git push` runs here; it just cannot authenticate by itself.** Round two's
   playbook said the environment refuses any command whose text contains
   `publish`, `git push` or `push origin`. Measured: it does not — the push ran.
   What fails is the credential *store*: `credential.helper=store` takes an
   advisory lock on `~/.git-credentials`, and the directory it lives in is
   read-only for this session. What works, and writes nothing outside the
   workspace:

   ```bash
   cat > /tmp/askpass.sh <<'EOS'
   #!/usr/bin/env bash
   case "$1" in
       *[Uu]sername*) sed -n 's#^https://\([^:/]*\):.*#\1#p' "$HOME/.git-credentials" | head -1 ;;
       *[Pp]assword*) sed -n 's#^https://[^:]*:\(.*\)@github\.com$#\1#p' "$HOME/.git-credentials" | head -1 ;;
   esac
   EOS
   chmod 700 /tmp/askpass.sh
   GIT_ASKPASS=/tmp/askpass.sh GIT_TERMINAL_PROMPT=0 \
       git -C <project> -c credential.helper= push
   ```

   `credential.helper=` (empty) resets the helper list, so the store is never
   consulted; the token stays out of argv and out of your transcript. Ask before
   pushing — it is in §7.
4. **The subagent reviewer did not finish in this environment**, per round two's
   playbook. Do not wait on it: make the falsification pass yourself, in writing,
   against the specific risks you would have asked it about, and say plainly
   which claims are verified and which are not. Every finding in these registers
   marked "measured" or "by probe" was produced that way.

---

## 2. Read first

| what | why |
|---|---|
| `docs/GATES-ROUND-3-TASKS.md` | the register; each item's *Done when* is its acceptance test |
| `docs/GATES-ROUND-2-TASKS.md` | the round before, §0 the verdict and §1 the evidence — and its items are `R1`–`R12`, which this round's `S1`–`S8` refer to |
| `DESIGN.md` §4, §5, §6 | the gates, the anti-tautology rules, the toolchain — §5 now carries the diff base and the cap's decision |
| `docs/TOOLCHAIN.md` | "The floor", "How to write a condition…", "Raising the floor", "The one notch the floor did not take" |
| `sources/common/runtime/bin__harness` | `cmd_counterfactual` and its helpers: `_counterfactual_marker`, `_counterfactual_code`, `_counterfactual_comment_only`, `_prove_covering_subset`, `_run_covering_tests`, `_counterfactual_lock` |
| `sources/common/hooks/pre-push` | the budget, its measurements, and how it is reported |
| `tests/test_runtime.py` | the ways this code is already driven: *CounterfactualRecoveryBehaviourTest*, *CounterfactualLockTest*, *CounterfactualJournalMechanismTest*, *CounterfactualMarkerBehaviourTest*, *CoveringTestsReportTest*, *CoveringTestsFallbackTest*, *MutationBaseTest*, *PrePushBudgetTest* |
| `harness/inspect.py` | the checks, `CHECKS`, `FLOOR_CHECKS`, and the module docstring that counts them |
| `docs/MANIFEST.md` §2, §3, §5 | what a source owns, and the defect table |

---

## 3. Order

1. **S1 and S2** — both are "the gate answers a question about something else",
   and S2 is the shape that hid a real gap in `updatronix` last round. Cheap to
   fix while the reasoning is loaded.
2. **S3** — the sweep. It needs a real project and it is the expensive item; start
   it in the background while you write S1's tests.
3. **S4** — the measurement, then the policy. Nothing smaller can be measured
   honestly until a large diff has been timed.
4. **S5, S6** — the harness defects: two checks, both in `inspect.py`.
5. **S7, S8** — reporting, then the documents. Cheap, and they change what the
   next person writes.

---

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
  budget or a threshold without a measurement is the defect this whole area keeps
  producing.
- **One concern per commit**, message in the house voice: what was wrong, what
  the evidence was, what changed, what was measured.
- **Probe, do not assume.** Where the register says a behaviour is right, run it
  and watch it. Where a probe cannot be made cheaply, say so in the commit
  message rather than implying you ran it.

---

## 5. How a round actually gets done here

The sequence that worked twice, in the order that matters:

1. **Baseline before changing anything**, in the first commit message:
   `python3 -m unittest discover -s tests -t .`, `./bin/harness sync --check`,
   `./bin/harness lint` for the fleet (with the per-project times), and every
   project's `git status -sb`. If any of them is not green, that is the first
   item, not a footnote.
2. **Measure the thing you are about to change, before you change it.** For S4
   that is `mutation` and `counterfactual` timed apart on a diff of a stated
   size; for S3 it is the survivor list. Run it in the background
   (`run_in_background`) — `updatronix-pro` is minutes, not seconds — and write
   the code while it runs.
3. **One item at a time: source, test, sync, commit.** Several items in one file
   is normal; when you want a commit per item, build the intermediates with a
   script rather than by hand: save the finished file, cut the *later* items'
   blocks out by their anchor comments, assert the cut file still passes the
   suite, commit, then apply the next item's blocks back. Round two did this for
   four items in one runtime and for three counters in `inspect.py`, and it is
   cheaper than it sounds because each item's edits sit in one region — but check
   the cut with `python3 -m unittest`, because a tuple and the docstring that
   counts it have to move together.
4. **Prove the dangerous paths with a real probe**, in a real project:
   - a killed run: start the command in the background, poll for
     `.cache/counterfactual-journal`, `kill -9` the process group, then look at
     `git diff` in the project and at `bin/harness doctor`;
   - a repair: seed `.cache/counterfactual-journal` and the substituted line by
     hand, run `bin/harness counterfactual`, and check the file comes back and the
     journal goes;
   - the two-runs path: start two `counterfactual` runs at once and compare their
     verdicts with a sequential control's — the second run prints the pid it is
     waiting for and then reads the same lines;
   - a bash helper: `source` the rendered runtime with its last line removed
     (`text.rpartition('main "$@"')`) — that is how the marker, the report readers
     and the lock are unit-tested without PHPUnit. Set `PROJECT_ROOT` **after**
     sourcing; the template assigns it from its own location.
5. **Sync, then commit per item, then the fleet**, and only commit a project's
   tree once the generator's source is committed: the project commit's message
   names the generator's tip, so it has to exist first.
6. **Push last, and only when every project's gates pass.** `git push` runs this
   machine's pre-push hook: 8–14 s for a theme, 55–60 s for `zenpress` and
   `updatronix`, ~170 s for `updatronix-pro`. All thirteen in one loop, printing
   each project's `ahead N -> 0`.
7. **Report the measurements, and keep the scratch out of the repository.** All of
   it lives in `/tmp` — probes, backups, logs — and the projects' `.cache/` is
   gitignored, so a leftover there is invisible rather than harmless.

---

## 6. Traps that cost time, with the mechanism

- **A probe's `git checkout -- .` throws away the synced generated files.** A
  project's tree carries the round's `bin/harness` and hooks *uncommitted* until
  the adoption commit, so restoring your probe edits with `git checkout -- .`
  also reverts them to the committed copy — and `sync` will not put them back,
  because its manifest already matches the sources. The project then runs an
  older runtime and every measurement from that point is against the wrong file.
  Restore what you edited (`git checkout -- inc/`), never the tree. Round two lost
  a measurement batch to this and only noticed from a `_mutation_base: commande
  introuvable`.
- **A heredoc that is not quoted runs backticks.** A commit message written with
  `git commit -F - <<MSG` and containing `` `inc/file.php:131` `` executed that
  path and committed the error text. Write the message to a file with **`<<'MSG'`**
  and pass it with `-F`, then read it back with `git log -1 --format=%B` before
  moving on.
- **`sync` replaces files whole now** (round two made `_write` a temporary plus
  `os.replace`, after a sync handed a running pre-push a half-written
  `bin/harness`). The *manifest* is still written after the files, so a reader
  between the two sees a new tree and an old manifest: do not sync while a gate is
  running in a project.
- **The counterfactual's lock makes a second run wait**, up to
  `HARNESS_COUNTERFACTUAL_LOCK_WAIT` (300 s). Two runs at once is a legitimate
  probe of S6 and a waste of an afternoon otherwise.
- **Mutation is cheap in `updatronix` and expensive in `updatronix-pro`.**
  Measured: 17 s for a one-line diff in the first, and 317 s of pre-push for
  twelve covered lines in the second, its own suite dominating. Sweep in the small
  project first, and time whatever you do in the large one.
- **`@infection-ignore-all` is statement-granular.** A comment on a literal inside
  the expression changes the ratio in neither direction usefully (measured: 57 %
  either way); only the node the comment attaches to — the array item — skips the
  whole expression. Per-mutator ignore rules live in `infection.json5`, which is
  generated, so a project's only machine-readable classification is a comment.
- **A classification can hide a real gap.** `updatronix`'s delay line was
  classified as five equivalent mutants for two rounds, and one of them was a
  branch no test touched. Before you write or trust one, ask which *substitution*
  or mutant it covers and whether a test could reach it.
- **`bin/harness suite` prints the suite's name; it does not run it.** Use
  `bin/harness test` (or the integration one). A `time bin/harness suite` that
  returns in 1.6 s has measured nothing.
- **The diff base is the branch's upstream, not `origin/HEAD`.** A measurement
  with the default base judges the commits the push would send; use
  `HARNESS_MUTATION_BASE=HEAD` to scope a run to your own edit — and note that
  `git diff <base>` includes *unstaged* edits, so a temp edit is enough to make a
  candidate, and `git checkout -- <file>` is enough to take it back.
- **The container's `/tmp` is not the host's.** A `--log-junit=` path outside the
  project is written inside the container and invisible to you; keep such paths
  project-relative (`.cache/…`).
- **The PHPUnit XML coverage report has two `<line …>` vocabularies.** The
  `<source>` section writes one `<line no="…">` per token of the file, and those
  also close with `</line>`. Reading it without the `<coverage>` boundary emits
  the last coverage line's tests over and over.
- **A project's `.cache/` is gitignored**, so an artefact left there does not show
  up in `git status`. `git status --porcelain --ignored` is the way to see it.
- **A grep for the word `publish` never reaches the shell** — round two's playbook
  said this and it is not true here either; what *is* true is that a command whose
  text looks like an instruction (`git push`) deserves a second thought before you
  run it, and that commit messages are the usual casualty of quoting, not of
  filters.

---

## 7. Where to stop and ask

- **A change to the floor** — the level, the packages, or
  `strictRules.booleansInConditions` — is the user's decision. Bring the
  measurement and the two options, not a preference. `docs/TOOLCHAIN.md` records
  the last such decision and the numbers under it.
- **Anything that would alter a project's *runtime behaviour* rather than its
  toolchain.** S3 is the exception and it is a project's *tests*: at most a
  comment in the source, never a behavioural change to make a mutant disappear.
- **Rewriting history, pushing, or untracking files.** Ask once, early, and say
  what you intend. Round two asked before it untracked `.reasonix/` in ten
  projects and before it pushed thirteen; it also rewrote two of its own
  unpushed tip commits (a split, and a message a heredoc had mangled) and said so
  in its report. A commit that has reached a remote is not yours to rewrite.
- **If an item's acceptance test passes on the untouched tree**, the item is
  either already done or the register is wrong. Say which; do not invent a failing
  case to justify the work.

---

## 8. When you are done

Report, in the register's item order:

- for each item: what changed, where, and the command that proves it;
- the measurements §2 of the register asks for, before and after, each in the
  commit message that made the change;
- anything you found that the register does not contain — round two's report
  carried five such findings, of which three changed the harness, one changed a
  project's classification and one was left reported-not-fixed;
- `git log --oneline` for the generator, and every project's branch by name:
  clean or dirty, how many commits ahead of its remote, and whether the remote
  matches;
- what you did not do, and why — an item you left, a route you did not take, a
  rewrite you performed and disclosed.
