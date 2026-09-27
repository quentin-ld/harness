# Gate satisfiability — the register

Measured 2026-09-27, in the session that took the fleet's thirteen projects onto
`major/harness`. Read with `DESIGN.md` §5 (the gates) and §6 (the toolchain),
`docs/TOOLCHAIN.md` ("The floor", "Raising the floor", "The raise to the
published maximum"), `docs/MANIFEST.md` §3 and §4, and
`sources/skills/test-author/SKILL.md`. Where this document disagrees with
`DESIGN.md`, `DESIGN.md` wins and this is the bug.

The work order that runs this register is `docs/GATES-PROMPT.md`.

**Round two is `docs/GATES-ROUND-2-TASKS.md`, run by
`docs/GATES-ROUND-2-PROMPT.md`.** This register is closed; its §0 verdict and
§1 evidence are what round two is measured against, and one claim in it (§2, G2's
"seventeen pattern/twin pairs") is wrong — the list has sixteen, and
`tests/test_runtime.py` is now the authority.

**Every line reference in this document is a reading of
`sources/common/runtime/bin__harness` as it stood at `7da9977`, and nothing
rebases them.** The round that closed this register moved nearly every one of
them, so a reference here is a *name* and a historical position rather than a
place to open. To place one against the file as it is now, ask the file:
`git show 7da9977:sources/common/runtime/bin__harness | sed -n '<n>p'` is what the
number described, and `grep -n '^cmd_counterfactual()' …` — or the name of the
function the reference sits in — is where that function is today. Counting lines
in this document instead of asking the file is how it went stale the first time.

---

## 0. The question

**Does the floor produce findings that cannot be satisfied?**

No rule of the floor is unsatisfiable by itself. Every finding the raise
produced had a correct fix, including the two real defects in `updatronix`
(`WP_Upgrader_Skin::$plugin` and `::$theme`, read through `isset()`).

What is unsatisfiable is one *shape*, and it is a property of the floor **and**
the gates together:

> A line whose fix is a `(bool)` cast on an operand that is only ever an `int`,
> a `bool`, an `array`, `null`, or a numeric string.

For that operand, `(bool) $x` and `(int) $x` have the same truthiness, so
`bin/harness counterfactual`'s `(bool)` → `(int)` substitution is *equivalent*,
and Infection's `CastBool` (the removal) is equivalent in a condition too.
Equivalent mutations cannot be killed honestly, so the line cannot be made to
pass. It is not the value of the finding that is wrong — it is that the fix the
strict rules push you to is *observationally identical* to its twin.

**The ceiling.** The floor as it stands — level 8, `phpstan-wordpress`,
`phpstan-strict-rules`, `phpstan-deprecation-rules`, `phpVersion`, and on the
PHPCS side `WordPress` + `PHPCompatibilityWP` + `VariableAnalysis` — is the
maximum that is still satisfiable. It stays satisfiable on one condition, which
is a documentation and policy decision rather than a level:

1. **the idiom is written down** (G1): when the operand's type is known and is
   not string-like, the fix is an explicit comparison (`0 !== $x`, `'' !== $x`,
   `null !== $v`, `count( $x ) > 0`), never a bare `(bool)`; and
2. **the gates accept a classified equivalent** (G3, G4), which is what
   `sources/skills/test-author/SKILL.md` already demands of the author — the
   skill requires every survivor to be classified, the gates currently fail on
   any survivor and count every unkillable mutant as a hole.

If both are refused, exactly one notch comes off, and nothing else needs to
move: `strictRules.booleansInConditions: false` (and its sibling
`strictRules.booleansInLoopConditions: false`) in `sources/php/phpstan.neon`.
Those two parameters gate the eight rules in
`vendor/phpstan/phpstan-strict-rules/src/Rules/BooleansInConditions/` — the
`if.condNotBoolean`, `elseif.condNotBoolean`, `ternary.condNotBoolean`,
`booleanNot.exprNotBoolean`, `booleanAnd.*NotBoolean`, `booleanOr.*NotBoolean`
and the two loop variants — and they are the only family in the floor whose
canonical fix is a cast whose twin is unobservable.

No other rule needs to move, and each is named here so the decision is not
re-taken later:

| rule / rule set | its canonical fix | its counterfactual or mutation twin | verdict |
|---|---|---|---|
| `===` / `!==` (loose comparison, `disallowedLooseComparison`) | a strict comparison | `===` ↔ `!==` | killable — the twin changes the branch |
| `empty.notAllowed` | `! empty( $x )` → an explicit comparison, or `! (bool) ( $x ?? null )` for a nullable operand | `(bool)` → `(int)`; `!==` → `===` | killable **when the comparison is used**, or when the operand can be a non-numeric string (a fixture reaches it) |
| `cast.useless` | remove the cast, or decide it in the project seed (`treatPhpDocTypesAsCertain: false`) | — | killable, or a documented project decision |
| `strictArrayFilter` | pass the callback | the callback is new code | killable |
| `varTag.type`, `property.notFound` | correct the annotation, or `property_exists()` | — | killable |
| `deprecation-rules` | swap the API | the swap is the change | killable |
| `PHPCompatibilityWP`, `VariableAnalysis` | code, not configuration | — | no interaction with mutation |
| `phpstan` level 9 (`checkExplicitMixed`) | guards and casts on `mixed` | `(string)` → `(int)` **is** observable on a `mixed` operand | satisfiable in principle, **unmeasured** — measure it first per "Raising the floor" step 3 |

---

## 1. The interaction, precisely

1. `sources/php/phpstan.neon` includes `phpstan-strict-rules`, level 8.
2. `strictRules.booleansInConditions` (on by default through
   `strictRules.allRules`) reports a non-boolean operand in `if`, `elseif`,
   `while`, `do-while`, `?:`, `!`, `&&`, `||`.
3. The two ways to satisfy it are an explicit comparison or a `(bool)` cast.
   The cast is what the fleet's existing code carries — the migration produced
   it, and the twelve projects that were already on the floor show it
   (`if ( (bool) ( $item->plugin ?? null ) )`).
4. `bin/harness counterfactual` applies the first pattern of
   `_counterfactual_patterns` that the line contains. On a line whose only
   pattern is `(bool)`, that is `(bool)` → `(int)`.
5. `bin/harness mutation` (Infection, `--git-diff-lines`, base `origin/HEAD`)
   mutates the same changed lines, and `CastBool` removes the cast.

Steps 3–5 are individually reasonable and jointly unsatisfiable for the operand
shapes in §0. Measured in the session, per line:

| file | line | what the fix was | twin | outcome |
|---|---|---|---|---|
| `updatronix …/class-updatronix-autoupdatedelay.php` | 123 | `(bool) $days ? …` | `(int)` | **unsatisfiable** → reformulated to `0 !== $days ? …` |
| `updatronix …/class-updatronix-security.php` | 147 | `(bool) $clean ? …` | `(int)` | satisfiable → the fixture must carry a **letter-leading** version (`v1.2.3`), not `1.2.3-beta.4` |
| `updatronix-pro …/class-updatronix-pro-license-handler.php` | 114 | `! (bool) ( $x ?? null ) \|\| ! is_array( $x )` | `\|\|` → `&&` | **unsatisfiable in place** → every read after the guard is `??`-guarded, so both spellings reach the same silent return; split into two `return`s (`! is_array()` then `count( $x ) < 1`) |
| `updatronix-pro …/class-updatronix-pro-license-storage.php` | 125 | same shape | `\|\|` → `&&` | satisfiable → the test bootstrap's `wp_parse_args()` stub was swallowing the non-array case the guard exists for (G13) |

Two further consequences of the same coupling, both paid for in the session:

- A **sweep** (a mechanical fix across many lines, which is what a floor raise
  forces) inflates the diff-scoped mutant count: `updatronix`'s one file went
  from 14 mutants to 67, and the covered MSI fell from 92 % to 58 % with no test
  regression at all. The tests that brought it back to 82 % are part of the
  sweep's cost, not of the feature.
- **Killing a `bin/harness counterfactual` run leaves its substitution in the
  working tree.** The command copies the pre-image to `$work/current`
  (`sources/common/runtime/bin__harness:1846`), edits the project's real file
  with `sed -i` (`:1855`), restores after the check (`:1856`, `:1863`, `:1880`)
  and traps `EXIT` only (`:1838`, which also deletes the pre-image). A SIGKILL
  or SIGTERM in that window leaves the file mutated. Observed: `(bool) preg_match(`
  became `(int) preg_match(` in
  `inc/classes/class-updatronix-core-update-log-versions.php`; the next `lint`
  reported a phantom finding and the next counterfactual a phantom survivor, and
  both were chased before the real cause was found. The mutation command already
  traps `EXIT INT TERM` (`:1477`), and the packager does too (`:2114`) — the
  counterfactual is the one that does not.

---

## 2. The register

Each item: where, why, the change, and what makes it done.

### G1 — Write the fix idiom down

- **Where** `docs/TOOLCHAIN.md` (a new subsection under "The floor"), linked
  from `sources/skills/test-author/SKILL.md`.
- **Why** §0: the cast and the comparison are both accepted by the rules and
  only one is testable. Three lines had to be rewritten in the session to find
  that out, one at a time.
- **Change** State the rule and its reason: *a condition whose operand is a
  known non-string gets the comparison; the cast is for a `mixed` or unknown
  operand, and only where a test can reach a non-numeric string.* Give the four
  shapes (`int` → `0 !== $x`, `string` → `'' !== $x`, nullable → `null !== $x`,
  array → `count( $x ) > 0` or `array() === $x`).
- **Done when** the subsection exists, `test-author` links to it, and a grep of
  the session's four reformed lines matches it.

### G2 — Publish the substitution list where the code is written

- **Where** `sources/skills/test-author/SKILL.md`, next to the "step five"
  worked example; `sources/common/runtime/bin__harness:1613`
  (`_counterfactual_patterns`) is the source of truth.
- **Why** An author cannot avoid a substitution they have not seen. The list is
  seventeen pattern/twin pairs, ordered, first match wins — the ordering is what
  decided that `updatronix`'s line 336 was never substituted at all (its `false`
  matched before its `(bool)`).
