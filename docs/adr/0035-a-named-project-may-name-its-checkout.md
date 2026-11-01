# ADR 0035 — a named project may name its checkout

Status: accepted
Relates to: DESIGN.md section 0, section 10; ADR 0002, ADR 0015

## Context

DESIGN section 0 makes the generator answerable for one copy of a repository:
`~/_DDEV/_harness/wp-content/{plugins,themes}/<dir>`. Every other checkout is a
replica — read, reported, never written.

That rule is right for a bare `sync`, but it made a scoped run lie. The first
`./bin/harness sync --project updatronix` resolved the slug against the site
root, wrote the generated hook into the site-root checkout, and left the
checkout the owner actually pushes at
`~/_DDEV/updatronix/wp-content/plugins/updatronix` untouched. The hook reached
that repository only because it was copied there by hand.

Naming a project is a deliberate act — `--project` already overrides the
rollout order for the same reason (ADR 0002). It must also be able to name the
repository the owner develops, or the command reports success about a copy
nobody is looking at.

## Decision

**`rollout.toml` gains a `[checkouts]` table.** A key is a slug that some stage
already names; a value is the absolute path (a leading `~` is expanded) of the
checkout that a *named* run must use. Declaring a checkout for an unknown slug,
a relative path, or a missing path is an error.

**The table applies only to an explicit `--project`.** A bare `sync` and
`sync --check` keep writing and reporting the site-root checkout the generator
is answerable for. The site root does not silently move because a project has a
second checkout; `doctor` continues to report that checkout as a replica.

**The declared checkout is loaded, not trusted by name.** `resolve_checkouts`
calls `Project.load` and refuses a directory whose slug is not the requested
slug, so a typo cannot make one project's generated files land in another.

## Consequences

- `sync --project updatronix --check` reads
  `~/_DDEV/updatronix/wp-content/plugins/updatronix`. If that checkout has
  drifted from the generator, the drift is reported instead of being hidden by
  the site-root copy. It is not rewritten unless the same command is run
  without `--check`.
- A bare `sync --check` stays clean against the site root, which is the fleet
  the generator owns; the replica report remains the place that says a second
  checkout exists.
- The two Free and Pro checkouts are the first entries. They are written down
  because they are the two repositories whose product branch, not the site
  root, is where the owner pushes.
