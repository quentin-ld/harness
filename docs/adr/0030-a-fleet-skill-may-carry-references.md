# ADR 0030 — a fleet skill may carry references, built from the mirror

Status: accepted
Relates to: ADR 0005 (fleet skills), ADR 0012 (the generator is not a project),
ADR 0015 (a decision changes the design *and* takes an ADR), DESIGN.md sections
7 and 8

## Context

Four fleet skills name the WordPress Documentation Style Guide as their standard.
`documentation` says "US English, WordPress Documentation Style Guide for
user-facing prose"; `reviewer` and `qa` each say "Follow the WordPress
Documentation Style Guide for all user-facing prose". **Not one rule from it is
reachable from a project.** A standard named behind a pointer that carries
nothing is the variance bug `documentation` itself describes — the pointer's
wording is what decides whether the material is reached — and it is live in four
skills at once.

The guide is already mirrored here. Its shape is why nothing could simply be
pasted in:

| | |
|---|---|
| the mirror | `mirrors/wordpress-documentation-style-guide-consolidated.md`, 1.0 MB, 105 pages |
| the rules | 72 pages, 417 KB ≈ 100k tokens, in six categories |
| the dictionary | the word list, 29 pages, 420 KB, plus a 2,334-line glossary |

Two constraints decided the shape of the fix:

- **`fleet_skills()` declared exactly one file per skill.** It yielded
  `sources/skills/<name>/SKILL.md` and `skill_mirrors()` mirrored `SKILL.md` and
  nothing else, so a `references/` folder beside a fleet skill was dropped in
  silence and no test failed.
- **The mirror is reached by lookup, never by load** (DESIGN section 8). Putting
  100k tokens into a skill's description — the part that is loaded on every turn
  — is the failure that rule exists to prevent.

The owner's request was to carry the guide's rules in the copywriter skill "even
if the skill is enormous", and to make the humanizer pass routine rather than
occasional. Both are answered below.

## Decision

**A fleet skill may carry `references/`, declared exactly like the rest of the
skill.**

- `SKILL_REFERENCES_DIR = "references"` sits beside `SKILL_FILENAME` in
  `harness/sources.py`. `sources/skills/<name>/references/**/*.md` is class
  **`owned`**, synced to `.agents/skills/<name>/references/`, in the same
  `fleet_skills()` list and therefore before the mirrors that read them.
- Each reference is **mirrored** to `.reasonix/skills/<name>/references/`.
  Reasonix loads from `.reasonix/` and the canonical `.agents/` copy is
  invisible to it, so an unmirrored reference is a pointer at a file no agent
  can open.
- The classes do not grow. A reference is `owned`; its mirror is `mirror`. What
  changes is that the class is now reachable from a directory, not only from one
  file.

**Three engine facts had to change with it, and each was a silent failure
before.**

- **A mirror is a skill document or a plain copy, and the filename decides.**
  `_apply_mirror` renders and parses frontmatter and refuses a document without
  it. That is right for `SKILL.md` — a skill whose `name` disagrees with its
  folder loads under the wrong name — and wrong for a reference, which has no
  frontmatter and is not what Reasonix loads as a skill: it is a file the skill's
  body opens on demand. `SKILL.md` is validated; every other mirrored file is
  copied.
- **The skill's name comes from the declaration, not from the file's parent
  directory.** `skill_mirrors()` read the name as `Path(dest).parent.name`, which
  is `references` — or a `word-list` subdirectory — for anything nested. Every
  reference would have been mirrored to a folder named after its subdirectory,
  and the skill pointing at it would have found nothing. The name is the third
  path segment of `.agents/skills/<name>/…`.
- **A mirror is declared even when its canonical file is absent.** Already true
  (ADR 0005), and it is what makes a brand-new reference reach a project in one
  sync instead of two.

**The references are projection, not source.** They are written by
`mirrors/tools/build_style_guide_references.py`, which reads the consolidated
mirror and cuts it by the **URL path on each page's `**Source:**` line**, never
by page order. A page whose URL matches no category is a hard error and the tool
exits non-zero — the mirrors' own rule, that a short rebuild must not look
complete. The tool strips the export's chrome as it cuts: `## In this article`,
`[↑ Back to top]`, the `<span id=…>` anchors, the tag characters the export
wraps round heading links, and it unwraps those links back to plain headings.
Each `**Source:**` line survives, so every rule is still traceable to its live
page.

**A rebuild changes thirteen projects, so it is gated.** `tests/test_docbuild.py`
asserts the checked-in references are byte-identical to a fresh build. Without
it, upstream revises the guide and thirteen projects keep quietly running last
year's rules.

