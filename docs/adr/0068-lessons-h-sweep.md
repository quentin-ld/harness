# ADR 0068 — the lessons-learned H-sweep: two shipped, one superseded, two landed

Status: accepted
Relates to: `sources/common/runtime/bin__check-block-roundtrip.php` (H-4); `harness/scaffold.py` (H-5); `sources/common/runtime/bin__harness` (`cmd_themecheck` H-1, `cmd_doctor` H-3, both shipped in `9d6edaf`/ADR 0053); `sources/common/runtime/bin__visual-check.mjs` (H-2's coverage); `docs/peashup-theme-v2/lessons-learned.md` §5; the 2026-12-12 grilling record (Q7, T-6)

## Context

Lessons-learned §5 left five proposals (H-1..H-5), and the grilling
settled "all five" for the reinforcement round. Two of them had already
shipped in between, one was superseded by a command the lessons could
not see yet, and two landed here. This ADR records the sweep so the
next reader knows which decision each item ended in — the grilling
record's plan table points here.

## The sweep

- **H-1 — themecheck cleans up the plugin it installs: shipped** in
  `9d6edaf` (ADR 0053): `_harness_themecheck_cleanup` deactivates and
  deletes only the plugin the gate itself installed, and a site that
  came with Theme Check keeps it. D6's lesson is closed.
- **H-2 — the `shot` command: superseded by `visual`** (ADR 0062's
  command): per-template headless screenshots on the DDEV site, the two
  viewports (1440x900, 390x844) the pattern sheet's visual boxes ask
  for, baselines under `.cache/visual/`. A separate `shot` command
  would be a second tool answering the one question `visual` answers;
  building it is the rejected alternative.
- **H-3 — doctor reports WP-CLI capability flags: shipped** in
  `9d6edaf` (ADR 0053): the `site capabilities` step reports
  `wp post block` present or absent ("wp eval-file is the transport"),
  the Abilities API, the MCP adapter, the registered block types. The
  D-series trial-and-error is closed.
- **H-4 — the round-trip fails on a silent subject-count drop: landed
  here.** The gate now keeps its last subject count in
  `.cache/roundtrip-subject-count` (gitignored, per machine), prints
  the trend (`subject count 33 -> 31 (DROPPED)`), and exits 1 when the
  count drops — the count that is gone cannot be re-derived from the
  files that are left, so the only honest witness is the previous run.
  A fresh checkout starts silent; deleting the cache file accepts a
  deliberate drop, and the failure message says so.
- **H-5 — the scaffold pre-registers the button base: landed here.**
  `theme.json` gains `styles.blocks["core/button"]` built from the
  tokens' own inverted pair (the theme's text color as the button's
  ground, its ground as the button's text) plus the smallest declared
  font size — nothing invented, everything referenced. Gap B1 (a
  scaffolded theme with a design system and no button base, found only
  when a styled button rendered unstyled) is closed for every theme
  born after this. The variations half of the proposal was already
  true: `styles/<slug>.json` renders from the tokens' variations.

## Consequences

- The round-trip's coverage is now monotone per machine: growth prints,
  shrinkage fails, and the accept path is written in the failure
  itself.
- A scaffolded theme ships with a legible default button the first day;
  the pattern-sheet ladder's "native blocks" rung can be chosen for a
  button without first patching theme.json.
- The two shipped items and the superseded one are now decisions with a
  place to be read, not folklore in a lessons file.

## Rejected alternatives

A `shot` command beside `visual` (duplicate surface, same two
viewports); storing the round-trip subject count in the repository
(a per-machine fact is not a project fact, and a fresh checkout would
fail its first run against a count it never saw); a fixed padding for
the button base (inventing a value the tokens do not declare).
