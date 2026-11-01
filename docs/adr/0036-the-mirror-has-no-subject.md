# ADR 0036 — the mirror has no subject

Status: accepted
Relates to: DESIGN.md sections 2 and 7; ADR 0001, ADR 0005, ADR 0030

## Context

ADR 0001 made the site root the workspace and wrote a project's skills twice:
`.agents/skills/<name>/SKILL.md` as the canonical copy, and
`.reasonix/skills/<name>/SKILL.md` as a mirror. The mirror existed because
Reasonix was believed to resolve skills from the workspace root only. The probe
that decided it wrote a skill to `<site>/.reasonix/skills/`, read it, and found
the same file under a project root invisible from the site workspace.

That probe tested one spelling of the project root. The binary's discovery
table lists four:

```
Project | <repo>/.reasonix/skills, <repo>/.agents/skills,
          <repo>/.agent/skills,   <repo>/.claude/skills
Global  | <Reasonix home>/skills, ~/.reasonix/skills,
          ~/.agents/skills, ~/.agent/skills, ~/.claude/skills
```

A project's canonical `.agents/skills/` is therefore already a discovery root.
The mirror is a second copy of the same bytes, committed in every project, whose
only job is to be the copy an agent reads. Measured before this ADR: 16 mirrored
files and about 1.3 MB per project, 60 mirror entries in a 125-entry manifest.

## Decision

**`skill_mirrors` is removed from `sources.py` and from `for_project`.** The
`.agents/skills/` copy is the only copy a project carries. The `mirror` class
stays in the class vocabulary, as `adopt` does: deleting a word from a frozen
vocabulary to make a table add up is the worse trade.

**The site control plane routes instead of copying.**
`sources/site/reasonix/garage/SKILL.md` tells the agent that a project's
playbooks are at `wp-content/plugins/<slug>/.agents/skills/<role>/SKILL.md`; the
file is read by path.

**`sync --prune` removes the mirror.** The stale entries are `mirror` class with
a recorded hash, so the prune deletes a file only when the harness wrote it and
nobody has edited it since. `.reasonix/skills/<name>/` is removed;
`.reasonix/` survives.

## What was rejected

- **Keep the mirror.** It is the same bytes twice, and the second copy is the
  one that drifts. The 60 manifest entries exist only to keep the two in step.
- **Symlink the site root to the project's `.agents`.** `sync` writes files, not
  links, and a `LINK` class would be a mechanism added for one convenience.
  Following a workspace-root symlink is also unproven.
- **Generate `.claude/skills` like Gutenberg.** That is a third copy, and
  `.claude` is a second convention Reasonix already reads. Gutenberg needs it
  because Claude Code does not read `.agents`; Reasonix does.

## Consequences

- A project is 16 files and about 1.3 MB smaller, and a skill has one edit site.
- The site workspace no longer indexes a project's skills as slash commands.
  `/garage` routes to the file and the agent reads it. That is a routing line
  instead of 16 duplicated files.
- `doctor` reports the unmanaged `.reasonix` files until each project is pruned.
  A bare `sync --prune` is never run across the fleet; the protocol prunes one
  project at a time.
- ADR 0001's conclusion — the site root is a sync target — stands. Only its
  premise about which roots Reasonix reads was incomplete.

## Proof

The discovery table above is read from
`/opt/Reasonix Studio/resources/bin/reasonix-studio-host`. The pilot that
removes the mirror reads a project skill through `/garage` before the prune, so
the replacement is observed on the machine rather than inferred from the binary.
