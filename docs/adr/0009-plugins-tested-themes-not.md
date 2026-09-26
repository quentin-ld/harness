# ADR 0009 — a plugin carries a test layer, a theme does not

Status: accepted
Supersedes: the parts of the stage-4 theme pilot that added a test layer to themes
Relates to: DESIGN.md sections 4, 5 and 6; `MANIFEST.md` sections 2 and 3

## Context

Stage 4 gave every theme a test layer, deliberately, and the reasoning is
recorded in `sources.py` and in `MANIFEST.md` §2:

> Themes only, and deliberately. A plugin's bootstrap requires its main file on
> `muplugins_loaded` and needs nothing from wp-content; a theme has to be
> switched to, which is a different file with a different job. The three plugins
> have working hand-written ones and this does not touch them.
>
> Before these existed, a theme could not have tests at all: `setup` had no
> bootstrap to point PHPUnit at, and no suite for it to run.

Two templates were added for it — `tests/bootstrap.php` and
`.config/phpunit.integration.xml.dist` — and the stage-4 note
(`docs/theme-pilot-stage-4.md`) names the shape of the discovery behind them:

> the harness was built for plugins, and every theme-shaped assumption in it was
> invisible until a theme ran it.

That was true, and it was the right call **for the question stage 4 was asking**:
can the harness onboard a theme at all? The answer was no — three templates were
plugin-scoped, `functions.php` was invisible to every gate, `setup` could not
provision a theme, and a theme could never have had a test however well it was
written. Fixing that meant giving themes the same test machinery plugins have.

**What stage 4 did not ask is whether a theme should have one.** It should not,
and the owner has now decided so directly:

> a plugin gets the full harness — lint, specialised agents, contextual tests. A
> theme gets everything too, **except the contextual tests**: no generated test
> scaffolds, no anti-tautology gates, no E2E or JS suites.

The reasoning the stage-4 comment gives is about *plumbing* — a theme needs a
different bootstrap because it has to be switched on. It is a correct statement
about how a theme's bootstrap must be written and it says nothing about whether
one should exist. The decision to generate one was a decision to make the
plumbing possible, and it was taken while the plumbing was the blocker. With the
plumbing proven, the question is the ordinary one — does this project earn a
contextual test layer? — and for a theme the owner's answer is no.

There is a second reason, and it is the one that makes the reversal cheap rather
than merely allowed. A theme's PHP is, by WordPress convention, procedural; its
logic is largely WordPress's own; and it has no unit-testable surface that is not
better covered by the browser the theme actually renders in. The stage-3 note on
zenpress already recorded this for a procedural plugin: Infection builds mutants
for **class methods only**, so a project written as global functions produces no
mutants whatever its coverage, and no amount of testing changes that
(`docs/adr/0006`). A theme inherits the same structural limit. Stage 4's pilot
found one theme with a class — `holdmywp-theme`, 33 of them — and nine without.
So the anti-tautology gate the test layer exists to feed is unavailable to nine
themes out of ten, and the integration suite it would run is a real WordPress
install asserting that WordPress behaves as WordPress does.

## Decision

**A plugin keeps the test layer. A theme does not carry one.**

A plugin keeps, unchanged, WPCS + PHPStan (level 8 floor) + ESLint + Stylelint +
the build, the twelve fleet skills, `bin/install-wp-tests.sh`, `infection.json5`,
the integration suite, the E2E suite, the JS unit suite, and `mutation` +
`counterfactual` in `pre-push`.

A theme keeps the runtime, the three git hooks, the twelve skills, `AGENTS.md`,
`workflow.md`, `README.md`, the merges, `.distignore`, `.gitignore`,
`.config/phpcs.xml`, `.config/phpcs-project.xml`, both `bin/check-*.php` scripts,
the site control plane, and **every lint gate**. It loses:

- the two generated scaffolds, `tests/bootstrap.php` and
  `.config/phpunit.integration.xml.dist`;