- **Change** A table of pattern, twin, and one operand shape where the twin is
  **not** equivalent (i.e. where a test can kill it).
- **Done when** the table is in the skill, and a test in the generator's suite
  fails if a pattern is added to or removed from `_counterfactual_patterns`
  without the table changing.

### G3 — Let the counterfactual accept a classified equivalent

- **Where** `bin/harness counterfactual` (`sources/common/runtime/bin__harness`,
  from `:1680`), and the report line at `:1892`.
- **Why** `sources/skills/test-author/SKILL.md` requires every survivor to be
  classified as equivalent, unreachable or a gap, and to be written where the
  next person finds it. The gate offers no such place, so a correctly classified
  equivalent fails the push and the classification goes nowhere.
- **Change** An inline marker on the changed line — `// counterfactual:
  equivalent — <reason>` — makes the command report the line as *classified*
  rather than *survived*, and count it separately in the summary. An
  **unclassified** survivor still fails, exactly as today.
- **Done when** a marked line reports as classified and the gate passes; an
  unmarked equivalent still fails; the marker's reason is echoed in the output
  so a reviewer sees the claim.

### G4 — Name the equivalent classes mutation is expected to survive

- **Where** `bin/harness mutation` (`:1389`) and `DESIGN.md` §5.
- **Why** The floor is `--min-msi=70 --min-covered-msi=80` on the *diff's*
  mutants (`:1519`, `:1520`). A sweep spends that margin on unkillable mutants:
  `CastBool` removal on any `(bool)` in a condition, `(string)` on a
  concatenation operand, an integer clamp that sits behind another clamp
  (`updatronix`'s `max( 1, min( 365, … ) )` behind the sanitizer's own clamp —
  five mutants, all equivalent). The session ended at 82 % and 99 % by keeping
  the margin, and by classifying the rest in the test files.
