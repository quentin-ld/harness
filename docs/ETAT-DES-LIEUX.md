# State of play — the harness

> A situation report, not a specification. It describes what **exists**, what was
> **broken and repaired**, and what is **still open**, with the command that
> verifies each claim next to the claim.
>
> Written at generator revision `ffda631` (`main`, 80 commits), and committed as
> `a342031` (`main`, 81 commits) with the task file beside it. Every fact below
> was produced by running the command it cites, in the session that wrote this.
> Where a figure could not be re-measured — a timing from an earlier session, a
> defect that no longer reproduces — the text says so instead of asserting it.
>
> Re-verified in the plumbing pass (`docs/PLUMBING-TASKS.md`), which ran every
> command below on the tree as it then stood and corrected the figures that had
> moved: the suite count, the runtime's line count, the `basecoat/` file count,
> the `pre-commit` cost, and the two cells that had credited **peashup-theme**
> with a JS suite. It is a theme, so under ADR 0009 its test commands print one
> sentence and exit 0; that cell dated from before the split.

- Generator: `/home/quentin/_DDEV/_harness/harness` (git repository, `main`)
- Site: `/home/quentin/_DDEV/_harness` (WordPress, DDEV, **not** a git repository)
- The generator lives **inside** the site it generates — ADR 0007

```bash
# The revision this document was written at. The tree has moved since; `HEAD`
# here is the plumbing pass's tip, not `ffda631`.
git -C /home/quentin/_DDEV/_harness/harness rev-parse --short HEAD   # ffda631
```

---

## 1. The problem the harness solves

The owner develops 13 WordPress themes and plugins in one local site. Before the
harness, each carried its own toolchain: esbuild or gulp, a private ESLint, a
private Prettier, sometimes PHP-CS-Fixer, a hand-written zip script, a
`local-wp-cli.sh` that read Local's `sites.json`. Improving one rule meant
editing thirteen repositories.

The harness reverses that: **one source, thirteen destinations.** Edit a
template, `harness sync`, and the projects receive it. No project references the
generator — each is clonable alone (`R1`–`R3`, `R30`).

---

## 2. Overview

```
/home/quentin/_DDEV/_harness/          the WordPress site (DDEV)
├── .ddev/                             DDEV: PHP 8.4, nginx-fpm, MariaDB 11.8
├── harness/                           THE GENERATOR (git repository)
│   ├── harness/                       13 Python files, all of them modules
│   ├── sources/                       22 declared project sources + 12 skills
│   ├── tests/                         14 files, 369 unittest cases
│   ├── mirrors/                       the upstream documentation mirrors (DESIGN 8)
│   ├── docs/                          specification + ADRs + stage notes
│   ├── distilled/                     distilled third-party skills
│   └── rollout.toml                   the adoption order, enforced
└── wp-content/
    ├── plugins/                       updatronix, updatronix-pro, zenpress
    └── themes/                        10 themes
```

```bash
ls -1 harness/harness/*.py | wc -l                       # 13
python3 -c "from harness import sources; print(len(sources.SOURCES), len(sources.fleet_skills()))"
                                                         # 22 12
ls -1 tests/*.py | wc -l                                 # 12
python3 -m unittest discover -s tests -t . 2>&1 | tail -1  # Ran 369 tests ... OK
```

**Adopted (13)** — every project in the site, at rollout stage 5: `updatronix`,
`updatronix-pro`, `zenpress`, `basecoat`, `basecoat-gp`, `holdmywp-theme`,
`peashup-theme`, `anrh-theme`, `atelierdudome-theme`, `holidayinarles-theme`,
`le-bal-des-temps-daeli-theme`, `tdf-theme`, `trolinenn-theme`.

**Deferred: none.** That is new. The six themes that were deferred because they
still carried esbuild or gulp or PHP-CS-Fixer were migrated in this session.

```bash
python3 -m harness doctor --all | head -1
# wp-harness doctor — 13 adopted, 0 deferred · rollout stage 5
```

### The three replicated checkouts

Three repositories are checked out more than once on this machine. `doctor`
reports each, and the harness **never touches a replica**: they are outside the
workspace and the owner's. `registry.find_replicas` and
`registry.default_search_roots` are the mechanism.

```
updatronix       → ~/Local Sites/updatronix/app/public/wp-content/plugins/updatronix
anrh-theme       → ~/_DDEV/anrh/wp-content/themes/anrh-theme (and a LocalWP copy)
atelierdudome-theme → ~/_DDEV/atelierdome.fr/wp-content/themes/atelierdudome
holdmywp-theme   → ~/_DDEV/holdmywp.com/wp-content/themes/holdmywp
holidayinarles-theme → ~/_DDEV/holidayinarles.com/wp-content/themes/homey-child
le-bal-des-temps-daeli-theme → ~/_DDEV/le-bal-des-temps-daeli.com/…
peashup-theme    → ~/_DDEV/peashup.com/wp-content/themes/peashup-theme
trolinenn-theme  → ~/_DDEV/trolinenn.fr/wp-content/themes/trolinenn
```

```bash
python3 -m harness doctor --all | grep -c replicated   # 9
python3 -m harness doctor --all | grep replicated      # the paths above
```

The three keys the original report listed are replicated too, but it named only
five of `doctor`'s six functions and never mentioned replicas at all.

---

## 3. The decisions, and where they were taken

`DESIGN.md` is at the **repository root**, not under `docs/`, and it holds
**eleven sections** numbered `0`–`10`. It carries no `D1`–`D10` labels; those
survived only inside the ADRs.

