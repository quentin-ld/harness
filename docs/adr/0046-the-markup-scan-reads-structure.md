# ADR 0046 — the markup scan reads structure, not just shape

Status: accepted
Relates to: DESIGN.md sections 0 and 4; `sources/common/runtime/bin__check-block-markup.php`; `sources/common/hooks/pre-commit`; `sources/common/hooks/pre-push`; `tests/test_block_markup.py`; `tests/fixtures/ai-blocks/**`; `docs/ai-blocks/02-markup-failure-modes.md`; `docs/MANIFEST.md` section 2; ADR 0010, ADR 0021, ADR 0041

## Context

ADR 0041 placed the canonical-markup scan in the runtime as an owned
`bin/check-block-markup.php`, pinned by generator-side tests with fixtures cut
from real `serialize()` output. Its six rules were regular expressions over the
file text: blank-line runs, parent glue, layout classes, percentage widths, raw
hex colours and raw pixel sizes. They caught the defects a production site had
already shipped.

They cannot catch the defects an AI-written `post_content` produces, and
`docs/ai-blocks/02-markup-failure-modes.md` measured why. `parse_blocks()` is a
**tokenizer**: it never reports an error, it silently drops attributes it cannot
decode, it auto-closes an opener at the next closer it meets, and it keeps an
unregistered block's name without complaining (core ticket #45312). Of the eight
catalogued failures, six parse clean and five round-trip byte-identically while
the block editor rejects them — the editor is the only validator, and it
validates in the browser, after the write.

A regular expression cannot see any of that, because the question is structural:
does this opener's attribute text decode as a JSON object, does this closer match
the innermost opener, is this `className` present in the block's own markup, is
there HTML outside every delimiter.

## Decision

**The owned scan grows a tokenizer and nine structural rules, and stays where
ADR 0041 put it: the project runtime, called by `bin/harness markup`.**

### Rules, and what each one is pinned to

