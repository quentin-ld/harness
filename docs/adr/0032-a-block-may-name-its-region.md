# ADR 0032 — a `block` may name its region

Status: accepted
Relates to: DESIGN.md section 2; `docs/README-CONTRACT.md`; ADR 0001, ADR 0013, ADR 0015

## Context

The `block` class manages one marked region inside a hand-written file, and it
manages **exactly one**. `render.replace_block` refused a second (`expected one
harness block, found N`), and the reason was sound:

> Exactly one region per file: two make "which one wins" ambiguous, and
> ambiguity in a generator is a silent data-loss bug.

That rule now blocks a requirement. The README announces four facts a project
also declares in its plugin or theme header — the WordPress floor, the version
it was tested against, the PHP floor, and the version it ships as — and nothing
compared the copies. `docs/TEXT-TASKS.md` found them diverged and closed them by
hand:

- **P11** — `updatronix`'s README badge said `1.1.5` while the plugin was
  `1.2.0`.
- **P15** — the same class of defect on `updatronix-pro`.
- **P10** — five themes' `readme.txt` declared a PHP floor the code did not.

The program that answers this (`docs/README-PLAN.md`, decisions D3 and D9) wants
those facts **generated from the header** rather than checked after the fact, so
they cannot diverge in the first place. That is a second region in `README.md`.

The markers already committed in twelve repositories are the **unnamed** pair
`<!-- harness:start -->` / `<!-- harness:end -->`. Whatever is decided, those
may not change shape.

## Decision

**A `block` source may name its region.** `SourceFile.region` is `None` for the
default region and a name otherwise, and the markers become
`<!-- harness:<name>:start -->` / `<!-- harness:<name>:end -->`. The name slot
is only a marker when a second colon closes it, so `<!-- harness:start-notes -->`
stays ordinary prose — a shape a test already guarded.

**The default region is unchanged.** `replace_block` still inserts when absent
and replaces when present, so every marker already committed keeps working. The
one-region rule becomes one region **per name**.

**A named region is replace-only.** Absent is *not* an insert. Where a
requirements table belongs is a decision about the document, and the payload
cannot make it — the generator cannot tell `## Compatibility` from the hero. So
`sync` reports the missing region (`UNCHANGED`, with the reason) and the markers
are placed once, by hand, from `docs/README-CONTRACT.md`. `render.replace_region`
raises on absence, which is the defensive half; `sync._apply_block` checks first,
so a mid-migration fleet does not turn `sync --check` red.

**`README.md` carries three sources, in order:** the `seed` skeleton, the default
development block, then the `compat` block. The compatibility region renders from
the header through `PROJECT_COMPAT_ROWS` — the WordPress and PHP floors and the
version, parsed from the same header block as `wp_min`, so an announced version
cannot diverge from the code. It carries **bullets only**: the `### Requirements`
heading is the project's, so a project whose first requirement is a prerequisite
keeps it above the generated floors rather than below them.

**The licence is deliberately not generated.** The header states it in
WordPress's spelling (`GPL v2 or later`) while a GitHub README and its badge use
the SPDX id (`GPL-2.0-or-later`). Rendering one into the other would make the
badge disagree with the region and would drop the link to the project's own
`LICENSE` file. `PROJECT_LICENSE` is a fact on the project's surface; no README
template uses it.

**The skeleton seeds both regions**, and places the default region after
`## Installation` rather than before it. That is a correction, not a decision:
the ordering defect the program opened on was the template's marker position, so
nine READMEs led with `## Development` because `README.skeleton.md` put its
markers between the intro and the installation steps.

## Consequences

- `harness readme check` reads the announcement back: the region against the
  header (`DR1`–`DR4`), the hand-written badges against the header (`DR5`,
  `DR6`), and `readme.txt` against the header (`DR7`, `DR8`). It reports by
  default and fails only under `--gate` (ADR 0021, decision D7).
- The fleet's `sync --check` stays green through the migration, because a
  missing named region is a report and not drift. Measured below.
- `docs/MANIFEST.md` and the site `harness` skill both count the sources, so
  both moved from twenty-four to twenty-five; `tests/test_doc_claims.py` holds
  them to `len(SOURCES)` and failed until they did.
- The template payload guard widens from the two literal default markers to any
  harness marker of either form. A `compat` payload that carried its own markers
  would corrupt the file on the next sync exactly as a default one would.

## Proof

```bash
$ python3 -m unittest tests.test_render tests.test_sources tests.test_readme
OK
$ ./bin/harness sync --check | tail -1
in sync.
$ ./bin/harness readme check | tail -1
12 finding(s).          # twelve ST3 "no compat region", zero drift
```

`tests/test_render.py::NamedRegionTest` proves the default region is unchanged,
that a named region is replaced in place and never inserted, that the two regions
are isolated, and that a duplicate or unbalanced named region is refused.
`tests/test_sources.py::ReadmeCompatSourceTest` proves the declaration — one
`compat` source on `README.md`, the default region still unnamed, the seed
before both blocks, and the skeleton's ordering.

## Rejected alternatives

**Insert a named region at an anchor.** A heading list could place `compat`
under `## Compatibility`. It was rejected because the anchor has to know which
heading and on which side, the rule differs per region, and a wrong guess
rewrites a section of a README in twelve repositories at once. Reporting the
absence costs one hand edit per project and cannot guess wrong.

**Allow several unnamed regions and fill them in order.** That is exactly the
ambiguity the single-region rule was written for: the second sync cannot tell
which region it filled last time.

**Put the compatibility facts inside the existing default region.** The
requirements belong to the reader deciding whether to install; the development
block belongs to a developer who already has. One region holding both makes the
developer onboarding the first thing a prospective user reads — the ordering
defect this program opened on.

**Generate `readme.txt` from the same source.** It is hand-written in every
project and is what WordPress.org's parser reads. Decision D4 keeps it
hand-written and checks it instead; a generated `readme.txt` would make the
parser's constraints the generator's problem in a way nothing here has measured.
