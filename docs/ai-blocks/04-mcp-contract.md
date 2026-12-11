# 04 — The editing contract for AI-written block content

This is the boundary the harness enforces for machine-written content, and the
rules an agent follows so the gates rarely have anything to say. It is written
from the measured failure catalogue (`02-markup-failure-modes.md`), the pair of
gates that read it (`ADR 0046`, `ADR 0047`), and the shape three production
implementations converged on (`01-ai-engine-analysis.md`).

## The contract, in five lines

1. **No raw markup into `post_content`.** A model writes Markdown, HTML or a
   block spec; a function converts it. A paste is a guess.
2. **Read before writing.** Outline plus content hash. A write without both is
   an overwrite waiting to happen.
3. **Write by block, atomically.** Paths from the read, all operations or none,
   a dry run first, a revision per save.
4. **Refuse on drift.** The hash moved → the page changed → re-read, never
   force.
5. **Prove it.** `bin/harness markup` and `bin/harness roundtrip` exit 0, and the
   page opens in the editor without a recovery notice.

## What each rule is defending against

| rule | the failure it prevents | measured in |
|---|---|---|
| convert, never paste | Markdown stored as one Classic block, characters visible on the front end | f7 |
| attributes as a JSON object | attributes silently dropped on the next write | f1 |
| `className` reflected in the markup | class missing on the front end, invalid block in the editor | f2 |
| no `width`/`height` on `<img>` in `wp:image` | invalid block the first time someone opens the post | f3 |
| no freeform HTML between blocks | a Classic block no block tool can see | f4 |
| no PHP inside a delimiter | inert in the database, *executed* in a pattern file | f8 |
| balanced delimiters | the parser rewrites the content silently | f6 |
| hash, dry run, one revision | an assistant's edit overwriting a human's, with no way back | — |

## The three write paths, and what each is for

### 1. MCP servers (block-level)

The reference shape, read from three implementations: a read returns an outline
(paths, types, a text excerpt, a **content hash**); a write takes the paths, the
hash, a `dry_run` flag and an ordered operation list, and saves nothing if one
operation fails. ai-engine's `wp_get_blocks` / `wp_edit_blocks` are the clearest
example: `"2.1"` is a path, `if_hash` is the conflict guard, and the answer to a
`dry_run` is the post-edit outline. spokospace adds `expected_hash` on every
write and a `revision_id` in every answer.

When a project has an MCP server, **use its block tools, not its raw-content
tools**. `wp_update_post` with a full `post_content` re-serializes everything
the model did not intend to touch: five of the eight catalogue failures are
invisible to a round trip, and all of them are visible to a block-level edit.

### 2. WP-CLI, for a person at a terminal

```bash
bin/harness exec wp post get <id> --field=post_content   # read what is stored
bin/harness exec wp post update <id> content.html          # write a converted file
bin/harness roundtrip <id>                                  # did anything drift?
```

`wp post block *` is advertised in the WP-CLI documentation and is **not**
registered in 2.12; it lives in the `wp-cli/block-command` package, whose
short-id install is unreliable. `wp eval-file` is always present and is what the
harness's own gate uses.

### 3. The editor, for a human

Insert parsed block objects, never a string: `wp.blocks.rawHandler( { HTML } )`
then `wp.data.dispatch( 'core/block-editor' ).insertBlocks( blocks )` — the path
ai-engine's editor Copilot takes, and the reason its insertions never produce a
recovery notice. A raw paste skips `save()` validation entirely.

## What a project gets, and what it does not

**Gets:** `bin/check-block-markup.php` (structural scan, wired into
`pre-commit` and `pre-push` for the `theme-block` shape),
`bin/check-block-roundtrip.php` (on demand, never a hook), the two skills
(`gutenberg-content`, `ai-block-integration`) and `wp-block-development` /
`wp-block-themes` / `wp-abilities-api` for the work around them.

**Does not get:** an MCP server or a converter *in the project*. The site has
both halves the contract needs: the site bridge (ADR 0055) registers the
read/validate/write/restore abilities on the WordPress Abilities API, so the
five lines above are executable — `harness/read-post-structure` returns the
hash, `harness/commit-write` refuses it when stale, dry-runs it, verifies one
revision, and replays by `operation_id`; the MCP Adapter plugin is the
transport that lets an MCP client discover the public half, and `doctor`
reports whether it is there. Server-side conversion, where a project needs
it, stays that project's own code — the harness gates what it produces. The
Node toolchain sentence is retired: the `validate` gate (ADR 0054) runs on
`@wordpress/scripts`' own transitive jsdom and the installed site's dist
scripts, and `05-optional-gates.md` records the two heavier options that are
still off.

**What the REST surface actually carries** (measured live on WordPress 7.2,
ADR 0060): the `wp-abilities/v1` namespace lists and serves the **public**
abilities only — an anonymous list is a 401, an authenticated list (an
application password) shows the four public bridge abilities and hides the
private four, and `GET …/abilities/<name>/run` executes a public ability
that takes no input. Two facts bound what REST is for: abilities that take
an input object cannot run through the GET route (core keeps the query
parameter as a raw string, and the run refuses it), and `public => false`
means no REST route at all — `harness/commit-write` answers 404 there, not
403. The write half is reached through the registry paths: the MCP Adapter
(STDIO, an authenticated user), `wp ability run` on WP-CLI 3, or `wp eval`
where the container's WP-CLI is still 2.12 — which is what the live proofs
use. An agent that hits 404 on a write ability has not found a missing
ability; it has found the exposure model working.

## Writing a pattern: the shortest correct loop

```bash
# 1. write Markdown or HTML in a scratch file, not in the pattern
# 2. convert with the project's own converter (a PHP function, or the MCP
#    server's block tool): core has no server-side Markdown -> blocks API, and
#    re-serializing a string proves nothing
# 3. gate it
bin/harness markup patterns/<name>.php
bin/harness roundtrip patterns/<name>.php
# 4. look at it in the editor, then commit
```

The scaffold's own patterns are the reference: a PHP prologue, one block per
section, presets only, `__()` on every string, one blank line between siblings,
the parent's HTML glued to its first child.

## The skills, and why they are distillates

Four third-party skills entered the fleet through the quarantine pipeline:
`wp-block-development`, `wp-block-themes` and `wp-abilities-api` (WordPress's
own `agent-skills`) and `gutenberg-content` (ross-mulcahy's authoring skill,
whose upstream `block-reference.json` is 115 KB of per-block recipes). Each was
fetched into `vendor/skills-cache/` with its sha256 and provenance, scanned
deterministically, distilled into house voice, and promoted — the frontmatter
keeps the upstream URL, the digest and the fetch date, so a reader can see what
was read and when.

**Nothing was copied verbatim, and the upstream scripts are not vendored.** The
WordPress skills call `node skills/wp-project-triage/scripts/*.mjs` and read
`references/*.md` beside them; neither exists in a project of this fleet. What
survives is the part that is true here: the toolchain the project already
declares, the gates it already carries, and the commands `bin/harness` answers.

## Why this is a document and a skill, not a hook

A hook sees files. These rules are about a decision made before a file exists,
and the agent making it is the only thing present at that moment. The hook
catches what leaks through — `bin/harness markup` at commit, the round-trip on
demand — and the skill (`ai-block-integration`) is what an agent reads first.
Both exist because either alone is a half-measure: a gate without a contract is
a wall with no door, and a contract without a gate is advice.
