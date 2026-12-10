# ADR 0038 — the control plane is orchestrator-agnostic

Status: accepted
Relates to: DESIGN.md sections 1, 2 and 7; ADR 0001, ADR 0005, ADR 0012, ADR 0036

## Context

ADR 0001 made the site root a sync target because the owner's workspace is the
site, and put the fleet control plane at `<site>/.reasonix/skills/` — the one
directory the then-current orchestrator was known to read from the workspace
root. ADR 0036 then established the wider fact: `.agents/skills` sits in the
same discovery table, and it is the spelling the canonical, agent-agnostic copy
already uses in every project.

Reasonix is defunct — unmaintained since 2026-11-12 — and by 2026-12-10 its
private spelling was the generator's last dependency on it: `site.py` declared
it, the runtime's PCP exclude list carried it, the `.gitignore` and
`.distignore` line templates appended it, and the control plane's own skills
still described the mirror ADR 0036 had already removed. `.agents/skills` is
the cross-orchestrator convention; `.reasonix/skills` was one tool's private
spelling, and the one tool that read it is gone.

## Decision

**The site control plane renders to `<site>/.agents/skills/`**, the
agent-agnostic discovery root, and its sources move from
`sources/site/reasonix/` to `sources/site/agents/`. The four skills — `fleet`,
`garage`, `graft`, `harness` — keep their content apart from the paths and the
stale mirror prose, which this pass corrects.

**The last Reasonix-specific declarations are retired.** `.reasonix/` leaves
the `.gitignore` line template; `.reasonix/`, `.reasonix` and `reasonix.toml`
leave the `.distignore` line template; the runtime's PCP exclude list drops
`.reasonix` (`.agents`, `.claude` and `.cursor` stay — that list is every
orchestrator's directory, not one's); `_INSTRUCTION_SKIP_DIRS` drops
`.reasonix` because the mirror it excluded no longer exists, and the test that
asserted the duplicate was not read twice goes with it.

**The vocabulary and the log keep the name.** The `mirror` class stays in the
vocabulary with no subject (ADR 0036), and the ADRs, the round registers and
the measured comments that tell this story keep saying `Reasonix`: they are
records of what was, and this decision is about what the generator declares.

## What was rejected

- **Keep `.reasonix/skills/`.** It couples the fleet to a defunct tool's
  private directory and buys nothing: everything that read either spelling
  read `.agents/skills` too.
- **Generate per-orchestrator copies (`.claude/skills/`, …).** A third copy of
  the same bytes, rejected in ADR 0036 for the mirror, for the same reason.
- **No control plane at the site.** ADR 0001's premise stands: the workspace
  resolves skills from its root, and the owner's workspace is the site.

## Consequences

- `sync --site-only` writes `.agents/skills/{fleet,garage,graft,harness}/`
  `SKILL.md` at the site root; the same run drops the manifest's stale
  `.reasonix/` entries, which are records for destinations no source
  declares. The site's `.reasonix/` itself was already deleted with the
  fleet's Reasonix workspaces on 2026-12-10.
- The projects' `.gitignore` and `.distignore` keep their existing
  `.reasonix/` lines — the `lines` class never removes — and the lines are
  inert: nothing generates the directory anymore.
- The runtime and `humaniseur-fr` changes reach a project at its next sync,
  one project at a time per the garage protocol; `sync --check` reports that
  drift until then.
- The control-plane skills appear in the orchestrator's pinned index at its
  next launch; a skill written mid-session is loadable but not indexed until
  then.

## Proof

```
$ python3 tools/run-tests.py
19 module(s), 872 test(s), 28.2s with 4 worker(s)
OK
$ ./bin/harness sync --site-only
  + .agents/skills/fleet/SKILL.md [owned] created
  + .agents/skills/harness/SKILL.md [owned] created
  + .agents/skills/graft/SKILL.md [owned] created
  + .agents/skills/garage/SKILL.md [owned] created
  ~ .reasonix/skills/fleet/SKILL.md …  (manifest entry pruned, all four)
$ ls /home/quentin/_DDEV/_harness/.agents/skills/
fleet  garage  graft  harness
$ python3 - <<'!'
import json
files = json.load(open("/home/quentin/_DDEV/_harness/.harness/manifest.json"))["files"]
print([k for k in files if "reasonix" in k])
[]
!
```
