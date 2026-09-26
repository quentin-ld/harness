# wp-harness — design

Generator, registry and skill distillery that produces and maintains the agent
harness of every WordPress project on this machine.

Status: **frozen** (round 1 + round 2). Changing a decision below requires a new
entry in `docs/adr/`, not an edit in place.

---

## 0. The constraint that shapes everything

The owner is the only person who has this repository. Every other developer
clones **one** project and must be able to build, lint, test, translate and
package it **without ever seeing this repo**.

Consequences, and they are non-negotiable:

- Projects never reference the generator. No symlinks, no `../harness`
  paths, no cross-project inheritance. Not even in a message: the one
  place an absolute path survived was a `fail` string in the generated
  `bin/harness`, which is how a rule gets quietly relaxed.
- Everything a project needs is **materialised** into it and committed.
- This repo is a **generator + registry + distillery** for the owner. It is
  never a runtime dependency of a project.

This is why `updatronix-pro`'s current `../updatronix/AGENTS.md` inheritance is
a **bug to fix**, not a pattern to replicate: a developer who clones
`updatronix-pro` alone gets a broken pointer.

---

## 1. Layers

```
~/_DDEV/_harness/harness/           the generator (owner only, private repo)
        │  render + write
        ▼
project repo  (e.g. updatronix)     self-contained, committed, standalone
   ├── bin/harness                  generated runtime, bash, no deps
   ├── .harness/manifest.json       what the generator owns + content hashes
   ├── .agents/                     canonical skills, templates, docs
   ├── .reasonix/skills/            generated from .agents/skills
   ├── .githooks/                   generated, wired via core.hooksPath
   └── .config/                     tooling configuration
```

Two runtimes, deliberately different:

| | language | who runs it | why |
|---|---|---|---|
| `harness` (this repo) | Python 3.11+, stdlib only | the owner | file generation, drift detection, skill I/O, registry |
| `bin/harness` (in projects) | bash | any developer | must work with zero installs, in DDEV or LocalWP or the host |

Python is used where the artifact is *management*; bash where the artifact must
*run anywhere*. A project never needs Python.

---

## 2. Ownership classes

`harness sync` writes files, and it must never destroy hand-written work. Every
managed file is assigned exactly one class:

| class | behaviour | example |
|---|---|---|
| `owned` | fully generated; hand edits are overwritten | `bin/harness`, `.githooks/*`, `.reasonix/skills/**` |
| `block` | only the region between `<!-- harness:start -->` / `<!-- harness:end -->` is rewritten | `AGENTS.md`, `workflow.md`, `README.md` |
| `merge` | a declared set of keys is merged into a structured file, everything else is untouched | `composer.json` `scripts`, `package.json` `scripts` |
| `adopt` | never written; only checked against a policy and reported as drift | `.config/phpstan.neon`, `.distignore` |
| `seed` | written once if absent, then the project's; never rewritten, never drift | `.config/phpcs-project.xml`, `README.md` |

The `block` class already exists in these repos as `<!-- graft:start -->`; it is
generalised, not invented.

One destination carries **two** sources when they are ordered rather than
competing. `README.md` is `seed`ed once with a skeleton — a project with no
README has no onboarding at all — and the marked region inside it is then
`block`-managed. The skeleton is written first on purpose, because the block
fills the empty markers it leaves behind, and a test asserts that order. Any
other pair on one destination is two sources disagreeing about one file.

A `block` written into a document that has no region yet lands where a reader
would look for it: before the earliest of `## Support`, `## Contributing`,
`## License` or `## Changelog` if the document has one, appended only when it
does not. Appending put the development section of a README after its colophon,
where it read as an afterthought.

---

## 3. Backend resolution (DDEV first, LocalWP fallback)

Every command resolves an execution backend before running anything:

```
1. .ddev/config.yaml present AND ddev responds   -> ddev exec  (preferred)
2. ~/.config/Local/sites.json matches this root  -> Local shell environment
3. otherwise                                     -> host shell
```

- DDEV is the target platform. LocalWP is a **compatibility floor**, not a
  second implementation: the fallback reuses the existing
  `.config/local-wp-cli.sh` resolution logic, it does not fork it.
- `php`, `composer`, `node`, `npm`, `wp` all resolve through the backend. The
  host is never used implicitly.
- One command is exempt: **graft runs on the host**, because it is an
  nvm-installed Node binary (`~/.nvm/versions/node/*/bin/graft`) that does not
  exist inside the container. The runtime resolves the newest nvm node
  explicitly instead of trusting `PATH` — a bare `graft` is invisible to an
  agent whose shell never sourced nvm.

---

