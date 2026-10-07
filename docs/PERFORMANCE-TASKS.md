# Performance — the work register

Companion to `docs/PERFORMANCE.md`, which holds the measurements, the findings
and the reasoning. **This file is the work order: what to change, in what order,
and what has to be true before each change is called done.** Where this register
disagrees with `PERFORMANCE.md`, the findings file wins and this is the bug.

Read first: `PERFORMANCE.md` (all of it), `DESIGN.md` §0 and §5, `AGENTS.md`
(ownership classes, the workflow table), and `docs/TOOLCHAIN.md`.

**Every line reference below is a reading of the file it names as that file
stood on 2026-10-07, at the generator's commit `1c1347e`, and nothing rebases
them.** To place one against the file as it is now, ask the
file: `grep -n '^cmd_counterfactual()' sources/common/runtime/bin__harness` is
where that function is today, and the name of the function a reference sits in
is stable even when the number is not. This is the same rule
`docs/GATES-TASKS.md` carries, for the same reason.

**The constraint that governs every task below.** No task may weaken a gate. A
change that makes the harness faster by asking a checker about *less* is a
regression with a speedup attached, and it will be rejected on that ground
alone. Every task therefore carries a **proof obligation** — the check that has
to pass, not a benchmark that has to improve. A task without one is not ready to
start.

---

## 0 · The question

Full harness runs are slow on the machine the fleet actually runs on — an
i5-8250U, 4 physical cores, 15.5 GiB (the target hardware, not a proxy for it).
A push can cost 317 s in `updatronix-pro`. The register closes when all fourteen
items of `PERFORMANCE.md`'s program have either landed or been answered, and
`PERFORMANCE.md` has been updated to say which.

---

## 1 · What is actually slow

Two costs, and they dominate opposite halves of the problem:

| | cost | where it bites |
|---|---|---|
| **The container crossing** | 0.8–1.3 s per `ddev exec`, of which ~74% is DDEV's own Go runtime scheduling | the *small* commands — `doctor` (16 crossings), `env`, `test` |
| **Work repeated inside the container** | one coverage pass on `updatronix-pro` is 66.1 s, and a push pays it **twice** | the *big* ones — `mutation`, `counterfactual`, pre-push |

A program that fixed only one of the two would be optimising the fleet's easy
half. Both are in scope.

---

## 2 · Round 1 — free wins (no behaviour change)

Each is independent; any can ship alone. **One ordering holds inside this
round:** 1.4's proof obligation has to be measured against a *warm* cache, so it
needs 1.2 landed first. 1.1, 1.2 and 1.3 have no dependency on each other.

- [x] **1.1 · Prune the walk in `inspect._text_domain_matches_its_use`.**
  `inspect.py:306` does `project.root.rglob("*.php")` and then discards
  `vendor/`/`node_modules/`/`build`/`.cache` *after* walking them. `basecoat` has
  6441 `.php` files and 9 are the project's; 4760 of the rest are in `vendor/`.
  Replace with `os.walk` pruning `dirnames[:]`.
  **The skip set is the four names filtered today — `vendor`, `node_modules`,
  `build`, `.cache`** (`inspect.py:308`). Do **not** copy `_scss_sources`
  (`inspect.py:1331`) or the front-end walk (`inspect.py:1425`) wholesale: each
  carries a *different, larger* skip set (`_SCSS_SKIP_DIRS` adds tests, dist,
  release, graft; `_INSTRUCTION_SKIP_DIRS` adds `.reasonix`, `artifacts`), and
  widening this check's set would stop it reporting on directories it reports on
  today.
  **Worth: 517× on that check (360–765× across the fleet); generator `doctor`
  39.0 s → ~17 s; the unittest suite loses ~26 s.**
  *Proof obligation:* the fleet A/B with identical findings is necessary and
  **not sufficient** — also run the A/B on a tree containing a symlinked
  directory and an unreadable one, since the residual difference between
  filtering by path component and pruning by directory name is traversal-level.

