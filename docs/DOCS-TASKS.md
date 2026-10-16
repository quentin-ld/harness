# The documents name no generator — the register

Written 2026-10-08, in the generator checkout at `51b9b3d` (`main`), with all
thirteen projects clean, in step with their remotes, and the suite green
(`python3 tools/run-tests.py` — 17 modules, 734 tests, 28.7 s, `OK`).

Run it with `docs/DOCS-PROMPT.md`; the two files are a pair, the way the gate
registers and their prompts are.

**The decision this register carries out is already frozen.** `DESIGN.md` §0,
under *"Consequences, and they are non-negotiable"*:

> Projects never reference the generator. No symlinks, no `../harness` paths, no
> cross-project inheritance. **Not even in a message**: the one place an absolute
> path survived was a `fail` string in the generated `bin/harness`, which is how
> a rule gets quietly relaxed.

So nothing here needs an ADR to *permit* it: a violation of a frozen sentence is
removed, not debated. What the round adds is the **check** that keeps the
violation out, and `ADR 0021` is why that check has to be declared a gate or a
named report rather than left as a convention. §4 states the two declarations the
round makes, and which one it did not.

**Every item's *Done when* is the acceptance test.** Do not mark one done from
reading the file. D13 is a guard, and a guard nobody has watched fail is not a
guard: its terminal proof is deliberately restoring D1's citation and watching
the suite go red.

**Every line reference here is a reading of the file as it stood at `51b9b3d` and
nothing rebases them.** To place one against the file as it is now, ask the file:
`git show 51b9b3d:<path> | sed -n '<n>p'` is what the number described. This
register's ids are `D`, and no earlier register uses that letter.

---

## 0. The state you are inheriting, and how to check it

| claim | command | expected |
|---|---|---|
| the generator's suite is green | `python3 tools/run-tests.py` | 17 modules, 734 tests, `OK` |
| the fleet is in sync | `./bin/harness sync --check` | "in sync" for thirteen and the site root |
| the thirteen projects are clean and in step with their remotes | `git -C wp-content/plugins/<slug> status -sb` | `## <branch>...origin/<branch>`, nothing ahead, nothing dirty — eleven on `major/harness`, `peashup-ai-product-manager` and `holdmywp-theme` on `main` |
| `.reasonix/` is tracked nowhere | `git -C <project> ls-files .reasonix \| wc -l` | `0` in all thirteen |
| nine `README.md` are still the seed | `grep -l 'One paragraph on what this is' wp-content/{plugins,themes}/*/README.md \| wc -l` | **9** |
| `_test_layer` is pinned by no test | `grep -n '_test_layer' tests/*.py` | no hit |
| no check scans a project for a generator reference | `grep -rn 'generator checkout\|_DDEV' tests/ harness/inspect.py` | comments only, no check |

**`DESIGN.md` §0 is the authority for every verdict in this register.** Where an
item and §0 disagree, §0 wins and the item is the bug.

---

## 1. What is leaking, and where it is written

Eight generator references, from six source files — one Python module and five
templates — and not one of them stays behind: G1 alone is thirty-nine files, and
each skill line reaches its project copy *and* the `.reasonix/` mirror that copy
is regenerated into, in all thirteen. Counting canonical destinations only, the
generator's half of this round is **104 files from seven edits**.

The round is not only that. §1.2 is the same defect carrying a project's name
instead of the repository's; §1.3 is five files in four projects that no sync can
produce; §1.4 is nine `README.md` that never stopped being the seed — the "up to
date" half of the brief, and the only group here that is writing rather than
repair.

### 1.1 Written by the generator — one edit, thirteen projects

| # | written in | reaches | what it says |
|---|---|---|---|
| G1 | `harness/project.py`, `_test_layer()`, the theme branch | `README.md`, `AGENTS.md`, `workflow.md` × 13 — **39 files** | `…carries no test layer (ADR 0009)…` |
| G2 | `sources/common/blocks/AGENTS.harness.md:67` | `AGENTS.md` × 13 | "hand-written and never touched by the generator" |
| G3 | `sources/skills/updater/SKILL.md:25` | `.agents/skills/updater/` × 13, plus 13 mirrors | **`Read ~/_DDEV/_harness/harness/docs/adr/0028` and `0029`** |
| G4 | `sources/skills/updater/SKILL.md:146` | as G3 | "`bin/harness env` does not print it, but the generator names it" |
| G5 | `sources/skills/updater/SKILL.md:180` | as G3 | "the generator owns no part of `.github/`" |
| G6 | `sources/skills/grilling/SKILL.md:84` and `:138` | `.agents/skills/grilling/` × 13, plus 13 mirrors | `docs/adr/` listed as one of the fleet's homes |
| G7 | `sources/skills/test-author/SKILL.md:185` | `.agents/skills/test-author/` × 13, plus 13 mirrors | "the generator's suite holds this table to…" |
| G8 | `sources/common/docs/DISTILLATION.md`, 131 lines | `.agents/docs/DISTILLATION.md` × 13 | the whole `harness skills search\|fetch\|scan\|distil\|promote` pipeline, `skilldoc.py`, `sources/skills/` |