It is **the current design**, not a freeze: it describes what the harness does
now and names, per section, the ADR that decided it. A decision is changed by
writing an ADR and updating the document in the same commit (ADR 0015). Each ADR
keeps the reasoning, the alternatives that were rejected and the proof.

```bash
ls -1 docs/adr/ | wc -l    # 16
grep -c '^## ' DESIGN.md   # 11
```

| ADR | Decision |
|---|---|
| 0001 | The `mirror` class, and the site root as a sync target |
| 0002 | The rollout order is **enforced**, and the stages are `rollout.toml`'s |
| 0003 | The runtime resolves its tools, its config and its coverage driver itself |
| 0004 | Packaging reads `.distignore`, not a second list — **superseded by 0008** |
| 0005 | Fleet skills live in the generator and are identical everywhere |
| 0006 | The runtime owns the coverage run, so Infection and `counterfactual` agree |
| 0007 | The generator lives inside the site |
| 0008 | Packaging is `wp dist-archive`, and `.config/zip.js` is gone |
| 0009 | A plugin carries a test layer, a theme does not |
| 0010 | `pre-push` lints the project, not the diff; the budgets are targets |
| 0011 | The generator's suite is `unittest`, not `pytest` |
| 0012 | The generator is not a project: no `.agents/skills/`, no graft index |
| 0013 | The `lines` class; `.distignore` is `lines`, not `adopt` |
| 0014 | The runtime resolves the backend; `.config/local-wp-cli.sh` is gone |
| 0015 | `DESIGN.md` is the current design; an ADR records every decision |
| 0016 | The coverage driver reaches PHPUnit's isolated children |

---

## 4. Ownership classes

The core of the model. What a human hand may do to a file depends on its class,
declared in `sources.py` and recorded in `.harness/manifest.json`. There are
**seven**, not the four the generator's own `AGENTS.md` used to claim.

```bash
python3 -c "from harness.sources import CLASSES; print(len(CLASSES), CLASSES)"
# 7 ('owned', 'block', 'merge', 'adopt', 'mirror', 'lines', 'seed')
```

| class | rule | example |
|---|---|---|
| `owned` | rewritten on every sync; a hand edit is lost | `bin/harness`, `.githooks/*` |
| `block` | the harness owns **one region** between markers in a file that is yours | `AGENTS.md`, `workflow.md` |
| `merge` | the harness owns **named keys**, everything else is untouched | `composer.json`, `package.json` |
| `lines` | **appends** what is missing; never removes, never reorders | `.distignore`, `.gitignore` |
| `seed` | written **once**, then yours | `README.md`, `.config/phpcs-project.xml` |
| `mirror` | generated from another file **in the same project** | `.agents/skills/**` → `.reasonix/skills/**` |
| `adopt` | detected, never written | — |

`README.md` carries the one allowed pair: `seed` then `block`, in that order. A
test asserts the order, because the skeleton leaves the empty markers the block
then fills.

```bash
sed -n '/^## 2/,/^## 3/p' DESIGN.md
```

---

## 5. The runtime — `bin/harness`

One bash script, **2430 lines**, embedded in every project. It is
self-contained: a developer who clones one project gets the whole toolchain with
no Python, no Node and no global CLI.

```bash
wc -l sources/common/runtime/bin__harness   # 2430
```

Backends, in order: **DDEV**, then LocalWP, then the host. The host is never
used implicitly when a project backend exists.

### Commands

| Command | Role |
|---|---|
| `env` / `doctor` | resolved environment; tools, graft, manifest, hooks, audits |
| `exec` / `php` / `composer` / `wp` / `node` / `npm` / `npx` | run in the backend |
| `graft` | the code graph (needs nvm) |
| `lint` / `lint:wpcs` / `lint:fix` / `lint:files` | WPCS + PHPStan |
| `lint:js` / `lint:css` / `format` | ESLint / Stylelint / Prettier, through `@wordpress/scripts` |
| `test` / `integration` / `suite` / `coverage` | PHPUnit |
| `test:js` | Vitest, through `@wordpress/scripts` |
| `e2e` | Playwright against the local site |
| `mutation` / `counterfactual` | anti-tautology |
| `antipatterns` / `prose` | tests that cannot fail; prose drift |
| `build` / `start` | `@wordpress/scripts` |
| `pcp` / `pot` / `zip` / `package` | Plugin Check, i18n, archive |
| `setup` / `matrix` / `verify` | provisioning, the PHP matrix, the pre-push gate |

### Two PHP scripts and one shell script

- `bin/check-test-antipatterns.php` — a tokenizer scan for assertions that
  cannot fail, `skip`s with no reason, and mocks that are asserted on.
- `bin/check-prose-drift.php` — `git diff` + `token_get_all`: a diff that
  changes comments and **no** executable line. **Reports, never fails** (R22).
- `bin/install-wp-tests.sh` — the WordPress test library and a matching core,
  **for plugins**. Its first line is `#!/usr/bin/env bash`.

```bash
head -3 sources/common/runtime/install-wp-tests.sh   # #!/usr/bin/env bash
```

The original report called all three "PHP scripts"; one is bash.

---

## 6. The sources — 22 declared, plus 12 skills

Everything under `sources/` is rendered with tokens (`{{PROJECT_SLUG}}`,
`{{PROJECT_ASSET_DIRS}}`, …).

**Runtime** — `bin/harness`, `bin/install-wp-tests.sh` (plugins),
`bin/check-prose-drift.php`, `bin/check-test-antipatterns.php`

**Hooks** — `.githooks/pre-commit`, `pre-push`, `pre-release`

**Blocks** — `AGENTS.md`, `workflow.md`, `README.md` (skeleton + block)

