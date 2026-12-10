# Requirements

Everything the owner has said the harness is for, extracted from three sources
and numbered so nothing is lost and nothing is paraphrased into something else.
Each requirement carries its provenance: **T1** and **T2** are the owner's own
transcripts, **A1** is the third-party audit of updatronix.

Where a source conflicts with a decision already frozen in DESIGN.md, that is
called out. An audit recommendation is an input, not an instruction.

Status vocabulary, used in GAP-ANALYSIS.md:

- **met** — the harness does this today, and there is a test or a gate proving it
- **partial** — it does some of it, or does it but nothing enforces it
- **absent** — nothing does this
- **conflict** — doing it as written would break a frozen decision

---

## A. What the harness is for

**R1 — Synchronise and update every theme and plugin the owner develops.**
The harness's whole reason to exist. `T1`: "le rôle du harnais, c'est de pouvoir
synchroniser et mettre à jour les thèmes et les extensions développées par moi".
Status: **met** — `harness sync`, with drift detection and a manifest per project.

**R2 — Synchronise the configuration, not just the files.**
`T1`: "synchroniser la configuration". Status: **met** — merging into
`composer.json` and `package.json`, line-appending into `.distignore` and
`.gitignore`, seeding the files a project then owns.

**R3 — Push improvements and hardening out to the fleet easily.**
`T1`: "quand on trouve des améliorations possibles, quand on trouve des
renforcements […] de pouvoir les envoyer facilement". Status: **met** — edit a
source, `harness sync`, every project gets it on the next run.

**R4 — Work on a locally hosted WordPress with local developers.**
`T1`, `T2`. Status: **met** — the generator and the harnesses both assume DDEV,
with LocalWP kept only for the projects (R20).

---

## B. Uniformity

**R5 — Every project uses WordPress's own development tools, at maximum.**
`T1`: "uniformiser tout ça pour utiliser uniquement au maximum en tout cas les
outils de développement WordPress, donc on va parler WPScript plugin shaker".
Status: **partial** — `@wordpress/scripts` and WPCS are uniform and WPCS runs as
a gate. Plugin Check runs, but only where it applies. There is no declaration of
*which* WP-native tools are the floor, so nothing stops the next project
arriving with a different set.

**R6 — The same norms in every project, and the AI always codes the same way.**
`T1`: "L'IA a toujours la même manière de coder, respecte exactement les normes
qui sont toujours les mêmes d'un projet à l'autre". Status: **partial** — the
gates are uniform and the skills are generated from one source. What is not
uniform is everything the harness has not yet decided to own: PHPStan level,
eslint config shape, test file layout.

**R7 — Reinforce the norms over time and push the reinforcement out.**
`T1`: "renforcer ses normes au fur et à mesure aussi et les mettre à jour".
Status: **met** — that is `harness sync` after editing `sources/`.

**R8 — Push a reinforcement without exploding each project's own pipeline.**
`T1`: "sans exploser les pipelines propres à chaque projet puisqu'il y en a, il
y en a certains qui vont avoir des petites choses en plus ou des petites choses
en moins". Status: **partial** — the `merge` class preserves a project's own
scripts, and `adopt` never writes. But when a run does write to a project, the
owner finds out by reading the diff; there is no notion of a *breaking* change
to a generated file, and no version gate on it.

**R9 — Recognise the shapes: plugin, theme, child theme, GeneratePress child,
block theme, and distinguish them as a set of cases.**
`T1`: "on a aussi des différences entre les extensions et les thèmes et les
thèmes enfants et les thèmes générés de presse et les thèmes basés sur les blocs
etc. Il faut qu'ils soient capables de les différencier avec un ensemble de cas."
Status: **partial** — there are two scopes, `plugin` and `theme`, plus per-source
conditions. The five shapes in MANIFEST.md are documented and were used in four
migrations, but the generator does not *classify* a project into one of them, so
nothing can branch on the shape.

---

## C. The two layers