- [x] **1.2 · `--cache` on all three PHPCS entry points.**
  `cmd_lint_wpcs` (`bin__harness:484`), `cmd_lint` (496) and `cmd_lint_files`
  (534). PHPCS accepts `--cache=<file>`; its key already includes the content of
  the used rulesets, the PHP version and the loaded extensions. Put the file in
  `.cache/` (gitignored in every project, and excluded from the archive). **Worth:
  cold ~17–20 s → warm 1.8–2.4 s.**
  *Proof obligation, two parts:* **(a)** do **not** prove it by asserting a warm
  run reports the same violations as a cold one — per-file replay on `md5_file` +
  permissions makes that true by construction and it tests nothing. Edit a file
  so a *new* violation appears, re-run warm, and require the new violation to be
  reported. **(b)** the claim that a ruleset edit invalidates the cache rests on
  reading `Util/Cache.php`, which is an external file an upgrade can change;
  pin it by editing the ruleset and requiring the new ruleset's violations to
  appear too.

- [x] **1.3 · Memoise `_git` in `project.py` and `registry.py`.**
  The suite spawns 1118 `subprocess.run` + 1119 `Popen`; 1002 of them are `git`,
  and 424 come from `project.py:196/197` (`remote get-url origin`,
  `rev-parse --short HEAD`) called per project per generator command.
  *Proof obligation:* count the spawned processes before and after — "two calls
  in one run agree" is already true **without** memoisation and proves nothing.
  Require the spawn count to drop, and that a failure (`""`) is cached as `""`
  rather than retried in a loop.

- [x] **1.4 · `--parallel` on the three PHPCS entry points.**
  **Worth: 16.6 s → 8.7 s (1.9×) cold.**
  *Proof obligation, two parts:* **(a)** violations identical as a set and exit
  codes identical, at both `--parallel=4` and the entry point's existing
  invocation — this is a flag on a checker, so equivalence is the whole risk;
  **(b)** measure it against a **warm** cache (so: after 1.2) before claiming it
  stacks — a warm PHPCS is already 1.8–2.4 s, so the two likely do not multiply,
  and the register should say which one carries the win.

---

## 3 · Round 2 — the architecture (the crossing)

**This round needs a decision before it starts — see §6 Q1.** An ADR is required
either way, because `DESIGN.md` §3 and ADR 0014 both describe the backend as
resolved by the runtime.

- [x] **2.1 · One crossing per command.**
  `detect_backend` already has the branch (`bin__harness:99`): with
  `IS_DDEV_PROJECT` set it returns `host` and every `run` becomes a direct
  `exec`. It was written so a composer script calling back into the runtime would
  not nest a second `ddev exec` — and the composer merge does exactly that
  (`sources/common/merge/composer.scripts.plugin.json` maps `test` to
  `bash bin/harness test`), which `tests/test_runtime.py` covers. So the branch
  is exercised today; what is new is making the *outer* entry point use it.
  Resolve the backend once, then re-invoke the runtime inside the container with
  the argument vector unchanged. **Worth: `doctor` 25.2 s → 6.2 s (4.0×),
  measured.**
  *Proof obligation, three parts:*
  1. Output equality is **not** the contract — the hooks read exit status
     (`pre-push:70–110`) and the runtime treats exit-code and stdout/stderr
     separation as load-bearing (`bin__harness:146–161`). Per command: identical
     exit status, identical stdout/stderr *split*, and an argv round-trip for an
     argument containing spaces and quotes. The four output lines that
     legitimately differ are the mount point (2 lines) and the backend label
     (2 lines); assert nothing else differs.
  2. **Environment propagation.** `HARNESS_MUTATION_BASE` (`bin__harness:449`)
     and the other `HARNESS_*` knobs are read *inside* the runtime. After 2.1
     they would be inherited from the container's environment rather than the
     caller's. Prove each knob still reaches the code that reads it, with an
     explicit test per knob.
  3. A non-zero exit from the inner runtime must still surface as a non-zero
     exit from the outer one.