- **Change** Either report the surviving mutator names grouped in the summary so
  the margin is legible, or record the two decisions explicitly: the MSI floor
  absorbs equivalent mutants by design, and the classification lives in the test
  file that covers the line. Not both silently.
- **Done when** `DESIGN.md` §5 says which of the two it is.

### G5 — Record the floor decision, whichever way it goes

- **Where** `docs/TOOLCHAIN.md` (the raise section) and, if the floor changes,
  an ADR beside 0017/0018.
- **Why** §0. `strictRules.booleansInConditions` is the one unsatisfiable lever;
  leaving the decision implicit is how `updatronix` reached 167 findings.
- **Change** Keep the rule and adopt G1/G3, or set
  `strictRules.booleansInConditions: false` and `strictRules.booleansInLoopConditions:
  false` in `sources/php/phpstan.neon` with the reason. Say which, and say why.
- **Done when** the decision is in the document that owns the floor, with the
  session's measurements cited.

### G6 — Make the counterfactual's substitution crash-safe

- **Where** `sources/common/runtime/bin__harness`, `cmd_counterfactual`
  (`:1680`–`:1900`).
- **Why** §1: the pre-image is deleted by the `EXIT` trap (`:1838`) and the
  project's real file carries the substitution between `:1855` and `:1880`. A
  kill in that window mutates a project's source, and the next run cannot tell.
