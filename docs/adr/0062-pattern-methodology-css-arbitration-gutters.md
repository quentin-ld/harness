# ADR 0062 — pattern-by-pattern integration, CSS arbitration, and the gutters report

Status: accepted
Relates to: `sources/common/runtime/bin__harness` (`cmd_pattern`, `cmd_css`, `cmd_layout`); `sources/common/runtime/bin__css-audit.php`; `sources/common/runtime/bin__layout-report.mjs`; `tests/test_integration_methodology.py`; `docs/adr/0056-design-slice-and-visual-gates.md`; `docs/adr/0057-the-rendered-page-weight.md`; DESIGN.md section 11

## Context

The peashup-theme-v2 rebuild showed three gaps the gates did not catch,
because each gate judged one layer while the failure lived in another:

1. **Whole pages were integrated at once.** Green markup gates coexisted
   with a site that looked nothing like the mockup: the nav wrapped into a
   column, the marquee was missing, review cards were absent, images
   rendered at natural size. Nothing in the toolchain asked "which *unit*
   are you integrating now, and is that unit done?" — so nothing stopped an
   unfinished pattern from being assembled into a page.
2. **Custom CSS had no arbitration.** A fix could land in `theme.json`, in
   a per-block stylesheet, in `global.css`, or as an inline `style="…"` —
   four places for one rule, and the wrong one (inline) is the one that
   drifts from the canonical `save()` serialization.
3. **Gutters were never measured.** The mockup is drawn at 1440 with
   ~96 px side gutters on wide sections; the live theme rendered
   `alignwide` at full width because `theme.json` root `layout` was unset,
   so `.wp-site-blocks` never became `is-layout-constrained`. Every gate
   was green; the page was 1420 px wide where the design says 1248.

## Decision

Three commands, one method:

- **`bin/harness pattern`** — the methodology is a control sheet per unit
  (`docs/patterns/<name>.md`), created by `pattern new <name>`. The sheet
  carries the automatic gates (`markup`, `roundtrip`, `validate` — ticked
  only by `pattern check <name>`, which runs the three existing checkers on
  the unit's files and appends a dated line to the check log) and the
  manual design boxes (`visual 1440x900`, `visual 390x844`,
  `gutters + alignment`, `back office parity`, `css arbitration`,
  `approved`), which a human ticks with evidence. `pattern gate` fails on
  any sheet with an unticked box or no check log, and `verify` (the
  pre-push gate) runs it whenever `docs/patterns/` exists — so an
  unfinished pattern cannot ride a push, and pages are assembled only from
  approved units. `pattern list` / `pattern status` render the board.
- **`bin/harness css decide|audit`** — the arbitration is a fixed table:
  tokens → `theme.json` `settings`; element defaults → `styles.elements`;
  per-block defaults → `styles.blocks["<block>"]`; registered variations →
  `styles/<slug>.json`; what theme.json cannot express (pseudo-classes,
  descendant selectors, container queries, keyframes, overlay states) →
  `assets/blocks/<block>.css` registered in PHP via
  `wp_enqueue_block_style` (`path` set, so it inlines); global chrome and
  layout primitives → `assets/css/global.css`, the one global sheet;
  never inline `style="…"` beyond canonical `save()` output, never a
  `<style>` tag in markup, never a second global stylesheet. A project may
  add notes in `.config/css-arbitration.md`. `css audit` enforces it:
  every `assets/blocks/*.css` must be referenced from PHP (the contract
  map), `assets/css/` must contain only `global.css`, no `<style>` in
  `templates/ parts/ patterns/`; violations exit 1 and `verify` runs the
  audit on block themes.
- **`bin/harness layout [--live]`** — the gutters report, host-side like
  `visual` (the browser lives on the host). Static half: theme.json
  `settings.layout`, root `layout`, and `.config/layout-targets.json`.
  `--live` measures each URL of `.config/site-urls.txt` at 1440x900 and
  390x844: the CSS variables, whether `.wp-site-blocks` is
  `is-layout-constrained`, and the rendered widths of default / alignwide /
  alignfull children, next to the targets. A report, never a failure,
  unless `--fail-gutter-delta=<px>` is given.

## Consequences

- The peashup theme root `layout` must be set to `constrained` in
  `theme.json` — the measured 1420 px header against the 1248 px wideSize
  is exactly what an unset root layout produces — and the editor canvas
  then matches the front because both derive from the same layout.
- `pattern check` needs WordPress for `roundtrip` and node for `validate`,
  so it stays on demand; only the file-reading `pattern gate` entered
  `verify`, keeping the hook budget.
- `layout` joins `visual` as a host-side command; the container re-entry
  exempts both.
