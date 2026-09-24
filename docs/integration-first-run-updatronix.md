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

## The cause, established

Hypothesis 3 was right, and the plugin is behaving exactly as designed.

```php
// inc/classes/class-updatronix-security.php:206
public static function user_can_manage_logs(): bool {
	if ( is_multisite() && ! is_super_admin() ) {
		return false;
	}

	return current_user_can( UPDATRONIX_CAP_MANAGE );
}
```

**On multisite the plugin deliberately requires a Super Admin.** Update
management is a network-level concern there, and the guard is explicit rather
than accidental. The general REST tests create an ordinary administrator, which
is refused — correctly — so every request answered `403 rest_forbidden`.

A temporary diagnostic made this unambiguous by reporting both paths at once:

```
single site : cap_now=yes  is_super_admin=yes  callback_result=true    status=200
multisite   : cap_now=yes  is_super_admin=no   callback_result=false   status=403
```

`cap_now` is a direct `current_user_can( UPDATRONIX_CAP_MANAGE )` and it is
**true in both modes**. The capability is present; what differs is the extra
Super Admin requirement in the method the route actually calls. That is why the
first two hypotheses were wrong: the role, the site context and the capability
were all fine, and the answer was in a guard two frames below the route.

## The fix, and why it belongs in the tests

The plugin was not changed. That behaviour is the author's call, and "make a
site administrator able to manage updates network-wide" is a product decision,
not a bug fix.

Three test files gained a `create_admin()` helper that grants Super Admin when
`is_multisite()`, mirroring what `MultisiteNetworkScopeTest` already did:

| file | administrator fixtures |
|---|---|
| `LogsRestApiTest.php` | 1 helper |
| `AutoUpdatesRestApiTest.php` | helper added, 9 call sites |
| `RestSettingsAuthTest.php` | helper added, 4 call sites |

The refusal tests were left alone. `test_get_auto_updates_returns_403_for_user_without_cap`
creates a **subscriber**, and the two `$role`-driven dataProvider tests create
whatever the provider names. Promoting those would have deleted the only tests
that check the gate exists.

| | before | after |
|---|---|---|
| single site | 64 tests, 172 assertions, 12 skipped, OK | unchanged |
| multisite | 64 tests, 135 assertions, **21 failures** | 64 tests, **198 assertions**, 0 failures, 1 skipped, OK |

The assertion count rose from 135 to 198. Failures had been short-circuiting
before the rest of each test could run, so 63 assertions were never reached.

## Why this matters more than the count

`workflow.md` documents the multisite command as
`WP_MULTISITE=1 bash .config/local-wp-cli.sh integration-test --filter Multisite`.
`--filter Multisite` runs **only** the two files that were written to pass. The
general REST suite has never been run under multisite, so these 21 failures were
not a regression — they were the first time anyone looked.

That is worth keeping in mind for the other projects: a filtered run that passes
proves the filter, not the suite.
