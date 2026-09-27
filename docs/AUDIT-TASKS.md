# The generator audit — the register

Written 2026-09-27, after the round that closed `docs/GATES-ROUND-3-TASKS.md`
(S1–S8), in the generator checkout at `00c40cb`, with all thirteen projects
clean, in step with their remotes, and each carrying that round's adoption
commit.

Read `docs/GATES-ROUND-2-TASKS.md` §0 and `DESIGN.md` §4–§6 first: the gates
are the system this audit is auditing, and a finding here that contradicts
`DESIGN.md` is a finding about `DESIGN.md`.

Run it with `docs/AUDIT-PROMPT.md`, which carries the machine facts and the
commit discipline; the two files are a pair, the way the gate registers and
their prompts are.

**This register is closed.** Run 2026-09-27, it left the generator at `7cea7a4`
with every item done — `A1`–`A3`, `B1`–`B4`, `C1`–`C5` — and the fleet carrying
the round. Three of its claims are wrong, and they are wrong in the direction
that matters: each would send a reader to fix something that is not broken. Do
not act on them; the module and the ADR are the authority.

- **`A1`'s explanation of `stale-lock` is wrong.** "`composer.json` is rewritten
  by every `sync`" is false: `sync._write_generated` and `sync._apply_merge`
  return `UNCHANGED` without writing when the render matches. The clock was still
  the wrong question, and worse than the register says: measured with Composer's
  own `Locker::getContentHash`, **ten** of the thirteen locks did not record their
  manifest, not nine — `anrh-theme` was stale and unreported, because its two
  files share an mtime to the second. The ten were refreshed in their own
  projects (`bin/harness exec composer update --lock`, two lines each), and the
  check reads the lock's `content-hash` now (ADR 0021).
- **`B1`'s "delete an include and the suite stays green" is wrong.** Measured:
  `level: 8` → `level: 6` and an include removed both failed the suite already,
  through literals copied into `tests/test_sources.py`. The real defect is the one
  the register's *Why* names: `harness/inspect.py`'s constants were compared to
  nothing, so the two declarations could drift. The template tests read the
  constants now, and the file they check is named in the failure.
- **`B2`'s "nothing says so" is wrong.** Measured: a hand edit to
  `../.reasonix/skills/fleet/SKILL.md` was already reported, by name, as
  `site root: … is drift` — `sync --check`'s pass, which `doctor` runs. What was
  missing is the manifest reading, and it is the second half of that check now.

One more thing a reader should not expect: `git show HEAD:.githooks/pre-commit |
grep -c doctor` is still `0` after `C5`. The check subset rides in the generator's
suite (`tests/test_fleet_state.py`) rather than in the hook, which is the
register's second option and the one a project's `--no-verify` cannot skip.

**Every item's *Done when* is the acceptance test.** Do not mark one done from
reading the code. Seven of the items below are guards, which means their subject
is currently clean and their terminal proof is *deliberately breaking it and
watching the guard fire* — a guard nobody has seen fail is not a guard.

The round registers are `R` and `S`; the items here are `A` (health), `B`
(consistency) and `C` (guards).

---

## 0. The state you are inheriting, and how to check it

Measured at `00c40cb`, all of it re-runnable:

| claim | command |
|---|---|
| the generator's suite is green | `python3 -m unittest discover -s tests -t .` — 559 tests |
| the fleet is in sync | `./bin/harness sync --check` — "in sync" for thirteen and the site root |
| every project is in step with its remote | `git -C wp-content/plugins/<slug> status -sb` — `## major/harness...origin/major/harness`, nothing ahead, nothing dirty |
| `doctor` reports **21** findings | `./bin/harness doctor` — 3 `tracked-but-ignored`, 9 `stale-lock`, 9 `replicated` |
| the generator's own gate never runs `doctor` | `git show HEAD:.githooks/pre-commit \| grep -c doctor` — `0` |
| the floor is declared in `sources/php/` **and** in `harness/inspect.py`, and the two are compared nowhere | `grep -rn 'PHPSTAN_FLOOR_INCLUDES' tests/ harness/` — the only hits are `harness/inspect.py` and fixtures built *from* it |
| the site root's generated files are compared to their manifest by nothing | `grep -rn 'DEFAULT_SITE' tests/*.py` — the registry and the fleet count, never a sync |
| the `<=` pattern matches inside `<=>` | the probe under C1 |
| the two gates classify separately and a round only runs one | the probe under C2 |
| the `wp_update_*` shims answer more eagerly than Core does | the probe under C3 |
| `.reasonix/` is tracked nowhere in the generator | `git ls-files .reasonix \| wc -l` — `0`, with `../.reasonix/skills/{fleet,harness}/SKILL.md` on disk |
| the registers' line references are dated, or are not | `grep -c 'as it stood at' docs/GATES-*.md`, and `grep -oE ':[0-9]{3,4}' docs/GATES-*.md \| wc -l` — 24 references in `GATES-TASKS.md` (note present), 14 in `GATES-ROUND-2-TASKS.md` (note present), 0 in `GATES-ROUND-3-TASKS.md` |

`DESIGN.md` §5 is the current design for the gates and `docs/TOOLCHAIN.md` for
the floor; where this document and either of them disagree, they win and this
file is the bug.

---

## A. Health — what the generator already reports, and what nobody has fixed

`doctor` reports and never fails. That is the right choice for a check that
fires in front of thirteen repositories, and it is also why 21 findings are
sitting in a fleet whose last register called itself finished: nothing in the
generator's gate runs `doctor`, and no round register asks for it. These three
items are the triage that was never done.

### A1 — twenty-one findings nobody has read

