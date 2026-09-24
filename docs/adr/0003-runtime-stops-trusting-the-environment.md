# ADR 0003 — the runtime stops trusting the ambient environment

Status: accepted
Relates to: DESIGN.md sections 3, 5 and 6

## Context

Round 2 was the first time the generated runtime was actually executed against
a real project instead of being reasoned about. Four assumptions it was built on
turned out to be false, and each one failed in a way that looked like a project
problem rather than an environment problem.

**1 · The machine's PHP had a permanent step debugger loaded.**
`.ddev/config.yaml` said `xdebug_enabled: false`; `ddev xdebug status` said
"enabled"; `php -i` reported `xdebug.mode=debug,develop` with
`start_with_request=yes`. Every PHP invocation in every project paid for a
debugger, and printed `Could not connect to debugging client` while doing it.

**2 · The runtime delegated to `composer run <script>`.**
`"test": "phpunit --configuration=.config/phpunit.xml.dist"` resolves only
because LocalWP's Site Shell puts `phpunit` on `PATH`. Under DDEV there is no
such binary, so `bin/harness test` failed with `sh: 1: phpunit: not found` — the
project's own declared contract, broken by the environment it was invoked in.
The same shape applies to every script that assumes an injected `PATH`.

**3 · `ddev xdebug off` does not set a mode, it removes the extension.**
`/etc/php/8.4/cli/conf.d/20-xdebug.ini` ceases to exist and
`extension_loaded('xdebug')` returns `false`. So the obvious
`-d xdebug.mode=coverage` had nothing to configure, and Infection reported "no
code coverage generator (pcov, phpdbg or xdebug) has been detected" even with
the flag set. `phpdbg` is absent; `pcov` is not installed; `xdebug.so` is still
on disk.

**4 · Infection spawns PHPUnit as a child process.**
Loading xdebug in Infection's own invocation is not enough: the child runs a
plain `php`, so its initial coverage run reported "No code coverage driver
available" and Infection then failed with `index.xml could not be found`,
because no coverage report had been written.

## Decision

**The runtime resolves its tools, its config and its coverage driver itself.**

- Every gate calls its **vendored binary** (`vendor/bin/phpcs`, `phpstan`,
  `phpunit`, `infection`) with a **probed config path** (`.config/` or the
  project root). A composer script is never the entry point. This also removes
  an eventual cycle: the projects are converging on `bin/harness`, so a script
  that calls back into it would recurse.
- The PHP source paths handed to PHPStan and Infection are **derived** from the
  layout (`Project.detect_source_dirs`) rather than configured. A project that
  adds `src/` next year should not also need a harness change.
- The coverage driver is chosen at run time, in this order: **pcov** if loaded,
  **xdebug** if loaded, otherwise **`xdebug.so` loaded for that invocation only**
  via `-d zend_extension=xdebug.so -d xdebug.mode=coverage -d opcache.jit=disable`.
  The last one is verified, not assumed: `extension_loaded('xdebug')` goes
  `false` → `true` and `xdebug_get_code_coverage()` becomes available.
- The driver flags are also passed to Infection as
  `--initial-tests-php-options`, because its child processes do not inherit
  them.
- `infection/extension-installer` is **explicitly refused**
  (`allow-plugins…: false`) rather than allowed. No Infection extension is used
  here, so the plugin would be capability granted for nothing.
- Health probes are judged by **output, not exit status**: `ddev exec` prints a
  loud "Failed to execute command" on non-zero exit, so a `grep -q` that
  legitimately finds nothing looked like a failure on every run.

The generated `infection.json5` keeps owning only *paths*
(`source.directories`, `source.excludes`, `logs`, `phpUnit.configDir`). The
*policy* — MSI 70, covered MSI 80, diff-only — stays in `bin/harness mutation`,
so a threshold can never disagree with itself in two places.

## Consequences

- `ddev xdebug off` is now the machine's resting state, and
  `ddev xdebug status` agrees with `config.yaml`. Coverage is opt-in per
  invocation, which is the only arrangement where a debugger costs nothing when
  nobody is debugging.
- PCOV is preferred but not required. DESIGN section 6 names PCOV as the target;
  until it is installed in a `.ddev/web-build/Dockerfile`, the on-demand Xdebug
  path keeps every gate working. The ordering means installing PCOV later is a
  pure speed-up with no code change.
- `infection.json5` gained `phpUnit.configDir`, taken verbatim from the schema
  shipped in `vendor/infection/infection/resources/schema.json`. The first
  version used `testFrameworkOptions`, which that schema marks **deprecated**,
  and omitted `configDir`, so Infection looked for `phpunit.xml` at the project
  root and refused to start.
- Cost: the runtime is longer and knows more about the environment. That is
  deliberate. The previous version was shorter because it assumed things, and
  every assumption it made was wrong on the first real run.

## Proof

Against `updatronix`, with no installation and no image rebuild:

| command | result |
|---|---|
| `bin/harness test` | 190 tests, 342 assertions, OK, 0.13 s |
| `bin/harness lint` | `[OK] No errors` (WPCS + PHPStan) |
| `bin/harness coverage` | report produced; `Updatronix_Security` 100 %, `Updatronix_Update_Logger` 0 % of 965 lines |
| `bin/harness mutation --filter=…security.php` | 76 mutants, 56 killed, 20 escaped, **covered MSI 73.68 %** → gate fails at the 80 % threshold |

That last line is the point of the whole exercise: a class with **100 % line
coverage** whose tests still cannot tell whether four fifths of its boolean
logic is inverted. Nine of the twenty survivors are `LogicalAnd` variants, which
is what a test suite looks like when it asserts outcomes without ever exercising
the case where one branch of the condition is false.