- **Change** (a) trap `INT TERM HUP` as `cmd_mutation` already does (`:1477`);
  (b) write the pre-image line to a journal under `.cache/` (ignored in every
  project) before the `sed -i`; (c) at startup, if a journal exists, restore it
  and say so before doing anything else; (d) name the journal path in the
  failure output.
- **Done when** a run killed between the substitution and the restore leaves a
  tree the *next* run repairs by itself, and the command is idempotent. Prove it
  with a deliberate kill, not by reading the code.

### G7 — Let `doctor` report a tree a killed run left mutated

- **Where** `bin/harness doctor` (`sources/common/runtime/bin__harness`) and
  `harness/inspect.py`.
- **Why** A phantom finding costs more than the bug: it was chased through two
  gate runs in the session before the journal was found.
- **Change** `doctor` reports a stale counterfactual journal, and names the
  command that repairs it.
- **Done when** a seeded journal makes `doctor` say so, and the message names
  `bin/harness counterfactual`.

### G8 — Measure and report the pre-push budget

- **Where** `sources/common/hooks/pre-push:2` ("budget < 90 s") and the hook body
  (`:14`, `:28`, `:42`).
- **Why** The header states a budget nothing measures. Measured in the session:
  ~35 s for `updatronix`, and ~10 minutes for `updatronix-pro`, whose 148 tests
  run under `@runTestsInSeparateProcesses` (a 36 s suite) and are therefore run
  twelve times by the counterfactual. `pre-commit` reports its 10 s budget
  (`pre-commit`'s own tail), `pre-push` reports nothing.
- **Change** Report elapsed time against the stated target, the way `pre-commit`
  does, and set the target from a measurement rather than from an aspiration.
- **Done when** the hook prints the line, and the target in the header matches
  what the fleet actually costs.

### G9 — Stop the counterfactual paying `12 × the whole suite`

- **Where** `sources/common/runtime/bin__harness`, the substitution window in
  `cmd_counterfactual` (`:1855` substitutes, the suite runs, `:1880` restores).
- **Why** It already collects a coverage report to decide which changed lines
  the suite executes; the same report identifies *which tests* cover each line,
  and nothing uses that half of it. Infection has the same optimisation
  (`--only-covering-test-cases`) and the harness's own `cmd_mutation` never
  passes it.
- **Change** Run the covering tests for each substitution instead of the whole
  suite, with the full suite as the fallback when the coverage report does not
  name any.
- **Done when** the counterfactual's cost is measured before and after on
  `updatronix-pro` (the worst case in the fleet) and the numbers are in the
  commit message.

### G10 — Record the two scopes that made the session expensive

- **Where** `DESIGN.md` §5.
- **Why** Both are deliberate and both surprise an author: mutation is scoped to
  the *diff* (`--git-diff-lines`, base `origin/HEAD`), so a sweep's cost is
  proportional to the sweep; the counterfactual checks a *sample* of the diff
  (`HARNESS_COUNTERFACTUAL_MAX`, 12 by default) and says so only at the end.
- **Change** Two paragraphs in §5: what a sweep costs, and what the cap means
  for a large diff.
- **Done when** §5 states both, with the measured numbers from this session.

### G11 — Add "re-measure the fleet" to the raise process

- **Where** `docs/TOOLCHAIN.md` "Raising the floor" (`:424`), and a fleet-wide
  command in the generator (`harness/cli.py`, beside `sync` and `doctor`).
- **Why** The raise's step 3 measures **before** the pass
  (`docs/TOOLCHAIN.md:321`), and no step measures **after** it. Both passes
  therefore "completed" while `updatronix` still carried 167 PHPStan findings and
  `anrh-theme` 54; `bin/harness lint` had never been run on either, so only
  `pre-push` found them, one project at a time, while pushing.
- **Change** A command that loops the registry and runs each project's
  `bin/harness lint`, reporting per project and exiting non-zero on any finding.
  Make it step 5 of "Raising the floor".
- **Done when** the command exists, the document names it, and a deliberately
  broken project makes the fleet command fail.

### G12 — Fix the fleet count in the raise documentation

- **Where** `docs/TOOLCHAIN.md`, "Raising the floor" — "Measure it against all
  seven projects", twice, plus one more elsewhere in the same section.
- **Why** The fleet is thirteen projects plus the site root, as `AGENTS.md`'s
  table says. A process step that names the wrong fleet is a step that gets
  skipped for five of them.
- **Change** The wording, and a lint of the document's claims if one exists.
- **Done when** the count matches `harness/registry.py`'s output.

### G13 — Say that a stub must mirror the input shapes the code guards against

- **Where** `sources/skills/test-author/SKILL.md` (the oracle section already
  carries the `sanitize_file_name` argument), and `docs/MANIFEST.md` §5 (the
  defect table).
- **Why** `updatronix-pro`'s `wp_parse_args()` stub returned the defaults for an
  argument that was neither array nor object. WordPress runs `parse_str()` on it.
  The stub therefore made a non-array license option look harmless, which hid
  the branch two guards exist for, and the counterfactual could not be satisfied
  until the stub was made faithful.
- **Change** One rule and one counter-example: *a stub for a WordPress function
  must mirror core for the input shapes the code guards against; a stub that
  answers a malformed input with a sane default makes the guard untestable.*
- **Done when** the skill says it and `docs/MANIFEST.md` §5 lists the case.

---

## 3. How to verify the round

1. `python3 -m unittest discover -s tests -t .` in the generator — green.
2. `./bin/harness sync --check` — "in sync" for all thirteen and the site root.
3. G11's fleet command — zero findings everywhere.
4. G6/G7's deliberate kill — a tree left mutated is reported by `doctor` and
   repaired by the next `counterfactual`.
5. G8/G9's measurements — in the commit messages, before and after.
6. For G1/G3: take one line of the shapes in §1 and walk it end to end —
   the reformulated line passes `lint`, `mutation` and `counterfactual` without a
   classified marker; a `(bool)` cast on the same shape fails unless marked.

## 4. What not to do

- **Do not lower the floor to make a gate pass.** Lower it only in
  `sources/php/phpstan.neon`, only for the parameter named in §0, and only with
  the measurement recorded (G5).
- **Do not hand-edit a generated file.** `bin/harness`,
  `sources/common/hooks/*`, `.config/phpstan.neon`, `.config/phpcs.xml` and the
  fenced blocks are regenerated; the sources are the fix.
- **Do not bypass a hook.** If a gate is wrong, the gate's source is the fix and
  the change is a commit of its own.
- **Do not write a fixture that cannot exist** to kill an equivalent mutant.
  That is the tautology the gates exist to catch, one level down.
