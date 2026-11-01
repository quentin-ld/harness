# ADR 0037 — DDEV is the only backend

Status: accepted
Relates to: DESIGN.md section 3; ADR 0003, ADR 0014, ADR 0031

## Context

The runtime resolves three levels: DDEV, then LocalWP, then the host. LocalWP
was a compatibility floor. `_find_local_shell` reads the shell entry Local writes
under `~/.config/Local/ssh-entry/`, matches the `cd` line it contains against the
WordPress root, and sources it for its exports. `registry.default_search_roots`
also scans `~/Local Sites` for replica checkouts.

Neither is used any more. The fleet is DDEV: every project carries
`.ddev/config.yaml`, the disposable test sites are DDEV, and the `~/Local Sites`
era is over. The floor costs every project's runtime a branch, a label and a set
of comments, and the replica report a scan of a directory that no longer holds a
live site.

## Decision

**The runtime supports DDEV and the host, in that order.** The LocalWP branch is
removed: `_find_local_shell`, `_source_local_shell`, `_local_exec`,
`LOCAL_SITE_SHELL`, the `local` label, the `local)` dispatch arms and the
comments that describe them. `bin/harness help` keeps working outside DDEV, and
the host remains the last resort for a command that does not need PHP or Node.

**`registry.default_search_roots` no longer scans `~/Local Sites`.** The DDEV
sites under `~/_DDEV` are the replicas this machine has; a LocalWP path that
still exists on disk is not a checkout the generator should keep reporting.

**The docs follow the code.** `AGENTS.harness.md`, `workflow.harness.md`,
`README.harness.md`, the `fleet`, `harness` and `graft` skills and DESIGN
section 3 stop naming LocalWP.

## What was rejected

- **Keep LocalWP as a compatibility floor.** A floor nobody stands on is a
  branch every project pays for. The owner's sites are DDEV; a LocalWP clone is
  not a supported development environment for this fleet.
- **Remove the host fallback too.** `help` must not need DDEV up (ADR 0031), and
  a shell-only command should still work when the container is stopped. The host
  is a last resort, not a second implementation.
- **Parse `sites.json` instead.** The runtime may not use an interpreter beyond
  bash, which is why the shell entry was read and its `cd` line compared. That
  constraint disappears with the feature.

## Consequences

- The runtime is shorter and the backend probe does one fewer lookup.
- A project cloned onto a machine that still uses LocalWP falls back to the host
  and fails on PHP or Node; the error names the missing tool rather than a
  backend. That is the honest failure for an unsupported environment.
- `doctor` no longer reports `~/Local Sites` checkouts. A replica there, if one
  survives, is invisible until it is moved under `~/_DDEV`.
- The registry's `default_search_roots` is DDEV-only, so the replica walk is
  faster and no longer reports test fixtures under a Local site.

## Proof

The factory suite covers the two remaining backends and the registry roots; the
DDEV resolution is exercised by `doctor` on a pilot and by `bin/harness help`
outside the container. The LocalWP tests are deleted with the feature, not
skipped.
