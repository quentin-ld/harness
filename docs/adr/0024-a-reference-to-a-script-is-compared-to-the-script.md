# ADR 0024 — a reference to a script is compared to the script

Status: accepted
Relates to: DESIGN.md section 4; `harness/inspect.py` (`_references_name_scripts_that_exist`, `CHECKS`, `GATE_CHECKS`); docs/MANIFEST.md sections 5 and 6; ADR 0019 (the merge may delete a key it supersedes); ADR 0021 (the checks are gates or reports); ADR 0023 (the check this one sits beside)

## Context

`holdmywp-theme` published 2.0.0 and the release job failed. Not a lint, not a
test: the archive was never built.

`.github/workflows/build-release.yml` ran `npm run zip-theme`. That script is
gone, and it has been gone since the harness adoption, because the packager
became `wp dist-archive` and `merge` deletes the keys it supersedes — ADR 0019,
`package.scripts.theme.json`'s `x-harness.remove.scripts` lists `zip-theme`
among ten. The replacement is `zip` → `bin/harness zip`. So the job spent 33 s
of its 50 s installing 1,513 packages (`npm ci`, the whole `@wordpress/scripts`
tree and a wall of `EBADENGINE` warnings), failed with `Missing script:
"zip-theme"`, and the release went out with no archive attached.

Nothing could see it, and the reasons are structural rather than accidental:

- `.github/workflows/` is **not a harness source**. No template in `sources/`
  writes it and no project's `.harness/manifest.json` lists it, so it is a
  hand-written file that happens to call a generated one. The key moved and its
  one consumer did not.
- No check compared a *reference* to a script with the script. `script-target`
  reads the opposite direction — a `package.json` script naming a `.config/`
  file that is missing — and it was written for the same migration's residue.

Measured over the fleet at the revision before the fix, with the check this ADR
adds: **31 findings in five files**.

| project | file | references |
|---|---|---|
| `holdmywp-theme` | `.github/workflows/build-release.yml` | 1 |
| `anrh-theme` | `workflow.md` | 7 |
| `tdf-theme` | `workflow.md` | 7 |
| `le-bal-des-temps-daeli-theme` | `workflow.md` | 7 |
| `peashup-theme` | `README.md` | 9 |

Four of those five are prose above the generated `<!-- harness:start -->` block,
which is the project's own text: 140 lines describing an esbuild pipeline, a
`Requires PHP: 7.4` floor against the 8.1 the theme declares, and seven scripts
that had not existed since the migration. One of them is the workflow, and it is
the only one that failed a pipeline rather than a reader — which is the whole
argument for the check being where the fleet is measured rather than where a
project is pushed.

The second defect in that workflow is the one worth recording, because it would
have survived the first fix. `cmd_zip` names the archive `${PROJECT_SLUG}.zip`,
and `PROJECT_SLUG` for that project is `holdmywp-theme`. The upload step said
`files: holdmywp.zip`. Repointing the command alone would have produced a green
job that attached nothing. Neither line could report on the other, and one of
them only fails once the other stops failing.

## Decision

**`harness/inspect.py` gains `script-reference`, and it is a gate.** For every
`package.json` in a project, every `npm run <name>` and `npm run-script <name>`
reference in that project's *instruction* files is read back against the
`scripts` object. A name that is not a key is reported, with the file and the
line.

- **The surfaces are the files that carry an instruction**: `*.md`, `*.yml`,
  `*.yaml`, `*.sh`, `package.json` and `composer.json`, and every file with no
  suffix — which in this fleet is exactly the generated `bin/harness` and the
  `.githooks/*` hooks, the two files that tell a developer what to run.
- **`.php` is not a surface.** `updatronix` mentions `npm run build` in a
  translated admin string, and `.pot` carries the catalogue entry beside it: the
  command reaches a *user* there, not this project's instructions, and the
  finding would name two generated files for one string.
- **Trees that cannot hold a project's own instruction are pruned while
  walking** — `node_modules`, `vendor`, `.cache`, `build`, `dist`, `artifacts`,
  `test-results`, `graft` — for the reason `_scss_sources` prunes: `vendor` ships
  READMEs of its own and a finding inside one is a finding nobody can act on.
  `.reasonix/` is pruned because `sync` mirrors `.agents/` into it, so both
  copies would report the same reference and the fix belongs in neither.
- **The colon is part of the name.** `test:all` is one key; reading it as a
  prefix of `test` would report a reference that resolves.
- **One finding per file and name**, at its first line, which is `script-target`'s
  shape.
- It is a **gate** because it reports a state rather than a moment — ADR 0021's
  criterion — and because the fleet is measurably silent under it: the check
  reports zero over all fourteen projects once the five files are corrected, and
  `tests/test_fleet_state.py` holds that.

## Rejected alternatives

