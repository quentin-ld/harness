# Gate satisfiability, round two — the register

Written 2026-09-27, at the end of the round that closed `docs/GATES-TASKS.md`
(G1–G13), in the generator checkout at `ba682d1` with all thirteen projects
committed on `major/harness` and one commit ahead of their remotes each.

Read `docs/GATES-TASKS.md` first — it is the round this one follows, and §0 of it
is the argument this round does not re-open. Read `docs/GATES-ROUND-2-PROMPT.md`
for how to run this register; the two files are a pair, the way
`GATES-TASKS.md` and `GATES-PROMPT.md` are.

**Round three is `docs/GATES-ROUND-3-TASKS.md`, run by
`docs/GATES-ROUND-3-PROMPT.md`.** This register is closed, and the round that
closed it changed the code every one of its line references points into: those
numbers are readings of `sources/common/runtime/bin__harness` as it stood at
`ba682d1`. Place one against the current file by asking the file —
`git show ba682d1:sources/common/runtime/bin__harness | sed -n '<n>p'` is what the
number described, and `grep -n '^_counterfactual_recover()' …`, or the name of
the function the reference sits in, is where that function is now. One claim in
its §1 is also stale rather than wrong: R8 read the `.reasonix/` exclusion as the
projects' own rule, and it is the harness's block that carries it now.

**Every item's *Done when* is the acceptance test.** Do not mark one done from
reading the code: this register exists because four of its items are the kind of
thing that reads correctly and behaves wrongly.

---

## 0. The state you are inheriting, and how to check it

Measured at the end of the previous round, all of it re-runnable:

| claim | command |
|---|---|
| the generator's suite is green | `python3 -m unittest discover -s tests -t .` — 481 tests |
| the fleet is in sync | `./bin/harness sync --check` — "in sync" for thirteen and the site root |
| no project has a lint finding | `./bin/harness lint` — thirteen projects, "no findings" (3m12s) |
| a killed run is reported and repaired | seed `.cache/counterfactual-journal`, then `bin/harness doctor` and `bin/harness counterfactual` in a project |
| the thirteen projects are ahead of their remotes | `git -C wp-content/plugins/<slug> status -sb` — `## major/harness...origin/major/harness [ahead 1]` |

`DESIGN.md` §5 is the current design for the gates; where this document and
`DESIGN.md` disagree, `DESIGN.md` wins and this file is the bug.

---

## 1. The items

Ordered by what a failure costs. R1–R5 are gates that can pass wrongly, in the
command whose whole job is not to; R6–R8 are harness defects found while working;
R9–R12 are process and housekeeping.

### R1 — `counterfactual` reads a filtered subset's failure as a kill

- **Where** `sources/common/runtime/bin__harness`, `_run_covering_tests`.
- **Why** The gate's decision is "the suite did not pass, so the mutation was
  killed" — sound because the suite was proved green immediately before, at
  `if [[ "$coverage_status" -ne 0 ]]` (`:1873`). Since G9 the thing that runs is
  a **subset**: the tests the coverage report names for that line. A subset can
  fail for a reason that has nothing to do with the mutation — an order
  dependence, a fixture another test seeds, a `@depends`. It is then reported as
  a kill, and a kill is a pass. The whole-suite path has always had this shape;
  the subset path is new, and the proof that precedes it is of the whole suite,
  not of the subset.
- **Change** Prove the subset green **before** substituting — once per distinct
  subset, cached in an associative array, so twelve substitutions that share one
  subset cost one extra run — and fall back to the whole suite when it is not
  green. Report the fallback the way `fallbacks` is already reported.
- **Done when** a fixture, driven the way `CoveringTestsFallbackTest` drives the
  stubbed PHPUnit, shows a subset that fails on its own being **not** reported as
  a kill. Not by reading the function.

### R2 — the classification marker is read from a block comment, whose reason is not stripped