**G3 is the worst of them and the one that proves the point.** It is not a
citation, it is a *path*, and it sends the agent out of its project and out of
its container to read a file on the author's machine. `DESIGN.md` §0 names that
exact shape as the one it expected to have closed and had not.

**G8 is the largest.** A governing document for the fleet's skill distillery,
shipped whole into thirteen projects that neither run the pipeline nor can. Its
rules are useful where it lands; its pipeline is the generator's own business.

### 1.2 Two lines from it, and not generator references at all

`sources/common/docs/audit-checklists.md:25` and `:85` write `updatronix/v1` and
`updatronix_` into every project, and `sources/common/blocks/AGENTS.harness.md:55`
writes `updatronix-pro` into every project's `AGENTS.md` as a timing example.
Same defect under another name: a document that has to be true of *any* project is
written as if it were true of one. It is in this register because it is the same
edit — a shared string that should not name a project it does not belong to — and
because the guard's `foreign-slug` marker is what caught the third one after the
register had recorded only the first two. §1.5's rule about the probe applies to
this section as much as to §1.3.

### 1.3 Hand-written, so one edit per project

| # | file | project | what it says |
|---|---|---|---|
| H1 | `AGENTS.md:111` | `peashup-ai-product-manager` | "written by `harness sync` from the generator checkout. Fix the source, not the output." |
| H2 | `AGENTS.md:17` and `:98-99` | `holdmywp-theme` | "…for themes (ADR 0009)"; "`~/_DDEV/_harness` is authoritative" |
| H3 | `.agents/docs/README.md:18` | `updatronix-pro` | "Skills and shared checklists reach both plugins from the generator" |
| H4 | `.agents/templates/TASK_DOCUMENTATION_EXAMPLE.md:85` | `updatronix`, `zenpress` | "rebuilt by `mirrors/tools/build_style_guide_consolidated.py` in the generator repository" |
| H5 | `AGENTS.md:10`, `:13`, `:97` | `updatronix-pro` | "generated by the harness"; "A rule that belongs to both belongs in the generator, not in either repo."; "If a rule belongs to both plugins it belongs in the generator." |

Five projects, six files, **none of them generated** — which is the whole reason
they survived every sync since they were written, and the whole reason
`DESIGN.md` §0 says a project must not depend on the repository rather than
saying a template must not name it.

**H5 was not in this register when it was written, and the probe found it.** It
is the one item here that proves the register's own method: H5's `:97` reads
`…belongs in the` / `generator.` across a line wrap, and every audit `grep` this
register was built from is per-line. A phrase that wraps is invisible to the tool
the audit used and obvious to the tool the guard is. §1.5 records both
corrections the probe made.

### 1.4 Nine `README.md` that never stopped being the seed

`README.md` is two sources on one destination (`harness/sources.py`, the `SEED`
then the `BLOCK`): the front half is written **once**, then owned by the project
— the seed says so in its own header — and the marked region is kept current.
Nine projects stopped at the seed and never came back:

`zenpress`, `atelierdudome-theme`, `basecoat`, `basecoat-gp`, `holdmywp-theme`,
`holidayinarles-theme`, `le-bal-des-temps-daeli-theme`, `tdf-theme`,
`trolinenn-theme`.

Each still reads `# <slug>` over "One paragraph on what this is and who it is for.
Say what problem it solves before saying how — the reader decides in the first
two lines.", and ends on `3. …` and "Where to ask questions, and how to
contribute." `peashup-theme`, `updatronix`, `updatronix-pro` and
`peashup-ai-product-manager` did the work and are the four references for how.

### 1.5 The two corrections the probe made

D13's marker table was written from the six `grep`s that produced §1.1–§1.4, and
run over `sources/` and the fleet **before anything was changed**, as §2.3
requires. It found H5 and it corrected the table itself. Both are recorded here
because a correction to the audit is evidence, not a correction to a document.

**One: a phrase that wraps is invisible to a per-line scan.** H5's
`updatronix-pro/AGENTS.md:97` reads `…belongs in the` / `generator.`, and the
register's own `grep`s — like the ones in §0 and §1.3 — are per-line. The guard
therefore does not scan lines: it scans **the whole file text**, with the
multi-word markers written as `\bthe\s+generator\b` and the line number computed
from the match offset. Anything less re-introduces H5's blind spot in the tool
that exists to close it.

