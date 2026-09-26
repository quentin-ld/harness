# ADR 0012 — the generator is not a project

Status: accepted
Relates to: DESIGN.md sections 7, 8 and 9; ADR 0001; ADR 0005

## Context

`DESIGN.md` §9 — "the harness harnesses itself" — lists what the repository gets:

> - `AGENTS.md` with project facts, workflow and hard rules of its own.
> - Its own skills, under `.agents/skills/`, for the tasks that are specific to
>   running a fleet: `sync`, `doctor`, `distill`, `align`.
> - `pytest` suites for every Python module, wired into its own `pre-commit`.
> - `graft` indexing on the repo itself.
> - `.githooks/` identical in shape to the ones it generates.

Two of the five do not exist in the repository, and neither is an omission.

**The skills exist, one level up.** `sync`, `doctor` and `distill` are the
`harness` playbook; routing a request to the right project and onboarding into
it is the `fleet` playbook. Both are generated, both are in the repository as
templates, and both are written to the **site root**:

```
sources/site/reasonix/harness/SKILL.md   -> _harness/.reasonix/skills/harness/SKILL.md
sources/site/reasonix/fleet/SKILL.md     -> _harness/.reasonix/skills/fleet/SKILL.md
$ ls .agents/            # the generator
ls: cannot access '.agents': No such file or directory
```

That placement is not a preference; it is ADR 0001. Reasonix resolves skills
from the **workspace root**, and the owner's workspace is the WordPress site,
not the generator. A skill written to `<generator>/.agents/skills/` is invisible
in the owner's own sessions — which is the failure ADR 0001 was written to
record, after generating per-project `.reasonix/skills/` produced a harness that
never loaded.

**There is nothing for `graft` to index.** `graft` builds a code graph for PHP
and JavaScript. The generator is Python; the projects are the PHP and JS on this
machine, and `graft` is pointed at them, with `doctor` reporting the resolved
binary and index for each. Indexing the generator would produce an empty graph.

## Decision

**The generator carries no `.agents/` directory and no `graft` index.**

- Its fleet playbooks live in the site control plane, at
  `<site>/.reasonix/skills/{harness,fleet}/SKILL.md`, generated from
  `sources/site/**` by `sync --site-only` and asserted by
  `tests/test_sources.py::SiteSourceIntegrityTest`.
- `graft` is a project tool. The generator's own navigation is `AGENTS.md`, the
  Layout table, and the test suite.

The third item on §9's list, the `pytest` stanza, is ADR 0011; the fourth,
`.githooks/` "identical in shape", is the calibration gap **G2** in
`docs/PLUMBING-CONTROL.md` and is recorded there, not acted on — adding a
`pre-push` to the generator would be adding a gate to its own set.

## Consequences

- A reader who looks for `<generator>/.agents/skills/` and finds nothing has
  this ADR to explain it, and `sources/site/reasonix/` as the place to look.
- The generator's `README.md` and `AGENTS.md` keep pointing at the site control
  plane rather than at a directory inside the repository.
- §9's two bullets are inaccurate as locations and accurate as intent. This ADR
  is the reconciliation; `DESIGN.md` is frozen and is not edited.

## Proof

```bash
$ ls -d harness/.agents
ls: cannot access 'harness/.agents': No such file or directory
$ ls sources/site/reasonix/
fleet  harness
$ ls -la /home/quentin/_DDEV/_harness/.reasonix/skills/{harness,fleet}/SKILL.md
-rw-rw-r-- … harness/SKILL.md
-rw-rw-r-- … fleet/SKILL.md
$ python3 -m harness doctor --all | grep -c 'graft'
$ python3 -m unittest tests.test_sources.SiteSourceIntegrityTest
Ran 7 tests … OK
```

`tests/test_sources.py` asserts the two site skills exist, render, and carry a
frontmatter name matching their folder.

## Rejected alternatives

**Write the four playbooks as `<generator>/.agents/skills/{sync,doctor,distill,
align}/SKILL.md`.** They would never load: ADR 0001 measured this, and the four
names are today's `harness` and `fleet` skills. Adding a second, invisible copy
is how two sources start disagreeing about one document.

**Generate the generator's `AGENTS.md` from a template too.** The generator is
one repository with one author, and it is not a sync target — `sources/` holds
what is written *into* projects and the site, and the generator's own
instructions are hand-written for the same reason its `README.md` is.
