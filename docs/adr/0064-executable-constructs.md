# ADR 0064 — executable constructs: the browser half of php-in-delimiter

Status: accepted
Relates to: `sources/common/runtime/bin__check-block-markup.php`; `tests/test_block_markup.py` (`ExecutableConstructTest`); `tests/fixtures/ai-blocks/f9`–`f13`; `docs/ai-blocks/10-gp-ai-analysis.md` §(f); ADR 0042 (zero JS), ADR 0046 (the markup scan), DESIGN.md section 4; the 2026-12-12 grilling record (second pass, item 1)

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
escapes (`rawurldecode`) — the decode order handles an entity-wrapped
percent escape. It flags:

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

The line number is computed on the decoded prefix — decoding shrinks
spans without moving line breaks, so the count still names the original
line. The element and construct lists are deliberately short and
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
- The fixtures are committed beside the failure modes
  (`tests/fixtures/ai-blocks/f9`–`f13`), so the rule is pinned to bytes,
  including the two encoded cases an un-decoded match would miss.