**Two: `skills.sh` is not a reference to the generator, and comes off the table.**
The probe flagged four lines in three skills —
`translation/SKILL.md:81`, `writing/SKILL.md:241`, `grilling/SKILL.md:13` and
`:113`. Read at the line, all four are **provenance**: which third-party ids a
skill was distilled from, why one was refused, and the `sha256` of each. That is
the record the distillery exists to keep, and `skills.sh` is a public registry,
not this repository. The owner's rule is *no reference to the harness generator*;
a source's own origin is not that. The marker is dropped, and the rule it stood
for — the fleet's adoption policy — stays where §D6 keeps it, in
`DISTILLATION.md`. The three skills are left alone, and the register says so here
rather than leaving the next reader to re-litigate it.

**Three: `host-path` was `_DDEV`, and `_DDEV` is the whole machine.** The first
run against a synced fleet fired on `holdmywp-theme/AGENTS.md:98`, which names
`/home/quentin/_DDEV/holdmywp.com/wp-content/themes/holdmywp` — the theme's **own
deployed copy**, which D9 deliberately keeps. Every DDEV site on this machine
lives under `~/_DDEV`, so the wide marker was detecting the owner's directory
rather than the generator. Narrowed to `_DDEV/_harness`, which still catches G3
(`~/_DDEV/_harness/harness/docs/adr/0028`) and fires on nothing else.

The alternative was an allow-list entry for that one line. Rejected: the
allow-list is for a line a reader has judged benign, and this line is not a
near-miss of the rule — it is a different path, about a rule the register never
meant to make. An exemption list is where a guard quietly stops guarding, and this
one would have had to grow to cover eleven replicas to keep its shape.

**What the probe did not find** is worth as much: no covered `.md` in the fleet
carries a marker §1 does not already name, once H5 is added. §1 was complete for
every phrase that fits on one line.

---

## 2. The items

### 2.1 The generator's sources (D1–D7) — seven edits, 104 files

#### D1 — the test-layer sentence cites an ADR that no project carries

- **Where** `harness/project.py`, `_test_layer()`, the `return` for a theme.
- **Why** The citation is a pointer into `docs/adr/`, which lives in the
  generator and in no project: the number is a name with nothing behind it for
  the only reader who sees it. `DESIGN.md` §0 forbids the reference; the sentence
  is not a citation, it is the one generated line `README.md`, `AGENTS.md` and
  `workflow.md` all share, which makes it the widest single fix in the round —
  39 files.
- **Change** Drop the parenthetical and say the reason in place of the number, in
  **both** places the sentence exists: `_test_layer()`'s theme branch, and
  `_require_test_layer()` in `sources/common/runtime/bin__harness`, which prints
  it as `info "${PROJECT_SLUG} is a theme: the harness carries no test layer for
  themes, so there is nothing to run here (ADR 0009)."` The fact stays, the
  citation goes, and so do the eight command names and the `exit 0` clause —
  those are what the reader came for.
- **§5.1's "runtime half of D1" row was filed in the wrong section.** A sentence
  an agent is *shown* is D1's business; §5.1 keeps the comments, which no reader
  is shown. Recorded because the two sections disagreed, and a register that
  disagrees with itself is the register that gets skimmed.
- **Done when** `grep -rn 'ADR [0-9]' harness/project.py sources/common/blocks
  sources/common/docs sources/skills` is empty, the runtime's message carries no
  citation, `tests/test_project.py::TestLayerProseTest` pins both branches, and
  `tests/test_runtime.py`'s one-guard test still passes against the new sentence.

#### D2 — the agent-instructions block says who does not touch it

- **Where** `sources/common/blocks/AGENTS.harness.md:62-67`, the "Generated
  files" section — the last paragraph of the block, so it is in every project's
  `AGENTS.md`.
- **Why** Two leaks in six lines: "never touched by the generator" names the
  repository, and "Edits are overwritten by the next sync" names a command the
  project does not have (`sync` is the generator's; the project's runtime has no
  such verb). The paragraph's job is to stop an agent editing a generated file,
  and it can do that without either.
- **Change** State the fact and the consequence, no actor: the four paths are
  generated, editing them is overwritten, everything else in the repository is
  hand-written. `.harness/manifest.json` stays named — it is inside the project
  and it is where the claim is checked.
- **Done when** the rendered block for a plugin and for a theme carries neither
  `the generator` nor `sync`, and `tests/test_sources.py`'s render checks still
  pass (`test_every_template_renders_for_a_plugin`, `…for_a_theme`).

#### D3 — the updater skill sends the agent out of the project

- **Where** `sources/skills/updater/SKILL.md:25`, `:146`, `:180`.
- **Why** Three separate leaks in one skill, and the first is the round's worst:
  a host-absolute path in a file the generator writes into thirteen projects.
  `:146` and `:180` are the same defect in prose — a fact stated by naming who
  else knows it rather than stating it.
