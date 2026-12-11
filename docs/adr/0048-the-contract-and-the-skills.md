# ADR 0048 — the editing contract, and how third-party skills enter the fleet

Status: accepted
Relates to: DESIGN.md sections 0, 4 and 7; `sources/skills/ai-block-integration/SKILL.md`; `sources/skills/{wp-block-development,wp-block-themes,wp-abilities-api,gutenberg-content}/SKILL.md`; `docs/ai-blocks/04-mcp-contract.md`; `harness/skills.py`; ADR 0005, ADR 0020, ADR 0046, ADR 0047

## Context

Two decisions meet in this ADR, and they are one subject: how an agent is
supposed to write block content, and where the guidance it reads comes from.

The first half is measured. `docs/ai-blocks/02-markup-failure-modes.md` records
eight ways AI-written content fails on a real 7.1.5 install, six of which parse
cleanly and five of which round-trip byte-identically. Gates catch what leaks
through; they cannot stop a model from writing a whole page of Markdown into
`post_content` in the first place, because by the time a file exists the
decision is made. What an agent needs is a contract it reads *before* writing,
and the shape of that contract is visible in three production implementations
(`01-ai-engine-analysis.md`): convert rather than paste, address blocks by path,
carry a content hash, dry-run, one revision per save, insert parsed block
objects in the editor rather than a string.

The second half is the skill pipeline. Four upstream skills are directly
useful — WordPress's own `wp-block-development`, `wp-block-themes` and
`wp-abilities-api`, and ross-mulcahy's `gutenberg-content` — and DESIGN section 7
says third-party skills never land directly: they quarantine, they are scanned,
they arrive as distillates with provenance. That pipeline already exists
(`harness skills fetch|scan|distil|promote`) and was built for skills.sh
packages; these four live in GitHub repositories.

## Decision

**The contract is written once, as a document and as a fleet skill; the four
upstream skills enter through the existing pipeline, as distillates, with their
provenance in the frontmatter.**

### 1. The contract

`docs/ai-blocks/04-mcp-contract.md` states the five rules — no raw markup into
`post_content`, read before writing, write by block atomically, refuse on drift,
prove with the gates — and maps each rule to the failure it prevents. It is the
argument; `sources/skills/ai-block-integration/SKILL.md` is the operating
procedure an agent reads in a project, with the exact commands
(`bin/harness markup`, `bin/harness roundtrip`, `bin/harness verify`).

The skill is a **fleet skill**, authored here and synced into every project,
because the rule is about the content a model writes to any project of this
fleet, theme-block or not: a plugin's dev site takes post content too. The
structural gate stays shape-scoped (ADR 0046); the contract does not.

### 2. The pipeline, for GitHub-hosted skills

`harness skills fetch owner/repo/skill` already resolves a GitHub repository
through the tree API and requires a direct `SKILL.md` URL, so the four fetched
without a change to the tool:
`WordPress/agent-skills/{wp-block-development,wp-block-themes,wp-abilities-api}`
and `ross-mulcahy/gutenberg-block-authoring-skill/gutenberg-content`. Each went
through the four steps, in order: **fetch** (quarantined under
`vendor/skills-cache/` with its sha256, ref, path and fetch date recorded in the
index), **scan** (zero findings on all four, deterministic rules), **distil**
(a brief in `distilled/`, the TODO worksheet), **promote** (refuses an unresolved
`TODO(` and re-runs the scan on the text being installed).

**The distillate is rewritten, not trimmed.** The upstream skills call
`node skills/*/scripts/*.mjs` and read `references/*.md` beside them; neither
exists in a project of this fleet, and vendoring them would add a Node toolchain
the fleet does not have (DESIGN 6). What survives is the part that is true
here — `apiVersion: 3`, metadata registration, attribute sources, the
serialization grammar, the recovery cause table — and what is dropped is the
tooling, the site-triage scripts, the 115 KB block reference, and the WordPress
VIP constraints. Each distillate keeps the upstream URL, digest and date in its
frontmatter, so provenance is one line away from the advice.

