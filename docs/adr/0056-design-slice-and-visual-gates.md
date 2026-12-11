# ADR 0056 — the design slice and the visual pair: mockup preparation, pixel verification

Status: accepted
Relates to: `sources/common/runtime/bin__design-slice.php`; `sources/common/runtime/bin__visual-check.mjs`; `sources/common/runtime/bin__harness` (`cmd_slice`, `cmd_visual`); `tests/test_design_slice.py`; `tests/test_visual_gate.py`; `tests/test_runtime.py`; `docs/ai-blocks/07-design-slice.md`; ADR 0046, ADR 0047, ADR 0053, ADR 0054

## Context

The gates judge markup that exists. Half the work happens before any markup
exists: a mockup arrives, and the integration decides what each part of it
becomes — a native block, a pattern, a synced pattern with overrides, a
template part, or a custom block of last resort. That decision was made in
the agent's head, from the mockup, with nothing written down but the
result. Two failure modes follow. The obvious one: an effect nobody named
(a sticky header, a marquee) reaches integration as a surprise, and the
zero-JS default meets it at the worst time. The quieter one: the plan and
the result drift apart with no artifact that records what was decided,
which is the same drift the round-trip gate exists to prevent — but for
design decisions instead of bytes.

The second half is verification the gates cannot make. `roundtrip` proves
content survives the parser, `validate` proves the editor agrees with the
stored markup, and both are blind to the one question a client asks anyway:
does the template look like the design? A template can be canonical,
valid, and wrong — a hero built as a group where the design's cover
demands the image behind the text differs in exactly no byte a gate reads
and in every pixel the client sees.

The owner asked the sharper version of the first question: should there be
a phase where the agent analyses the mockup and produces a correspondence
table — sections to native blocks, components, semi-synced and synced
patterns — with every effect inventoried (sticky, and so on), so the
mockup is pre-cut before integration begins? The answer is yes, with one
boundary that keeps it honest: the tool inventories and pre-fills what the
design *asks for*; the plan column — what each section *becomes* — is the
agent's work, written in the project and never generated.

## Decision

**Two on-demand commands, one ADR: `slice` prepares the integration,
`visual` verifies the result. Never hooks, in either case.**

### `bin/harness slice <mockup>` — the correspondence table

A pure-PHP static analysis (no WordPress, no database, no Node) that reads
the mockup HTML and writes:

- `docs/design-slice.md` — the table skeleton: one row per section, one
  row per effect, both with a `plan` column left empty for the integration
  to fill, plus the reality report (CSS and JS bytes, breakpoints) the
  zero-JS default answers to;
- `.cache/design-slice.json` — the same inventory, machine-readable, a
  gitignored cache an agent may delete.

The sections are cut past the wrapper chain — `.page > .inner` packaging
never becomes a row — and only through plain containers (`div`, `main`);
descending into a semantic element would cut a section into pieces. Each
row carries the structural signals an agent needs to plan without
re-reading the mockup: tag counts, the first heading, and the design's
strongest pattern signal — three or more consecutive siblings sharing a
class, reported as a repeating unit.

The effects table is where the mockup stops being a picture and starts
being a decision list. Every effect the design declares is a row with the
`needs` column pre-filled by what it actually requires from a zero-JS
block theme:

| the design declares | the pre-filled `needs` |
|---|---|
| `position: sticky` / `fixed` | css class — no block setting sets it |
| `@keyframes` / `animation` | css — runs without js; interactivity only when state toggles it |
| `transition` | css |
| scroll-driven `animation-timeline` | css scroll-driven or js — support is the decision |
| behaviour class tokens (marquee, carousel, slider, modal, burger, parallax, count-up, lottie…) | js decision (interactivity API) or drop |

The plan column accepts the ladder the skills teach, in preference order:
native blocks · pattern · synced pattern · pattern+overrides · template
part · custom block (last resort).

Two protections the command makes on its own:

- **A filled table is work the slice never throws away.** A second run
  without `--force` reports the existing file and exits 0; `--force` is
  the explicit way to regenerate, and the file itself says the notes do
  not survive it.
- **The table is a map, not a gate**, and says so in its own header:
  `roundtrip` and `validate` judge the markup this plan produces.

