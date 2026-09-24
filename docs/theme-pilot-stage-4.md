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

## Two defects the pilot found before nine themes repeated them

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

## Open

- `holdmywp-theme` is synced but not yet linted beyond the sync itself.
- Neither theme has `wp-coding-standards/wpcs`, `phpunit/phpunit`,
  `yoast/phpunit-polyfills` or `infection/infection` in `composer.json`, and both
  still carry `friendsofphp/php-cs-fixer` for D8 to remove. Installing these by
  hand per project is the copy-paste the harness exists to remove — `setup`
  should ensure the dev toolchain rather than print a `composer require` line.
- The build migration, esbuild to `@wordpress/scripts`, has not started.
