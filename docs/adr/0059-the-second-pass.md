# ADR 0059 — the second pass: what the research still owed

Status: accepted
Relates to: `sources/site/mu-plugins/harness-bridge.php`; `tests/test_site_bridge.py`; `sources/skills/wp-patterns/SKILL.md`; `sources/skills/wp-ability-development/SKILL.md`; `sources/skills/wp-abilities-verify/SKILL.md`; `sources/skills/wp-block-themes/SKILL.md`; `sources/skills/ai-block-integration/SKILL.md`; `docs/ai-blocks/05-optional-gates.md`; `docs/ai-blocks/07-design-slice.md`; ADR 0055, ADR 0056, ADR 0057, ADR 0058

## Context

The round was built from four research reports (three assistants plus an
architecture dossier). After ADRs 0053–0058 landed, a second pass went back
over the reports item by item and against the live upstream sources —
the WordPress/agent-skills inventory re-read on 2026-12-12 — to find what
the first pass dropped. Three things had.

Two reports asked for a **prose read**. The bridge served the outline
(`read-post-structure`) and the exact string (`read-post-raw`), and nothing
between them: no view for the question "what does this content actually
say" that does not cost the raw markup's tokens — delimiters, attribute
JSON, wrapper classes and all. An agent reasoning about a post was paying
for the bytes it did not need and then editing them anyway.

The security skill (ADR 0058) claimed **bounded writes** — "one object,
one write, one revision" — and the bridge bounded the object, the write
and the revision, but not the payload: a runaway agent could push
megabytes through one ability call. The research said it plainly
("taille maximale de markup"), and the skill's own sentence made the
honesty binding.

And the upstream skills the reports named were only **partly distilled**.
The three the fleet carries (`wp-abilities-api`, `wp-block-development`,
`wp-block-themes`, plus `gutenberg-content` from the community skill) were
fetched and provenance-recorded, but the live inventory carries more that
this fleet's mission uses: the ability-design skill, the adversarial
abilities-verify skill, and the patterns skill — patterns being the
fleet's most-written artifact and the subject of the three real invalid
blocks the validity gate found. The reports' theme.json category also
named topics no skill carried: block bindings, pattern overrides,
`templateLock`, `wp_enqueue_block_style()`.

## Decision

**The bridge gains its two missing halves; three upstream skills are
distilled; the theme skill gains the advanced topics; the page-list doc
gains the route matrix.**

### The bridge: `read-post-markdown`, and a payload bound

- **`harness/read-post-markdown`** — the block document as Markdown:
  delimiters, attribute JSON and wrapper classes stripped; headings as
  `#`, lists as `-`, links kept inline, quotes as `>`, images as alt-and-
  source; the source's content hash beside it. Authenticated `read`
  permission and not public — the body of a draft is content, and content
  answers to a reader with permission, the same line `read-post-raw`
  holds. The bridge now serves eight abilities.
- **A markup payload bound** — `HARNESS_BRIDGE_MAX_MARKUP`, one megabyte,
  checked before anything else happens to the payload, refused with
  `harness_bridge_markup_too_large` (HTTP 413) and nothing written. A
  bound on the size, not a rate: the replay check already stops duplicate
  writes, and a local bridge has no neighbours to starve. The security
  skill's "bounded writes" is now true of the file it describes.
- Documented, not changed: `get-environment`'s `__return_true` is the one
  deliberate literal-true gate (public environment facts on a local site
  — the shape the verify skill calls Shape E, held here as an exemption
  with a reason, not as a pattern).

### Three skills distilled, provenance recorded

- **`wp-patterns`** — the registration headers (Title/Slug/Categories, the
  namespaced slug, `Inserter: no` as intent), synced-vs-not as a
  registration fact, Query Loop instead of runtime PHP, `templateLock` and
  the pattern-is-copied-on-insert contract, the three gates plus the
  inserter check as the verification, and the failure-mode table whose
  first row is the inserter itself.
- **`wp-ability-development`** — the caller's task as the contract, small
  strict inputs (`additionalProperties: false`), nested objects for
  related fields, one predictable success shape, annotations as claims
  about execution, permissions re-checked on the execution path. The
  design half the bridge's existence makes current.
- **`wp-abilities-verify`** — the adversarial annotation check
  (`readonly` that writes is a FAIL, never a warning), static versus
  runtime mode, the permission shapes, the schema lints, the report with
  evidence. The skill the bridge's own tests already embody, generalized.

Not distilled, and why: `wp-interactivity-api` (the fleet's zero-JS
default; the skill is minted when a theme takes a real interactivity
decision, not before), `wp-playground`/`blueprint`/`wp-env` (DDEV is the
reference environment — the storefront routes need the store's data),
`wordpress-router`/`wp-project-triage` (the harness is the fleet's
router), `wp-performance` (the perf command and its reports carry it),
and the remaining plugin-oriented skills (outside the theme-harness
mission). The skill count moves twenty-two → twenty-five.

### The theme skill and the docs

- `wp-block-themes` gains the section the reports' theme.json category
  asked for: block bindings (registered sources, `metadata.bindings`),
  pattern overrides (`metadata.name` + `core/pattern-overrides`),
  `templateLock` as a per-composition decision, and
  `wp_enqueue_block_style()` with its `ver` as the zero-JS theme's CSS
  honesty.
- `ai-block-integration` names the markdown view in the bridge's read
  path, with the rule: read this before the raw string; touch the raw
  string only to write.
- `07-design-slice.md` carries the route matrix a block theme owes
  (content routes plus storefront: single-product, archive-product,
  product-search-results, cart, checkout, order-confirmation) and the
  sentence that settles Playground-vs-DDEV: a pair against the real
  environment answers the client's question; a pair against a synthetic
  one answers a question nobody asked.
- `05-optional-gates.md` gains the Core Web Vitals budgets (LCP ≤ 2.5 s,
  INP ≤ 200 ms, CLS ≤ 0.1) as specification with a trigger and a cost —
  the natural shape is a `--cwv` report on the captures the visual gate
  already takes.

### Considered and refused, with the reasoning on record

- **`base_revision_id` in the write payload** (two reports carried it):
  refused. The hash is the content identity; the revision is the undo and
  its id is returned by the write that needs undoing. The one scenario the
  extra anchor would catch — a restore landing on byte-identical content
  between read and write — is a write that is safe by definition.
- **Rate limiting on the abilities**: refused for this bridge. It has one
  reader (the owner's authenticated session) on a local site; the replay
  check is the duplicate-write story, and the size bound is the runaway
  story. A bridge that ever faces concurrent writers grows a real
  concurrency mechanism, not a counter.
- **The AI client (`wp_ai_client_prompt()`)**: not adopted — the harness
  runs agents that bring their own models; a server-side LLM call chain
  would be a dependency and a key store with no consumer.

## Proof

- The bridge's eleven structural tests pass, and the live proof on the
  site the harness owns (WordPress 7.2) runs eleven checks green: the
  seven original abilities, then the markdown view (a heading renders
  `###`, a list `-`, a link `[label](url)`, a quote `>`, the hash beside
  them), then the bound (a >1 MB payload refused as
  `harness_bridge_markup_too_large`, the content untouched).
- The three distillates carry the upstream URL, license and sha256 of the
  files fetched 2026-12-12, the same provenance discipline as the four
  before them.
- The MANIFEST counts twenty-five skills; the full suite is green after
  the sync to every project and the site.
