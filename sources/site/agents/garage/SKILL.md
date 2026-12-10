---
name: garage
description: >-
  Run one project through the harness — diagnose, upgrade, prove, log. Use when
  a project enters or leaves the garage, or when the factory and a project
  disagree.
---

# The garage

This is the routing layer for one project's visit to the harness. The protocol
is `harness/docs/GARAGE.md`; the record is `harness/docs/GARAGE-LOG.md`.

## 1 · Name the project

The fleet table in `AGENTS.md` at the workspace root lists the repositories
under `wp-content/`. The request usually names one; if it does not, ask once.
Then read, in this order:

- `<checkout>/AGENTS.md`, the project's own contract;
- `<checkout>/workflow.md`, the commands;
- the role playbook the task needs: `<checkout>/.agents/skills/<role>/SKILL.md`.

`doctor --project` prints `<checkout>`. Under the site it is
`wp-content/plugins/<slug>` (or `themes`); a declared checkout is elsewhere, and
`doctor` is what says which.

The project's skills are in its own `.agents/skills/`; there is no copy at the
site root. Read the one you need, not the folder.

## 2 · Measure before touching

From the factory checkout (`harness/` in this workspace):

```bash
./bin/harness doctor --project <slug>
./bin/harness sync --check --project <slug>
```

Neither writes. `doctor` names the authoritative checkout; a declared checkout
is the one the owner pushes, and the site-root copy is a replica. Keep both
outputs in `.agents/tasks/YYYY-MM-DD-garage-<slug>.md`.

## 3 · Classify and upgrade

- **Factory-driven**: change `sources/`, run the generator suite, then
  `./bin/harness sync --project <slug>`.
- **Project-driven**: edit the project. If the change generalizes, harvest it
  into `sources/` and an ADR before a second project receives it.
- **Both**: separate commits, factory first.

One subject per commit. Never copy a generated file from one project to another
by hand.

## 4 · Leave with proofs

1. `./bin/harness sync --check --project <slug>` prints `in sync.`
2. `./bin/harness doctor --project <slug>` reports no finding other than a
   `replicated at` line; a replica is information, not a failed exit.
3. `<checkout>/bin/harness verify` is green.
4. `git -C <checkout> status --porcelain` is empty.

If a generated file is no longer managed,
`./bin/harness sync --prune --project <slug>` removes it only when the manifest
proves the harness wrote it and nobody edited it since. A refusal is a person's
decision.

## 5 · Record the passage

Append to `harness/docs/GARAGE-LOG.md`: branch, commit, the four proofs, what
was harvested, what stayed specific. Only then does the next project enter.
