# ADR 0050 — peashup-v2 is the stage-5 adoption, developed in the peashup.com checkout

Status: accepted
Relates to: DESIGN.md sections 0, 10; `rollout.toml`; ADR 0002, ADR 0035, ADR 0039, ADR 0040

## Context

ADR 0039 retired the theme pilot's repositories and left one sentence in
`rollout.toml`: "The next adoption after validation-block is the real theme the
scaffold exists to write." That real theme is now being built: **peashup-v2**,
the block-theme rebuild of the live `peashup-theme` (a GeneratePress child)
of peashup.com. The phase-1 deliverable is a scaffolded, gate-green theme that
coexists with `peashup-theme` in `wp-content/themes/` and is **not activated**
— the migration runbook in the theme's own `docs/peashup-v2/` decides when.

Two placement facts shape the decision:

- The generator is answerable for the copy under its own site root
  (`~/_DDEV/_harness/wp-content/themes/peashup-v2`), which is where
  `harness scaffold` writes (ADR 0040) and where a bare `sync` keeps it
  adopted.
- The theme must be verifiable against the site it will serve, peashup.com
  (DDEV project `peashup-com`): the round-trip gate (ADR 0047) resolves the
  WordPress it runs against by walking up from the project directory to the
  nearest `.ddev/config.yaml`, so a checkout living under
  `~/_DDEV/peashup.com/wp-content/themes/peashup-v2` runs `bin/harness
  roundtrip` on peashup.com's own WordPress 7.1.5 — the site whose content the
  migration checklist preserves.

## Decision

**`peashup-v2` joins `rollout.toml` as stage 5 (`current = 5`), and
`[checkouts]` names its development checkout as
`~/_DDEV/peashup.com/wp-content/themes/peashup-v2` (ADR 0035).**

- The scaffold is written once into the harness site root by
  `harness scaffold peashup-v2 --preset peashup`; the owner `git init`s and
  commits there, then the repository is cloned into
  `~/_DDEV/peashup.com/wp-content/themes/peashup-v2`. Adding a new, inactive
  theme directory there is additive: `peashup-theme` stays the active theme,
  no site content or live file is touched, and WordPress merely lists the new
  theme as inactive until the migration runbook activates it deliberately.
- Named runs (`sync --project peashup-v2`, and any gate run from the
  checkout) use the peashup.com copy per ADR 0035; the site-root copy stays
  the generator-answerable one a bare `sync` maintains, exactly like the
  plugin checkouts.
- Stage 5 joins only after stage 4 is green, which it is (ADR 0040's proof
  runs); the stage table in DESIGN.md section 10 gains the row in the same
  commit as this ADR (ADR 0015).

## Consequences

- `rollout.toml` gains `5 = ["peashup-v2"]` and the `[checkouts]` entry;
  `current` becomes 5, so a bare `sync` adopts the site-root copy like any
  managed project and `tests/test_fleet_state.py` holds it to the gates.
- The theme's phase-1 documents live in the theme repository itself under
  `docs/peashup-v2/`, so the implementation agent reads them from the project
  it works in — nothing lives only in a chat session.
- Nothing in `~/_DDEV/peashup.com` outside the new
  `wp-content/themes/peashup-v2/` directory is written by this phase.

## Rejected alternatives

**Develop only in the harness site root.** The round-trip gate and the DDEV
backend would then answer for harness.ddev.site, not for the site whose
content (Polylang pages, Search & Filter query 1, the christmas20 flow) the
migration must preserve — the gate would prove nothing about the real target.

**Scaffold directly into peashup.com.** `harness scaffold` writes only into
its own site root (ADR 0040); a scaffold that could write into an arbitrary
site would lose the refusal that makes it safe (existing directory, managed
slug, escaping path). Cloning the committed repository into the target site
keeps the one-shot guarantee and the VCS trail.

**Activating peashup-v2 on peashup.com during phase 1.** Out of scope and
unauthorized: phase 1 is discovery, architecture and a green scaffold. The
switch is a checkbox in `docs/peashup-v2/migration-checklist.md` with its
own verification commands.

## Proof

- `python3 -m unittest discover -s tests -t .` green with the new stage and
  checkout entry (the registry validates the declared checkout on named
  runs).
- `./bin/harness scaffold peashup-v2 --preset peashup` writes the tree;
  `git init` + first commit; clone into
  `~/_DDEV/peashup.com/wp-content/themes/peashup-v2` succeeds and
  `./bin/harness sync --project peashup-v2` adopts the checkout.
- `bin/harness doctor` in the checkout reports the `peashup-com` DDEV
  backend; `bin/harness roundtrip` there runs against WordPress 7.1.5 and
  reports zero drift over the scaffolded markup.
- Recorded in the theme's `docs/peashup-v2/README.md`.
