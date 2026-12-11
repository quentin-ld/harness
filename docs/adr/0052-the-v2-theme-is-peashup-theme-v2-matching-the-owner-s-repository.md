# ADR 0052 — the v2 theme is `peashup-theme-v2`, matching the owner's repository

Status: accepted
Supersedes: the slug and paths named in ADR 0050
Relates to: DESIGN.md section 10; `rollout.toml`; ADR 0035, ADR 0050

## Context

ADR 0050 scaffolded the theme under the slug `peashup-v2`. The owner has since
created the repository that will carry it:
**`https://github.com/quentin-ld/peashup-theme-v2.git`** — the theme's
folder, slug, text domain and function prefix should follow the repository
name, so that a clone of the repository lands as a theme WordPress (and Theme
Check) reads without a mismatch between directory slug and text domain.

## Decision

**The theme is renamed `peashup-v2` → `peashup-theme-v2` everywhere: the two
on-disk directories, the `rollout.toml` stage-5 slug and `[checkouts]` path,
the DESIGN.md section 10 row, and every rendered occurrence inside the project
(text domain, function prefix `peashup_theme_v2_`, package/composer names, the
`Theme URI` header).**

- `~/_DDEV/_harness/wp-content/themes/peashup-theme-v2` — the
  generator-answerable copy, `origin` =
  `https://github.com/quentin-ld/peashup-theme-v2.git`.
- `~/_DDEV/peashup.com/wp-content/themes/peashup-theme-v2` — the development
  checkout (ADR 0035 `[checkouts]`), same `origin`. The clone relationship
  between the two local copies is kept via fetch/reset until the first push;
  after that both track the GitHub repository.
- **No push is made by this ADR**: wiring the remote is not publishing. The
  first push happens when the owner says so.
- The rename is a content edit on top of the scaffold, so the scaffold ledger
  (`.harness/scaffold.json`) now records those files as hand-edited — which is
  what they are; a later `scaffold --regen` leaves them alone, exactly the
  licence the ledger grants (ADR 0040).
- The phase-1 commits are rewritten locally (never pushed) so their author is
  the owner's identity, `Quentin Le Duff <quentin@holdmywp.com>`.

## Consequences

- `rollout.toml` and DESIGN.md section 10 name `peashup-theme-v2`; the registry
  discovers the renamed directory and the fleet gates hold it as before.
- `wp theme list` on peashup.com shows `peashup-theme-v2` (inactive) beside
  `peashup-theme` (active) — still additive, still not activated.
- The phase-1 documents live under `docs/peashup-theme-v2/` in the theme, so
  the whole tree carries the slug.

## Rejected alternatives

**Keep the directory `peashup-v2` and only rename the GitHub repo.** The repo
name is the owner's choice and the public name of the project; the theme slug
should match it, not the other way round.

**Re-scaffold from scratch under the new slug.** Byte-identical output except
the slug, but it would discard the phase-1 commit history for a rename the
ledger already models as a hand edit. Renaming in place is the honest record.

## Proof

- `python3 -m unittest discover -s tests -t .` green with the renamed stage-5
  slug (fleet-state, doc-claim and no-generator-leak tests included).
- `git -C wp-content/themes/peashup-theme-v2 remote get-url origin` prints
  the GitHub URL in both local copies; `git fetch origin` succeeds (read-only).
- `ddev exec wp theme list` on peashup.com shows `peashup-theme-v2` inactive,
  `peashup-theme` active.
- Gates re-run in the renamed checkout: `lint`, `lint:css`, `markup`,
  `build`, `roundtrip` (0 drift), `pot`, `contrast`, `readme check`,
  `graft check`, `verify`, `zip`, `themecheck` (soft) — all exit 0, recorded in
  the theme's `docs/peashup-v2/README.md`.
