# Text control — the register

The findings of one audit pass over the text the harness and its twelve projects
carry, produced by the method in `docs/TEXT-CONTROL.md`. **This register corrects
nothing.** Each item carries the command that produced its verdict, and the
correction round is `docs/TEXT-PROMPT.md`.

Run against the generator at `1eb2b93` on `main`, twelve projects under
`wp-content/`, `./bin/harness sync --check` → `in sync.`, `doctor --all` → `12
adopted, 0 deferred · rollout stage 5`.

---

## 0. How the audit ran

Sixteen read-only sub-agents (one per project, one for the generator's contract
documents, one for the round registers, one for `sources/**`, one for the site
control plane) read the text and proposed findings; then a key-command table was
executed against the live tree and every cross-cutting finding was re-run by hand.
Thirteen sub-agents returned usable findings; three gaps were covered by a
human-directed pass — `peashup-ai-product-manager` and `basecoat-gp` (an
unrecovered result) and `peashup-theme` (a hollow final answer) — so every project
was read. Every item below is a claim checked against the file or the command it
names.

## 1. How to read a line

```
**<id> · <DIM> · <SEV>** — <where> — CLAIM: … REALITY: … `evidence`
```

`DIM` is one of TRUTH, WRITING, FORM, DRIFT, POINTER, SEDIMENT (§5 of the control).
`SEV` is HIGH, MED or LOW. `(12×)` marks a template-carried finding: the same text
lands in every project, so the fix belongs in `sources/**` and it is counted once,
not twelve times. A verdict is `OPEN` (true, unfixed), `CLOSED` (already correct),
`HISTORY` (a dated record, left on purpose) or `QUESTION` (the owner's call).

## 2. What this round does not duplicate

The fleet already owns three mechanisms that check text, and the correction must
extend them rather than add a fourth:

- `tests/test_doc_claims.py` reads a number in prose back from the module it
  describes — the fleet count, `inspect.py`'s check count, `MANIFEST.md`'s source
  and skill counts, the counterfactual cap. It passes today.
- `harness/inspect.py` runs twenty-two declaration-vs-reality checks; `doctor`
  reports them.
- `sources/common/runtime/bin__check-prose-drift.php` reports a diff that changes
  comments and no code.

A finding that a *new* guard should hold is marked so in the corrected item, and the
guard goes next to these three.

---

## 3. G — the generator's own documents

**The `G` family is closed, rescoped, or recorded — see §11.**

The generator may name itself (ADR 0001, 0012), so a self-reference is not a defect.
Everything else is a claim about the world, and the world is now twelve projects.

**G1 · TRUTH · HIGH — OPEN.** The re-runnable orders name a fleet that no longer
exists. CLAIM: "thirteen projects" / "the fleet of thirteen" as the live subject of
the pass. REALITY: the fleet is twelve — `anrh-theme` was removed and `tdf-theme`
left (`1eb2b93`); `peashup-ai-product-manager` is in it and neither order lists it.
Affected: `docs/PLUMBING-CONTROL.md:1,23,31,39,203,206,316,322` (+ the slug table),
`docs/PLUMBING-PROMPT.md:29-33`, `docs/AUDIT-PROMPT.md:12,21`,
`docs/DOCS-PROMPT.md:36,40`, `docs/WRITING-SKILL-PROMPT.md:39,42`,
`docs/GATES-PROMPT.md:16`, `docs/GATES-ROUND-2-PROMPT.md:19`,
`docs/GATES-ROUND-3-PROMPT.md:19`, `docs/PERFORMANCE-PROMPT.md:24`,
`docs/FIX-PROMPT.md:241-242`, `docs/strictness-finish-prompt.md:56`,
`docs/strictness-verify-prompt.md:43`. `./bin/harness projects` → `12 project(s)`;
`grep -rl thirteen docs/*.md DESIGN.md README.md | wc -l` → `28`.

**G2 · SEDIMENT · — · HISTORY.** The *dated* registers (`*-TASKS.md`,
`ETAT-DES-LIEUX*.md`, `GATES-ROUND-*.md`, `theme-pilot-stage-4.md`,
`zenpress-stage-3-assessment.md`) say thirteen or fourteen and **stay**: each dates
itself and records a round's state. This item exists so the next reader does not
"fix" them. The correction adds nothing here; a one-line date note is optional.

**G3 · TRUTH · MED — OPEN.** `docs/PLUMBING-CONTROL.md` §7's first known gap (**its
`G1`**) **is stale**. CLAIM: "`harness docs find` does not exist … `invalid choice: 'docs'`".
REALITY: it exists and returns hits. `python3 -m harness docs find x` →
`mirrors/docs-library.md:18740` and
`mirrors/wordpress-documentation-style-guide-consolidated.md:16698`. The mechanism
was built since; the gap is closed, and the document still calls it open.

**G4 · TRUTH · MED — OPEN.** `docs/GAP-ANALYSIS.md:166` (and `docs/QUESTIONS.md:64`)
says MANIFEST §6's six checks "are not implemented". CLAIM: not implemented.
REALITY: `docs/MANIFEST.md:327` says "All six are implemented — `harness/inspect.py`
runs them", and it does (`php-floor`, `phpstan-floor`, `phpcs-floor`, …).
`harness/inspect.py:1590-1613`.

**G5 · TRUTH · MED — OPEN.** `docs/GAP-ANALYSIS.md:17-20` contradicts its own rows.
CLAIM: a "met | 12" summary over a list of ids, and "33" total. REALITY: the list
holds fourteen ids, `R33` appears in both the met and the partial row, and the rows
total thirty-two. `read docs/GAP-ANALYSIS.md:17-20`;
`harness/docs/REQUIREMENTS.md` marks R1–R4, R7, R10–R14, R18, R25, R31, R33 met.

**G6 · TRUTH · MED — OPEN.** The defect-table counts drifted. CLAIM:
`GAP-ANALYSIS.md:164` "MANIFEST.md section 5 is ten defects", "six of ten".
REALITY: §5's table has seventeen rows. `harness/docs/MANIFEST.md:290-306`.

**G7 · TRUTH · MED — OPEN.** `docs/MANIFEST.md:352` "Twelve checks close a dozen of
them". REALITY: §6 lists six numbered checks plus "Seven more have joined them" —
thirteen. `harness/docs/MANIFEST.md:330-347`.

**G8 · TRUTH · MED — OPEN.** `docs/REQUIREMENTS.md:180` (and `GAP-ANALYSIS.md:132`)
"the generated runtime is tested by 279 tests". REALITY: the suite defines 753 test
methods and discovers 751. `python3 tools/run-tests.py` → `751 test(s)`;
`grep -rc 'def test_' harness/tests/*.py`.

**G9 · TRUTH · MED — OPEN.** `docs/REQUIREMENTS.md:276` marks AR13 "partial — level
not declared". REALITY: the level is declared and generated at 8 (ADR 0017, 0018).
`harness/DESIGN.md:642,684-688`; `harness/docs/adr/0018-*.md`.

**G10 · TRUTH · MED — OPEN.** `docs/adr/0019-the-merge-may-delete-a-key-it-supersedes.md:79`
names a function that does not exist. CLAIM: "`json_contains` becomes
`merge_satisfied(document, patch, remove)`". REALITY: `json_contains` is still in
`harness/render.py:175` and `merge_satisfied` is nowhere. `grep -rn merge_satisfied harness/`.

