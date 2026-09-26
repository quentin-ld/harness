# Gap analysis

Requirements against the harness as it actually is. Statuses come from
REQUIREMENTS.md; this file says what closing each gap would take, and flags the
two places a supplied recommendation contradicts a frozen decision.

Read the summary first, then the sections.

---

## Summary

Of 33 requirements from the owner's transcripts:

| status | count | which |
|---|---|---|
| met | 12 | R1 R2 R3 R4 R7 R10 R11 R12 R13 R14 R18 R25 R31 R33 |
| partial | 16 | R5 R6 R8 R9 R15 R16 R17 R19 R23 R24 R26 R27 R29 R30 R32 R33 |
| absent | 3 | R20 R21 R22 |
| goal state, no mechanism | 1 | R28 |

Of 18 recommendations from the third-party audit:

| status | count | which |
|---|---|---|
| met | 2 | AR2 AR15 |
| partial | 3 | AR4 AR5 AR13 |
| absent | 9 | AR6 AR7 AR8 AR9 AR10 AR11 AR12 AR14 AR16 |
| **conflict** | 2 | AR1 AR3 |

The two conflicts matter more than the nine absences. AR1 asks for CI on every
push; DESIGN.md section 4 forbids external CI for verification, and the owner
repeats the local-only rule in T2 ("ça doit pas sortir de DDEV"). AR3 asks to
move PHPUnit off 9.6; 9.6 is deliberate, for the PHP 8.1 leg. Neither is a gap to
close. Both are settled, and the audit did not know.

---

## The three absences the owner named himself

These are not audit findings. The owner asked for them in his own words, which
makes them the highest-priority work in this document.

### R20 — Writing agents, with French and English sources

`T3`: "des agents d'écriture. Qui récupèrent leurs compétences depuis les skills,
notamment Humanizer et chose de pros en français et pareil pour l'anglais."

Nothing exists. To close it:

1. Distil Prose/Humanizer-class skills from skills.sh — the pipeline is built for
   this and has been used once.
2. Decide whether French is a *translation* skill or a *writing* skill. The fleet
   writes US English everywhere (DESIGN.md), so a French skill is either for
   talking to the owner or for i18n strings, and those are different jobs.
3. Decide where the writing agent attaches. Its natural points are the README
   seed, the managed README block, and `AGENTS.md` — all generated prose that no
   agent owns today.

### R21 — Documentation agents that write the comments

`T3`: "des agents spécialisés pour rédiger de la doc. Par exemple c'est eux qui
vont être invoqués pour rédiger les commentaires précis."

Nothing exists. Note that WPCS enforces that a docblock *is present and shaped
right*; nothing enforces that it is *true or useful*. The migration found this
directly: `@package Basecoat` passed WPCS in a child theme, and the sentence in
`inc/theme-assets.php` describing what it enqueues was wrong for two releases.

### R22 — Mutation control over prose

`T3`: "des agents de contrôle de mutation qui vont éviter que les commentaires se
mettent à muter bizarrement sans que les fonctionnalités bougent peu."

Nothing exists, and nothing in the ecosystem does this. Infection mutates code
and is blind to comments. What the owner is describing is closer to a *diff*
gate: when a change touches comments or docs but no executable line, check that
the prose change is justified and scoped, rather than reflowed.

This is a new gate, not a new tool. It could be built from what is already there:
`counterfactual` already knows which changed lines the suite executes.

---

## The partials that matter most

Ordered by how much confidence they buy per unit of work. R28 — "express the need
and be confident" — is the goal state, and it is downstream of all of these.

### R9 — Classify the project shape

The generator knows `plugin` or `theme`. The fleet has five shapes (MANIFEST.md
section 1) and the owner asks for them by name: "un ensemble de cas". Four
migrations have been done by hand against a document. A `shape` field on
`Project`, derived from files already present, would let every source condition
on it instead of on one file's existence — which is how `webpack.config.js` is
gated today, on `assets/src/js/safe-mode-augment.js` existing.

This is the single change that makes R5, R6 and R8 tractable.

### R5 + R6 — Declare the WP-native floor

