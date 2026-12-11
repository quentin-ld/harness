# ADR 0049 — the heavy block gates are specification, not defaults

Status: accepted
Relates to: DESIGN.md sections 4 and 6; `docs/ai-blocks/05-optional-gates.md`; ADR 0009, ADR 0022, ADR 0042, ADR 0046, ADR 0047

## Context

Three checks are stronger than what the six gates of this round can do, and each
was a candidate for the default set:

1. **The editor's own validator.** `humanmade/block-runner` (with
   `gcapnias/wp-block-guard` as a delimiter pre-check) boots a headless
   Gutenberg and diffs each block's `save()` output against stored markup — the
   comparison the editor makes, which nothing in the harness makes. It is a
   Node toolchain against a pinned Gutenberg commit.
2. **A verified-markup database for agents.** `pluginslab/wp-blockmarkup-mcp`
   validates a fragment against the official parser plus a `save()` AST check
   over an index of core blocks. It is a separate MCP server process.
3. **A browser assertion that the notice never appears.** Playwright with
   `@wordpress/e2e-test-utils-playwright`: insert blocks, read the edited
   content, assert no "Attempt Block Recovery". It needs a browser, an editor
   session and an e2e layer.

The fleet's constraint is not a preference: `pre-commit` has a 10 s budget,
`pre-push` 270 s, the harness is Python-stdlib-only, a project must build and
lint on a box with no Node beyond what it declares, and the block theme carries
no JavaScript at all (ADR 0042). Two of the three checks also duplicate a
question the round's own gates answer for the files a project carries.

## Decision

**All three are specified in `docs/ai-blocks/05-optional-gates.md` — trigger,
cost, placement, and the way to turn each on — and none is wired.**

- No `pyproject.toml` change, no new devDependency in a generated project, no
  conditional line in a hook template.
- Adoption is a **project's own** act, in the one extension point its hooks
  already have, and the gate it adds must degrade to a skip with a sentence when
  its tool is absent — a client's box may have no Node.
- Promotion to a default is a new ADR, written when a project needed it and the
  cost was paid once, not a template edit made for a hypothetical.

The **Theme Check soft gate stays as it ships** and its degradation is part of
that document: with the plugin uninstallable, the gate prints
"could not be installed; the soft gate reports nothing" and exits 0. Measured
with the plugin deleted and an uninstallable slug, and the plugin restored
afterwards.

## Consequences

- The round adds no dependency and no stage; `harness doctor` and the suite see
  nothing new.
- A project that adopts one has a trigger written down, so the decision is
  reviewable rather than folklore.
- The three gates' specifications are dated by their upstream revisions (a
  Gutenberg commit, a block index size, a Playwright API), so the next reader
  knows what was true when the note was written.

## Rejected alternatives

**Wire `block-runner` into `pre-push` for `theme-block` projects.** The theme
this round proved has no `save()` of its own — it is markup and CSS — so the
gate would validate the *core* blocks' save functions, which the core team does
for a living, at the price of a pinned Node toolchain and a Gutenberg checkout in
every clone.

**Ship `wp-blockmarkup-mcp` as the project's validator.** Two validators that
can disagree, one of them not run by the gate that fails a push. The structural
scan and the round-trip gate were chosen precisely because a project can run
them with what it already has.

**Add e2e to the theme.** ADR 0009: a theme carries no test layer. Adding one
for content the gates already read inverts the design to serve a test.

## Proof

- The soft gate's degradation is recorded with the exact command and output in
  `docs/ai-blocks/05-optional-gates.md` (plugin deleted, uninstallable slug,
  exit 0, plugin restored).
- The suite is green at 968 tests with none of the three tools installed, which
  is the claim "off by default" has to be able to make.
