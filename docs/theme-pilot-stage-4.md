# Stage 4 pilot — two themes, and what adopting WPCS actually costs

Stage 4 opened with two themes rather than one, chosen from a survey of all ten.

| theme | php files | classes | theme.json | parent | last commit |
|---|---|---|---|---|---|
| **holdmywp-theme** | 69 | 33 | yes | — | 2026-09-16 |
| **peashup-theme** | 11 | 0 | no | generatepress | 2026-09-02 |
| anrh-theme | 14 | 0 | no | generatepress | 2026-09-23 |
| tdf-theme | 8 | 0 | no | generatepress | 2026-09-14 |
| le-bal-des-temps-daeli-theme | 11 | 0 | no | generatepress | 2026-04-13 |
| trolinenn-theme | 1 | 0 | yes | — | 2026-02-08 |
| basecoat | 7 | 0 | yes | — | 2026-01-17 |
| basecoat-gp | 7 | 0 | no | generatepress | 2026-01-17 |
| atelierdudome-theme | 5 | 0 | yes | twentytwentyfour | 2025-04-12 |
| holidayinarles-theme | 7 | 0 | no | homey | 2026-01-24 |

**Seven of the ten are child themes**, three are standalone, and exactly one
declares a class. So the dominant shape is a GeneratePress child theme, and
piloting one shape would have proved the pattern for a minority of the fleet.

`holidayinarles-theme` was the first choice and is not: it is a child of Homey,
last touched in January, and its toolchain predates the rest. It was synced once
and reverted exactly — it was clean at `9376497`, so every change belonged to
that sync and none of its own work was touched.

## Two defects the pilot found before eight themes repeated them

**`sources/` had three `plugin`-only templates.** `.config/phpcs.xml`,
`.config/phpcs-project.xml` and `infection.json5` were scoped to plugins, so a
theme received the runtime, the hooks and the skills — and none of the gates. A
theme needs the standard, the escape hatch and the infection config for exactly
the reasons a plugin does. They are `all` now, and the directory is named `php/`
rather than `plugin/`, because a template that applies to every project should
not be filed under one of them.

**`functions.php` was invisible.** `PROJECT_SOURCE_DIRS` is derived from
*subdirectories*, and a WordPress theme keeps `functions.php`, `header.php` and
`index.php` at the root. A theme's most important file was never linted, never
analysed, and — the part that matters most — never in the diff the
anti-tautology gate reads, because `counterfactual` built its git path filter
from the same list. `PROJECT_MAIN_FILE` does not cover it either: for a theme
that is `style.css`, which is the theme's identity rather than its code, and
handing a stylesheet to PHP_CodeSniffer is its own small disaster.

`_code_paths()` now defines the surface once — root-level PHP, the derived
source directories, `uninstall.php` when it exists — and `lint`, `phpstan` and
`counterfactual` all read it, so they cannot disagree about what the project is
made of.

## What adopting WPCS costs, measured

`peashup-theme` on its first run: **2997 problems in 8 files.**

| rule | count |
|---|---|
| `Generic.WhiteSpace.DisallowSpaceIndent.SpacesUsed` | 1068 |
| `PEAR.Functions.FunctionCallSignature.SpaceAfterOpenBracket` | 468 |
| `PEAR.Functions.FunctionCallSignature.SpaceBeforeCloseBracket` | 468 |
| `WordPress.WhiteSpace.ControlStructureSpacing.*` | 304 |
| `WordPress.WhiteSpace.OperatorSpacing.*` | 134 |

Those are not defects, they are a different house style. These themes were
formatted by `php-cs-fixer` with a PSR-12-shaped ruleset — spaces for
indentation, `foo($x)` rather than `foo( $x )` — and WPCS enforces the opposite.
**D8's "replace PHP-CS-Fixer with WPCS" is therefore a reformat, not a config
swap**, and it is worth saying so before nine themes are told to do it.

`phpcbf` took **2997 → 211 in 14 seconds** (93%). What survives is what a
formatter cannot decide:

| rule | count |
|---|---|
| `WordPress.PHP.YodaConditions.NotYoda` | 37 |
| `Squiz.Commenting.FunctionComment.Missing` | 28 |
| `Squiz.Commenting.InlineComment.InvalidEndChar` | 27 |
| `Squiz.Commenting.BlockComment.CloserSameLine` | 23 |
| **`WordPress.Security.EscapeOutput.OutputNotEscaped`** | **18** |
| **`WordPress.Security.NonceVerification.Missing`** | **11** |

The last two are not style. They are escaping and nonce findings that the
bespoke toolchain never looked for, and they are the reason WPCS is worth the
reformat rather than a reason to argue about tabs.

The shape is the same as zenpress's 204: comments and conventions first, a
residue of real semantics behind them. That run is the template for this one.

## holdmywp-theme — the standalone, class-bearing case

**15724 problems in 59 files** on the first run. That number is misleading, and
finding out why was worth the round: **13694 of it — 87% — was
`inc/plugin-update-checker/`**, the vendored Plugin Update Checker Library 5.7,
which carries its own `composer.json`, `composer.lock` and `license.txt`.

The generated ruleset already excludes `*/vendor/*`, which is where a
Composer-managed dependency usually lands. This one is vendored inside `inc/`,
which is precisely the case a generated standard cannot anticipate — so it went
into `.config/phpcs-project.xml`, the `seed`-class escape hatch built two rounds
ago for exactly this. **The exclusion survived a later `sync`**, which is the
first time that class has been exercised by a real project rather than by its
own tests.

| | before | after the exclusion | after `phpcbf` |
|---|---|---|---|
| problems | 15724 | **2030** | **358** |
| files | 59 | 18 | 18 |

The theme's own 2030 is the same shape as peashup's: `DisallowSpaceIndent` and
the PEAR bracket-spacing rules, because both were formatted by `php-cs-fixer`.
`phpcbf` took 82% of it, and what survives includes **35
`WordPress.WP.I18n.TextDomainMismatch`** — the theme calls `__()` with a text
domain that is not its own. Like peashup's escaping and nonce findings, that is
something the bespoke toolchain never looked for.

## What the pilot cost, and what it removed

`setup` could not onboard a theme at all. Four failures, each found by running
it rather than by reading it:

1. **`wp-coding-standards/wpcs` was not installed**, and neither was PHPUnit,
   Infection or the polyfills. `setup` now declares the toolchain the gates need
   and installs what is missing — the copy-paste this exists to remove.
2. **Composer needed an answer for two plugins.** It refuses to finish an
   install while one is undecided, and it fails *after* writing the lock file,
   so it reads as a broken dependency rather than a missing answer.
   `dealerdirect/phpcodesniffer-composer-installer` is `true`, because that is
   how WPCS registers its standard. `infection/extension-installer` is `false`:
   this fleet uses no Infection extensions, and running install-time code for a
   capability nothing needs is a poor trade.
3. **`composer require` failed on a lock conflict** that is not a conflict.
   php-cs-fixer accepts `sebastian/diff` `^4` through `^6`, but the lock held
   6.0.2 and PHPUnit 9.6 needs `^4.0.6`. A partial update refuses to move it;
   `--with-all-dependencies` is not optional.
4. **`bash: bin/install-wp-tests.sh: No such file or directory`.** That script
   is a project file the plugin carries and a theme does not. The step now runs
   only when the project declares an integration suite, which is the condition
   under which the script means anything.

The last one is worth stating plainly, because it is the shape of everything
this round found: **the harness was built for plugins, and every theme-shaped
assumption in it was invisible until a theme ran it.** Three `plugin`-scoped
templates, a path list that could not see `functions.php`, a Composer plugin
answer, a lock conflict, and a missing installer. None of them were reachable by
reading.

## Still open

- `holdmywp-theme`'s 358 remaining violations, including the 35 text-domain
  mismatches, which are a real defect rather than a style one.
- `setup` should carry the WP test installer rather than depend on a project
  file, so a theme with integration tests can be onboarded without one.
- The build migration, esbuild to `@wordpress/scripts`, has not started.