- **Where** `_counterfactual_marker` and `_counterfactual_code`.
- **Why** Verified by probe, not inferred. This line

  ```
  if ( (bool) $x ) { /* counterfactual: equivalent — false is in the reason */
  ```

  yields marker `equivalent / false is in the reason` **and** a code portion that
  still contains `false`, so the pattern list matches `false` → `true` (pair 7)
  ahead of the `(bool)` the line actually carries (pair 10). The `//`-only
  stripper was built for exactly this hazard and only understands `//`. The
  classification is then for one mutation while the gate applies another.
- **Change** Either require `//` for the marker too — the skill documents the
  marker with `//`, so a block form is not a claim the tool has promised to read
  — or strip both forms. Pick one and say which in the comment.
- **Done when** a probe through `_counterfactual_marker`/`_counterfactual_code`
  shows a block-comment marker is either not a classification or has its reason
  excluded from the pattern choice, and the test file holds it.

### R3 — `_counterfactual_code` truncates real code when the marker text is inside a string literal

- **Where** `_counterfactual_code`.
- **Why** Verified by probe:

  ```
  $s = '// counterfactual: equivalent'; if ( (bool) $x ) {
    code -> [$s = ']        marker -> []
  ```

  The `//` that the stripper finds is inside a string literal, so everything
  after it — including the `(bool)` the line was changed for — is discarded, and
  the line is **silently not substituted**. That is the failure mode the register
  hates most: a substitution expected and not seen reads exactly like a mutation
  that was killed.
- **Change** Cheapest honest options, in order: require the marker's `//` to be
  the **last** `//` on the line (a trailing comment is the documented form);
  or require the reason to be non-empty and the marker to be preceded by
  whitespace; or, if neither holds, leave the behaviour and make it **visible** —
  count the changed lines that carry a substitution token and were skipped, and
  print that count next to `covered_total`, so a skip is a number rather than an
  absence.
- **Done when** one of those is true and a test pins it. The wrong answer is a
  comment explaining why it cannot happen.

### R4 — one journal and one JUnit path per project, shared by every run

- **Where** `COUNTERFACTUAL_JOURNAL_REL` (`:2079`) and `COUNTERFACTUAL_JUNIT_REL`
  (`:2083`) — fixed names, no `$$`, no lock.
- **Why** Two `counterfactual` runs in one project share both. They interleave
  their substitutions, overwrite each other's journal, and read each other's
  JUnit log. Two plausible ways in: a developer running `bin/harness
  counterfactual` while a push is in flight, and an agent doing the same, which
  this fleet's sessions do. The journal design assumes one writer.
- **Change** `$$`-suffix both paths (and clean up on the way out), or take a
  lock and say what a second run should do when it cannot get it. `doctor` and
  `inspect.py` read the journal by name — both need to still find a suffixed one,
  or to report that a run is in progress.
- **Done when** two runs started together both finish with the correct verdicts,
  neither leaves a journal, and the repair `doctor` tells you to run still works.

### R5 — the repair matches the line by number only

- **Where** `_counterfactual_recover`, the third branch.
- **Why** The journal records `file`, the line number, the substituted line and
  the pre-image. If the file gains or loses a line after the kill, line *N* is no
  longer the mutation: the repair says "neither the journal's pre-image nor its
  substitution", leaves the file alone and keeps the journal. Correct — it does
  not guess — but the tree stays mutated and the person has to find the line,
  which is the cost the journal exists to remove.
- **Change** When the number does not match, search the file for the recorded
  substituted line by content; restore it there if it occurs exactly once, and
  report where. Refuse when it occurs zero times or more than once, as now.
- **Done when** a fixture whose file shifted by one line is repaired rather than
  reported.

### R6 — both diff-scoped gates read the whole branch, not the push

- **Where** `cmd_mutation`'s and `cmd_counterfactual`'s `base` — default
  `origin/HEAD`.