- **Change**
  - `:25` — delete the sentence. Its job is "if a step looks arbitrary, it is
    not", and the skill says that itself: §1 and §2 each end on why the step is
    the way it is. If a step's reason is not visible at the step, put it *there*
    rather than in a pointer to a file the project cannot open.
  - `:146` — the fact is the file's name and where it lives: a plugin passes its
    own entry file, `<slug>.php` in the project root, e.g. `updatronix-pro.php`.
    `bin/harness env` not printing it is worth the clause; "the generator names
    it" is not.
  - `:180` — "the generator owns no part of `.github/`" becomes the fact it
    states: nothing in the project generates `.github/`, it is hand-written.
- **Done when** `grep -n '_DDEV\|the generator' sources/skills/updater/SKILL.md`
  is empty, and both `:146`'s and `:180`'s replacements are still true of the
  projects they name — check `updatronix-pro.php` exists and read one project's
  `.github/workflows/build-release.yml` before writing the sentence.

#### D4 — the grilling skill names a decision log the fleet does not have

- **Where** `sources/skills/grilling/SKILL.md:84` (the homes table) and `:138`
  (the list under "What was dropped, and why").
- **Why** `:84` reads "one decision per file, where the repository keeps a
  decision log — **this repository does**". In a project that is false: the
  repository that keeps one is the generator, and the sentence is the pointer.
  `:138` puts `docs/adr/` in the fleet's list of homes, next to `.agents/notes/`
  and `.agents/tasks/`, which do exist in every project.
- **Change** Drop `docs/adr/` from the fleet's list at `:138` — which leaves the
  three homes that exist — and **drop the row from the homes table at `:84`.**
- **The register first said to keep the row as a conditional, and that was
  wrong.** Recorded here rather than quietly changed: the row cannot be both a
  path (`docs/adr/`) and a conditional, because the path is the row's only
  content — a homes table whose first column is blank says nothing. Keeping it
  also left the file contradicting itself, since `:138` now names three homes
  while `:84` named four, three lines apart. And the capability the register
  wanted to preserve is not lost: the skill's own "if the repository keeps one"
  is the case that does not exist anywhere in this fleet, and the writing skill's
  rule against sediment is the argument against carrying a row for it.