## 4. Gates (no external CI for verification)

Verification is local-only. GitHub Actions keeps exactly one job: the
WordPress.org deploy on release.

Three stages, wired through `.githooks/` + `core.hooksPath`:

| stage | budget | contents |
|---|---|---|
| `pre-commit` | < 10 s | lint on staged files only, AST anti-pattern scan, unit tests covering the staged files |
| `pre-push` | < 90 s | WPCS + PHPStan on the diff, full unit suite, Infection restricted to the diff |
| `pre-release` | unbounded | integration suite, PHP matrix, coverage, Plugin Check, i18n, packaging |

**These describe a plugin.** A theme carries no test layer (ADR 0009): its
`pre-commit` is staged lint and the anti-pattern scan, its `pre-push` is the
full lint, and its `pre-release` is the full lint, i18n and packaging. A theme
still receives all three hooks; each branches on `PROJECT_KIND`, rendered into
it, rather than asking the runtime.

Hooks are bash, not Husky: Husky needs `node_modules` in every repo, and the
project toolchain lives inside DDEV. `.githooks/` is committed and works for a
standalone developer with one setup command.

---

## 5. Anti-tautology rules (machine-enforced)

A test that cannot fail is worse than no test, because it reports coverage.

**This section describes a plugin.** A theme carries no test layer (ADR 0009),
so it has no anti-tautology gate to enforce these rules on — the runtime says so
in one place, `_require_test_layer`, and the hooks branch on `PROJECT_KIND`
rather than running a suite that carries nothing.

Enforced by tooling, not by prose:

- **Infection PHP on the diff only** (`--git-diff-lines`), `minMsi: 70`,
  scoped to changed files. Never global at the start.
- **AST bans** (deterministic, no LLM): `assertTrue(true)`,
  `assertFalse(false)`, `assertNotNull` on a literal, `markTestSkipped()` with
  no reason, `expectException()` with no message, assertions inside a
  `try { } catch { }`.
- **Hand-written WordPress stubs are banned in the integration suite.** The
  unit suite may stub, but the stub file is generated from the real signatures
  and reviewed, never typed by hand. The integration suite loads real core.
- **A test that survives a mutation is a finding**, not a warning.

**The gate has a structural limit, measured on 2026-09-24.** Infection builds
mutants only for **class methods**: its `ReflectionVisitor` returns early when no
class is in scope ("No need to traverse outside of classes"), so a plain
function's body is never eligible. A project written as global functions
therefore produces no mutants at all, whatever its coverage, and no amount of
testing changes it.

| project (source) | files | with a class |
|---|---|---|
| `updatronix/inc` | 33 | 23 (69%) |
| `updatronix-pro/inc` | 14 | 11 (78%) |
| `zenpress/inc` | 90 | 4 (4%) |
| `holdmywp-theme` | 55 | 33 (60%) |
| the other **9 themes** | | **0** |

`bin/harness mutation` says so when it finds nothing to mutate, rather than
letting Infection report "Improve your tests!" for a gap the tests cannot
express. See `docs/adr/0006`.

**`bin/harness counterfactual` is the mechanism for the code Infection cannot
reach.** It substitutes one token on one changed line of the diff, runs the
fastest suite that has tests, and reverts — in a `trap`, because it edits source
files. If the suite still passes, nothing it asserts depended on that line.

It is deliberately blunt and weaker than Infection: Infection rewrites an AST
node and knows the mutant parses, this rewrites text and has to check, so `php
-l` runs after each substitution and a mutation that does not parse is
discarded rather than counted as a kill. The patterns are the unambiguous ones;
bare `<` and `>` are absent because they also occur in `=>` and `->`.

**It is wired into `pre-push`, next to `mutation`.** The two hand over to each
other: when Infection has nothing to judge it says so and exits 0, and
`counterfactual` answers for the lines the suite does execute. Without that
split the gate was impossible to satisfy — zenpress generated zero mutants and
could therefore never pass `pre-push`.

It asks only about lines **the coverage report marks as executed**, which is what
makes it a gate rather than a report. A mutation on a line nothing runs is not a
weak assertion, it is no test at all, and counting it as a survivor hides the
difference between "your suite is weak" and "your suite is absent". Measured:
without the filter zenpress read "12 survivors out of 12"; with it, "2 of 2
killed" and pass.

The one thing it still fails on, and it is not a threshold anyone invented: the
diff changes substitutable lines and the suite executes **none** of them. That is
a coverage finding, and it exits 1 rather than passing quietly.

