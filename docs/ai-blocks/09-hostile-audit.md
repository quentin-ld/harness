# The hostile audit — third pass, 2026-12-12

The audit that followed the two build passes: every artifact ADRs
0053–0059 shipped, read in full, plus the surfaces never exercised, probed
live. Severity-ranked findings; the decisions and fixes live in ADR 0060 —
this file is the record the audit owes.

## Summary

The read path and the gates are sound and proven at every layer — REST
discovery, exposure model, plugin-shape degradation, skill sync all
verified working. The worst thing found: **the harness's own scaffold
shipped markup its own validity oracle rejects** — every theme generated
from it opened with recovery notices while every earlier gate stayed green.
Two HIGH findings (an unbounded public parser, a crash on a dead URL) and
three MEDIUM ones (real-editor lists lost in the markdown view, a replay
record that could go missing, an overstated REST claim) were all fixed in
the same pass. One finding retracted after a live probe.

## Findings

| # | Severity | Surface | Location | Problem (quoted where it bites) | Status |
|---|---|---|---|---|---|
| 1 | CRITICAL | code | `sources/scaffold/**` (7 files) | Group openers declared `style.spacing.padding` / `style.color` in JSON the wrapper HTML never carried; buttons declared `backgroundColor`/`textColor` without the conditional classes. Live: the pilot theme measured **9 subjects, 9 invalid**; oracle expected e.g. `class="wp-block-group has-text-color has-background" style="color:var(--wp--preset--color--background);background-color:var(--wp--preset--color--primary);padding-top:var(--wp--preset--spacing--70)…"` | fixed + test |
| 2 | HIGH | API/DoS | `harness/validate-markup` (public ability) | Parsed unbounded markup without a session — the 1 MB bound went to the write path only | fixed |
| 3 | HIGH | code/UX | `bin__visual-check.mjs` capture loop | An unreachable URL threw out of `page.goto` → unhandled rejection → stack dump; contract says skip-with-a-sentence. Live-reproduced | fixed |
| 4 | MEDIUM | code | `harness_bridge_block_to_markdown`, `core/list` | Real-editor lists (wp:list-item innerBlocks) have nearly-empty innerHTML → regex no match → return before walking children → whole list rendered "(the content is empty)". Live-reproduced | fixed |
| 5 | MEDIUM | code | same, default case | `'' === $inner` never true (inner is always an array) → every leaf got a " (paragraph)" suffix | fixed |
| 6 | MEDIUM | code | `harness_bridge_commit_write` | Revision-count verdict returned after the write landed but before `_harness_bridge_last_operation` was recorded → a replay of the operation would write again instead of answering the recorded result | fixed |
| 7 | MEDIUM | docs | ADR 0055's REST sentence, `04-mcp-contract.md` | Measured: anonymous list 401; authenticated list = public abilities only; GET `/run` cannot carry input objects (core keeps the raw string); `public => false` → **no REST route** — commit-write answers 404, not 403. The write half needs the registry paths (MCP Adapter, `wp ability run`, wp eval) | documented |
| 8 | LOW | code | `visual-check.mjs` slugFor | `https://x/` and `https://x` both slugged to `x` (trailing dash trimmed) → baselines overwrote each other | fixed |
| 9 | LOW | code | `design-slice.php` path | `ltrim( $paths[0], './' )` corrupted `../x` paths → resolved the wrong directory (honest failure, misleading message) | fixed |
| 10 | INFO | code | `harness_bridge_environment` | The mcp-adapter probe guesses a class name and a plugin basename — a rename gives a false "not active" | recorded |
| 11 | INFO | core | `class-wp-rest-abilities-v1-run-controller.php` | GET `/run` + object inputs is unusable (sanitize_callback null keeps the query string raw). Not ours; don't build on it | documented |
| 12 | INFO | core | `class-wp-ability.php` | A permission_callback returning WP_Error is denied (`true !== $has_permissions`) with a doing-it_wrong notice — verified, our usage safe | recorded |
| — | RETRACTED | code | markdown default case | "Container blocks duplicate their children's text" — false: the parser keeps child HTML out of `innerHTML`; live probe showed no duplication | retracted |

## Verified working (live probes)

- **REST**: namespace present; anonymous list 401; authenticated list (application password) = the 4 public bridge abilities + 6 core, private four invisible; `GET …/harness/get-environment/run` executes.
- **Exposure model at the REST layer**: private abilities absent, not hidden-but-runnable.
- **Plugin shape** (updatronix): `validate` reports "0 subject(s)" honestly; `slice` misuse and `perf` without URLs are clean sentences; doctor full.
- **Skill sync**: 25 skills present in both themes' `.agents/skills/`.
- **Audit hygiene**: 6 application passwords revoked, probe post deleted — the site as found.

## Missed opportunities (scope signals, not apologies)

- No probe of the MCP Adapter transport end-to-end (the plugin is not active on the sites; the doctor reports it, and the STDIO path needs an owner decision to enable).
- The CWV budgets (05-optional-gates) remain specification; a `--cwv` report on the visual gate's captures is the natural next round.
- The themes' own invalid subjects (pilot: 9, peashup: 3) are recorded here with exact causes but are project work, not harness work.
