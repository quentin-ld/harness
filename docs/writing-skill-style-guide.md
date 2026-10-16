# The `writing` skill carries the WordPress Documentation Style Guide, and the humanizer pass becomes recorded

Status: **built.** Nine decisions came out of one grill on
2026-10-07; the skill and its references ship in `sources/skills/writing/`. File:line references are as they stood
at `a4e590d`.

Owner's request, as written: *"Inclure les règles d'écriture complète de
documentation WordPress dans l'agent copywriter, combiner avec humanizer &
humanizer FR. Même si le skill est énorme."* The reason behind it: the prose the
agents produce reads machine-made, repeatedly.

## What the fleet actually has, measured

There is no `copywriter` skill in this fleet. Sixteen fleet skills ship to all
thirteen projects from `sources/skills/`, and four of them own prose:
`writing` (4.4 KB), `documentation` (5.6 KB), `humanizer` (15.3 KB),
`humaniseur-fr` (20.0 KB). The only copywriter on this machine is
`human-copywrite` (third-party, `forint573`, Apache-2.0), installed in a
different workspace, `~/seo-local-factory/.reasonix/skills/human-copywrite/`.

The style guide is already mirrored, and its shape is the whole problem:

| | |
|---|---|
| mirror | `mirrors/wordpress-documentation-style-guide-consolidated.md` — 1,022,202 bytes, 19,177 lines, 105 pages |
| the rules | 70 pages, 8,259 lines, 417 KB ≈ 100k tokens, in six categories |
| the dictionary | the word list, 29 pages, 420 KB, plus a 2,334-line glossary |
| its own distillation | the `Highlights` page, 117 lines: one line per rule, grouped by the guide's own categories |

Four skills already name the guide as the standard — `documentation` says
"WordPress Documentation Style Guide for user-facing prose", `reviewer` and `qa`
each say "Follow the WordPress Documentation Style Guide for all user-facing
prose" — and not one rule from it is reachable from a project. A standard named
behind a pointer that carries nothing is the variance bug the `documentation`
skill itself describes.

Two constraints decide the shape of any fix:

- **The generator syncs exactly one file per skill.** `fleet_skills()`
  (`harness/sources.py:351`) declares only `<name>/SKILL.md` and
  `skill_mirrors()` (`:379`) mirrors only `SKILL.md`, so a `references/` folder
  beside a fleet skill is dropped silently and no test fails.
- **A project must never depend on this repository.** The mirror lives here and
  is reached by lookup, never by load (DESIGN §8). That applies to the generator
  and to nothing else: no project has a `docs` command — the runtime's dispatch
  (`sources/common/runtime/bin__harness:3772`) does not list one.

## Decisions

| # | Decision | Answer | Why |
|---|---|---|---|
| D1 | Target | Extend `writing` | It already owns the user-facing register and the fleet already calls it "the one to reach for first". A fifth prose persona would duplicate its trigger, which `audit_skills` (`sources.py:442`) warns about by design. |
| D2 | Register | Everything the fleet writes: commit messages, PR prose, review notes, task files | The guide's language rules become the fleet standard everywhere; its document rules apply where a document exists. |
| D3 | Language | Point at `humanizer` and `humaniseur-fr`, never restate them; pick by language | 35 KB of tell lists stay with their owner instead of becoming a second copy that drifts on the next distillation. |
| D4 | Carrier | The `Highlights` core inline, the rule pages as on-demand `references/` | The only option where "complete" and "loadable" are both true. Accepts the engine work in D2 of the work order. |
| D5 | Enforcement | A mandatory humanizer pass, recorded by `reviewer` and `qa` | A skill is a prompt; the complaint is that it keeps not firing. |
| D6 | Propagation | `sources/skills/writing/SKILL.md` only | The generated AGENTS.md blocks stay as they are. The `DESIGN.md`/ADR carve-out stays: those documents argue a decision, which is a different job from reporting one. |
| D7 | Reference shape | Six files, one per guide category, cut from the mirror by a new tested rebuild tool | Matches `mirrors/tools/build_*_consolidated.py` and its tests. Six pointers is a routing table; seventy is noise. |
| D8 | The collision | Register decides: the guide governs documents and quoted text, `humanizer` governs prose habit | Documentation punctuation is house style; the dash-as-connector habit is a tell. |
| D9 | Pass bar | A sentence or more of reader-visible prose added or rewritten; a one-word comment fix is exempt | A hard, checkable bound, and the same dose rule the two humanizer skills already state. |

## Two places where the answers needed reconciling

**The seventh category is the dictionary, and D4 excluded it.** The guide has six
rule categories and a seventh that is a word list: 29 pages, 420 KB. Loading that
whole is the failure DESIGN §8 exists to prevent, so it stays in the mirror. It
is also the part a writer reaches for mid-sentence. If you want it reachable, it
becomes a seventh reference group *split per letter* — 26 small files, a lookup
rather than a load. Say so and it is added; until then it is out of scope.

