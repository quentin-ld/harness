# ADR 0027 — the code graph is part of the gate

Status: accepted
Relates to: DESIGN.md section 3; `sources/common/runtime/bin__harness` (`cmd_graft`, `cmd_setup`); `sources/common/hooks/pre-commit`, `pre-push`; `harness/inspect.py`; ADR 0026

## Context

graft is the tool this harness asks an agent to use before it reads a project,
and the fleet's record of using it was 2 projects of 14. Three findings explain
that, and only the third is a missing gate:

- **A missing graph answers as "no hits".** `graft ask` in a tree with no
  `graft/` prints *"no matching nodes — try different words"* and **exits 0**.
  The wording blames the question. An agent that follows the skill, reads that,
  and knows `grep` exists has no signal that the index was never built.
- **The skills named an invocation that was not the supported one.** All five
  skills that mention graft said `graft ask …`; the wrapper that builds a missing
  index first is `bin/harness graft …`. In the case that mattered the two were
  not the same command.
- **Nothing reported it.** `doctor` printed the binary and whether an index
  existed, and raised no finding either way, so a fleet in which twelve projects
  could not answer a graft query was reported healthy.

Two facts about `graft check` shaped the decision that follows. It is cheap —
1.9 s to build a 42-file project from nothing, and a refresh of an existing graph
is a stat over the indexed files. And it **never refreshes**: its own
documentation says so, because a drift report that silently repairs itself is not
a report. On a working tree it therefore reports drift for every file edited
since the last query, which is every commit that changes code.

## Decision

**The graph is built once by `setup`, kept honest by the two hooks, and reported
by `inspect`.**

Three verbs, in the runtime, with three costs:

| verb | does | cost when the graph exists |
|---|---|---|
| `graft ensure` | builds **only if `graft/` is absent** | nothing measurable |
| `graft check` | **refreshes, then verifies** | one stat pass, ~2 s in the largest project |
| `graft build` | unchanged upstream behaviour | 2 s |

- `bin/harness setup` runs `build`. The first graph is a setup cost, paid once
  and visibly, rather than a second hidden inside the first answer that needed
  it.
- `pre-commit` runs `ensure` when PHP or JS is staged. On a checkout that has
  ever answered a query this is a no-op, so the 10 s budget is untouched; on one
  that has never been asked, it makes the graph exist.
- `pre-push` runs `check`.

**A missing graph is a warning in `setup` and a failure in the gates.** `setup`
is the command you run when something is already wrong; turning it into a second
failure is how a broken checkout stops being repairable. The gates are where it
is fatal, and they name both remediations: rebuild the web image, or
`bin/harness exec npm install`.

**"Drifted" means refresh-then-verify, and the reading is deliberate.**
`pre-push` runs `graft build && graft check`, not `graft check`. The question a
push can answer is *does the cache describe this tree, and can it be rebuilt when
it does not?* — and it fails when the rebuild cannot complete: no binary, an
unparsable file, an unwritable graph directory. The literal reading — fail on
drift — fails every push that changes code, and a gate that fires wrongly in
fourteen repositories is how `--no-verify` becomes a habit.

## Consequences

- A push costs about two seconds more, in the project where the graph is largest.
  It is inside a 360 s target, and the hook prints what the run actually cost.
- A checkout with no `node_modules` and no image install now fails its
  pre-commit rather than quietly answering nothing. That is intended, and it is
  the same shape as the existing failure when `bin/harness` itself is missing.
- The graph is a cache, so it is never committed: `/graft/` joins the generated
  `.gitignore` line list, which is what keeps the 7.7 MB it occupies in
  `updatronix` from appearing as untracked junk in the twelve projects that had
  never built one.
- `harness/inspect.py` gains a check for the rule as it is *written down* — the
  `<!-- graft:start -->` region in `AGENTS.md`, which `graft init` owns and the
  harness only reads. A graph an agent cannot be told about is a graph it will
  not use.

## Rejected alternatives

**`graft check` as a blocking gate without a refresh.** The literal reading of
"fails when drifted", and unusable: see above.

**A full `graft build` in `pre-commit`.** It would keep the graph exactly current
at every commit and cost about two seconds on the hot path, in a hook whose
budget is ten. The graph auto-refreshes on every query, so a build there buys a
tolerance nobody reads.

**Building the graph inside the first query, as it used to.** That is where the
cost was hidden: an `info` line in the middle of an answer, which is the only
notice twelve projects ever got that they had no graph.

**Failing `setup` when graft is absent.** It converts a repairable checkout into
a broken command, and `setup` is the one command that has to stay useful in that
state.

**Gating on the graph in `doctor` only.** `doctor` is typed by hand; a check
nobody runs is the shape of the defect this ADR is about. `doctor` reports, the
hooks enforce, and `tests/test_fleet_state.py` holds both to the fleet.