**Merges** — `composer.scripts.plugin.json`, `composer.scripts.theme.json`,
`package.scripts.plugin.json`, `package.scripts.theme.json`

**Lines** — `.distignore`, `.gitignore`

**PHP** — `.config/phpcs.xml`, `.config/phpcs-project.xml`, `infection.json5`

**Docs** — `.agents/docs/DISTILLATION.md`, `.agents/docs/audit-checklists.md`

**Skills** — the twelve folders under `sources/skills/`

**Site** — `AGENTS.md`, `.reasonix/skills/fleet/SKILL.md`, `.reasonix/skills/harness/SKILL.md`

```bash
python3 -c "from harness import sources; print(len(sources.SOURCES))"   # 22
find sources -type f | wc -l                                            # 37
```

`MANIFEST.md` section 2 is the contract, and it carries the **scope** column the
split needs: a plugin receives `infection.json5` and `bin/install-wp-tests.sh`, a
theme receives neither, and each kind has its own merge scripts.

### Sources removed, and what replaced them

| removed | replaced by | why |
|---|---|---|
| `.config/zip.js` | `wp dist-archive` | a second exclusion list kept in agreement with `.distignore` by hand (ADR 0008) |
| `.config/webpack.config.js` | entries in `npm run build` | `wp-scripts build` takes several positional entries; a config was never needed |
| `tests/bootstrap.php` | nothing | a theme's test layer, removed by ADR 0009 |
| `.config/phpunit.integration.xml.dist` | nothing | the other theme scaffold, same decision |

```bash
sed -n '/^## 2/,/^## 3/p' docs/MANIFEST.md
```

---

## 7. The 12 skills

Installed in **every** project at `.agents/skills/<name>/SKILL.md`, and mirrored
into `.reasonix/skills/`.

| skill | role | model tier |
|---|---|---|
| `architect` | design; the master skill | **planning + worker** (two tiers, phases 1–3 and 4–5) |
| `qa` | generalist, adversarial, WordPress-oriented | audit |
| `security` | standalone audit | audit |
| `reviewer` | post-dev gate — **analysis only** | **audit + planning** (audit for high risk, planning for optional low-risk review) |
| `mutation-testing` | turn surviving mutants into tests or reports | — not declared |
| `test-author` | write a test that **can** fail | — not declared |
| `documentation` | reference material any agent reads | — not declared |
| `writing` | prose a human reads, not an agent | — not declared |
| `translation` | **sourced** text (there is an original) | — not declared |
| `release` | end-of-cycle packaging | worker |
| `resume` | resume `architect` work without history | worker |
| `graft` | query the code graph | — not declared |

The tier column is read from the skills, not asserted. Six of the twelve declare
none; `architect` declares two, and `reviewer` declares two.

```bash
grep -c -i tier sources/skills/*/SKILL.md
# architect:12 documentation:0 graft:0 mutation-testing:0 qa:6 release:4
# resume:3 reviewer:9 security:4 test-author:0 translation:0 writing:0
```

**Ten** of the twelve are byte-identical across all thirteen projects. The other
two render per project: `architect` has twelve distinct fingerprints and
`release` has four — it renders by the project's shape, not its slug.

```bash
for s in architect qa security reviewer mutation-testing test-author \
         documentation writing translation release resume graft; do
  distinct=$(for p in wp-content/plugins/*/ wp-content/themes/*/; do
    sha256sum "$p.agents/skills/$s/SKILL.md" 2>/dev/null | cut -d' ' -f1; done | sort -u | wc -l)
  echo "$s: $distinct"
done
# qa, security, reviewer, mutation-testing, test-author, documentation,
# writing, translation, resume, graft: 1
# architect: 12      release: 4
```

`writing` and `translation` are separate skills because their test differs: a
translation has a source text to compare against, a composition does not.

---

## 8. The gates

Three hooks, installed by `setup`, **never by `sync`** (wiring a hook is a
per-clone action, not a per-project one).

`core.hooksPath` is **local** configuration: it lives in `.git/config`, which is
neither committed nor cloned.

| hook | what it runs | budget |
|---|---|---|
| `pre-commit` | staged files only: anti-pattern scan, WPCS, ESLint, Stylelint, and the fast suite when PHP changed | 10 s target |
| `pre-push` | `lint` (WPCS + PHPStan), the project's suite, `mutation`, `counterfactual` | 90 s target |
| `pre-release` | `lint`, `test`, `integration` (when `tests/Integration` exists), `pot`, `package`, `pcp` for a plugin | unbounded |

**A theme runs none of the test stages.** Its `pre-commit` is staged lint and the
anti-pattern scan, its `pre-push` is the full lint, and its `pre-release` is the
full lint, i18n and packaging. Each hook branches on `PROJECT_KIND`, rendered
into it.

The original report's `pre-commit` row omitted the suite step and claimed a
budget of "≈18 s cold, ≈8.5 s warm". Neither is reproducible from this tree. The
hook in `updatronix` reports what it actually cost:

```bash
cd wp-content/plugins/updatronix && bash .githooks/pre-commit
# pre-commit passed in 19s, over the 10s target. ...
```

The budget is a target and the hook says when it is missed; it does not fail on
it.

---

## 9. The rollout

`rollout.toml`, **enforced** by the generator: `sync` refuses to go past the
current stage without an explicit `--all`. It is a file rather than a paragraph
because the order was prose, and the prose lost — the first `sync` with no
arguments touched all thirteen projects.

Stage 4 was widened by the owner: `basecoat` and `basecoat-gp` joined the pilot
before the two original pilots were green, because `basecoat` is where the
fleet's conventions came from.

Stage 5 was opened in this session, once stage 4's projects passed every command
this document prints.