Version constraints verified, not assumed: Infection `>= 0.32.7` for PHP 8.4,
supports PHPUnit 9 through 12, requires Xdebug/phpdbg/**pcov** plus
`pcntl`/`posix` in the container.

---

## 6. WordPress-native toolchain (maximum strictness)

The bespoke front-end layer is removed. Every project converges on:

| need | tool | replaces |
|---|---|---|
| JS/TS build | `@wordpress/scripts` | custom `esbuild*.js`, `build.js` |
| JS lint/format | `wp-scripts lint-js`, `wp-scripts format` | custom `eslint.js`, `prettier.config.js` |
| CSS lint | `wp-scripts lint-style` | custom `stylelintrc.json` |
| PHP standards | WPCS 3.x (`WordPress` ruleset, Core+Extra+Docs) | `php-cs-fixer` in themes |
| Static analysis | PHPStan max level + `szepeviktor/phpstan-wordpress` + strict, deprecation and bleeding-edge rules | `level: 6` / `level: 5` |
| i18n | `wp i18n make-pot` / `make-mo` / `make-json` / `make-php` via `ddev wp` | custom `i18n.js` |
| Packaging | `wp-scripts plugin-zip` (plugins), `wp dist-archive` (themes), driven by `.distignore` | custom `zip.js` |
| Plugin compliance | `wp plugin check` | (kept, moved off Local) |

PHPUnit stays on **9.6** on purpose. It is what `wordpress-tests-lib` and
`yoast/phpunit-polyfills` expect, it runs on PHP 8.1 through 8.4, and Infection
supports it. Moving to 10+ would drop the PHP 8.1 leg, which is the leg worth
having. Revisit only when PHP 8.1 support is dropped.

**Every tool in this table applies to a plugin and a theme alike, except the
test tooling.** A theme carries no test layer (ADR 0009), so it has no PHPUnit,
no Infection and no `bin/install-wp-tests.sh`; WPCS, PHPStan, ESLint, Stylelint,
the i18n commands and the packaging all apply unchanged.

Coverage uses **PCOV**, not Xdebug (roughly 10x faster). Xdebug stays available
on demand for step debugging, off by default.

---

## 7. Skill pipeline

The owner's skills are canonical in `.agents/skills/<name>/SKILL.md`, written in
an agent-agnostic frontmatter. `harness sync` generates `.reasonix/skills/<name>/SKILL.md`
from them. One text, several targets.

Third-party skills from skills.sh never land in a project directly:

```
harness skills search <query>    skills.sh HTTP API (npx skills needs node, absent on the host)
harness skills fetch <pkg>       into vendor/skills-cache, sha256 + provenance recorded
harness skills scan <pkg>        deterministic safety scan, no LLM
harness skills distill <pkg>     rewrite into house format with attribution
```

Only the distillate reaches `.agents/skills/`, and only `harness sync` reaches a
project. `install_source` requires a **direct `SKILL.md` URL**, not a GitHub
directory, so fetch resolves `owner/repo/skill` through the GitHub tree API
first.

External skills are treated as **untrusted input**: they are prompts that would
otherwise execute with the owner's permissions.

---

## 8. Documentation mirrors

`docs-library.md` (2.25 MB) and `wordpress-documentation-style-guide-consolidated.md`
(1.0 MB) move **out of the project repos** into this one, under
`mirrors/`. A project keeps only a short distilled extract of the rules it
actually applies.

Access is by lookup, never by load: `harness docs find "<query>"` returns ranked
excerpts with line references. An agent that opens a 2 MB mirror has destroyed
its own context.

The generators that build the mirrors (`build_*.py`) move here too, and gain
tests, so a broken rebuild is caught instead of silently shipping.

---

## 9. The harness harnesses itself

This repo is not exempt from its own rules. It gets:

- `AGENTS.md` with project facts, workflow and hard rules of its own.
- Its own skills, under `.agents/skills/`, for the tasks that are specific to
  running a fleet: `sync`, `doctor`, `distill`, `align`.
- `pytest` suites for every Python module, wired into its own `pre-commit`.
- `graft` indexing on the repo itself.
- `.githooks/` identical in shape to the ones it generates.

A generator that is not tested generates untested projects.

---

## 10. Rollout

| step | scope |
|---|---|
| 1 | this repo: generator, runtime, tests, own harness |
| 2 | `updatronix` + `updatronix-pro` (fix the cross-repo inheritance, port off LocalWP) |
| 3 | `zenpress` |
| 4 | the 10 themes (drop esbuild + php-cs-fixer, add the missing tests) |
| 5 | other DDEV sites and the LocalWP checkouts |

Nothing in a later step blocks an earlier one, and step 2 must be fully green
before step 3 starts. That is what keeps this from becoming a fifth maturity
tier.
