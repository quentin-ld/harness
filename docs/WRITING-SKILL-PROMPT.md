# Work order — the `writing` skill carries the WordPress Documentation Style Guide

Paste this file into a fresh agent session. It is the job. The register it
implements is `harness/docs/writing-skill-style-guide.md` — **read it before your
first command**, and read §Decisions twice: those nine answers are settled, and
relitigating one is the only way to get this round wrong.

---

## The job

The fleet's prose skills name the WordPress Documentation Style Guide as their
standard and carry none of it. Give `writing` the rules — the `Highlights` core
inline, the 70 rule pages as on-demand `references/` — and make the humanizer
pass a recorded step in `reviewer` and `qa`, so the machine prose stops being
written and stops surviving review.

Two things make this more than a text edit, and both are the register's:

- **The generator syncs exactly one file per skill.** `fleet_skills()`
  (`harness/sources.py:351`) declares only `<name>/SKILL.md`, `skill_mirrors()`
  (`:379`) mirrors only `SKILL.md`. A `references/` folder beside a fleet skill is
  dropped silently and no test fails. Carrying a directory is a new ownership
  question, which is why step 1 is an ADR and not a code change.
- **The style guide is 1 MB, and 58% of it is a dictionary.** The rules are 70
  pages / 417 KB ≈ 100k tokens; the word list alone is 29 pages / 420 KB. Never
  load the mirror into your context. Read it with a script, spot-check it with
  `./bin/harness docs find "<query>"`, and obey `mirrors/README.md`: look it up,
  never open it.

## Where you are

- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`. It owns `sources/` (every template), `harness/*.py` (the engine),
  `tests/` (the unittest suite), `docs/`, `mirrors/`, `rollout.toml`. It is a
  *sibling* of `wp-content/`, never below it.
- **The site** `/home/quentin/_DDEV/_harness` — a WordPress install under DDEV,
  **not** a git repository. Everything under its `wp-content/` is generated.
- **Thirteen projects** under `wp-content/` — `updatronix`, `updatronix-pro`,
  `zenpress`, `peashup-ai-product-manager` (plugins); `atelierdudome-theme`,
  `basecoat`, `basecoat-gp`, `holdmywp-theme`, `holidayinarles-theme`,
  `le-bal-des-temps-daeli-theme`, `peashup-theme`, `tdf-theme`,
  `trolinenn-theme` (themes). All at rollout stage 5.
- **This round needs no project toolchain.** It is Python, Markdown and `sync`.
  You will not run a project's gates, and nothing here changes what they run —
  the generated `writing` skill is not code the projects execute.
- **The generator is deliberately not in `graft`'s code graph** (DESIGN §9). Do
  not look for it there. Your navigation is `AGENTS.md`, its Layout table, and
  `tests/`.

## Read before your first edit, in this order

| what | why |
|---|---|
| `docs/writing-skill-style-guide.md` | the register: §Decisions, §What changes, §Work order. Each step's **Done when** is its acceptance test |
| `AGENTS.md` (the generator's) | workflow, hard rules, and the ownership classes |
| `DESIGN.md` §2, §7, §8 | the classes, the skill pipeline, and why the mirrors are lookup-only |
| `mirrors/README.md` | the rule you are about to extend |
| `mirrors/tools/build_style_guide_consolidated.py` + `tests/test_docbuild.py` | the pattern your new tool copies |
| `harness/sources.py` | `fleet_skills`, `skill_mirrors`, `for_project`, `audit_skills` |
| `harness/skilldoc.py` | the format, and the 400/1024 description bounds |
| `harness/sync.py` | `_write` (`:119`) already creates parent directories |
| `tests/test_sources.py` → `FleetSkillTest` | the four assertions your change must keep true, and the one that must be narrowed |
| `docs/adr/0005`, `0012`, `0020` | fleet skills, the mirror class, the skill pipeline's last change |
| `sources/skills/writing/SKILL.md`, then `humanizer`, `humaniseur-fr`, `documentation` | the four prose skills, and the boundary D3 and D8 draw between them |

## Rules that are not negotiable here

- **Sources, never outputs.** Everything under `wp-content/` is generated. Fix
  `sources/**` or `harness/*.py`, then `sync`.
- **The references are generated too.** Never hand-edit
  `sources/skills/writing/references/*.md`. Fix the tool or the mirror and
  rebuild — the same rule as `bin/harness`, one level down.
- **Tests before sources.** A template without its line in `tests/` is not done.
- **No new dependency.** `pyproject.toml`'s `dependencies` list stays empty.
  `re`, `pathlib` and `argparse` are enough to split a Markdown file.
- **Deterministic output.** Two rebuilds byte-identical. No timestamps, no random
  identifiers, no absolute host paths.
- **The description is the always-loaded part.** 400 chars warns, 1024 is an
  error (`harness/skilldoc.py:34`). The body has no bound; the description does.
- **The generator's own gate.** `python3 -m unittest discover -s tests -t .` and
  `./bin/harness sync --check` before every commit, both run by
  `.githooks/pre-commit`. **No `--no-verify`.** If a gate is wrong, its source is
  the fix, in a commit of its own.
- **One concern per commit**, house voice: what was wrong, the evidence, what
  changed, what was measured.

## Order

1. **ADR 0030 and the DESIGN §7 edit.** A fleet skill carrying a directory is a
   change to the pipeline's contract, and the ADR is where the rejection of the
   alternative lives. Write it from the register's §Decisions.
2. **The rebuild tool** — `mirrors/tools/build_style_guide_references.py` — with
   its tests in `tests/test_docbuild.py`. Stdlib only, `--mirror` and `--out`, no
   network. It maps by the URL path on each page's `**Source:**` line, not by page
   order, and strips the export's nav noise: `## In this article`,
   `[↑ Back to top]`, `<span id=…>` anchors, zero-width characters.
   **An unmapped page is a hard error, never a silent drop** — a short rebuild
   must not look complete.
3. **Generate the six references** into `sources/skills/writing/references/`, and
   test that the checked-in files are byte-identical to a fresh build. That test
   is the only thing standing between an upstream revision and thirteen projects
   running last year's rules.
4. **Declare them.** `sources.py`: a `SKILL_REFERENCES_DIR`, references declared
   `OWNED` and mirrored to `.reasonix/skills/<name>/references/`, all fleet files
   before the mirrors that read them from disk. Then narrow
   `test_every_fleet_skill_is_a_valid_document` to `SKILL.md` — a reference has no
   frontmatter and will otherwise fail every fleet skill in the suite.
5. **Rewrite `writing`.** The description draft in §4 of the register, the
   condensed rules, six pointers each naming its branch, the register boundary in
   one line each, the handoff to `humanizer`/`humaniseur-fr` by language, and the
   application table extended to the outputs D2 added. Its existing body stays.
6. **`reviewer` and `qa`** — the recorded pass, on the D9 bar, as a *finding*:
   both are audit-tier and never implement, so the rewrite stays the worker's job.
7. **The suite, then the blast radius.** `sync --check` and read its output
   before `sync`. The radius is **78 files per project** (`SKILL.md` and its
   mirror, six references and their six mirrors, the dictionary split per letter
   and its mirrors, `reviewer`, `qa` and `documentation` with theirs) — **1,014
   across the fleet**. The word list is what moved it off the 18 the first draft
   predicted: it was out of scope when these figures were written, and it landed.
   Then `./bin/harness doctor`.
8. **See it work.** On one project, from a session rooted in that project and
   after a Reasonix restart, hand the agent a paragraph of `readme.txt` copy and
   a French line. Check it reaches the right reference, names the right pass, and
   stays inside the project: the pinned index is per workspace, so a session at
   the site root does not list `writing` or its references at all.

## A consequence you must handle deliberately

The sync writes 1,014 files into thirteen working trees, and `sync` does not
delete: there is no undo. Before step 7, record each project's branch and dirty
state (`git -C wp-content/<kind>/<slug> status --short` and `rev-parse --abbrev-ref
HEAD`), then decide and say out loud whether the regenerated trees are committed
per project now or left dirty for the owner. **Do not push to `main`. Do not
rewrite a pushed branch.** If the answer is not obvious from the projects' state,
ask before syncing.

Second consequence, and it is not a defect: **skills are indexed at launch.** A
skill or reference written mid-session is loadable but absent from the pinned
index until Reasonix restarts. Step 8 needs the restart; do not conclude the write
failed.

## When you are done

Report, in the register's step order: what changed and where; the command that
proves each step's **Done when**; the six reference sizes and the total against
the register's table; the blast radius `sync --check` predicted and the one it
produced, with any file outside the 18-per-project set named and explained; the
description's final character count; and `git log --oneline` for the generator
plus the branch state of every project.

## Where to stop and ask

- **Two items the register leaves open, and the owner has not ruled.** The word
  list as a seventh reference group split per letter (26 files, so a lookup is
  never a load), and `documentation`'s line — "US English, WordPress
  Documentation Style Guide for user-facing prose" — which is the same weak
  pointer as the two in step 6. Ask once, at the start, and write down the answer.
  Silence means both stay out, and the register's §Out of scope already says why.
- **Where the guide and the tell lists collide outside D8's rule.** The register
  names three (dashes, apostrophes, quotation marks) and resolves them by
  register. If splitting the pages turns up a fourth, bring the two texts and the
  choice — do not decide it in the skill's voice.
- **If `sync --check` shows a file outside the predicted set.** Stop and report;
  the engine change is wider than the register assumed.
- **If determinism seems to need a dependency.** It does not. The answer is a
  different split, not a new library — `pyproject.toml`'s dependency list is a
  contract, and this round is not the one to change it.