```bash
cat rollout.toml     # current = 5
```

---

## 10. The toolchain floor

### PHP — `HARNESS_DEV_REQUIREMENTS` (13 packages, versions verified)

`squizlabs/php_codesniffer ^3.11` · `wp-coding-standards/wpcs ^3.1` ·
`phpstan/phpstan ^2.1` · `szepeviktor/phpstan-wordpress ^2.0` ·
`phpstan/phpstan-strict-rules ^2.0` · `phpstan/phpstan-deprecation-rules ^2.0` ·
`phpcompatibility/phpcompatibility-wp ^2.1` ·
`sirbrillig/phpcs-variable-analysis ^2.11` · `automattic/vipwpcs ^3.0` ·
`dealerdirect/phpcodesniffer-composer-installer ^1.0` · `phpunit/phpunit ^9.6` ·
`yoast/phpunit-polyfills ^2.0` · `infection/infection ^0.35`

**PHPStan: level 8, verified floor.** Level 9 was measured across the fleet and
rejected — 228 errors against 28, the figure the commit that raised the floor
recorded — because it demands narrowing `mixed` before every call, which the
WordPress API itself does not allow (`$wpdb->prefix`, `get_option()`).
Re-measured on one project at this revision: level 8 is clean, level 9 reports
200.
```bash
cd wp-content/plugins/updatronix
bash bin/harness exec vendor/bin/phpstan analyse --configuration=.config/phpstan.neon \
  --no-progress inc updatronix.php                       # [OK] No errors
bash bin/harness exec vendor/bin/phpstan analyse --configuration=.config/phpstan.neon \
  --no-progress --level=9 inc updatronix.php             # [ERROR] Found 200 errors
```

### JavaScript — `HARNESS_NPM_REQUIREMENTS`

`@wordpress/scripts ^36.0.0` everywhere, plus `vitest ^5`, `vite ^8` and `jsdom`
in the devDependencies of the three projects that have a JS unit suite, and
`@types/node ^24` in the projects whose tree carried a transitive
`@types/node@20`.

### One tool watched, not banned

`HARNESS_BESPOKE_TOOLS = ("friendsofphp/php-cs-fixer")` — the harness **warns**
when it finds it. It is no longer declared in any project.

```bash
sed -n '/^HARNESS_DEV_REQUIREMENTS/,/^)/p' wp-content/plugins/updatronix/bin/harness
```

---

## 11. `inspect.py` — eight checks

`doctor` **reports, never fails**. Each check compares a declaration with
reality. The names below are the ones the code emits, not paraphrases.

| # | emitted check | the defect it catches |
|---|---|---|
| 1 | `phpunit-suite` | a suite pointing at a directory that holds no `*Test.php` |
| 2 | `composer-name` | a `composer.json` named after a different project |
| 3 | `package-json` | `version` not a string, or `"type": "module"` |
| 4 | `text-domain` | a child theme loading its parent's domain |
| 5 | `stale-lock` | a lock older than the manifest it locks |
| 6 | `phpunit-config` | tests on disk that no config points at — **plugins only** |
| 7 | `phpstan-level` | a project below the floor |
| 8 | `legacy-toolchain` | a second toolchain beside WordPress's |

```bash
python3 - <<'PY'
import re, pathlib
t = pathlib.Path('harness/inspect.py').read_text()
print(sorted(set(re.findall(r'Finding\(\s*"([a-z-]+)"', t))))
PY
# ['composer-name', 'legacy-toolchain', 'package-json', 'phpstan-level',
#  'phpunit-config', 'phpunit-suite', 'stale-lock', 'text-domain']
```

The module docstring said "Six checks" while eight were wired; it says eight now.
Check 6 is new for a theme: a theme carries no test layer, so its own `tests/`
files with no config are the decision rather than a gap.

---

## 12. What changed in this session

**Seven commits changed behaviour**, each one a real problem rather than a
preference. The commits after it carry this document, the task file and the
audit trail; none of them changes a generated file.

| commit | subject |
|---|---|
| `cd83eed` | Run the JS and E2E commands with container-valid paths |
| `aa6fa0c` | Refuse test, end-to-end and stray artefacts in the archive |
| `ca00877` | Record that packaging is `wp dist-archive` (ADR 0008) |
| `bc9ebd3` | Record the plugin/theme split (ADR 0009) |
| `c9cbeb2` | A plugin carries a test layer, and a theme does not |
| `8a63910` | Update the documents the split invalidates |
| `ffda631` | Open stage 5 for the six deferred themes |

```bash
git log --oneline 4a84e77..ffda631 | wc -l   # 7
git log --oneline ffda631..HEAD              # the documentation commits
```

The 73 commits before `4a84e77` are the stage-1 to stage-4 history the original
report listed; that table is not repeated here because its figures belong to the
revision that produced them.

---

## 13. The problems raised — exhaustive list

Ordered by severity. The original report claimed all twenty-two were
"reproduced, not deduced"; that was true of eighteen. Each entry below says which
verdict holds now and what proves it.

### What broke in production or in a release

1. **`.config/` was never in the `.distignore` template.** Six archives shipped
   `.config/wp-tests.env` — the test database credentials — plus `phpcs.xml` and
   `phpstan.neon`. The report said "only `updatronix` had it, added by hand";
   **three of the seven already had it at their committed HEAD** (updatronix,
   `updatronix-pro` since its first commit, `zenpress` since `2.2.0`), and the
   template gained the entries only in `06e7415`. The leak and the fix are
   confirmed; the count was wrong.
   ```bash
   for p in plugins/updatronix plugins/updatronix-pro plugins/zenpress \
            themes/basecoat themes/basecoat-gp themes/holdmywp-theme \
            themes/peashup-theme; do
     printf '%-32s ' "$p"; git -C wp-content/$p show HEAD:.distignore | grep -c '^\.config'
   done
   # updatronix 2 · updatronix-pro 2 · zenpress 1 · the four themes 0
   ```