### `bin/harness visual` — the screenshot pair

Playwright-core — the transitive dependency ADR 0054 already established
as present, never installed — drives the machine's own chromium over a
URL list (`.config/site-urls.txt`, project-owned, or the arguments; the file is named `visual-urls.txt` in the first printing and renamed by ADR 0057, which shares the list with the page-weight report),
captures each URL at 1440×900 and 390×844 into `.cache/visual/baseline/`
(`--baseline`) and `.cache/visual/current/`, and diffs each pair with
imagemagick's `compare` when it is on the machine. Determinism is applied
to both sides of every pair: animations paused, transitions disabled, caret
hidden — so a pair differs only when the page does.

It is a report, never a failure, unless `--fail-above=<pct>` names the
threshold that makes it one. A screenshot diff that blocks without a
decision behind it is a flake wearing a gate's name.

One placement fact drives the runtime wiring: **the browser lives where
the user is.** The DDEV web image carries no chromium, a per-project
browser is a container image decision the harness does not make for a
site, and a visual command that re-entered the container would answer "no
browser found" on every project in the fleet. So `visual` is the one
host-side exemption in the dispatch — the same side `ddev exec` itself
runs on — with `HARNESS_CHROMIUM` as the explicit override and an nvm
fallback for the host's node.

## Consequences

- `sync` writes two more owned files into every project's `bin/`
  (thirty-nine sources now); the MANIFEST and the site skill count move
  with them, as always.
- Neither command enters any hook, asserted by test: a slice is written
  when a mockup arrives, a visual pair is compared when a template
  changed, and the pre-commit budget would notice both.
- `docs/design-slice.md` is project-owned and survives: once filled, it
  is the record of what each section of the design became — the artifact
  the "plan drifts from result" failure mode was missing.
- The URL list is the owner's question, which is why it is a file the
  harness never writes: `.config/site-urls.txt`, one full URL per line.
  Missing URLs, browser, comparator or playwright-core are each a skip
  with a sentence, never a failure.
- The effects vocabulary (`DS_JS_BEHAVIOURS`, the `needs` map) lives in the
  checker, generated into every project: it will need curation as real
  mockups exercise it, and `sync` is the mechanism it already has.

## Rejected alternatives

**Generating the plan column, not just the table.** The tempting half-step
— the tool proposes a block per section — is where the honesty ends: a
`<nav>` is not always `core/navigation`, and a plausible-but-wrong proposal
in a generated column gets copied, not checked. The signals and the
repeats note give the agent the evidence; the plan stays the agent's work.
(The one exception is the `needs` column, which is not a proposal but a
fact about what an effect requires.)

**Wiring the visual pair into `pre-push`.** The budget argument from the
round-trip gate applies doubly: captures take seconds-to-minutes, a
browser can be absent, and the fleet's push gate must stay honest on a
machine without one. `--fail-above` exists for the project that decides to
wire its own gate.

**A fixture-based visual test in the harness suite.** The structural
guarantees (discovery, determinism, both viewports, report-only) are held
by `tests/test_visual_gate.py`; a browser session per suite run would pay
real seconds for what those already hold. The captures are proven live by
the fleet's own checkouts instead.

**Screenshot comparison inside the container.** Rejected on the measured
fact above: the web image carries no browser, and adding one is a decision
about every project's container, not about a theme's pixels.

## Proof

- `tests/test_design_slice.py` runs the rendered checker against a fixture
  mockup on host PHP: the wrapper chain produces the real sections
  (header, hero, usps, quotes, footer — never `.page` or `.inner`), every
  effect kind the fixture declares is a row (sticky, keyframes, transition,
  js-behaviour), the repeating unit is named, breakpoints and reality
  report, the JSON lands in `.cache/`, the missing path and the absent
  argument are misuse (exit 1), and a second run without `--force`
  preserves a filled table byte for byte.
- `tests/test_visual_gate.py` holds the shape: playwright-core from the
  project's own tree, browser discovery with `HARNESS_CHROMIUM` first,
  exactly the two viewports, determinism applied to both sides, the
  report-only contract with `--fail-above` as the opt-in, and the host-side
  exemption wired into the dispatch and never in a hook.
- The full suite is green.
