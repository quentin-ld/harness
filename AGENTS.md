# wp-harness — Agent Instructions

## Communication

Messages may arrive in French or English. **Always reply in US English** in
anything written to this repository. Chat replies may follow the owner's
language.

**Reply verbosity:** conclusion first, then evidence. No preamble, no recap.
Action over explanation. 1–4 lines unless the task needs more. **Stop when
done.**

## Project Facts

| | |
|---|---|
| Purpose | generate and maintain the agent harness of every WordPress project on this machine |
| Runtime | Python 3.11+, **stdlib only** — no dependency may be added without an ADR |
| Entry point | `bin/harness` (a shim over `python3 -m harness`) |
| Tests | `python3 tools/run-tests.py` — one process per module, four at a time |
| Design contract | `DESIGN.md` — the current design; a decision changes by an ADR **and** an edit here (ADR 0015) |
| Language | Python here, **bash in the projects** (see DESIGN section 1) |

## The one rule that explains all the others

**A project must never depend on this repository.** Every other developer
clones one project and gets a working toolchain. Nothing generated may
reference a path outside the project it lands in.

If a change would make a project import, source, or fetch something from here
at run time, the change is wrong.

## Layout

| Path | Role |
|---|---|
| `harness/` | the generator: `project`, `sources`, `render`, `sync`, `scaffold`, `skills`, `cli` |
| `sources/` | the **source of truth** for everything generated into projects |
| `sources/scaffold/` | the block-theme templates, presets and fonts the scaffold writes once |
| `tests/` | unittest suite; no network except the explicit skills tests |
| `mirrors/` | upstream documentation mirrors, out of the projects (DESIGN 8); `./bin/harness docs find "<query>"` looks them up by line |
| `vendor/skills-cache/` | quarantine for third-party skills; gitignored, untrusted |
| `distilled/` | distillation briefs, awaiting promotion into `sources/` |
| `rollout.toml` | the adoption order, enforced by the generator (ADR 0002) |
| `docs/adr/` | the decision log: why, and what was rejected |

Two kinds of target are generated: **projects** (plugins and themes) and the
**site root**, which is where the owner's agent workspace actually points.
Orchestrators resolve skills from the workspace root, so the fleet control
plane has to live at the site — see ADR 0001 and ADR 0038.

**Two files are called `bin/harness`, and a register that names it means one of
them.** `harness/bin/harness` is the **launcher**: five lines,
`exec env PYTHONPATH=… python3 -m harness`, and it runs *this* repository.
`sources/common/runtime/bin__harness` is the **runtime**: the template `sync`
renders into every project as that project's `bin/harness`, which is what a
project's gates, hooks and `composer.json` scripts call. A round register, a
skill or a commit message that says `bin/harness` means the runtime — the
template here, the generated file there — unless it says the launcher. The
template carries no execute bit, deliberately: `sync` gives the rendered copy
its mode from `SourceFile.mode` (`tests/test_sources.py` fails on a bit here),
so a bit on the template would be a second declaration of a fact the source
already carries, in the file a reader finds first.

A plugin and a theme are not the same harness (ADR 0009): a plugin carries the
full test layer, a theme carries none of it. Everything else — the runtime, the
hooks, the skills, the lint gates and the build — is identical. A template that
differs by kind expresses it with `scope`, or a fact `project.py` derives; the
runtime and the hooks ask `PROJECT_KIND` directly.

## Ownership classes

Every generated file is one of seven classes: `owned`, `block`, `merge`,
`mirror`, `lines`, `seed` or `adopt` (DESIGN 2). Choosing the wrong class is the
most expensive mistake available here:

- `owned` — the whole file is ours. Only for files nobody has a reason to edit.
- `block` — a marked region inside a hand-written file. **Default choice.**
- `merge` — declared keys inside a structured file.
- `mirror` — regenerated from another file **in the same project** (no subject
  today; ADR 0036).
- `lines` — append what is missing to a line list; never remove, never reorder.
- `seed` — written once, then the project's; never rewritten, never drift.
- `adopt` — never written; only checked and reported.

Never widen a class to make a sync simpler. That trade destroys someone's work.

## Hard Rules

**Tests before sources.** Adding a template without adding it to
`tests/test_sources.py` coverage is not done. The suite checks that every
declared template exists, renders for both a plugin and a theme, and leaves no
`{{` behind.

**No new dependency.** `pyproject.toml` has an empty `dependencies` list and it
stays that way. `urllib`, `json`, `subprocess` and `dataclasses` are enough for
what this does.

**Never write outside a project root.** All writes go through
`sync._resolve_within`. Do not add a bypass.

**Untrusted input stays untrusted.** Anything fetched from skills.sh goes to
`vendor/skills-cache/`, is scanned deterministically, and reaches
`.agents/skills/` only as a distillate with provenance. `promote` refuses a
brief that still contains `TODO(`.

**Deterministic output.** No timestamps, no random identifiers, no absolute
host paths in generated files. Two syncs of the same input must produce
byte-identical output — `test_sync.py` asserts it.

## Workflow

| Step | Action |
|---|---|
| 1 | change `sources/` or `harness/`, never a project by hand |
| 2 | `python3 -m unittest discover -s tests -t .` |
| 3 | `./bin/harness sync --check --project <slug>` to see the blast radius |
| 4 | `./bin/harness sync --project <slug>` |
| 5 | `./bin/harness doctor` for the fleet picture |

Regenerating a project is the *last* step, never the debugging tool. If the
output is wrong, fix the source or the engine.

## Rollout

Step 2 of `DESIGN.md` is `updatronix` + `updatronix-pro`, and it was fully
green before stage 3 (`zenpress`) started. The themes are retired from
management (ADR 0039) — the generator neither discovers nor writes them — and
the next adoption is the scaffolded block theme. Applying the generator to a
project the rollout has not reached makes the fleet harder to reason about,
not easier.
