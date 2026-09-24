# Integration suite — first run, and what multisite exposes

Measured on 2026-09-24, on `updatronix`, under DDEV. The integration suite had
never been executable here: `bin/harness integration` did not source
`.config/wp-tests.env`, and the stack it needs did not exist. See ADR 0006.

```bash
cd ~/_DDEV/_harness/wp-content/plugins/updatronix
bin/harness setup                 # once: WP core, test library, db_test
bin/harness integration           # single site
WP_MULTISITE=1 bin/harness integration
```

## Single site: green

```
Tests: 64, Assertions: 172, Skipped: 12.
OK, but incomplete, skipped, or risky tests!
```

The 12 skips are `tests/Integration/Multisite/*`, which self-skip outside
multisite. That is the intended behaviour and the reason they went unnoticed.

## Multisite: 21 failures, all 403

```
Tests: 64, Assertions: 135, Failures: 21, Skipped: 1.
```

| file | failures |
|---|---|
| `tests/Integration/LogsRestApiTest.php` | 11 |
| `tests/Integration/AutoUpdatesRestApiTest.php` | 8 |
| `tests/Integration/RestSettingsAuthTest.php` | 2 |

Every one is the same shape: a REST request expected `200` and received `403`.
Example, `AutoUpdatesRestApiTest::test_get_auto_updates_returns_expected_structure`,
line 63.

**The two dedicated multisite files pass.** `MultisiteNetworkOnlyTest` and
`MultisiteNetworkScopeTest` both succeed under `WP_MULTISITE=1`. So the
plugin's multisite *behaviour* is exercised and correct; what fails is the
general REST suite, which was written for single site and silently inherited a
different capability topology.

## What is known, and what is not

Known:

- The plugin exposes exactly **one** capability, `manage_updatronix`, with no
  `manage_network` branch anywhere (`inc/core/constants.php:41`, checked with
  `inc/classes/class-updatronix-security.php:211`).
- The general REST tests create a plain `administrator` and set it as the
  current user; only the dedicated multisite tests call `grant_super_admin()`.
- The test bootstrap adds the capability to the `administrator` role from an
  `init` filter (`tests/bootstrap.php`).
- Single site passes, so the capability is present there.

Not established: **why** the capability does not reach the test user under
multisite. Three candidates, in the order they are worth checking:

1. The role capability is written to the wrong site's `{prefix}_user_roles`
   because the `init` filter runs before the multisite context is settled.
2. A newly created `administrator` in a multisite install is not a super admin,
   and the REST route's permission callback resolves differently than the test
   assumes.
3. The tests, not the plugin, need a different fixture under multisite — the
   same `grant_super_admin()` the neighbouring multisite tests already call.

Determining which is a task of its own. It is recorded here rather than guessed
at because a 403 in a test is evidence about the fixture at least as much as
about the code, and "fix the plugin" would be the wrong first move if the answer
is (3).

## Why this matters more than the count

`workflow.md` documents the multisite command as
`WP_MULTISITE=1 bash .config/local-wp-cli.sh integration-test --filter Multisite`.
`--filter Multisite` runs **only** the two files that were written to pass. The
general REST suite has never been run under multisite, so these 21 failures are
not a regression — they are the first time anyone looked.

That is worth keeping in mind for the other projects: a filtered run that passes
proves the filter, not the suite.
