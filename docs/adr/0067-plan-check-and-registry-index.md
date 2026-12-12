# ADR 0067 — the plan is proofread against the live registry, and the registry reads compact

Status: accepted
Relates to: `sources/common/runtime/bin__design-slice.php`; `sources/common/runtime/bin__blocks-catalog.php`; `sources/common/runtime/bin__harness` (`cmd_blocks`); `tests/test_design_slice.py`; `tests/test_runtime.py`; ADR 0062 (the slice), the gutenberg-content skill's "ask the registry, not the model"; the 2026-12-12 grilling record (T-5)

## Context

The slice table's plan column is where an integrator names the blocks a
section will ship as — and a block name is a fact of the *installed*
WordPress and plugins, not of the person filling the plan. A name
remembered from another machine lands in the plan, survives into the
markup, and dies in the editor or the `unknown-block-namespace` warning
rounds later. GP AI's discoverable contract serves exactly this read
(its 28 sections with sizes); the harness had the registry dump (ADR
0056's `blocks` command) but no way to read it at plan time, and no
compact form to read at all — the catalogue is 747 KB of JSON on the
real site.

## Decision

Two reads, both reports:

- **`bin/harness blocks --index`** — the compact form: one line per
  namespace, the count and the names, with a one-line summary (WordPress
  version, type count, section count). The plan-side read a person or an
  agent does before writing a single cell.
- **`bin/harness slice --check`** — the plan's proofreading: every
  `namespace/name` token in the plan and notes cells of
  `docs/design-slice.md` is checked against the catalogue
  (`.cache/blocks-catalog.json`, or a path argument), and a name the
  registry does not know is a `NOT IN CATALOGUE` finding with the row it
  appears in — a report, never a failure, because the table is a map and
  this read is its proofreading; a plan with no catalogue is told to run
  `bin/harness blocks`, never failed.

The check skips the tables' header rows (their last two cells read
"plan notes" and would count as filled rows) and names nothing when the
plan cells are empty.

WP-CLI 2.12's `eval-file` refuses flag-shaped arguments even after `--`
("unknown --index parameter"), so `cmd_blocks` translates the person's
flags to bare words (`--index` crosses as `index`) and the script
accepts both spellings — the same fix un-breaks the previously untested
`--stdout` mode.

## Consequences

- A plan written against the compact index and proofread by the check
  cannot carry a block name this site does not have: the remembered-
  from-another-machine name dies at plan time, not in the editor.
- The two reads cost nothing new: the index reuses the catalogue the
  `blocks` command already builds, and the check is a file read against
  that cache — no WordPress bootstrap the slice did not already pay.
- The catalogue gains its second and third consumers (index, check),
  which the 747 KB dump was always meant to serve.
