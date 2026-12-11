# 06 — QA pass on the AI-block round

Hostile review of what the round added, run before the push. Structure follows
the `reviewer` playbook: coherence, security, accessibility, performance, docs,
fix list, verdict. Every fix below has its test or its recorded run; nothing is
declared "reviewed" without evidence.

Scope: `sources/common/runtime/bin__check-block-markup.php`,
`sources/common/runtime/bin__check-block-roundtrip.php`, `cmd_roundtrip` and its
dispatch and help, `sources/skills/ai-block-integration/`, the four distillates,
and `docs/ai-blocks/*`.

## Coherence

- **The scan now answers to files, not to a shape** (ADR 0046, amended). Its
  refusal text, its hooks and its help line were all brought along: a plugin
  answers "carries no templates/, parts/, patterns/ or styles/; nothing to
  scan", and one that registers a pattern is gated at commit. Proven live on
  `updatronix` with the f2 fixture staged: two findings, exit 1.
- **`styles/*.json` is shape-only**, and the four design-value rules are
  demonstrably unable to read it: they would fire on a legitimate palette.
- **The two gates stay distinct**: `markup` reads structure (files), `roundtrip`
  asks WordPress (content). The round-trip is asserted absent from every hook.
- **MANIFEST §2 matches the declarations**: the four theme-block sources that
  were missing are listed, the markup scan moved to `all`, the round-trip is in,
  and the counts (35 sources, 22 skills) agree with `sources.py`.

## Security

- **No new dependency**, no network in either script, and no writes: both read
  files and print. `roundtrip` reads `post_content` through `get_post()` and
  performs no write.
- **PHP inside a block comment is a finding, not a curiosity** — the rule exists
  because a pattern file is *included*, so the same bytes that are inert in the
  database execute in a template.
- **The five new skills pass the deterministic quarantine scan** (zero findings,
  zero blocking), including `ai-block-integration`, which was authored here
  rather than distilled and therefore never went through `promote`'s re-scan.
  Checked explicitly: `scan_text()` over all five.
- **Untrusted input**: the tokenizer reads file bytes only; a malformed file
  produces findings, never an exception or a write.

## Accessibility

Not applicable to the scripts. The one page-level claim in the round — WCAG AA
per style variation — is the existing `contrast` report, unchanged.

## Performance

- **`markup` over the whole theme: 1.5 s**; the pre-commit path on a staged
  subset is faster still, and the pre-commit stage was re-measured at **6.1 s**
  end to end against the 10 s target (recorded below).
- **`roundtrip` is on demand and outside every budget**, asserted by test.
- No new process per commit: the scan is one `php` invocation inside the
  container the hook already runs in.

## Docs

- `docs/ai-blocks/` reads in order (README → 01…05 → this note), and each
  document states what it is evidence *for*. ADR 0046 and ADR 0048 carry the
  round's amendments (scope, naming) in their own text rather than in a separate
  erratum.
- ADR 0015 satisfied: every behaviour change in this pass is an ADR amendment
  plus a DESIGN §4 edit in the same commit, or a correction with no decision in
  it (the help line, the docs index, a trap's wording).

## Fix list

| # | finding | fix |
|---|---|---|
| 1 | `classname-not-reflected` fired on a **dynamic block**: its `save()` is null, the class lives in the attributes only, and the editor does not call it invalid. The rule would have failed every legitimate dynamic block (post title, query, shortcode with a class). | the rule now requires the block to have its own first tag; no markup, nothing to reflect. Test: `test_a_contentless_block_is_not_a_classname_finding`. |
| 2 | `bare-comment` fired on `<!--more-->` and `<!--nextpage-->` — the two comments core saves *inside* `wp:more` and `wp:nextpage`. A pattern carrying a more block would have failed. | both are allowed by name; every other comment is still a finding. Test: `test_the_two_non_delimiter_core_comments_are_allowed`. |
| 3 | `roundtrip` exited **0** on a path or post id that resolves to nothing, so a typo read as a passing gate. | a missing subject now exits 1. Proven live: `roundtrip patterns/nope.php` → `no such file`, exit 1. |
| 4 | The help line and the docs index still said the scan was "block themes only" after the scope change — the line a user reads first. | both rewritten to the file-based scope. |
| 5 | `ai-block-integration` told an agent to "convert" with `parse_blocks( serialize_blocks( … ) )`, which converts nothing, and implied a converter exists in core. There is **no server-side Markdown → blocks API** in WordPress; `parse_blocks()` only tokenizes. | the section now says the conversion is the project's own function (or the MCP tool), names the editor path (`rawHandler` → `insertBlocks`) as the reference, and drops the fake command. |
| 6 | `05-optional-gates.md` cited `bin/harness docs find` as a project command; the mirrors live in the generator, where the launcher answers it. | the text now says so explicitly (`./bin/harness docs find`). |
| 7 | `gutenberg-content` said a paragraph "never gets a `wp-block-paragraph` class"; the *render* adds one, the *saved markup* does not — a distinct claim an agent must not garble. | the row now says "its saved `<p>` carries no `wp-block-paragraph` class (the render adds one; the file must not)". |

Checked and left alone: the `wp-block-theming` name does not exist upstream and
`wp-block-themes` is the real skill (recorded in ADR 0048); `parts/` must be
flat; the abilities hooks are `wp_abilities_api_init` and
`wp_abilities_api_categories_init`; all seven `bin/harness` commands the skills
cite exist in the runtime; both scripts are WPCS-clean; the f0–f8 fixtures still
reproduce their findings.

## Recorded runs

```
tests           972 tests, 22 modules, green (PHP 8.4 for the scanner's cases)
markup          clean over validation-block's templates/, parts/, patterns/, styles/ — 1.5 s
markup (plugin) updatronix, no markup roots: "nothing to scan", exit 0
markup (plugin, defect staged) 2 findings, exit 1
roundtrip       validation-block: 9 subjects, 0 drift, exit 0
roundtrip       four catalogue cases: 3 drift, exit 1; f7 "no block at all"
roundtrip       patterns/nope.php: "no such file", exit 1
pre-commit      validation-block, staged pattern: 6.1 s (target 10 s)
sync --check    both the bare run and the four named checkouts: in sync
```

## Verdict

**Fix then ship** — the seven findings are fixed above, five of them with tests
and the rest with a recorded run, and the suite is green after them. No finding
touches a hook budget, a dependency, or a project's own files.
