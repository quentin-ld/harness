# ADR 0054 — the save() oracle ships: `validate` runs the editor's own comparison

Status: accepted
Relates to: DESIGN.md section 4; `sources/common/runtime/bin__check-block-validity.mjs`; `sources/common/runtime/bin__harness` (`cmd_validate`); `tests/test_runtime.py`; `tests/test_block_validity.py`; `docs/ai-blocks/05-optional-gates.md` (section 1, amended); `docs/ai-blocks/04-mcp-contract.md` (amended); ADR 0042, ADR 0047, ADR 0049 (amended)

## Context

ADR 0049 specified three heavy checks and wired none of them. Its first one —
the editor's own validator — was rejected on a cost the fleet could not pay: a
Node toolchain against a pinned Gutenberg. `humanmade/block-runner` boots a
headless Gutenberg and diffs each block's `save()` output against the stored
markup, which is the only comparison that can say "this block would open with a
recovery notice". The round-trip gate (ADR 0047) proves content survives the
PHP parser; it cannot see *wrong* content, because `parse_blocks()` is a
tokenizer and `serialize_blocks()` never runs `save()` at all.

Three facts have changed since that decision was written, all measured on this
machine against the peashup site's WordPress 7.1.5:

1. **The `save()` implementations are already on disk.** `wp-includes/js/dist/`
   of any WordPress install carries the complete block library of *that*
   version — `block-library.js` plus every package it depends on, with the
   dependency graph machine-readable in
   `wp-includes/assets/script-loader-packages.php`. No pinned Gutenberg, no
   block-runner compatibility matrix: the oracle is the site the theme serves.
2. **The DOM is already paid for.** `@wordpress/scripts` (the scaffold's one
   front-end dependency) transitively ships `jsdom` (via
   `jest-environment-jsdom`) and `playwright-core`. A theme that ran
   `npm install` for `lint:css` already has the entire validator under
   `node_modules/`; the proof-of-concept loads 48 dist scripts plus three
   vendor scripts into one jsdom window, calls
   `wp.blockLibrary.registerCoreBlocks()`, and reaches 113 registered block
   types.
3. **The cost is a boot, not a CI.** Measured: ~2–4 s wall clock for the whole
   load plus validation of a template set. A `wp-block-guard` jsdom boot was
   quoted at tens of seconds against a pinned toolchain; loading the site's own
   dist scripts is one order of magnitude cheaper because there is nothing to
   install, pin or keep in agreement.

The proof-of-concept also proved the oracle *detects*: a `core/button` whose
link was hand-written as `<p class="wp-block-button__link">` reports
`isValid: false` with the editor's own validation issues, while the theme's
real `templates/single-product.html` passes at 0 invalid — the exact
asymmetry a drift gate cannot produce.

## Decision

**`bin/harness validate` is a runtime command, on demand, never a hook — the
same placement ADR 0047 chose for `roundtrip`, for a different reason: it needs
no WordPress bootstrap, but it needs a Node process and a DOM, and the
pre-commit budget is still 10 s.**

1. **The engine is the installed site's own dist scripts under jsdom.** The
   template (`bin/check-block-validity.mjs`) walks up from the project root to
   find `wp-includes/js/dist/blocks.js`; reads the dependency graph from the
   site's `script-loader-packages.php` (plus the vendor edges of
   `wp_default_packages_vendor` in `script-loader.php`); loads every script in
   topological order as a classic script tag into one jsdom window; calls
   `wp.blockLibrary.registerCoreBlocks()`; then `wp.blocks.parse()`s every
   subject and reports each block whose `isValid` is false, with its
   `validationIssues`. The version-faithfulness is the point: a theme checked
   against WordPress 7.1.5 is checked by 7.1.5's `save()`s, not a package
   manager's idea of them.
2. **Subjects are files, like `markup` and `roundtrip`.** No arguments: every
   `templates/`, `parts/` and `patterns/*.php` file (patterns minus their PHP
   header). Arguments: those files. Post content is not a subject — the
   round-trip gate already reads the database, and this gate's question is
   about the tree a release ships.
3. **Degradation is a skip with a sentence, never a failure.** No site above
   the project, no `node`, or no `jsdom` under `node_modules`: the command
   prints what is missing and exits 0, the rule ADR 0049 set for a heavy gate
   and `e2e` already follows. A script that fails to load (a dist file jsdom
   cannot execute) is a real finding and does fail — with the handle and the
   error, because a silently half-loaded library validates nothing and claims
   it did.
4. **Exit code: 0 no invalid block, 1 any invalid block.** Unregistered block
   names are reported as such and never fail — a plugin's blocks are
   legitimate subjects the core library cannot know, and the registry the
   `blocks` command dumps is where their schemas live.

## Consequences

- `SOURCES` gains one owned file (`bin/check-block-validity.mjs`, scope all).
- `tests/test_block_validity.py` runs the rendered template against the real
  `_harness` site's dist directory when it exists (skipped otherwise): a valid
  fixture must report 0 invalid and exit 0; a `core/button` written as a
  `<p>` must report `core/button` invalid and exit 1. The oracle has a test
  with teeth, not a structural check that the file exists.
- ADR 0049 is **amended, not reversed**: sections 2 and 3 of
  `05-optional-gates.md` (the markup database MCP, the browser
  recovery-notice check) stay off. Section 1 is rewritten: what shipped is
  neither `block-runner` nor a pinned Gutenberg — it is the site's own
  library, and the trigger ADR 0049 named ("a project whose content is written
  largely by models") is now every project the harness manages.
- `04-mcp-contract.md`'s "does not get a Node toolchain" sentence is corrected
  in the same way: the toolchain was never absent, it was a transitive
  dependency nobody had asked a question of.
- Per-machine cost stays zero: no entry enters `pyproject.toml`, none enters a
  project's `package.json`, and `jsdom`/`playwright-core` remain transitive
  dependencies of `@wordpress/scripts` — declared nowhere, relied on as
  present-where-npm-install-ran, with the graceful skip as the honest
  fallback.

## Rejected alternatives

**`humanmade/block-runner` or `gcapnias/wp-block-guard` as vendored tools.**
Both are good software; either would add a Composer/NPM dependency per project
and a compatibility matrix to maintain against core releases, when the thing
they emulate is already on disk with the dependency graph beside it.

**Playwright against the real editor.** The strongest oracle (it also catches
registration-time failures a parse does not reach), and the same one
`05-optional-gates.md` section 3 already keeps off. It needs a browser, an
admin session and a site per run; this gate answers the same question for the
tree in seconds without any of them. Kept off, recorded as the next rung.

**Registering block types in PHP via `WP_Block_Type_Registry`.** The registry
is write-only for static blocks — a `save()` does not exist in PHP, which is
the entire reason this gate exists.

**Wiring it into `pre-push`.** It fits the 270 s budget today at ~4 s. But the
hook contract is that every project in the fleet can run it, and a plugin
developed against a host with no site above it cannot — the graceful skip
would make the gate a no-op on the projects that most need a suite, which is
worse than an honest on-demand command.

## Proof

- On the peashup.com DDEV site (WP 7.1.5): `bin/harness validate` loads 48 +
  3 scripts, registers 113 core block types, and reports 0 invalid across the
  theme's whole tree — templates, parts and patterns.
- The same run against a fixture `core/button` hand-written with `<p>` in
  place of the anchor reports `core/button` invalid and exits 1; the editor's
  `validationIssues` are printed with it.
- `tests/test_block_validity.py` encodes both runs and passes; the full suite
  is green (976 + 2 tests).
