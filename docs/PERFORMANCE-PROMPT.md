# Running the performance work — the playbook

Paste this file into a fresh agent session. It is the job.

The register it runs is `docs/PERFORMANCE-TASKS.md` — **read it before your first
command, all of it.** The evidence behind every number in it is
`docs/PERFORMANCE.md` (868 lines: 12 findings, a 14-item program, and the
measurements with their method). Read that too, but read the register first: it
is the work order, and it names which of its own claims were measured and which
are projections.

You are working in the generator, `~/_DDEV/_harness/harness`. Everything under
`wp-content/` in the site root is generated *from* it. You do not edit generated
files; you edit their sources and sync.

---

## 1. Where you are, before anything else

Five facts, because each one cost a session during the audit that wrote this
register.

1. **The workspace root is the site, not the generator.** `/home/quentin/_DDEV/_harness`
   is a WordPress install with thirteen git repositories under `wp-content/`.
   The generator is the `harness/` subdirectory and is the only repository whose
   *sources* you edit. Name a project before touching anything under
   `wp-content/`; the `fleet` skill carries the routing rules.

2. **The host has no Node and no PHP.** Every project command runs through that
   project's `bin/harness`, which resolves DDEV, then LocalWP, then the host.
   Do not call `php`, `composer`, `node`, `npm` or `wp` directly, and do not
   trust a tool missing from your own `PATH` as evidence it is absent there —
   `bin/harness doctor` answers that.

3. **Two different programs are called `bin/harness`, and this register is full
   of them.** *Runtime* `bin/harness` is a project's generated bash file
   (`sources/common/runtime/bin__harness`, 3810 lines; `cmd_doctor` at :3596,
   `cmd_mutation` at :1522, `cmd_counterfactual` at :1866, `_coverage_driver` at
   :1431). *Generator* `bin/harness` is `harness/bin/harness`, five lines over
   `python3 -m harness`; its `cmd_doctor` is `harness/cli.py:308` and is a
   different program that shares the invocation string. When a task says
   `bin/harness doctor`, check which one its line reference points into.

4. **A container crossing costs 0.8–1.3 s, and the number is not a constant.**
   An isolated `ddev exec -- true` is 1.31 s; sixteen probe calls issued back to
   back average 0.8 s each. **Never multiply a call count by a single per-call
   figure** — the audit did that once and produced a column that did not close
   against its own wall clocks. Measure, or count calls; do not derive one from
   the other.

5. **`php8.4-pcov` is not installed, and installing it is a decision, not a
   speedup.** It is 2.75× on every coverage run, and `_coverage_driver`
   (`bin__harness:1431`) prefers pcov the moment it exists — so a single apt
   line **changes what the counterfactual gate sees without a line of harness
   code changing**. It was installed during the audit, silently became the active
   driver, and was removed again for that reason. See §7 Q2.

---

## 2. Read first

| what | why |
|---|---|
| `docs/PERFORMANCE-TASKS.md` | the register; each task's *Proof obligation* is its acceptance test |
| `docs/PERFORMANCE.md` | the findings, the measurements, and the three recorded **non-findings** so you do not re-measure them |
| `DESIGN.md` §0, §3, §5 | the generator-never-a-dependency rule, the backend, the anti-tautology gates |
| `AGENTS.md` (generator) | ownership classes, the workflow table, the no-new-dependency rule |
| `harness/inspect.py` | `_text_domain_matches_its_use` at :299 — Round 1's 517× target — and the two walks at :1331/:1425 that already prune |
| `sources/common/runtime/bin__harness` | `cmd_doctor` :3596, `_coverage_driver` :1431, `cmd_mutation` :1522, `cmd_counterfactual` :1866, `run`/`run_sh` :190–210, `detect_backend` :86–117 |
| `sources/common/hooks/pre-push` | the budget, its recorded measurements, and the gate order the register's Round 3 reshapes |
| `harness/registry.py` | `default_search_roots()` :120 and the replica walk :102 — Round 4's targets |
| `harness/project.py` | `_git` at :32 and its hot callers at :196/197 |

If you need to locate something the register does not name a line for, ask the
project's code graph before grepping — `bin/harness graft ask "<question>"` from
a project, or `harness/`'s own `.agents/skills/graft/SKILL.md`.

---

## 3. Order

Round 1 first and in full: it is free, it is independent, and it pays for the
sessions that follow.

1. **1.1** (the walk) — biggest single win in the generator, and it pays twice
   because `tests/test_fleet_state.py` runs the same check.
2. **1.2, then 1.4** — 1.4's proof obligation needs 1.2 landed, because it has to
   be measured against a *warm* cache.
3. **1.3** — cheapest task in the register.
4. **Round 2 — stop at Q1 first.** Do **2.2 before 2.1**: 2.2 is pure batching
   with no architectural change, so it validates the approach on the cheapest
   command before 2.1 touches the entry point.
5. **Round 3 — 3.1 before 3.2**, and 3.3 whenever, but read its placement rule.
   This is where the big numbers are and where the gate risk is.
