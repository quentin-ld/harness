# Work order — make the fleet's gates chain without unsatisfiable lines

Paste this file into a fresh agent session. It is the job. The register it
implements is `harness/docs/GATES-TASKS.md` — **read it before your first
command**, and read §0 and §1 twice: they are the argument, the rest is the
checklist.

You are working in the generator, `~/…/_DDEV/_harness/harness`. Every file under
`wp-content/` in the site root is generated *from* it. You do not edit generated
files; you edit their sources and sync.

---

## The job

A session took the fleet's thirteen WordPress projects onto `major/harness`
branches and, on the way, found that three of the gates the harness runs cannot
all be satisfied on the same line: the PHPStan floor forces an explicit boolean
into a condition, the mutation gate mutates the cast that satisfies it, and
`bin/harness counterfactual` substitutes it for a twin that is *observationally
identical* on the operand shapes the floor pushes you toward. Two projects
needed hand-written tests per line to get past it, one needed a guard rewritten,
and one file was left half-mutated in a project's tree when a run was killed.

Fix that, and the eleven smaller things the same session found. The register is
`harness/docs/GATES-TASKS.md`, items **G1–G13**. Implement all of them, in the
order below, and report the measurements.

## Read first

| what | why |
|---|---|
| `docs/GATES-TASKS.md` | the register; §0 is the verdict you are implementing, §1 the evidence |
| `DESIGN.md` §5, §6 | the gates and the toolchain, in the project's own terms |
| `docs/TOOLCHAIN.md` | "The floor", "The raise to the published maximum", "Raising the floor" |
| `docs/MANIFEST.md` §3, §4 | what a source owns, and the defect table you may be adding to |
| `sources/common/runtime/bin__harness` | `cmd_mutation` (`:1389`), `cmd_counterfactual` (`:1680`), `_counterfactual_patterns` (`:1613`) |
| `sources/common/hooks/pre-push` | the step order and the budget claim |
| `sources/php/phpstan.neon`, `sources/php/config__phpcs.xml` | the floor itself |
| `sources/skills/test-author/SKILL.md` | where the authoring rules live, and the classification the register leans on |
| `docs/adr/0017`, `0018`, `0019` | how the floor was last raised, and how it was recorded |

## Order

1. **G1, G2, G13** — the documentation items. They are the cheapest and they
   change what the next person writes.
2. **G6, G7** — crash safety. A gate that can corrupt a project's tree is worth
   more than any of the rest.
3. **G3, G4** — the gate policy: classify an equivalent instead of failing on
   it, for the counterfactual and for mutation.
4. **G8, G9** — the cost: measure the pre-push budget, and stop the
   counterfactual paying twelve full suite runs.
5. **G11, G12** — the raise process: a fleet-wide re-measure, and the fleet
   count.
6. **G5** — the floor decision, last, because by then you will have the
   measurements that make it an argument rather than an opinion.

Each item's **Done when** in the register is the acceptance test. Do not mark an
item done from reading the code; run it.

## Rules that are not negotiable here

- **Sources, never outputs.** `bin/harness`, `sources/common/hooks/*`,
  `sources/php/*`, `sources/skills/*` and the fenced blocks are the sources;
  everything under `wp-content/` is generated. Fix the source, run
  `./bin/harness sync`, commit the source and the regenerated trees together.
- **The generator's own gate.** Before every commit:
  `python3 -m unittest discover -s tests -t .` and `./bin/harness sync --check`
  (both run by `.githooks/pre-commit`). Green, or the commit does not happen.
- **No `--no-verify`.** If a gate is wrong, the gate's source is the fix, in a
  commit of its own. Say so out loud in the commit message if you ever believe a
  gate is broken.
- **Measure before and after, and put the numbers in the commit message.** The
  session this register comes from is the cautionary tale: the raise documented
  its cost *before* the pass and never re-measured *after*, so two projects
  carried 167 and 54 findings for a day and only `pre-push` found them, one
  project at a time, while pushing.
- **One concern per commit**, message in the house voice: what was wrong, what
  the evidence was, what changed, what was measured.
- **Probe, do not assume.** Where the register says a substitution is
  equivalent, prove it by applying it and watching the suite pass; where it says
  something is unreachable, prove it with a fixture.

## A consequence you must handle deliberately

The thirteen projects are currently checked out on **`major/harness`**, clean
and pushed, and their `main` is not the branch they are on. Some of the changes
above alter generated output (G5 would change `.config/phpstan.neon`; G6/G9
change `bin/harness`; the hooks change). A sync therefore writes new commits'
worth of change into thirteen working trees.

Decide, and say what you decided: whether those regenerated files land on each
project's `major/harness` (a commit per project, then a re-push), or wait until
the branches are merged. **Do not push to `main`, and do not rewrite a pushed
branch.** If the answer is not obvious from the register, ask the user before
syncing.

## When you are done

Report, in the register's item order:

- for each of G1–G13: what changed, where, and the command that proves it;
- the measurements §3 of the register asks for — the fleet sweep, the deliberate
  kill, and G8/G9's before-and-after;
- the floor decision (G5) with its numbers, or the concrete reason you could not
  take it;
- anything you found that the register does not contain.

Finish with `git log --oneline` for the generator and the state of every
project's branch: name, dirty or clean, and whether the remote matches.

## Where to stop and ask

- If G5's decision would change the floor, that is the user's call: bring the
  measurement and the two options, not a preference.
- If a change would alter a project's *runtime behaviour* rather than its
  toolchain, ask first. The register is about gates; a sweep that changes
  behaviour is a different round.
- If you cannot make an item's acceptance test fail on the current tree, the
  item is either already done or the register is wrong. Say which.
