# ADR 0060 — the third pass: the hostile audit, and what it found

Status: accepted
Relates to: `sources/scaffold/**`; `tests/test_scaffold_markup.py`; `sources/site/mu-plugins/harness-bridge.php`; `sources/common/runtime/bin__visual-check.mjs`; `sources/common/runtime/bin__design-slice.php`; `docs/ai-blocks/04-mcp-contract.md`; ADR 0040, ADR 0054, ADR 0055, ADR 0056, ADR 0059

## Context

The first pass implemented the research; the second verified nothing was
forgotten. The third is a hostile audit of what both passes built — every
artifact read, and the surfaces never exercised probed live: the abilities
REST API, the plugin project shape, the markdown view's edges, the visual
command's failure path, and — the probe that found the round's worst
defect — the validity oracle run over the harness's own scaffold.

The audit's full findings are recorded in
`docs/ai-blocks/09-hostile-audit.md`; this ADR holds the decisions.

## The findings that mattered

**CRITICAL — the scaffold shipped markup its own oracle rejects.** Seven
source files (`sources/scaffold/parts/{header,footer}.html` and
`patterns/{header,footer,hero,cta,reassurance}.php`) declared spacing
paddings and colours in the group attribute JSON that the wrapper HTML
never carried, and button colours without the conditional classes — the
rule `gutenberg-content` states ("attributes and HTML must agree") broken
by the source that generates new themes. Measured: the pilot theme built
from the scaffold opened **9 subjects, 9 invalid** under `validate`; the
same defect family sat in the real theme's three. Every gate before the
L4 oracle was green on all of them, which is the clearest demonstration
the oracle earned its place in the toolchain.

**HIGH — the public parser had no bound.** The one-megabyte payload bound
(ADR 0059) went to the write path; `harness/validate-markup` — public,
reachable without a session through any registry client — parsed
arbitrary-size markup.

**HIGH — one dead URL crashed the visual run.** An unreachable page threw
out of `capture()`, the process died with a stack dump, and the command's
own contract ("missing pieces are a skip with a sentence") was broken by
exactly the case it was written for.

**MEDIUM — the markdown view lost real-editor lists.** A `wp:list` parsed
with `wp:list-item` innerBlocks (what the editor actually emits) has an
nearly-empty `innerHTML`; the regex found nothing, the case returned
before walking the children, and a whole list answered "(the content is
empty)". Hand-written lists worked, which is why the live proof passed.
Related: the leaf/container distinction was dead code (`'' === $inner` is
never true — `$inner` is always an array), so every leaf carried a
" (paragraph)" suffix.

**MEDIUM — the replay record could be missing when the caller was told the
write failed.** The revision-count verdict returned after the write had
landed but before `_harness_bridge_last_operation` was recorded: a caller
replaying that operation would not get the recorded result, it would get
a second write. Narrow (it needs a concurrent writer on a local bridge),
but the failure mode is a caller believing a write failed that succeeded.

**MEDIUM (documentation) — the REST surface is narrower than ADR 0055's
sentence.** Measured live on WordPress 7.2: the anonymous list is a 401;
the authenticated list shows the four public abilities and hides the
private four; `GET …/run` executes a public ability without inputs; an
ability that takes an input object cannot run through GET (core keeps the
query parameter a raw string); and `public => false` means no REST route —
`harness/commit-write` answers **404**, not 403. An agent following the
contract doc needed these facts, and 04-mcp-contract now carries them.

Lower severities, fixed in the same pass: the visual slug collision
(`https://x/` and `https://x` both slugged to `x`, overwriting each
other's baselines) and the design-slice `ltrim` that corrupted `../`
paths. Retracted after a live probe: container-text duplication in the
markdown view (the parser keeps child HTML out of `innerHTML`); the audit
records the retraction. Two core behaviours verified rather than assumed:
a `permission_callback` returning `WP_Error` is denied by core
(`true !== $has_permissions`), and the audit's own residue was revoked
(six application passwords) and deleted (the probe post) — the
leaves-the-site-as-found rule, applied to the audit itself.

## Decision

- **The scaffold's wrappers now carry what their JSON declares**, in
  save()'s exact serialization — `color`, then `background-color`, then
  paddings top/right/bottom/left; `has-text-color`/`has-background` and the
  button's conditional classes where the attributes set them — and
  `tests/test_scaffold_markup.py` holds the agreement structurally on
  every commit: the style attribute must be save()'s serialization, the
  classes must follow the colours, and the preset references must keep
  their double dashes (a single dash is a silent style miss — the regex
  variable does not exist). The full save() comparison over the scaffold
  stays a live proof, recorded here: **7 subjects, 0 invalid** after the
  fix, from 9-invalid-before.
- **The bridge's parser bound is the write's bound**:
  `harness_bridge_markup_report()` answers an over-bound markup with an
  error row and parses nothing — the public validate ability inherits it.
- **The markdown view walks what the editor emits**: `core/list` renders
  its `wp:list-item` innerBlocks when they are there and falls back to the
  `<li>` regex for hand-written lists; leaves render their text alone and
  containers their `(tag)` marker alone.
- **The replay record is written the moment the write lands**, before any
  verdict: a caller told the revision count was wrong can still replay the
  operation and get the recorded result.
- **The visual command reports per URL**: a capture that throws is a line —
  "not captured (the error)" — and the run continues; the slug keeps its
  trailing dash because a trailing slash is identity, not noise.
- **`04-mcp-contract.md` carries the REST facts**, measured and dated, so
  the next agent that hits a 404 on a write ability reads the exposure
  model instead of questioning the bridge.

## The themes' side of the ledger

The scaffold fix reaches new themes only. The pilot theme's nine invalid
subjects and the real theme's three are project work, recorded in the
audit with their exact causes (the wrapper-class and style-attribute
serialization, the `--3xs` spacing slug, the button's conditional classes)
— the oracle that found them ships with the fix for the source of the
family.

## Proof

- `tests/test_scaffold_markup.py` (4 tests) — the agreement, the classes,
  the double dashes, and that the fixer touched wrappers only.
- The rendered validity oracle over the seven fixed scaffold sources:
  **0 invalid** (live, against the site's own block library).
- `tests/test_site_bridge.py`, `tests/test_visual_gate.py`,
  `tests/test_design_slice.py` pass; the full suite is green after the
  sync to every project and the site.
- Live probes recorded in `docs/ai-blocks/09-hostile-audit.md`: the REST
  list and run (public in, private hidden, writes 404), the nested-list
  and leaf cases before and after, the dead-URL line, the audit's own
  cleanup.
