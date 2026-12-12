# ADR 0069 — the render half, and the two references a file should not carry silently

Status: accepted
Relates to: `sources/common/runtime/bin__render-blocks.php`; `sources/common/runtime/bin__harness` (`cmd_render`); `sources/common/runtime/bin__check-block-markup.php` (the two new report rules); `harness/sources.py` (registration); `tests/test_block_markup.py` (fixtures f17, f18); `tests/test_runtime.py`; ADR 0063 (the sync terms), ADR 0046 (the markup scan), ADR 0047 (on-demand gates); the 2026-12-12 grilling record (T-7, T-8, T-10)

## Context

Three gaps the GP-AI comparison left open. The file gates say what the
file *claims*; nothing said what WordPress *does* with it — GP AI serves
its editor an in-memory preview, and the harness had no counterpart. And
two references a unit can carry are facts of *one site*: a `wp:block`
reference (a wp_block post that lives in this site's database, ADR
0063's reserved sync term) and a media attachment id (a fact of this
site's media library). Both shipped silently into patterns; both render
broken on every other site.

## Decision

- **`bin/harness render`** (T-7): the in-memory preview — `parse_blocks()`
  on the file text, `do_blocks()` with the site's real callbacks, the
  rendered HTML on stdout with a count-and-bytes line. No post is
  created, nothing is written; a dynamic block renders with its real
  callbacks, and a file whose blocks render empty is told so. On
  demand, never a hook, for the same reason as the round-trip: it needs
  WordPress. Positional arguments only — wp-cli's eval-file carries no
  flags (ADR 0067's lesson, applied at birth).
- **`synced-block-reference`** (T-8): the markup scan reports every
  `wp:block` opener with its `ref` — never a failure, because the sync
  term is the unit sheet's to declare; the report gives the sheet's
  term line the number it needs. The rule reads the opener's attrs, so
  it runs before the scan's self-closing break — a `wp:block`
  reference is always self-closing.
- **`hardcoded-attachment-id`** (T-10): the scan reports a media block
  (image, cover, media-text, video, audio, file, gallery, site-logo,
  site-icon) with a numeric `id` attribute **in `patterns/` only** —
  an id is one site's media library, and a pattern that ships one
  renders broken everywhere else. Templates and parts are the site's
  own files, the same boundary the rule's scope draws; the fix the
  report names is the unit's decision (override the media, or ship the
  unit without the id).

## Consequences

- The preview answers "what does this pattern actually produce" for
  any file, without a page, a post, or a database write — the check the
  sheet's css-arbitration and visual boxes read before a human eye
  pays for pixels.
- The two report rules make the site-specific references visible at
  commit time, with the vocabulary (sync term, override) the
  methodology argues them in; neither fails, because both are the
  unit's decision to declare, not the scanner's to forbid.
- The scan's delimiter tokenizer normalises `wp:block` to `core/block`
  (the namespace rule the scan already documented); the fixture's
  first draft matched the written form and never fired — the test
  caught it.

## Rejected alternatives

Banning `wp:block` (it is ADR 0063's reserved term, allowed for
client-without-deploy — reporting, not forbidding); a media-id rule on
templates and parts (the site's own files, not shipped); a screenshot
per render (the visual gate owns pixels; the render report owns
bytes).
