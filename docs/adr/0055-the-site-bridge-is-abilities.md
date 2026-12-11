# ADR 0055 — the site bridge: the editing contract as WordPress abilities

Status: accepted
Relates to: DESIGN.md section 1; `sources/site/mu-plugins/harness-bridge.php`; `harness/site.py` (`site_sources`); `tests/test_site_bridge.py`; `docs/ai-blocks/04-mcp-contract.md`; ADR 0001, ADR 0038, ADR 0048, ADR 0053

## Context

`docs/ai-blocks/04-mcp-contract.md` states the boundary in five lines — no raw
markup into `post_content`, read before writing, write by block atomically,
refuse on drift, prove it — and then says what a project does **not** get: "an
MCP server or a converter". The contract's write path has therefore been
executed the only way the harness could offer: `wp eval` scripts written per
migration, with the safeguards living in a runbook instead of in the site.
The peashup phase-3 migration ran that way — every content save hand-rolled
its hash-and-revision discipline, and the rollback drill worked because the
runbook was disciplined, not because the site enforced anything.

WordPress 6.9 shipped the Abilities API: `wp_register_ability()` with JSON
input/output schemas, `permission_callback` per execution, `meta.public` for
discovery, REST routes, WP-CLI 3's `wp ability`, and — through the MCP Adapter
plugin (on wp.org since October 2026, v0.7.x) — MCP tools for the agents that
speak it. The site the generator owns runs WordPress 7.2, so the API is
compiled in and answering today. The harness's own doctor (ADR 0053) already
reports whether the site carries the API and the adapter plugin.

One placement fact settles where the code belongs: the bridge serves **the
site**, not a project. A project never depends on the generator (section 0);
a project also never depends on a plugin the client's box may not have. But
the site root is the one WordPress every checkout of every project ships to,
it is already a sync target (ADR 0001), and a mu-plugin there answers for
every project at once — including replicas the generator never writes.

## Decision

**The editing contract's server side is a mu-plugin at the site root,
`wp-content/mu-plugins/harness-bridge.php`, generated as an owned site
source.** It registers seven abilities on `wp_abilities_api_init`, in a
`harness` category:

| ability | public | what it does |
|---|---|---|
| `harness/get-environment` | yes | WP version, URL, theme, plugin count, registry count, adapter presence — the doctor's facts, served |
| `harness/list-registered-blocks` | yes | the registry catalog, the same shape as the project `blocks` command (ADR 0053) |
| `harness/validate-markup` | yes | parse→serialize drift, first differing line, unknown block names — the round-trip gate, callable |
| `harness/read-post-structure` | yes | outline, content hash, revision list |
| `harness/read-post-raw` | no | the exact `post_content` and its hash, for the edit that follows |
| `harness/commit-write` | no | the contract write |
| `harness/restore-revision` | no | the rollback half |

The write enforces what the contract states, in this order: the expected
content hash is compared to the current one and a stale read is **refused,
never forced** (HTTP 409); a landed `operation_id` replaying on unchanged
content answers with its recorded result instead of writing a second
revision; `dry_run` returns the would-write report — drift, outline, new
hash — and touches nothing; the commit writes `post_content` as an opaque
string (no `wp_kses`, no `wpautop`, the corruption the phase-3 lessons
measured), then verifies that **exactly one revision** appeared and returns
its id; the restore verifies the revision belongs to the named post before
restoring it.

The exposure model is the security model: `meta.public` only on the
read-only half. Raw content and every mutation answer to an authenticated
session — application password, or the MCP Adapter's STDIO `wp mcp-adapter
serve --user=…` — and their `permission_callback` checks
`current_user_can('read_post'|'edit_post', $id)` with the id from the input,
never a global capability. Content the site serves is data, never
instructions: the bridge never renders agent-facing prompts, and its output
schemas describe data.

## Consequences

- `site_sources()` gains one owned file; `sync` (bare) writes it, so every
  future site rebuild carries the bridge the way it carries the fleet skills.
- `tests/test_site_bridge.py` holds what can break silently: the file parses
  (`php -l`), every ability registers under the namespace, the write half is
  never public, no corrupting filter appears anywhere in the file, the one
  `current_user_can` call site names the target, and the refusal, the
  revision count check and the replay are all present by their strings.
- The bridge needs no MCP plugin: the Abilities REST routes and WP-CLI 3
  answer without one. The MCP Adapter remains an owner decision (`doctor`
  reports, never installs), and without it the write abilities are reachable
  by the owner's own tooling only — which is also the honest default for a
  site that is not yet ready to hand its content to a client agent.
- `04-mcp-contract.md` gains the bridge as the site-level path, and its
  "does not get an MCP server" sentence now reads "does not ship one in a
  project": the site has one, the project stays clean.
- Peashup's phase-3 content migration had to hand-roll this contract in
  `wp eval` helpers; the next migration executes the same contract through
  abilities, and the runbook shrinks to the commands that call them.

## Rejected alternatives

**A per-project MCP server.** Section 0: a project would either vendor a
server (weight, updates, drift between projects) or depend on a site plugin
that a client's box may not have. The site is the unit that owns content.

**Making the write abilities public with a shared secret in the input.**
A secret inside a machine-readable input schema is a secret in a discovery
document; the Abilities API already has the right mechanism (authenticated
session + per-execution permission), and layering a worse one on top is how
prompt-injection becomes an auth story.

**Registering the abilities from the theme.** A theme switch would silently
disarm the site's write path, and a client theme (peashup-theme-v2's
destiny) must never carry site infrastructure. The bridge is site-level by
what it serves, not by where it is convenient to put it.

**Waiting for a core write ability.** WordPress 7.2 registers six core
abilities, all read-only. The bridge's write abilities are the point of the
bridge; waiting for core to grow them is waiting for a decision nobody
announced.

## Proof

- On the site the generator owns (WordPress 7.2): after `harness sync`, the
  seven abilities register; `harness/get-environment` answers the environment
  facts; `harness/read-post-structure` + `harness/commit-write` execute a
  full contract round on a test post — stale hash refused, dry run reports
  without writing, commit creates exactly one revision and returns its id,
  replay answers with the recorded result, restore returns the previous hash.
- `tests/test_site_bridge.py` passes; the full suite is green.
- The peashup.com replica is untouched: the bridge exists at the site the
  generator owns, and a replica site that wants it copies one file — the
  sync's own rendering, no generator path inside it.