**The guide contradicts the tell lists, by design.** It requires em dashes for a
break in the flow, straight apostrophes and straight quotation marks
(`punctuation/dashes`, `apostrophes`, `quotation-marks`). `humanizer` lists the
dash-as-universal-connector as a tell and rations stacked punctuation. D8 resolves
this by register, and the skill body must say which register is in force in one
line each, or the next agent will follow whichever rule it reads last.

## What changes

### 1 · The engine — `harness/sources.py`

- `SKILL_REFERENCES_DIR = "references"`, beside `SKILL_FILENAME`.
- A helper that lists `<name>/references/*.md` under `sources/skills/`, sorted.
- `fleet_skills()` yields a second `SourceFile` per reference: `OWNED`,
  `src=sources/skills/<name>/references/<file>`,
  `dest=.agents/skills/<name>/references/<file>`.
- `skill_mirrors()` yields the mirror for each reference too:
  `src=.agents/skills/<name>/references/<file>`,
  `dest=.reasonix/skills/<name>/references/<file>`. The canonical copy is
  invisible to Reasonix, so a reference that is not mirrored is a pointer at a
  file that only exists in `.agents/`.
- Order is unchanged and still load-bearing: every fleet file, references
  included, is written before the mirror that reads it from disk.

`sync._write` already creates parent directories (`harness/sync.py:119`), so a
nested destination needs nothing new there.

### 2 · The rebuild tool — `mirrors/tools/build_style_guide_references.py`

Reads the consolidated mirror, writes `sources/skills/writing/references/`.
Stdlib only, `--mirror` and `--out`, no network, byte-identical on two runs.

It maps by **URL path from each page's `**Source:**` line**, not by page order:
`/style-guide/language-grammar/...` → `language-and-grammar.md`. A page whose URL
matches no category is a hard error, never a silent drop — a short rebuild must
not look complete, which is the rule the mirrors' own README already states.

It cleans as it cuts: the markdown export carries `## In this article` nav,
`[↑ Back to top]` links, `<span id=…>` anchors and zero-width characters. Each
`**Source:**` line stays, so every rule can still be traced upstream.

### 3 · The references — `sources/skills/writing/references/`

| file | pages | size |
|---|---|---|
| `general-guidelines.md` | 8 | 35 KB |
| `language-and-grammar.md` | 18 | 59 KB |
| `punctuation.md` | 14 | 58 KB |
| `formatting.md` | 19 | 103 KB |
| `linking.md` | 6 | 25 KB |
| `developer-content.md` | 7 | 57 KB |

Measured after the build: **72 pages** and **343,906 bytes** across the six, plus
the dictionary at 29 files and 267,440 bytes. The size column above was a
planning estimate and ran about a quarter high. `formatting.md` carries 19 pages
rather than 17 because the two pages whose upstream export is empty —
`formatting/headings/` and `formatting/obsolete-content/` — still land in it, as
sections that name the condition rather than as blanks.

### 4 · The skill — `sources/skills/writing/SKILL.md`

Its existing body stays. Added:

- **The trigger line**, rewritten because the pointer is what decides whether the
  skill fires. Draft (371 chars, under the 400-char warning at
  `harness/skilldoc.py:34`):

  > Writing anything the fleet produces for a person to read: a README, a
  > changelog, a commit message, a review note, a task file, a docblock, a
  > user-facing string. Carries the WordPress Documentation Style Guide rules in
  > `references/`. Use before drafting or rewriting prose, then run the pass that
  > takes the machine out: `humanizer` for English, `humaniseur-fr` for French.

- **The guide's rules, condensed**, from the `Highlights` page: one line per rule,
  each linking to the local reference rather than to `make.wordpress.org`. About
  7 KB, and it is the part that is always there when the skill fires.
- **Six pointers**, one per reference, each naming what it is and the branch that
  reaches it. The branch decides the pointer, not the page count.
- **The register boundary** in two lines, per D8, naming the three rules that
  collide rather than leaving them to be discovered.
- **The handoff**: English draft → `humanizer`, French draft → `humaniseur-fr`,
  neither restated. Their lists stay theirs.
- **The application table** extended to the outputs D2 added: commit messages,
  review notes, task files, PR prose, with the `DESIGN.md`/ADR carve-out kept.

### 5 · `reviewer` and `qa`

One line each, and one section each — both are audit-tier and "never implement",
so the pass records a finding; the rewrite stays the worker's job.

- `reviewer`: in the **Docs** section, a humanizer line on any diff that adds or
  rewrites a sentence or more of reader-visible prose.
- `qa`: a finding with `Surface` = docs, under the same bar.

