# 10 — GeneratePress AI: a guarded authoring contract, audited from source

Reference analysis for the harness's GP-AI round. Source read: the plugin
deposited by the owner at
`~/_DDEV/peashup.com/wp-content/plugins/generatepress-ai` (v1.0.0, 63,902
lines of PHP), plus the release post (2026-10-28), `learn.generatepress.com/ai/`
and the product page. The owner holds a GeneratePress One license and the
plugin was **probed live** on the peashup DDEV site (2026-12-12, licensed,
read-only abilities only, no writes); the probe's record is
`docs/AUDIT-GRILLING-2026-12-12.md`.

**License.** `generatepress-ai.php` header: `License: GPL2+`. The policy is
the same as `01-ai-engine-analysis.md`: **port patterns, write our own
code** — the license makes reading and porting lawful, and the harness's
own rule makes copying pointless: our substrate is native blocks, theirs is
GenerateBlocks.

## (a) The transport: WordPress Abilities, not a bespoke server

GP AI registers its tools on **the WordPress Abilities API**
(`wp_register_ability` + `wp_register_ability_category`,
`class-abilities.php` `register()`, guard at :53) — the same registry the
site bridge speaks (ADR 0055). The MCP layer is a **bridge, not a server**:
`class-mcp.php` registers a dedicated `generatepress-ai` server through the
MCP Adapter plugin from WordPress.org (≥ 0.6.1), and the docblock names the
design: "If the loaded adapter is missing or older than the supported floor,
the endpoint stays off, the dashboard names the cause" — the authenticated
Abilities REST surface works regardless. OAuth is public-client PKCE, one
durable token whose SHA-256 hash is stored, audience-bound to the exact MCP
route, honored **only** on that route, fail-closed without HTTPS except
local dev ("the rule WordPress itself uses for Application Passwords").

The registered set is **environment-adaptive**, measured live: the peashup
site registers 68 abilities — 63 authoring + 5 read-only support — while
the static source holds a wider union (10 conditional abilities for GP
Premium's Template Engine, GeneratePress page layouts and Editor Access
stay off; 6 GenerateBlocks Pro overlay abilities appear only with Pro
2.8's overlays). Discovery answers what is *registered*, not what exists.

## (b) The contract the client reads before it builds

`generatepress-ai/get-capabilities` (`class-capabilities.php`
`get_capabilities()`) returns the whole authoring surface as typed data:
per-block contracts with an **`ai_status`** — `buildable`,
`recipe_required`, `authoring_entity`, `requires_existing_entity`,
`internal` — plus `accepts_children`; generated attribute schemas; alias
**variations** (`heading` → `generateblocks/text` + `variation: heading`,
resolved server-side); **recipes** for context-heavy compositions
(queryLoop, mediaBackdrop, classicNavigation, accordion, tabs, carousel);
a **`context_graph`** (which blocks provide and consume
`postId`, `generateblocks/query*`, `loopItem`… — composition legality as
data, the exact fact the `core/pattern` query-loop lesson taught this
fleet); the styles object contract (any syntactically valid property,
camelCase→kebab, one level of `&` nesting, `@media/@supports/@container`
presets, a property-specific `url()` policy); bounded `safe_allowlists`
for tags, attributes and SVG; **published limits** (2000 blocks, depth 20,
2000 style declarations, 2 MB content, with counting semantics); and a
deterministic `contract_snapshot` hash — a changed hash means the contract
changed.

Token discipline worth stealing: the ability answers a **compact section
index first** (28 sections with one-line summaries and byte sizes,
measured live) and serves full sections only on request. The harness's
`bin/harness blocks` dumps the whole catalog with no index mode.

## (c) The blueprint: the model writes a spec, never markup

`get_blueprint_node_schema()` (`class-schemas.php`) is one authoring shape,
flat keys, no aliases — the docblock records that a second accepted shape
"doubled the schema the model reads on every call without adding
capability". A node is `{block, children, styles, globalClasses, tagName,
align, mediaId, htmlAttributes, content…}`; inline SVG is bounded and
sanitized against an explicit subset. The pipeline:

```
validate-blueprint  →  compile-blueprint  →  create-draft / place-content
        (no write)      serialize_block()        (draft, human publishes)