- **Done when** `grep -n 'docs/adr' sources/skills/grilling/SKILL.md` is empty,
  the homes table lists three homes, and `tests/test_sources.py::FleetSkillTest`
  (which checks the file's shape and its frontmatter) still passes.

#### D5 — the test-author skill cites the generator's suite

- **Where** `sources/skills/test-author/SKILL.md:185`.
- **Why** "the generator's suite holds this table to `_counterfactual_patterns`
  pair for pair" is a true and useful warning — you cannot reorder the table
  silently — delivered through a repository the reader cannot see, describing a
  file (`_counterfactual_patterns`) they cannot open. The consequence is the part
  worth keeping; the enforcer is the part to lose.
- **Change** Say the consequence and give the reader something they can run
  inside the project: the asymmetric list is a real trap (a line whose only token
  is `array_filter(` is not substituted at all, and a substitution you expected
  and did not get reads exactly like a mutation you killed), and
  `bin/harness counterfactual` reports the pair it applied. Keep that sentence's
  force; drop the suite.
- **Done when** `grep -n 'generator' sources/skills/test-author/SKILL.md` is
  empty, the asymmetry warning survives verbatim in substance, and the sentence
  names only `bin/harness`, which the project has.

#### D6 — `DISTILLATION.md` ships the generator's pipeline into thirteen projects

- **Where** `sources/common/docs/DISTILLATION.md` — 131 lines, `owned`, written
  to `.agents/docs/DISTILLATION.md` in every project.
- **Why** Two halves with different owners. What a third-party skill has to pass
  before it may enter the fleet is a rule **every** reader of a distilled skill
  needs, and it is true wherever the skill is read. How the fleet fetches,
  quarantines, scans, distils and promotes is the generator's own operation, and
  a project can neither run it nor be affected by it.
- **Change** Rewrite the document project-facing: keep its opening (what came
  from where, and why it is worth knowing), keep the deterministic rules and the
  blocking/advisory split verbatim in substance — that half is the contract the
  reader is being handed — and drop the pipeline, `skilldoc.py`, `sources/skills/`
  and the `harness skills …` verbs. Four skills point at this file by path — the
  `documentation`, `writing`, `humanizer` and `translation` skills, each in its
  own "what this skill kept from upstream" section — and every one of those
  pointers must still resolve *and* still be worth following after the rewrite.
- **Rejected alternative** — stop generating it into projects and keep it in the
  generator's `docs/`. Rejected because it breaks four live pointers inside the
  projects and leaves the per-skill "what this skill kept from upstream" sections
  with nothing to explain the rules they obey. The rewrite keeps the useful half
  where the reader is; if the owner prefers the removal, it is a deletion, a
  four-line repoint and the same guard.
- **Done when** `grep -n 'harness skills\|skilldoc\|sources/skills\|_DDEV'
  sources/common/docs/DISTILLATION.md` is empty; all four pointers resolve; and
  the blocking rules are unchanged in meaning — diff the two rule lists side by
  side and paste the diff into the register.

#### D7 — the shared documents name one project

- **Where** `sources/common/docs/audit-checklists.md:25` (`updatronix/v1`) and
  `:85` (`updatronix_` logger); and `sources/common/blocks/AGENTS.harness.md:55`
  (`updatronix-pro` measures 38 s), added by the probe.
- **Why** The checklist's own header says "Canonical source", and it is written
  into all thirteen projects as the checklist `qa`, `reviewer` and `security`
  grep; the block is written into all thirteen `AGENTS.md`. Three lines, in two
  files, teach a reader in `basecoat` what `updatronix`'s route namespace looks
  like and how long `updatronix-pro`'s suite takes. It is also the *same* defect
  as G3 one step milder: text that has to be about any project, written about one.
- **Change** Make all three about the project the reader is in: the route
  namespace matches the plugin's own slug, the logger is the project's own or
  `error_log()`, and the timing example says "a plugin here" and keeps its 38 s —
  the number is the point of the sentence, the name never was. Check the
  neighbouring lines while you are there: the "Configuration & build" section's
  `.gitignore` list is generic and right, and the REST and SQL sections are the
  model to match.
- **Done when** `grep -rniE 'updatronix|peashup|zenpress|holdmywp|basecoat|
  trolinenn|holidayinarles|atelierdudome|tdf|daeli|lbdt' sources/common/docs/
  sources/common/blocks/` is **empty** — any project's name, in either file, is
  this finding — and D13's `foreign-slug` marker, which is scoped to exactly
  those two directories, passes over both.

### 2.2 The prose the generator does not own (D8–D12, D15)

Each of these is an edit in a project's own repository, then `git add -A`, and
the owner commits. None of them can be synced away, and none of them may be
"fixed" by widening a source — `DESIGN.md` §2's classes exist to stop that.

#### D8 — `peashup-ai-product-manager/AGENTS.md`

- **Where** `AGENTS.md:106-111`, the "Generated files" paragraph, which is
  outside the marked region and therefore the project's.
- **Why** It duplicates D2's block in worse words: it names `harness sync`, names
  "the generator checkout", and tells the reader to go and fix a source in a
  repository they do not have.
- **Change** Keep the list of generated paths — it is accurate and more specific
  than the block's — and keep the warning, stated from inside the project. The
  block D2 rewrites is eight lines below it; the two must not say the same thing
  in two voices.
- **Done when** the paragraph names no path outside the project and no command
  the project's own runtime does not have, and it agrees with the block.

#### D9 — `holdmywp-theme/AGENTS.md`

- **Where** `:17` (the facts table's Tests row) and `:98-99` (the deployed-copy
  note).
- **Why** Two different findings in one file. `:17` is D1's citation in a
  hand-written table — the generated sentence it sits above is being fixed, so
  leaving this one produces a file where one line cites an ADR and the next says
  the same thing without. `:98` names `~/_DDEV/_harness` as authoritative, which
  is the generator's host directory: the note's real content is "this checkout is
  the source of truth, the deployed site is a copy, never edit both", and it can
  say that about the two things it is actually talking about.
- **Change** Inline both. The deployed-copy contrast survives — the other path is
  the project's own second site and is not the generator.
- **Done when** `grep -n 'ADR [0-9]\|_DDEV/_harness' AGENTS.md` is empty in this
  project, the deployed-copy rule is still stated, and D13's fleet scan passes
  over the file.

#### D10 — `updatronix-pro/.agents/docs/README.md`

- **Where** `:16-19`.
- **Why** "Skills and shared checklists reach both plugins from the generator"
  is the file's explanation of why nothing here points at `../updatronix/` —
  a rule worth keeping, explained by naming a repository the reader does not
  have, ten lines under a heading that says "Pro has its own copies of everything
  it needs."
- **Change** Keep the rule and the table; state the fact from Pro's side: these
  files are in this repository, so there is nothing in the Free plugin's tree
  that this one needs.
- **Done when** the file names no path outside `updatronix-pro`, and
  `updatronix`'s own `.agents/docs/README.md` is read afterwards to check the
  pair still agree (the two differ deliberately; do not make them identical).

#### D11 — the documentation task template, in two projects

- **Where** `updatronix/.agents/templates/TASK_DOCUMENTATION_EXAMPLE.md:85` and
  `zenpress/.agents/templates/TASK_DOCUMENTATION_EXAMPLE.md:85`.
- **Why** A template that a project copies when it writes a task: the line tells
  its author that a mirror was rebuilt by a script in the generator repository,
  from a manifest in the generator repository. Both paths are unforgeable and
  unfollowable from where the reader is.
- **Change** Keep what the reader needs — the mirror's name, what it is, and that
  it is a mirror — and drop where it is rebuilt from. Then check the other
  templates in both projects for the same shape: the fleet's other projects carry
  only a subset of `.agents/templates/`, and the copies differ per project by
  accident rather than by rule.
- **Done when** both files name no path outside their project, and
  `grep -rn '_DDEV\|mirrors/' <project>/.agents/templates/` is empty in both.

#### D12 — nine `README.md` that are still the seed

- **Where** the region of `README.md` **outside** the marked block, in
  `zenpress`, `atelierdudome-theme`, `basecoat`, `basecoat-gp`,
  `holdmywp-theme`, `holidayinarles-theme`, `le-bal-des-temps-daeli-theme`,
  `tdf-theme`, `trolinenn-theme`.
- **Why** This is the round's "up to date" half, and it is not a generator
  reference: it is the seed's own instruction never carried out. The seed is
  `SEED` class — written once, then the project's, never rewritten — so no sync
  will ever do it and no guard can demand it. It is nine hand edits and the only
  item here that is writing rather than repair.
- **Change** Per project: a real title (not the slug), the one paragraph the seed
  asks for — what it is, who it is for, what it solves, in that order — and the
  `Installation` and `Support & Contribution` sections filled to match what the
  project actually is. Take the facts from the project's own `style.css` or
  plugin header, its `readme.txt`, and its `AGENTS.md`; take the *shape* from
  `peashup-theme`, `updatronix` or `updatronix-pro`, which did this well.
  **`readme.txt` is not touched** — it is the WordPress.org listing and it is the
  owner's.
- **Done when** `grep -l 'One paragraph on what this is'
  wp-content/{plugins,themes}/*/README.md` is empty, no README still ends on
  `3. …`, and each new paragraph is true of the project it is in — read back
  against the plugin header or `style.css` before staging.

#### D15 — `updatronix-pro/AGENTS.md` (H5, found by the probe)

- **Where** `AGENTS.md:10`, `:13`, `:97`, all outside the marked region.
- **Why** Three lines the register's own `grep`s could not see, and two of them
  for the same reason: `:97` wraps `…belongs in the` / `generator.` across a line,
  and `:13` is a blockquote introducing the file. `:10`'s "generated by the
  **harness**" is the mildest of the three and the hardest to make mechanical —
  in a project, `bin/harness` *is* the harness, so the word is right everywhere
  else in the file, and only this sentence means the generator.
- **Change** `:13` and `:97` lose "the generator" and keep the rule, which is a
  real one: a rule that belongs to both plugins belongs in neither. State it as
  the consequence the reader can act on. `:10` loses the clause — the sentence
  already says the skills are byte-identical to Free's, which is the fact the
  reader needs, and "generated" without an object is enough.
- **Done when** `grep -n 'the generator' AGENTS.md` is empty **in this project**,
  the both-plugins rule still reads as a rule, and D13's fleet half passes over
  the file — which is the check that would have caught this at all, because it
  scans whole text and not lines.

### 2.3 The guard, and the file that needs no edit (D13–D14)

#### D13 — the check that keeps them out

- **Where** a new `tests/test_no_generator_leak.py`.
- **Why** Fixing these by hand is the state this round starts from, and the
  generator already knows better: `DESIGN.md` §0 records the last time one of
  them came back. A finding with no check behind it is a typo waiting to be
  retyped, and the fleet proves it — G3 survived every sync since the skill was
  written. `tests/test_doc_claims.py` is the precedent: a document's claim read
  back from the code rather than trusted.
- **Change** One marker table, one allow-list, two scans:
  - **sources** — render every `SourceFile` for both kinds and assert no marker
    matches. This is the half that keeps a *new* template honest.
  - **the fleet** — walk `harness.registry.load_projects(DEFAULT_SITE)` and read
    each covered `.md`, asserting no marker matches. This is the half that keeps
    a *hand-written* file honest, which is the half no render check can see.
- **The covered set** is the scope the owner fixed: `README.md`, `AGENTS.md`,
  `workflow.md`, and every `.md` under `.agents/`, **excluding** `.agents/notes/`
  and `.agents/tasks/` (dated session records — a record of what was true stays
  true, and rewriting one is editing history), **excluding** `.reasonix/` (D14),
  and **excluding** `readme.txt`, which is not a `.md`.
- **The markers.** Start from this table, and finish it by probing, not by
  reading. **Scan the whole file text, never line by line**, and write every
  multi-word phrase with `\s+` for its spaces — §1.5 is why: H5 wraps `…belongs in
  the` / `generator.` across two lines, and a per-line scan is the blind spot this
  guard exists to close. Compute the line number from each match offset instead.

  | marker | matches | why it is a marker |
  |---|---|---|
  | `adr-number` | `\bADR\s+[0-9]{3,4}\b` | a decision number with no log behind it |
  | `adr-directory` | `docs/adr` | a path the project does not have |
  | `host-path` | `~/_DDEV/_harness`, `/home/quentin/_DDEV/_harness` | G3; leaves the container too. **Not `_DDEV` alone** — see §1.5's third correction |
  | `generator` | `\bthe\s+generator\b`, `generator\s+checkout`, `generator\s+repository`, `\bwp-harness\b` | the repository, named |
  | `rollout-order` | `rollout\.toml` | the generator's adoption file |
  | `distillery` | `harness\s+skills\b`, `skilldoc\.py`, `sources/skills/` | the generator's pipeline |
  | `foreign-slug` | any of the thirteen project slugs, **scoped to `sources/common/docs/**` and `sources/common/blocks/**`** | a file written identically into thirteen projects must name none of them — D7's rule, made mechanical |

  **`skills\.sh` is deliberately not on that list**, and §1.5 is the argument: it
  is a public registry, not this repository, and the four lines it would flag are
  a skill's own provenance. A marker that fires on a skill's origin is a marker
  that would delete the distillery's audit trail to satisfy a rule about something
  else.

  **Two lines the table must not flag, and the reason the allow-list is a list
  and not a regex.** `sources/skills/mutation-testing/SKILL.md` says "no code
  coverage **generator** has been" — Xdebug's, and it is `coverage generator`,
  not `the generator`, so the table above already lets it through: assert that
  with a fixture rather than assuming it. And
  `updatronix/.agents/templates/TASK_NEW_FEATURE_EXAMPLE.md` has a heading
  `## Optional — rollout` — feature rollout, not the fleet's, and
  `rollout\.toml` does not match it.

  Anything else the table flags and a reader judges benign goes on the allow-list
  keyed by **path and line**, never by file: a file-level exemption re-opens the
  whole file to the next leak, which is how this one started.
- **Done when** the guard is exercised in both directions, and its output is in
  the register: every marker has a fixture line it rejects, the two false
  positives above are asserted *not* to match, and **D1's citation restored by
  hand makes the suite fail**. A guard nobody has watched fail is not a guard.

#### D14 — `.reasonix/`, and why it needs no edit

- **Where** `.reasonix/skills/**` in all thirteen projects — **51 files on disk,
  zero tracked**: `git -C <project> ls-files .reasonix | wc -l` is `0` in every
  one of them, and `find <project>/.reasonix -type f | wc -l` is `51`.
- **Why** It is the `mirror` class: regenerated from `.agents/skills/**` by
  `sync`, and asserted in order by `tests/test_sources.py` (*a fleet skill comes
  before its mirror*). Every leak G3–G7 shows in a mirror is a copy of the
  canonical file, so every one of them is fixed by D3–D5 plus one sync — and,
  being gitignored, a mirror is invisible to `git status`, which is the second
  reason not to touch one.
- **Change** None. This item exists so the next reader does not open
  `.reasonix/skills/updater/SKILL.md`, edit it, watch the edit survive a commit,
  and lose it at the next sync.
- **Done when** the canonical files carry the fixes, `./bin/harness sync --check`
  reports `in sync`, and the same edit is present in `.reasonix/skills/` — read
  one back with `grep -n '_DDEV' <project>/.reasonix/skills/updater/SKILL.md` and
  see it empty.

---

## 3. Acceptance

The round is closed when all of these are true and each carries the command that
shows it:

1. `python3 tools/run-tests.py` — 17 modules, **≥736** tests (D1 adds two),
   `OK`.
2. `./bin/harness sync --check` — `in sync` for thirteen and the site root.
3. The D13 guard is green on both halves, and its two failure probes were run and
   recorded.
4. The scan is clean **for every document the round owns**:
   `tests/test_no_generator_leak.py`, both halves, is green. What remains outside
   it is §5.1 — the generated code's own messages and comments — and §5.2 — this
   repository's `docs/`, its ADRs, and the site control plane, all of which are
   allowed to name the generator. The broad
   `grep -rn 'ADR [0-9]\|docs/adr\|_DDEV\|the generator\|wp-harness' sources/`
   is **not** empty and is not meant to be; a criterion nobody can satisfy is the
   one that gets marked done anyway.
5. `grep -l 'One paragraph on what this is' wp-content/{plugins,themes}/*/README.md`
   — empty; nine READMEs carry a real title and a first paragraph.
6. D8–D12 fixed in their own projects, and `git -C <project> status -sb` shows
   the work staged, nothing unstaged.
7. `tests/test_doc_claims.py` still green — the round adds no source and no skill,
   so `docs/MANIFEST.md`'s counts hold; if you add one, the count moves with it.
8. Every item in this register carries a verdict and the command that produced
   it. A verdict you did not run is not a verdict.

---

## 4. What the round declares, and what it does not

`ADR 0021` — a check is a gate or a named report, never a convention — binds the
guard this round adds:

- **Declared: a gate, in the generator's suite.**
  `tests/test_no_generator_leak.py` fails the suite, and the suite is the
  generator's `pre-commit`. A generated document that names the generator cannot
  reach a project from here.
- **Declared, and deliberately not a `doctor` check.** A `doctor` finding would
  do the same job from the other side, and it is the wrong side. `doctor` reads
  the fleet as it is on disk, so the finding would be red for a project whose own
  hand-written prose had not been fixed yet: a rule about one template, answered
  in thirteen repositories, and red for a reason the template's author never sees.
  `DESIGN.md` §0 is a rule about what the generator *writes*; the suite is where
  writing is checked.
- **Not declared: anything about the runtime's messages.** §5.

---

## 5. Out of scope — and one of these is a live §0 violation

**Say the word and §5.1 becomes round two.**

**It did.** §5.1's table is closed by `docs/TEXT-TASKS.md` §13: the widened
`tests/test_no_generator_leak.py` reads the runtime, the three hooks and the
generated config files in the sources and in the twelve projects, the
`Generated by` banner is kept as provenance and the template path beside it
removed, and the four messages that named a checkout now send the reader to git.
The `bin/harness` messages were run rather than read — `help`, `doctor`, `env`
and each hook — and no line names a file a clone does not have.

### 5.1 The generated *code* still names the generator, and `DESIGN.md` §0 says it may not

§0's sentence is explicit — "**Not even in a message**" — and this round's scope
was the documents. These are code, and they are the same violation:

| file, in every project | what it says, to the agent, at run time |
|---|---|
| `bin/harness` | names the generator's `sync` in three messages and one comment ("run `harness sync` from the generator checkout", "…after a `harness sync`", "run `harness sync`"); "from the generator repository"; "See docs/adr/0006"; "DESIGN.md section 5 and docs/adr/0006" |
| `.githooks/pre-commit` | "Run `harness sync` from the generator checkout"; "generator checkout before moving this suite out of the fast gate" |
| `.githooks/{pre-commit,pre-push,pre-release}` | `ADR 0009` — four occurrences, all comments, two of them in `pre-commit` |
| `.config/phpstan.neon` | "Raising either is a change to `sources/php/phpstan.neon` in the generator" |
| `.config/{phpcs.xml,phpstan.neon,phpstan-project.neon}`, `infection.json5`, `bin/check-*.php`, `bin/install-wp-tests.sh` | `Generated by wp-harness <version>` — provenance, and the one case where naming the generator may be the point rather than a leak |

Two arguments for the deferral, and one is strong: fixing what is left means
editing the runtime template and three hooks, which is a different round with
different tests (`tests/test_runtime.py`, `test_sources.py`'s shebang and mode
checks), and the
`Generated by wp-harness` banner is the only place a generated file says where it
came from — removing it is a real decision, not a cleanup. The weak argument is
that they are "only messages", and §0 already answered that: a message is where
the rule gets quietly relaxed.

### 5.2 The rest

- **`readme.txt`** — the WordPress.org listing, in all three plugins. Owner's, and
  the brief says so.
- **`.agents/notes/**` and `.agents/tasks/**`** — dated session records, holding
  many generator references including `~/_DDEV/_harness` paths. They record what
  was true when they were written; rewriting one is editing history, and the
  register is not the place to decide that.
- **The generator's own `docs/`, `DESIGN.md` and `docs/adr/`** — the generator may
  name itself; that is what it is for. `docs/PLUMBING-TASKS.md:968` and `:970`
  quote D1's old sentence and stay as they are: they are the previous round's
  evidence, and a record that quotes a string it was given is not a leak.
- **The site control plane** — `/home/quentin/_DDEV/_harness/AGENTS.md` and
  `.reasonix/skills/{harness,fleet}/SKILL.md`. Their whole job is to name the
  generator: ADR 0001 put the fleet's playbooks at the workspace root precisely
  because a project-level copy never loads, and ADR 0012 keeps the generator
  without an `.agents/`. The rule binds projects.
- **Any project-shaped fix to the nine READMEs.** They are `SEED` class; a
  generated paragraph would be a new source, a new ownership decision, and a
  paragraph about a project written by something that has never seen it.