**R10 — Two things: the generator, and the harness inside each project.**
`T2`: "on a le générateur de harnais qui a un dossier harnais à la racine du
WordPress. Et ensuite on a les harnais […] à l'intérieur de chaque projet".
Status: **met** — `~/_DDEV/_harness/harness` and `bin/harness` per project.

**R11 — The per-project harness covers all tests, builders, linters and existing
features, and uniformises them.**
`T2`. Status: **met** — one bash runtime with a single vocabulary, identical in
every project.

**R12 — The generator updates the harness in every project, easily and
independently.**
`T2`: "le générateur de harnais qui est la racine de ce site de permettre de le
mettre à jour facilement et sur chaque projet indépendamment". Status: **met**.

**R13 — A project harness runs with no dependency on the generator.**
`T2`: "les harnais construits et mis à jour n'ont pas besoin de ce générateur
pour fonctionner indépendamment". Status: **met** — and asserted: the generated
runtime contains no generator path.

**R14 — Any developer can use a project in their own workflow.**
`T2`: "Chaque projet doit être utilisable par n'importe qui dans son workflow à
lui". Status: **met** — DESIGN.md section 0, and the `block`/`seed` classes keep
the project's own words intact.

---

## D. Agents and skills

**R15 — A mixture of skills distilled from skills.sh and bespoke skills.**
`T2`: "on a chaque fois des alliances entre des skills distillés de skills.sh et
des skills sur mesure". Status: **partial** — the pipeline exists
(`search/fetch/scan/distil/promote`) and has produced exactly one distillation
(`mutation-testing`). The bespoke side is nine skills. The alliance is real but
barely exercised.

**R16 — One skill equals one ultra-specialised agent for one task.**
`T2`: "chaque skill représente un agent ultra spécialisé pour une tâche".
Status: **partial** — the skills are specialised, but several cover a phase
rather than a task (`architect` is a five-phase lifecycle). Nothing measures
whether a skill is narrow enough to be reliable.

**R17 — The agents are invoked automatically on the right tasks.**
`T2`: "des invocations automatiques de ces agents". `T3`: "il faut toujours qu'il
y ait des agents ultra spécialisés invoqués sur les bonnes tâches automatiquement
par Reasonix". Status: **partial** — invocation is by description matching in
the orchestrator's pinned index. Nothing in the harness routes a task to an agent, and
nothing checks that the right agent ran.

**R18 — The generator converts the skills into Reasonix agents.**
`T2`: "le générateur de harnais qui convertit aussi ces agents en agents Ronix
pour que ça marche nickel avec Ronix". Status: **superseded** — the conversion was removed (ADR 0036): the
orchestrator loads `.agents/skills/` natively; frontmatter folding and the
validity check live in `skilldoc`.

**R19 — A guardian agent for skill discovery, fetching and distilling, whose
job is to verify the skills are sound and carry no prompt injection.**
`T2`: "un agent gardien pour […] la découverte et le pompage et le distilllage de
skills […] vérifier que les skills sont bien et qu'il n'y a pas de prompt
injection bizarre dedans. Donc pour garantir la sécurité de l'ensemble."
Status: **partial** — `harness skills scan` does a deterministic scan and the
fetch lands in quarantine. There is no *agent*, the scan's rules are not
documented anywhere, and nothing re-checks a skill already promoted.

**R20 — Writing agents, sourcing their competence from professional writing
skills in French and English.**
`T3`: "des agents d'écriture. Qui récupèrent leurs compétences depuis les skills,
notamment Humanizer et chose de pros en français et pareil pour l'anglais".
Status: **absent** — no writing agent, no humanizer, no French skill at all. The
one writing-adjacent skill is `test-author`, whose subject is tests.

**R21 — Agents specialised in writing documentation, invoked to write precise
comments.**
`T3`: "des agents spécialisés pour rédiger de la doc. Par exemple c'est eux qui
vont être invoqués pour rédiger les commentaires précis". Status: **absent**.