**A check in each project's `pre-push` instead.** It would fail a project's own
push sooner, and the runtime is the wrong place to parse a project's prose: the
generator's registry reads every project anyway, and the defect was authored
*by* the migration rather than by a project. ADR 0023 rejected the same placement
for the same reason.

**A generated release workflow, so the fleet cannot get this wrong.** It fixes
one instance by making the file a template, and it is wrong for two of the three
projects that have a workflow: `updatronix` and `zenpress` release through
`10up/action-wordpress-plugin-deploy` to WordPress.org, not through a GitHub
release asset. A fleet-shaped template would be right for one project, wrong for
two, and new machinery — a source, a manifest entry, a shape — for a file whose
*content* is not the problem. The reference was.

**Scanning every tracked file.** It reads as the stricter check and it is the
wrong trade: `tests/` fixtures and PHP strings contain the token for reasons that
have nothing to do with running it, and a check that fires on those is a check
that gets switched off — which is the failure mode every negative test in
`ScriptReferenceTest` exists to pin.

**Ignoring comments.** Tempting, because the workflow that started this quotes
the deleted command in a `#` comment explaining the change. It is the wrong
rule: a comment that spells out a command you cannot run is *exactly* as
misleading as a line that runs it, and "do not quote a command that is gone"
is a rule a writer can hold. The comment was rewritten to name the script
instead, and the check is what made that visible.

**A shell or CI lint (`actionlint`, a `make` target).** Neither is part of this
fleet, neither reads Markdown, and the fleet's rule is that everything goes
through `bin/harness`. What is needed is a file comparison, which is what
`inspect.py` is.

## Consequences

- `CHECKS` is twenty-one, `GATE_CHECKS` nineteen, `REPORT_CHECKS` two,
  `FLOOR_CHECKS` nine. This check is not a floor check: the floor is the
  toolchain the harness installs, and this is about a document.
- The counts that copy `len()` move with it: `inspect.py`'s docstring ("Twenty
  checks" → "Twenty-one checks"), the comment above `REPORT_CHECKS` ("all
  twenty" → "all twenty-one"), and `docs/TOOLCHAIN.md` ("has twenty checks",
  "Nine of its twenty checks").
- `tests/test_doc_claims.py`'s `InspectCheckCountTest` read the docstring with a
  lookup against the single-word lexicon, which stops at **twenty**; the
  twenty-first check is not expressible in it. The read goes through
  `count_word`, which the document counts in the same file already used and
  which knows `twenty-one`. ADR 0023 extended that lexicon from nineteen to
  twenty for the same reason, one check earlier.
- `docs/MANIFEST.md` section 5 gains the row, which is where the next migration
  reads it, and section 6's list of encoded checks gains the name.
- Five files in four projects are corrected: the workflow, and the pre-harness
  prose in `anrh-theme`, `tdf-theme`, `le-bal-des-temps-daeli-theme` and
  `peashup-theme`, which now describe the toolchain that exists — WPCS and
  PHPStan through `bin/harness`, ESLint and Stylelint on the WordPress presets,
  `npm run build` / `start` / `build:all`, `npm run zip`, and the PHP 8.1 floor.
  The generated blocks are untouched, byte for byte.

## Proof

The check against the real pre-change files, each read out of the project's own
git history (`git show <rev>:<file>`) into a temporary project carrying that
project's own `package.json`:

```
holdmywp-theme/.github/workflows/build-release.yml at 4dca6c9: 1 finding(s)
    zip-theme
anrh-theme/workflow.md at b4f01e4: 7 finding(s)
    build-css build-i18n build-js lint-js lint-scss watch zip-theme
tdf-theme/workflow.md at 3d628ec: 7 finding(s)
    (the same seven)
le-bal-des-temps-daeli-theme/workflow.md at bb8e2e5: 7 finding(s)
    (the same seven)
peashup-theme/README.md at caa683d: 9 finding(s)
    build-css build-i18n build-js lint-js lint-php lint-scss watch watch-scss
    zip-theme
```

And the fleet, which is where a gate has to be silent: **14 projects, 0
findings**, over the checkouts the registry finds.

```bash
$ python3 -m unittest tests.test_inspect.ScriptReferenceTest -v
Ran 11 tests in 0.190s
OK

$ python3 -m unittest discover -s tests -t .
Ran 641 tests in 48.414s
...
```

Measured, so "cheap" is not a claim: the check costs **0.39 s** over the
fourteen projects. The nine gates beside it cost 14 to 15 s together, almost all
of it the two `git` calls per project that `tracked-but-ignored` makes; this
reads files and runs nothing.

A check earns its place on its negative cases, so the eleven tests pin the
boundary as well as the defect: a reference that resolves is silent, `test:all`
is one name, a vendored README is not read, the `.reasonix/` mirror is not read
twice, a PHP string is not a surface, `npm run-script` is the same reference, a
compound script in `package.json` is a reference like any other, and a project
with no `package.json` says nothing rather than guessing.
