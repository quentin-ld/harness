# ADR 0041 — block-theme gates and where they live

Status: accepted
Relates to: DESIGN.md sections 4, 6 and 8; `sources/common/hooks/*`; `sources/common/runtime/bin__harness`; `harness/inspect.py`; `harness/site.py`; ADR 0009, ADR 0010, ADR 0021, ADR 0023, ADR 0026, ADR 0027, ADR 0037

## Context

The three hook stages are the whole verification model (ADR 0010, DESIGN 4),
and a theme already branches them on `PROJECT_KIND` (ADR 0009): staged lint in
`pre-commit` (< 10 s), the full lint and the graph in `pre-push`, lint + i18n +
packaging in `pre-release`. `PROJECT_SHAPE` is already a rendered fact
(`project.detect_shape`), and the block theme is the first `theme-block`
project the fleet manages — the five retired themes that carried `theme.json`
are gone before the gates arrive (ADR 0039).

Five new checks exist to be placed, all fixed by the owner's requirements:

1. **Stylelint with `@wordpress/stylelint-config`** over the theme's plain
   CSS, which uses native nesting — no SCSS. Stylelint 17 parses nested CSS;
   `wp-scripts lint-style` resolves the config it ships.
2. **`theme.json` validation against the trunk schema.**
3. **The canonical-markup scan** (requirement 11): sibling blocks joined with
   exactly `\n\n`, never `\n{3,}` anywhere, parent HTML glued to the first
   child comment, no layout classes in saved markup, no `"width":"%"`
   attributes — plus no raw design values (hex colours, literal font sizes)
   in templates or patterns, which requirement 2 fixes and the same scan can
   see. These rules came from a production defect on a live site; a validation
   must exist that reads generated markup for them.
4. **The inline budget**: a static sum of the block stylesheets that would be
   inlined per page, reported against ~40 KB — a perf target, not a failure.
5. **Pre-release only**: a WCAG AA contrast check per style variation, and
   Theme Check as a soft, non-blocking gate.

Two placement questions are decisions rather than details: where the
theme.json schema comes from, and whether the pre-release pair lives in the
project's runtime or in the generator.

## Decision

### The stage table, branched on `{{PROJECT_SHAPE}}` inside `theme`

| stage | what a `theme-block` project runs | budget |
|---|---|---|
| `pre-commit` | staged PHP lint (as today) · staged CSS lint via `wp-scripts lint-style` with the theme's committed config · `bin/harness markup <staged template/pattern files>` | < 10 s |
| `pre-push` | `lint:changed`, `readme check`, `graft check` (as today) · `bin/harness markup` over the tree's `templates/`, `parts/`, `patterns/` | < 270 s |
| `pre-release` | lint, i18n, packaging (as today) · `bin/harness contrast` (report) · `bin/harness themecheck` (report, never blocks) | unbounded |

Everything added to `pre-commit` is a deterministic text scan over staged
files — the same cost class as the staged lint itself — so the 10 s budget is
untouched. `PROJECT_KIND` stays the outer branch (a theme still carries no
test layer, ADR 0009); the shape branch nests inside it and renders away for
every other project, including the plugins, whose hooks re-render once with
the new branch and whose behaviour does not change.

**Stylelint.** The scaffolded theme commits `.stylelintrc.json` extending
`@wordpress/stylelint-config` and a nesting fixture under
`.config/stylelint/` that the lint includes. The fixture is the "committed
test file" the requirement names: if a future config or version silently
stops parsing native nesting, the gate fails on the fixture rather than
passing a theme it no longer reads. **Verified before imposed**: the
executing pass lints the fixture in the DDEV container first and records the
resolved stylelint version — a rule the tool cannot hold is not a rule.

**The canonical-markup scan is a project-side `bin/check-block-markup.php`**
— an `owned` source, scoped by condition to `shape == "theme-block"`, called
by the runtime's new `markup` command. It follows the `bin/check-*.php`
precedent exactly: a deterministic scan, written in PHP, resolved through
the backend (ADR 0037), zero dependencies beyond the interpreter the runtime
already requires. Its rules are pinned by generator-side tests with fixtures
cut from real `serialize()` output, because the scan's subject is WordPress's
own serialization format, not ours.

**The `theme.json` gate is generator-side, and the schema is vendored through
the mirrors mechanism.** `mirrors/theme-json-schema.json`, fetched by a
stdlib rebuilder that records the URL and its sha256 in `mirrors/manifests/`
— the ADR 0012 pattern: upstream artifacts live here, out of the projects,
rebuilt by a deliberate run, committed with the hash that proves what was
fetched. The validator is a stdlib Python subset — the keywords the theme
schema actually uses (`type`, `enum`, `const`, `properties`,
`patternProperties`, `additionalProperties`, `required`, `items`, `oneOf`,
`anyOf`, internal `$ref`/`$defs`) — and it **asserts at load time that the
vendored schema uses no keyword it does not implement**, so an upstream
schema revision fails loudly instead of validating less. It joins
`GATE_CHECKS` as `theme-json-matches-schema`, runs over every `theme-block`
project in the registry through `tests/test_fleet_state.py` and `doctor`,
and never runs in the project. The theme itself carries
`"$schema": "https://schemas.wp.org/trunk/theme.json"`, so a standalone
editor validates live against upstream; our gate is what makes the fleet's
copy answerable.

**The inline budget is a `REPORT_CHECKS` entry**, computed the same way —
a static sum of the `assets/blocks/*.css` sizes eligible for inlining, per
template shape, against ~40 KB. It is a perf target, and targets are reported
rather than failed everywhere else in this design (DESIGN 4); the budget
category in `REPORT_CHECKS` grows from "a moment, not a state" to include
"an advisory budget, not a finding".