6. **Round 4 last**, and 4.1 only if Q3 says yes. Do **4.5 before 4.4**: a worker
   pool finishes when its longest member does, so 4.4 buys nothing while
   `test_runtime` is the longest module.

---

## 4. Rules that are not negotiable here

- **Sources, never outputs.** `sources/**` and `harness/**` are sources;
  everything under `wp-content/` is generated. Fix the source, run
  `./bin/harness sync`, commit the source and the regenerated trees together.
- **Tests before sources.** A runtime change that `tests/test_runtime.py` does
  not exercise is not done; that suite drives the rendered bash by `source`-ing
  it with its last line removed, and it is how the counterfactual's helpers are
  tested without PHPUnit.
- **No new dependency without an ADR.** `pyproject.toml` has an empty
  `dependencies` list and it stays that way; the runtime is bash with no
  install. Task 4.4's runner must be stdlib for exactly this reason.
- **A decision changes by an ADR *and* an edit to `DESIGN.md`** (ADR 0015). Q1
  and Q2 both need one. A stale count or a command name is a correction and
  needs neither.
- **No `--no-verify`, ever.** If a gate is wrong, the gate's source is the fix,
  in a commit of its own, and the message says the gate was wrong.
- **Measure before and after, and put both numbers in the commit message.**
- **One concern per commit**, message in the house voice: what was wrong, what
  the evidence was, what changed, what was measured.
- **The constraint outranks the speedup.** No task may make the harness faster
  by asking a checker about *less*. If a change looks like a win because a gate
  stopped looking at something, it is a regression — say so and stop.

---

## 5. How one task actually gets done

1. **Baseline first, before changing anything:**
   `python3 -m unittest discover -s tests -t .` and `./bin/harness sync --check`.
   Both run in `.githooks/pre-commit`; green, or the commit does not happen. Note
   what that implies: **every generator commit needs a full sync first**, so the
   projects are dirty while you work and the sync is the last thing before the
   commit.
2. **Measure the thing you are about to change, before you change it**, and put
   the number in the commit message. For Round 3 that is the two coverage passes
   timed on a real project — `updatronix-pro` is minutes, not seconds, so start
   it with `run_in_background` and write the code while it runs.
3. **Change the source, add the test, run the suite, sync, commit.** Several
   tasks may touch one file; when you want a commit per task, build the
   intermediates with a script rather than by hand and check the cut with
   `python3 -m unittest` — a tuple and the docstring that counts it have to move
   together.
4. **Prove the dangerous paths with a real probe, on a real project.** The audit
   already ran two and both are worth reusing:
   - *cache invalidation*: warm the cache, edit an analysed file so a new
     executable line appears, re-run, and require the report to move (743 → 744
     covered lines, with the line numbers following the insertion). "Cold and
     warm agree" on an unchanged tree proves nothing.
   - *report identity*: run both coverage passes and compare them the way the
     harness reads them — the awks in `_covered_lines` and `_covering_tests`,
     not a file diff. `A=165 B=165, covering-test map identical: True` is what
     the answer looks like.
5. **Probe only in the projects' `.cache/`** (gitignored, and invisible to
   `git status` — use `git status --porcelain --ignored` to see it) and in the
   container's `/tmp`. Keep every scratch file out of the repository, and clean
   up before you finish: a leftover in `.cache/` is invisible, not harmless.
6. **Report the measurement, then move on.**

---

## 6. Traps that cost time, with the mechanism

- **A timing is not a measurement until the work is proved to have happened.**
  The audit's first OPcache reading was 2497 ms → 285 ms — an 8.8× "win" that was
  `Fatal Error: opcache.file_cache_only is set without a proper setting of
  opcache.file_cache`, exit code 254, the suite never run. **Every PHPUnit timing
  in this area must be checked against `OK (N tests)` and its exit code.** Two
  rules came out of it: verify the work ran, and distrust any speedup larger than
  the work being removed.
- **`cProfile` distorts the ratio it is used to compute.** It charges overhead to
  every Python call, so a check that is pure Python reads at 92% of `doctor`
  while its uninstrumented share is 56% — the rest of `doctor` is subprocess
  waits the profiler does not inflate. Use the profile to *name* the hot
  function, then A/B it for the seconds and the share.
- **The container's `/tmp` is not the host's.** A `--log-junit=` or
  `--coverage-xml=` path outside the project is written inside the container and
  invisible to you. Keep such paths project-relative (`.cache/…`).
- **A coverage-cache directory must live *outside* the directory the gate
  deletes.** Both `cmd_mutation` (:1618) and `cmd_counterfactual` (:2006) start
  with `rm -rf <coverage_dir>`, so a static cache placed inside it is deleted
  before it can be read.