| rule | severity | failure it reads |
|---|---|---|
| `invalid-block-attributes` | error | the opener's attribute text is not a JSON **object** (f1: `parse_blocks()` returns `attrs: null` and the attribute is lost on the next write) |
| `unbalanced-delimiters` | error | an opener without a closer, a closer without an opener, or a closer that does not match the innermost opener (f6: the parser rewrites the content silently) |
| `php-in-delimiter` | error | a PHP tag inside a block comment (f8: inert in the database, *included and executed* in a pattern file) |
| `classname-not-reflected` | error | `attrs.className` absent from the block's own first element (f2: the front end omits the class, the editor calls the block invalid) |
| `image-dimensions-in-markup` | error | `width`/`height` on an `<img>` inside `wp:image` (f3: core's `save()` never emits them) |
| `freeform-html` | error | HTML outside every block delimiter (f4: it becomes a Classic block that renders, so nobody notices, and no block tool sees it) |
| `bare-comment` | error | an HTML comment between blocks that is not a block delimiter |
| `markdown-instead-of-blocks` | error | a markup file with no block delimiter at all whose text is Markdown (f7: the front end prints the characters) |
| `unknown-block-namespace` | **warning** | a block outside `core/` — no scan can know a site's plugin blocks, so this reports and the exit stays 0 |

The six canonical rules stay exactly as they were, in the same file, so a
project has one scan with one report and one exit code.

**A `styles/*.json` variation is judged for shape only** — its JSON must parse
and it must carry no PHP tag. The design-value rules cannot apply there: a
colour palette is what that file is for, and reading it with the raw-hex rule
would fail every variation the theme legitimately ships. The staged-file
selection in `pre-commit` gains `styles/*.json` for the same reason.

**A warning is not a failure** (ADR 0021's vocabulary): the exit is 1 on errors
only, and a warning prints under a `N warning(s)` line. The one rule that
cannot decide — a block namespace the theme does not declare — is the one rule
that reports.

### Why the runtime and not the generator

This is the same question ADR 0041 answered, and the same answer: the defect it
guards against is authored in a project and shipped from it. A generator-side
Python check would guard the owner's commits and nobody else's, and section 0
says a project never depends on this repository. Nothing about the AI round
changes that: the structural rules exist for the moment a model writes a
pattern file, which happens in the project.

The rule set is therefore pinned the way ADR 0041 pinned the scan's first six
rules: `tests/test_block_markup.py` runs the scanner over the committed
fixtures, and the fixtures **are** the bytes that failed on a real 7.1.5 install.

## Amendment 2026-12 — the scan answers to files, not to a shape

The original decision inherited ADR 0041's shape guard: `cmd_markup` refused
every project that was not `theme-block`, and both hooks carried the condition
as rendered text. That was wrong for the same reason ADR 0041 rejected a
generator-only scan — the defect is authored in a project and shipped from it.
**A plugin that registers patterns has block markup to gate**, and it had none:
its `patterns/*.php` shipped with no structural scan, on the one shape that
registers patterns most often.

What changed, and it is one decision in three places:

- `cmd_markup` runs whenever the project carries `templates/`, `parts/`,
  `patterns/` or `styles/`, and answers with a sentence when it carries none.
  "Nothing to scan" is a visible answer, not a silent pass.
- `pre-commit` collects staged files of those four kinds for **every** shape;
  `pre-push` runs the tree scan unconditionally, because the command itself now
  knows when there is nothing to read.
- The source ships to `all` instead of `theme`, and `docs/MANIFEST.md` §2 says
  so. The theme-only sources around it (`check-contrast.php`, the stylelint
  config and its nesting fixture) keep their guard: they read a palette and a
  stylesheet, which only the block theme has.

The theme-block branch keeps what was always shape-specific: staged CSS lint
and the two pre-release reports.

**`styles/*.json` stays shape-only, confirmed.** Its JSON must parse and it
must carry no PHP tag; the design-value rules cannot read it, because a colour
palette is exactly what that file is for. Re-checked against the four rules
that would have fired on a legitimate variation (raw hex, pixel sizes, layout
classes, percentage widths): all four are design values there, and all four
stay off.


## Consequences

- The scanner is a tokenizer now: PHP regions, comments, tags and text, in one
  pass. A delimiter inside a PHP string is not parsed as a block; a `-->` inside
  an attribute string does not end the comment. That is what makes the
  structural rules honest rather than heuristic.
- `block_markup_files()` scans `styles/` as well as `templates/`, `parts/` and
  `patterns/`, and the extension decides the rule set — `.json` gets the shape
  rules, everything else the canonical and structural rules.
- The staged list in `pre-commit` widens to `styles/*.json`; `pre-push` keeps
  calling the scan with no arguments, which now reads styles too.
- `tests/test_block_markup.py` goes from 8 tests to 18: ten new ones drive the
  fixtures `f0-canonical.html`, `f0-variation.json` and `f1`–`f8`.
- `docs/MANIFEST.md` section 2 gains the four theme-block sources it had been
  missing (`bin/check-block-markup.php`, `bin/check-contrast.php`,
  `.stylelintrc.json`, `.config/stylelint/nesting.css`) — a stale document, not
  a new decision.
- A finding names its rule (`[rule-name]`) because the catalog explains it: the
  report and the document are two views of one list, and a finding nobody can
  look up is a finding nobody repairs.

## Rejected alternatives

**A separate `bin/check-block-structure.php`.** Two scans over the same files,
two reports, two stages to keep in step, and the canonical rules already read
the same text — the split would be administrative, not structural. One file, one
exit code.

**A PHP block-parser library (a vendored `WP_Block_Parser`).** No new dependency
is the hard rule, and core's own parser is a tokenizer with no diagnostics: it
would reproduce exactly the silence this gate exists to replace. The scan needs
*findings*, not a parse tree.

**Relying on the round-trip gate (ADR 0047) instead.** Measured: five of the
eight fixtures round-trip byte-identically. Drift catches lost content, never
wrong content.

**Failing on `unknown-block-namespace`.** It would fail a pattern that calls a
plugin block the theme is meant to style, which is a legitimate shape on a site
that carries the plugin. The scan cannot decide, so it reports.

**A stylelint plugin for the markup rules.** Same rejection as ADR 0041: these
rules are about serialized block markup, not CSS declarations, and a private
plugin is a second rule set beside the WordPress preset.

## Proof

- `tests/test_block_markup.py`: 18 tests, green on PHP 8.4, each fixture case
  asserting both the exit code and the rule name.
- The whole suite: 967 tests, green.
- The real theme: `bin/harness markup` in `validation-block` is clean over
  `templates/`, `parts/`, `patterns/` and `styles/` in **1.5 s** — the
  pre-commit budget is 10 s and this is the only part of it that reads the
  markup.
- The fixtures are the catalog's bytes: `docs/ai-blocks/02-markup-failure-modes.md`
  records, per case, the `parse_blocks()` output, the round-trip verdict, the
  front-end render and the editor consequence measured on WordPress 7.1.5.