### 3. What each skill owns

| skill | subject | when an agent loads it |
|---|---|---|
| `gutenberg-content` | the serialization grammar and the per-block traps | any hand-written or model-written markup: a pattern, a template, a page |
| `ai-block-integration` | the end-to-end workflow and its commands | before content is written by a model, and before it is called done |
| `wp-block-development` | a block's own code: `block.json`, attributes, deprecations | a plugin adds or changes a block |
| `wp-block-themes` | `theme.json`, templates, parts, variations | a theme's design or structure changes |
| `wp-abilities-api` | registering abilities and their permissions | a plugin must expose a capability to clients |

The boundaries are stated in each description, because two skills that both
claim "block work" make routing ambiguous — and that is a checkable property,
not a stylistic one (`tests/test_skilldoc.py` fails on two skills claiming the
same trigger sentence).

## Note on naming (2026-12)

The round's brief named three WordPress skills, one of them
`wp-block-theming`. **That skill does not exist upstream.** The repository's
tree carries `wp-block-themes`, whose subject is `theme.json`, templates, parts,
patterns and style variations — the same subject, under the name its authors
gave it. The distilled skill is therefore `wp-block-themes`, and a project that
searches for `wp-block-theming` finds nothing on purpose: inventing an alias
would make one skill answer to two names in two places.

The other two landed as named: `wp-block-development` and `wp-abilities-api`.
The fourth, `gutenberg-content`, keeps the upstream folder name of
ross-mulcahy's repository (`gutenberg-content/SKILL.md`), because the skill
identifier is its folder and renaming it would break the provenance line that
points at the URL it came from.

## Consequences

- `sources/skills/` grows from seventeen skills to twenty-two; every project and
  the site control plane receive five new skill folders on the next sync, and
  the counts in `docs/MANIFEST.md` and the site's `harness` skill move with them.
- The quarantine index gains four records; the distillates in `distilled/` are
  the worksheet, not the artifact — the artifact is `sources/skills/<name>/`.
- No new dependency, no new tool in a project: the skills carry commands the
  runtime already answers.
- The contract document is generator-side (a project cannot read this
  repository); the operative half is the skill, which a project does carry.

## Rejected alternatives

**Vendor the upstream skills verbatim, LICENSE beside them.** Cheapest, and it
breaks the one rule DESIGN 7 exists for: a third-party prompt is untrusted
input that would execute with the owner's permissions, and the pipeline's scan
is the only check between it and the fleet. It also imports a Node toolchain
and 115 KB of reference into projects that have neither. Provenance kept in the
frontmatter gives a reader the same traceability without the copy.

**One skill for everything block-related.** The four subjects have different
triggers, different files and different readers; a single "blocks" skill would
be loaded for a `theme.json` palette change and for a block deprecation alike,
and route everything to whichever half it got right.

**Put the contract in the generator docs only.** Then no project carries it, and
the agent that needs it is inside a project with no access to this repository
(section 0).

**A `pre-commit` check that a post was not written as Markdown.** The hook sees
files; a post is a database row. The round-trip gate and the skill are what is
actually reachable at the moment of writing.

## Proof

- The four distillates are promoted and pass the pipeline's own gates (zero scan
  findings, no unresolved `TODO(`), with upstream URL, digest and date in the
  frontmatter.
- `promote` re-runs the deterministic scan on the installed text, so a brief
  that passed `distil` and drifted afterwards is refused — the security rule is
  enforced at the one moment that matters.
- The contract's commands exist and were run in this round: `bin/harness markup`
  (clean in 1.5 s), `bin/harness roundtrip` (9 subjects, zero drift), both
  recorded in `docs/ai-blocks/02` and `03`.
- The suite is green at 968 tests, including the skill-document checks that keep
  two skills from claiming one trigger.
