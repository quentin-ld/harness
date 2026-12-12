# ADR 0070 — creation is draft-first: the agent writes, the person publishes

Status: accepted
Relates to: `sources/site/mu-plugins/harness-bridge.php` (`harness_bridge_create_draft`, the `harness/create-draft` ability); `sources/skills/ai-block-integration/SKILL.md`; `tests/test_site_bridge.py`; the 2026-12-12 grilling record (Q8, T-14); GP AI's publish-pending pattern (`docs/ai-blocks/10-gp-ai-analysis.md`)

## Context

The bridge had a write contract for an existing post (hash, dry run, one
revision, idempotent replay) and no creation at all. The grilling settled
Q8 before this round: "harness/commit-write (and any future
content-creation ability) creates new posts as drafts pending human
publication, with an explicit opt-out for the replayable, journaled
migrations." GP AI shows the same pattern — a generation lands pending
human review, because an agent's idea of finished and a person's are not
the same fact.

## Decision

A new ability, `harness/create-draft`: `title`, `markup`,
`operation_id`, and `publish` (default **false**). The created post is a
**draft**; `publish` is the explicit opt-out the journaled migrations
pass — they replay from a reviewed log, and their live result is the
record. The report names the status, so a read of the log can tell a
draft from a publication.

Replay is a no-op against a ledger, not a second post: creation has no
post to hang meta on, so the operation ledger is an option
(`harness_bridge_creates`) keyed by `operation_id`, and a retried
operation answers with the post it created, `replayed` on the report.
The markup bound (413 above `HARNESS_BRIDGE_MAX_MARKUP`) is the same as
the write contract; the permission question is the same `harness_bridge_can('edit', ...)` — one place, one target.

## Consequences

- Content integration through the bridge lands drafts; a person's
  publish click is the act that makes it live — the agent never spends
  the site's readers' trust.
- The migrations keep their shape: they pass `publish` and are replayed
  from their log, which is the reviewed artifact the rule trusts.
- The skill teaches the rule where it teaches the contract, so the next
  integration reads draft-first rather than discovering it by review.