**R22 — Mutation-control agents, to stop comments and prose mutating when the
functionality barely moved.**
`T3`: "des agents de contrôle de mutation qui vont éviter que les commentaires se
mettent à muter bizarrement sans que […] les fonctionnalités bougent peu".
Status: **absent** — Infection mutates *code*; nothing watches documentation or
comment drift. This is a different gate from R23 and the owner names it
separately.

**R23 — Only the modifications necessary each time, never a full rewrite unless
asked.**
`T3`: "les modif uniquement les modifs nécessaires à chaque fois et pas une
réécriture complète, sauf si c'est demandé". Status: **partial** — the `block`
and `lines` classes are built for exactly this, and `seed` never rewrites. What
is missing is the *agent-side* rule: a skill that tells the writer not to
reflow untouched prose.

**R24 — Hyper-fine control, and the harnesses built with it must be
hyper-precise.**
`T3`: "ce genre de contrôle hyper fin […] Les harnais construits avec doivent
être hyper précis." Status: **partial** — the generated runtime is tested by 754
tests. The *harness the generator produces* is not separately measured.

**R25 — A real pipeline, built by the generator.**
`T3`: "Donc on a un vrai pipeline construit par le générateur de harnais".
Status: **met** — sources → render → sync → gates → hooks.

---

## E. Anti-drift and confidence

**R26 — The harness must stop the AI drifting.**
`T1`: "le harnais doit empêcher l'IA de complètement drifter dans ce qu'elle
fait". Status: **partial** — the gates catch what they measure. What is not
covered is drift in the *shape* of the work: a diff that rewrites instead of
edits (R23), a comment that changes while the code does not (R22), a project that
quietly grows its own convention (R6/R9).

**R27 — Test as much as possible automatically.**
`T1`: "pouvoir tester un maximum les choses automatiquement". Status: **partial**
— unit, integration, WPCS, PHPStan, Plugin Check, mutations, counterfactual, and
an antipattern scan exists, plus a JS unit suite and an E2E suite on the plugins.
Absent: dependency audit as a gate, and any test of the harness's own output
beyond the generator's own suite. Read as a plugin requirement: ADR 0009 decides
that a theme carries no test layer, so "as much as possible" for a theme is its
lint gates and its build.

**R28 — In the end, express the need and be confident in the result.**
`T1`: "en finalité finalement je puisse juste lui évoquer mon besoin et l'IA
connaît tellement bien le projet […] que je puisse être en confiance avec ce qui
est fait." Status: **absent** — this is the goal state, and it is the one
requirement with no mechanism behind it at all. Confidence comes from coverage of
the failure modes, and the failure modes are cataloged in MANIFEST.md section 5,
and section 6's checks are built.

**R29 — Extremely solid tests.**
`T3`: "au niveau de toutes les gammes de tests, le harnais doit être extrêmement
solide". Status: **partial** — the anti-tautology layer is real, and two of its
three parts work. The third is blocked: see R30.

---

## F. Locality and the sandbox

**R30 — Everything works locally, inside DDEV, and the agent never needs to
leave the project.**
`T2`: "Tout doit absolument fonctionner en local sur des devs, ça doit pas sortir
de DDEV. Donc l'agent raisonniste qui travaille sur ce projet ne doit pas sortir
du projet DD, doit pas sortir du dossier, il ne doit pas en avoir besoin, tout
doit fonctionner localement dans ce projet." Status: **partial** — the generator
moved inside the site so one workspace covers everything, and the runtime runs in
DDEV first. But a DDEV-down environment still falls back to the host, and a
`ddev restart` was observed to write outside the workspace. The rule is not
enforced anywhere; it is a habit.

**R31 — Use the project's own node and PHP, and install what it needs inside the
project.**
`T2`: "Ça doit utiliser le n, le PP etc. du projet des devs en question, installer
les dépendances dont il a besoin dans le projet des devs en question".
Status: **met** — `_ensure_dev_toolchain` and `_ensure_npm_toolchain` install
into the project, and everything runs through the container.

