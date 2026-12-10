# Questions — the design tree

Every decision the harness is waiting on, as a tree. The **frontier** is the set
whose prerequisites are already settled: the questions that can be answered now
without guessing at answers not yet heard. Rounds are worked frontier-first.

Format per question: the question, the options, and a recommended answer. The
recommendation is the harness's, not a decision. Facts are looked up rather than
asked; only decisions are put to the owner.

Status vocabulary: **open**, **answered**, **blocked** (waiting on another).

---

## Round 1 — the three that unblock the rest

### Q1 · How does the generator know a project's shape?

The generator knows `plugin` or `theme`. The fleet has five shapes (MANIFEST.md
section 1) and the owner asks for them by name: "il faut qu'ils soient capables
de les différencier avec un ensemble de cas". Today, shape-specific behaviour is
expressed as a condition on a file existing — which is how `webpack.config.js` is
generated for Pro and no other plugin, by coincidence rather than rule.

- **A. Derive it.** `Project.shape` computed from files already present, the way
  `detect_source_dirs` and `detect_phpunit_dir` already work. Nothing to declare,
  nothing to drift. A wrong guess is a one-line fix in the detector.
- **B. Declare it in `rollout.toml`.** Explicit, so a misclassification is
  visible in the diff. But it is a second source of truth for something the
  filesystem already knows, and it will drift.
- **C. Derive, with an override.** Derived by default, overridable per project
  when the detector is wrong.

➡️ **C.** Derivation matches how every other detector in the harness works, and
the override is the escape hatch `phpcs-project.xml` already establishes. The
value of A over B is that a new project is classified without being told about;
the value of C over A is that a detector which guesses wrong is not a dead end.

### Q2 · What is the WP-native tool floor?

R5 asks for WordPress's own tools "au maximum". Today that is true by convention,
not by contract: `@wordpress/scripts`, WPCS, PHPStan and Plugin Check are
uniform because every migration was done by hand the same way. Nothing declares
it, and nothing stops the next project arriving with a different set.

The audit (AR13, AR14) proposes `phpstan-strict-rules`,
`phpstan-deprecation-rules`, `bleedingEdge`, `PHPCompatibilityWP`,
`VariableAnalysis`, and VIPWPCS as advisory.

- **A. Declare the current set as the floor, change nothing.** Write down what
  is already true. Zero risk, zero new findings, and it makes the contract
  checkable.
- **B. Declare it and add the audit's set.** Strict rules, deprecation rules,
  compatibility checks, PHPCompatibilityWP, VariableAnalysis. Real new findings
  across seven projects, each of which becomes work.
- **C. Declare it, add the audit's set, and make PHPStan level explicit.**

➡️ **A first, then B as a separate round.** The floor has to exist before it can
be raised, and raising it generates findings in seven projects at once. Doing both
in one step makes it impossible to tell which change caused which finding.

### Q3 · How do the six checks land?

MANIFEST.md section 6 lists thirteen checks that close the sixteen defects the
migrations found. They read files and compare declarations against uses; all of
them are implemented.

- **A. `harness doctor` reports them, never fails.** Doctor is already the
  "what is wrong" command and is run on demand.
- **B. `harness doctor` reports, and `pre-push` fails on them.** A violation
  blocks a push.
- **C. A new `harness audit` command, separate from doctor and from the hooks.**

➡️ **A now, B once the checks have no false positives.** A check that fires
wrongly in a push gate is worse than no check. Doctor is where a new check
belongs while it is being trusted.

---

## Round 2 — blocked behind round 1

### Q4 · Does shape change the gates? *(blocked on Q1)*

If a shape is known, a block theme and a plain plugin can run different suites.
Open question: which gates are shape-independent (lint, PHPStan, WPCS — yes) and
which are not (integration tests, Plugin Check, mutation).

➡️ Baseline gates identical everywhere; shape only *adds*. A shape must never
remove a gate, or the fleet's floor stops being a floor.

