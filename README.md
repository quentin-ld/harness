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
./bin/harness sync --project updatronix   # apply
./bin/harness doctor                      # drift, gaps, duplicated checkouts
```

No install, no dependency: Python 3.11+ and the standard library. Run the
tests with:

```bash
python3 -m unittest discover -s tests -t .
```

## What it produces

| artifact | class | purpose |
|---|---|---|
| `bin/harness` | owned | backend resolution (DDEV → LocalWP → host) and every gate |
| `bin/check-test-antipatterns.php` | owned | tokenizer scan for assertions that cannot fail |
| `.githooks/{pre-commit,pre-push,pre-release}` | owned | the three local gates |
| `.harness/manifest.json` | owned | what the generator owns, with hashes |
| `AGENTS.md`, `workflow.md` | block | a marked region inside hand-written files |
| `composer.json`, `package.json` | merge | declared script keys only |

Nothing else in a project is ever touched.

## Skills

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

## Why the design looks like this

Read [DESIGN.md](DESIGN.md). It is short, it is frozen, and every non-obvious
choice in the code points back to a section in it.

## Status

| stage | scope | state |
|---|---|---|
| 1 | generator, runtime, tests, own harness | done |
| 2 | `updatronix`, `updatronix-pro` | synced; gates not yet green |
| 3 | `zenpress` | not started |
| 4 | the 10 themes | not started |
| 5 | other DDEV sites, LocalWP checkouts | not started |
