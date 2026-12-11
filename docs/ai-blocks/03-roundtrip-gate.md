# 03 — The round-trip gate, on demand

`bin/harness roundtrip` asks WordPress one question: does this content survive
`parse_blocks()` → `serialize_blocks()` byte for byte? It is the second half of
the gate pair. The structural scan (ADR 0046) reads markup for what a tokenizer
cannot break; this one runs the tokenizer and the serializer and compares.

```bash
cd <project>
bin/harness roundtrip                       # templates/, parts/, patterns/
bin/harness roundtrip patterns/hero.php     # named files
bin/harness roundtrip 123 456               # post IDs
```

Exit 0 when nothing was lost, 1 on drift. Freeform runs, non-core block names
and Markdown are reported and never change the exit code — the first two are
legitimate shapes, and the third is the writing that happens when nobody read
the contract.

## Why it is not a hook

It needs WordPress and a database. The pre-commit budget is 10 s and the
pre-push budget is 270 s; a WordPress bootstrap plus a database round trip is
neither, and most of what the gate finds is a report rather than a failure.
ADR 0047 records the placement; `tests/test_runtime.py` asserts that no hook
calls it, so the placement cannot drift by accident.

`wp post block *` was the obvious recipe and is **not** available: WP-CLI 2.12
does not register a `block` subcommand of `post` (`wp help post block` →
*"'block' is not a registered subcommand of 'post'"*). The commands the
documentation describes live in the `wp-cli/block-command` package, whose
short-id install is unreliable (composer route works). `wp eval-file` is always
present and is what this gate uses; the package stays an optional convenience
for a human at a terminal.

## Proof runs (recorded, 2026-12, WordPress 7.1.5, DDEV)

### The real theme: zero drift

```
$ cd wp-content/themes/validation-block
$ bin/harness roundtrip
==> Round-trip (parse_blocks to serialize_blocks)
parts/footer.html: 2 top-level block(s) -- identical
parts/header.html: 2 top-level block(s) -- identical
patterns/cta.php: 3 top-level block(s), 1 freeform run(s) -- identical
patterns/footer.php: 3 top-level block(s), 1 freeform run(s) -- identical
patterns/header.php: 3 top-level block(s), 1 freeform run(s) -- identical
patterns/hero.php: 3 top-level block(s), 1 freeform run(s) -- identical
patterns/reassurance.php: 3 top-level block(s), 1 freeform run(s) -- identical
templates/index.html: 6 top-level block(s) -- identical
templates/page.html: 6 top-level block(s) -- identical

roundtrip: 9 subject(s), 0 with drift.
```

The one freeform run per pattern is its PHP header: `parse_blocks()` sees the
`<?php … ?>` prologue as text outside any block, which is what it is. A
pattern with *no* PHP header reports none.

### The catalogue's failures: three drift, one is silent

```
$ bin/harness roundtrip /var/www/html/harness/tests/fixtures/ai-blocks/f1-non-json-attrs.html \
                        /var/www/html/harness/tests/fixtures/ai-blocks/f6-unbalanced.html \
                        /var/www/html/harness/tests/fixtures/ai-blocks/f7-markdown.md \
                        /var/www/html/harness/tests/fixtures/ai-blocks/f8-php-in-attrs.html
f1-non-json-attrs.html: 2 top-level block(s) -- DRIFT
  first difference at line 1
  - <!-- wp:paragraph {"align":left} -->
  + <!-- wp:paragraph -->
f6-unbalanced.html: 2 top-level block(s), 1 freeform run(s) -- DRIFT
  first difference at line 4
  - <!-- /wp:quote -->
  + <!-- /wp:paragraph -->
f7-markdown.md: 1 top-level block(s), 1 freeform run(s) -- identical
f8-php-in-attrs.html: 2 top-level block(s) -- DRIFT
  first difference at line 1
  - <!-- wp:paragraph {"meta":"<?php echo 'x'; ?>"} -->
  + <!-- wp:paragraph {"meta":"\u003c?php echo 'x'; ?\u003e"} -->
roundtrip: 4 subject(s), 3 with drift.
(f7 on stderr) roundtrip: f7-markdown.md: no block at all -- the whole content is one freeform run
```

Exit 1. Each report is precise: the line, the stored text, the re-serialized
text.

**The asymmetry is the lesson, and the reason the two gates exist.**
Round-trip drift catches *lost* content — an attribute the parser dropped
(f1), a delimiter it auto-closed (f6), an escape it re-encoded (f8). It cannot
see *wrong* content: f2 (a `className` missing from the markup), f3 (`width`
and `height` on an `<img>`), f4 (freeform HTML between blocks), and f5 (an
unknown block) all round-trip byte-identically. Five of the eight catalogue
cases are invisible here; that is the structural scan's half.

### Post content, by ID

```
$ bin/harness roundtrip 42
42 (Draft: hero rewrite): 4 top-level block(s) -- identical
roundtrip: 1 subject(s), 0 with drift.
```

## Why this, and not the heavy tools

`block-runner` (humanmade) and `wp-block-guard` run the editor's own `save()`
in a headless Gutenberg and diff. That is the *third* level and the strongest:
it validates what the browser would. It is also a Node toolchain against a
pinned Gutenberg commit, which is why it is an optional gate and not a default
(`05-optional-gates.md`). This gate needs nothing beyond the WordPress the
project already runs.

## Two scope decisions, recorded where a reader needs them

**The structural scan runs for every shape** (ADR 0046, amended 2026-12). A
plugin that registers patterns carries `patterns/*.php`, and it is gated on its
own commits exactly like a block theme; the command answers "nothing to scan"
when a project carries none of the four roots.

**A `styles/*.json` variation is judged for shape only**: its JSON must parse
and it must carry no PHP tag. The design-value rules (hex colours, pixel sizes,
layout classes, percentage widths) cannot read that file, because design values
are precisely what it holds — a variation that declares its palette in hex is
correct, and a rule that failed it would fail every variation the theme ships.
The four rules were re-checked against a legitimate variation before the
decision was recorded, not after.
