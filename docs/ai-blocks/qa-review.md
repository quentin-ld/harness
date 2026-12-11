# Adversarial QA review — the AI-blocks upgrade

Hostile read-only pass over the round's work, done from a session that did not
write it. Verdicts are CONFIRM (the claim holds, with the repro) or REFUTE (it
does not), per area. Findings are severity-ranked; only confirmed defects were
fixed afterwards, one commit each, and they are listed at the end.

Repro commands assume `cd ~/_DDEV/_harness/harness` unless another directory is
named. `T` = `wp-content/themes/validation-block` under the harness site.

## Verdict table

| # | area | verdict | key repro |
|---|---|---|---|
| 1 | test tautologies | **CONFIRM** | in-memory mutations M1–M4 below all trip their test; fixture sensitivity per rule below |
| 2 | the two corrections (knobs, hook dedup) | **CONFIRM** | `HARNESS_THEME_CHECK=proof-marker-123 bin/harness exec sh -c 'echo $HARNESS_THEME_CHECK'` → `proof-marker-123` inside DDEV; `for dir in` lines in all four rendered hooks have no duplicate |
| 3 | markup gate correctness | **CONFIRM** | f0–f8 each produce exactly their documented rule; the theme tree is clean; edge cases below |
| 4 | roundtrip gate | **CONFIRM** | exit 0 clean / 1 drift / 1 missing; empty and classic posts behave; no `strict_types`; 9 subjects, 0 drift on the theme |
| 5 | hook budget and wiring | **CONFIRM** | pre-commit 4.3 s with all four kinds staged; `styles/*.json` proven by an `invalid-json` failure; README-only commit skips the scan |
| 6 | fleet consistency | **CONFIRM** with F2 | `sync --check` clean bare and named; doctor 4/0/9; MANIFEST rows present; provenance present, license missing (F2) |
| 7 | scratch hygiene, secrets, leak test | **CONFIRM** | clones in `~/_DDEV/_scratch`, outside every repo; 24-commit diff has no secrets; `test_no_generator_leak` green; the one host path is ADR 0039's dated proof line (O2) |
| 8 | determinism | **CONFIRM** | two scaffolds of the same slug are byte-identical (25 files); the suite ran twice, 972 OK both |
| 9 | docs truthfulness | **CONFIRM** with F1 | rule names, exit codes, ADR numbers and skill names all match the code; README index misses `06-qa-review.md` (F1) |
| 10 | close-out decisions | **CONFIRM** | all four applied: scan runs for every shape that carries markup files; `styles/*.json` shape-only; `block-reference.json` documented as an opt-in mirror; `wp-block-themes` naming note in ADR 0048 |
| 11 | push state | **CONFIRM** | all five repos: local HEAD == remote HEAD, 0 ahead, clean trees, plain `git push` only |

## 1. Test tautologies — CONFIRM

Every new or changed test was mutated in memory (no repo edit) and the test's
own logic re-run against the mutated text:

| mutation | result |
|---|---|
| M1: drop `HARNESS_THEME_CHECK` from the forward loop | knob test reports `['HARNESS_THEME_CHECK']` (original reports `[]`) |
| M2: pad the forward loop so the extraction spans >400 bytes | the one-statement guard reads 620, must be <400 → fails |
| M3: re-add the `PROJECT_SHAPE` guard inside `cmd_markup` | scope test finds `PROJECT_SHAPE` in the body → fails |
| M4: hooks | none of `pre-commit`/`pre-push`/`pre-release` mentions `roundtrip` (the placement test's assertion holds; adding one would fail it) |

Fixture sensitivity (each fixture's documented rule fires on the broken bytes
and not on the fixed bytes — checked by rule name, not just exit code):

```
f1 broken rules={invalid-block-attributes} fixed rules={}            SENSITIVE
f2 broken rules={classname-not-reflected, parent-html-not-glued}
   fixed  rules={parent-html-not-glued}                              SENSITIVE
f3 broken={image-dimensions-in-markup} fixed={}                     SENSITIVE
f4 broken={freeform-html} fixed={}                                   SENSITIVE
f6 broken={unbalanced-delimiters, freeform-html} fixed={freeform-html} SENSITIVE
f8 broken={php-in-delimiter} fixed={}                              SENSITIVE
f5 → warning only, exit 0, rule name present
f7 → rc=1, markdown-instead-of-blocks present
f0-canonical.html, f0-variation.json → clean, rc=0
```

## 2. The two corrections — CONFIRM

- Forward list (`sources/common/runtime/bin__harness:198-199`) contains both
  knobs; the reads are at `:723` and `:4160`. Proven inside the container:
  `HARNESS_THEME_CHECK=proof-marker-123 …` prints `proof-marker-123`,
  `HARNESS_PHP_MATRIX="9.9 8.8" …` prints `9.9 8.8`.
- Rendered hooks, all four projects: `for dir in assets/src; do` (plugins),
  `for dir in assets/css assets/blocks .config/stylelint; do` (theme). No
  duplicated directory. (A `grep -c "assets/src assets/src"` hits the hook's own
  explanatory comment, not the rendered line.)

## 3. Markup gate — CONFIRM

Theme tree: `bin/harness markup` in `T` → `canonical block markup: clean.`, exit 0.

Edge cases, run against the checker directly:

| input | verdict | correct? |
|---|---|---|
| empty file | clean, 0 | yes |
| plain text, zero blocks | `freeform-html`, exit 1 | yes |
| `<!-- wp:spacer /-->` self-closing | clean | yes |
| `<!-- wp:core/paragraph -->…<!-- /wp:core/paragraph -->` | clean (explicit core namespace accepted) | yes, lenient by design |
| `<!-- wp:acme/widget -->…` | `unknown-block-namespace` warning, exit 0 | yes |
| `wp:query` with `className` missing from its `<div>` | `classname-not-reflected`, exit 1 | yes — query has save markup, so the class must be there |
| `<?php echo … ?>` inside block markup | clean | yes — patterns are PHP |
| `wp:paragraph {"className":"is-x"}` with a bare `<p>` | `classname-not-reflected`, exit 1 | yes — verified against `wp/7.0`'s `paragraph/save.js`: the custom className attribute is emitted on the saved `<p>`, so a bare `<p>` is invalid |
| same with `<p class="is-x">` | clean | yes |

## 4. Roundtrip gate — CONFIRM

```
bin/harness roundtrip                     # T: 9 subjects, 0 drift, exit 0
bin/harness roundtrip f1… f8…            # 3 with drift, exit 1
bin/harness roundtrip 999999              # unknown post: "no such post", exit 1
bin/harness roundtrip nope.php            # missing file: "no such file", exit 1
post with empty content                    # 0 blocks, identical, exit 0
post with classic HTML only                # freeform note on stderr, identical, exit 0
```

`declare( strict_types=1 )` is absent from
`sources/common/runtime/bin__check-block-roundtrip.php` (the reason is a comment
at lines 35-37); the gate runs under `wp eval-file`.

## 5. Hook budget and wiring — CONFIRM

- Staged `styles/button-pill.json` + `templates/index.html` + `patterns/hero.php`
  + `parts/header.html` + `README.md`, then `.githooks/pre-commit`:
  **4.3 s**, scan ran and reported clean — under the 10 s target.
- Corrupting `styles/button-pill.json` and staging only it: the scan reports
  `[invalid-json] Syntax error` and the commit fails in 2 s — so
  `styles/*.json` is really in the staged selection.
- Staging only `README.md`: the markup step does not run at all (grep count 0) —
  the skip is silent and graceful.

## 6. Fleet consistency — CONFIRM (one finding, F2)

`sync --check` in sync bare and with the four named checkouts; `doctor` reads
`4 adopted, 0 deferred, 9 retired` with the three plugin replicas explained
(see O3). MANIFEST §2 has rows for `bin/check-block-markup.php` (all),
`bin/check-block-roundtrip.php` (all), `bin/check-contrast.php`,
`.stylelintrc.json`, `.config/stylelint/nesting.css`. No upstream file is
vendored (`sources/` holds no file over 50 KB; `vendor/skills-cache/` is
gitignored, line 12 of `.gitignore`).

## 7. Scratch hygiene and secrets — CONFIRM

Clones live in `~/_DDEV/_scratch/` (ai-engine, block-mcp, gba,
wordpress-content-mcp, wp-agent-skills), which is not inside any git repository
(`git rev-parse` there fails). The 24 commits of the round contain no token,
key or credential pattern, and no `/home/…` path except one line inside
ADR 0039's dated proof output (O2). `tests.test_no_generator_leak` is green,
so rendered code still cannot name the generator or an ADR.

## 8. Determinism — CONFIRM

```
harness --site /tmp/det-a scaffold det-proof --preset default
h harness --site /tmp/det-b scaffold det-proof --preset default
diff -r …/det-proof …/det-proof        → BYTE-IDENTICAL, 25 files
python3 tools/run-tests.py  → 972 OK     (twice, same result)
```

## 9. Docs truthfulness — CONFIRM (one finding, F1)

Rule names in the code match ADR 0046's table and the scanner's report;
exit codes in `03` match the measured ones; ADRs 0046–0049 exist; the skill is
`wp-block-themes` (the `wp-block-theming` mention appears only in ADR 0048's
naming note, as intended); proof outputs in 02/03/06 are the recorded ones.

## 10. Close-out decisions — CONFIRM

All four are applied in code and docs (see the verdict table); none is pending.

## 11. Push state — CONFIRM

| repo | local HEAD | remote HEAD | ahead |
|---|---|---|---|
| harness | 2d1fdcf… | 2d1fdcf… | 0 |
| updatronix | dc8c39c… | dc8c39c… | 0 |
| updatronix-pro | 39907d8… | 39907d8… | 0 |
| zenpress | a65a65f… | a65a65f… | 0 |
| validation-block | 856102b… | 856102b… | 0 |

All pushes were plain `git push` (no `--force`), verified by reflog-free
`ls-remote` equality. Working trees are clean everywhere.

## Findings

| id | severity | finding | repro |
|---|---|---|---|
| F1 | low (doc) | `docs/ai-blocks/README.md` indexes 01–05 but not `06-qa-review.md`, added after the index was written | `ls docs/ai-blocks/` vs the README table |
| F2 | low (doc) | each distillate's `source:` block records provenance (URL, sha256, fetched) but not the upstream **license**; it lives only in `01-ai-engine-analysis.md` | `sed -n '1,9p' sources/skills/wp-block-themes/SKILL.md` — no license line |

Observations, not defects:

- O1: ADR 0046's proof says "18 tests" where `test_block_markup.py` now has 20.
  ADR proofs are dated moments, so this is history, not a stale claim about the
  system; DESIGN.md carries the current facts.
- O2: ADR 0039's proof output contains `/home/quentin/_DDEV/_harness`. It is a
  dated command transcript inside an ADR, not rendered code; the leak test
  that guards rendered code passes. Pre-dates this round.
- O3: `doctor` labels the three plugin replicas `DIVERGED` after the push. The
  label means "this checkout's HEAD differs from the authoritative copy's", and
  the site copies sit at the pre-push commit with the newer files uncommitted —
  which is the bare-sync working-copy state, not a conflict. It is a REPORT
  check and says so in its own sentence.
- O4: `02-markup-failure-modes.md` describes the rules semantically; the exact
  rule names a finding prints are in ADR 0046's table and in the scanner's
  report. Acceptable, noted so a reader is not surprised.

## Fixes applied after this review (Phase 2)

- F1: README index now lists `06-qa-review.md`.
- F2: each distillate's `source:` block now carries the upstream license line
  (GPL-2.0-or-later for the three WordPress skills, MIT for `gutenberg-content`),
  verified against the upstream `LICENSE` files in the scratch clones.
