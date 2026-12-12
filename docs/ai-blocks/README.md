# AI-block tooling — the round's documents

What the harness knows about machine-written Gutenberg content, in reading
order. Decisions live in `docs/adr/` (0046–0049); these files are the evidence
they were written from.

| file | what it answers |
|---|---|
| `01-ai-engine-analysis.md` | how three production implementations write blocks: tool registration, path + hash + dry-run editing, validated generators, Markdown conversion, undo, approvals, and the editor insertion path. Ends with the pattern-to-task table the round was built from. |
| `02-markup-failure-modes.md` | the eight ways AI-written content fails on a real 7.1.5 install, each measured with `parse_blocks()`, `serialize_blocks()` and `do_blocks()`, plus the gate's proof runs. The fixtures under `tests/fixtures/ai-blocks/` are these bytes. |
| `03-roundtrip-gate.md` | `bin/harness roundtrip`: what drift means, why it is on demand and never a hook, and the recorded runs — 9 subjects clean on the theme, three catalogue cases reported precisely, one reported as silent. |
| `04-mcp-contract.md` | the editing contract: convert never paste, read with a hash, write by block, refuse on drift, prove with the gates; and the three write paths (MCP, WP-CLI, editor). |
| `05-optional-gates.md` | the three heavier checks — `block-runner`, `wp-blockmarkup-mcp`, a Playwright recovery-notice test — specified with trigger, cost and placement, wired nowhere; and the Theme Check airgap proof. |
| `06-qa-review.md` | the QA pass over this round: the seven defects it found and fixed, with tests and recorded runs. |
| `07-design-slice.md` | `bin/harness slice` (the mockup pre-cut into the correspondence table the plan column fills) and `bin/harness visual` (the screenshot pair against a baseline): preparation and pixel verification, on demand, never hooks. |
| `08-page-weight.md` | `bin/harness perf`: the delivery half of the page budget — html, inline css against the ~40 KB line, linked stylesheets fetched and weighed, script count; a report, never a failure. |
| `09-hostile-audit.md` | the third pass's hostile audit: the severity-ranked findings over everything the round built, the live probes (REST, plugin shape, markdown edges, the dead URL), the one retraction, and the fixes' record. |
| `10-gp-ai-analysis.md` | how GeneratePress AI works, from the plugin source and a licensed live probe: the Abilities-based transport, the discoverable contract (ai-status, recipes, context graph), the typed blueprint → `serialize_block()` pipeline, staged patch editing with content hashes, the design-token and Global Style bridges, the executable-construct blocklist, and the patterns this harness adopts (or refuses) with their task numbers. |
| `../AUDIT-GRILLING-2026-12-12.md` | the round's decision record: the grilling questions that fixed the sync arbitration (4 terms), the CSS layers, the pipeline order, the spec-first bridge and the draft-first rule, each with its settled answer — the analysis above is the evidence, this is the decisions. |
| `qa-review.md` | the adversarial review: eleven areas verdict-ed with repro commands, plus the two low findings it fixed. |

## The two gates, on one line each

```bash
bin/harness markup [<files…>]      # structure: JSON attributes, delimiters, className, freeform, Markdown, PHP in a delimiter
bin/harness roundtrip [<files…>]   # WordPress: does the content survive parse -> serialize, byte for byte?
```

`markup` runs at commit and push in every project that carries markup files —
a plugin that registers patterns included — and costs about 1.5 s over the
tree. `roundtrip` runs when a person asks, because it needs WordPress and a
database. Neither replaces the other: five of the eight catalogue failures are
invisible to a round trip, and the round trip is the only check for the three
that lose content silently.

## The skills a project carries

`ai-block-integration` (the contract, as procedure), `gutenberg-content` (the
serialization grammar and the per-block traps), and the three block-work
distillates: `wp-block-development`, `wp-block-themes`, `wp-abilities-api`.