- [x] **2.2 · Collapse `doctor`'s tool probes into one script.**
  `cmd_doctor` (`bin__harness:3596`). Twelve of its 16 crossings are six tools ×
  (`command -v X` then `X --version`). **Worth: 12.8 s → 2.5 s (5.1×), measured.**
  Subsumed by 2.1 where 2.1 applies; still worth doing for the `local` and
  `host` backends. Do this **before** 2.1 — it is the cheapest command on which
  to validate the approach.
  *Proof obligation:* as 2.1, plus a `MISS` tool must still print `MISS` rather
  than an empty line.

---

## 4 · Round 3 — the work, not the crossing

**This is where the big numbers are, and where the gate risk is.** Do 3.1 before
3.2: 3.2's shared location has to survive 3.1's cache directory placement.

- [x] **3.1 · `--coverage-cache` on both gates' coverage pass.**
  Add `--coverage-cache=.cache/coverage-static` to the coverage invocation in
  `cmd_mutation` (`bin__harness:1623`) and `cmd_counterfactual` (2028). The
  directory **must live outside** `.cache/infection-coverage` and
  `.cache/counterfactual-coverage`, because both commands `rm -rf` those first.
  **Worth: 7710 → 2895 ms (2.66×) on `updatronix`; 69.3 → 60.7 s (1.14×) on
  `updatronix-pro`**, whose cost is dominated by executing 148 tests.
  *Proof obligation:* PHPUnit builds the key from the file's **contents**, not
  its mtime (`CachingFileAnalyser::cacheFile`). Do not stop at "cold and warm
  agree" — that is answer-stability, and it passed on an unchanged tree. **Edit
  an analysed file so a new executable line appears, re-run with the cache warm,
  and require the report to move.** A stub fixture under the generator's suite is
  not possible here (the generator suite runs the runtime against fixtures with
  `HARNESS_BACKEND=host` and never invokes PHPUnit — `tests/test_runtime.py`), so
  land it as a documented manual probe in the command's own comment, the way
  `bin__harness:437` already records its "94 substitutable / 12 executed"
  measurement.

- [x] **3.2 · Give the two gates one coverage pass.**
  pre-push runs the suite three times and the coverage pass twice, on the same
  tree, from the same `_tests_config`, through the same driver. On
  `updatronix-pro` that is 66.1 s + 60.4 s for one report. Run it once into a
  shared location; have both read it. **Worth: ~60 s per push in that project —
  the largest single win in the audit, and ~19% of its 317 s push.**
  *Proof obligation — three conditions, any one of which alone makes this a
  regression:*
  1. **The key must be 4.1's full key, including the coverage driver.** The
     report says which lines were covered *and which tests covered them*, so a
     changed test changes the answer; and `_coverage_driver`
     (`bin__harness:1431`) prefers pcov the moment it exists, so a map written
     under xdebug can be read under pcov if the driver is not in the key. Do not
     build a second, shorter key here — reuse 4.1's list. *Prove it:* edit a test
     that covers line X, re-run, and require X's covering-test entry to update;
     and flip the driver, and require the cache to miss.
  2. **The shared pass must satisfy the stricter of the two invocations, and be
     proved to.** `cmd_counterfactual` runs under
     `timeout ${HARNESS_COVERAGE_TIMEOUT}` with `</dev/null` and **fails the gate
     on a non-zero exit**, telling PHPUnit's 124 apart from a red suite
     (`bin__harness:2033–2044`). `cmd_mutation` runs the same PHPUnit without that
     wrapper, though `set -euo pipefail` (line 15) still aborts it when the suite
     is red. *Prove it:* with a red suite, and again with a stuck suite, require
     **both** gates to emit the counterfactual's two messages.
  3. **Concurrency and partial writes.** The two gates write to *separate*
     directories today, so sharing **introduces** a race: a manual
     `bin/harness mutation` during a pre-push, two pushes, or a run killed
     mid-write leaving a truncated XML that the second gate reads as a complete
     but *partial* map — fewer covered lines, silent pass. Use write-then-rename
     plus a validity marker the reader checks. *Prove it:* kill a coverage pass
     mid-write (SIGKILL, and separately at the 600 s `HARNESS_COVERAGE_TIMEOUT`),
     then run the second gate against the directory.
  Also: each gate must still work **run alone**, and neither may delete the
  shared location.

