# ADR 0034 — the README opening and the licence are gated too

Status: accepted
Relates to: DESIGN.md section 4; ADR 0015, ADR 0032, ADR 0033;
`docs/README-CONTRACT.md`

## Context

The README alignment program settled the block order and the generated `compat`
region. It left three things unenforced:

- `[ST1]` was `specified` because `peashup-theme`'s H1 was
  `# Theme Development Workflow` while the theme is named `Peashup`. That was an
  owner decision, not work.
- `[ST2]` was `specified` because the reduced tier allowed a text-only hero.
  That was an assumption about missing assets: every theme carries
  `screenshot.png`, and every plugin but one carries a WordPress.org banner.
- The licence, the badge row and the existence of `readme.txt` were not checked
  at all. `_readme_txt()` returned `[]` when the file was absent, so a project
  without one passed; `LICENSE` was never read; and the badge checks only
  compared values that were already present. The fleet gate reported zero
  findings while three projects had no `LICENSE`, two carried GPLv3 text beside
  GPL-2.0-or-later metadata, two had no `readme.txt`, and ten had no badge row.

The owner's decision for this round: every rollout project is GPL-2.0-or-later,
has `README.md` and `readme.txt`, and its README starts with the title, then a
banner, then a badge row. The minimum row is WordPress requires, PHP, version and
licence; a plugin public on WordPress.org adds tested and downloads.

## Decision

**The opening is enforced in both implementations.** `ST1` is the first
non-blank line; `ST2` is a banner image followed directly by the badge row;
`ST6` is the minimum badge set; `ST7` is the presence of `readme.txt`; `LIC1` is
GPLv2 in `LICENSE`, the header and the package metadata. The runtime check is the
one that gates a push (ADR 0033); the generator check is the fleet-wide view.

**`public` is declared, not inferred.** It lives in `.harness/public`, the same
way `.harness/shape` and `.harness/archive` carry facts only the project knows.
`updatronix` and `zenpress` declare it; `updatronix-pro` and
`peashup-ai-product-manager` do not. `.wordpress-org/` is not evidence: three
plugins carry that directory.

**Badges stay hand-written.** The licence badge needs the SPDX spelling while
the header uses WordPress's spelling (`GPL-2.0-or-later` vs `GPL v2 or later`),
and the downloads badge is a live value. The check reads the row back; it does
not generate it. The `ST6` check asserts presence and, for downloads, the
endpoint — never the number.

**The skeleton and seeds carry the same contract.** `README.skeleton.md` starts
with the H1, the banner and the row. `LICENSE.gpl2` and
`readme-txt.skeleton.txt` are seeded once, so a new project starts conformant.
A `seed` is not rewritten: the twelve existing projects were normalised in their
own commits.

## Consequences

- `readme check --gate` now fails on a missing `LICENSE`, a GPLv3 header, a
  missing badge, a missing banner or a missing `readme.txt`. The fleet is green
  only when all twelve are.
- The reduced tier no longer permits a text-only hero. The tier still drops the
  marketing blocks; it does not drop the banner or the badges.
- The downloads badge cannot be verified locally. The check asserts that the
  badge exists and points at `img.shields.io/wordpress/plugin/dt/<slug>`; the
  value is the network's.
- `readme.txt` is required for private themes too, by the owner's decision. That
  closes assumption A1 and finding F6 of the README program.

## Proof

```bash
cd harness
python3 -m unittest tests.test_readme tests.test_project
python3 -m unittest tests.test_runtime.ReadmeCheckTest
./bin/harness readme check --gate
```