- **Where** `harness doctor` (the generator's own), which prints them.
- **Why** Measured at `00c40cb`: three `tracked-but-ignored`, nine `stale-lock`,
  nine `replicated … (DIVERGED, <sha>)`. Each is a *declaration and its use
  disagreeing*, which is the class `harness/inspect.py` exists for — and the
  fleet has drifted back into it while every project's own gates stayed green.
  R8 was the same shape for `.reasonix/`, and it was fixed by untracking twelve
  files; nothing stopped the next three.
- **Change** Take each finding and finish it one of two ways. Either it is a
  defect — fix it in the project — or it is a standing decision, and then say so
  where the *check* can read it, not in a report. `stale-lock`'s nine are the
  interesting ones: `composer.json` is rewritten by every `sync`, so its mtime is
  newer than the lock's from that moment on, and the check reports a clock
  rather than an out-of-date lock. Decide whether that is the check being wrong
  (compare content, or skip a file the merge owns) or the projects being wrong
  (`composer update --lock` in each), and write the decision next to the check.
- **Done when** `bin/harness doctor` in the generator prints no `!` line, or
  every line it prints names the decision that keeps it there — and the check
  that prints it carries the same decision in a comment.

### A2 — the nine `tracked-but-ignored` are new instances of R8's shape

- **Where** `updatronix` and `updatronix-pro` (`.ignore`), `zenpress`
  (`.agents/tasks/README.md`).
- **Why** R8's fix was right and its check still works — it is firing. What R8
  did not build is anything that keeps the fleet out of the state: the check is
  run by `doctor`, `doctor` is run by hand, and the three files arrived after the
  round that untracked twelve.
- **Change** Untrack them, as R8 did — they are local by the projects' own rules.
  Then make the recurrence visible without a hand-run command: see C5.
- **Done when** `git -C wp-content/plugins/<slug> ls-files --error-unmatch
  <file>` fails for each of the three, the files are still on disk, and C5's gate
  would have caught them.

### A3 — the nine `replicated … DIVERGED` copies

- **Where** `doctor`'s replication report: `updatronix`, `anrh-theme` (twice),
  `atelierdudome-theme`, `holdmywp-theme`, `holidayinarles-theme`,
  `le-bal-des-temps-daeli-theme`, `peashup-theme`, `trolinenn-theme`.
- **Why** These are other checkouts of the same repositories elsewhere on this
  machine (`~/Local Sites/…`, `~/_DDEV/<site>/…`), and each has diverged from
  what the generator now generates. Two of them are `Local Sites` installs that
  this generator has never been told about; the rest are the sites the themes
  ship to. The report is honest and the *conclusion* is not written anywhere: a
  reader cannot tell whether a diverged replica is a stale copy to delete, a site
  awaiting an adoption, or a checkout that should be in `rollout.toml`.
- **Change** State the rule in one place — what the generator is answerable for
  and what it merely observes — and make the report say which each replica is:
  nearest `rollout.toml` stage, or "not in the rollout". Do not fix the copies;
  fix the ambiguity.
- **Done when** each `replicated` line names whether the generator owns that copy,
  and `rollout.toml` and the report agree on which projects have one.

---

## B. Consistency — declarations that disagree

### B1 — the floor is declared three times, and two of the three are compared to nothing

- **Where** `sources/php/phpstan.neon` (`level: 8` and the three `includes`),
  `sources/php/config__phpcs.xml` (the three `<rule ref>`),
  `harness/inspect.py` (`PHPSTAN_LEVEL_FLOOR`, `PHPSTAN_FLOOR_INCLUDES`,
  `PHPCS_FLOOR_RULES`), and `docs/TOOLCHAIN.md` in prose.
- **Why** `tests/test_inspect.py` builds its fixtures *from* the constants
  (`:359`, `:386`), so the check agrees with itself: delete an include from
  `sources/php/phpstan.neon` and the suite stays green while the check keeps
  passing a ruleset that lost the floor. Measured: no hit for either constant
  outside `harness/inspect.py` and the fixtures. This is ADR 0017's defect one
  level up — the package installed and unreferenced was fixed in the *generated*
  config; the *template* that generates it has no such guard.
- **Change** Read the template and assert the floor is in it: every entry of
  `PHPSTAN_FLOOR_INCLUDES` appears in `sources/php/phpstan.neon`, every entry of
  `PHPCS_FLOOR_RULES` in `sources/php/config__phpcs.xml`, and the level is
  `PHPSTAN_LEVEL_FLOOR`. Deriving the tuples from the template is the other
  answer and is better if the template is the declaration; pick one and say which
  in the comment. `sources/php/phpstan.neon`'s own header already claims "the
  level and the three includes are the fleet's floor" — make that claim checked.
- **Done when** deleting an include from `sources/php/phpstan.neon`, or lowering
  the level there, fails the generator's suite; and the check that fails names
  the template.

### B2 — the generator's own generated files are the one set nothing checks

- **Where** the site root: `../.harness/manifest.json` (`"kind": "site"`, three
  entries — `AGENTS.md` and the two `.reasonix/skills/` mirrors), against
  `harness/inspect.py::_generated_files_match_the_manifest`.
- **Why** S5 added the check that hashes a project's generated files against its
  own manifest. It runs per project, and the site root is not a project —
  `load_projects` excludes it. So the generator can hand itself a hand-edited or
  stale `AGENTS.md` and nothing says so, and `AGENTS.md` is the first file a
  session reads. Measured: `.reasonix/` is tracked nowhere in the generator
  (correct) and its two skills are written by `sync` into the site root; no test
  syncs the site root and compares anything (`test_cli.py` has only the `--site`
  flag-shadowing test).
- **Change** Extend the check to the site root — the same walk, the manifest at
  the site root, `owned` and `mirror` classes only. It has to stay silent on a
  directory with no manifest, and it must not fire on the `block` class, whose
  whole point is that the project half is the project's.
- **Done when** a hand-edit to `../.reasonix/skills/fleet/SKILL.md` is reported by
  name, an unmodified site root is not, and a site root with no manifest is
  silent.

### B3 — a `sources/` template that ships nowhere

- **Where** `harness/sources.py` (`SOURCES`, 24 entries) against the thirteen
  projects' manifests.
- **Why** Measured today: every source's destination appears in at least one
  project manifest, so this is a **guard, not a repair** — say so in the commit
  message rather than implying a finding. What makes it worth building is the
  shape it catches: `script-target` catches a `package.json` naming a file the
  project does not have, one level up from the file; this catches a *source*
  whose condition can never hold, whose template then silently stops shipping —
  and nothing in `sources.py`'s own validation would notice, because a source
  with a false condition is a legal source.
- **Change** A test that renders `for_project` over the registry and asserts
  every `SOURCE` destination appears in at least one manifest, naming the ones
  that do not. Read the registry, not a list — the fleet count is already read
  that way by `tests/test_doc_claims.py`.
- **Done when** commenting out a `scope` or a `condition` so a source can no
  longer ship fails the suite and names the template.

### B4 — two files called `bin/harness`

- **Where** `harness/bin/harness` (the five-line launcher:
  `exec env PYTHONPATH=… python3 -m harness`) and
  `sources/common/runtime/bin__harness` (the runtime `sync` renders into every
  project as `bin/harness`).
- **Why** S1, S2, S6, S7 and S8 all say "`bin/harness`" and mean the *runtime*,
  whose file in this checkout is named `bin__harness`; the file actually called
  `bin/harness` here is the launcher and is a different program. A session that
  greps for the name finds the launcher first, in the generator's own `bin/`.
  Measured: both exist; the launcher answers `bin/harness doctor` with the
  *generator's* doctor, and a project's `bin/harness doctor` is the runtime's —
  which is why S6 needed to say "in `doctor` **and** in `inspect.py`".
- **Change** Make the two unmistakable. The runtime template must not carry an
  execute bit (it is rendered, and the rendered copy gets one from `sync`), and
  `AGENTS.md` — the file a session reads first — must say which file a round
  register means when it names `bin/harness`.
- **Done when** `chmod +x sources/common/runtime/bin__harness` fails the suite,
  and `AGENTS.md` names the template and the launcher and says which one a gate
  round means.

---

## C. Guards — the defect classes this fleet keeps producing

### C1 — the `<=` pattern matches inside `<=>`

- **Where** `_counterfactual_patterns` in `sources/common/runtime/bin__harness`,
  the `<= -> <` pair; measured on `updatronix`.
- **Why** The list's own comment says bare `<` and `>` are absent because they
  also occur in `=>` and `->`. `<=` occurs in `<=>`, which the comment does not
  cover, and the substitution changes the *kind* of operator. Probe:

  ```bash
  sed -n '190p' wp-content/plugins/updatronix/inc/classes/class-updatronix-security.php
  #   usort( $path_prefixes, static fn ( string $a, string $b ): int => strlen( $b ) <=> strlen( $a ) );
  # the gate substitutes the first `<=` on the line, so it becomes
  #   … => strlen( $b ) <> strlen( $a ) );
  cd wp-content/plugins/updatronix && ./bin/harness exec php -l inc/classes/class-updatronix-security.php
  #   No syntax errors detected
  ```

  So `php -l` accepts the mutant, the gate checks a different operator, and the
  line is reported as a survivor — a finding that is not one, in the command
  whose whole job is to produce findings. It is S1's class with the substitution
  in the wrong *operator* rather than the wrong region, and it is invisible in
  `updatronix-pro`, which has no spaceship operator.
- **Change** Refuse a `<=` that is part of `<=>` — the match must not be followed
  by `>` — and count the line the way `comment_only` and `outside_code` count
  what the gate did not ask about, because a line the gate did not ask about has
  to be a number rather than a survivor. Do not remove the `<=` pair: it is the
  right substitution for a real `<=`, and `updatronix` carries both, on different lines.
- **Done when** a probe shows a line carrying only `<=>` is not asked about (or
  is counted), a line carrying a real `<=` and a `<=>` is substituted at the real
  one, and both are pinned in `tests/test_runtime.py`.

### C2 — one line, two classifications, and a round runs one of them

- **Where** `DESIGN.md` §5, the `// counterfactual: equivalent` marker and
  `@infection-ignore-all`; measured on `updatronix`.
- **Why** S3's Done-when is "a change to each swept line passes **both** gates",
  and the first push of that work was refused by the second one: `bin/harness
  mutation` put the covered MSI at **69 %** against a 70 % floor, 36 mutants, 25
  killed, **11 escaped** — and every escaped mutant was a `TrueValue`,
  `CastString`, `Coalesce` or `Foreach_` twin on a line the counterfactual had
  just classified. The two mechanisms have different mutator sets and different
  granularity; a line classified for one is not classified for the other, and
  nothing said so. The project-side fix is R7's `// @infection-ignore-all.`,
  statement-granular, which is the granularity Infection reads.
- **Change** Two halves. State the pairing where the author reads it —
  `DESIGN.md` §5 and `sources/skills/test-author/SKILL.md` — that the marker is
  one gate's claim and `@infection-ignore-all` is the other's, and that a sweep
  runs both. And make the run say it: when a line is reported `CLASSIFIED
  equivalent` and the project has an Infection config and the line carries no
  `@infection-ignore-all`, print one line naming the other gate. A report, not a
  failure — the gate that can decide is `mutation`, and it is the gate the round
  forgot to run.
- **Done when** a fixture shows the note on a classified line without the
  annotation and no note with it, and a reader of §5 can find the sentence that
  says which mechanism owns which claim.

### C3 — a stub that answers more eagerly than Core deletes a branch

- **Where** each project's `tests/bootstrap.php`; the `wp_update_plugins()`,
  `wp_update_themes()` and `wp_version_check()` shims specifically.
- **Why** Measured while sweeping `updatronix-pro`: seven survivors were on
  `is_object( $t ) && isset( $t->last_checked )` guards and the three-fold
  conjunction that follows, and the suite could not see them because the shims
  write `last_checked` unconditionally where Core returns early on a recent one.
  The check had to be made visible by seeding the transient in the legacy single
  slot the keyed store does not hold. `sources/skills/test-author/SKILL.md`
  already carries the rule — "a stub for a WordPress function must answer, the
  way core does, the input shapes the code under test guards against" — and
  nothing reads a project's bootstrap to see whether it holds. This is the
  oracle problem in the one file the harness never looks at.
- **Change** A check in `harness/inspect.py` for the specific shape that cost
  this round: a project whose bootstrap defines `wp_update_plugins`,
  `wp_update_themes` or `wp_version_check` in a way that writes `last_checked`
  without first reading it. Report it; do not fail the project's push, for the
  same reason every check here reports. Say `test-author/SKILL.md` in the
  finding, the way `phpcs-floor` says `docs/TOOLCHAIN.md`.
- **Done when** a fixture whose `wp_update_plugins()` writes `last_checked`
  before reading it is reported, a fixture that reads it first is not, and a
  project with no such shim is silent.

### C4 — a register's line references are dated notes nobody checks

- **Where** `docs/GATES-TASKS.md` (24 references, note present),
  `docs/GATES-ROUND-2-TASKS.md` (14 references, note present),
  `docs/GATES-ROUND-3-TASKS.md` (0 references — nothing to date, and say so).
- **Why** R9 and S8 were both this item, and S8's *premise* was itself wrong: the
  register said the round-two references were readings at `cc3efd5`, and a probe
  showed they are at `ba682d1` (`git show ba682d1:sources/common/runtime/bin__harness
  | sed -n '1873p'` is R1's `if [[ "$coverage_status" -ne 0 ]]`; the same at
  `cc3efd5` is a different line). A note that nothing verifies is prose, and
  prose is what failed twice.
- **Change** A test that every `docs/GATES-*TASKS.md` which carries a `:<line>`
  reference also carries a note naming a commit **that resolves in this
  repository** and the command that re-derives the reference. A register with no
  references is exempt but must say so. Do not try to assert the references are
  *correct* — that is what a probe is for; assert the note exists and its commit
  is real, which is the part that keeps failing.
- **Done when** deleting the note from `docs/GATES-ROUND-2-TASKS.md` fails the
  suite, naming the file, and a note naming a commit that does not resolve fails
  it too.

### C5 — the generator's gate does not run the checks it ships

- **Where** `.githooks/pre-commit` (the suite and `sync --check`) against
  `harness doctor`.
- **Why** Measured: `git show HEAD:.githooks/pre-commit | grep -c doctor` is `0`,
  and `doctor` is the only caller of `harness/inspect.py`'s eighteen checks,
  `audit_skills`, the replication report and the rollout. So the fleet's
  declaration-versus-reality checks — the ones that caught every defect
  `docs/MANIFEST.md` §5 lists — run only when a human types `doctor`, while the
  generator's own gate runs a suite that cannot see a project at all. A1's 21
  findings are the measurement of what that costs.
- **Change** Once A1 and A2 are resolved, put the check subset in the way of a
  commit: either `doctor` itself in `pre-commit`, with its cost measured the way
  `pre-push`'s budget was, or a suite test that runs `inspect` over every project
  in the registry and asserts no findings. The second is cheaper and is the one
  that cannot be skipped by a `--no-verify` on a project. Whichever you pick,
  the fleet's own gate must be able to disagree with the fleet.
- **Done when** hand-editing a project's `.config/phpstan.neon` to drop an
  include makes the generator's gate fail without anyone running `doctor` — and
  the commit message carries the measurement of what the added stage costs.

---

## 2. How to verify the audit

1. `python3 -m unittest discover -s tests -t .` in the generator — green.
2. `./bin/harness sync --check` — "in sync" for all thirteen and the site root.
3. `./bin/harness doctor` — the A1 triage's outcome, every remaining line
   carrying its decision.
4. `./bin/harness lint` — thirteen projects, no findings, with the per-project
   times in the commit message that changes any check's cost.
5. Every B and C item by fixture, and the terminal proof of each guard by
   *breaking the thing it guards* and watching it fire. Not by reading.
6. In a real project: C1's probe on `updatronix`'s `<=>` line, and C2's by
   sweeping one line that carries a `// counterfactual: equivalent` marker and
   running **both** gates on it.

## 3. What not to do

- **Do not fix a finding by deleting the check.** A1's nine `stale-lock` may
  well be the check being wrong, and the answer is then a decision written next
  to the check — with the measurement under it — not a check quietly dropped.
  `docs/TOOLCHAIN.md`, "Raising the floor", is what a decision of this shape
  looks like when it is recorded.
- **Do not add a guard whose subject is dirty.** A guard for a class that is
  currently broken goes green only by exempting itself. Fix the instance, then
  build the guard, and say in the commit message which of the two you did.
- **Do not lower the floor, weaken a gate or widen a threshold to make an item
  cheap.** `DESIGN.md` §5 and `docs/TOOLCHAIN.md` carry the decisions and their
  numbers; re-open one with a measurement, not a preference.
- **Do not hand-edit a generated file.** `bin/harness`, the hooks, `.config/*`
  and the fenced blocks are regenerated; the sources are the fix, and the
  generator's `pre-commit` will say so.
- **Do not bypass a hook.** If a gate is wrong, the gate's source is the fix, in
  a commit of its own, and the commit message says the gate was wrong.
- **Do not write a test that cannot fail** to close an item — the guards here
  are exactly the kind that pass for the wrong reason, and the round before the
  last one was about nothing else.