```

The validator refuses unknown keys **with the path and the accepted list
per node** — measured live: `text` refused, `content` accepted. The
compiler normalizes the tree and emits markup through **core's own
`serialize_block()`** (`class-blueprint-compiler.php`
`compile_blueprint_in_context()`) — the markup no model wrote, measured
live: GB block comments, server-generated `uniqueId`s, per-instance
compiled `css` attribute. `compile-blueprint` returns markup to the
client but **refuses unsynced-pattern copies in that path** (a synced
pattern node is a `{block:"pattern", id}` reference; an unsynced one
would copy saved content out). `render-content` renders a blueprint or a
saved post through the front-end block renderer **in memory** and returns
HTML plus readable text — the self-check before anything is saved.

## (d) Existing content: typed patches, hash, staged approval

`class-edit-workflow.php` `get_contract()` is the published flow:
`inspect-content` returns a summarized tree + a `sha256:` content hash
and **never raw `post_content`**; patches are typed operations
(`replace`, `insert_before/after`, `insert_root`, `remove`, `set_text`,
`set_attribute`, `duplicate`, `move`) addressed by `uniqueId` or numeric
path with a required `expected_content_hash`; preview compiles the
candidate and stores it behind an account-owned, single-use, 2-hour
token; `apply-staged-change` rechecks the hash and the target's exact
capability **immediately before writing**, transactionally, through
WordPress APIs. The approval is the client's attestation — the plugin
"cannot independently distinguish a person's click from a
client-submitted assertion", documented honestly. The safety table:
raw `post_content` in neither direction, compile-before-write,
stale-hash protection, one revision per save.

## (e) The design system: a bridge that does not own its persistence

Design Tokens (`class-design-tokens.php`, docblock: "Exposes the Pro 2.8
Design Tokens contract **without owning its persistence**"): typed
create/update batches staged through preview, applied through GB Pro's
canonical managed-root save with exact root-compiler parity and the
aggregate checksum; never rename, delete, selector-branch mutation or
raw CSS. Pro 2.8 patterns carry `designTokenNames`, and the build
**preflights a pattern's token and Global Style dependencies** — known
missing ones fail by default. Global Styles are drafts by default; a
complete new one may publish explicitly after complete-state
verification; edits carry a human-readable diff, full-state stale check,
backup and rollback; usage counts include uses **inside synced patterns
and templates**, so "the pages a synced-pattern edit will change" is a
query, not a guess.

## (f) Guardrails, honestly documented

New pages, posts, forms, overlays, headers, footers and templates are
**drafts only**; the narrow publication exceptions (new Global Styles,
local patterns, display conditions — inert until referenced; Editor
Access profiles) are named in the readme with their reason. The activity
log is a capped best-effort option with a `generatepress_ai_wrote` action
for durable external logging — the readme says plainly it is "not a
durable audit system". The support abilities read a central D1 corpus of
exact official snapshots at the installed versions — license key plus
site URL exchanged for a pseudonymous session, no customer files.

The pattern library carries the round's security lesson for us:
`FORBIDDEN_ELEMENTS` (`class-pattern-library.php:28-37`) — script, iframe,
object, embed, applet, base, link, meta, style, plus SVG script-capable
elements (`foreignObject|animate|set`) — and
`FORBIDDEN_ATTRIBUTE_CONSTRUCTS` (`:62`) — `on*=`, `style=`, `srcdoc`,
`javascript:`, `vbscript:`, `data:text/html` — matched against markup
**already decoded for entities and percent escapes**, with the docblock's
reason: "an HTML parser decodes attribute values before acting on them:
`href="&#106;avascript:…"` runs". SVG is bounded (64 KB, 512 elements,
`class-svg-sanitizer.php`).

## Patterns to adopt, mapped to tasks

| pattern (from here) | adopted as | task |
|---|---|---|
| executable-construct blocklist, decoded before matching (`class-pattern-library.php:28-62`) | a markup-scan rule: forbidden elements, handler and URL constructs on decoded text, SVG bounds | T-11 (ADR 0064) |
| compact section index before the full contract | `bin/harness blocks --index`: names, one-line summaries, sizes; full catalog on demand | T-5 |
| per-block buildability status + composition recipes + context graph | the slice check's facts: named block exists, attributes in supports, context legality against a native context graph | T-5 |
| the 4-term sync vocabulary with explicit semantics (`sync: 'synced'` = reference, `'unsynced'` = copy) | the composition arbitration table, in WP-native terms (file+reference / file+overrides / wp_block / copy) | T-2 (ADR 0063) |
| drafts by default, human publishes | `harness/commit-write` creates drafts, opt-out for journaled migrations | Q8, settled 2026-12-12 |
| render in memory before saving | `bin/harness render`: `do_blocks()` on a template/pattern, semantic report, nothing saved | T-7 |
| pattern dependency preflight (tokens, classes) + usage that counts pattern-internal uses | `bin/harness pattern check` extension + `wp_block` usage report | T-8; budgets note |
| published structural limits with counting semantics | per-pattern budgets in the sheets (blocks, depth, leaf declarations) | note, T-6 adjacency |
| refusal with the path and the accepted list (measured live) | the shape every harness gate already speaks; keep it | nothing to build |
| environment-adaptive registration, discovery answers the registered set | `doctor` already reports facts; the analysis doc records the principle | none |

## What not to port

The MCP transport, OAuth, the updater, the license service, the D1 support
corpus (a hosted product, not a pattern); the blueprint compiler itself —
rejected on cost/benefit (Q6, settled 2026-12-12: plan-validated, no
compiler) — while keeping its discipline: the model's plan is checked
against the installed registry before any markup exists; the
GenerateBlocks-specific surfaces (forms, overlays, Editor Access,
conditions, dynamic tags); the pattern cloud; Google Fonts installation
(the harness's zero-remote rule stands — T-12 brings a mockup family in
as a **local** woff2 + licence instead).
