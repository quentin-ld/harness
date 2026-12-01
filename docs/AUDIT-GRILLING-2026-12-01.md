# Grilling record — harness audit, 2026-12-01

Round-by-round record of the owner interview that followed the three audit
passes over `_harness` (state/structure, code/adversarial/security,
contract-vs-reality). Each question, the answer, the decision it settled.
Chat answers are the source; this file is where a later reader finds them.

## Q1 · Authoritative checkouts

**Question.** Which dev checkouts are "the repository the owner pushes", to
declare in `rollout.toml [checkouts]`?

**Answer.** Declare the four, keep dual sync: `zenpress`,
`peashup-ai-product-manager`, `peashup-theme` (and `holdmywp-theme` when its
checkout directory can be named after the slug — its live checkout is
`holdmywp.com/wp-content/themes/holdmywp`, whose directory name is not the
slug, and `resolve_checkouts` refuses a declared path whose directory name is
not the slug).

**Settled.** `[checkouts]` gains the entries whose directory name equals the
slug; the bare `sync` keeps writing the site-root copies; `sync --project X`
resolves to the declared checkout.

## Q2 · The hand-edited `docs` exclusion in updatronix's `bin/harness`

**Question.** The dev checkout of updatronix carries a hand-added `docs` in
the `pcp` `--exclude-directories` list of a generated file. Real need or
artifact?

**Answer.** Real need, ported to the source: the exclusion becomes a
project-level declaration (`.harness/pcp-exclude`), rendered into the runtime
through a fact, instead of a hand edit of an `owned` file.

**Settled.** The template reads `{{PROJECT_PCP_EXCLUDE_DIRS}}`; updatronix
declares `docs` in `.harness/pcp-exclude`; the hand edit is reverted by the
next sync.

## Q3 · The three generator fixes

**Question.** The skills-fetch path traversal, `--check --only` being ignored,
and the nginx `/harness/` 404 living outside `sources/`: fix now, one commit
each, with tests?

**Answer.** Yes, one commit each, tests before sources.

**Settled.** Three commits in this repository, each with its regression test.

## Q4 · Pending sync in the site copies of updatronix / updatronix-pro

**Question.** 17 generated files are modified but uncommitted in each site
copy. Commit now?

**Answer.** Yes, commit.

**Settled.** `chore(harness): sync generated output` in each site-copy repo,
after verifying every dirty path is a manifest-owned destination.

## Q5 · Housekeeping retention

**Question.** Retention for `.reasonix/tasks/` (586 entries at the site root)
and the three test DDEV sites (`updatronix-test`, `updatronix-test2`,
`updatronix-ms`)?

**Answer.** 30-day retention on task entries; delete the three test sites.

**Settled.** One-time prune of `.reasonix/tasks/*` older than 30 days; `ddev
delete` of the three named sites. Automating the retention inside the harness
is a follow-up, not part of this round.
