# ADR 0017 — the toolchain is pushed to its published maximum

Status: accepted
Relates to: DESIGN.md section 6; docs/TOOLCHAIN.md "The floor" and "Raising the floor"

## Context

The floor installs the strict rulesets in every project, and the generated
configuration references none of them:

| package | range | referenced by |
|---|---|---|
| `phpcompatibility/phpcompatibility-wp` | `^2.1` | nothing |
| `sirbrillig/phpcs-variable-analysis` | `^2.11` | nothing |
| `automattic/vipwpcs` | `^3.0` | nothing — and it is **removed** by this ADR rather than wired in |
| `phpstan/phpstan-strict-rules` | `^2.0` | nothing |
| `phpstan/phpstan-deprecation-rules` | `^2.0` | nothing |

`phpcs -i` inside a project lists `WordPress-VIP-Go`, `WordPressVIPMinimum`,
`PHPCompatibilityWP` and `VariableAnalysis` as installed standards, and the
generated `.config/phpcs.xml` references only `WordPress`. Its `testVersion` is
set and **inert**: PHPCompatibility is a standard that has to be referenced, not
a config that switches on. `.config/phpstan.neon` includes only
`szepeviktor/phpstan-wordpress`.

So the floor's own package list was a list of things nothing ran.
`docs/QUESTIONS.md` Q2 answered *declare the current set first, raise it in a
separate round*, and the round never came. `docs/TOOLCHAIN.md`'s "Raising the
floor" then wrote down the order such a round takes; this is that round, and its
step 3 — measure against every project before changing any of them — is what the
cost table below is.

The owner's instruction: *"maxed rules, harden ones, pushing the tools to
maximum"* — against *"only native WordPress dev tools, and inherit those tools'
rules when it is possible"*.

## Decision

The generated ruleset references the published WordPress-adjacent standards the
floor already installs. The level does not move.

- `.config/phpcs.xml` keeps `<rule ref="WordPress"/>` (Core + Extra + Docs) and
  gains `<rule ref="PHPCompatibilityWP"/>` and `<rule ref="VariableAnalysis"/>`.
  `testVersion` starts doing something.
- `.config/phpstan.neon` includes `phpstan-wordpress/extension.neon`,
  `phpstan-strict-rules/rules.neon` and
  `phpstan-deprecation-rules/rules.neon`, at `level: 8`.
- `bleedingEdge` stays off and the level stays 8, both measured rather than
  preferred: level 9 is 228 errors on the reference plugin, the step where
  PHPStan demands a `mixed` be narrowed before every call and WordPress's own API
  cannot satisfy it.

**`WordPressVIPMinimum` / `WordPress-VIP-Go` are out, and `automattic/vipwpcs`
goes with them.** They are written for WordPress.com VIP hosting rather than for
a plugin or a theme that ships anywhere, and they fire on a plain GeneratePress
child theme — 5 errors and 4 warnings on `basecoat`, none of them about VIP. The
owner's instruction was to clear it entirely rather than leave an opt-in, so the
package leaves the floor list (`HARNESS_DEV_REQUIREMENTS`) and leaves
`composer.json` in all thirteen projects. Leaving it installed and referenced by
nothing is the exact state this ADR exists to end.

The escape hatch is unchanged and is the answer to "what if a project wants it":
`.config/phpcs-project.xml` can reference any standard the project installs for
itself.

**Rejected: leaving the strict packages as installs only.** That is what the
floor already was, and a package list nothing references is how the floor's own
document came to describe a strictness the code did not have.

## Consequences

- Every project must reach zero on the new rules. Cost measured before the
  change, on `updatronix`, which is at zero under the WPCS `WordPress` ruleset:
  phpcs reports **2 errors and 22 warnings** (`VariableAnalysis`'s unused and
  undefined variables); phpstan reports **167 errors**, dominated by
  `cast.useless` (76), `empty.notAllowed` (30), `ternary.condNotBoolean` (25) and
  `if.condNotBoolean` (12). The per-project table is in `docs/TOOLCHAIN.md`.
- Most of those 167 are the strict rules disagreeing with WordPress's own API by
  design — `get_option()` returns `mixed`, `$wpdb` properties are dynamic. That
  is the finding the strict rules exist to produce, and the fix is to type the
  value where it enters the code rather than to silence the rule.
- The escape hatches are per project and deliberate: `.config/phpcs-project.xml`
  for PHPCS and `.config/phpstan-project.neon` for PHPStan (ADR 0018). An
  exclusion says why, in the file, and excludes the narrowest thing that covers
  the case.
- `harness/inspect.py` gains a floor check, so a project below the standard is
  reported by `doctor` instead of passing quietly.
- `docs/TOOLCHAIN.md`'s floor table gains the two PHPCS standards and the two
  PHPStan rule packages: they become part of the contract rather than advisory.