Proposed addition, strike it if you disagree: `documentation`'s line "US English,
WordPress Documentation Style Guide for user-facing prose" becomes a pointer at
`writing`'s references. It is the same weak pointer as the `reviewer`/`qa` lines,
in a file already in the blast radius.

### 6 · `DESIGN.md` and the ADR

DESIGN §7 says "one text, several targets" and names a single file per skill.
Carrying a directory changes that contract, so it takes an ADR — `docs/adr/0030`
(the references class, the mirror of a directory, and the projection rule: the
references are rebuilt from the mirror, so a rebuild is a change to thirteen
projects) — plus the matching DESIGN §7 edit, per ADR 0015.

## Work order

| step | action | done when |
|---|---|---|
| 1 | ADR 0030 + the DESIGN §7 edit | the two documents agree that a fleet skill may carry references |
| 2 | The rebuild tool + its tests in `tests/test_docbuild.py` | the split is deterministic and an unmapped page fails loudly |
| 3 | Generate the six references into `sources/` | the checked-in files are byte-identical to a fresh build |
| 4 | `sources.py`: declare the references and their mirrors | a fixture project receives all six, before their mirrors |
| 5 | `tests/test_sources.py`: scope `test_every_fleet_skill_is_a_valid_document` to `SKILL.md` | it passes — a reference has no frontmatter and would otherwise fail every fleet skill |
| 6 | Rewrite `writing`: description, condensed rules, six pointers, the boundary, the handoff, the table | the body reads as one skill, not a style guide glued to one |
| 7 | `reviewer`, `qa`, and `documentation`'s pointer | the pass is recorded, and the bar is the one in D9 |
| 8 | `python3 -m unittest discover -s tests -t .`; `./bin/harness sync --check`; then `sync`; `./bin/harness doctor` | the blast radius matches what steps 4 and 6 predicted, and nothing else moved |

## Verification

- The suite, plus the new tests: references declared `OWNED`, mirrored, ordered
  before their mirror; no reference carries frontmatter or a `{{` token; the
  reference set is exactly the six categories; the rebuild is byte-stable.
- `sync --check` before `sync`, always. The blast radius is **78 files per
  project** — `SKILL.md` and its mirror, six references and their six mirrors,
  the dictionary split per letter and its mirrors, and `reviewer`, `qa` and
  `documentation` with theirs — so **1,014 files across thirteen projects**. The
  dictionary is what moved this off the 18 the first draft predicted: it was out
  of scope when these figures were written, and it landed.
- On one project, from a session **rooted in that project** and after a Reasonix
  restart: give the agent a paragraph of `readme.txt` copy and a French line, and
  check that it reaches the right reference, names the right pass, and stays
  inside the project. The pinned index is per workspace — a session at the site
  root does not list `writing` or its references at all — and skills are indexed
  at launch, so a skill or reference written mid-session is loadable but absent
  from the pinned index until the next restart. That is expected, not a failure
  to diagnose.
  Measure it by atime, and know the channel's limit: reset the atime of
  everything you care about first (`relatime` records a read only when the atime
  is older than the mtime), and expect a recursive `grep` to touch every file in
  a directory, so that a sweep and a read look alike.

## Risks

| risk | what it costs |
|---|---|
| A regenerable source under `sources/` | The references are written by a tool, which `sources/` was not. The drift test is what keeps them honest; without it, upstream changes the guide and thirteen projects keep the old rules |
| 1,014 files written in one sync | `sync` does not delete, and there is no undo. `--check` first, and read its output rather than its count |
| The 400-char description warning | The trigger line is the one piece that is always loaded. At 371 chars the draft clears it; a later addition to that sentence does not |
| "Complete" is bounded by the tool | It means every rule the guide states, not every page and not the word list. A page the tool cannot place is an error, which is the only way that bound stays visible |
| A recorded pass that becomes ceremony | If the humanizer line appears on every note regardless of the diff, it will be read as noise. The D9 bar is what keeps it meaningful |

## Out of scope, and the open findings this leaves

- **The broken pointer in two projects.** `zenpress` and `updatronix`
  `.agents/docs/docs-library.md:984` tells the agent to use the mirror "in the
  generator repository" and to run `./bin/harness docs find`, which no project
  runtime has. D6 kept this change off it. It is a real defect, it is live today,
  and it deserves its own round.
- **The word list.** 29 pages, 420 KB, lookup-only. Per-letter references if you
  want it reachable.
- **Marketing copy.** D2 excluded it, and the register is genuinely different:
  the guide is for documentation, and `human-copywrite` excludes technical
  reference docs on its side. Two scopes that do not overlap.
- **`human-copywrite` itself.** It stays in `~/seo-local-factory`. If it is ever
  wanted here, the fleet's rule is quarantine → scan → distil → promote, and its
  nine references would arrive as the first real test of the class this change
  adds.
