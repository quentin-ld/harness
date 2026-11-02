# Performance

Where the harness's seconds actually go, measured on the machine the fleet has
to stay fast on, and the order to take them back in.

Read `DESIGN.md` for what the harness is; this file is about what it costs.

---

## The one sentence

**The harness pays a toll of roughly a second every time it crosses into a
container, and it crosses constantly — 16 times for `doctor`, 15 for
`counterfactual`, 3 for `lint` — while the container work being wrapped takes
about 10 ms.**

Everything below is that sentence, measured.

**The toll is not a fixed number, and an earlier draft's "fixed ~1.3 s" was
refuted by this document's own tables.** Two measurements bound it: an isolated
`ddev exec -- true` costs **1.31 s**, while 16 probe calls issued back to back
averaged **0.8 s** each (12.8 s for the batch, below). So the per-call cost is a
range of **0.8–1.3 s**, and multiplying a call count by one figure from that
range produces arithmetic that does not close against the wall clocks —
`counterfactual`'s 15 calls fit inside a 12.9 s command because several overlap
test runs, `env`'s one call *is* its runtime, and `doctor`'s 16 calls are 25.2 s
only because ~6 s of that is the two network-bound audits rather than crossings.
**The call count is the reliable figure; the per-call cost is a range.**

---

## Method

All figures are wall-clock on this machine, which is the low-end target itself
rather than a proxy for it:

| | |
|---|---|
| CPU | Intel i5-8250U, 4 cores / 8 threads, 1.6 GHz base, 15 W |
| RAM | 15.5 GiB (15883 MiB) |
| Runtime | DDEV, containers running, `ddev-harness-web` up |
| Project | `updatronix` unless a row says otherwise |
| Cache state | stated per measurement; cold means the stage's own cache was removed first |

Measured serially, with nothing else running, so the numbers are not competing
for the CPU. Where a figure was taken under load it says so.

---

## Finding 1 — the container crossing is the entire runtime cost

`_ddev_exec` shells out to the `ddev` CLI once per backend call. What that costs:

| path | per call |
|---|---|
| `ddev exec -q --raw -- true` | **1.31 s** |
| `docker exec … true` (same container, same no-op) | 0.119 s |

The 11× gap is not the container. `strace -c` on one `ddev exec -- true`:

```
73.97%  1.567791s   2514 calls   futex
 8.72%  0.184927s    413 calls   epoll_pwait
 8.53%  0.180816s   1779 calls   nanosleep
```

Three quarters of the time is `futex` — DDEV's Go runtime scheduling its own
goroutines. `ddev --version` alone costs 0.238 s; `ddev describe -j` costs
1.79 s. The CLI is doing real work before the container is even asked, and the
container work is a rounding error beside it.

### What that adds up to

| command | ddev calls | wall clock |
|---|---|---|
| `bin/harness env` | 1 | 1.0 s |
| `bin/harness doctor` | 16 | **25.2 s** |
| `bin/harness lint` | 3 | 49.7 s |
| `bin/harness graft check` | 3 | 10.7 s |
| `bin/harness test` | 3 | 4.7 s |
| `bin/harness counterfactual` | 15 | 12.9 s |
| `bin/harness pot` | 6 | 11.2 s |

The earlier draft carried a fourth column, "crossings as a share", and it was
the arithmetic that did not survive review — it reported `counterfactual` as
~19 s of crossings inside a 12.9 s command and `env` as "~100%" beside a 1.0 s
wall, mixing seconds with a percentage. Call counts and wall clocks are the two
figures that are actually measured.

**Every `bin/harness` in that table is the *runtime*** — the generated bash file
in a project (`sources/common/runtime/bin__harness`, `cmd_doctor` at line 3596),
which speaks to the container. The *generator* has a command of the same name
that shares the string `bin/harness` and is a different program entirely
(`harness/cli.py`, `cmd_doctor` at line 308); it is what Finding 6 and the
summary's "generator" row time. The first draft used the same invocation string
for both and gave a reader no way to tell which doctor a projection applied to.
Throughout this document: **runtime `bin/harness doctor`** when run from a
project, **generator `harness doctor`** when run from the generator checkout.

`doctor` is 16 calls because of how it is written, not because it needs 16.
**Twelve** of them are six tools × two crossings each — `command -v X` followed
by `X --version` — two crossings to learn one fact about one tool. The remaining
four are the backend probe, `graft --version`, and the two audits (`npm audit`,
`composer audit`). (An earlier draft said "eight", which reconciles with neither
the tool count nor the loop at `cmd_doctor`, line 3596.)

### The same 16 facts, batched

The identical work, sent as one script into one `docker exec`:

| | |
|---|---|
| 16 separate `ddev exec` calls (today) | **12.8 s** |
| the same work in one container invocation | **2.5 s** |

**5.1× — and nothing about what is checked changes.** This is not an
optimisation of the checks; it is the removal of the wrapper they are wrapped
in.

---

## Finding 2 — the runtime already knows how to do this, and nothing calls it

`detect_backend` has a branch for "already inside the web container"
(`bin__harness` line 99; the comment above it starts at 92): when
`IS_DDEV_PROJECT` is set it returns `host`, and every `run` becomes a direct
`exec` with no `ddev` in the path.

This was written so that a composer script calling back into the runtime would
not nest a second `ddev exec`. It is also the fastest way to run the harness.
Measured on the same project, same command:

| `bin/harness doctor` | wall |
|---|---|
| as invoked today (host → `ddev exec` per step) | **25.2 s** |
| the same runtime, run inside the container | **6.2 s** |

**4.0×, with identical findings.** The two outputs differ on **four lines in
three hunks**, and every one of them is a fact about *where* the runtime is
running rather than about what it found:

```
2,3c2,3
< root        /home/quentin/_DDEV/_harness/wp-content/plugins/updatronix
< wp root     /home/quentin/_DDEV/_harness
---
> root        /var/www/html/wp-content/plugins/updatronix
> wp root     /var/www/html
5c5
< backend     ddev
---
> backend     host
10c10
< ==> tools in the 'ddev' backend
---
> ==> tools in the 'host' backend
```

The tool versions, the graft index and version, the manifest, the hook wiring and
both audits are byte-identical. (An earlier draft said "two lines"; the mount
point shows up twice as well, so the honest figure is four.)

The 16 crossings collapse to one, and the 15 remaining steps become ordinary
`exec` calls at ~10 ms each — **except the two audits**, which are network-bound
and accounted for 4.0 s (`npm audit`) and 2.0 s (`composer audit`) on their own.
So of `doctor`'s 6.2 s inside the container, roughly 6 s is those two calls and
the rest is rounding error.

### Why this is the important one

It is not a rewrite, and it is not a new mechanism. It is a call site that
already exists, is already tested (`test_already_being_inside_the_container_is_detected`),
and already has the semantics right. The work is making the *outer* entry point
use it:

- resolve the backend once, as now;
- if the backend is a container, re-invoke the runtime inside it, once, with the
  argument vector unchanged;
- keep the host path as the fallback it already is.

The same change reaches every gate at once, because they all go through `run`
and `run_sh`.

---

## Finding 3 — the generator's cost is one unpruned filesystem walk

`cProfile`, generator `doctor` over 13 projects:

```
ncalls  tottime  cumtime  function
    13    0.547   44.757  inspect.py:299(_text_domain_matches_its_use)
 50860    1.166   23.925  pathlib.py:663(relative_to)
 50133    0.058   18.225  pathlib.py:1099(rglob)
```

**44.8 s of 48.5 s — 92% of the profiled run — is one check.** It is this:

```python
for php in project.root.rglob("*.php"):
    parts = set(php.relative_to(project.root).parts)
    if parts & {"vendor", "node_modules", "build", ".cache"}:
        continue
```

It walks the whole tree and then discards what it walked. `basecoat` has 6441
`.php` files and 9 of them are the project's. 4760 of the remaining 6432 are
in `vendor/`, which is excluded *after* being traversed. The check reads every
one of those 6441 paths, builds a set, and throws it away.

That 44.8 s is the **profiled** cost and it is inflated. `cProfile` charges
overhead to each of 31 million Python calls, and the check is almost entirely
Python calls, while the rest of `doctor` is subprocess waits that the profiler
does not inflate. **So the profile overstates this check's share too**: the
uninstrumented A/B below measures the same check at 22.0 s against a 39.0 s
`doctor`, which is **56%**, not 92%. The profile's job was to name the function
holding the cost, and it did that; the share is the A/B's, and an earlier draft
claimed the profiler preserved the ratio when the ratio is exactly what it
distorts.

### The fix is to prune during the walk, not after it

| | fleet total, 13 projects |
|---|---|
| current (`rglob`, filter afterwards) | **21.6 – 30.6 s** |
| pruned (`os.walk`, `dirnames[:]` filtered) | **0.04 – 0.06 s** |

**517× (22.0 s → 0.04 s in the A/B run), with `identical output: True`** — same
findings, same order, checked by comparing the two lists rather than by
asserting the fix works.

Two qualifications the review forced onto that number, and they belong next to
it rather than in a footnote:

- **517× is the most favourable of a range, not a constant.** The same
  paragraph's survey of the fleet gives 21.6–30.6 s before and 0.04–0.06 s
  after, which is 360×–765× (and the quoted pair itself implies ~550×, not 517×
  — the decimal is truncated). A project with no `vendor/` barely moves at all:
  the parent themes this fleet carries for reference (`generatepress`, `homey`,
  `twentytwentyfour`) walk 58–542 files and were already fast. Note the check
  returns `[]` for a non-theme, so a *plugin* row would walk nothing — the
  survey's slow rows are all themes.
- **`identical output: True` is a statement about this fleet's current tree, not
  a proof of equivalence in general.** The original walks everything and filters
  by *path component*; the fix prunes *directory names* mid-walk. The two SKIP
  sets agree by construction — a component named `vendor`, `node_modules`,
  `build` or `.cache` is excluded either way — so the residual risk is
  traversal-level rather than filter-level: whether a symlinked directory is
  descended into, and what each implementation does at a directory it cannot
  read. (An earlier draft's example — "`vendor` as a file rather than a
  directory" — is impossible: a file cannot contain the `.php` files being
  looked for, and neither version descends into it.) The proof obligation is
  therefore an A/B on a tree containing a symlinked directory and an unreadable
  one.

This is the shape `inspect.py` already uses elsewhere and says why: `_scss_sources`
and the front-end walk both prune during the traversal, with a comment
explaining that `rglob` descends into `node_modules` *"Pruned while walking
rather than filtered afterwards"*. The text-domain check simply never got the
same treatment.

### It is paid twice

`tests/test_fleet_state.py` runs the gate checks over the fleet, so the same
walk is **26.6 s of the 99.5 s unittest suite** — the second-largest module
after `test_runtime`. Fixing the walk fixes the generator and the suite
together.

---

## Finding 4 — the suite spawns ~1118 processes, 1002 of them `git`

`test_runtime` is 42.0 s, and `select.poll` accounts for **35.6 s** of it: the
module is almost entirely waiting on bash subprocesses, each of which re-sources
the 166 KB runtime.

Across the whole suite:

| | |
|---|---|
| `subprocess.run` calls | 1118 |
| `subprocess.Popen` calls | 1119 |
| of which `git` | 1002 |

424 `git` calls (212 pairs) come from one place — `project.py:196/197`, `remote
get-url origin` and `rev-parse --short HEAD` — called once per project per
satellite check, with no memoisation. `inspect.py` adds 125 more.