**G11 · TRUTH · MED — OPEN.** `docs/adr/0009-plugins-tested-themes-not.md:66,70` says
"the twelve fleet skills". REALITY: `sources/skills/` holds sixteen;
`DESIGN.md:105` and `MANIFEST.md:55` both say sixteen. `ls harness/sources/skills`.

**G12 · SEDIMENT · MED — OPEN.** `harness/README.md:96-99`'s stage table is the state
before the rollout finished — stage 2 "gates not yet green", stage 3 "not started",
stage 4/5 "not started". REALITY: every project is adopted at stage 5.
`./bin/harness doctor --all | head -1`; `harness/DESIGN.md:929-935`.

**G13 · SEDIMENT · MED — OPEN.** `harness/DESIGN.md:935` stage 5 covers "the other
six themes". REALITY: the fleet has eight themes, four in stage 4, so four remain.
`harness/rollout.toml` `[stages]`.

**G14 · TRUTH · LOW — OPEN.** `harness/DESIGN.md:81` "fourteen Python modules".
REALITY: `harness/harness/` holds fifteen `.py` files. `ls harness/harness/*.py`.

**G15 · WRITING · MED — OPEN.** British spellings in a US-English repository:
`behaviour` (`DESIGN.md:122`, `PLUMBING-CONTROL.md:109,198`, the skills),
`licence` (`MANIFEST.md:190`, `PLUMBING-CONTROL.md:3,124`, `adr/0019:50,69`),
`analyser` (`adr/0010:28,98`), `artefacts` (`TOOLCHAIN.md:377`), `catalogue`
(`DESIGN.md:827`, `PLUMBING-CONTROL.md:68,251`). The fleet's own guide bans them:
`sources/skills/writing/references/language-and-grammar.md:1252-1253`.
`grep -rniE 'behaviour|licence|analyser|artefact|catalogue'`.

**G16 · WRITING · LOW — OPEN.** The banned word `via`: `DESIGN.md:92`,
`QUESTIONS.md:254`, `adr/0003:54`, `adr/0004:52`, `adr/0016:45`. The guide says
"Avoid using. Instead use by, from, through, using, or with."
`sources/skills/writing/references/word-list/v.md`.

**G17 · FORM · LOW — OPEN.** `docs/TOOLCHAIN.md:326` "## 8. Front-end tooling" is a
numbered H2 among unnumbered peers, stranded between two unnumbered sections.
`grep -n '^## ' docs/TOOLCHAIN.md`.

**G18 · FORM · LOW — QUESTION.** Opening fences with no language tag: `DESIGN.md:807,852`,
`adr/0006:109`, `README.md:19`. Many are command output where a language would be
wrong; decide whether the house style exempts them before changing any.

**G19 · WRITING · MED — OPEN.** `docs/ETAT-DES-LIEUX-REVIEW.md` is French
("À coller tel quel … la réponse attendue peut être en français") in a repository
whose contract is US English (`PLUMBING-PROMPT.md:93`). The invitation to answer in
French contradicts the write-in-English rule.

**G20 · TRUTH · MED — OPEN.** `docs/PERFORMANCE-PROMPT.md:7` says
`docs/PERFORMANCE.md` is "868 lines". REALITY: 918. `wc -l docs/PERFORMANCE.md`.

**G21 · TRUTH · LOW — OPEN.** `docs/writing-skill-style-guide.md:3` "Status: **decided,
not started** … nothing below is implemented". REALITY: it is implemented —
`sources/skills/writing/references/` ships, and the file itself reports
"Measured after the build" and "it landed" (§3). Also its mirror figure
(:25 "1,020,802 bytes, 19,166 lines") is stale (1,022,202 / 19,177).

**G22 · TRUTH · LOW — OPEN.** `docs/theme-pilot-stage-4.md:27` "before **nine** themes
repeated them". REALITY: the same file's survey is "all ten" (:3), two were piloted,
so eight remained.

**G23 · TRUTH · LOW — QUESTION.** `docs/zenpress-stage-3-assessment.md:61` "Why the
remaining **204** were left" but its nine rows sum to 188. Either the number or the
table is wrong; the rows are introduced by "They are semantic…", so the list may be
partial on purpose. `45+40+39+21+12+10+8+8+5`.

**G24 · POINTER · MED — OPEN.** Two prompts name registers that do not exist.
`docs/strictness-finish-prompt.md:7,443` → `strictness-finish-tasks.md`;
`docs/strictness-verify-prompt.md:11,63,312` → `strictness-tasks.md`.
`ls harness/docs/strictness*` → `strictness-finish-prompt.md`,
`strictness-round.md`, `strictness-verify-prompt.md`.

**G25 · POINTER · MED — OPEN.** `docs/QUESTIONS.md:143` says the scan rules are
"written down in `docs/SKILL-SAFETY.md`". REALITY: no such file; the rules live in
`.agents/docs/DISTILLATION.md` and `harness/skilldoc.py`. `ls docs/*SKILL*`.

**G26 · TRUTH · MED — OPEN.** The ADRs disagree with each other and with the fleet:
`adr/0026:36` "all fourteen repositories", `adr/0028:18`, `adr/0029:23` "thirteen of
the fourteen projects". REALITY: twelve. See G1.

---

## 4. S — the `sources/**` templates

**All nineteen items below are `CLOSED`** — corrected in four commits
(`279efbb`, `a83a000`, `2a77bad`, `685f774`) with one `./bin/harness sync` after
them. See §10.

These files are written into twelve projects. A wrong fact here is wrong twelve
times, and `sync --check` is green, so nothing else notices.

**S1 · TRUTH · HIGH — OPEN (12×).** `sources/site/reasonix/harness/SKILL.md:21`
"`docs/MANIFEST.md` is the contract: the five project shapes, the **twenty-two**
sources `sync` writes". REALITY: `MANIFEST.md:55` says "Twenty-four sources";
`harness/sources.py`'s `SOURCES` holds 24. `grep -n 'Twenty-four sources' docs/MANIFEST.md`.

**S2 · TRUTH · HIGH — OPEN (12×).** `sources/site/reasonix/graft/SKILL.md:12`
"This workspace holds **fourteen repositories** under `wp-content/`". REALITY: twelve.
The same fact is a token elsewhere (`sources/site/blocks/AGENTS.site.md` uses
`{{FLEET_COUNT}}`); this file hard-codes it. `grep -n 'fourteen repositories' sources/site/reasonix/graft/SKILL.md`.

**S3 · DRIFT · MED — OPEN (12×).** `sources/site/reasonix/harness/SKILL.md:12` "sits
inside that site's own web root, **one level above** `wp-content/`" against its own
`:15` "a *sibling* of `wp-content/`, never below it". Two sentences, one fact,
disagreeing.

**S4 · TRUTH · MED — OPEN (12×).** `sources/site/reasonix/harness/SKILL.md:28-29`
"section 6 lists the checks the harness should be running **and is not yet**".
REALITY: `MANIFEST.md:327` "All six are implemented". See G4.

**S5 · TRUTH · MED — OPEN (12×).** `sources/site/reasonix/harness/SKILL.md:48-54`
gives an "ownership class" table of five classes (`owned`, `block`, `merge`,
`mirror`, `adopt`). REALITY: `DESIGN.md:120` "of **seven**" and `sources.py`'s
`CLASSES` add `lines` and `seed`. The two missing classes are the two a reader is most
likely to need a definition of.