- **Why** Measured. `git rev-parse origin/HEAD` is `origin/main` in every project
  of this fleet, so a one-line edit is judged against the entire `major/harness`
  diff. `counterfactual` reported **94 substitutable changed lines, 12 executed**
  for a diff that touched one line, the cap was hit immediately, and the two
  plugins' `pre-push` cost 130 s and 421 s mostly because of it. It also means
  the gate is measuring the migration rather than the change, which is the
  opposite of what `--git-diff-lines` is for.
- **Change** Default the base to the current branch's upstream
  (`git rev-parse --abbrev-ref @{upstream}`), keeping `HARNESS_MUTATION_BASE` as
  the override, and say in `DESIGN.md` §5 which base the two gates use. Add a
  reading check (`inspect.py`) for a resolved base that is not the branch's
  upstream.
- **Done when** on a clean `major/harness`, `counterfactual` says "no changed
  line" and `mutation` finds nothing to judge; a one-line edit produces exactly
  one candidate. Measure `pre-push` again afterwards and correct the budget in
  `sources/common/hooks/pre-push` with the new figures — it is a measurement, and
  that is how it stays one.

### R7 — `updatronix`'s delay line fails the mutation floor when it is touched

- **Where** `updatronix/inc/classes/class-updatronix-autoupdatedelay.php:123`,
  and the project's tests — not the harness.
- **Why** Measured: with that line changed,
  `HARNESS_MUTATION_BASE=HEAD bin/harness mutation` reports `[ERROR] The minimum
  required MSI percentage should be 70%, but actual is 44.44%`. Nine mutants on
  one line, five survived. On the whole-branch diff it passes, so nobody sees it
  until they touch that line, which the previous round's sweep did.
- **Change** Either tests that kill the surviving twins, or the classification
  `DESIGN.md` §5 records — in the test file, with the reason. This is a project
  finding: fix it in `updatronix`, and do not touch the floor to make it pass.
- **Done when** a change to that line passes `mutation`, and the fix is a test or
  a classification, not a threshold.

### R8 — `.reasonix/` is tracked in ten projects and ignored by those same projects

- **Where** all thirteen projects' `.gitignore` (`.reasonix/`, added by project
  commit `22fb539` in `updatronix`) versus `git ls-files .reasonix` — 12 files in
  ten of them, 0 in `updatronix`, `updatronix-pro` and `anrh-theme`.
- **Why** A declaration and its use disagreeing, which is the defect class
  `harness/inspect.py` exists for: the projects' own rule says the mirror is
  local, and ten of them carry it in version control anyway. The harness's
  `sources/common/lines/gitignore.txt` has never contained the line, so this is
  the projects' decision, not the generator's. The previous round committed the
  regenerated mirror in those ten, which is what keeping the tree clean required
  — not a ruling that the file belongs in the repository.
- **Change** `git rm --cached` the tracked mirrors in those ten projects (the
  files stay on disk, so `sync --check` stays green), and add an `inspect.py`
  check: a tracked file that the same repository's `.gitignore` excludes.
- **Done when** `git ls-files .reasonix | wc -l` is 0 in all thirteen, the
  mirror is still on disk and still regenerated, and the new check reports a
  reintroduction on a fixture.

### R9 — the previous register's own line references

- **Where** `docs/GATES-TASKS.md`, §1 and §2.
- **Why** Its §1 line references (`:1389`, `:1613`, `:1680`, `:1838`, `:1846`,
  `:1855`, `:1880`, `:1892`, `:1477`, `:2114`) are against
  `sources/common/runtime/bin__harness` as it stood in `7da9977`, and the round
  moved every one of them. A reader who follows them lands somewhere plausible
  and wrong, which is worse than having no reference. Its G2 count — "seventeen
  pattern/twin pairs", where `_counterfactual_patterns` has sixteen — is already
  corrected in the note at the top of that file; the line references are not.
- **Change** Either re-derive the line numbers against the current file, or state
  once, at the top, that every reference in the document is as of `7da9977` and
  name the command that re-derives them (`grep -n '^cmd_counterfactual()' …`).
  The second is cheaper and cannot drift.