- **`set -euo pipefail` is on (line 15), which means a red suite aborts more than
  you might expect.** The audit claimed `cmd_mutation` "runs neither the timeout
  nor the exit-status check" — true of the *wrapper*, false of the behaviour: a
  red suite still aborts the command. What mutation genuinely lacks is the
  *diagnosis* (PHPUnit's 124 told apart from a failing assertion) and any bound
  on a stuck process. Read the guard before you describe it.
- **The contract is the exit status, not the output.** `pre-push` reads
  `|| status=1`; the runtime treats exit-code and stdout/stderr separation as
  load-bearing (`bin__harness:146–161`). A change that leaves the output
  byte-identical and the exit status different is not verified. Prove: identical
  exit status, identical stdout/stderr *split*, and an argv round-trip for an
  argument containing spaces and quotes.
- **Sharing a coverage pass introduces a race that does not exist today.** The
  two gates write to *separate* directories right now; a manual
  `bin/harness mutation` during a pre-push, two pushes, or a run killed
  mid-write (SIGKILL, or the 600 s `HARNESS_COVERAGE_TIMEOUT`) leaving a
  truncated XML that the second gate reads as a complete but *partial* map means
  fewer covered lines and a silent pass. Write-then-rename plus a validity
  marker, and probe it by killing a pass mid-write.
- **`mutation` pays for a full coverage pass before it knows the diff is empty.**
  Measured: 23.5 s, 12 crossings, on a clean tree, for a push that touches no
  PHP. `counterfactual` reads the diff first and returns early (:1916). That is
  task 3.3 — and its placement is the whole task, see the register.
- **The `updatronix-pro` coverage pass costs 66.1 s and a push pays it twice.**
  The two passes produce identical reports (`A=165 B=165`), and the cache is
  worth only ~6–9 s there because that project's cost is *executing* 148 tests,
  not analysing them. Do not carry `updatronix`'s 2.66× across to it.
- **Three things that look like wins and are not.** Measured and recorded so you
  do not re-measure them: eCryptfs (2.7% on stat+open over 3000 files — the
  encrypted home is not the cost), DDEV's instrumentation opt-out (noise across
  two rounds and 10-call samples), and `WP_TESTS_SKIP_INSTALL` (inside the
  variance on 64 integration tests). A fourth: a classmap-authoritative
  autoloader, ~9% even on an artificial load-every-class benchmark.
- **The thread-sizing input is wrong and correcting it may buy nothing.**
  `nproc` returns 8 on this 4-physical-core part. PHPStan's equivalent change was
  tested across three interleaved rounds and came back **noise** (3841/2896,
  3015/3755, 3247/3396). Task 4.6 is a measurement task, not a win.

---

## 7. Where to stop and ask

The register's §6 carries four questions with recommendations. Each is the
owner's, not yours, and each gates work:

- **Q1 — the single-crossing architecture (2.1).** Ask before Round 2's second
  task; do 2.2 regardless, it needs no decision.
- **Q2 — installing `php8.4-pcov`.** Ask before touching the image. The answer
  may be no, and "no" is a legitimate outcome: the drivers disagree reproducibly
  on 7 of 743 covered lines (`break;`, `continue;`, final statements), and a line
  that leaves the covered set is a line no substitution is ever tried on.
- **Q3 — caching a gate's *verdict*** (4.1). Ask before Round 4. A cached PASS
  replaces a run, and no key can name flakiness, a shared resource or a machine
  under load.
- **Q4 — the push budget.** Ask after Round 3, with the re-measurement in hand.

Also stop and ask for: **pushing**, **rewriting history**, **untracking files**,
**a change to the toolchain floor**, and **anything that would alter a project's
runtime behaviour rather than its toolchain**. Bring the measurement and the
options, not a preference.

And if a task's proof obligation passes on the *untouched* tree, the task is
either already done or the register is wrong. Say which; do not invent a failing
case to justify the work.

---

## 8. When you are done

Report, in the register's task order:

- **per task**: what changed, where, and the command that proves it. If a task
  was not done, say so and why.
- **every measurement**, before and after, each in the commit message that made
  the change — and say plainly which of your numbers are measured and which are
  projected.
- **anything you found that the register does not contain.** The audit that wrote
  it produced several such findings (a pre-commit hook that ran a full suite where
  the budget wanted a fast one; a `mutation` early-exit that is safer than its own
  proof obligation; a summary-table row that a review caught as two rows merged by
  a `||`). Carry yours the same way.
- **`git log --oneline`** for the generator, and each touched project's branch by
  name: clean or dirty, how many commits ahead of its remote.
- **what you did not do, and why** — a task you left, a route you did not take, a
  decision you escalated instead of taking.

---

## 9. The one-paragraph version

Two costs dominate, and they dominate opposite halves of the problem. A container
crossing costs 0.8–1.3 s and the *small* commands pay it many times over
(`doctor`: 16 crossings, 25.2 s). Work repeated inside the container costs far
more on the *big* ones (`updatronix-pro` pays for the same coverage report
twice: 66.1 s + 60.4 s). Round 1 fixes the generator for free, Round 2 removes
the crossings, Round 3 removes the repetition, Round 4 adds the caches that are
left. Nothing touches what a gate checks — only how often the harness crosses a
boundary, how many filesystem entries it reads, and how many times it computes a
report it already has.