**S6 · TRUTH · HIGH — OPEN (12×).** `sources/common/runtime/bin__harness:4218` usage
says "`bin/harness test:js   Jest, through @wordpress/scripts`". REALITY: `cmd_test_js`
runs **Vitest**, and the same file says so twice — "there is no Jest anywhere"
(:648). `grep -n Jest sources/common/runtime/bin__harness`.

**S7 · TRUTH · MED — OPEN (12×).** `bin__harness:408` "Nine callers ask: `test`,
`integration`, `suite`, `coverage`, `mutation`, `counterfactual`, `test:js`, `e2e`,
and `setup`". REALITY: ten call sites — `cmd_verify` also calls `_require_test_layer`
and is not listed. `grep -n _require_test_layer bin__harness`.

**S8 · FORM · MED — OPEN (12×).** `bin__harness:4222-4228`: the `antipatterns` usage
entry's last fragment ("scan tests for assertions that cannot fail") is orphaned after
the `prose` entry and reads as prose's description.

**S9 · TRUTH · HIGH — OPEN (12×).** `sources/skills/mutation-testing/SKILL.md:110`
"Read the escaped list from `build/infection.json`". REALITY: the run writes
`.cache/infection/infection.json`; the move out of `build/` is deliberate.
`sources/php/infection.json5:43`; `sources/common/lines/distignore.txt:26-40`.

**S10 · WRITING · HIGH — OPEN (12×).** All sixteen `sources/skills/*/SKILL.md`
`description` values are 130–417-character prose paragraphs, not the trigger sentence
the pinned index wants; `doctor` already warns on the worst, `updater` (405 chars).
The three `sources/site/reasonix/*/SKILL.md` are the same (306 chars each).
`for f in sources/skills/*/SKILL.md; do …; done` (lengths 139–417);
`./bin/harness doctor --all` → `updater: description is 405 chars`.

**S11 · TRUTH · MED — OPEN (12×).** `sources/common/blocks/AGENTS.harness.md:66`
"Everything else in this repository is hand-written and stays as you leave it".
REALITY: the manifest marks about ninety more files `owned`/`merge`/`lines`/`block`/
`mirror` (`.agents/skills/**`, `.agents/docs/*`, `.config/*`, `bin/check-prose-drift.php`,
`bin/install-wp-tests.sh`, `composer.json`, `package.json`, …). The list at :64 also
omits `bin/check-prose-drift.php`. `cat <project>/.harness/manifest.json`.

**S12 · WRITING · MED — OPEN (12×).** `sources/skills/qa/SKILL.md:26-33` repeats the
four points already at `:17-24`, near-verbatim, including the framing sentence. One
meaning, said twice.

**S13 · WRITING · MED — OPEN (12×).** British spellings inside the hand-written
skills, against the guide those skills ship: `behaviour` (test-author `:18,32,39,42,134,159`;
mutation-testing `:85,91`; documentation `:79,84`; humanizer `:202`),
`normalise` (updater `:54`), `catalogue` (translation `:26`).

**S14 · POINTER · MED — OPEN (12×).** Three templates point at `workflow.md`, which
five of the twelve projects do not have: `sources/skills/architect/SKILL.md:22`,
`sources/skills/resume/SKILL.md:42`, `sources/common/docs/audit-checklists.md:66`.
`for d in wp-content/{plugins,themes}/*/; do [ -f "$d/workflow.md" ] || echo "$d"; done`
→ `atelierdudome-theme`, `holdmywp-theme`, `holidayinarles-theme`, `peashup-theme`,
`trolinenn-theme`.

**S15 · POINTER · MED — OPEN (12×).** `sources/skills/test-author/SKILL.md:116,215`
sends the reader to `docs/TOOLCHAIN.md` and `DESIGN.md` — generator-repo files that do
not exist in a project. `ls <project>/docs/TOOLCHAIN.md` → no such file.

**S16 · SEDIMENT · LOW — OPEN (12×).** `sources/common/lines/distignore.txt:126`
"S10 forbids a duplicate line". `S10` is a generator-internal task id (`PLUMBING-TASKS.md:842`),
meaningless in a project the file is written into.

**S17 · DRIFT · MED — OPEN (12×).** `sources/common/lines/gitignore.txt` does fleet
arithmetic that no longer holds: `:35` "three of the thirteen projects", `:43-46`
"the two projects that had a graph … the other twelve would have shown it as untracked
junk" (2+12), `:56-59` "three … eleven". The fleet is twelve.

**S18 · FORM · LOW — OPEN (12×).** `sources/skills/architect/SKILL.md:7-8` has no
blank line between the closing `---` and `# Architect`; every other `SKILL.md` has one.

**S19 · TRUTH · LOW — OPEN (12×).** The fleet count is hard-coded where a token
exists: `bin__harness:3638` ("fourteen"), `sources/php/phpstan.neon:9`,
`sources/common/hooks/pre-push:75` ("thirteen"). `AGENTS.site.md` uses `{{FLEET_COUNT}}`,
so the mechanism is already there.

---

## 5. P — the projects

**Every item is closed or recorded — see §12.**