- `tests/js/` and `tests/e2e/` — never scaffolded, never required;
- `bin/install-wp-tests.sh`;
- `infection.json5` (its condition was a PHPUnit directory, and a theme no longer
  has one);
- the WordPress test stack in `setup`;
- `mutation` and `counterfactual` in `pre-push`;
- the test halves of the generated `package.json` and `composer.json` scripts.

**The runtime says it in exactly one place.** Eight commands — `test`,
`integration`, `suite`, `coverage`, `mutation`, `counterfactual`, `test:js` and
`e2e` — and `setup`'s test-stack step all ask one guard whether the project
carries a test layer, and print one sentence and exit 0 when it does not. A gate
that fails for the sole reason that a decision removed its subject is a gate
people turn off; the guard is what keeps the decision from looking like an error.

The three plugins' `tests/bootstrap.php` are **hand-written project files**. The
generator never wrote them and does not start.

## Consequences

- `sources.py` loses two declarations and `docs/MANIFEST.md` §2's sources table
  with them. The two scaffolds are removed from the four adopted themes by hand,
  as a migration step — a generated source's absence does not delete a file that
  is already on disk, and the sync engine has no removal step by design.
- **The stage-4 comment in `sources.py` argued the opposite decision and was
  rewritten, not deleted.** It is contract text: a reader who finds it next year
  must find why the scaffolds went, not a stale argument for keeping them. The
  same paragraph is corrected in `MANIFEST.md` §2.
- `PROJECT_KIND` is now load-bearing in the templates. The hooks branch on it
  (`{{PROJECT_KIND}}` in the rendered bash) rather than asking the runtime,
  because a hook that captured the guard's sentence into `$SUITE` would then run
  it as a command. The merges branch on it through `scope`, with a plugin variant
  and a theme variant of each script file.
- The project-authored test files already in the four adopted themes
  (`tests/Integration/*.php`, and `tests/js/` in peashup-theme) are left in their
  repositories. The decision removes the *layer*, not the files: the harness does
  not run them, and deleting a project's own work is the project's call, not the
  generator's. `doctor` no longer reports a missing suite for a theme.
- Nine of the ten themes are affected — the six deferred themes are migrated to
  stage 5 without a test layer, and the four adopted ones lose the two scaffolds.
- The gate table in DESIGN.md §4 and the anti-tautology section §5 describe
  plugins; a theme's `pre-commit` is staged lint, a theme's `pre-push` is the
  full lint, and a theme's `pre-release` is lint + i18n + packaging.

## Proof

Per project, on the tree as it stands after the split:

```bash
cd wp-content/<theme>
for c in test mutation counterfactual test:js e2e; do bash bin/harness $c; echo "$c -> $?"; done
# each prints one sentence and exits 0
python3 -m harness doctor --all        # no "no tests/ directory" for a theme
./bin/harness sync --check             # in sync
```

`tests/test_sources.py` asserts the two scaffolds are declared for no kind and
that a theme receives neither; `tests/test_runtime.py` asserts the guard exists
and that the eight commands use it; `tests/test_sync.py` asserts a theme's merged
scripts carry no test command.

## Rejected alternatives

**Keep the scaffolds and make the gate optional per project.** Then "the fleet
is aligned" stops being true: two themes would differ from eight, and nothing
would say which shape is the fleet's. The owner's decision is about the shape.

**Give a theme the scaffolds but not the gate that runs them.** That is how a
project ends up with a `tests/` directory nobody executes — the exact defect
`MANIFEST.md` §5 catalogues, and the reason `_tests_directory_without_a_config`
and the empty-suite guard exist at all.

**Delete the four adopted themes' own test files too.** Rejected: the decision is
about what the harness generates and runs. A project's own work is the project's,
and the generator does not delete work it did not write. The absence of a test
layer is expressed by the harness refusing to run one, not by deleting files.
