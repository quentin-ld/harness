---
name: harness
description: Change the generator that produces this fleet's harness — add or edit a template, sync it into projects, distil a third-party skill, or diagnose drift. Use when the request concerns the harness itself, the generated files, the git hooks, the anti-tautology gates, or aligning projects with each other.
---

# Changing the harness

The generator lives in `~/_DDEV/_harness/harness` and is versioned. Everything
it writes into projects is derived from it. The site root you are in is a
*product* of that generator, not a source.

It sits inside that site's own web root, one level above `wp-content/`, so
one workspace holds the generator, the site and every project it generates,
and nothing outside that directory is needed to work on the fleet. The
generator is a *sibling* of `wp-content/`, never below it: project discovery
reads `wp-content/plugins` and `wp-content/themes`, so it is not a project
and `rollout.toml` never lists it.

## Onboarding a project

`docs/MANIFEST.md` is the contract: the five project shapes, the twenty-two
sources `sync` writes and what each ownership class means, the migration in
order, what the migration removes, and — the part worth reading twice — the
defects the four migrations so far surfaced in projects whose gates were all
green.

Read it before onboarding anything. Every project added to this fleet goes
through it, and section 6 lists the checks the harness should be running and
is not yet.

## Commands

```bash
cd ~/_DDEV/_harness/harness
./bin/harness projects                 # what the generator can see
./bin/harness sync --check             # the blast radius, writes nothing
./bin/harness sync                     # projects + this site control plane
./bin/harness sync --site-only         # just the site control plane
./bin/harness doctor                   # drift, gaps, duplicated checkouts
```

## Never edit the output

If a generated file is wrong, the fix belongs in `sources/`. Editing the output
works until the next sync, then silently reverts. The manifest at
`<project>/.harness/manifest.json` records what is owned and its hash.

| class | meaning | where to fix it |
|---|---|---|
| `owned` | the whole file is generated | `sources/**` |
| `block` | one marked region inside a hand-written file | `sources/**/blocks/**` |
| `merge` | declared keys inside a structured file | `sources/**/merge/**` |
| `mirror` | generated from another file in the same project | that file |
| `adopt` | never written, only checked | the project itself |

`mirror` is the one class whose source is not in this repository:
`.reasonix/skills/<name>/SKILL.md` is generated from
`<project>/.agents/skills/<name>/SKILL.md`. Edit the canonical copy in the
project, then sync.

## Workflow

| step | action |
|---|---|
| 1 | change `sources/` or `harness/`, never a project by hand |
| 2 | `python3 -m unittest discover -s tests -t .` |
| 3 | `./bin/harness sync --check` to see what it would touch |
| 4 | `./bin/harness sync` |
| 5 | `./bin/harness doctor` for the fleet picture |

Regenerating is the *last* step, not a debugging tool. If the output is wrong,
fix the engine or the template.

## Third-party skills

External skills are untrusted prompts. They never reach a project directly:

```bash
./bin/harness skills search "mutation testing"
./bin/harness skills fetch trailofbits/skills/mutation-testing
./bin/harness skills scan  trailofbits/skills/mutation-testing   # deterministic, no model
./bin/harness skills distil trailofbits/skills/mutation-testing
```

`distil` writes a brief to `distilled/` with the upstream text, its provenance
and a quarantine report. Every `TODO( ... )` in the brief is a question a human
or an agent must answer. `promote` refuses a brief that still contains one, and
refuses one the deterministic scan blocks, so neither an unfinished distillation
nor a hostile one becomes a skill by accident.

## Facts worth knowing before you change the harness

- **Skills are indexed at launch.** A skill written mid-session is loadable but
  will not appear in the pinned index until Reasonix restarts. Say so instead of
  concluding the write failed.
- **Only the workspace root resolves project skills.** Per-project
  `.reasonix/skills/` are invisible from here; that is why the fleet control
  plane exists at the site root.
- **Detection is header-driven.** The same theme is checked out as
  `holdmywp-theme` in one site and `holdmywp` in another, so a directory name is
  never treated as an identity.
- **No new Python dependency.** `pyproject.toml` has an empty `dependencies`
  list and it stays that way.

## Rollout

`DESIGN.md` section 10 fixes the order: the generator, then `updatronix` and
`updatronix-pro`, then `zenpress`, then the themes. A later stage never starts
while an earlier one is red. Applying the generator fleet-wide early is how a
project ends up with a fifth maturity tier instead of an aligned one.
