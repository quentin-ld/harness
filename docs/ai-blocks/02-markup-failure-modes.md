# 02 — Markup failure modes, and what each one costs

The eight ways an AI-authored `post_content` fails, measured on WordPress
7.1.5 (DDEV `harness` site, validation-block active, WP-CLI 2.12), one scratch
post per case. The fixture bytes are committed under
`tests/fixtures/ai-blocks/` and drive the structural gate's tests (ADR 0046), so
every claim here is reproducible rather than remembered.

Reproduce a case:

```bash
cd wp-content/themes/validation-block
bin/harness exec wp post create --post_status=draft \
  --post_title=f1 /var/www/html/harness/tests/fixtures/ai-blocks/f1-non-json-attrs.html
bin/harness exec wp eval-file <inspector> <post-id>     # parse_blocks/serialize_blocks
bin/harness exec wp eval 'echo do_blocks( get_post(ID)->post_content );'   # front end
```

The scratch posts used for this catalog were deleted after it was written; the
fixtures are the durable artifact.

## Why `parse_blocks()` is not a validator

`parse_blocks()` is a **tokenizer**. It does not know which blocks are
registered, does not run any `save()` function, and never reports an error
(core ticket #45312: what it cannot place comes back as a `null` entry). Every
row below parses; most round-trip byte-identically. The editor — which renders
each block's `save()` output and compares it with the stored markup — is the
only layer that validates, and it validates in the browser, after the write.

Two consequences the harness is built on:

- **A gate must read the markup structurally** (delimiters, attribute JSON,
  `className` reflection, `<img>` attributes, freeform runs), because the
  parser will not complain.
- **A file-level scan and a database-level check are different gates.** A
  `patterns/*.php` file is worse than a post: it is *included*, so a PHP tag in
  it executes (f8), while the same bytes in `post_content` are inert JSON.

## The eight cases

### f1 — non-JSON delimiter attributes

```html
<!-- wp:paragraph {"align":left} -->
<p class="has-text-align-left">Attrs without JSON quoting.</p>
<!-- /wp:paragraph -->
```

```
parse_blocks: 2 top-level [core/paragraph, (freeform 1B)]
json: [{"blockName":"core/paragraph","attrs":null,"innerHTML":"\n<p class=\"has-text-align-left\">…</p>\n"},{"blockName":null,…}]
serialize_blocks: DRIFT
reserialized:
<!-- wp:paragraph -->
<p class="has-text-align-left">Attrs without JSON quoting.</p>
<!-- /wp:paragraph -->
```

`attrs` is `null`: the invalid JSON is discarded silently and the attribute is
**lost** on the next write. Front end renders the stored class; the editor's
`save()` recomputes it from `attrs.align`, which no longer exists → "This block
contains unexpected or invalid content". **Loud in the editor, silent
elsewhere.** Gate rule: the opener's attributes, when present, must parse as a
JSON *object*.

### f2 — `className` in attributes, not in the markup

```html
<!-- wp:group {"className":"is-risky"} -->
<div class="wp-block-group">
<!-- wp:paragraph -->
<p>Group whose className never reached its markup.</p>
<!-- /wp:paragraph -->
</div>
<!-- /wp:group -->
```

```
parse_blocks: 2 top-level [core/group, (freeform 1B)]
json: [{"blockName":"core/group","attrs":{"className":"is-risky"},…}]
serialize_blocks: IDENTICAL
front end: <div class="wp-block-group is-layout-flow wp-block-group-is-layout-flow">…</div>
```

Nothing fails at parse or serialize time, and the front end simply **omits the
class the author asked for** (rendering reads the stored markup for a static
block). In the editor the block is invalid, because `save()` would render
`is-risky` into the class list. **Silent on the front end, loud in the editor.**
Gate rule: every key of `attrs.className` appears in the first element's `class`
attribute of the block's own markup.

### f3 — `width`/`height` attributes on `<img>` inside `wp:image`

```html
<!-- wp:image {"id":1,"sizeSlug":"large"} -->
<figure class="wp-block-image size-large"><img src="…" alt="" width="1024" height="683"/></figure>
<!-- /wp:image -->
```

```
parse_blocks: 2 top-level [core/image, (freeform 1B)]
json: [{"blockName":"core/image","attrs":{"id":1,"sizeSlug":"large"},…}]
serialize_blocks: IDENTICAL
```

`core/image` derives its dimensions from the attachment (`attrs.id`), not from
markup attributes; `save()` does not emit them, so the stored markup and the
editor disagree → invalid block. **Silent everywhere until someone opens the
post.** Gate rule: no `width=`/`height=` on an `<img>` inside `wp:image`.

### f4 — freeform HTML between two blocks

```html
<!-- wp:paragraph --><p>Before.</p><!-- /wp:paragraph -->

<div class="stray">Freeform HTML between two blocks.</div>

<!-- wp:paragraph --><p>After.</p><!-- /wp:paragraph -->
```

```
parse_blocks: 4 top-level [core/paragraph, (freeform 62B), core/paragraph, (freeform 1B)]
serialize_blocks: IDENTICAL
front end: …<div class="stray">Freeform HTML between two blocks.</div>…
```

The stray run becomes a `null` block — a Classic block in the editor, raw HTML
on the front end. It renders, so nobody notices, and it is invisible to every
block tool: an edit "of the post's blocks" silently does not cover it. **Silent
and structural.** Gate rule: no bare HTML comment or freeform run between
top-level blocks inside a pattern; raw HTML only inside a block's markup.

### f5 — an unknown block name

```html
<!-- wp:acme/widget {"foo":"bar"} -->
<div class="wp-block-acme-widget">Unknown block name.</div>
<!-- /wp:acme/widget -->
```

```
parse_blocks: 2 top-level [acme/widget, (freeform 1B)]
json: [{"blockName":"acme/widget","attrs":{"foo":"bar"},…}]
serialize_blocks: IDENTICAL
front end: <div class="wp-block-acme-widget">Unknown block name.</div>
```

The tokenizer keeps the name; registration is a later lookup. Without the
plugin, the editor says the site does not include support for the block and the
front end prints the stored HTML verbatim — a block that is neither editable
nor styleable, and that `render_block()` will never filter. **Loud in the
editor, silent on the front end.** Gate rule: report a block name that no
`register_block_type` in the project declares, as a warning naming the block.

### f6 — unbalanced delimiters

```html
<!-- wp:paragraph -->
<p>Opened, never closed.</p>

<!-- /wp:quote -->
<p>Closed without ever opening.</p>
```

```
parse_blocks: 2 top-level [core/paragraph, (freeform 37B)]
serialize_blocks: DRIFT
reserialized:
<!-- wp:paragraph -->
<p>Opened, never closed.</p>

<!-- /wp:paragraph -->
<p>Closed without ever opening.</p>
```

The parser **auto-closes** the open paragraph at the next closer it meets and
the orphan `</wp:quote>` disappears. The stored text is silently *repaired into
markup the author never wrote*, and the second paragraph becomes freeform.
**Silent, and destructive on the next save.** Gate rule: delimiters balanced,
correctly nested, every closer matching the innermost opener.

### f7 — Markdown instead of blocks

```markdown
# Title

Some **bold** prose with a [link](https://example.test).

- one
- two
```

```
parse_blocks: 1 top-level [(freeform 79B)]
serialize_blocks: IDENTICAL
front end text: # Title Some **bold** prose with a [link](https://example.test). - one - two
```

The whole post is one Classic block and the front end shows the Markdown
characters literally. **Silent, and the most destructive row in the table**:
the page is public and wrong. Gate rule (for files): a `patterns/*.php`,
`templates/*.html` or `parts/*.html` file whose text carries no block delimiter
at all but does carry Markdown heading/bold/link syntax is a finding. In the
database there is no gate — this is the row the agent contract exists for
(`04-mcp-contract.md`).

### f8 — PHP inside the attribute JSON

```html
<!-- wp:paragraph {"meta":"<?php echo 'x'; ?>"} -->
<p>PHP inside the attribute JSON.</p>
<!-- /wp:paragraph -->
```

```
parse_blocks: 2 top-level [core/paragraph, (freeform 1B)]
serialize_blocks: DRIFT
reserialized: <!-- wp:paragraph {"meta":"\u003c?php echo 'x'; ?\u003e"} -->
front end: <p class="wp-block-paragraph">PHP inside the attribute JSON.</p>
```

In `post_content` the tag is inert — it is a JSON string, and serialization
escapes `<`/`>` as `\u003c`/`\u003e` (that escaping is the DRIFT). In a
**pattern file it is not inert**: `patterns/*.php` is included by WordPress, so
the same bytes execute. **Silent in the database, a remote-code smell in a
file.** Gate rule: a PHP open tag inside a block delimiter or inside saved
block markup in a pattern file is a finding.

## The table the gate is written from

| case | parse | serialize | front end | editor | verdict |
|---|---|---|---|---|---|
| f1 non-JSON attrs | attrs dropped (`null`) | DRIFT (attribute lost) | renders | invalid | loud in editor |
| f2 className not reflected | clean | identical | class missing | invalid | silent, then loud |
| f3 img width/height | clean | identical | renders | invalid | silent until opened |
| f4 freeform between | `null` entry | identical | renders raw | Classic block | silent, structural |
| f5 unknown block | name kept | identical | raw innerHTML | block unsupported | loud in editor |
| f6 unbalanced delimiters | auto-repaired | DRIFT | renders, text shifted | silently wrong | silent, destructive |
| f7 Markdown | one `null` entry | identical | **Markdown shown literally** | Classic block | silent, public damage |
| f8 PHP in attrs | clean | DRIFT (escaping) | renders | invalid if re-saved | silent in DB, code smell in a file |

## What the harness does with this catalog

- **Structural gate** (ADR 0046, `bin/harness markup`): rules for f1, f2, f3,
  f4, f6 structurally, f7 and f8 for files, over `templates/`, `parts/`,
  `patterns/`, `styles/*.json` and committed `*.html`. Every fixture above is a
  table-driven test case, so the gate is pinned to real behaviour rather than
  to the prose in this document.
- **Round-trip gate** (ADR 0047, on demand): `parse_blocks()` →
  `serialize_blocks()` drift, which is exactly the DRIFT column — f1, f6 and
  f8 report, the other five do not, and that asymmetry is itself the lesson:
  round-trip drift catches *lost* content, never *wrong* content.
- **Agent contract** (ADR 0048): the rules an assistant follows before any of
  this is needed — convert or refuse, read the outline, hash, `dry_run`, write
  by block, re-read.

## Proof runs (recorded, 2026-12, WordPress 7.1.5)

The scan over the real theme, whole tree, through the project runtime:

```
$ cd wp-content/themes/validation-block
$ time bin/harness markup
==> Canonical block markup
canonical block markup: clean.
real    0m1.531s
```

An in-tree defect — the f2 fixture copied in as a pattern:

```
$ bin/harness markup patterns/proof-defect.php
==> Canonical block markup
canonical block markup: 2 finding(s)
  patterns/proof-defect.php:2  [parent-html-not-glued]  <div class="wp-block-group">
  patterns/proof-defect.php:1  [classname-not-reflected]  className "is-risky" is in the attributes, not in the markup
EXIT=1
```

The staged path, end to end — a pattern edit staged, the real hook run:

```
$ git add patterns/hero.php
$ time .githooks/pre-commit
==> Canonical block markup
canonical block markup: clean.
==> WPCS (2 file(s))
real    0m5.397s          # the 10 s budget is not touched
```

The gate caught its own author on the way: the first version of the new
scanner carried 27 WPCS findings, the theme's pre-commit refused the commit,
and `phpcbf` plus two hand-fixed short ternaries made it clean. That is the
gate doing what it says on the tin.

## References

WordPress core and ecosystem documentation this catalog was read against:

- <https://developer.wordpress.org/block-editor/getting-started/fundamentals/markup-representation-block/>
- <https://developer.wordpress.org/block-editor/reference-guides/block-api/block-deprecation/>
- <https://developer.wordpress.org/reference/functions/parse_blocks/>
- <https://developer.wordpress.org/cli/commands/post/block/>
- <https://core.trac.wordpress.org/ticket/45312>
- <https://github.com/WordPress/gutenberg/pull/38794> (`isValidBlockContent` deprecation)
- <https://github.com/WordPress/gutenberg/pull/14758> (serialize attributes as a JSON object)
- <https://github.com/humanmade/block-runner>, <https://github.com/spokospace/wordpress-content-mcp>,
  <https://github.com/GravityKit/block-mcp>, <https://github.com/jordymeow/ai-engine>