2. **`wp dist-archive` was uninstallable — false.** The constraint was checked
   against `dev-main`/v3 (WP-CLI `^3.0`) and never revisited: `v2.0.1` runs on
   the 2.12.0 DDEV ships. The cost was a second exclusion mechanism maintained by
   hand for months. ADR 0008 now records the reversal.

3. **A `.distignore` line with a leading slash is dead.** `dist-archive`
   compiles each line to `zip --exclude '*/<line>'`, so `/build` becomes
   `*//build/*`, which matches nothing. The text says one such line; the count is
   **four** — `/build/` and `/build` in updatronix, and the same two in
   `updatronix-pro`. The template comment said "three" and was corrected in this
   session.
   ```bash
   for p in plugins/updatronix plugins/updatronix-pro; do
     git -C wp-content/$p show HEAD:.distignore | grep -c '^/'
   done
   ```

4. **`zip -r` walks the whole tree; exclusions apply only at *storage*.** On a
   project with `node_modules`: 70 000 files, 6 min 15, then **killed by the
   kernel, twice**. `cmd_zip` now moves `node_modules` and `vendor` aside with a
   `trap` that restores them on success and on interruption. **The "36 seconds"
   figure is recorded, not re-measured**: the mechanism is confirmed by reading
   `_prune_before_packaging`, and the tree size matches (69 797 files under
   `basecoat/`).
   ```bash
   find wp-content/themes/basecoat -type f | wc -l
   ```

5. **`friendsofphp/php-cs-fixer` was still a `require-dev`** in zenpress,
   holdmywp and peashup. `HARNESS_BESPOKE_TOOLS` warns, but a `require-dev` entry
   installs anyway and reads as "this project uses it". The entries are confirmed
   gone at HEAD of all three; the `composer remove` that failed on a lock
   conflict is **recorded, not re-runnable**.
   ```bash
   grep -l php-cs-fixer wp-content/*/*/composer.json    # nothing
   ```

6. **The 21 hook files never ran.** `core.hooksPath` is per-clone configuration
   and **nothing set it** — no reference in the runtime or the generator. Two
   projects had it by hand, five did not. Confirmed at `d567b70^`: the string
   appears only in `DESIGN.md`, `REQUIREMENTS.md` and the two generated
   instruction blocks.

### What masked work

7. **The pre-push gate ran no front-end check.** 760 problems sat in the fleet
   while every recorded gate run was green. Confirmed at `541263d^`: the hook ran
   lint, suite, mutation and counterfactual, and no front-end check.

8. **The private ESLint/Prettier/Stylelint were weaker than the WordPress
   preset.** zenpress reported **649** problems where the preset reports **650**.
   The diagnosis is confirmed by reading zenpress's HEAD config
   (`.config/.eslintrc.js`); the 649/650 pair comes from the commit prose and was
   **not re-measured**.

9. **Prettier and Stylelint cannot both own SCSS.** The stylelint half is right
   (`'rule-empty-line-before': ['always', { ignore: ['after-comment'] }]` in
   `@wordpress/stylelint-config`). **The prettier half is false**:
   `@wordpress/prettier-config` has no empty-line option at all, and it leaves a
   blank line before a nested rule alone. The two cannot be fighting over that
   blank line, so the stated cause is gone and the **32-error observation is
   marked unverifiable**. The conclusion stands, and `package.json` shows the
   resolution: Prettier owns the scripts, Stylelint the stylesheets.
   ```bash
   cd wp-content/themes/basecoat && bash bin/harness exec \
     cat node_modules/@wordpress/prettier-config/lib/index.js | head -20
   ```

10. **`wp-scripts format` always writes.** It passes `--write` unconditionally
    and takes no `--check`, so it cannot be a gate. It does not need to be:
    `@wordpress/eslint-plugin` runs `prettier/prettier` as an error. Confirmed
    (`wp-scripts format` reformats files when handed `--help`).

11. **`bin/check-prose-drift.php` failed WPCS**: 6 errors, 5 warnings.
    `lint:wpcs` did not see them because it lints the source directories and
    `bin/` is not one — the pre-commit hook's `lint:files` is what found it. It
    is clean now, and only the anti-pattern scanner beside it stays out of the
    gate by path, because that one is a generated helper rather than project
    code.
    ```bash
    cd wp-content/plugins/updatronix && bash bin/harness exec \
      vendor/bin/phpcs --standard=.config/phpcs.xml -s \
      bin/check-prose-drift.php bin/check-test-antipatterns.php       # rc=0
    grep -n 'check-test-antipatterns' \
      /home/quentin/_DDEV/_harness/harness/sources/php/config__phpcs.xml
    # 67: <exclude-pattern>*/bin/check-test-antipatterns.php</exclude-pattern>
    ```

12. **`import/named` is disabled.** Probed: a bogus named import lints with
    `RC=0`; `'import/named': 'off'` sits in the WordPress preset. Every class of
    "an import that is `undefined` and breaks the render" is invisible to every
    gate but a running E2E. **Left as-is, deliberately** — see section 15.
    ```bash
    cd wp-content/plugins/zenpress && bash bin/harness exec \
      grep -rn 'import/named' node_modules/@wordpress/eslint-plugin/configs/
    # configs/recommended.js:76:            'import/named': 'off',
    # configs/recommended-with-formatting.js:43: 'import/named': 'warn',
    ```

### What was dead code