**Six rule files, one per guide category, plus the word list split per letter.**
D7 chose six pointers because a routing table of seventy is noise; the six are
`general-guidelines`, `language-and-grammar`, `punctuation`, `formatting`,
`linking`, `developer-content`. The owner ruled the dictionary *in*, reachable,
as a seventh reference group split per letter —
`references/word-list/<letter>.md` — so a spelling lookup loads one letter and
never 420 KB. It costs one pointer line rather than twenty-six, because the
first letter of the word is the pointer.

**The `documentation` skill's line becomes a pointer at the same references.**
The owner ruled this in as well: it is the same weak pointer as the `reviewer`
and `qa` lines, in a file already in the blast radius, and leaving it would have
fixed three of the four.

**The humanizer pass becomes recorded.** `reviewer` and `qa` are audit-tier and
never implement, so the pass is a **finding**, not an edit: on any diff that adds
or rewrites a sentence or more of reader-visible prose, they name the pass
(`humanizer` for English, `humaniseur-fr` for French) and record whether it was
run. A one-word comment fix is exempt. A skill is a prompt; the complaint is that
it kept not firing, and an audit-tier skill that never mentions it cannot make it
fire.

## Consequences

- **The blast radius is 78 files per project** — `SKILL.md` and its mirror (2),
  the six rule references and their six mirrors (12), the 29 word-list
  references and their 29 mirrors (58), `reviewer` and its mirror (2), `qa` and
  its mirror (2), `documentation` and its mirror (2) — so **1014 files across the
  thirteen projects**. `sync` does not delete and there is no undo, which is why
  `sync --check` is read before `sync` runs and each project's branch and dirty
  state is recorded first.
- A reference is loaded only when the skill's body points at it. The always-loaded
  cost is one description line, not the guide.
- `sources/` now holds files that a tool writes. They are regenerable, and the
  byte-identity test is what keeps them honest; a hand-edited reference is a
  failing test rather than a silent divergence.
- The generated reference is **not** the whole mirror. "Complete" means every
  *rule* the guide states — 101 of its 105 pages — not the landing pages, the
  changelog or the glossary. Those four are named in the tool as deliberate
  exclusions, so the bound is a decision in the source rather than pages that
  quietly vanished.
- Nothing here makes a project depend on this repository: the references are
  written into the project like every other fleet file, and Reasonix reads them
  from `.reasonix/skills/`.

## Proof

```bash
python3 mirrors/tools/build_style_guide_references.py --out "$(mktemp -d)"
python3 -m unittest tests.test_docbuild -v
python3 -m unittest discover -s tests -t .
./bin/harness sync --check          # read the radius before writing it
./bin/harness sync
./bin/harness doctor
```

Tests: `tests/test_docbuild.py::StyleGuideReferencesTest` (the URL-path mapping,
the hard error on an unmapped page, the chrome stripping, the byte-identical
rebuild, and the six-plus-word-list file set) and
`tests/test_sources.py::FleetSkillTest` (references declared `owned` and mirrored
before their mirrors, no reference carrying frontmatter or a `{{` token, the
document-validity test narrowed to `SKILL.md`).

## Rejected alternatives

**Put the whole guide in the skill body.** 100k tokens loaded on every turn the
skill fires, in a fleet where the description is the part that is always pinned.
DESIGN section 8 exists to prevent exactly this.

**A fifth prose persona, a `copywriter` skill.** `writing` already owns the
user-facing register and the fleet already calls it the one to reach for first; a
second persona would duplicate its trigger, which `audit_skills` reports as a
warning by design. The register is extended, not forked.

**Restate the humanizer tell lists inside `writing`.** They are 35 KB and owned
by `humanizer` and `humaniseur-fr`; a second copy drifts on the next
distillation. `writing` points at them and picks by language.

**A new ownership class for a directory.** The classes describe *how a file is
written*, and a reference file is written `owned` and mirrored `mirror` like any
other. A class for "a folder" would put the vocabulary in the shape of the
declaration instead of the shape of the write.

**Generate the references at sync time from the mirror.** The mirror lives in
this repository and a project must never reach outside itself (DESIGN section 0).
Also, an `owned` file whose content is computed at sync is a file no test can
compare byte for byte, which is the only check that catches a silent upstream
drift.

**Split the word list per letter into the top level of `references/`.**
Twenty-nine more files at the same level as the six rule files turns a routing
table into a listing. The group is a directory, so the dictionary reads as one
thing with one pointer.