### Q5 · Is there a PHPStan level? *(blocked on Q2)*

Currently undeclared. `szepeviktor/phpstan-wordpress` plus level 8 is the usual
ceiling for WordPress code; level 10 fights the WP API's own looseness.

➡️ Level 8, declared, with a per-project `ignoreErrors` escape in
`.config/phpstan.neon` — the file `adopt` already never writes.

### Q6 · Does a generated change ever need announcing? *(blocked on Q1)*

`merge`, `block` and `lines` are built not to clobber. But nothing distinguishes
"a template improved" from "a project must now do something". Today the owner
finds out by reading a diff.

➡️ Yes, and cheaply: a `CHANGES` section in the manifest record, listing sources
whose **behaviour contract** changed, printed by `sync` when a project receives
one. No new machinery, and it turns a silent change into a line of output.

---

## Round 3 — agents and skills

### Q7 · One skill equals one task — is `architect` too broad?

R16 says one skill, one ultra-specialised agent. `architect` is a five-phase
lifecycle with lint tiers, thread rotation and a retry ceiling. It is the most
used skill and the least narrow.

- **A. Leave it.** It works, and it is the entry point for every change.
- **B. Split into `plan` and `execute`.** Two invocations where there was one.
- **C. Leave the skill, add narrower ones beside it** for the tasks the owner
  names: `migrate`, `test-evolve`, `docs`, `writing`.

➡️ **C.** The owner's complaint is that the right agent is not invoked, not that
`architect` is wrong. Adding narrow agents gives the router something to route
to; splitting the most-used skill breaks the habit it created.

### Q8 · How do agents get invoked automatically?

R17. Today: the orchestrator matches a request against skill descriptions in
its pinned index. Nothing in the harness routes, and nothing checks that the right agent ran.

➡️ Descriptions are the only mechanism the orchestrator offers, so the work
is making them good: a trigger phrase per skill, tested by a golden-task set (AR10). An
explicit router would be an agent pretending to be the host.

### Q9 · Is the guardian agent a skill or a tool? *(blocked on Q7)*

R19 asks for an agent that owns discovery, fetching, distilling and the
soundness of what arrives. The pipeline is a CLI today (`harness skills`).

➡️ A skill that wraps the CLI, plus the scan rules written down where a human can
read them — they live in `harness/skilldoc.py` today and are not readable by a
human deciding whether to promote something.

### Q10 · French — translation or writing?

R20 asks for writing agents sourcing competence from French and English pro
writing skills. The fleet writes US English everywhere, so a French skill is
either a translation skill or something else.

- **A. Translation.** For i18n strings and for talking to the owner.
- **B. Writing in French.** For prose destined to be French.
- **C. Both, as two skills.**

➡️ **C**, and they are genuinely different: translation has a source text and an
equivalence to judge; writing does not. The i18n case is the one with a
mechanical check available.

### Q11 · Which writing skills to distil?

The pipeline has produced one distillation. Named candidates: Humanizer (the
owner names it), plus a professional-writing source.

➡️ Humanizer first, since it is named, and its rules are mostly checkable
(clichés, hedging, adverb density). Distil before deciding anything else about
the writing agents.

---

## Round 4 — anti-drift

### Q12 · What is the prose-drift rule?

R22: comments must not mutate when the functionality barely moved. Infection is
blind to comments.

- **A. A diff gate.** When a change touches comments or docs and no executable
  line, report it and require a justification.
- **B. A ratio.** Fail when prose changes exceed code changes by some factor.
- **C. An agent check.** Invoke a documentation agent to review prose-only diffs.

➡️ **A.** It is deterministic, it is the same shape as `counterfactual` (which
already knows which changed lines execute), and it has no tuning parameter. B
invents a threshold that will be argued with; C is not a gate.

### Q13 · How is "minimal diff" enforced?

R23: only the necessary modifications, never a full rewrite unless asked.

