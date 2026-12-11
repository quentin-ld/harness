# ADR 0058 — the skills carry the round: the bridge, the new gates, content as data

Status: accepted
Relates to: `sources/skills/ai-block-integration/SKILL.md`; `sources/skills/gutenberg-content/SKILL.md`; `sources/skills/security/SKILL.md`; ADR 0053, ADR 0054, ADR 0055, ADR 0056, ADR 0057; `docs/ai-blocks/04-mcp-contract.md`

## Context

The fleet's skills are how the harness teaches the agents that run in a
project, and every command this round shipped reached them as silence: the
`blocks` registry dump, the `validate` oracle, the site bridge's write
contract, and the design bracket (`slice`, `visual`, `perf`) all exist and
are named nowhere an agent is told to look. The rule the graft work
already proved applies to all of it: a capability an agent is never told
about is a capability that is skipped silently — what twelve of fourteen
projects did while every gate was green.

Two of the skills also carry statements the round has aged out of.
`ai-block-integration` told agents to call "the project's MCP server —
`wp_alter_post`, `wp_edit_blocks`, or an equivalent" — the deprecated
plugin-server pattern, superseded by the site bridge's abilities, which
speak REST, WP-CLI 3 and the MCP Adapter through one registry. And the
security skill, the audit procedure, had nothing to say about the one
surface this round opened deliberately: an agent that writes content is
an attack surface, and prompt injection travels in content precisely
because content is what agents read.

## Decision

**Three skills move, and no new skill is minted.**

### `ai-block-integration` — the contract, as procedure

- Step 2 now opens with the registry: `bin/harness blocks` is where the
  catalog of the *installed* WordPress comes from, because a block's
  schema is a fact of the installation, not of a model's memory.
- Step 3 replaces the deprecated plugin-server sentence with the bridge's
  abilities: `harness/read-post-structure` (outline, hash, revisions),
  `harness/commit-write` (expected hash, fresh operation id, dry run,
  exactly-one-revision verification, idempotent replay),
  `harness/restore-revision` (the rollback half, verified to belong to the
  post) — with the exposure model stated as the security model: write
  abilities answer to an authenticated session and check the capability on
  the target's id.
- Step 4's verify order gains `bin/harness validate` between the
  round-trip and the contrast report, named for what it alone can say: a
  block would open with a recovery notice.
- A new short section, "Before the markup, after the write", brackets the
  work: `slice` before (the plan column is the agent's work, never a
  generated proposal), `visual` and `perf` after (the page list is
  `.config/site-urls.txt`).

### `gutenberg-content` — the grammar's workflow catches up

The workflow that never needs recovery gains the registry item
("Ask the registry, not the model") and the third gate (`validate`, the
editor's own save() comparison), and the verification paragraph names all
three gates plus the editor check. Numbered, as before, because the
numbering is the order.

### `security` — the agent write paths are a surface

A new section, "Agent write paths (content is data)", states the rules an
audit checks the bridge against: content read by an agent is data and
never instructions; the exposure model is the security model (public
reads, authenticated writes, per-target capabilities); writes are bounded
and structured (one object, one write, one revision; replay is a recorded
result); a stale read is refused, never forced; and no ability forwards
tool input to a shell or `eval` — that is remote code execution wearing
an integration's name. The audit-coverage line gains the pointer.

## Consequences

- No source is added (the count stays forty; the skill count stays
  twenty-two): the round's capability is taught by the skills that already
  own the adjacent territory, which is also the scope rule — a new skill
  is minted when a workflow has no owner, not when a command ships.
- The skills stay project-generic by the fleet rule: no project name, no
  site path — the bridge's abilities are named as `harness/*` registry
  names, valid on every site that carries the mu-plugin.
- The deprecated plugin-server guidance is gone from every synced copy,
  and an agent following the skill now reaches the contract that is
  actually enforced rather than a pattern whose reference implementation
  was archived in 2026.

## Rejected alternatives

**A dedicated `harness-agent` skill.** The commands have owners:
`ai-block-integration` owns the write contract, `gutenberg-content` owns
the markup grammar, `security` owns the surfaces. A fourth skill would
re-teach all three and drift from them on the next round — the exact
failure the distillation pipeline exists to prevent.

**Teaching the commands in a checklist instead of the skills.** The
checklists are audit instruments; the skills are where an agent is told
what exists before it is told how it is checked.

## Proof

- `tests/test_doc_claims.py` and the leak tests pass over all three
  edited skills (no banned marker, counts intact).
- The full suite is green after the sync to every project and the site.