- **Done when** no reference in the register sends a reader to a line that no
  longer holds what the register says it holds.

### R10 — the documents' counters have drifted from the code

- **Where** `docs/TOOLCHAIN.md` ("`harness/inspect.py` has eight checks",
  "Eight of its twelve checks are floor-related") and `docs/MANIFEST.md`
  ("Twenty-four sources, plus every skill under `sources/skills/` (twelve
  today)").
- **Why** `inspect.py` had thirteen checks before the previous round and has
  fourteen now; the source and skill counts are readings nobody has taken since
  they were written. This is the same defect as G12's fleet count, in a place
  that costs less: a reader trusts them and then cannot find what they describe.
- **Change** Count them from the code and correct them; where a count can be
  read from a module, prefer the module (the way `tests/test_doc_claims.py` reads
  the fleet count from `harness/registry.py`).
- **Done when** the counts match `len(inspect.inspect.__doc__)`'s subject, the
  `SOURCES` tuple and the folders under `sources/skills/` — or a test says so.

### R11 — the thirteen project commits are unpushed

- **Where** each project's `major/harness`, one commit ahead of
  `origin/major/harness`.
- **Why** The previous round was asked to land the regenerated files as a commit
  per project, and pushing is blocked in the environment it ran in. The commits
  are local, clean and correct; they are not on GitHub.
- **Change** Push them when the environment allows, or fold them into the
  `major/harness` merge. Do not rewrite them: they are ordinary commits on a
  branch whose remote exists.
- **Done when** `git status -sb` reports the branch in step with its remote in
  all thirteen.

### R12 — the cap decides how much of a diff is checked, and it is now cheap to raise

- **Where** `HARNESS_COUNTERFACTUAL_MAX` (12) and the warning at the end of
  `cmd_counterfactual`.
- **Why** The cap was set when a substitution cost a whole suite — 31 s on
  `updatronix-pro`. Since G9 it costs about 8 s there, so twelve substitutions
  are ~96 s of a 193 s command, and the coverage run is the floor the command
  cannot go below. On the whole-branch diff the cap is hit immediately: twelve
  checked of thirty-two executed. A gate that checks a third of what it found is
  a decision, not a default, and the number was chosen under the old cost.
- **Change** Decide it explicitly in `DESIGN.md` §5: the cap and the reason, with
  the current per-substitution cost. Either raise the default now that the cost
  moved, or keep it and make the report name what it did not check rather than
  only counting it.
- **Done when** §5 states the policy, and the report and the policy agree.

---

## 2. How to verify the round

1. `python3 -m unittest discover -s tests -t .` in the generator — green.
2. `./bin/harness sync --check` — "in sync" for all thirteen and the site root.
3. `./bin/harness lint` — zero findings, and the per-project times recorded in
   the commit message that changes any gate's cost.
4. R1–R5 each proved by a fixture or a deliberate probe, not by reading. R4 by
   two runs at once; R5 by a shifted file; R1 by a subset that fails on its own.
5. `bin/harness doctor` in a project still reports a seeded journal, and the
   repair still works — R4 and R5 change the files it reads.

---

## 3. What not to do

- **Do not lower the floor to make a gate pass.** `docs/TOOLCHAIN.md`,
  "The one notch the floor did not take", is the decision and its measurements;
  re-open it with numbers, not with a preference.
- **Do not weaken a gate to make an item cheap.** R1's answer is to prove the
  subset, not to stop running one; R12's is a stated policy, not a bigger cap
  nobody measured.
- **Do not hand-edit a generated file.** `bin/harness`, `sources/common/hooks/*`,
  `.config/*` and the fenced blocks are regenerated; the sources are the fix, and
  the generator's `pre-commit` will say so.
- **Do not bypass a hook.** If a gate is wrong, the gate's source is the fix, in
  a commit of its own, and the commit message says the gate was wrong.
- **Do not write a test that cannot fail** to close an item — that is the
  tautology the whole round before this one was about.
