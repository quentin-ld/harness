# Gate satisfiability, round three — the register

Written 2026-09-27, at the end of the round that closed `docs/GATES-ROUND-2-TASKS.md`
(R1–R12), in the generator checkout at `d871aef`, with all thirteen projects
clean, in step with their remotes, and each carrying that round's adoption
commit.

Read `docs/GATES-ROUND-2-TASKS.md` first — it is the round this one follows, and
§0 of it is the argument this round does not re-open. Read
`docs/GATES-ROUND-3-PROMPT.md` for how to run this register; the two files are a
pair, the way the two before them are.

**Every item's *Done when* is the acceptance test.** Do not mark one done from
reading the code: R7 of the round just closed was an item whose classification
*read* correctly and excused a mutant a test could kill, and S2 of this one is
the same shape in the other gate.

An item is `S` and round two's are `R`: a bare "R7" below means round two.

**This register carries no line reference.** Nothing in it is a reading of
`sources/common/runtime/bin__harness` at a line number, so there is no commit to
date it to and no `git show <commit>:… | sed -n '<n>p'` to re-derive one with —
which is the exemption `docs/GATES-TASKS.md` and `docs/GATES-ROUND-2-TASKS.md`
carry a note for, and `tests/test_doc_claims.py` holds every register to it.

---

## 0. The state you are inheriting, and how to check it

Measured at the end of the previous round, all of it re-runnable:

| claim | command |
|---|---|
| the generator's suite is green | `python3 -m unittest discover -s tests -t .` — 523 tests |
| the fleet is in sync | `./bin/harness sync --check` — "in sync" for thirteen and the site root |
| no project has a lint finding | `./bin/harness lint` — thirteen projects, "no findings" (180 s in the round just closed) |
| the thirteen projects are in step with their remotes | `git -C wp-content/plugins/<slug> status -sb` — `## major/harness...origin/major/harness`, nothing ahead |
| `counterfactual` costs, on `updatronix-pro` | coverage 93 s; twelve substitutions 98 s (8.2 s each); 191 s whole |
| a pre-push that touches twelve covered lines | `updatronix` 108 s, `updatronix-pro` 317 s, against a 360 s target |
| two `counterfactual` runs at once agree | the lock waits (up to `HARNESS_COUNTERFACTUAL_LOCK_WAIT`, 300 s) and both then read the same verdicts — measured, 8 killed / 2 survived in both, matching a sequential control |
| `.reasonix/` is tracked nowhere | `git ls-files .reasonix \| wc -l` — 0 in all thirteen, twelve files on disk in each |

`DESIGN.md` §5 is the current design for the gates; where this document and
`DESIGN.md` disagree, `DESIGN.md` wins and this file is the bug.

---

## 1. The items

Ordered by what a failure costs. S1 and S2 are gates that answer a question
about something else — the class the whole area keeps producing. S3 is the sweep
R7 implies, with the measurement that says it is there. S4–S6 are harness
defects found or left by the round just closed. S7–S8 are reporting and
housekeeping.

### S1 — a substitution inside a string literal is reported as a survivor

- **Where** `_counterfactual_code` and the substitution itself in
  `cmd_counterfactual` (`sed -i "${line}s|${escaped_pat}|${escaped}|"`).
- **Why** R3 taught the pattern to be chosen from code *outside* the
  classification comment, and the code it keeps still contains string literals —
  deliberately, because a `//` inside one is not a comment. Two halves then
  disagree. The pattern can be matched by a token that occurs only inside a
  string literal, and `sed` replaces the **first** occurrence on the line,
  wherever that is. For

  ```
  $s = '(bool) is not it'; $x = (bool) $v;
  ```

  the pair applied is `(bool)` -> `(int)` and the text it changes is inside the
  quotes, so no assertion can observe it: the line is reported **SURVIVED**, the
  gate fails, and the substitutable token on that line was never asked about. It
  is R3's failure with the halves swapped — there the code was cut too short,
  here the text is replaced in the wrong place — and it costs the same thing: a
  finding that is not one, in the command whose whole job is to produce findings.
- **Change** Locate the match outside string literals and substitute *there*:
  the same string-aware scan that finds the comment can find the first match that
  is not inside a quoted region, and the replacement can be made against that
  offset rather than whole-line, first-occurrence. If that cannot be done
  cleanly, refuse the line and count it — the way `comment_only` counts a token
  that only the comment carries — because a line the gate did not ask about has
  to be a number rather than a survivor.
- **Done when** a probe through the reader and the substitution shows the token
  inside a string literal being passed over and the real one substituted, and a
  line whose only token is inside a string is either not asked about or counted
  as not asked about. Pinned in `tests/test_runtime.py`, not argued in a comment.

### S2 — a line-level classification excuses a substitution a test could kill

