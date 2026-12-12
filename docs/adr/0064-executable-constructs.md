# ADR 0064 — executable constructs: the browser half of php-in-delimiter

Status: accepted
Relates to: `sources/common/runtime/bin__check-block-markup.php`; `tests/test_block_markup.py` (`ExecutableConstructTest`); `tests/fixtures/ai-blocks/f9`–`f16`; `docs/ai-blocks/10-gp-ai-analysis.md` §(f); ADR 0042 (zero JS), ADR 0046 (the markup scan), DESIGN.md section 4; the 2026-12-12 grilling record (second pass, item 1)

## Context

The markup scan judged what WordPress stores and what PHP executes
(`php-in-delimiter`: a tag inert in the database, executed in a pattern
file) — and nothing of what a browser executes. The pattern files are
`.php` includes fed from mockups, and a mockup bought as a template ships
its analytics snippet, its `onclick=` and its SMIL the same way it ships a
heading. The zero-JS rule (ADR 0042) was an intention with no gate behind
it: `perf` counts scripts on rendered pages, is a report that never
fails, and is blind to inline handlers and executable SVG.

GeneratePress AI, audited from source in the same round
(`docs/ai-blocks/10-gp-ai-analysis.md` §(f)), refuses the whole class
before storage: `FORBIDDEN_ELEMENTS` — script, iframe, object, embed,
applet, base, link, meta, style, plus SVG script-capable
(`foreignObject|animate|set`) — and `FORBIDDEN_ATTRIBUTE_CONSTRUCTS` —
`on*=`, `srcdoc`, `javascript:`, `vbscript:`, `data:text/html` — matched
against markup **already decoded for entities and percent escapes**, with
the docblock's reason: an HTML parser decodes attribute values before
acting on them, so `href="&#106;avascript:…"` runs.

## Decision

The markup scan gains one rule, `executable-construct`, failing (not
warning), matched on the file text decoded once for HTML entities
(`html_entity_decode`, `ENT_QUOTES | ENT_HTML5`) and once for percent
escapes (`rawurldecode`). The two decodes carry different weights:

- the **entity decode is browser behaviour**: an HTML parser decodes
  attribute values before acting on them, so `href="&#106;avascript:…"`
  runs, and the scan must catch the form that runs, not the form that
  ships. The decode order (entities first) also nets an entity-wrapped
  percent escape;
- the **percent decode is defense in depth, not browser behaviour**: no
  parser percent-decodes an attribute value before acting on it, so a
  percent-encoded construct is inert in the browser as written. The scan
  decodes it anyway so it can only over-match an inert construct, never
  under-match a live one.

The rule flags:

- a **forbidden element**: script, iframe, object, embed, applet, base,
  link, meta, or the `style` element — the `style=` *attribute* is core's
  own `save()` output on covers and groups and is never banned, a
  distinction the false-positive fixture pins;
- an **SVG script-capable element**: `foreignObject`, `animate`, `set` —
  SMIL executes without a script tag, and animation belongs in the
  theme's CSS under the zero-JS rule;
- an **inline event handler** (`on…=`) or a **`srcdoc`** attribute;
- a **script URL** (`javascript:`, `vbscript:`) or `data:text/html` in
  `href`/`src`/`xlink:href`/`action`/`formaction`.

Handler and scheme matching copies what the browser's tokenizer and URL
parser strip, so the encoded bypasses they already execute are findings
too:

- the handler pattern treats `/`, quotes and whitespace as attribute
  separators, because the tokenizer does — `<svg/onload=…` runs;
- the scheme rules read a copy with tab, LF and CR removed, because a
  URL strips them anywhere — `jav&#x09;ascript:` runs;
- the scheme pattern tolerates leading C0/space after the `=`, because
  the URL parser strips them before scheme detection — `&#1;javascript:`
  runs. PHP's `html_entity_decode` refuses C0 numeric entities (`&#1;`
  stays literal), so the copy also strips the literal C0 entity forms.

The line number is computed on the decoded prefix — decoding usually
shrinks spans without moving line breaks, so the count still names the
original line; a decode that creates one (`&#10;`, `%0A`) can push the
count past the file, so it is clamped and the finding still names the
file. The element and construct lists are deliberately short and
explicit, for the reason GP AI's docblock gives: a block-name allowlist
cannot see what runs, and a re-description of valid markup would be a
second grammar to maintain.

Rejected: banning the `style=` attribute outright (it is canonical
serialization; that trade belongs to `css audit`, which already refuses
inline style beyond canonical `save()` output); SVG byte/element bounds
(GP AI ships 64 KB / 512 element caps — a size bound is a different
question from an execution one, and it can be a later rule if a mockup
ever ships a megabyte of inline SVG); a JS-parser-based scan (the scanner
loads no WordPress and no DOM, by design).

## Consequences

- Every pattern, template and part in the fleet is now scanned for
  browser-side execution at commit and push, and the zero-JS rule has a
  gate that can fail.
- An integration that carries a mockup's script must port its behaviour
  (CSS animation, the interactivity API, or a template-scoped script
  registered in PHP) — the finding names the line.
- **Boundary:** the scan reads files, not rendered output. Markup a
  theme assembles server-side (a `blocks.php` echoing partial markup)
  escapes it, exactly as `php-in-delimiter` only judges stored files —
  server-side assembly stays under code review, and the runtime hooks
  make server-rendered markup the exception, not the hidden rule.
- The fixtures are committed beside the failure modes
  (`tests/fixtures/ai-blocks/f9`–`f16`), so the rule is pinned to bytes:
  the encoded cases an un-decoded match would miss, and the three
  bypasses the naive patterns missed — the intra-URL tab, the slash
  separator, the leading C0.
