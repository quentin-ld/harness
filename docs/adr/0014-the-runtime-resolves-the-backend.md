# ADR 0014 — the runtime resolves the backend itself

Status: accepted
Relates to: DESIGN.md section 3

## Context

`DESIGN.md` §3 fixes backend resolution as DDEV, then LocalWP, then the host, and
describes how the LocalWP half works:

> - DDEV is the target platform. LocalWP is a **compatibility floor**, not a
>   second implementation: the fallback reuses the existing
>   `.config/local-wp-cli.sh` resolution logic, it does not fork it.

`.config/local-wp-cli.sh` no longer exists. It was a hand-written per-project
file, it is named in `DESIGN.md` §4's migration list of what the harness
removes, and `docs/TOOLCHAIN.md` and the projects' own `BUILD.md` record it as
**removed**:

```bash
$ find wp-content harness -name 'local-wp-cli.sh' -not -path '*/node_modules/*'
(nothing)
$ grep -n 'local-wp-cli' wp-content/plugins/updatronix/.agents/docs/BUILD.md
| `.config/local-wp-cli.sh` | **Removed.** `bin/harness` resolves the backend itself (DDEV → LocalWP → host) |
```

So the sentence has been describing a file the fleet deleted, and the thing it
was protecting — "the fallback reuses the existing logic, it does not fork it" —
is the property that has to be restated, because there is no longer an existing
logic to reuse.

The runtime now implements the LocalWP half directly, and it says why in the
code:

> The hand-written `.config/local-wp-cli.sh` resolved this from
> `~/.config/Local/sites.json` with an embedded Python helper. Bash cannot parse
> JSON without a dependency and this runtime is required to run with none, so
> the entry is located by matching the `cd` line it already contains against the
> WordPress root. `LOCAL_SITE_SHELL` still overrides.

## Decision

**The runtime resolves the execution backend itself, for all three levels, with
no per-project helper file.**

- `ddev` when `.ddev/config.yaml` is present and `ddev` responds.
- LocalWP otherwise, by reading the shell entry Local writes at
  `~/.config/Local/ssh-entry/*.sh` and matching the `cd` line it contains
  against the WordPress root. `LOCAL_SITE_SHELL` overrides.
- The host when neither matches.

Nothing is sourced raw from the project: the entry is *read*, its `cd` target
compared, and the chosen file is sourced for its exports and nothing else. The
constraint that shaped the old file — bash must not parse JSON, and the runtime
has no dependencies — is the same constraint that shaped the runtime's version
of it.

## Consequences

- §3's second bullet is corrected in its *mechanism*. The floor is still a
  floor: no project gets a second, forked implementation, because there is no
  project-side implementation to fork. A project that deleted its
  `.config/local-wp-cli.sh` and never noticed is the reason this is worth
  saying out loud.
- `_find_local_shell` is the single place LocalWP is understood. A project that
  needs a different Local checkout sets `LOCAL_SITE_SHELL`; it does not add a
  file.
- The generator resolves nothing: this is the project runtime's job, and the
  generated `bin/harness` carries it.

## Proof

```bash
$ grep -n '_find_local_shell()' sources/common/runtime/bin__harness
$ grep -c 'local-wp-cli.sh' sources/common/runtime/bin__harness   # 4, every one of them a comment saying where it went
$ find wp-content -name 'local-wp-cli.sh' -not -path '*/node_modules/*'
(nothing)
$ cd wp-content/plugins/updatronix && bash bin/harness doctor | head -5
backend     ddev
```

`tests/test_runtime.py::test_local_discovery_needs_no_interpreter_beyond_bash`
and `::test_local_shell_is_filtered_not_sourced_raw` cover the two properties
this decision rests on.

## Rejected alternatives

**Keep generating `.config/local-wp-cli.sh`.** It is a per-project copy of logic
the runtime already has, and a copy is a thing that drifts. `.config/` is
excluded from every archive and its whole contents were a leak once; a file that
exists only to be sourced by a script that can do the work itself is the shape
that produced the duplicate exclusion lists this fleet has already removed
twice (ADR 0004, ADR 0008).

**Parse `sites.json` with the embedded Python helper the old file used.** The
old file could, because it ran on the host in a shell that had Python. The
runtime must run with no interpreter beyond bash — that is the reason it is
bash — so it reads the `ssh-entry` scripts Local already writes instead.