- [x] **3.3 · Move `mutation`'s diff check before its coverage pass — but not
  above its own validation.**
  `counterfactual` reads the diff first and returns early (`bin__harness:1916`);
  `mutation` resolves the config, runs the **whole coverage pass** (1623) and
  only then hands the report to Infection, which answers "Could not find any
  modified files". **Worth: 23.5 s measured on a clean tree, on every push that
  touches no PHP.**
  **Placement is the whole task.** Two fail-fast checks sit above today's
  coverage pass — the infection binary (`:1534`) and the missing `<coverage>`
  section (`:1607–1612`) — and each exists so a broken gate config fails loudly.
  Put the diff check **after those, and before the coverage directory at
  `:1617`**. Above them, a push that touches no PHP reports green on a project
  whose gate cannot run at all.
  *Proof obligation:* on a clean tree, the command must exit 0 **and** still fail
  on a project with no infection binary and on one whose PHPUnit config declares
  no `<coverage>` section.
  *Note:* this is safer than it looks — `_code_paths` feeds both the gate's diff
  scope and Infection's `source.directories`, so an empty `_code_paths` diff
  implies Infection would have found nothing. Verify that containment before
  relying on it, then reuse counterfactual's early-exit shape.

---

## 5 · Round 4 — the caches that are left

Lower value, higher blast radius; do them after Rounds 1–3 have paid for
themselves. **4.4 needs 4.5**: a worker pool finishes when its longest member
does, so parallelism buys nothing while `test_runtime` is the longest module.

