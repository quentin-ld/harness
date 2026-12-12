# Grilling record — GeneratePress AI audit and harness reinforcement, 2026-12-12

Round record of the owner interview that followed the GeneratePress AI source
audit (plugin deposited at `peashup.com/wp-content/plugins/generatepress-ai`,
v1.0.0, 63,902 lines, read in full part by part with the live probe below).
Chat answers are the source; this file is where a later reader finds them.
Subject: how GP AI works exactly, how the harness's mockup-to-theme
methodology compares, and what the harness adopts.

## The probe (live, 2026-12-12, peashup-com DDEV)

Plugin activated and licensed (owner's GeneratePress One key, given in chat),
then driven read-only through the WordPress Abilities API via `wp eval-file`
(WP-CLI 2.12 has no `wp ability`, the bridge's own transport):

- 120 abilities registered site-wide, **68 from GeneratePress AI**
  (63 authoring + 5 support; the source's own claim, verified live).
- `get-capabilities` answers a **compact section index** (28 sections with
  summaries and byte sizes) — token discipline: request only the sections
  needed, `sections:["all"]` for the whole contract.
- `validate-blueprint` **refuses unknown keys with the exact path and the
  accepted list per node** — the probe's `text` key was refused
  (`Accepted there: block, id, children, styles, …, content …`); with
  `content` it returned `valid: true` plus the **normalized** tree
  (alias `heading` → `generateblocks/text` + `variation: heading` +
  `attributes.tagName: h2`).
- `compile-blueprint` returned markup no model wrote: GB block comments,
  server-generated `uniqueId`s, the styles object compiled to per-instance
  CSS (`css` attribute + `gb-text-<id>` class) — `serialize_block()` output.
- `render-content` rendered the blueprint **in memory** (keys: source, html,
  text, lengths, truncated, warnings, stats) — nothing saved.
- Live sections worth stealing: `recipes` (queryLoop, mediaBackdrop,
  classicNavigation, accordion, tabs, carousel), `context_graph`
  (providers/consumers, incl. `postId`, `generateblocks/query*`,
  `loopItem`), `ai_statuses` (5 definitions), `safe_allowlists`,
  `styles` (syntax-only property policy, nesting depth 1, at-rule presets).

State left behind: plugin **active and licensed** on peashup-com DDEV;
probe file deleted; no content written. Revert with
`ddev wp plugin deactivate generatepress-ai`.

## Q1 · Posture towards GeneratePress AI

**Question.** Steal the mechanisms only, steal + probe live, or adopt it for
the v1 site?

**Answer.** "Récupérer et sonder en live, ce n'est pas du vol, j'ai une
license" — owner holds a GeneratePress One license and provided the key.

**Settled.** Both: an analysis document in `docs/ai-blocks/` (same shape as
`01-ai-engine-analysis.md`: file:line evidence, license note, patterns to
adopt, GPL2+ port-patterns-write-our-own-code policy) AND live probing on
the peashup DDEV site, which this file records above. GP AI stays out of the
v2 pipeline itself: it builds only with GenerateBlocks, and the FULL NATIVE
lock (open-decisions #1) excludes it from the theme's build path.

## Q2 · Sync / semi-sync / non-sync arbitration

**Question.** Which canonical table governs composition syncing?

**Answer.** The 4-term table, as recommended.

**Settled.** (1) **file + `core/pattern` reference** — live reference, code
edited, nothing editable in the editor; (2) **file + overrides
(`core/pattern-overrides`, the default)** — same base, named fields
overridable per instance; (3) **`wp_block` synced** — reserved for
compositions the client must edit without a deploy; (4) **copy into
post_content** — one-off editorial. Header/footer stay locked template
parts, never `wp_block`. Codified constraint: a component inside a query
loop cannot be a `core/pattern` reference (the `product-rail.php` lesson —
context is not passed through). Fix `block-strategy.md` §3's "All synced"
misnomer (a theme pattern referenced by `core/pattern` is not a WP synced
pattern).

## Q3 · Back-office parity

**Question.** What level of editor parity does the methodology demand?

**Answer.** Checklist + spec'd gate, as recommended.

**Settled.** A mandatory parity checklist in the skills (local fonts loaded
in the editor iframe, theme.json styles visible, pattern-override fields
editable, no recovery notice, `contentOnly` = editing convenience only),
plus a written e2e gate specification (open the editor, assert no recovery
notice) in `docs/ai-blocks/05-optional-gates.md` under the ADR 0049
discipline — wired nowhere until the budget is an owner's decision.

## Q4 · CSS layers

**Question.** Confirm the 6-layer scale as the canonical "where does what
live"?

**Answer.** Confirmed, as recommended.

**Settled.** (1) theme.json presets + `styles.elements/blocks`; (2)
`settings.custom` tokens (radii, shadows, gutters) — no raw values anywhere
else; (3) per-block stylesheet `wp_enqueue_block_style(path)`,
`:root :where`; (4) `styles/*.json` variations; (5) posable utility classes,
≥2 reuses or no other way; (6) `global.css` residue + template-scoped
collection CSS. Plus a generator-side REPORT_CHECKS counting per-class usage
across templates/parts/patterns (single-use classes reported).

## Q5 · Atomic pipeline and mockup entry contract

**Question.** Adopt the canonical order, slice as mandatory step 1, and which
entry contract?

**Answer.** Order + slice step 1, as recommended.

**Settled.** Canonical order: tokens → primitives (theme.json + per-block
sheets) → components (patterns + variations) → sections (slice rows) →
pages (templates/parts) → content → visual/perf gates. `bin/harness slice`
is step 1, with `rung` and `sync` columns **pre-filled** (the agent fills
the plan only). Entry contract: self-contained mockup folder (HTML +
DESIGN.md), the current open-design export shape; the slice handles any
self-contained HTML.

## Q6 · Spec-first

**Question.** How far to steal the blueprint compiler?

**Answer.** Plan-validated only, as recommended.

**Settled.** No compiler. A `slice check` REPORT_CHECKS confronts the plan
column with the installed blocks catalog (`.cache/blocks-catalog.json`):
named blocks exist, key attributes are in supports, composition legality
checked against a native context graph (providers/consumers from the
catalog) — before any markup is written.

## Q7 · H-1..H-5 (lessons-learned §5 proposals)

**Question.** Which launch in the reinforcement round?

**Answer.** "Choisi les meilleures solutions je te suis" — delegated to the
recommendation: **all five**.

**Settled.** H-1 (themecheck cleans up the plugin it installs), H-2
(`shot` command), H-3 (doctor reports WP-CLI capability flags), H-4
(roundtrip fails on a silent subject-count drop), H-5 (scaffold pre-registers
`core/button` base styles + variations). Each lands with its ADR + DESIGN.md
in the same commit per ADR 0015, tests before sources.

## Second pass — 2026-12-12, different method, new findings

Method: bottom-up enumeration of the 68 live abilities and the 28 contract
sections (not thematic), a mirror sweep driven by the runtime's own
`bin/harness help` instead of the documentation, and an independent
adversarial child agent over the same artifacts. Its six evidence-checked
findings, plus what the runtime-first sweep found:

- **ADR 0062 landed after this record was written** (commit `fd9b609`):
  pattern-by-pattern integration (`pattern new/check/gate` + control sheets
  in `docs/patterns/`, wired into `verify`), the CSS arbitration table
  (`css decide` prints, `css audit` enforces with exit 1, `verify` runs it),
  and the gutters report (`layout [--live]`). The plan below is recalibrated
  against it: the CSS-arbitration task narrows to class-reuse counting
  (`bin__css-audit.php` checks where a rule lives, not whether a class
  earned its place by ≥2 uses), the parity task narrows to an e2e spec on
  the existing infrastructure (`e2e` command, Playwright, dedicated
  `harness-e2e` admin), and the slice task gains the pattern sheets.
- **The tool surface is environment-adaptive**: the live site registers 6
  overlay abilities absent from the static list and omits 10 conditional
  ones (Template Engine, GP page layout, Editor Access profile) —
  discovery answers what is registered, not what exists.
- **Draft-first was never asked** (a round-1 omission): GP AI creates new
  content as drafts and a human publishes; `harness/commit-write` writes
  live content with a revision. Open decision below.
- Child's items, adopted as tasks: **executable-construct blocklist** in the
  markup scan (GP AI `class-pattern-library.php` FORBIDDEN_ELEMENTS +
  FORBIDDEN_ATTRIBUTE_CONSTRUCTS on entity/percent-decoded markup, SVG
  script-capable elements, SVG byte/element bounds — the harness scan knows
  PHP execution in a delimiter but no browser-executable construct);
  **mockup font ingestion** (the scaffold raises on any family it does not
  ship — the pipeline has no step that brings a mockup family in as local
  woff2 + licence); **greenfield navigation** (no stage creates
  `wp_navigation`; the header part ships a self-closed `wp:navigation`
  with no ref, no fallback, no inline links).
- Child's items, notes only: **site identity last mile** (title, tagline,
  logo, site icon, front page, permalinks — a greenfield delivery checklist
  line), **mockup forms** (no form substrate rung in the slice ladder), and
  **published structural budgets** (GP AI's contract publishes max blocks,
  depth and leaf declarations before the agent writes; `pattern check`
  sheets are the natural home for the same).

## Q8..Q10 — open decisions from the second pass

**Q8 · Draft-first.** Does `harness/commit-write` (and any future
content-creation ability) create new posts as drafts pending human
publication, as GP AI does, or keep writing live with a revision?

**Q9 · Greenfield navigation.** Hardcoded `wp:navigation-link` inside the
header part (theme-owned, editable later), or a `wp_navigation` fixture at
the content stage?

**Q10 · Mockup forms.** Which form substrate does the methodology name when a
mockup carries a form (styled container pattern + forms plugin — peashup
runs Contact Form 7)?

Answers pending; the recalibrated plan (T-11..T-13 added, T-3/T-4 narrowed,
T-1 folded into ADR 0062's sheets) follows them.

## Q8..Q10 — answered, 2026-12-12

**Q8 · Draft-first — settled: draft by default.** `harness/commit-write` (and
any future content-creation ability) creates new posts as drafts pending
human publication, with an explicit opt-out for the replayable, journaled
migrations (the run log remains the proof; revisions remain the undo).

**Q9 · Greenfield navigation — settled: hardcoded links.** When a mockup
defines a nav and no legacy site exists, the header part ships
`wp:navigation-link` blocks written from the mockup — theme chrome, visible
to the file gates (markup/roundtrip/validate), editable and detachable in
the editor afterwards.

**Q10 · Mockup forms — settled: named plugin + styled pattern.** The
methodology names the project's forms plugin (peashup: Contact Form 7) and
a styled container pattern (per-block sheet for the plugin's classes); the
slice's plan ladder gains a "plugin block/form" rung between patterns and
custom blocks, decided per project.

The frontier is empty: every branch of the interview is settled, and the
recalibrated plan (T-0..T-13 + three notes) in the 2026-12-12 record is the
complete proposal awaiting the owner's go for implementation.

## The recalibrated plan — T-0..T-14, delivery state after the go round

The tasks this record's decisions shaped, with what the 2026-12-12 go
round delivered (generator commits on `main`; theme commits on
`peashup-theme-v2` `master`; nothing pushed).

| task | what | state |
|---|---|---|
| T-0 | GP AI source analysis (`docs/ai-blocks/10-gp-ai-analysis.md`), both passes folded in | delivered (`db63766`) |
| T-1 | run `slice` on the peashup mockup + one pattern sheet per unit (`docs/patterns/`, ADR 0062) | delivered (the real export sliced: 6 pages, 79 sections; 29 sheets, every unit's gates green) |
| T-2 | sync arbitration as 4 terms + vocabulary everywhere (`block-strategy`, `DS_PLAN_VOCABULARY`, skill) | delivered (ADR 0063, `0ea81b8`) |
| T-3 | class-reuse counting in css-audit (placement arbitration already exists) | delivered (ADR 0066: single-unit tenants of global.css, render-time, carried-by-nothing; peashup measured 111 classes / 13 sheets / 42 referenced) |
| T-4 | editor-parity e2e spec on the existing Playwright/harness-e2e infra (ADR 0049 optional gate); the sheets' parity checkbox exists | delivered (project-owned suite, 4/4 green live, runbook + evidence line) |
| T-5 | `slice` check: plan ↔ block catalogue + compact catalogue index mode | delivered (ADR 0067: blocks --index, slice --check; live 357 types / 9 sections) |
| T-6 | H-1..H-5 (H-2 to verify against the sheets' visual cases, ADR 0062) | delivered (ADR 0068: H-1/H-3 shipped in 9d6edaf, H-2 superseded by visual, H-4/H-5 landed) |
| T-7 | in-memory render | delivered (ADR 0069: bin/harness render, live on the real hero) |
| T-8 | `wp_block` usage rule (reserved for client-without-deploy, Q2) | delivered (ADR 0069: synced-block-reference, reported with its ref) |
| T-9 | cart fixture | delivered (ADR 0071: `bin/harness cart-seed` — project-owned fixture, seeded persistent cart in the shape WooCommerce writes, stored session cleared, minted capture session; visual/perf seed first and carry it; guest /commander/ was a 302, the fixture session delivers the document, pairs pixel-identical) |
| T-10 | hero media by override — rule: no hardcoded media ids | delivered (ADR 0069: hardcoded-attachment-id in patterns/; found the hero's cover id 8243 on its first live run) |
| T-11 | executable-construct rule in the markup scan | delivered (ADR 0064, `b0c97c5` + repasse hardening: tab/slash/C0 bypasses, fixtures f14–f16) |
| T-12 | mockup font ingestion (woff2 local + license control) | delivered (ADR 0072: `bin/harness font-ingest` — woff2 magic, mandatory licence, provenance rows in FONTS.md, scaffold refuses a stock with no licence text; proven live on the export's concert-one.woff2) |
| T-13 | greenfield nav (Q9: hardcoded `wp:navigation-link` in the header part) | delivered (doc 07 + the wp-patterns skill carry the rule; ADR 0070 commit) |
| T-14 | draft-first in the commit-write bridge (Q8: draft by default, migrations opt out) | delivered (ADR 0070: harness/create-draft, ledger replay, skill rule) |

The three notes stay attached to their tasks: site-identity checklist on
the delivery list (T-1's sheet gate), forms decision (Q10: named plugin +
styled container pattern, the ladder's plugin-block rung exists) on T-1's
plan vocabulary, structural budgets on the pattern sheet (T-6).

## Repasse (third pass), 2026-12-12 — hostile review of the go round

Findings by the independent auditor, with the fixes this record carries:

- **C-1 staged-not-committed** — fixed: the staged copy was committed
  (`2fb8178`), and a generator-leak in one rendered file (`ADR 0063`
  string in a template output) was caught by `test_no_generator_leak`
  and removed at the source.
- **H-4 three false negatives in executable-construct** — fixed: the
  intra-URL tab (`jav&#x09;avascript:`), the slash separator
  (`<svg/onload=`) and the leading C0 (`&#1;javascript:`) are findings
  now (fixtures f14–f16, three tests).
- **M-2 false percent claim** — fixed: the docs justified the percent
  decode with browser behaviour that does not exist (no parser
  percent-decodes attribute values); kept as defense in depth, docs and
  ADR 0064 now say so.
- **M-3 line drift on `&#10;`/`%0A`** — fixed: the decoded-prefix line
  count is clamped to the file.
- **M-1 server-rendered markup escapes the scan** — documented: the
  boundary (files, not rendered output) is now stated in ADR 0064;
  server-side assembly stays under code review.
- **H-1 grilling note unindexed** — fixed: `docs/ai-blocks/README.md`
  indexes this record beside the analysis.
- **H-2 the plan lived nowhere in the repo** — fixed: the table above.
- **H-3 runtime never committed in `validation-block`** — fixed: the
  repo caught up in one commit (`8b9c5b7`), and putting the runtime under
  the repo's own `lint:files` gate surfaced 44 WPCS errors the generator
  had shipped (unescaped report output, WP-global variable collisions,
  short ternaries, DOM API names) — fixed at the source in the same
  round (`1a58564`), the standard the other runtime scripts already
  carried. The peashup-theme-v2 site-root checkout carries the same
  regenerated runtime (`ec03433`).
- **M-4/L-1 pre-commit FLEET without `peashup-theme-v2`; diverged dev
  checkout** — reported to the owner; no unilateral change.
