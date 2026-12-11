# ADR 0053 — the runtime knows the site it runs on, and a soft gate leaves it as it found it

Status: accepted
Relates to: DESIGN.md sections 0, 4 and 6; `sources/common/runtime/bin__harness` (`cmd_doctor`, `cmd_themecheck`, `cmd_blocks`, `cmd_env`); `sources/common/runtime/bin__blocks-catalog.php`; `tests/test_runtime.py`; `docs/MANIFEST.md` section 2; ADR 0003, ADR 0010, ADR 0044, ADR 0047, ADR 0049

## Context

Two defects, both measured on the peashup v2 adoption, both invisible until
someone counted something else.

First, `themecheck` is a soft gate that installs the Theme Check *plugin* on
demand (ADR 0044), runs its walk, and returns — leaving the plugin installed and
active. The peashup site keeps an invariant the agents actually rely on (41
active plugins, 37 during phase-4 visual work), and the gate broke it twice: the
implementation agent's own runbook had to grow a manual
`wp plugin deactivate theme-check && wp plugin delete theme-check` line, which
is a repair written into a migration script for a residue the tool itself
created. A gate that changes the environment it measures is a gate every later
measurement has to explain.

Second, the runtime's `doctor` reports the *tools* in the backend (php, wp,
node…) but not the *site*: which WordPress it is, whether the Abilities API is
compiled in (6.9+), whether the MCP Adapter plugin is present, how many block
types the registry holds, or whether this WP-CLI registers `wp post block`
(3.0+ does; 2.12, the fleet's version, does not). Every one of those facts
decides a tool path an agent takes — `wp eval-file` versus `wp post block
parse`, abilities versus REST, bridge versus no bridge — and today the agent
discovers each one by failing first. The phase-3 lessons list (D1–D7) is four
entries of exactly this shape, and the harness's own contract doc
(`docs/ai-blocks/04-mcp-contract.md`) still hardcodes "2.12" as if it were a
law of nature rather than a fact of one machine on one day.

## Decision

1. **`themecheck` deactivates and deletes the plugin it installed.** The gate
   probes `wp help theme-check` first (ADR 0044); only when that probe failed
   and the gate installed the plugin does it remove it after the walk — before
   returning, inside the command, not in the packaging trap. A site that had
   Theme Check installed keeps it; a site that did not gets its plugin count
   back. The soft gate stays soft: cleanup failure is reported, never fatal.
2. **`doctor` gains a site-capabilities step**, one batched `wp eval` crossing
   in the house style, printing: WordPress version, WP-CLI version, whether
   `wp post block` is registered, whether `wp_register_ability` exists, whether
   the `mcp-adapter` plugin is active, and the registered block-type count.
   Each line ends with the decision it informs (e.g. `wp post block: absent —
   WP-CLI 3.0+ registers it; wp eval-file is always present`). Where a version
   recommendation exists (WP-CLI ≥ 3.0.1), it prints, and the harness does not
   act: DDEV owns the container's WP-CLI, and a tool that reaches into the
   image to upgrade another tool is a tool nobody can trust.
3. **A new `blocks` command dumps the live registry** to
   `.cache/blocks-catalog.json` (gitignored, never shipped): block name,
   `apiVersion`, dynamic/static, the `supports` flags that matter to markup
   generation, and each attribute's key and type. It is the input the
   design-slice work and any agent's allowlist read; the distilled
   `gutenberg-content` skill says "ask the registry, not the model", and until
   now nothing asked. On demand, `wp eval-file` like `roundtrip` (ADR 0047),
   never a hook.

## Consequences

- `SOURCES` gains one owned file (`bin/blocks-catalog.php`, scope all): a plugin
  site has a registry too, and the agents that design patterns for one read the
  other.
- The runtime gains one command, one help line, one dispatch arm, and two
  structural tests in `tests/test_runtime.py`: the cleanup is asserted present
  in `cmd_themecheck` (a residue that can come back is a decision nobody
  re-reads), and the capabilities step is asserted present in `cmd_doctor` —
  the same style `test_runtime.py` already uses to pin hook placement.
- `docs/MANIFEST.md` section 2 gains the row; the source count moves.
- The plugin-count invariant moves from a migration runbook into the gate that
  broke it — the repair is at the source, not in every future runbook.
- The capability report is a *report*: `doctor` never fails (its contract), and
  the `blocks` catalog is a cache an agent may delete, not state.

## Rejected alternatives

**Upgrade the container's WP-CLI from the runtime.** WP-CLI 3.0.1 (2026-12-01)
registers `wp post block`, `wp ability` and `wp block`, and the doctor says so —
but DDEV builds that image, `wp cli update` inside a container is
reverted on the next rebuild, and a runtime that mutates its own backend has
broken the "backend resolution is a fact, not a project" rule (ADR 0003).

**Cache the capabilities in `.harness/manifest.json`.** The manifest is written
at sync time; a WP upgrade between two syncs would leave the agents reading a
fact that was true last week. Capabilities are read when they are reported.

**Fold the catalog into the future site bridge (ADR 0055).** The bridge serves
the site the generator owns; a project's `blocks` command must work against any
backend, including a client's box that has never seen the bridge. Same JSON
shape, two small implementations, one cross-referencing comment — the
alternative is a project that reaches into `wp-content/mu-plugins/` for a
dumper, which is a dependency in the wrong direction.

## Proof

- On the peashup.com DDEV site: `bin/harness blocks` writes 121 block types
  (116 core + WooCommerce's), including `woocommerce/product-price`; the JSON
  is 41 KB, gitignored.
- `bin/harness themecheck` on the same site: installs, runs, deactivates and
  deletes; `wp plugin list --status=active --format=count` returns 37 before
  and after — the invariant holds with the repair line deleted from the
  runbook.
- `bin/harness doctor` prints the capabilities step between `env` and `tools`,
  in one `ddev exec` crossing.