`@wordpress/scripts`, WPCS, PHPStan and Plugin Check are uniform by convention,
not by declaration. There is no list saying "these are the tools, this is the
floor version". `HARNESS_NPM_REQUIREMENTS` and `HARNESS_DEV_REQUIREMENTS` in the
runtime are the closest thing, and they are install lists, not a contract.

The audit supplies a concrete candidate set (AR13, AR14): `phpstan-strict-rules`,
`phpstan-deprecation-rules`, `bleedingEdge`, `PHPCompatibilityWP`,
`VariableAnalysis`, VIPWPCS as advisory.

### R8 — Breaking changes to generated files

Merging preserves a project's own scripts; `block` and `lines` are designed not
to clobber. But nothing distinguishes "the harness improved a template" from "the
harness changed what a project must do". A generated-file change that requires
the project to act should be announced, not discovered in a diff.

### R19 — The guardian agent

The scan exists and is deterministic; a fetch is quarantined; a promote is
explicit. What is missing is the part the owner asked for by name: an *agent*
that owns the pipeline, that can be invoked to audit a skill already in the
fleet, and whose rules are written down rather than living in `skilldoc.py`.

### R29 + R27 — The test layer

Real, and narrower than it looks:

- No JS tests anywhere, though every theme and plugin ships JS.
- No E2E. `updatronix` is largely an admin UI.
- Nothing tests the harness's output as a harness. 279 tests cover the
  generator; the runtime is covered by running it against real projects, which is
  why MANIFEST.md section 5 is ten defects long.
- No dependency audit (AR7), no SBOM.
- PHPStan level is undeclared (AR13).

**Partly closed since, and partly rescoped.** The JS unit suite and the E2E
suite exist now, on the plugins; PHPStan is at 8 and declared; the dependency
audit is a `doctor` step. And the layer itself is a plugin's: ADR 0009 decides
that a theme carries no test layer, so R27 and R29 are plugin requirements. Read
the two sections below with that in mind — a theme is not a gap because it has
no tests, and `doctor` no longer says it is.

### R30 — Enforce locality

The generator lives inside the site and the runtime prefers DDEV, but the rule is
a habit. Three concrete holes:

1. `detect_backend` falls back to the host. On a machine where the host has the
   tools, a command silently leaves the container.
2. A `ddev restart` was observed writing to `~/.docker` and `~/.ddev`, outside
   both the workspace and the project.
3. Nothing fails when the agent reads or writes outside the workspace, because
   nothing is watching.

The owner's words are unambiguous — "il ne doit pas avoir besoin" — so the
mechanism should be a gate, not a convention.

### R28 — Confidence

This is the requirement with no mechanism at all, and it is the one the whole
document points at. Confidence is a property of coverage of the failure modes,
and the failure modes are already catalogued: **MANIFEST.md section 5 is ten
defects that shipped in projects whose gates were green, and section 6 lists six
checks that would have caught six of them and are not implemented.**

That is the shortest path. Not a new platform — six checks that read files and
compare declarations against uses.

---

## What the audit got right, briefly

AR17 — "strong on the agentic protocol, weak on the executable safety net" — is
the correct diagnosis of the state before this work, and is now half wrong: the
safety net exists and is the part with tests. The remaining weakness is the same
one this document keeps returning to: the net covers what it was built to cover,
and nothing measures what it does not.

AR18 — "nothing stops an agent delivering empty tests" — is now partly false:
Infection, `counterfactual` and the antipattern scan all exist and the pre-push
runs them.

---

## Proposed order

Highest confidence per unit of work first, and no item depends on a later one.

1. **The six checks from MANIFEST.md section 6.** All readable without running
   anything. They would have caught six of ten known defects.
2. **Classify the project shape (R9).** Unblocks R5, R6, R8.
3. **Declare the WP-native floor (R5, R6).** Turns convention into a contract.
4. **The writing and docs agents (R20, R21).** The owner's own ask, and nothing
   exists.
5. **The prose-drift gate (R22).** New, and `counterfactual` already has the
   machinery.
6. **JS tests, then E2E (R27).** Fill the two holes in the plugin test layer —
   a theme carries none (ADR 0009).
7. **Enforce locality (R30).** A gate, replacing a habit.
