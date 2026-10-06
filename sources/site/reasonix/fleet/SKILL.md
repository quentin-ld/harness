---
name: fleet
description: Route a request to the right project inside the {{SITE_NAME}} workspace, and onboard into it before editing. Use when the target project is not obvious, when a request spans more than one project, when starting work in a project you have not touched yet, or when you need to know which playbook applies.
---

# Working across the fleet

{{SITE_URL}} holds {{FLEET_COUNT}} projects. Most mistakes here are not code
mistakes, they are **wrong-project** mistakes: reading the sibling copy of a
theme, editing the same file in two checkouts, or applying one project's rules
to another. This skill exists to make that impossible.

## 1 · Name the project before anything else

{{FLEET_TABLE}}

If the request does not name a project and the paths do not make it obvious,
**ask once**. A single question costs a line; a change applied to the wrong
plugin costs a rollback.

Watch for near-duplicates. Several themes are checked out in more than one
site, and the directory name is not the identity:

| what you see | what it actually is |
|---|---|
| `wp-content/themes/homey-child` | the `holidayinarles-theme` repository |
| `wp-content/themes/holdmywp` in another site | the same `holdmywp-theme` repository |

**Only `~/_DDEV/_harness` is authoritative.** If you notice a second checkout of
the same repository, say so and stop — do not edit both. `./bin/harness doctor`
lists them.

## 2 · Onboard before you edit

Four steps, in order. Skipping step 1 is how an agent invents a convention the
project already decided against.

1. **Read `<project>/AGENTS.md`.** It carries the project facts (slug, storage,
   REST namespace, PHP floor), its workflow, its model tiers and its hard
   rules. It is the contract.
2. **Run `<project>/bin/harness doctor`.** It reports the backend (DDEV,
   LocalWP or host), which tools exist, and whether the harness files have
   drifted.
3. **Query the code graph before reading files.**
   `<project>/bin/harness graft ask "<question>" --source`. The result inlines
   the crux of each hit at `file:line`. Reading whole files to rebuild
   understanding the graph already has is the most common way to waste a
   context window. The `/graft` skill is the rule and the command table; each
   project carries the full playbook at `.agents/skills/graft/SKILL.md`.
4. **Load the role playbook.** The project keeps them in
   `.agents/skills/<role>/SKILL.md` and mirrors them into `.reasonix/skills/`.
   Read the file; the mirror is what Reasonix indexes. `fleet`, `harness` and
   `graft` are loadable here, at the workspace root, because they are about the
   fleet rather than about one project.

| the task is | the playbook |
|---|---|
| any change at all | `architect` |
| continuing after a rotation | `resume` |
| before shipping | `reviewer`, then `security` |
| adversarial audit | `qa` |
| cutting a release | `release` |
| finding code, or any task that starts with a question | `/graft` |

Loading the wrong one is not a style error: `architect` plans and implements,
`qa` and `security` are forbidden from implementing. An audit thread that starts
writing code has stopped being an audit.

## 3 · Work in the project's own tools

```bash
cd wp-content/plugins/<slug>
bin/harness lint          # WPCS + PHPStan
bin/harness test          # unit suite
bin/harness mutation      # anti-tautology, on the diff
bin/harness verify        # the pre-push gate
bin/harness pot && bin/harness zip
```

The runner resolves DDEV, then LocalWP, then the host for you. Calling `php` or
`npm` directly fails on this machine in a way that reads like a broken project.

## 4 · Changes that span projects

A change to shared behaviour is not one change. Do it as a sequence, and finish
each project before starting the next:

1. Do the primary project fully — code, tests, gates green.
2. Then the dependent project, re-reading its own `AGENTS.md`; it may not share
   the primary's conventions.
3. Re-run `./bin/harness doctor` from `~/_DDEV/_harness/harness` at the end to confirm
   nothing drifted.

Never copy a file from one project to another to "keep them aligned". Alignment
comes from the generator, and a hand copy is drift that nobody will notice
until it breaks a build.