➡️ As a skill rule plus a diff gate, not as a formatter. The gate is the cheap
half: report a diff whose changed-line count is disproportionate to the files
touched, and name the files that were reformatted without a semantic change.

### Q14 · Golden tasks for the skills? *(blocked on Q8)*

AR10. Without them, a skill's quality is an opinion.

➡️ Yes. One task per skill, with an expected outcome, run when a skill changes.
It is the only way to know whether a skill description triggers correctly.

---

## Round 5 — locality and workflow

### Q15 · Keep the host fallback?

R30 says the agent must never need to leave the project. `detect_backend` today
resolves DDEV → LocalWP → host, so on a machine with the tools installed a
command silently leaves the container.

- **A. Keep it.** A developer without Docker can still work.
- **B. Keep it, make it loud.** Print the backend every run, so leaving the
  container is visible.
- **C. Forbid it in the agent's context, allow it for humans** — an environment
  variable the agent's shell sets, which makes host fallback a failure.

➡️ **C.** R30 is about the agent, not about every developer; R14 says any
developer can use a project in their own workflow. One variable separates them.

### Q16 · Who commits?

Every project in this fleet is fully staged and uncommitted. That may be the
workflow — the owner reviews every diff — or it may be a backlog that looks like
one.

➡️ It is a decision, not a fact, so: the generator never commits. Whether the
owner commits per project, per round, or at all is theirs.

### Q17 · Is there a hook time budget?

DESIGN.md states a target for `pre-commit`; the runtime prints actual elapsed
time. No requirement sets one.

➡️ Keep it a target, not a gate. A slow gate that is correct beats a fast one
that is skipped, and the elapsed-time line already makes slowness visible.

---

## Round 6 — the test layer

### Q18 · JS tests? *(blocked on Q2)*

Nothing tests JS. Every theme and plugin ships some.

➡️ Yes, through `@wordpress/scripts`' Jest, which is already installed. Start
with one project, prove the pattern, then spread — the same rule rollout.toml
uses.

### Q19 · E2E? *(blocked on Q18)*

`updatronix` is largely an admin UI and has no E2E.

➡️ Playwright through `@wordpress/e2e-test-utils-playwright`, one critical flow per
project, not a suite. E2E is expensive and flaky; one flow that would catch an
admin page failing to render is worth more than ten that duplicate integration
tests.

### Q20 · Dependency audit and SBOM? *(blocked on Q2)*

`composer audit` and `npm audit` exist and are not wired.

➡️ Wire both into `doctor` as reports. A vulnerability is a finding, not a
failed build — the owner's projects ship publicly, and blocking a release on an
advisory that has no fix available helps nobody.

---

## Answers so far

Round 1 was put to the owner and delegated: *"do the best way you think […] base
yourself on real cases you have, i gived you enough themes & plugins to
arbitrate"*. Recorded as the harness's decision, made on four completed
migrations and seven projects, and revisable.

| q | answer | decided by |
|---|---|---|
| Q1 · shape | **derive, with a per-project override** — matches every other detector; a new project is classified without being told about; the override is the escape hatch `phpcs-project.xml` already establishes | harness |
| Q2 · tool floor | **declare the current set first**, raise it in a separate round — the floor must exist before it can be raised, and raising it generates findings in seven projects at once | harness |
| Q3 · the six checks | **`doctor` reports them and never fails** — a check that fires wrongly in a push gate is worse than no check; it earns the gate by being trusted first | harness |

Round 2 was put to the owner. Two answers, one delegation.

| q | answer | decided by |
|---|---|---|
| Q10 · French | **both, as two skills** — translation has a source text and an equivalence to judge, writing does not; they are different jobs with different quality criteria | harness, on "do your best" |
| Q16 · commits | **keep as-is.** The generator never commits; every project stays fully staged so a commit is always a coherent snapshot. The owner reviews and commits | owner |
| next | **the floor: shape classification first, then the WP-native tool set** | owner |

Everything remaining is engineering and is being worked the same way as round 1:
decided, implemented, recorded here with the reasoning.