**R32 — True synchronisation, true osmosis between those technologies.**
`T2`: "on a une véritable synchronisation, une véritable osmose entre ces
différentes technologies". Status: **partial** — the runtime chains DDEV, WP-CLI,
Composer, npm and PHPUnit coherently. "Osmosis" is not measurable as written; the
testable part of it is R30 plus R31.

**R33 — LocalWP compatibility is kept only for the projects, never for the
generator.**
`T2`: "Le générateur de harnais, lui n'en a pas besoin. La seule compatibilité
avec LocalWP qu'on doit garder, c'est celle pour les projets." Status: **met** —
the generator is Python with no LocalWP path; the runtime has a `local` backend.

---

## G. From the third-party audit (A1)

Recorded because the owner supplied it, and because two of its recommendations
contradict decisions already frozen. Each is an input to a decision, not a
decision.

| ref | recommendation | status |
|---|---|---|
| AR1 | CI running lint and tests on every push | **conflict** — DESIGN.md section 4: no external CI for verification. The audit calls this "the most serious hole"; the owner's rule is deliberate, and the pipeline is local |
| AR2 | Mutation testing on the diff | **met** — Infection on changed lines, plus `counterfactual` for procedural code |
| AR3 | PHPUnit 9.6 → 10/11/12 | **conflict** — 9.6 is chosen for the PHP 8.1 leg. A matrix would be the way to revisit, not a bump |
| AR4 | Hand-written WordPress stubs → Brain Monkey / Patchwork | **partial** — projects with classes use their own approach; the harness has not chosen one |
| AR5 | Coverage threshold per directory, and assert on it | **partial** — a threshold exists, per project, not per directory |
| AR6 | E2E and admin-flow tests | **absent** |
| AR7 | `composer audit` / `npm audit` / SBOM | **absent** |
| AR8 | Rector for PHP/WP migrations | **absent** |
| AR9 | Machine-readable task contracts (JSON Schema) | **absent** — task files are free YAML |
| AR10 | Golden tasks to evaluate the skills themselves | **absent** |
| AR11 | JS tests via Jest and `@wordpress/scripts` | **absent** |
| AR12 | Property-based testing (Eris) | **absent** |
| AR13 | `phpstan-strict-rules`, `deprecation-rules`, `bleedingEdge` | **met** — PHPStan 2.1 with `szepeviktor/phpstan-wordpress`, level 8 declared in the generated `.config/phpstan.neon` |
| AR14 | VIPWPCS as advisory | **absent** |
| AR15 | Git hooks via CaptainHook or GrumPHP | **met by another route** — `.githooks` with `core.hooksPath`, no dependency |
| AR16 | QIT (Quality Insights Toolkit) | **absent** — and it overlaps what the runtime already does |

Two more from A1 worth keeping separate, because they are the audit's diagnosis
rather than its list:

**AR17 — "Strong on the agentic protocol, weak on the executable safety net."**
This is the sharpest sentence in the audit and it is testable. The harness's
gates are real; what they cover is narrow.

**AR18 — Nothing today stops an agent delivering code with empty tests.**
Partly addressed since: Infection, `counterfactual`, and the antipattern scan all
exist. The remaining hole is that none of the three runs unless a hook does, and
the hooks are local.

---

## H. What the owner has not said

Recorded so the questions in the next round do not ask about settled things, and
so an absence is not mistaken for agreement.

- No requirement mentions network access from the agent, or forbids it. R30
  implies it but does not state it.
- No requirement says who reviews a generated change before it is committed.
  Every project in this fleet sits fully staged and uncommitted, which may be a
  workflow or may be a backlog.
- No requirement sets a budget for the pre-commit and pre-push hooks. One is
  stated as a target in DESIGN.md; the runtime prints actual elapsed time.
- No requirement covers secrets. One project ships with a live GitHub token in a
  file its author says is intentional and private.
- No requirement covers what happens to a project that leaves the fleet.
- No requirement says whether the generator itself is ever published or shared.
