# ADR 0063 — composition sync arbitration: the four terms, and the default

Status: accepted
Relates to: `sources/skills/wp-patterns/SKILL.md`; `sources/common/runtime/bin__design-slice.php` (`DS_PLAN_VOCABULARY`); `docs/ai-blocks/07-design-slice.md`; `tests/test_design_slice.py`; `docs/ai-blocks/10-gp-ai-analysis.md` §(e); DESIGN.md section 11; the 2026-12-12 grilling record (Q2, Q10)

## Context

The mockup-integration methodology said "All synced" of its patterns, and the
word was wrong in WordPress vocabulary: a *synced pattern* is a `wp_block`
post placed by `core/block {"ref"}`. The theme's patterns are files placed
by `core/pattern {"slug"}` — a live reference that only code edits — with
`core/pattern-overrides` bindings for named fields. Three different
mechanisms were being called one word, and the next integration would have
chosen its mechanism by habit rather than by criteria.

GeneratePress AI, audited from source the same week
(`docs/ai-blocks/10-gp-ai-analysis.md`), names two terms with explicit
semantics — `sync: 'synced'` places a reference, `'unsynced'` copies — and
its usage report counts the pages a synced-pattern edit will change. Its
vocabulary is `wp_block`-centric because it builds content; ours must be
theme-centric because our substrate is files under git, and a `wp_block`
post is invisible to `markup`, `roundtrip` and `validate`.

The product-rail pattern had already taught the composition constraint the
table must carry: `core/pattern` does not pass query-loop context, so a
component inside a loop is included by PHP `require`, never referenced.

## Decision

A composition ships as exactly one of **four terms**, arbitrable by *who
edits it and how often it changes*:

1. **File + reference** — `patterns/<name>.php` placed by
   `wp:pattern {"slug"}`. Code edits only; the placement is a live
   reference, nothing editable in the editor. For chrome-like
   compositions with no per-instance fields.
2. **File + overrides — the default.** The pattern file carries inner
   `metadata.name` + `core/pattern-overrides` bindings; the placement
   carries its `overrides`. Code edits the base, the editor edits the
   named fields per placement. For repeated compositions with
   per-placement text or media.
3. **`wp_block` synced** — a `wp_block` post placed by `core/block
   {"ref"}`. The site owner edits it in the editor without a deploy.
   Reserved for compositions the client owns editorially; the file gates
   cannot see it, which is the reason it is not the default.
4. **Copy** — blocks pasted into `post_content`. A one-off editorial
   section.

Hard edges: header and footer are template parts, never `wp_block`. A
component inside a query loop is never a `core/pattern` reference — the
context is not passed; a theme pattern `require`s the card file instead.
The plan ladder gains the **plugin block** rung between the pattern family
and the template part (`DS_PLAN_VOCABULARY`, `07-design-slice.md`,
`tests/test_design_slice.py`): a mockup's form is the forms plugin's own
block inside a styled pattern, a substrate decision the ladder names and
the project records (peashup: Contact Form 7 — grilling Q10).

The rejected alternatives: all-file (the client cannot own anything, and
"editorial" compositions get forked per page), all-`wp_block` (the design
leaves git, the file gates go blind, a deploy cannot update a composition),
and GP AI's DB-centred model (right for a content builder, wrong for a
theme under git).

## Consequences

- `wp-patterns` teaches the table; the slice doc points at it where the
  plan column is chosen; the slice's ladder names the plugin-block rung.
- An integration states the term per composition in the pattern sheet
  (`docs/patterns/<name>.md`, ADR 0062), so the arbitration is recorded
  where the reviewer looks.
- A future `wp_block` usage report (plan T-8) answers GP AI's "which pages
  will this edit change" for term-3 compositions.