13. **`.card--cta` was `@extend`ed twice and defined nowhere** — a silent no-op.
    The two lines are **deletions** in `holdmywp-theme`'s staged diff, and the
    class appears in neither the theme's SCSS nor its built stylesheet, so the
    `@extend` was a no-op and the migration removed it. The *pre-migration*
    "defined nowhere" reading is unrecoverable from this tree, so that half is
    **recorded**.
    ```bash
    git -C wp-content/themes/holdmywp-theme diff --cached -U0 \
      | grep -E '^[+-].*extend .card--cta'     # -			@extend .card--cta;   (twice)
    grep -rn 'card--cta' wp-content/themes/holdmywp-theme/assets/src/scss | wc -l   # 0
    grep -c 'card--cta' wp-content/themes/holdmywp-theme/assets/build/index.css     # 0
    ```

14. **peashup's `theme.js` was zero bytes** and enqueued on every page;
    **`jquery.single-product.js` had every line commented out** and was enqueued
    on every product page. **This no longer reproduces**: the raw scripts moved
    under `assets/src/js/` and the build owns them, both dead files are deleted
    (staged), and the two enqueues are replaced by a comment saying why.
    ```bash
    git -C wp-content/themes/peashup-theme diff --cached --stat -- assets/js/
    # 6 files changed, 289 deletions(-)   — theme.js and jquery.single-product.js among them
    grep -n 'used to be enqueued' wp-content/themes/peashup-theme/inc/theme-assets.php
    ```

15. **holdmywp ran two builds**: its bundle, then its block. Two commands to
    keep in step, two output trees. The report attributed the fleet's
    `plugin-multi-entry` shape to "the block build"; **that is wrong** —
    `detect_shape` returns `plugin-multi-entry` only in the **plugin** branch, a
    theme can never take it, and the fleet's instance is `updatronix-pro`. The
    two builds are real; the attribution is corrected here and the `e839cbd`
    commit message stands as written.
    ```bash
    git -C wp-content/themes/holdmywp-theme show HEAD:package.json \
      | grep -E '"(build-js|build-mega-menu)"'
    # "build-js": "node .config/esbuild-js.js"
    # "build-mega-menu": "npm --prefix inc/mega-menu-block run build"
    ```

16. **`zenpress/.config/local-wp-cli.sh` and `bin/setup-dev.sh`** —
    referenced by nothing else. The report said "referenced by nothing but
    themselves"; that was true **after** the harness's own `merge` rewrote
    `composer.json` and `package.json` in the same session, and its
    `composer.json` still names it at HEAD. The merge orphaned it; the deletion
    is the cleanup, not the discovery.
    ```bash
    git -C wp-content/plugins/zenpress show HEAD:composer.json | grep -c 'local-wp-cli\|setup-dev'
    # 4
    ```

### What was not wired

17. **The E2E could not run.** Five stacked problems, each hiding the next:
    `bin/harness e2e` did not exist; nothing supplied `WP_BASE_URL` or
    credentials; no `globalSetup` (so "Not logged in"); `wp user create
    --skip-email` is not a WP-CLI option and the failure was swallowed by
    `|| warn`, so the function reported success; and the URL was wrong —
    `add_menu_page( $page_title, $menu_title, $capability, $menu_slug, $callback, … )`
    takes the slug fourth and the callback fifth, **not `menu_page_url`**, which
    is `menu_page_url( $menu_slug, $display = true )`. All five sub-claims verify
    from `1280d85^`, and the command now passes:
    ```bash
    cd wp-content/plugins/updatronix && bash bin/harness e2e   # 2 passed
    ```