- **Where** `_counterfactual_marker`, `is_classified`, in `cmd_counterfactual`.
- **Why** The marker is per *line*; the substitution is per *pattern*. A changed
  line with two substitutable tokens takes one pair — first match wins — and a
  marker classifying the line as equivalent silently covers whichever pair the
  gate happened to pick. If only one of the two is equivalent, the killable one
  is excused by a claim about the other, and the gate passes on a line nothing
  asserts. Round two found the same shape on the other gate: `updatronix`'s
  `AutoUpdateDelayBehaviorTest` classified five mutants on one line as
  unreachable, and one of them was a real gap — the delay-off branch — that a
  test could kill. A classification is the right place to *record* a decision
  and the wrong place to *hide* one.
- **Change** Either let the classification name the substitution it covers
  (`// counterfactual: equivalent — (bool) -> (int): the operand is an int`) and
  have the gate check that the pair it applies is the one named, or have the gate
  report, whenever a classified line carries more than one substitutable pair,
  that the classification covers all of them. Pick one and say which in the
  comment.
- **Done when** a fixture whose line carries two pairs, one classifiable and one
  killable, is **not** reported as classified when the killable pair is applied
  — by probe, and pinned. The wrong answer is a comment saying a line cannot
  hold two pairs.

### S3 — the shape R7 found, swept where it has not been

- **Where** `updatronix-pro`'s tests, and any other plugin's — not the harness.
- **Why** Measured while closing R7: on a push that touched twelve covered lines
  of `updatronix-pro`, `counterfactual` reported

  ```
  12 checked of 12 executed changed line(s): 4 killed, 8 survived
  ```

  Eight lines in a project nobody has swept carry a substitution that survives.
  That is the same shape as `updatronix`'s delay line, where nine mutants on one
  line left the floor at 44 %, one of the five "equivalent" mutants was a gap a
  test could close, and the gate said nothing until somebody touched the line.
  The gate is diff-scoped, so a project's existing holes are invisible until a
  change lands on top of them.
- **Change** Sweep each plugin's covered, substitutable lines — the method R7
  used: a trailing-space edit on each covered line that carries a token, then
  `HARNESS_MUTATION_BASE=HEAD bin/harness counterfactual` and the same for
  `mutation` — and for each survivor decide which it is: a test that can kill it
  (write the test) or an equivalent (say so where the design says, with the
  reason). Do not touch the floor, and do not change shipped behaviour to make a
  mutant disappear unless the redundancy is real and the reason is written down.
- **Done when** a change to each swept line passes both gates, every survivor is
  either killed by a test or classified with its reason in the test file, and the
  before/after numbers are in the commit message. `updatronix-pro` first: it is
  where the eight were measured.

### S4 — nothing bounds how much `mutation` judges

- **Where** `cmd_mutation` (`--git-diff-lines`), `sources/common/hooks/pre-push`.
- **Why** `counterfactual` has a cap whose cost and reason are in `DESIGN.md` §5
  now, with the measurements under them. `mutation` has no equivalent: Infection
  runs the project's suite once per mutant over *every* line the diff changed,
  and nothing in the harness bounds either the lines or the mutants per line. The
  budget in the hook is therefore a measurement of a diff nobody sized — a push
  touching twelve covered lines cost 317 s in `updatronix-pro`, and the only
  reason the number is small is that the diff was.
- **Change** Measure a large diff, per stage: 50 and 100 changed covered lines in
  `updatronix-pro`, `mutation` and `counterfactual` timed apart. Then either state
  in §5 what bounds `mutation` (a cap shaped like `HARNESS_COUNTERFACTUAL_MAX`,
  reporting the lines it did not judge) or state explicitly that nothing does and
  why that is acceptable. Correct the pre-push budget from the measurement, the
  way R6 did, and put the new figures in the commit message that changes it.
- **Done when** §5 states the policy, the report and the policy agree, and the
  budget is a measurement of the diff size it claims to hold.

### S5 — a project cannot tell that its generated files are not the manifest's

- **Where** `harness/inspect.py`, against `.harness/manifest.json`.
- **Why** `sync` records a hash per generated file in each project's manifest and
  nothing *in the project* compares the two. `sync --check` does, and it lives in
  the generator checkout: a project whose `bin/harness` was hand-edited,
  half-written, or left behind by an older round reports nothing. R6's `diff-base`
  check reads one string rather than the file's identity, so a runtime from two
  rounds ago is invisible unless it happens to carry the string that check
  names. Round two met the general defect once, from the other side — a `sync`
  that truncated a generated file in place and handed a running pre-push
  `erreur de syntaxe` — and fixed the writer rather than the reader.
- **Change** A check that walks the manifest's entries, hashes the files on disk,
  and reports the ones that differ, naming them. It must not fire when there is
  no manifest (a project nobody has synced) and it must not fail a gate: these
  are reported by `doctor`, the way the rest are.
- **Done when** a fixture whose `bin/harness` was edited by hand is reported and
  one whose files match is not, and a directory with no manifest is silent.

### S6 — a held or a stale lock is invisible

