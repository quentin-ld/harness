# 01 — AI Engine: how established block tooling is built

Reference analysis for the harness's AI-block round. Source read: a shallow
clone of `https://github.com/jordymeow/ai-engine` (free version **4.0.0**) in
`~/_DDEV/_scratch/ai-engine` — scratch, outside every managed repository, never
committed. Two comparison clones: `GravityKit/block-mcp` and
`spokospace/wordpress-content-mcp`.

Every claim below carries a `file:line` from that clone. Line numbers move with
upstream revisions; the file names and the shapes are the durable part.

**License.** `ai-engine.php` header: `License: GPLv2 or later`, `License URI:
https://www.gnu.org/licenses/gpl-2.0.html`, author Jordy Meow. The repository
ships no root `LICENSE` file; the bundled `vendor/` libraries carry their own
(symfony, psr, yethee/tiktoken — MIT). GPLv2-or-later is compatible with this
harness's GPL-2.0-or-later output, so **the policy is "port patterns, write our
own code"** — nothing below is copied verbatim, and no file from the clone enters
`sources/`. The comparison repositories are MIT
(`block-mcp/LICENSE`, `wordpress-content-mcp/LICENSE`) and are cited the same
way, for shape rather than for code.

## (a) MCP server and tool registration

One Streamable-HTTP endpoint, `mcp/v1` (`labs/mcp.php:35`, `:38`), with OAuth
(`labs/mcp-oauth.php`) or a static bearer token (`labs/mcp.php:142`,
`add_filter( 'mwai_allow_mcp', 'auth_via_bearer_token' )`).

Two filters are the extension surface the public docs advertise:

| filter | purpose | where |
|---|---|---|
| `mwai_mcp_tools` | every module appends its tool declarations to one array; applied once before the server lists its tools | declarations `labs/mcp-core.php:12`, `labs/mcp-site.php:19`, `labs/mcp-seo.php:21`, `labs/mcp-ops.php:14`, `labs/mcp-extras.php:20`, `labs/mcp-acf.php:18`, `labs/mcp-abilities.php:43`, `labs/mcp-rest.php:13`, `labs/mcp-shortcodes.php:15`, `labs/mcp-updates.php:13`, `labs/mcp-guides.php:21`; applied `labs/mcp.php:1264` |
| `mwai_allow_mcp` | authorization: whether this request may run MCP at all | `labs/mcp.php:142` |

A third one guards the risky half: `mwai_mcp_needs_approval` (see (d)).

The tools are declared as a plain array of JSON-schema declarations
(`labs/mcp-core.php:943` onward) and executed by one `switch` on the tool name
(`labs/mcp-core.php:2123` onward). The declarations are the contract an agent
reads; the switch is the implementation. There is no per-tool class and no
registry object — the array and the switch are kept in step by hand, and the
shared helpers (`add_result_text`, `keep_draft_date`, `bust_post_cache`) are
where the invariants live.

Note the **`mwai_mcp_tools` filter is applied with an empty base** by feature
modules that only need the *names* of other tools (`labs/mcp-builders.php:129`,
`labs/mcp-guides.php:111`): the tool list is data, and a module reads it to
avoid offering a tool whose dependency is absent. A tool list that is a
function of registration order, not of a fixed table, is what makes that cheap.

### The four post tools

| tool | declaration | implementation |
|---|---|---|
| `wp_get_post` | `labs/mcp-core.php:943` | `:2123` — `get_post()`, then `content_format` picks the body representation: `full` returns stored content untouched (`read_html()`, `:16`), `prose` returns `parse_blocks()` + `serialize_blocks()` with every block's `attrs` blanked (`prose_content()`, ~`:2120`; `strip_block_attrs()` ~`:2090`) |
| `wp_get_post_snapshot` | `:956` | `:2158` — post + meta + terms in one call, because three round trips is three chances to disagree |
| `wp_create_post` | `:979` | `:2275` — `prepare_new_content()` (`:145`) decides markup vs Markdown (see (c)); `wp_insert_post`; cache purged |
| `wp_update_post` | `:997` | `:2553` — field-by-field update, `wp_slash()` before the write, `keep_draft_date()` (`:388`) preserved, cache purged |

Two write-path invariants worth stealing outright:

- **`wp_slash()` on every `post_content` write.** `wp_update_post()` runs
  `wp_unslash()` internally; content built from JSON with backslashes (block
  attribute `\u003C` escapes) is corrupted without the extra slash
  (`labs/mcp-core.php:2794` comment).
- **`keep_draft_date()`.** `wp_update_post()` clears `post_date` on never-published
  drafts unless `edit_date` is set, so an agent fixing a typo silently reset the
  draft's date — and drafts have no revision to restore it from (reported from a
  live site, `labs/mcp-core.php:388`).

## (b) Block-by-block editing

The block layer is `Meow_MWAI_Labs_MCP_Blocks` (`labs/mcp-blocks.php:11`), a
static helper over core's parser. Four tools, two read and two write:

| tool | declaration | what it does |
|---|---|---|
| `wp_get_blocks` | `labs/mcp-core.php:1077` | returns an **outline**: per block a *path* (`"2"`, `"2.1"` — the second child of block 2), type, a short text excerpt, key attributes, and a **hash** of the serialized content |
| `wp_edit_blocks` | `:1090` | applies an ordered `operations` array — `update` (`search`+`replace`, a `block` spec, raw `markup`, or `attrs`), `insert` (path + `position`), `move`, `delete` — against the paths the caller read; all-or-nothing; `dry_run` previews; `if_hash` refuses a stale edit |
| `wp_write_blocks` | `:1059` | lays out a whole post from **block specs** (`{type, level, content…}`), not markup — `replace` / `append` / `prepend` |
| `wp_alter_post` | `:1042` | find-and-replace across a post's text without resending it |

**Addressing is by path, not by index and not by markup.** `"2.1"` is stable
against a later operation in the same batch moving a sibling, which is what
makes a multi-operation edit safe to express. The hash from the read is the
conflict guard: `if_hash` refuses the edit when the post changed since
(`:1090`). `dry_run` returns the *post-edit outline*, so the caller checks the
result before it exists (`:2446`).

**Serialization keeps the raw attribute text when the attributes did not
change.** `serialize_block()` (`labs/mcp-blocks.php:88`) walks `innerContent`
and re-emits the block comment, but when `attrs === _orig_attrs` it writes back
`_raw_attrs` verbatim instead of re-encoding. That is a stronger answer than
"always serialize attributes as a JSON object" (wordpress-develop PR #14758):
a round trip an agent did not intend to change is byte-identical, so the
editor's `save()` comparison cannot fail on a re-encoding the agent never asked
for. `hash()` is `substr( md5( $content ), 0, 12 )` (`:14`).

**Specs, not markup, are what the model writes.** `render_block_spec()`
(`labs/mcp-core.php:230`) is a whitelist of block types — paragraph, heading,
list, quote, image, buttons, group, columns, separator, spacer, code, html — each
rendered by a fixed template with every interpolated value escaped
(`wp_json_encode`, `esc_url_raw`, `esc_attr`, `clean_html`), and each validated
before it is rendered (a heading level outside 1–6 is an error, not a clamp).
`blocks_to_markup()` (`:208`) joins siblings with exactly `"\n\n"`. An unknown
type is an error naming the supported list. **The model never types block
markup**; it types a spec, and the code emits the one canonical serialization.

## (c) Markdown → blocks, and `content_format=prose`

`markdown_to_blocks()` (`labs/mcp-core.php:58`) is a two-stage conversion:

1. Markdown → HTML by **Parsedown** (`classes/core.php:556`, `markdown_to_html()`).
2. HTML → block specs by a `DOMDocument` walk (`:70`–`:120`): each top-level
   node is mapped to a spec — `h1`–`h6` → heading, `p` → paragraph (or image
   when the paragraph holds only an `<img>`), a flat `ul`/`ol` → list (a nested
   list is *not* guessed at: it becomes an `html` block), `blockquote` → quote,
   `pre` → code, `hr` → separator, anything else → an `html` block.
3. Specs → markup through the same validated generators as `wp_write_blocks`
   (`:130`). If any spec fails validation the HTML is returned instead — a
   conversion that cannot be proven is not half-applied.

`prepare_new_content()` (`:145`) decides *whether* to convert: content that
already contains `<!-- wp:`, an HTML block-level tag, or a shortcode is stored
as-is. Markdown conversion is reserved for plain prose. The reason is
documented at `:48`: Parsedown HTML-encodes shortcode attributes
(`[x a="b"]` → `a=&quot;b&quot;`), auto-links URLs and `<p>`-wraps lines, which
silently breaks shortcode rendering. **A conversion that is applied to text it
did not understand is the defect**; the heuristics decide apply-or-not, and the
validated generators decide what the result looks like.

`content_format=prose` (`:2133`) is the read-side economy: `parse_blocks()`,
blank every block's `attrs`, `serialize_blocks()` (`prose_content()`, ~`:2120`).
Gallery and builder blocks store their entire media list as JSON in the block
comment — hundreds of KB that overflows a tool's token cap on read
(`strip_block_attrs()` comment ~`:2090`). The prose form keeps the block
structure and the inner prose, and drops the payload the agent did not ask for.

## (d) Undo, history and approvals

**Undo is journaled at the tool layer, not on WordPress hooks**
(`labs/mcp-undo.php:1`–`:20`). A tool names its targets (`[ 'kind' => … ]`: a
post's fields, a meta key, an option), their state is read before and after the
call, and only that state is journaled. Hooks would also catch what other
plugins write on save — cron, transients, caches — and restoring those would
harm the site. Creation is the one exception: the new ID is unknown beforehand,
so insert hooks discover it.

An undo **refuses when the current state no longer matches the state the
assistant left** (someone edited since) unless forced, and the undo itself is
journaled so it can be undone. Retention: 30 days / 1 MB
(`labs/mcp-undo.php:33`–`:34`). The history tool is `mcp_undo_change`
(`:35`).

**Approvals are for what cannot be undone** (`labs/mcp-approvals.php:1`–`:12`).
Three levels — `off`, `deletes`, `site` — checked in `execute_tool()` before
the tool runs. A gated call is kept as a request, the assistant gets a link to
the MCP tab, and the approved call runs **once, within 15 minutes**, for the
same (user, tool, arguments) (`:19`). A separate `mcp_drafts_only` switch lets
assistants write drafts and never what is live (`:8`). The tool lists that
decide the levels are explicit allow-lists — `DELETES`, `SITE_CHANGES`,
`POST_TOOLS`, `DRAFT_SAFE` (`:22`–`:30`) — and a tool that is on no list is
treated as unsafe. Undoable writes are deliberately *not* gated: approvals are
for what cannot be undone.

## (e) The editor Copilot: parsed block objects, never a string paste

`app/js/modules/EditorAssistant.js` is the editor-side tool layer. Its
insertion path is the pattern worth recording:

- `createBlockFromHTML()` (`:416`) hands the HTML to **`wp.blocks.rawHandler`**
  (`:420`) and gets back **parsed block objects**; on failure it falls back to a
  single `core/paragraph` created by `wp.blocks.createBlock` (`:427`).
- `mwai_insert_block` (`:479`) computes an index and calls
  `wp.data.dispatch( 'core/block-editor' ).insertBlocks( newBlocks, insertIndex )`
  (`:498`).
- `mwai_replace_block` (`:465`) uses `replaceBlock( block.clientId, newBlocks )`
  and selects the first new block.
- attribute edits go through `updateBlockAttributes()` from a JSON object
  (`:552`–`:557`); images are created as `core/image` blocks (`:617`).

The editor therefore never receives a markup string to store. It receives
blocks, dispatches them into the editor's own store, and lets the editor
serialize — which is the same guarantee as (b)'s validated generators, one layer
up. A raw string paste would bypass `save()` validation and produce exactly the
"This block contains unexpected or invalid content" notice this round exists to
prevent.

## (f) What not to port

Out of scope for the harness, by decision rather than by accident: the chatbot
and discussion surfaces (`classes/modules/chatbot.php`,
`classes/modules/discussions.php`), the AI-engine plumbing (models, tokens,
usage — `classes/services/`, `classes/engines/`), media generation and upload,
SEO adapters (`labs/mcp-seo.php`), the page-builder integrations
(`labs/mcp-builders.php`, `labs/mcp-breakdance.php`), WooCommerce tools, OAuth
and the MCP transport itself (`labs/mcp.php`, `labs/mcp-oauth.php`), the guides
and abilities bridges. The harness is not an MCP server: it generates a
toolchain and gates. What it takes from this repository is the *shape of safe
block writing*, listed next.

## Patterns to adopt, mapped to tasks

| pattern (from here) | adopted as | task |
|---|---|---|
| validated block-spec generators; a whitelist type, escaped values, canonical `\n\n` joins (`labs/mcp-core.php:208`, `:230`) | the structural gate's rules 1–3 and the canonical-markup scan's existing join rules: opener attributes must be a JSON object, delimiters balanced, siblings joined canonically | T3 |
| raw-attribute preservation on unchanged blocks (`labs/mcp-blocks.php:88`) | the round-trip gate: drift is reported only when serialization changed something the source did not | T4 |
| paths + hash + `if_hash` + `dry_run` + all-or-nothing operations (`labs/mcp-core.php:1077`, `:1090`) | the MCP editing contract: read-outline → hash → dry_run → write → re-read | T5 |
| conversion-or-refuse: Markdown only for plain prose, never for text carrying markup or shortcodes (`labs/mcp-core.php:145`) | the contract's "no raw markup without conversion or gate" rule, and the failure catalog's Markdown case | T2, T5 |
| journal-at-the-tool-layer undo, refusing on state drift (`labs/mcp-undo.php:1`) | the contract: every write goes through a path that can be reverted, revision on every save | T5 |
| approvals for the non-undoable, allow-list default-unsafe (`labs/mcp-approvals.php:22`) | not wired; recorded as a pattern in the optional-gates spec | T6 |
| editor insertion through `rawHandler` → `insertBlocks` (`app/js/modules/EditorAssistant.js:416`, `:498`) | the contract's editor rule: parsed objects, never a markup string | T5 |
| prose read format blanking block attributes (`labs/mcp-core.php:2133`) | the contract's read rule: prose for reads, blocks for edits | T5 |

The failure modes these patterns exist to prevent are catalogued, with
reproducible fixtures, in `02-markup-failure-modes.md`; the gate that enforces
them is ADR 0046, the round-trip proof is ADR 0047, the agent contract is
`04-mcp-contract.md` (ADR 0048).
