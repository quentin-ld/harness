# ADR 0001 — the `mirror` ownership class and the site root as a target

Status: accepted
Supersedes: nothing
Relates to: DESIGN.md sections 2 and 10

## Context

`DESIGN.md` froze four ownership classes (`owned`, `block`, `merge`, `adopt`)
and a single target kind (a project: a plugin or a theme). Two things made that
insufficient, both discovered by building rather than by reasoning.

**Reasonix does not load per-project skills the way the design assumed.**
`install_skill` documents project scope as "this workspace only", and a probe
confirmed it: a skill written to `<site>/.reasonix/skills/` loaded with
`scope: project`, while a skill under a project root is invisible when the
workspace is the site. The owner works by opening the **site**, not a project.
So generating `.reasonix/skills/` into projects — which is what the first
implementation did — produced a harness that would never run in the owner's own
sessions.

**`.agents/skills/<name>/SKILL.md` and `.reasonix/skills/<name>/SKILL.md` are
the same format expressed twice.** The canonical copy must stay in a project,
because a developer who clones one project alone needs it and because
`.agents/` is agent-agnostic. The Reasonix copy must exist at the workspace
root. Writing the text twice is the drift the harness exists to remove.

## Decision

**Add a fifth ownership class, `mirror`.** A `mirror` source declares its input
as a path *inside the root being synced* rather than a template under
`sources/`. It renders tokens, parses the result as a skill document, refuses
to write a document that fails validation, and emits a canonical form.

`mirror` is the only class whose source is not in this repository, so it is
also the only one a hand edit to the output could silently satisfy. The manifest
records `from` for every mirror entry, and the audit is available without a sync
through `audit_skills`.

**Add the site root as a second target.** `sync_root` takes a root, facts,
sources and manifest metadata; `sync_project` and `sync_site` are both thin
wrappers. The site root is not a plugin or a theme and has no git repository of
its own, which is precisely why it must be generated from one that does: the
fleet control plane has no other safety net.

## Consequences

- `harness sync` now writes three things at the site root: an `AGENTS.md` block,
  and the `fleet` and `harness` skills. `--site-only` and `--site` were added;
  the site is included by default when no `--project` is given.
- The integrity suite had to grow. It walked only the static `SOURCES` tuple,
  so the site sources were unchecked, and a block payload carrying literal
  harness markers shipped and corrupted `AGENTS.md` on the *second* sync — a
  quiet, compounding failure. `test_sources.SiteSourceIntegrityTest` now covers
  the site sources, and `render.replace_block` refuses a payload that contains
  the markers at all rather than trusting templates to behave.
- Skill documents are validated in two places with one implementation
  (`sources.prepare_skill`), so what the sync refuses to write is what the audit
  complains about.
- Per-project `.reasonix/skills/` stay generated. They are not what the owner's
  sessions load, but they are what a standalone clone needs, and dropping them
  would trade one invisible failure for another.

## Rejected alternatives

**A `--site` flag on the existing single-target sync.** The site would then be
special-cased in the command layer instead of in the engine, and drift detection
for it would be written twice. The target abstraction is smaller than the
special case it replaces.

**Installing the skills globally (`~/.reasonix/skills/`).** Skill names collide
across projects: `architect` means something different in `updatronix` and in
`zenpress`. Global scope would make the wrong playbook load with no way to tell.