- [x] **4.1 · Content-addressed gate results in `.cache/`.**
  *Key must include:* the tool and its version; **a hash of the runtime file
  itself** (`sources/common/runtime/bin__harness`) — the gate's *policy* lives in
  it (the MSI floors passed at `:1652–1653`, the diff-scope awk, the
  counterfactual's substitution table), and `HARNESS_VERSION` is a constant
  `0.1.0` (`harness/__init__.py`) so it keys nothing; the PHP version **and
  loaded extensions** (PHPCS keys on both); the config; the analysed sources;
  **the tests**; **the diff base and the changed-line set** (both gates are
  diff-scoped — `bin__harness:1651`, `:1908`); and the coverage driver. A key
  missing any of these is a silently passing gate.
  *Proof obligation:* for each key component, one negative test — change that
  input alone and require a cache miss. A key is only as good as its worst case.
  **And by Q3, this task is blocked until that rule exists in the command
  itself:** a cached PASS replaces a run, and the key can name every input the
  *tree* carries but not flakiness, a shared resource, or a machine under load.
  Ship it only with a documented manual invalidation — one command that discards
  the entry — named in the command's own `--help` or its comment header, so a
  suspicious green gate can be re-run for real without reading the source.

- [x] **4.2 · Key the replica scan on the discovered `.git` set *and each one's `HEAD`*.**
  `search_root.glob("**/.git")` (`registry.py:102`) under each root in
  `default_search_roots()` (`registry.py:120`). **The set alone is the wrong
  key**, and so is "root + HEAD": a clone created *below* a root changes no
  cached `HEAD`, and a replica that *moves or advances* keeps a set-only key and
  makes `doctor` reprint a stale `DIVERGED` and a stale commit. The key must hold
  the set **and** each one's `HEAD`, which is what `PERFORMANCE.md`'s item 7 asks
  for.
  **Note what that key costs, and do not book the walk twice.** Enumerating the
  `.git` set *is* the walk this task was priced at ~16 s, and a key holding each
  `HEAD` must still run `registry.py:113`'s `rev-parse`. What a cached pass can
  actually save is the `remote get-url` calls (`registry.py:104`) — so either say
  the win is that, or cache the path→remote map explicitly and price it there.
  *Proof obligation:* cache a scan, **then** (a) clone a replica at the project's
  own `HEAD` under an existing root and require it to appear, **and** (b) move an
  existing replica to a different commit and require the new commit to be
  reported. (a) alone passes while the stale-commit defect is present.

- [x] **4.3 · Persist PHPStan's result cache in `.cache/`.**
  Set `tmpDir` in `sources/php/phpstan.neon`. Its 30.6 s → 4.5 s win is
  **already the default** (it uses the container's `/tmp/phpstan`); this task
  only makes it survive a container rebuild. **Durability, not speed — do not
  book the 30.6 → 4.5 as this task's win.**
  *Proof obligation, two parts:* **(a)** rebuild the container, re-run, and
  require a *warm* run (not a 30 s cold one); **(b)** prove it still
  *invalidates* on the now-longer-lived location — edit an analysed file and
  require the analysis to reflect it, the same probe 1.2(a) uses. "Durable" is
  not "stale-proof", and a `.cache/` entry outlives far more edits than a `/tmp`
  one.

- [x] **4.4 · Unittest parallelism — only with 4.5, and it is a new dependency.**
  **There is no runner to point at.** The suite is run today as
  `python3 -m unittest discover -s tests -t .` (`AGENTS.md`, "Tests"); the survey
  that produced the 43.0 s figure was a bare `ThreadPoolExecutor` over the 15
  module names in `tests/`, driven from a scratch script, and no such file exists
  in `bin/`, `tools/` or `tests/`. So this task's first deliverable is *the
  runner itself* — a stdlib-only script under `tools/` (no new dependency, so no
  ADR) — and its second is wiring `AGENTS.md` to it.
  Four workers ran the suite in 43.0 s against 99.5 s serial, 0 failures.
  `AGENTS.md` forbids a new dependency without an ADR, which is why the runner
  stays stdlib. **Read the caveat first:** 43.0 s is also `test_runtime`'s own
  duration, because a pool finishes when its longest member does. So this task
  buys almost nothing while 4.5 is undone.
  *Proof obligation:* three parts, and the middle one is the one that matters —
  **(a)** each module's output stays attributable and no two modules share a
  temporary path; **(b)** **a deliberately red module still fails the whole
  run** — break one assertion in the longest module and require a non-zero exit
  from the pool, because a parallel runner that swallows a worker's failure is a
  gate that has stopped gating; **(c)** the whole-suite wall clock is measured,
  not inferred from the longest module.

- [x] **4.5 · Shorten `test_runtime` (the real floor).**
  36 s of its 42 s is `select.poll` waiting on spawned processes — the module
  re-sources the 166 KB runtime repeatedly (`tests/test_runtime.py`). Parallelism
  does not help it and the walk fix does not touch it; only spawning less moves
  it. **This is the task that makes 4.4 worth doing.**
  *Proof obligation:* the module's own duration drops, and every structural
  assertion it makes today still runs — fewer spawns must not mean fewer checks.

- [x] **4.6 · Measure, then size, the thread pools.**
  `cmd_mutation` sizes Infection's pool from `nproc`, which returns 8 on this
  4-physical-core part (`bin__harness`, the `threads=` assignment). **This is a
  measurement task, not a win.** PHPStan's equivalent was tested and came back
  noise (4 vs 8 workers across three interleaved rounds), so Infection's may be
  too. *Proof obligation:* run one real mutation sweep at `nproc` and at
  `min(nproc, physical cores)`, and only change the input if the difference
  exceeds the run-to-run variance.

---

## 6 · Open questions — the owner's, not the register's

Each carries a recommendation. Do not start the dependent task on silence.

**Q1 · Is the single-crossing architecture (2.1) approved?**
It changes *how the runtime is entered* — every command would re-enter itself
inside the container. Recommendation: **yes, with 2.2 first.** 2.2 is a pure
batching win with no architectural change, so it validates the approach on the
cheapest command before 2.1 touches the entry point. Needs an ADR either way.

**Q2 · Is installing `php8.4-pcov` a policy decision you want to take?**
It is 2.75× on every coverage run, it is one line in
`sources/site/ddev/web-build/Dockerfile`, and the runtime already prefers pcov
when present (`_coverage_driver`, `bin__harness:1431`) — so **installing it
changes what the counterfactual gate sees without a line of harness code
changing.** Recommendation: **not yet.** The two drivers disagree reproducibly
on 7 of 743 lines (`break;`, `continue;`, final statements), each driver being
self-consistent: xdebug-vs-xdebug identical, pcov-vs-pcov identical,
xdebug-vs-pcov differing. A line that leaves the covered set is a line no
substitution is ever tried on. If it is wanted, the ADR should carry a
fleet-wide characterisation of that delta and an argument that it cannot hide a
survivor — not a benchmark. **If it is ever installed, pin the driver
explicitly** (set `pcov.enabled=0` globally and let `_coverage_driver` turn it on
per run) so the gate's driver is a decision rather than a side effect of an apt
line.

**Q3 · Is caching a gate's *verdict* (4.1) in scope at all?**
4.1 is the one task where a cached PASS replaces a run. Its key can name every
input the tree carries, but a green gate is not only a function of the tree —
flakiness, a shared resource, a time-dependent test and a machine under load are
all inputs the key cannot see. Recommendation: **implement 4.1 last, and only
after 3.1 and 3.2 have shown the key discipline holding on real gates.** If it is
wanted, the register should say how a suspicious pass is invalidated by hand.

**Q4 · What is the budget for a push?**
`pre-push` targets < 360 s and `updatronix-pro` records 317 s. Rounds 1–3 should
take a meaningful bite out of that. Recommendation: **re-measure after Round 3
and set the target from the measurement**, which is what that hook's own header
asks for — it already carries a written history of a budget that drifted because
nobody re-derived it.

---

## 7 · Edge cases the register must not forget

1. **A gate run alone.** `bin/harness mutation` and `bin/harness counterfactual`
   are documented, standalone commands. Any shared cache is an optimisation with
   a fallback, never a dependency.
2. **A killed run.** `HARNESS_COVERAGE_TIMEOUT` defaults to 600 s and the
   counterfactual already journals and locks for exactly this. A new shared
   artifact needs the same treatment: write-then-rename, a validity marker, and
   a reader that refuses a partial file.
3. **A tree with no `vendor/`.** Three parent themes in the fleet walk 58–542
   files and were already fast; the Round 1 win is a range (360–765×), not a
   constant, and a project that vendors nothing gains almost none of it.
4. **A theme, not a plugin.** `_text_domain_matches_its_use` returns `[]` for a
   non-theme (`inspect.py:300`), and a theme has no test layer (ADR 0009) — so
   Round 3's tasks are plugin-only and the register must not assume them
   fleet-wide.
5. **A ruleset or config edit.** Every cache added here must be invalidated by a
   config change, not only by a source change. PHPCS's own scheme is the model.
6. **The two network audits.** `doctor`'s `npm audit` and `composer audit`
   (~6 s of the 25.2 s, and the whole of the 6.2 s in-container run) answer from
   the registry, not from the tree. If anything is ever cached around `doctor`,
   these two must stay uncached or carry a TTL — a cached audit is an advisory
   nobody re-read.

---

## 8 · Session checkpoint

*Filled at the close of the session that landed Rounds 1–4, 2026-10-07.*

**Where it stopped, and what it left.** All fourteen items landed in the
generator (`harness`) in fifteen commits, plus one identical refresh commit in
each of the thirteen projects; every repository clean and pushed. The four
questions are answered in §9. Three things were measured and deliberately **not**
taken, and each is recorded where the code that would change lives rather than
only here: the comment-stripping route for `tests/test_runtime.py` (comments are
55% of the runtime's bytes — 183 976 to 82 542 — and a naive strip eats two `#`
lines inside `_covered_tests`' embedded awk program, which comparing `declare
-f` between the two copies catches immediately; `7aef44b`); `phpcbf` having no
`--parallel`, a fourth entry point this register does not scope; and 4.6's
reproducible killed-vs-timed-out split, which leaves the gate's verdict
identical (`69aa6ac`).

**What a resumption needs to know that is not in the code.** The pre-push budget
is now 270 s, re-derived from a twelve-line measurement, and the hook header
carries both projects' rows with the cache-state caveat beside them. The shared
coverage artifact is keyed on the runtime file, so **any** edit to
`sources/common/runtime/bin__harness` invalidates every project's coverage
artifact and its verdict cache: a probe that edits the generated `bin/harness`
pays a cold coverage pass and reads as a slowdown that is not one. That artefact
cost one reading during this pass (98.94 s against 39 s for the same arm) and it
is written into `69aa6ac` for that reason.

## 9 · Log

**Q1 — yes, with 2.2 first.** 2.2 is a pure batching win with no architectural
change and it landed as `f945d32` before 2.1 touched the entry point. 2.1 needed
an ADR either way: `docs/adr/0031-the-entry-point-re-enters-once.md`, with the
`DESIGN.md` §3 edit.

**Q2 — not yet. The driver stays xdebug.** Round 3 landed without touching the
image, so nothing was blocked by the decision, and the driver's identity was
proved *in the key* without installing anything: the same tree with the driver
reported as `pcov` gave `4c316801…` where `xdebug-on-demand` gave `c193a0e6…`
(`bc42e85`).

**Q3 — yes, 4.1 last, with a manual invalidation.** Landed as `b8332d7` after
3.1 and 3.2 had shown the key discipline holding on real gates. The invalidation
is `rm -rf .cache/gate-results`; it is in the command's own help and in the
comment header, and a replay says out loud that it is one.

**Q4 — re-measured at the twelve-line reference; the target is 270 s.**
`updatronix-pro` 317 s → **206.2 s** and `updatronix` 108 s → **64.9 s**,
measured stage by stage in the hook's own order (`20349d6`).

**The measurements, task by task.** Each is in its commit message as well; every
figure here is measured, none projected.

| task | before | after |
|---|---|---|
| 1.1 the fleet's text-domain walk | 20.755 s | 0.140 s |
| 1.1 generator `doctor --no-replicas` | 23.2 s | 2.97 s |
| 1.2 `lint:wpcs`, updatronix, PHPCS | 23.25 s | 0.671 s |
| 1.3 `git` spawns across the suite | 1021 | 812 |
| 1.4 `lint:wpcs` cold, PHPCS | 23.25 s | 10.4 s |
| 2.2 `doctor` crossings | 16 | 5 |
| 2.1 `doctor` crossings / wall | 16 / ~26 s | 2 / 8.9 s |
| 3.1 PHPUnit's static half, updatronix | 2.669 s | 0.749 s |
| 3.2 `counterfactual`, cold against reused | 8.97 s | 5.55 s |
| 3.3 `mutation`, clean tree | 11.89 s | 1.66 s |
| 4.5 `tests.test_runtime` | 39.6 s | 25.6 s |
| 4.4 the whole suite | 45.2 s | 31.6 s |
| 4.3 `lint` once a rebuild's `/tmp` is gone | 28.92 s | 5.39 s |
| 4.1 `mutation`, second run on the same tree | 5.20 s | 1.75 s |
| Q4 the twelve-line push, `updatronix-pro` | 317 s | 206.2 s |

**Two of the register's own numbers came in differently and are corrected
here.** 1.1's 517× is the most favourable of its own range — the fleet-total
ratio measured is **148×** (20.755 s → 0.140 s over the nine themes). And 1.2's
"cold ~17–20 s → warm 1.8–2.4 s" is a different project's range: `updatronix`'s
cold PHPCS is 23.25 s.

## 10 · Feedback

**Ten things the register does not contain**, each found while working it and
each recorded where it belongs rather than here alone:

1. **`git commit -- <pathspec>` breaks the pre-commit hook.** A partial commit
   exports a temporary `GIT_INDEX_FILE`, so a fleet-wide check reads the
   *generator's* index against other repositories' `.gitignore` — 59 phantom
   findings on `zenpress`. The first 1.2 commit was rejected this way.
2. **`sync --project` rewrites the owned `.config/phpcs.xml`**, so a ruleset
   probe has to be sequenced *after* the sync; one was silently reverted
   mid-probe.
3. **The fleet reports zero `text-domain` findings today**, so 1.1's fleet A/B
   is empty-vs-empty. The synthetic tree — `vendor/`, a symlink, an unreadable
   directory — carries the traversal-level equivalence.
4. **A key missing an input, caught by a test:** the coverage key first hashed
   `_code_paths` and the tests but not the directories the config's `<include>`
   names, so a source directory outside `_code_paths` would not re-key and the
   second gate would read a report from before the edit.
5. **`$(...)` captured a whole PHPUnit report into a path.** `_gate_coverage`
   returned its directory on stdout, so Infection was handed a `--coverage`
   value beginning with the report and answered "Could not find the index.xml
   file".
6. **`_git`'s memo reproduced the stale-commit defect inside the cache built to
   close it** — the second scan read the first one's HEADs, `050e74c` against
   `2ec91fd`.
7. **PHPStan resolves `tmpDir` from the config file's directory**, not the
   project root: `.cache/phpstan` created `.config/.cache/phpstan`, inside the
   tracked directory a cache must not land in.
8. **8 threads turns killed mutants into timed-out ones** — 10 killed and 31
   timed out against 24–25 and 16, twice each, on the same 41 mutations — with
   an unchanged MSI and exit status.
9. **Editing the generated `bin/harness` invalidates the artifact you are about
   to measure**, because the shared coverage key hashes the runtime file.
10. **`--parallel` and `--cache` do not multiply.** 1.4's 1.9× was measured
    against a *cold* PHPCS; warm, the same pair is 671 ms and 741 ms, so 1.2
    carries the warm win and 1.4 the cold one.

---

## Notes on this register

- **Every number above is measured, and `PERFORMANCE.md` says by what.** That
  file records its own retractions — a `Fatal Error` that read as an 8.8× win on
  OPcache, a PHPStan cache result that was noise, an "eight of them" that was
  twelve — because a register that cannot report its failed measurements is a
  register nobody can calibrate.
- **The three non-findings are recorded so they are not re-measured**: eCryptfs
  (2.7% on stat+open), DDEV's instrumentation opt-out (noise across two rounds),
  and `WP_TESTS_SKIP_INSTALL` (inside the variance on 64 integration tests).
- **What is deliberately absent.** No task touches *what* a gate checks. The
  whole register is about how often the harness crosses a boundary, how many
  filesystem entries it reads, and how many times it computes a report it
  already has.
- **Two files are called `bin/harness`.** Every bare `bin/harness` above is the
  **runtime** (a project's generated `bin/harness`, rendered from
  `sources/common/runtime/bin__harness`); `cmd_doctor` at `:3596` is its bash
  function. `harness/cli.py:308` is the **generator's** doctor, a different
  program that shares the invocation string and is the one 4.2's ~16 s belongs
  to.