A `Project` is a frozen dataclass holding facts that do not change during a run.
Re-reading them 424 times is not a correctness measure; it is a missing cache.

---

## Finding 5 — two caches were available and one was already on

### PHPCS: `--cache` exists and is unused

| | |
|---|---|
| cold | **17–20 s** (16.6 s and 19.5 s in two runs) |
| first run with `--cache` (cold cache) | 18.9 s |
| warm runs | **1.8 – 2.4 s** |

**~8× on the most expensive stage `lint` can run with a cache** — and it is a
flag. (PHPStan *cold* is the most expensive single stage at 30.6 s, but it is
already cached by default; PHPCS is the one carrying an unused cache.)

It is also safe to turn on. `Util/Cache.php` builds its key from the loaded file
list *and* the content of the used rulesets:

```php
// Add the content of the used rulesets to the hash so that sniff setting
```

so a changed ruleset cannot be answered from a stale cache. The cache file
belongs in `.cache/`, which every project already ignores.

### PHPStan: already cached, and that is the honest finding

Measured directly, clearing the container's default result cache between runs:

| | |
|---|---|
| cold (cache removed) | **30.6 s** |
| warm (default `/tmp/phpstan`) | **4.5 s** |

So PHPStan is already doing the right thing by default, and the initial
`--tmp-dir` experiment that looked like a 30% win was noise — re-measured, it was
within variance. **No change recommended.** It is recorded because the
first reading was wrong and the second is what the numbers say.

The consequence for `lint` is that its floor is not PHPStan; it is PHPCS's cold
run plus the crossings.

### What this means for `lint`

`lint` is 49.7 s and decomposes as roughly ~17–20 s PHPCS + 30.6 s PHPStan + ~4 s
crossings. Those terms are measured *separately*, so their sum (~52–55 s) runs a
few seconds above the 49.7 s single run — run-to-run variance, not a closed
decomposition. Note
PHPStan's term is the **cold** figure here: its cache key covers the analysed
path set, so a narrower probe does not warm the cache the full `lint` uses.
`--cache` on PHPCS and a warm PHPStan cache address the first two, and Finding 2
addresses the third.

---

## Finding 6 — the replica scan is a third of the generator's `doctor`

This is the **generator** doctor (`harness/cli.py:308`), not the runtime one of
Finding 1. It walks the filesystem looking for second checkouts of the fleet's
repositories; the runtime doctor never does.

| | |
|---|---|
| `harness doctor --no-replicas` | 23.2 s |
| `harness doctor` | 39.0 s |

The ~16 s difference is `default_search_roots()` walking every site directory
under `~/_DDEV` plus `~/Local Sites` (`registry.py:120`), looking for second
checkouts (`search_root.glob("**/.git")`, `registry.py:102`). It is a
legitimate check — it is what reports `DIVERGED` — but it is a whole-filesystem
crawl whose answer changes only when a checkout does.

---

## Finding 7 — the thread-sizing input is wrong, and correcting it changes nothing measurable

`nproc` inside the container returns 8. The CPU has **4 physical cores** with
hyper-threading, on a 15 W part, and the topology is `cpu0–cpu3` = one thread of
each physical core, `cpu4–cpu7` = their siblings.

`cmd_mutation` sizes Infection's thread pool with `run_sh 'nproc'`, so mutation
testing can run 8 CPU-bound PHP processes on 4 physical cores.

**This finding was written wrong the first time, and the correction matters.**
An earlier draft claimed PHPStan does the same and that *8* `php` processes were
observed during an analysis. Re-measured directly, PHPStan's default produced
**4** worker processes, and forcing the count through
`parallel.maximumNumberOfProcesses` between 4 and 8 made no reliable difference
across three interleaved rounds:

| round | workers=4 | workers=8 |
|---|---|---|
| 1 | 3841 ms | 2896 ms |
| 2 | 3015 ms | 3755 ms |
| 3 | 3247 ms | 3396 ms |

The order was alternated so neither count is flattered by cache state. That is
noise, and it is recorded as noise: **on this workload the worker count between
4 and 8 does not matter**, so the `nproc` input is a wrong number that is not
currently costing anything.

What remains is Infection, whose `--threads=nproc` is *not* measured here —
mutation testing takes minutes per run and the audit did not spend them. It is
listed in the program as a measurement to take, not as a win to claim.

Also measured and dismissed, because each looked like a hardware lever:

- **The CPU is not throttled or capped.** `scaling_max_freq` is 3400000,
  `max_perf_pct` is 100, `no_turbo` is 0. Under a sustained 50-second lint it held
  **2298–2402 MHz** — its all-core turbo on a 15 W budget — with brief excursions
  to 2.7–3.0 GHz. The governor reads `powersave`, which on `intel_pstate` is a
  scaling strategy rather than a fixed low clock, and the measurements confirm it
  scales. There is nothing to reclaim here.
- **Memory pressure is real but not the harness's.** The machine carries
  ~1050 MiB in swap with 591 100 pages written over its life, and a peak of
  7869 MiB used during lint. But a whole lint wrote **184 swap pages** — about
  736 KiB at 4 KiB pages. The swap is other software's, and the harness neither causes it nor
  measurably suffers from it on 15.5 GiB.
- **The containers carry no limits at all**: `NanoCpus=0`, `CpuQuota=0`,
  `Memory=0`, empty `CpusetCpus`. Eight containers (3 web, 3 db, router,
  ssh-agent) hold **663 MiB** between them. So a `nproc`-sized pool is free to
  oversubscribe, and equally free to be capped by the harness itself.

---

## Finding 8 — the suite is executed three times per push, and analysed twice

A pre-push runs, in order: `lint`, `graft check`, then `"$SUITE"`, then
`mutation`, then `counterfactual`. Instrumenting the container crossings of that
sequence shows what those last three actually do:

| stage | phpunit invocations | of which coverage passes |
|---|---|---|
| `test` | 1 | 0 |
| `mutation` | 1 | **1** |
| `counterfactual` | 1 (+1 per substitution) | **1** |

So the suite runs three times before a push leaves the machine, and twice of
those three it is run *with coverage instrumentation* — the expensive mode.

**And the two coverage passes compute the same report.** They call the same
`_tests_config`, the same `_coverage_driver`, the same PHPUnit on the same tree.
Read as the harness reads them:

```
covered lines : A=743  B=743
identical     : True
covering-test map identical: True
```

**They are not, however, the same invocation, and the first draft said they
were.** `cmd_counterfactual` runs its pass under
`timeout ${HARNESS_COVERAGE_TIMEOUT}` with stdin detached (`</dev/null`) and
**fails the gate on a non-zero exit**, separating PHPUnit's 124 (stuck) from a
red suite with its own message. `cmd_mutation` runs the same PHPUnit without
that wrapper — no `timeout`, no explicit status capture — though `set -euo
pipefail` (line 15) still aborts the command when the suite is red; what it
lacks is the *diagnosis* (PHPUnit's 124 told apart from a failing assertion) and
any bound on a stuck process. Sharing one pass
therefore has to satisfy the *stricter* of the two contracts — a shared pass that
drops counterfactual's red-suite check would turn a broken tree into a passing
gate, which is precisely the trade this audit must not make.

Measured on the fleet's slowest project, `updatronix-pro`:

| measurement | value |
|---|---|
| one coverage pass, static cache cold | 66.1 s |
| the next coverage pass, static cache warm | 60.4 s |
| the two reports, compared | `A=165 B=165`, `covering-test map identical: True` |

So the **whole** second pass — 60.4 s — is what item 12 removes. The ~6 s between
66.1 and 60.4 is what item 11 (`--coverage-cache`) removes. They are two
different measurements, and the first draft merged them into a single pair of
numbers that then appeared with three different meanings across this document.

One full coverage pass is **~19%** of the 317 s pre-push this project's own hook
header records; the two passes together are ~40%. The win item 12 claims is the
*second* pass, so 19% is the honest share — an earlier draft's "roughly a third"
sat between the two figures and matched neither.

---

## Finding 9 — PHPUnit's `--coverage-cache`: 2.66×, proved equivalent

The coverage run has two halves: statically analysing every file under
`<include>` for executable lines (once per run, every run), and executing the
tests. `--coverage-cache <dir>` makes PHPUnit persist the first half.

| | cold static cache | warm static cache |
|---|---|---|
| `updatronix` (202 tests) | 7710 ms | **2895 ms** |
| `updatronix-pro` (148 tests, separate processes) | 69308 ms | **60719 ms** |

The other run on `updatronix-pro` measured the same pair at 66.1 s and 60.4 s, so this
project's run-to-run variance is ~5% and the cache is worth **6–9 s** there, not
a fixed number. Both runs agree on the direction and the order of magnitude.
Because that project's cost is dominated by *executing* 148 tests under separate
processes, the cache only removes the analysis half — which is why the win is
**2.66×** on `updatronix` (7710 → 2895 ms) and **1.14×** here (69.3 → 60.7 s).

The `updatronix` win is 2.66×; `updatronix-pro`'s is 1.14×, because there the
suite's *execution* dominates and the cache only removes the analysis. The win
is proportional to how much of a project's coverage run is parsing.

**It is safe, and that was checked rather than assumed.** The cache key is built
from the file's *contents*, not its mtime:

```php
$cacheKey = md5(implode("\0", [
    $filename,
    file_get_contents($filename),   // content, not a timestamp
    self::cacheVersion(),           // md5 over php-code-coverage's own source
    $this->useAnnotationsForIgnoringCode,
    $this->ignoreDeprecatedCode,
]));
```

A changed file cannot be answered from a stale entry, and neither can a changed
analyzer. Verified four ways on the real suite — no cache, cache cold, cache
warm, cache warm again — all four report `743` covered lines with an identical
covering-test map.

One implementation constraint: the two commands `rm -rf` their coverage
directory at the start, so the static cache **must live outside it**, e.g.
`.cache/coverage-static`, or it is deleted before it can be read.

---

## Finding 10 — PCOV is 2.75× faster and is *not* a drop-in

The image has no `pcov`, so `_coverage_driver` falls back to loading
`xdebug.so` on demand. `php8.4-pcov` is available from the same apt repo the
image already uses, and installing it is one line in the Dockerfile.

Its speed is real:

| driver | coverage run |
|---|---|
| xdebug (today) | 9979 ms |
| pcov | **3623 ms** |

**But the two drivers do not report the same coverage.** Read as the harness
reads them:

```
covered lines : A=743 (xdebug)   B=736 (pcov)
identical     : False
  only xdebug: break; continue; continue; continue; restore_previous_locale(); …
```

Seven lines, and they are not noise. The control settles it:

| comparison | result |
|---|---|
| xdebug vs xdebug | **identical** (743 = 743) |
| pcov vs pcov | **identical** (736 = 736) |
| xdebug vs pcov | **differ, reproducibly** |

Each driver is deterministic; they disagree with *each other*, on `break;`,
`continue;`, and final statements — the lines Xdebug attributes to a source line
and PCOV does not.

This is not a micro-optimisation detail. `counterfactual`'s entire job is to ask
which lines *the suite executed*, and a driver that reports fewer of them
silently narrows the gate. A line that drops out of the covered set is a line no
substitution is ever tried on.

There is a second trap: because `_coverage_driver` prefers pcov when it is
present, **installing the package flips the gate's semantics without a line of
harness code changing.** It was installed during this audit, it silently became
the active driver, and it was removed again for exactly this reason.

So PCOV is a decision with an ADR and a proof obligation attached — establish
that the seven-line delta cannot hide a survivor on this fleet's code — not a
free 2.75×.

---

## Finding 11 — `mutation` pays for a coverage pass before it knows there is nothing to mutate

`counterfactual` reads the diff first (line 1916) and returns early:

```bash
if [[ -z "$targets" ]]; then
    info "no changed line in ${scope} — nothing to check"
    return 0
fi
```

`mutation` does not. It resolves the config, **runs the full coverage pass**
(line 1623), and only then hands the report to Infection, which replies:

```
[OK] Could not find any modified files in the configured sources for the git
     filter "AM" and the base "17e56a9…"
```

Measured on a clean tree: **23.5 s, 12 container crossings, one complete
coverage pass** — for a push that touches no PHP at all. A docs-only or
CSS-only commit pays it on every push, in every project.

The same early-exit counterfactual already has would remove it.

---

## Finding 12 — what is not a finding, and the one that is

Recorded because each looked like a win and the measurement says otherwise.
A recommendation that cannot report its own failures is not a measurement.

| hypothesis | measured | verdict |
|---|---|---|
| eCryptfs (the project tree is on an encrypted home) slows the container | stat+open over 3000 files: 6825 ms vs 6642 ms on the container's overlay — **2.7%**; pure traversal: 52 ms vs 30 ms — **73% worse but both under 60 ms** | **not the cost** — the relative penalty is real on traversal and immaterial at the scale that matters, because the harness's walks are dominated by per-file opens, where the two filesystems agree |
| DDEV's instrumentation reporting adds per-command latency | 11 962 ms vs 12 301 ms, and 12 164 ms vs 12 062 ms over the same 10 calls, twice | **noise** — the opt-out is free but worth nothing |
| `WP_TESTS_SKIP_INSTALL=1` removes the bootstrap's `install.php` fork | 3036 / 5717 / 5313 ms against 5995 / 5645 ms | **inconclusive** — the flag is real in WP's bootstrap (line 257), the effect on 64 integration tests is inside the variance |
| OPcache `file_cache` for CLI | ~430 ms vs ~600 ms on the unit suite; **no effect** on the coverage run (7679 → 7710 ms) | **marginal** — a few hundred ms, and it does not compose with the coverage win |
| PHPCS `--parallel=4` | 16 577 → **8749 ms**, violations identical as a set, exit codes identical | **real, 1.9×** — see program item 14 |

The OPcache row is the instructive one: it was measured three times, and the
first two readings (**2497 → 285 ms**) were a `Fatal Error` exiting before the
suite ran — a fast number that meant nothing. The corrected figure is the one in
the table. Two rules came out of it: verify the suite *executed* (`OK (202
tests)`) in every timing, and distrust any speedup larger than the work being
removed.

---

## The program

Ordered by ratio of win to risk. Each item states what it changes, what it is
worth, and how it is proved.

### Where the program stands

Closed on 2026-10-07. Thirteen of the fourteen items **landed**; item 10 was
**measured and deliberately not changed**, which is what its own proof obligation
asks for when the difference is inside the variance. The figures beside each are
this machine's, measured after the change; the register
(`docs/PERFORMANCE-TASKS.md`) carries the before/after pair for every one of them
and the fifteen commits that made them.

| # | item | status | after |
|---|---|---|---|
| 1 | prune the walk in `_text_domain_matches_its_use` | landed | 0.140 s for the fleet's walk (was 20.755 s) |
| 2 | `--cache` on the three PHPCS entry points | landed | 0.671 s warm `lint:wpcs` (was 23.25 s) |
| 3 | memoise `_git` | landed | 812 `git` spawns across the suite (was 1021) |
| 4 | one crossing per command | landed | 2 crossings for `doctor` (was 16) |
| 5 | collapse `doctor`'s tool probes into one script | landed | 5 crossings (was 16) |
| 6 | content-addressed gate results | landed | 1.75 s for a replayed `mutation` (was 5.20 s) |
| 7 | replica scan keyed on the `.git` set and each `HEAD` | landed | the `remote get-url` calls only — see below |
| 8 | persist PHPStan's result cache | landed | survives a rebuild; **durability, not speed** |
| 9 | run the unittest modules across workers | landed | 31.6 s for the suite (was 45.2 s) |
| 10 | size Infection's pool from physical cores | **measured, not changed** | 35 s against 33 s — inside the variance |
| 11 | `--coverage-cache` on both gates' coverage passes | landed | 0.749 s warm (was 2.669 s) |
| 12 | give the two gates one coverage pass | landed | 5.55 s reused against 8.97 s cold |
| 13 | move `mutation`'s diff check before its pass | landed | 1.66 s on a clean tree (was 11.89 s) |
| 14 | `--parallel` on all three PHPCS entry points | landed | 10.4 s cold (was 23.25 s) |

**Item 10 is the one closed without a change**, and its own obligation is why:
the two settings differ by less than the run-to-run variance. What they *do*
change is a mutant's classification — 10 killed and 31 timed out at 8 threads
against 24–25 and 16 at 4, reproducibly, on the same 41 mutations — with an
unchanged MSI and exit status. That is recorded at the assignment in
`bin/harness` rather than acted on.

**Item 7's win is smaller than the ~16 s this document priced it at, and the
register says so in its own words.** Enumerating the `.git` set *is* the walk,
and a key that names each `HEAD` still runs the `rev-parse`; what the cache
removes is the `remote get-url` for every candidate that turns out not to be a
replica.

**Two figures here were superseded by the work, and are corrected in the
register rather than in this file**, because this file is the record of what was
measured at the time: 517× is the most favourable end of a range whose fleet-wide
ratio is 148×, and item 2's "cold ~17–20 s" is another project's cold PHPCS
(`updatronix`'s is 23.25 s).

**Q2 remains a decision rather than a task.** `php8.4-pcov` is not installed, so
the coverage driver is still xdebug; the register's §9 carries the answer and
the reasoning, and Finding 10 below carries the seven-line delta that makes it a
decision.

### P0 — free, no behaviour change

| # | change | worth | proof it is safe |
|---|---|---|---|
| 1 | Prune the walk in `_text_domain_matches_its_use` | **517× on that check** (360–765× across the fleet); generator `doctor` 39.0 s → ~17 s; unittest suite −26 s | the fleet A/B with `identical output: True` is **necessary, not sufficient** — see Finding 3's own qualification. Add: an A/B on a tree containing a symlinked directory and an unreadable one, since the residual difference between filtering by path component and pruning by directory name is traversal-level |
| 2 | `--cache=.cache/phpcs.cache` on `cmd_lint`, `cmd_lint_files` **and `cmd_lint_wpcs`** (three entry points, not two) | **~8× on PHPCS** | the cache key includes ruleset content, so a ruleset edit invalidates it. **Do not "prove" this by asserting a warm run reports the same violations as a cold one** — per-file replay on `md5_file` + permissions makes that true by construction and it tests nothing. Test *invalidation* the way item 11 now does: edit a file so a new violation appears, re-run warm, and require the new violation to be reported |
| 3 | Memoise `_git` in `project.py` / `registry.py` | removes ~1000 process spawns | output is per-run constant; assert two calls in one run agree, and that a failure (`""`) is cached as `""` rather than retried |

### P1 — the architecture, and where the real time is

| # | change | worth | proof it is safe |
|---|---|---|---|
| 4 | **One crossing per command.** After resolving the backend, re-invoke the runtime inside the container (the `IS_DDEV_PROJECT` branch that already exists), passing the argument vector through unchanged | `doctor` **25.2 s → 6.2 s, proved, identical findings**; applies to every command that makes more than one call | output equality is **not** the gate's contract — the hooks read **exit status** (`pre-push` lines 70–110), and the runtime treats exit-code and stdout/stderr separation as load-bearing (`bin__harness:146–161`). Prove, per command: identical exit status, identical stdout/stderr *split*, and an argv round-trip through the container for an argument containing spaces and quotes |
| 5 | Collapse `doctor`'s tool probes into a single script | 12.8 s → 2.5 s, proved; subsumed by #4 but worth doing where #4 cannot apply (the `local` and `host` backends) | same obligation as #4, plus: the 16 probe results must be equal as sets, and a `MISS` tool must still print `MISS` rather than an empty line |

Item 4 is the DeepSeek move in this codebase's terms: it does not make the
crossing cheaper, it stops paying for crossings that were never necessary. The
`ddev` CLI is a Go program that spends up to 1.3 s per invocation arranging goroutines
to run a 10 ms command; the fix is not a faster scheduler, it is not invoking it
16 times.

### P2 — caching, once the crossings are gone

| # | change | worth | proof it is safe |
|---|---|---|---|
| 6 | Content-addressed gate results in `.cache/` | turns a re-run over an unchanged tree into a lookup | the key must name **every** input that can change the answer: the tool and its version, the PHP version **and loaded extensions** (PHPCS keys on both), the config, the analysed sources, **the tests**, **the diff base and the changed-line set** — both gates are diff-scoped, so the base is a primary input (`bin__harness:1651`, `:1908`) — and the coverage driver. A key missing any of these is a silently passing gate; see item 12 |
| 7 | Replica scan keyed on the **set of `.git` directories found under each root, plus each one's `HEAD`** | ~16 s off `doctor` when nothing moved | `HEAD` alone is not enough, and neither is "root + HEAD": the scan is `search_root.glob("**/.git")` (`registry.py:102`), so a replica created *below* a root changes no cached `HEAD` anywhere and the cache would suppress exactly the `DIVERGED` case it exists to report. Cache the discovered set, and prove it by cloning a replica at the project's own `HEAD` **under an existing root** and re-running |
| 8 | Persist PHPStan's result cache in `.cache/` rather than the container's `/tmp` | **durability only** — survives a container rebuild. Its 30.6 s → 4.5 s win is already the default behaviour (Finding 5) and is *not* attributable to this item | the cache must be inside `.cache/` (already gitignored) and outside any directory a gate `rm -rf`s, exactly as item 11 requires. Note the cache still invalidates on a PHP-version change and on any analysed-source change — PHPStan keys on both — so "durable" does not mean "stale-proof" |

None of these may weaken a gate: a cache entry is valid only while every input
that could change the answer is inside the key, and a cache miss must always run
the check. PHPCS's own scheme is the model — and note that a *test* file is an
input, which none of the first-draft keys named.

### P3 — parallelism, last and smallest

| # | change | worth | proof it is safe |
|---|---|---|---|
| 9 | Run the unittest modules across `min(nproc, physical cores)` workers | parallel wall time **43.0 s** against 99.5 s serial, **0 failures** — see the caveats | each module's output must stay attributable, and no two modules may share a temporary path. The 43.0 s figure is a parallel *wall clock*, not a sum |
| 10 | Size Infection's pool from physical cores, not `nproc` | unmeasured; fixes a provably wrong input (Finding 7) | measure before claiming: PHPStan's equivalent change was noise, so Infection's may be too |

Item 9 is real but it is the one to be most careful with: the modules were run
in parallel and all passed, which is evidence, not proof.

**Two caveats the review forced, because the first draft's wording was
self-contradicting.** First, `43.0 s` is the *parallel wall time of the whole
suite* — and it is also `test_runtime`'s own duration, because the pool finishes
when its longest module finishes and that module is the longest at 42 s. The
first draft presented both readings and disclaimed one of them, which read as a
contradiction. Both are true and they are the same number for that reason.
Second, that means **item 9 buys almost nothing while `test_runtime` stays
42 s**: the pool cannot finish before its longest member, so the suite's floor is
whatever that module costs. Item 9 is only worth doing *with* work that shortens
`test_runtime` (Finding 4: 1118 subprocess spawns), not instead of it.

### P4 — inside the work, not the crossing

P0–P3 make the harness cross the boundary less. These make it do less *once it
is inside* — and they are worth more than any crossing fix on the big projects.

| # | change | worth | proof it is safe |
|---|---|---|---|
| 11 | `--coverage-cache=.cache/coverage-static` on the coverage invocation of **both** `cmd_mutation` and `cmd_counterfactual`, with the directory outside the one they `rm -rf` | **2.66×** on that stage in `updatronix` (7710 → 2895 ms); the second of a push's two passes falls to ~2.9 s | key is content-addressed (file contents + analyzer hash); verified 4 ways on the real suite — cold/warm/warm-again all report 743 lines and an identical covering-test map |
| 12 | Give the two gates **one** coverage pass: run it once into a shared directory, have `mutation` and `counterfactual` both read it | removes a whole coverage run per push — **60.4 s on `updatronix-pro`**, measured | the two reports were compared **on updatronix-pro itself**, not on the small project: pass 1 66.1 s, pass 2 60.4 s, `A=165 B=165`, `covering-test map identical: True`. See the obligations below |
| 13 | Move `mutation`'s diff check *before* its coverage pass, as `counterfactual` already does | removes 23.5 s from a push that touches no PHP (measured on a clean tree) | identical early-exit logic to the one `cmd_counterfactual` uses at line 1916; the output on a dirty tree cannot change, because Infection's own filter is unchanged |
| 14 | `--parallel=<cores>` on **all three** PHPCS entry points (`cmd_lint`, `cmd_lint_files`, `cmd_lint_wpcs`) | **1.9×** on a cold run: 16.6 s → 8.7 s | violations identical as a set, exit codes identical; the only differing output is the timing line. Note this win **does not stack with item 2** — a warm PHPCS is already 1.8–2.4 s, so measure whether `--parallel` adds anything once the cache is on, rather than multiplying the two |

Item 12 is the single largest win found in this audit, and it is the one that
needs the most care, because it changes what a gate is *allowed to assume*.

The reasoning it rests on is: both gates ask the same question — *which lines
did this suite execute on this tree?* — and today each pays full price to ask it
independently. The identity is not assumed from the small project: it was
re-measured on `updatronix-pro`, the project the win is claimed on, where the two
passes cost 66.1 s and 60.4 s and produced reports that are identical as the
harness reads them (`A=165 B=165`).

What must hold before it ships — the first two of these were **missing from the
first draft**, and the review was right that they are the ones that matter:

- **The key must include the tests, not only the analysed sources.** The coverage
  report says which lines were covered *and which tests covered them*, so a
  changed test file changes the answer. PHPUnit's own content hash (Finding 9)
  covers only the files under `<include>`; a key built from "the file list" in
  the sense of the analysed sources would miss a test edit entirely and let the
  second gate read a map from before that test existed — a substitution never
  tried, a gate passing on a tree it should have flagged. This is the exact
  silent-failure path, and it is closed only by hashing the test tree too.
- **Concurrency and partial writes.** Today the two gates write to *separate*
  directories, so merging them **introduces** a race that does not exist now: a
  manual `bin/harness mutation` during a pre-push, or two pushes, or a run killed
  mid-write by the 600 s `HARNESS_COVERAGE_TIMEOUT` leaving a truncated XML that
  the second gate parses as a complete but *partial* map — fewer covered lines,
  silent pass. The harness is already alive to this class elsewhere (`doctor`
  reports a stale counterfactual journal and lock for exactly this reason), so
  the shared report needs the same treatment: a lock or a
  write-then-rename, and a validity marker the reader checks before trusting it.
- the shared report has to be **invalidated when the tree changes**, or the
  second gate reads facts about code that no longer exists;
- the two gates must keep working when run **alone** (`bin/harness mutation` on
  its own must not depend on `counterfactual` having run). So the shared
  directory is a cache with a fallback to a fresh pass, not a required
  hand-off;
- `mutation` deletes its coverage directory at the start, and `counterfactual`
  deletes its own. A shared location must be deleted by *neither*, or the
  second gate silently loses it.

Item 11 composes with all of this and should land first: it is one flag on an
existing invocation, it is proven equivalent, and it makes every subsequent
coverage pass cheaper whether or not 12 is ever adopted. Its own invalidation was
**tested rather than inferred**: a warm cache re-run after an edit tracked the
edit (743 → 744 covered lines, with the line numbers following the insertion),
and the file was restored to a clean tree afterwards.

---

## The second pass, and what it changed about the first

The first pass (Findings 1–6) treated the container crossing as the enemy and
was right to: 0.8–1.3 s per call, 16 calls where one would do, a 4.0× win proven on
the slowest command.

The second pass started from a different question — *what is the harness doing
inside that boundary when it gets there?* — and found that the crossing is only
half the story on the projects that actually hurt. On `updatronix-pro`, whose
pre-push is 317 s:

| | share |
|---|---|
| the two coverage passes, computing one report twice | ~127 s (66.1 + 60.4) |
| of which recoverable by item 11 (`--coverage-cache`) | ~6 s |
| of which recoverable by item 12 (one shared pass) | **~60 s** |

The crossing fixes matter most for the *small* commands — `doctor`, `env`,
`test` — where most of a 25 s runtime is crossings (16 calls, ~6 s of it
network-bound audits rather than crossings). The in-work fixes matter most
for the *big* ones, where the suite is the runtime and the crossings are
rounding error. A program that only did one of the two would be optimising the
fleet's easy half.

---

## What this adds up to

Two rows carry a measured end-to-end figure (marked *measured*); the rest are arithmetic from the stage
times above, and they are labelled so they are not read as forecasts.

| | now (measured) | projection | basis |
|---|---|---|---|
| `bin/harness doctor` | **25.2 s** | **6.2 s** — *measured* | P1 item 4, run directly |
| `bin/harness lint` | 49.7 s (PHPStan cold); ~26 s warm | ~11 s | ~17–20 s PHPCS + 30.6 s cold PHPStan (4.5 s warm) + ~4 s crossings. The terms are measured *separately* and sum to ~52–55 s against the 49.7 s single run — ~2–5 s of run-to-run variance, not a closed decomposition. With item 2 the PHPCS term falls to ~2 s, giving ~11 s. **Items 2 and 14 do not multiply** — item 14's 1.9× was measured against a *cold* PHPCS, and a warm one is already 1.8–2.4 s, so take the cache first and then measure whether `--parallel` adds anything |
| `bin/harness test` | 4.7 s | 0.8–2.3 s | 3 crossings at the measured 0.8–1.3 s range are 2.4–3.9 s of the 4.7 s, leaving ~0.8–2.3 s of real work; only the crossings are removable |
| `bin/harness mutation` | 23.5 s on an **empty diff** | ~0 s on an empty diff | item 13; the coverage pass it wastes is the whole runtime |
| `bin/harness counterfactual` | 12.9 s | ~3 s | 15 crossings |
| one coverage pass, `updatronix` | 7.7 s | **2.9 s** — *measured* | item 11 |
| one coverage pass, `updatronix-pro` | 66.1 s (the other run: 69.3 s) | 60.4 s by item 11 (other run: 60.7 s); **~0 s** for the second gate by item 12 | the two gates' reports are identical, re-measured on this project |
| generator `./bin/harness doctor` | **39.0 s** | ~17 s by item 1, ~1 s with item 7 | 22.0 s of it is the walk; 16 s is the replica scan |
| unittest suite | 99.5 s | ~73 s by item 1; ~43 s with item 9 | `test_fleet_state` −26 s; 4-worker run measured 43.0 s |

Three things bound the projections, and they are worth stating because they are
where the program stops:

- **The unittest suite's floor is `test_runtime`.** It is 42 s and it is 36 s of
  `select.poll` waiting on 1118 spawned processes. Parallelism does not help it,
  because it is already the longest module; the walk fix does not touch it. The
  only thing that moves it is spawning less, which is a change to how the tests
  are written rather than to the harness. Item 9's 43.0 s is that module's own
  duration, not a sum.
- **`lint`'s figure depends on cache state**, which is why the row says so. The
  49.7 s measured is a cold PHPStan; a warm one is 4.5 s and the stage is then
  dominated by PHPCS alone.
- **The `updatronix-pro` row is the one that matters and the one least measured.**
  Its two coverage figures are real, but the 317 s it is a share *of* comes from
  that project's own hook header rather than from a pre-push run in this audit.
  The share is the claim; the total is borrowed.

The measured-and-verified numbers are P0 item 1 (517×, `identical output: True`),
P1 item 4 (4.0×, with four differing output lines — all of them mount point or
backend labels), P4 item 11 (2.66× on the small project, and its invalidation
tested rather than inferred) and P4 item 12's premise (the two reports are
identical, re-measured on `updatronix-pro`).

---

## What was not changed, and why

- **PHPStan's cache configuration** — measured twice, the first reading was
  noise, so no change. See Finding 5.
- **Installing `php8.4-pcov`** — 2.75× on every coverage run, and *not* taken,
  because it changes what the counterfactual gate sees rather than how fast it
  sees it. Finding 10 has the reproducible seven-line delta and the control that
  shows it is the driver and not the run. This is the clearest example in the
  program of a speedup that is not free: the gate would get faster by asking
  about fewer lines, which is the one trade this audit was told not to make. It
  belongs in an ADR, with the delta characterised across all thirteen projects.
- **OPcache `file_cache`, the DDEV instrumentation opt-out, and
  `WP_TESTS_SKIP_INSTALL`** — measured, and either noise or a few hundred ms.
  Finding 12 records the numbers so the next person does not re-measure them.
- **Anything about what the gates check.** Every item above is about how many
  times the harness crosses a boundary, how many filesystem entries it reads, or
  how many times it computes a report it already has. The gates catch exactly
  what they caught before; that is the constraint the whole program is written
  under, and it is why each item carries a proof obligation rather than a
  benchmark.
- **`sync`** — already 1.8 s for the whole fleet and not a target.

---

## Reproducing this

Every number above came from the commands in this section. They are read-only
apart from the coverage runs, which write inside a project's `.cache/`.

```bash
# the crossing tax
cd <site> && time ddev exec -q --raw -- true          # ~1.31 s
            time docker exec -w /var/www/html ddev-harness-web true   # ~0.12 s

# what the tax is spent on
strace -c -f -o /tmp/s.txt ddev exec -q --raw -- true && head -12 /tmp/s.txt
#   -> 74% futex

# the single-crossing path (already implemented, never called)
cd wp-content/plugins/<slug>
docker exec -e IS_DDEV_PROJECT=true -w $PWD ddev-harness-web bash bin/harness doctor

# the generator's walk
PYTHONPATH=. python3 -c "import cProfile,pstats,io,sys; ..."   # see Finding 3
#   -> inspect.py:299 holds the cost: 92% of the profiled run, 56% uninstrumented

# the coverage cache (Finding 9)
php -d zend_extension=xdebug.so -d xdebug.mode=coverage vendor/bin/phpunit \
    --configuration=.config/phpunit.xml.dist \
    --coverage-xml=.cache/x --log-junit=.cache/x.xml \
    --coverage-cache=.cache/coverage-static

# are two coverage reports the same report? (Finding 8 / item 12)
#   read both with the awks in _covered_lines and _covering_tests
```

The one rule that came out of Finding 12's false positive: **a timing is not a
measurement until the work is proved to have happened.** Every number in this
document that came from a PHPUnit run was checked against `OK (N tests)`.