- **Where** `_counterfactual_lock`, `cmd_doctor`,
  `_counterfactual_journal_left_behind`.
- **Why** R4 chose the lock over suffixing the two paths, and with it the other
  half of the register's sentence — "or to report that a run is in progress" —
  went unbuilt. `doctor` reports the journal a killed run leaves, and says
  nothing about the lock that guards it. So a *held* lock (a run in progress)
  reads as nothing, and the silent takeover of a *stale* one — the state a
  `kill -9` leaves, which the next run takes over without a word — passes
  unreported too. The lock is what the journal's one-writer assumption rests on.
- **Change** Report both states, in `doctor` and in `inspect.py` so a project's
  own session sees it: a lock whose pid is alive — "a counterfactual run is in
  progress, pid N, waiting" — and one whose pid is gone — "a killed run left its
  lock; the next run takes it over". Neither fails anything.
- **Done when** a fixture with a live pid and one with a dead pid are both
  reported, the second naming the takeover, and the repair `doctor` names still
  works from a seeded journal.

### S7 — the proof's cost is not in the report

- **Where** `_prove_covering_subset`, and the summary at the end of
  `cmd_counterfactual`.
- **Why** R1 added a proof run per distinct subset and reported the *fallback*
  (`ungreen`) rather than the *cost*. A run says how many substitutions used the
  covering tests, how many used the whole suite, how many subsets were red — and
  never how many extra runs the proof cost, nor how many were answered by the
  cache. That number is what decides whether the optimisation is still paying for
  itself, and it is the one number the round cannot see: the proof is one run per
  distinct subset, cached for the run's lifetime only.
- **Change** Report the proofs beside `narrow`/`wide`: how many ran, how many the
  cache answered, and what the cache saved. Name the subsets that fell back
  rather than only counting them, the way the cap now names the lines it did not
  reach.
- **Done when** a fixture driving the two helpers shows the proofs and the cache
  hits in the report, and the numbers agree with the runs the stub recorded.

### S8 — the documents round two made stale

- **Where** `DESIGN.md` §5, `sources/skills/test-author/SKILL.md`,
  `docs/GATES-ROUND-2-TASKS.md`.
- **Why** Round two changed what the reader accepts — a block comment is a marker
  now, its reason cannot pick the substitution, a `//` inside a string literal is
  not a comment, and a token that only the comment carries is counted — and the
  documents still describe the `//`-only reader. It also added report lines
  (`comment_only`, `ungreen`, the cap's list of lines it did not reach) that no
  document names. And its own register's line references are readings of
  `sources/common/runtime/bin__harness` at `cc3efd5`, which the round then moved.
  This is R9 and R10 one round later, and the way they stopped being defects there
  is the way they stop here: date the readings, and let the modules be the count.
- **Change** Describe what the reader actually accepts and why, where the author
  and the reviewer read it (`DESIGN.md` §5 and the skill). Name the report lines.
  Give the round-two register the same dated note round two gave round one's.
- **Done when** a reader can find each thing the documents name, and the
  register's references name the commit they were read at.

---

## 2. How to verify the round

1. `python3 -m unittest discover -s tests -t .` in the generator — green.
2. `./bin/harness sync --check` — "in sync" for all thirteen and the site root.
3. `./bin/harness lint` — zero findings, with the per-project times in the commit
   message that changes any gate's cost.
4. S1 and S2 by fixture through the reader and the substitution; S3 by the sweep
   in a real project with *both* gates on the same line; S4 by the timings, per
   stage, on a diff whose size is stated; S5, S6 and S7 by fixture. Not by
   reading.
5. `bin/harness doctor` in a project still reports a seeded journal and names the
   repair, and now also reports a held lock and a stale one.

---

## 3. What not to do

- **Do not lower the floor to make a gate pass.** `docs/TOOLCHAIN.md`, "The one
  notch the floor did not take", is the decision and its measurements; re-open it
  with numbers, not with a preference.
- **Do not weaken a gate to make an item cheap.** S1's answer is to substitute in
  the right place, not to stop substituting; S4's is a stated policy with the
  measurement under it, not a bigger budget; S2's is a finer claim or a louder
  one, not a quieter gate.
- **Do not change a project's shipped behaviour to satisfy a mutation gate.** A
  project's answer is its tests; at most, a comment in the source, because
  Infection reads statement-level annotations and nothing finer. R7's commit is
  the example, including the annotation and why its granularity is what it is.
- **Do not hand-edit a generated file.** `bin/harness`, the hooks, `.config/*`
  and the fenced blocks are regenerated; the sources are the fix, and the
  generator's `pre-commit` will say so.
- **Do not bypass a hook.** If a gate is wrong, the gate's source is the fix, in
  a commit of its own, and the commit message says the gate was wrong.
- **Do not write a test that cannot fail** to close an item — that is the
  tautology the round before this one was about, and S2 is what it looks like
  when it grows back.