**The pre-release pair lives in the project runtime**, and both are soft:

- `bin/check-contrast.php` (owned, `theme-block`-scoped) reads the palette
  and each `styles/*.json` variation, computes WCAG AA contrast ratios —
  arithmetic the PHP it already depends on does without a single new
  dependency — and reports. `pre-release` calls it; it does not fail the
  gate.
- `wp theme check` runs through the WP-CLI theme-check package, installed on
  demand the way `cmd_zip` installs `wp dist-archive` when it is missing.
  Findings print; the exit stays 0.

The runtime stays zero-dependency bash throughout: both commands dispatch
through the backend like every other tool, and the runtime gains no
interpreter, no plugin and no network of its own.

### Why the split, and not one side for everything

The two sides have different subjects. The **generator's** subject is the
fleet's *agreement* — every project's declaration compared with the same
reference, in one place, by an owner whose machine has no Node and whose
gates must not depend on it (the host fallback names the missing tool,
ADR 0037). The **project's** subject is the artifact a developer releases —
and section 0 is the tiebreaker for the pre-release pair: a theme cloned
alone must lint and package, and a contrast or Theme Check finding that only
the owner's machine can see is a gate that is green exactly when nobody
needs it. The `theme.json` gate went the other way for the same reason: the
schema is upstream, the projects would each carry a stale copy of a 200 KB
file, and a per-project `ajv` would be a second validation stack the
generator cannot run on its own fleet.

## Consequences

- The hooks, the runtime and the merges re-render for every managed project
  once; the three plugins' bytes change (the new shape branch) and their
  behaviour does not. The retired projects are untouched by definition
  (ADR 0039) — frozen hooks are a property of retirement, not a defect.
- `harness/inspect.py`'s counts change: `CHECKS` gains two entries
  (`theme-json-matches-schema` a gate, the inline budget a report), and the
  counts that copy `len()` move with them, the way ADR 0023 moved them.
- `docs/MANIFEST.md` section 2 gains the two new owned sources
  (`bin/check-block-markup.php`, `bin/check-contrast.php`) and the
  `.stylelintrc.json` + fixture sources; section 6 encodes the two checks.
- The mirrors directory gains its first non-document artifact, and DESIGN
  section 8 says so: the mirrors hold upstream material the projects must
  not copy, and a schema is that as much as a handbook page is.
- `PROJECT_SHAPE` becomes load-bearing in rendered bash, one branch deep,
  beside the `PROJECT_KIND` branches the hooks already carry.

## Rejected alternatives

**Put the theme.json gate in the project (`ajv` as a devDependency, schema
committed per project).** A real validator, and it fails section 0's economy:
200 KB of schema per project, drifting copy by copy; a gate the generator's
own fleet test cannot run (the host has no Node); and two validation stacks
to keep in agreement. Rejected on the ADR 0023 precedent — the generator's
gate runs where the migration is written.

**Put the contrast and Theme Check gates generator-side.** They would become
`doctor` reports an owner reads, not release gates a releaser runs — and the
release a standalone clone cuts would skip them entirely.

**A stylelint plugin for the markup rules.** The rules are about serialized
block markup and `theme.json`-derived values, not about CSS declarations, and
a private stylelint plugin is the second rule set beside the WordPress preset
that every ADR in this directory has been removing.

**Hard-failing the inline budget.** A perf target that blocks is a lint gate
wearing a budget's name; exceeding it falls back to external files by design,
which is a correct outcome rather than a defect.

**Putting the markup scan in the generator only.** The defect it guards
against was authored by an edit in a project and shipped from it; a scan that
cannot run on a standalone clone's commit guards the owner's commits and
nobody else's. It follows `bin/check-test-antipatterns.php` into the runtime.

## Proof

Every gate ran green on the first scaffolded theme, on a real WordPress 7.1.5
install — and the gate layer caught its own defects on the way, which is the
part worth recording.

The stage table, as the live theme runs it: `verify` (pre-push) is WPCS clean,
PHPStan clean, the zero-JS `lint` sentence, stylelint clean on native nesting,
and the postcss build; `markup` reports `canonical block markup: clean.` over
the real templates, parts and patterns; `contrast` reports the two style
variations at 14.36:1 and 12.96:1 against WCAG AA's 4.5:1; and `themecheck`
installs its plugin on demand and prints real findings, exit 0.

Two of the five checks shipped dead and the behavioural tests caught them,
exactly as this ADR promised the tests would: the blank-line rule's pattern
(`\n\{3,}`) matched a newline followed by the literal text `{3,}` and had never
once fired, and the parent-glue rule read the PHP tags and the closing block
comments as parent HTML, flagging every canonical sibling join. A parent is an
opening tag that starts with a letter or a slash. The committed nesting fixture
kept its place in the lint only because `detect_style_dirs` learned the
`.config/stylelint` root — the merge rewrites `lint:css`, and a fixture the
detection does not name stops being linted the day it does.

The `theme.json` gate is generator-side and the schema is vendored, as decided:
`mirrors/theme-json-schema.json` (114 KB) with its sha256 pinned in
`mirrors/manifests/`, fetched by a stdlib tool that refuses bytes that do not
match the pin. Writing it caught its first real defect before anything shipped
— the scaffold emitted text and background colours under `settings.color`,
where the schema allows only the boolean flags of those names — and both
presets validate clean since.

The pre-release pair lives in the runtime and both stay soft, as decided.
Theme Check's own package moved upstream between the ADR and its proof:
`wp-cli/theme-check` is gone (its repository answers 404) and the command lives
in the WordPress.org Theme Check *plugin*, installed and activated on demand,
invoked as `wp theme-check run <slug>`. The soft gate degraded honestly through
every failed install — printed, exit 0 — and the runtime now names the
successor.