Two kinds of item: a **template-carried** one (the text comes from `sources/**`, so the
fix is there and it is counted once) and a **project-own** one (the text is the
project's, so the fix is a project edit). Where a template item is marked `(12×)` the
per-project instances are not listed again.

### 5.1 Template-carried

**P1 · TRUTH · MED — OPEN (12×).** The AGENTS block claims a `pre-push` budget of
"target < 90 s" in every project; the hook sets `BUDGET=270` and its own header says
the 90 s figure was never checked. `grep -rn '90 s' wp-content/*/*/AGENTS.md | wc -l` → 12;
`grep -n 'BUDGET=' sources/common/hooks/pre-push` → `85:BUDGET=270`.

**P2 · TRUTH · MED — OPEN (12×).** The AGENTS block says the `pre-commit` hook is
"staged-file lint and the anti-pattern scan". For a theme the scan is gated off
(`[[ "theme" == "plugin" ]]` in `sources/common/hooks/pre-commit:89`), so the sentence
is false in the eight themes.

**P3 · TRUTH · MED — OPEN (12×).** The AGENTS block says a theme "carries no test
layer", "nothing to run". REALITY: `holdmywp-theme` and `basecoat` ship authored
integration tests (`tests/Integration/DownloadRowUsabilityTest.php`,
`tests/Integration/ThemeAssetsTest.php`) that the graph indexes. The claim describes
the harness, not every theme.

**P4 · TRUTH · LOW — OPEN (12×).** The AGENTS block lists the generated files as
"`bin/harness`, `bin/check-test-antipatterns.php`, `.githooks/*`" and omits
`bin/check-prose-drift.php`, which the manifest marks `owned`.

**P5 · TRUTH · MED — OPEN (P, template file).** `bin/check-prose-drift.php:12` cites
"REQUIREMENTS.md R22" — a generator-repo id that no project carries.

**P6 · POINTER · MED — OPEN (3 projects).** `.agents/README.md:13,19` lists a
`scripts/` directory ("Regenerate doc mirrors", committed). It does not exist in
`updatronix`, `updatronix-pro` or `zenpress`. `find <project>/.agents -maxdepth 1 -type d`.

**P7 · POINTER · MED — OPEN (3 themes).** `.agents/README.md:15` "`composer.json` /
`package.json` scripts match `workflow.md`" is in a project that has no `workflow.md`
(see S14).

**P8 · TRUTH · LOW — OPEN (3+ themes).** `README.md` says `composer run verify:all`
is `verify:php` "plus the suites the project has"; `composer.json` sets both to
`["@lint:php"]`, so `verify:all` adds nothing. `grep -n verify:all -A2 <project>/composer.json`.

**P9 · TRUTH · LOW — OPEN (several themes).** `package.json` `"main": "index.js"` and
no `index.js` at the root; the entry is `assets/src/index.js`. `ls <project>/index.js`.

### 5.2 Project-own

**P10 · TRUTH · HIGH — OPEN (5 themes).** `readme.txt` declares a `Requires PHP` the
theme contradicts: `atelierdudome-theme` 5.7, `basecoat` 7.4, `basecoat-gp` 7.4,
`le-bal-des-temps-daeli-theme` 7.4, `trolinenn-theme` 5.7 — against `style.css`
`Requires PHP: 8.1` and `composer.json` `">=8.1"`. (PHP 5.7 never existed; this is the
defect `MANIFEST.md` §5 catalogues.) `grep -n 'Requires PHP' wp-content/themes/*/readme.txt`.

**P11 · TRUTH · HIGH — OPEN (`updatronix`).** `README.md:12` version badge
`version-1.1.5`; the plugin is 1.2.0 (`updatronix.php:13,42`, `readme.txt:7`).

**P12 · TRUTH · MED — OPEN (`updatronix`).** `updatronix.php:23` `License URI:
…/old-licenses/gpl-2.0.html/` — a trailing slash makes a bad URL; `readme.txt:10`
uses the canonical form. Same defect in `zenpress.php:22` and
`peashup-ai-product-manager.php:22`.

**P13 · POINTER · HIGH — OPEN (`updatronix`).** `.agents/docs/BUILD.md` names three
files that do not exist: `.config/eslint.config.mjs` (:45), `.config/stylelintrc.json`
(:45-46), `.config/zip.js` (:34,51). `ls .config` shows only phpcs/phpstan/phpunit/pcp
configs; the harness calls `zip.js` "the deleted `zip.js`".

**P14 · TRUTH · MED — OPEN (`updatronix`).** `.agents/docs/BUILD.md:70-78` suite
tables are short: "11 files" for the unit suite (13), eight integration rows (nine —
`Multisite/MultisiteNetworkScopeTest.php` omitted). `:32` says `test:all` ends "…+
format" but `package.json` ends it with `test:js`.

**P15 · TRUTH · HIGH — OPEN (`updatronix-pro`).** `README.md:12` version badge
`version-0.5.3`; the plugin is 0.6.0.

**P16 · TRUTH · HIGH — OPEN (`updatronix-pro`).** `AGENTS.md:28,75` declares storage
`{prefix}updatronix_licenses` · `updatronix_pro_settings` (JSON, autoloaded). REALITY:
no such table or option; the storage is the site option `updatronix_pro_license` and
`updatronix_pro_shield_settings`, with no `CREATE TABLE`/`dbDelta` anywhere.
`grep -rn 'updatronix_licenses\|updatronix_pro_settings' inc/` → only AGENTS.md.

**P17 · DRIFT · HIGH — OPEN (`updatronix-pro`).** `workflow.md:41` "Pro has **no
integration tests yet** (unit only)" against the generated block in the same file
(:84) and `AGENTS.md:172`/`README.md:92` "carries the full test layer: … `integration`
… `test:js` … `e2e`". The filesystem has only `tests/Unit`.

**P18 · DRIFT · HIGH — OPEN (`updatronix-pro`).** `.agents/README.md:12-18` says Pro
"does **not** duplicate Free's `.agents/docs/` — reference Free's by path", while
`.agents/docs/README.md:3-5,16-19` says the opposite — "Nothing here points at the Free
plugin's files … **Do not reference `../updatronix/`**". Two project documents, one
fact, in direct contradiction.

**P19 · TRUTH · MED — OPEN (`updatronix-pro`).** `.agents/skills/release/SKILL.md:27`
says the version is written in `composer.json` and `package.json` `version`; neither
file has a `version` field. Also `.agents/HOW_TO_USE.md:13` "same 7 … skills" where
16 ship; `inc/update-shield/class-updatronix-update-shield.php:16`'s docblock names
features `register()` does not register; `workflow.md:30` coverage path `build/coverage/unit.txt`
against the script's `.cache/coverage/unit.txt`.

**P20 · TRUTH · HIGH — OPEN (`zenpress`).** `AGENTS.md:20` declares storage
`zenpress_settings` (option, autoloaded) · `zenpress_{snippet}_active` options.
REALITY: no `zenpress_settings`; the options are `zenpress_active_snippets` and
`zenpress_admin_bar_enabled`. `grep -rn 'zenpress_settings' .` → only AGENTS.md.

**P21 · TRUTH · HIGH — OPEN (`zenpress`).** `AGENTS.md:5,103` tells the reader to look
a style-guide section up with `./bin/harness docs find "<query>"`. The project's runtime
`bin/harness` has no `docs` subcommand (the generator's does — see G3). The same
broken pointer is named in `docs/writing-skill-style-guide.md:227-231` as "the broken
pointer in two projects". `grep -n docs <project>/bin/harness` → comments only.

**P22 · POINTER · HIGH — OPEN (`zenpress`).** `.agents/docs/docs-library.md:860`
declares `.agents/docs/wordpress-native-updates-reference.md` a **frozen file** "Do not
modify … under any circumstances". It does not exist. Also `:1257-1260` assigns owners
`interface-content`/`fullstack`/`quality` that are not skills.

**P23 · SEDIMENT · MED — OPEN (`zenpress`).** `AGENTS.md:137` says `composer run
verify:php` runs "CS Fixer + PHPStan + unit tests"; PHP-CS-Fixer was removed and
replaced by WordPress Coding Standards. `workflow.md:8-12`; `bin/harness:590`.

**P24 · TRUTH · MED — OPEN (`zenpress`).** `readme.txt:160` "Only Network
Administrators can manage these settings across the network"; the page is
`add_options_page(..., 'manage_options', ...)` on per-site options, with no
network-admin code.

**P25 · SEDIMENT · MED — OPEN (`atelierdudome-theme`).** `readme.txt:41`'s Images
section credits `museum.webp`, `tourist-and-building.webp`, … as shipped assets; none
exist in the theme (they are Twenty Twenty-Four's). Copied from the parent.

**P26 · SEDIMENT · MED — OPEN (`basecoat`).** `readme.txt:12` "a modern npm/esbuild
workflow"; esbuild was removed — `workflow.md:7-12`.

**P27 · WRITING · LOW — OPEN (`basecoat`).** `workflow.md:39` "The tables in this
file describe what each gate runs"; the file contains no tables.

**P28 · TRUTH · MED — OPEN (`holdmywp-theme`).** `AGENTS.md:17` "Tests | none, and
that is this fleet's decision for themes" while the repo ships
`tests/Integration/DownloadRowUsabilityTest.php` and `tests/bootstrap-project.php`.

**P29 · POINTER · MED — OPEN (`holdmywp-theme`).** `AGENTS.md:63` says `.harness/archive`
"is the same shape as `.harness/shape`"; no `.harness/shape` exists in any project.
`tests/bootstrap-project.php:3` says it is "loaded by `tests/bootstrap.php`", which
does not exist.

**P30 · TRUTH · MED — OPEN (`holdmywp-theme`).** `tests/Integration/DownloadRowUsabilityTest.php:25`'s
docblock argues an int cast "silently turns every dated row into 'usable'" because
`(int) '2024-01-01 …'` is `2024` "which is in the past"; `2024 < time()`, so the cast
makes the row *not* usable. The sentence contradicts itself.

**P31 · TRUTH · LOW — OPEN (`holdmywp-theme`).** `README.md:63` "see the Development
section below"; "## Development" is at `:12`, above Installation. The reference is
inverted. Same in `holidayinarles-theme` (`README.md:69`) and `basecoat` (`README.md:34`).

**P32 · DRIFT · MED — OPEN (`holidayinarles-theme`).** `inc/theme-updater.php:54` says
the theme's own code "already carries two prefixes"; `theme-assets.php:13` and
`theme-functions.php:16` use `homeychild_`, and `AGENTS.md:22` says three.

**P33 · DRIFT · MED — OPEN (`holidayinarles-theme`).** `AGENTS.md:167` tells the reader
to run the graph as a bare `graft ask/grep/…`; `AGENTS.md:102,116` and
`.agents/skills/graft/SKILL.md:18,25` say every tool goes through `bin/harness graft`.
A bare `graft` is a Node CLI the host lacks.

**P34 · TRUTH · LOW — OPEN (`holidayinarles-theme`).** `AGENTS.md:37` says the text
domain `homey` "appears in `@package` tags and translation calls"; every `@package` is
"Homey Child" (`inc/theme-supports.php:5`). `style.css:6`'s Description describes the
*parent* Homey, and its Author/Theme URI are the parent's.

**P35 · WRITING · LOW — OPEN (`holidayinarles-theme`).** `AGENTS.md:1` "Holiday in
Arles — Agent Instructions" is title-case; the guide wants sentence case. `:106` closes
a seven-item series without a serial comma, which the guide requires.

**P36 · TRUTH · HIGH — OPEN (`le-bal-des-temps-daeli-theme`).** `style.css:3` Theme URI
`https://github.com/quentin-ld/lbdt`; the repository is
`quentin-ld/le-bal-des-temps-daeli-theme` (`inc/theme-updater.php:137`, `README.md:15`,
`AGENTS.md:18`, `.git/config`, the release workflow).

**P37 · TRUTH · MED — OPEN (`le-bal-des-temps-daeli-theme`).** `README.md:9` says the
text domain `lbdt` "is the repository's name as well as the directory's"; both are
`le-bal-des-temps-daeli-theme` (`AGENTS.md:12`).

**P38 · SEDIMENT · MED — OPEN (`le-bal-des-temps-daeli-theme`).** `style.css:6`
"lbdt is a flexible WordPress starter theme designed for building generatepress child
themes" describes the starter it was copied from, not this site's theme
(`AGENTS.md:3`); echoed into `workflow.md:1-2` and the `.po`/`.pot`.

**P39 · TRUTH · MED — OPEN (`le-bal-des-temps-daeli-theme`).** `languages/fr_FR.po`
carries three stale facts: `:21,25` a pointer to `inc/woocommerce_functions.php`
(the file is `inc/woocommerce-functions.php`), `:95` Author URI `https://holdmywp.com/`
against `style.css:5`, `:5` `Project-Id-Version … 1.0.0` against theme 1.2.1. The
stale values also ship in `languages/fr_FR.l10n.php`.

**P40 · TRUTH · MED — OPEN (`le-bal-des-temps-daeli-theme`).** `README.md:64`
`composer run verify:all` "the same, plus the suites the project has"; `verify:all` and
`verify:php` are identical (`["@lint:php"]`). `README.md:66` `lint:pcp` "where the
project ships through WordPress.org" — this theme is not distributed there.

**P41 · TRUTH · MED — OPEN (`trolinenn-theme`).** `AGENTS.md:137`'s generated-file list
omits `bin/check-prose-drift.php`, and `bin/check-prose-drift.php:12` points at a
`REQUIREMENTS.md` the theme does not have.

**P42 · WRITING · LOW — OPEN (`trolinenn-theme`).** `README.md:62` `verify:all` "the
same, plus the suites" where `verify:php` and `verify:all` are byte-identical.

**P43 · TRUTH · LOW — OPEN (`peashup-ai-product-manager`).** `peashup-ai-product-manager.php:22`
`License URI: …/old-licenses/gpl-2.0.html/` — a trailing slash; see P12.

**P44 · TRUTH · LOW — OPEN (`peashup-theme`).** `style.css:3` Theme URI is the
*parent* GeneratePress's (`https://generatepress.com`), not this theme's repository,
and `:4` Description is the stub `PEASHUP THEME`; nothing else supplies a
description. `sed -n '1,12p' wp-content/themes/peashup-theme/style.css`.

---

## 6. X — the site control plane, and cross-fleet facts

**Every item is settled — see §12.**

**X1 · DRIFT · HIGH — OPEN.** `.reasonix/skills/graft/SKILL.md:12` (the rendered
site copy) says "fourteen repositories". The fix is S2 — edit the template, sync — but
the rendered file is what an agent at the site root actually reads.

**X2 · TRUTH · MED — OPEN.** `.reasonix/skills/harness/SKILL.md` carries S1
("twenty-two sources"), S4 ("not yet implemented") and S5 (five classes); it is the
rendered copy, so the fixes are S1/S4/S5.

**X3 · QUESTION · MED — OPEN.** Root `AGENTS.md`'s fleet table and its "12 git
repositories" line are correct and derived (`site.py` `fleet_table`). But
`docs/PLUMBING-CONTROL.md` §5 Q1 asserts the table "names all thirteen projects" and
`Q2`'s skill check assumes it — stale with G1, not with the file.

**X4 · DRIFT · MED — OPEN.** The `.agents/` tree is not uniform across the fleet and
nothing documents the difference: `.agents/HOW_TO_USE.md`, `.agents/README.md` and
`.agents/templates/**` exist only in the three plugins; `.agents/docs/` carries
`docs-library.md` (updatronix, zenpress), `BUILD.md` +
`wordpress-native-updates-reference.md` (updatronix), `README.md` (updatronix-pro),
and none of it is in `sources/` — `DESIGN.md` §8 documents only `docs-library.md`.
`find wp-content/*/*/.agents -maxdepth 2 -type d`.

**X5 · QUESTION · MED — OPEN.** For 14 of the 16 skills, `.reasonix/skills/<name>/SKILL.md`
differs from `.agents/skills/<name>/SKILL.md` in the YAML frontmatter only (folded
`>-` collapsed to one line). The manifest classes `.reasonix/**` `mirror`, so this may
be the intended re-render (DESIGN §7) rather than drift — decide before touching it.
`diff wp-content/plugins/updatronix/.agents/skills/<n>/SKILL.md wp-content/plugins/updatronix/.reasonix/skills/<n>/SKILL.md`.

**X6 · DRIFT · MED — OPEN.** `updatronix` and `updatronix-pro` disagree on how Pro
shares Free's docs: see P18. This is the cross-project instance of a single-fact
contradiction the template does not produce.

---

## 7. The baseline, measured

These are not text defects but the claims a document about the fleet's health rests
on. Recorded so the correction round does not mistake them for text:

- **The generator's suite is red.** `python3 tools/run-tests.py` → 18 modules, 751
  tests, `FAILED` — `tests.test_fleet_state`:
  `peashup-ai-product-manager: stale-lock: composer.lock does not record this
  composer.json`. Any document saying the suite passes is false today; the fix is in
  the project (`bin/harness exec composer update --lock`), not the document.
- **`doctor --all`** → `12 adopted, 0 deferred · rollout stage 5`, with the
  fleet-wide `.agents/skills/updater: description is 405 chars` warning (S10) and the
  replicas (out of scope).
- **`./bin/harness sync --check`** → `in sync.` for twelve and the site root — so no
  generated-tree drift exists; every template defect above is latent, waiting for the
  next sync.

## 8. Out of scope, recorded

- `.agents/tasks/**` and `.agents/notes/**` — dated records.
- The replicas (`doctor`'s list) — other checkouts on this machine, the owner's.
- `graft/**` beyond its own text (the cards themselves were spot-checked and matched).
- The Word-List mirror artefacts inside `sources/skills/writing/references/**`
  (`UIUI UI`, `PHPPHP`, a table with no separator row) — upstream conversion output,
  marked "fix the mirror or the tool, not the file".
- Dependency advisories (`npm audit`, `composer audit`) — the owner's decision.

## 9. The correction round's acceptance

For the item ids above, the correction (run from `docs/TEXT-PROMPT.md`) is done when:

1. Every `G` item whose verdict is `OPEN` is closed at its source, or re-recorded with
   the command that shows why it is not a defect.
2. Every `S` item is fixed in `sources/**`, carried into the twelve projects by one
   `./bin/harness sync`, with `sync --check` → `in sync.` afterwards.
3. Every `P` template-carried item shows the same fix in all twelve; every project-own
   item is fixed in that project and the project is staged (`git add -A`), never
   committed.
4. Every `X` item is settled — S2/S1/S4/S5 fixed at the template, X4/X5 answered in
   `DESIGN.md` §2 or §8.
5. `python3 tools/run-tests.py` is green, or its one red is recorded as the
   planner's fleet defect and not a text one.
6. No gate is lowered and no `--no-verify` is used; every new guard, if any, sits
   beside `tests/test_doc_claims.py`.

---

## 10. The correction, so far

The `S` family was corrected in four commits after this register was written —
`279efbb`, `a83a000`, `2a77bad`, `685f774` — with one `./bin/harness sync` after
them (450 files across the twelve projects and the site root) and one new guard,
`SiteSkillClaimsTest` in `tests/test_doc_claims.py`, watched failing on the
untouched templates and then green.

| item | what closed it | verdict |
|---|---|---|
| `S1` | the site harness skill says twenty-four sources, checked against `SOURCES` | CLOSED |
| `S2` | the site graft skill renders `{{FLEET_COUNT}}`; the guard refuses a written number | CLOSED |
| `S3` | the two sentences agree on "sibling" | CLOSED |
| `S4` | §6 is what the harness closes, not what it owes | CLOSED |
| `S5` | the table carries all seven classes; the guard checks `CLASSES` | CLOSED |
| `S6` | the usage says Vitest | CLOSED |
| `S7` | ten callers, `verify` named | CLOSED |
| `S8` | the orphaned usage line is gone | CLOSED |
| `S9` | `.cache/infection/infection.json` | CLOSED |
| `S10` | the nineteen descriptions are trigger sentences | CLOSED |
| `S11` | the block names what the manifest owns, not "everything else" | CLOSED |
| `S12` | the qa duplication is cut, its specifics folded into `Approach` | CLOSED |
| `S13` | US English in every skill, against the guide's own word list | CLOSED |
| `S14` | the skills point at `AGENTS.md`, which every project has | CLOSED |
| `S15` | `test-author` no longer names the generator's `docs/TOOLCHAIN.md` | CLOSED |
| `S16` | the `.distignore` comment names no generator task id | CLOSED |
| `S17` | the ignore lists' arithmetic matches twelve | CLOSED |
| `S18` | a blank line after the architect frontmatter | CLOSED |
| `S19` | no project template hard-codes the fleet count | CLOSED |

`G`, `P` and `X` remain `OPEN`: this round corrected the templates only.

**Two things the round found that this register did not list**, for the next one:

- `sources/php/phpstan.neon:8`, `sources/php/config__phpcs.xml:14` and
  `sources/common/hooks/pre-push` also name the generator's `docs/TOOLCHAIN.md` —
  the defect `S15` fixed in `test-author`. A project must not depend on this
  repository, so the same reasoning applies; they were left because the register
  named only `test-author`, and because `PLUMBING-CONTROL.md` §5.1 already
  deferred the runtime's and the hooks' own messages to a later round.
  **Closed in §13**, which is that later round.
- `SiteSkillClaimsTest.test_the_harness_skill_names_every_ownership_class` and
  `test_the_harness_skill_counts_the_sources_sync_writes` guard two site-skill
  facts; the other figures in `sources/site/**` are still unchecked.
  **Closed in §13** for the ones with a source to be read back from; the two
  with none are recorded there.

The generator's suite is green at 754 tests, `sync --check` reports `in sync.`,
the twelve projects are staged whole, and nothing under `wp-content/` is
committed.

---

## 11. The G family, and two corrections to this register

The `G` family was worked in three commits after §10 — `eac694b`, `61cd525`,
`5f8b210` — with a new guard, `LiveDocumentFleetCountTest` in
`tests/test_doc_claims.py`, watched failing on `DESIGN.md:87` and then green.

| item | verdict | what settled it |
|---|---|---|
| `G1` | CLOSED, **rescoped** | The fleet count is fixed in the **contract documents** — DESIGN's tree, its §10 stage table, README's rollout table; `DESIGN.md:87` was the last "thirteen project repositories". The round registers and the ADRs are dated records and are left alone. |
| `G2` | HISTORY | The dated registers keep their counts; that is what §2 of this register always said. |
| `G3` | CLOSED | `PLUMBING-CONTROL.md` §7 carries a dated note that `harness docs find` was built. |
| `G4` | CLOSED | `GAP-ANALYSIS.md` and `QUESTIONS.md` say §6's checks are implemented. |
| `G5` | CLOSED | `GAP-ANALYSIS.md`'s rows: met 14, partial 15, R33 counted once. |
| `G6` | CLOSED | §5 is **sixteen** defects, not ten — this register's own "seventeen" was wrong too. |
| `G7` | CLOSED | `MANIFEST.md`: "thirteen checks close a dozen of them". |
| `G8` | CLOSED | "754 tests", not 279, in `REQUIREMENTS.md` and `GAP-ANALYSIS.md`. |
| `G9` | CLOSED | AR13 is **met**: level 8 is declared in the generated config. |
| `G10` | CLOSED | ADR 0019 no longer names a `merge_satisfied()` that never existed. |
| `G11` | CLOSED | ADR 0009 says "the fleet skills", not "the twelve". |
| `G12` | CLOSED | `README.md`'s rollout table reports the adopted, green state. |
| `G13` | CLOSED | DESIGN §10's stage 5 names the four remaining themes and `peashup-ai-product-manager`. |
| `G14` | CLOSED | DESIGN: fifteen Python modules. |
| `G15` | CLOSED | US English in the contract documents and eight ADRs. |
| `G16` | CLOSED | `via` out of DESIGN and QUESTIONS. |
| `G17` | CLOSED | TOOLCHAIN's H2 is unnumbered like its peers. |
| `G18` | QUESTION | Bare fences are the house style for command output; nothing changed. |
| `G19` | QUESTION | `ETAT-DES-LIEUX-REVIEW.md` is a French-language artifact written for the owner; the repository's US-English rule is about the fleet's prose. Left, and said so. |
| `G20` | HISTORY | `PERFORMANCE-PROMPT.md`'s "868 lines" was true of its own day; the file is 918 now. |
| `G21` | CLOSED | The style guide's status reads built, with the mirror's current figures. |
| `G22` | CLOSED | The pilot note says eight themes, matching its own survey. |
| `G23` | CLOSED | The zenpress assessment says 188, which its own rows sum to. |
| `G24` | **not a defect** | This register was wrong. `strictness-finish-prompt.md:7` says "the register you **produce** is …" — an artifact to create, not a file that exists. |
| `G25` | CLOSED | QUESTIONS points at `harness/skilldoc.py`, where the rules are. |
| `G26` | HISTORY | The ADRs' thirteen and fourteen were true when written. |

**Two corrections to this register**, which is what its own §1 asks for:

- `G1`'s original list named every `*-PROMPT.md` and `*-CONTROL.md`. Those are
  completed rounds that date themselves, so their count is history; only the
  contract documents carry a claim about the fleet as it is. The guard follows
  the same line, and checks only the orientation shape, because "measured over
  the thirteen repositories" and "the first sync touched all thirteen projects"
  are true statements about a day.
- `G24` was not a finding at all.

`P` and `X` remain `OPEN`.

---

## 12. The P and X families

The `P` family was worked in the generator at `a525df4` and `c41f959`, with one
sync after each, and in the twelve projects, each committed on its own branch.
The `X` family needed one document and one decision.

| item | verdict | what settled it |
|---|---|---|
| `P1` | CLOSED | `_gate_rows` carries the hook's real budget, 270 s. |
| `P2` | CLOSED | A theme's `pre-commit` row no longer names the anti-pattern scan. |
| `P3` | CLOSED | The theme test-layer paragraph says the project's own `tests/` stays and is not run. |
| `P4` | CLOSED by `S11` | The generated-files list was the same block. |
| `P5` | CLOSED | `check-prose-drift.php` no longer cites `REQUIREMENTS.md`. |
| `P6` | CLOSED | The `scripts/` row is gone from the two projects that carried it — two, not three. |
| `P7` | CLOSED by `S14` | The `workflow.md` pointer was the audit checklist's. |
| `P8` | CLOSED | The README block says `verify:all` adds the integration suite where the project has one. |
| `P9` | CLOSED | Two themes dropped the `"main"` key; two point it at `assets/src/index.js`. |
| `P10` | CLOSED | Five `readme.txt` floors, 5.7/7.4 → 8.1. |
| `P11` | CLOSED | updatronix's badge is 1.2.0. |
| `P12` | CLOSED | Three License URIs lost their trailing slash. |
| `P13` | CLOSED | BUILD.md's three dead `.config/` rows are gone. |
| `P14` | CLOSED | The unit count is 13 and the `test:all` chain and zip route are right; the integration table is still one row short of `Multisite/MultisiteNetworkScopeTest.php`, which needs that test's own description rather than one invented here. **That row is added in §13**, with the test's own class docblock. |
| `P15` | CLOSED | updatronix-pro's badge is 0.6.0. |
| `P16` | CLOSED | Its storage is `updatronix_pro_license` · `updatronix_pro_shield_settings`. |
| `P17` | CLOSED | The block was the wrong side, not `workflow.md`: the test-layer paragraph no longer asserts a suite the plugin does not have. |
| `P18` | CLOSED | Pro's `.agents/README.md` no longer contradicts `.agents/docs/README.md`. |
| `P19` | CLOSED | The release skill, the `HOW_TO_USE.md` count, the shield docblock and the coverage path. |
| `P20` | CLOSED | zenpress's storage is `zenpress_active_snippets` · `zenpress_admin_bar_enabled`. |
| `P21` | CLOSED | The `docs find` pointer is gone from both zenpress lines — reworded twice, because the first rewording named the generator and the leak guard refused it. |
| `P22` | CLOSED | The frozen-file claim is gone; the `interface-content`/`fullstack` labels are kept — they are role names in a "who does the work" column, not skills. **Decided in §13**, on the evidence that they are the project's own `agent-hint` values. |
| `P23` | CLOSED | `verify:php` names WordPress Coding Standards, not CS Fixer. |
| `P24` | CLOSED | The network-administrator claim is gone from `readme.txt`. |
| `P25` | CLOSED | The Images list says it is inherited and none of it ships here. |
| `P26` | CLOSED | basecoat's readme says `@wordpress/scripts`, not esbuild. |
| `P27` | CLOSED | `workflow.md` no longer claims tables it does not have. |
| `P28` | CLOSED | holdmywp's Tests row says the harness runs none and the project's own stay unrun. |
| `P29` | CLOSED | `.harness/shape` and the `tests/bootstrap.php` pointer. |
| `P30` | CLOSED | The docblock's own contradiction: the cast breaks the future-date case. |
| `P31` | CLOSED | Three inverted "Development section below" references. |
| `P32` | CLOSED | The prefix count agrees: three. |
| `P33` | CLOSED | The bare `graft map` goes through `bin/harness`. |
| `P34` | CLOSED | The `@package` claim now matches "Homey Child". |
| `P35` | CLOSED | Sentence case, and the serial comma in both test-layer lists. |
| `P36` | CLOSED | lbdt's Theme URI names its own repository. |
| `P37` | CLOSED | The text domain is not the repository's name, and the README says so. |
| `P38` | CLOSED | The starter-theme sediment is out of `style.css` and `workflow.md`. |
| `P39` | CLOSED | Three stale facts in `fr_FR.po`; `fr_FR.l10n.php` still carries the old author URI until `bin/harness pot` runs. **`pot` was run in §13**; the file now says `1.2.1` and no `holdmywp` entry is left. |
| `P40` | CLOSED by the `P8` fix | The `verify:all` line renders from the block. |
| `P41` | CLOSED by `S11` + `P5` | The generated-file list and the `REQUIREMENTS.md` citation. |
| `P42` | CLOSED by the `P8` fix | Same line. |
| `P43` | CLOSED | peashup-ai's License URI. |
| `P44` | CLOSED | peashup-theme's Theme URI and stub description. |
| `X1` | CLOSED by `S2` | The site's graft skill renders `{{FLEET_COUNT}}` → 12. |
| `X2` | CLOSED by `S1`, `S4`, `S5` | The site's harness skill renders 24 sources, seven classes, all six implemented. |
| `X3` | HISTORY | `PLUMBING-CONTROL.md` §5 Q1 is a dated register. |
| `X4` | CLOSED | `DESIGN.md` §8 documents the `.agents/` files no `sync` writes. |
| `X5` | QUESTION | The mirror's frontmatter fold is the re-render `DESIGN.md` §7 describes, not drift; the manifest classes it `mirror`. Left, and said so. |

**What the round found that the register did not**, for the next one:

- The guard that keeps a generated document from naming the generator
  (`tests/test_no_generator_leak.py`) caught this round's own `P21` rewording.
  That is the guard working: a project document that says where the fleet's
  mirror lives has to name the fleet, not this repository.
- `updatronix-pro`'s `pre-commit` took 88 s against the block's 10 s target, and
  `updatronix`'s 15 s. The block already calls the budgets targets rather than
  guarantees and the hook prints what it took, so this is reported rather than a
  defect — but it is the case the block's own advice ("move that suite to
  `pre-push`") was written for.

**Every family is now closed or recorded: `S` in §10, `G` in §11, `P` and `X`
here.**

---

## 13. The code surface, the descriptions, and the recorded leftovers

The round `docs/DOCS-TASKS.md` §5.1 deferred. The guard was widened first, so it
failed on the untouched templates before anything was fixed — the contract
`tests/test_no_generator_leak.py` sets for itself.

**Item 1 — the code the guard did not read.** That file rendered only the `.md`
the sync writes, and its own docstring said the code was "a different round,
recorded in `docs/DOCS-TASKS.md` §5.1". The guard now renders every non-`.md`
source `sync` writes and reads the twelve projects' copies of them: `bin/harness`
messages and comments, the three hooks, the generated `.config/` files,
`infection.json5`, `bin/check-*.php`, `install-wp-tests.sh` and `.distignore`.
Widened before it was fixed, it failed on the untouched templates — 131 `FAIL`
lines, 15 source-half subtests across a plugin and a theme, four document-half,
and the fleet half — and passes after, 19 tests.

The decisions it forced, which is what Phase 1 asked for:

| what it said | decision |
|---|---|
| `Generated by wp-harness <version>` | kept. It is provenance and the one reference a reader of a generated file needs; the guard excuses that span and nothing beside it. |
| `(sources/common/runtime/bin__harness)`, `(sources/common/hooks/pre-commit)` | removed. The template path exists in the generator and never in the project. |
| `docs/TOOLCHAIN.md`, `docs/adr/0006`, `DESIGN.md section 5`, `ADR 0009` | removed, with the reason left in place. None of the four is in a clone. |
| "a change to `sources/php/phpstan.neon` in the generator" | removed. The sentence says the floor moves in one upstream edit rather than twelve. |
| "run `harness sync` from the generator checkout", or "repository" — four messages | they send the reader to git, where the generated copy is committed, which is the only action a clone has. |
| `inspect.py`, `tests/test_runtime.py` | removed. The generator is written in Python and a project is not, so `generator-python` is a marker of the code half alone. |

Two of the eleven templates are documents, and the widened table found them:
`sources/skills/test-author/SKILL.md` cited `DESIGN.md` section 5, and
`sources/skills/writing/SKILL.md` named the generator's internal documents in
order to exclude them. Both are reworded.

**Item 2 — the descriptions.** Measured through
`harness.skilldoc.SkillDoc.parse`, which is what the host's index shows, rather
than the awk one-liner round one used and which over-reads any skill carrying a
`source:` key. Nine of nineteen were over 120 characters; all nineteen are
trigger sentences at or under it now, the longest 120 (`test-author`, `updater`).
No branch was dropped to reach a number — each keeps its leading word and every
branch it had — and no threshold moved: `DESCRIPTION_WARN` is still 400 and
`DESCRIPTION_MAX` still 1024.

**Item 3 — the parts §10 and §12 recorded.** The two bullets in §10 and the three
rows in §12 that said "one part recorded" now point here. The three §12 rows are:

| item | verdict | what settled it |
|---|---|---|
| `P14` | CLOSED | The ninth integration row, taken from `Multisite/MultisiteNetworkScopeTest.php`'s own class docblock rather than invented. |
| `P22` | DECIDED, kept | The labels are `zenpress`'s own role vocabulary, not dangling skills: `interface-content` and `fullstack` are the `agent-hint:` values its task templates carry (`.agents/templates/README.md:43` documents the key). `release`, in the same column, does name a skill. Renaming the two in `docs-library.md` alone would contradict the templates, so nothing in the project changed. |
| `P39` | CLOSED | `bin/harness pot` in `le-bal-des-temps-daeli-theme`. `fr_FR.l10n.php` now reads `'project-id-version'=>'le-bal-des-temps-daeli-theme 1.2.1'`, `git grep holdmywp -- languages/` finds nothing, and `lbdt.pot` picked up the two `style.css` strings round one changed but never re-extracted. |

The other site figures §10 named are held now, in `tests/test_doc_claims.py`:
the harness skill's shape count against `docs/MANIFEST.md` §1's table and its
"all six are implemented" against §6's numbered list; the fleet skill's "Four
steps" against its own list; and, in a new `SiteBlockClaimsTest`, the launcher's
line count against `bin/harness`, the six role playbooks against
`sources/skills/`, and `AGENTS.site.md`'s `{{FLEET_COUNT}}`/`{{FLEET_TABLE}}`
against a written number. See §9's item 6 — each sits beside
`tests/test_doc_claims.py` and none of them is a new gate.

**What the round found that the register did not**, for the next one:

- **The whole-text scan was blind to a wrap inside a comment block.** A
  line-based grep misses `…belongs in the\n    generator.`, which is why the scan
  went whole-text and allowed `\s+` between the words of a multi-word marker —
  and then missed `sources/common/lines/distignore.txt`, which reads "…and the
  `#` generator is a guest in it." across two comment lines. The multi-word
  markers take a `GAP` now, and the line is fixed.
- **The writing skill names the generator and tells the reader to fix it.** Its
  thirty-five reference pages and its own document begin "Cut from
  `mirrors/wordpress-documentation-style-guide-consolidated.md` by
  `mirrors/tools/build_style_guide_references.py` … fix the mirror or the tool,
  not the file" — the same violation on the *document* surface, which round one's
  `S` family covered and did not catch.
  **Recorded, not fixed, for a reason that is not scope:** those pages are the
  *output* of that script — `build_style_guide_references.py` writes
  `sources/skills/writing/references/` — so the fix belongs in the tool or in
  the mirror, and editing the pages by hand is the rule this round exists to
  enforce. `mirrors/tools/**` is neither `sources/**` nor `harness/*.py`, which
  is the whole of this round's licence, so the change is the next round's.
- **`MANIFEST.md` §6 describes thirteen checks where `harness/inspect.py`'s
  `CHECKS` holds twenty-two.** Not a stale number: §6 says "All six are
  implemented", names seven more, and counts its own thirteen. What has gone
  unstated for nine checks is §6's *prose*, and the site harness skill's "all six
  are implemented" is held against §6's own numbered list — the copy that drifts,
  now that it is checked at all.
- **One site figure has no source to be read back from**, so it is left:
  `~12,400 tokens (3 calls)` in `AGENTS.site.md` and in the site graft skill. It
  illustrates the line a query prints rather than claiming anything about the
  fleet, and the `~` says so. The harness skill's "the four migrations so far" was
  the other, and it was not recorded — no source counts migrations, so the
  numeral is gone rather than held.
- **A plugin's `pre-commit` still spends 88 s against its own 10 s target.**
  §12 reported this and it is unchanged; the order's own scope note says the fix
  is a design decision about which stage runs the suite, not a text edit.
- **A plugin's `pre-commit` still spends 88 s against its own 10 s target.**
  §12 reported this and it is unchanged; the order's own scope note says the fix
  is a design decision about which stage runs the suite, not a text edit.

The generator's suite is green at 767 tests, `./bin/harness sync --check` reports
`in sync.` for the twelve projects and the site root, and the twelve are
committed on `main`, one commit each. Nothing under `wp-content/` was committed
from the generator, and no history was rewritten.