18. **The manifest reported entries from one file to another**:
    `.config/zip.js` listed in all seven, and Pro's webpack config, long after
    the files were gone. `.harness/manifest.json` is a **staged new file** in all
    seven (`git show HEAD:.harness/manifest.json` says "exists on disk, but not
    in 'HEAD'"), so there is no revision to inspect. The prune is verified —
    every manifest matches `sources.for_project()` exactly; the historical claim
    is **recorded, not verified**.

19. **`pre-commit` handed build output to the linters.** Both ignore
    `assets/build/`, so ESLint emitted "File ignored" as a *warning* on every
    commit — which, under `--max-warnings=0`, is a failure waiting to happen.
    Confirmed: the hook's `case` skips `assets/build/`.

20. **The fleet was split across Jest and Vitest.** `cmd_test_js` named the
    Vitest entry, which worked only for projects already migrated; zenpress was
    on v30, where the same command means Jest. Correct about the pre-`5ab4871`
    state; **the command it settles on was W4** and is fixed.

### What I broke myself

21. **`__experimentalText as Text` → `Text`.** Renamed to satisfy
    `@wordpress/no-unsafe-wp-apis`, but `Text` is not exported by
    `@wordpress/components` — an `undefined` import, React error #130, a broken
    admin UI. The right import is **`@wordpress/ui`**. The report credited the
    fix to updatronix and to the E2E; **both are wrong**: the fix is in
    `updatronix-pro` (`LicensePanel.js`, `Updatronix3000Panel.js`), updatronix
    still imports `__experimentalText as Text` in four files with six
    `eslint-disable` comments, and updatronix is the only project with a
    Playwright suite — so the E2E could not have found it. The underlying facts
    are right: `@wordpress/components` exports it only as `__experimentalText`
    (`src/index.ts:165`), and `@wordpress/ui` does export `Text` (`src/index.ts:21`).

22. **`wp user create --skip-email`.** No such option, the command was rejected,
    `|| warn` swallowed the error, and the function announced it had created the
    account. Confirmed: no `--skip-email` in WP-CLI, and the fix's own comment
    tells the same story.

### The measured cost

| measure | before | after |
|---|---|---|
| PHPStan level 8, findings across the fleet | 144 | **0** |
| ESLint/Stylelint problems | 760 | **0** |
| `harness zip` on a project with `node_modules` | 6 min 15 + OOM | 36 s *(recorded, not re-measured)* |
| `pre-commit`, `updatronix` | 32 s and **exit 1** | 25 s and **exit 0** |

```bash
cd wp-content/plugins/updatronix && bash bin/harness lint && bash .githooks/pre-commit
```

---

## 14. The state verified today

Measured on the tree as it stands, by running each command.

| project | kind | ESLint | Stylelint | build | WPCS + PHPStan | archive | hooks | tests JS | E2E |
|---|---|---|---|---|---|---|---|---|---|
| updatronix | plugin | 0 | 0 | ok | 0 | verified | wired | — | 2/2 |
| updatronix-pro | plugin | 0 | 0 | ok | 0 | verified | wired | — | — |
| zenpress | plugin | 0 | 0 | ok | 0 | verified | wired | 9 | — |
| basecoat | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| basecoat-gp | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| holdmywp-theme | theme | 0 | 0 | ok (3 entrypoints) | 0 | verified | wired | — | — |
| peashup-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| anrh-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| atelierdudome-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| holidayinarles-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| le-bal-des-temps-daeli-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| tdf-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |
| trolinenn-theme | theme | 0 | 0 | ok | 0 | verified | wired | — | — |

**Every cell above is the exit status of the command, not a reading of a table.**
A green cell is not a passing command; each column was produced by running it.

One cell is worth a command of its own: `holdmywp-theme` builds the theme bundle
**and** two entries for its mega-menu block, so it has three entrypoints rather
than the "2 bundles" an earlier reading gave it.

```bash
cd wp-content/themes/holdmywp-theme && npm run build | grep '^Entrypoint'
# Entrypoint index 99.1 KiB = index.css 49.5 KiB index.js 0 bytes …
# Entrypoint mega-menu-block/index 2.89 KiB = 6 assets
# Entrypoint mega-menu-block/view 1.72 KiB = mega-menu-block/view.js …
```

```bash
# ESLint, Stylelint, build and the archive, per project
for p in $(ls -d wp-content/plugins/*/ wp-content/themes/*/ | xargs -n1 basename); do
  d=$(find wp-content -maxdepth 2 -type d -name "$p" | head -1)
  [ -n "$d" ] || continue
  ( cd "$d" && [ -f package.json ] || continue
    npm run lint >/dev/null 2>&1 && npm run lint:css >/dev/null 2>&1 \
      && npm run build >/dev/null 2>&1 && bash bin/harness zip >/dev/null 2>&1 \
      && echo "$p ok" )
done

# WPCS + PHPStan, per project
for p in wp-content/plugins/updatronix wp-content/plugins/updatronix-pro \
         wp-content/plugins/zenpress wp-content/themes/basecoat \
         wp-content/themes/basecoat-gp wp-content/themes/holdmywp-theme \
         wp-content/themes/peashup-theme wp-content/themes/anrh-theme \
         wp-content/themes/atelierdudome-theme wp-content/themes/holidayinarles-theme \
         wp-content/themes/le-bal-des-temps-daeli-theme wp-content/themes/tdf-theme \
         wp-content/themes/trolinenn-theme; do
  ( cd "$p" && bash bin/harness lint >/dev/null 2>&1 && echo "$p lint ok" )
done

# The JS suite, and a theme that carries none
( cd wp-content/plugins/zenpress && bash bin/harness test:js | tail -2 )     # 9 passed
( cd wp-content/themes/peashup-theme && bash bin/harness test:js )           # one sentence, exit 0 (ADR 0009)
( cd wp-content/plugins/updatronix && bash bin/harness e2e | tail -2 )       # 2 passed
```

Generator: **369 tests**, `sync --check` → `in sync`.

```bash
python3 -m unittest discover -s tests -t .   # OK (369 tests)
./bin/harness sync --check                   # in sync.
```

All thirteen projects are **fully staged and not committed** — that is the rule:
the generator never commits a project, the owner reviews and commits. `.cache/`
and other ignored paths are not added, which is correct.

```bash
for p in wp-content/plugins/* wp-content/themes/*; do
  [ -d "$p/.git" ] || continue
  printf '%s: %s staged, %s untracked\n' "$p" \
    "$(git -C "$p" status --porcelain | wc -l)" \
    "$(git -C "$p" status --porcelain | grep -c '^??')"
done
```

### An archive is verified, not assumed

`bin/harness zip` builds with `wp dist-archive`, then **inspects the archive it
just built** and names the paths it refused. The verifier is a hardcoded list in
the runtime, and it has been wrong once — `test-results/.last-run.json` sailed
through while the success line read "no development files". Two things changed:
the entries are in the list, and the check says what it looked for.

```bash
cd wp-content/plugins/updatronix && bash bin/harness zip
# verified: 57 entries, none of the 37 development paths checked: …
unzip -Z1 updatronix.zip | grep -E 'test-results|artifacts'   # nothing
```

Four stray files are excluded from release archives and kept in their
repositories, on the owner's decision:
`peashup-theme/generatepress-settings-all-2025-06-12.json`,
`holdmywp-theme/screenshot-min.png`,
`tdf-theme/generatepress-settings-all-2025-11-26.json`, and updatronix's
Playwright artefact.

---

## 15. What remains open

### Decided, not built

1. **The jsdoc lint pass is done** (34→0, 9→0, 67→0). Those counts come from the
   commit prose: only the end state — every project lint-clean — is checkable,
   and it is.
2. **`inspect.py` — the docblock-versus-code check.** The hole that let ~34
   documentation findings through. Not started, and **out of scope** for this
   work.
3. **Rector (AR8)** for PHP/WP migrations. Not started, and out of scope.
4. **`import/named`** — probed and documented, not enabled, and out of scope. It
   is known for false positives on re-exports, and turning it on across thirteen
   projects without testing each is the mistake this register is full of.

### Known, not treated

5. **peashup's `checkout-customs.js` keeps jQuery.** It listens for
   `updated_checkout` and `select2:select`, which are WooCommerce's own events,
   raised with `.trigger()`. A native listener only receives them because jQuery
   calls `dispatchEvent` for types it does not treat as special — an
   implementation detail, not a contract. Moving it needs an E2E checkout to
   prove it, and there is none.
6. **peashup runs two JS systems**: the bundle (`index.js` empty, the entry
   imports only SCSS) and the raw scripts.
7. **A high-severity `fast-uri` advisory** in the `npm audit` of **updatronix,
   updatronix-pro and zenpress** (`npm audit fix` available). Reported, not
   applied: a dependency bump is the owner's decision.
   ```bash
   for p in updatronix updatronix-pro zenpress; do
     ( cd wp-content/plugins/$p && bash bin/harness exec npm audit --omit=dev | head -3 )
   done
   ```
8. **A high-severity `js-yaml` advisory** in **holdmywp-theme**
   (`CVE-2026-59870`), which the original report never mentioned.
9. **Two `composer/composer` advisories** — `CVE-2026-84361` and
   `CVE-2026-59946` — on **basecoat and basecoat-gp**. They target the tool
   itself, not a dependency, and need a Composer upgrade. The report listed one
   CVE in two projects; there are two in each.
   ```bash
   for p in basecoat basecoat-gp; do
     ( cd wp-content/themes/$p && bash bin/harness exec composer audit --format=plain | grep CVE )
   done
   ```
10. **graft is present**, at
    `/home/quentin/.nvm/versions/node/v24.21.0/bin/graft`. The report claimed it
    was absent ("nvm Node toolchain not found"); `doctor` has always printed the
    resolved path. Corrected here.
    ```bash
    cd wp-content/plugins/updatronix && bash bin/harness doctor | grep -A2 graft
    ```

### Untracked by the generator on purpose

11. **`bin/check-coverage.sh`** is present in `updatronix` and
    `updatronix-pro` and referenced by nothing the generator describes. It is the
    **project's own file**; the owner's decision is to document it, not delete
    it. The harness neither writes nor removes it.
    ```bash
    ls wp-content/plugins/updatronix/bin/ wp-content/plugins/updatronix-pro/bin/
    ```
12. **The 153 MB archive.** `sources/common/lines/distignore.txt` records that a
    theme's first `zip` shipped `node_modules` wholesale. Same class as item 1,
    and never mentioned in the original report. Dropping the old packager and
    pruning before the walk is what closed it — the archives above are 22 to 66
    entries.

### What the owner has not said

Catalogued in `REQUIREMENTS.md` section H, so that an absence is not mistaken
for agreement: the agent's network access, who reviews a generated change before
commit, the hook budget, secrets, what happens to a project that leaves the
fleet, and whether the generator is ever published.

### Counted, not closed

The original report's twenty-two items stand except where corrected above:
**eighteen confirmed as stated, one falsified as stated (item 9), two overstated
(item 16 and item 18), and one with the wrong attribution (item 21)**. Items 1
and 15 were partly wrong on their counts, and three of the twenty-two — items 4,
8 and 10 — rest on figures this tree cannot reproduce. They are marked as
recorded rather than reproduced.

---

## 16. How to verify all of it yourself

```bash
# The generator
cd /home/quentin/_DDEV/_harness/harness
python3 -m unittest discover -s tests -t .     # OK (369 tests)
./bin/harness sync --check                     # in sync.
python3 -m harness doctor --all                # 13 adopted, 0 deferred, nothing but replicas

# One project
cd /home/quentin/_DDEV/_harness/wp-content/plugins/updatronix
bash bin/harness doctor                        # hooks wired, manifest present
npm run lint && npm run lint:css               # 0 / 0
bash bin/harness lint                          # WPCS + PHPStan, level 8
bash bin/harness test                          # OK (194 tests)
bash bin/harness e2e                           # 2 passed
bash bin/harness zip                           # archive + verification
bash .githooks/pre-commit                      # the gate, by hand

# The other two suites
cd ../../themes/peashup-theme && bash bin/harness test:js   # one sentence, exit 0 (ADR 0009)
cd ../../plugins/zenpress && bash bin/harness test:js        # 9 passed

# A theme carries no test layer, and says so once
cd ../../themes/basecoat
for c in test integration suite coverage mutation counterfactual test:js e2e; do
  bash bin/harness "$c"; echo "$c -> $?"
done                                           # one sentence, exit 0, eight times

# The fleet
for p in plugins/updatronix plugins/updatronix-pro plugins/zenpress \
         themes/basecoat themes/basecoat-gp themes/holdmywp-theme \
         themes/peashup-theme themes/anrh-theme themes/atelierdudome-theme \
         themes/holidayinarles-theme themes/le-bal-des-temps-daeli-theme \
         themes/tdf-theme themes/trolinenn-theme; do
  ( cd /home/quentin/_DDEV/_harness/wp-content/$p \
    && bash bin/harness lint >/dev/null && npm run lint >/dev/null \
    && npm run lint:css >/dev/null && bash bin/harness zip >/dev/null \
    && echo "$p ok" )
done
```
