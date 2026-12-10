# wp-harness

Generator, registry and skill distillery for the agent harness of every
WordPress project on this machine.

**Projects never depend on this repository.** This repo is the source of truth
that *writes* the harness into each project; the projects are self-contained
and committed. A developer who clones `updatronix` alone gets a working
toolchain with no extra install. See [DESIGN.md](DESIGN.md), section 0.

## Quick start

```bash
./bin/harness projects                    # what the generator can see
./bin/harness sync --check                # what it would change (writes nothing)
./bin/harness sync                        # projects + the site control plane
./bin/harness sync --site-only            # just the site control plane
./bin/harness doctor                      # drift, gaps, duplicated checkouts
```

No install, no dependency: Python 3.11+ and the standard library. Run the
tests with:

```bash
python3 -m unittest discover -s tests -t .
```

## Two kinds of target

**Projects** — the plugins and themes under `wp-content/`. Generated files land
in the project and are committed there, so the project stands alone.

**The site root** — the WordPress install itself, which is where the owner's
agent workspace actually points. Orchestrators resolve skills from the workspace
root, so a skill written into a project is invisible during real work; the
fleet control plane has to live at the site. This was verified rather than
assumed — see [ADR 0001](docs/adr/0001-mirror-class-and-site-target.md) and
[ADR 0038](docs/adr/0038-the-control-plane-is-orchestrator-agnostic.md).

The site root is not a git repository. Everything generated there is
reproducible from this one, which is.

## What it produces

| artifact | class | purpose |
|---|---|---|
| `bin/harness` | owned | backend resolution (DDEV → LocalWP → host) and every gate |
| `bin/check-test-antipatterns.php` | owned | tokenizer scan for assertions that cannot fail |
| `.githooks/{pre-commit,pre-push,pre-release}` | owned | the three local gates |
| `.harness/manifest.json` | owned | what the generator owns, with hashes |
| `AGENTS.md`, `workflow.md` | block | a marked region inside hand-written files |
| `composer.json`, `package.json` | merge | declared script keys, plus the pinned `@nanonets/graft` devDependency |
| `.gitignore`, `.distignore` | lines | exclusions appended, never reordered |

At the site root it additionally produces `AGENTS.md` (the fleet table and the
two non-negotiable rules), the `fleet`, `harness` and `graft` skills, and
`.ddev/web-build/Dockerfile` — the one install of `graft` that serves every
project in the container they share (ADR 0026).

Nothing else in a project is ever touched.

## Skills

**Third-party skills**, from skills.sh:

```bash
./bin/harness skills search "mutation testing"
./bin/harness skills fetch trailofbits/skills/mutation-testing
./bin/harness skills scan trailofbits/skills/mutation-testing
./bin/harness skills distil trailofbits/skills/mutation-testing
```

`npx skills` is not used: it needs Node, which the host does not have. The
skills.sh HTTP API is the transport. Third-party skills are treated as
untrusted prompts: quarantined, scanned, and only ever promoted as a distillate
carrying its provenance.

**Project skills** live in `<project>/.agents/skills/` — the project's own,
plus the fleet skills synced in identical from `sources/skills/` — and that is
the copy the orchestrator loads (ADR 0036).

## Why the design looks like this

Read [DESIGN.md](DESIGN.md). It is short, it describes what the harness does
now, and every non-obvious choice in the code points back to a section in it.

Each decision has an ADR under [docs/adr/](docs/adr/) holding the reasoning, the
alternatives that were rejected and the proof. A decision is changed by writing
one of those **and** updating `DESIGN.md` in the same commit (ADR 0015); a stale
count or a command name is a correction and needs no ADR.

## Status

| stage | scope | state |
|---|---|---|
| 1 | generator, runtime, site control plane, tests | done |
| 2 | `updatronix`, `updatronix-pro` | adopted; gates green |
| 3 | `zenpress` | adopted; gates green |
| 4 | `holdmywp-theme`, `peashup-theme`, `basecoat`, `basecoat-gp` | adopted; gates green |
| 5 | the remaining four themes and `peashup-ai-product-manager` | adopted; gates green |
