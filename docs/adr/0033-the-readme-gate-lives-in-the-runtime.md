# ADR 0033 — the README conformance gate lives in the runtime

Status: accepted
Relates to: DESIGN.md section 4; ADR 0010, ADR 0032; `docs/README-CONTRACT.md`

## Context

A README announces four facts about itself: the WordPress floor, the version it
was tested against, the PHP floor, and the version it ships as. The project
header declares the same four. Nothing compared them, and the copies diverged —
`docs/TEXT-TASKS.md` found a version badge at `1.1.5` while the plugin was
`1.2.0` (P11), a second project with the same defect (P15), and five themes whose
`readme.txt` declared a PHP floor the code did not (P10). All were closed by
hand.

The generator grew `readme check` alongside the generated `compat` region
(ADR 0032). It **reports** and exits 0. The program's decision D7 was to flip it
to blocking once the fleet was green, and the fleet is green: twelve of twelve,
zero findings.

The flip hit a constraint the plan had not seen. A project's `pre-push` runs
**that project's** `bin/harness` — the bash runtime — and §0's first rule is that
a project never depends on this repository. A hook cannot call the generator's
Python, and leaving the check generator-side means a project's own push is never
gated by it.

## Decision

**The check is implemented in the runtime** (`sources/common/runtime/bin__harness`)
as `bin/harness readme check`. It reads the four header fields from
`PROJECT_MAIN_FILE` — `style.css` for a theme, the plugin file for a plugin, so
one path serves both and it never asks which kind it is — the `compat` region and
the shields.io badges from `README.md`, and the four fields from `readme.txt`.

**`pre-push` runs it unconditionally**, beside `lint`. Both kinds carry a README,
so unlike the suite and `mutation` stages there is no `PROJECT_KIND` branch.

**It answers with the contract's ids** — `DR1`–`DR8` for the announced facts,
`ST3` for a missing region — the same ones the generator's check uses, so a
finding means the same thing wherever it is reported.

**Absent is not a finding, on either side.** A project that declares no WordPress
floor has nothing to disagree with. For that reason the runtime parses the header
rather than comparing against a value baked into it at sync time:
`PROJECT_WP_MIN` renders as `6.2` when the header is silent, and comparing
against that would have reported drift on the two themes that declare no floor —
and, worse, asserted a claim the project never made.

**The generator keeps its own `readme check`**, reporting rather than gating: the
owner's fleet-wide view, over twelve projects at once.

## Consequences

- Every push runs the check. It is cheap — it reads files and enters no toolchain
  of its own — and it is green on all twelve projects, so it does not red a push
  on adoption.
- The runtime's own comments are subject to the generator-leak guard
  (`tests/test_no_generator_leak.py`), and it bit on the first attempt: the
  comment block named the generator and cited `DESIGN.md` and
  `docs/README-CONTRACT.md`, none of which a project carries. The commit hook
  refused the commit, which is the guard doing its job on the first thing that
  crossed it.
- `readme.txt` is compared where it exists. Two projects do not ship one, and
  that is a decision rather than a gap (D4).
- DESIGN.md §4's `pre-push` row said `< 90 s` while this hook has carried
  `BUDGET=270` since the performance round. Corrected while adding the row.

## Proof

```bash
$ python3 -m unittest tests.test_runtime.ReadmeCheckTest
Ran 6 tests — OK
$ # the P11 defect, injected into updatronix's README: badge 1.1.5, header 1.2.0
$ bin/harness readme check
  [DR5] a badge announces version '1.1.5'; the header declares '1.2.0'
1 README finding(s): an announced fact disagrees with the header.   # exit 1
$ cd harness && ./bin/harness sync --check | tail -1
in sync.
```

`ReadmeCheckTest` also holds the two cases that would otherwise rot: a check that
cannot fail (the injected defect above, as a test) and a URL-encoded badge, since
shields.io writes `8.1+` as `8.1%2B` and a check that read that literally would
report drift on every project carrying a PHP badge.

## Rejected alternatives

**Generator-side only.** `sync --check` already covers the generated region, and
the generator can compare the hand-typed claims too. It cannot gate a project's
push, and the fleet has no external CI (§4): drift introduced by a project's own
commit would wait for the owner's next fleet-wide run, which may be days later.

**A project hook that calls the generator's check.** The shortest path, and it
breaks §0 outright.

**Bake the expected values into the runtime at sync time.** Fewer lines, and it
reintroduces the fabrication: the baked `PROJECT_WP_MIN` is `6.2` for a project
whose header says nothing, so the comparison would invent a floor and then report
drift against its own invention.
