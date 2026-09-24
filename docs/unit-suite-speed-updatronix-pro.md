# updatronix-pro: a 36-second unit suite

Measured on 2026-09-24, under DDEV.

| | updatronix | updatronix-pro |
|---|---|---|
| tests | 194 | 146 |
| PHPUnit test time | **0.066 s** | **36.675 s** |
| per test | 0.0003 s | **0.25 s** |

Reproduce the per-test figure on a single trivial test:

```bash
cd ~/_DDEV/_harness/wp-content/plugins/updatronix-pro
bin/harness exec vendor/bin/phpunit --configuration=.config/phpunit.xml.dist \
  --no-coverage --filter test_filter_auto_update_core_passes_through_when_safe_mode_off
# Time: 00:00.309 — one test, three assertions
```

## Why it matters now

`pre-commit` runs the unit suite, with a stated budget of under ten seconds.
At 36 s that budget is not tight, it is absent — and a hook that is always slow
is a hook that gets `--no-verify`'d, at which point the anti-tautology checks go
with it.

## What it is not

Each of these was checked and eliminated, because each would have been a
different fix:

- **Not the bootstrap.** `--list-tests` loads it and runs nothing: 4.10 s wall
  for updatronix-pro against 5.12 s for updatronix. The two are the same, and
  both are dominated by the `ddev exec` round trip. The difference is entirely
  in the tests.
- **Not the network.** `inc/license/class-updatronix-pro-license-api.php:111`
  calls `wp_remote_post`, which looked like the answer, but
  `tests/bootstrap.php:1260` stubs it and records requests in a global.
- **Not disk I/O in the bootstrap.** The only filesystem reference is
  `WP_PLUGIN_DIR` pointing at `sys_get_temp_dir() . '/updatronix-test-plugins'`.
- **Not volume.** No data providers in either slow file, and one loop between
  them.
- **Not the `require_once` lines** in `setUp`. `SafeModeBulkShieldTest` requires
  a single file and is still ~450 ms per test.

## Where it points

`inc/update-shield/class-updatronix-safe-mode.php:1665`:

```php
self::$plugins_cache = get_plugins();
```

`get_plugins()` walks `WP_PLUGIN_DIR`. The comment above it says the static is a
"request-level cache for get_plugins() to avoid redundant filesystem reads" —
the author knew it was a filesystem read and cached it for the request.

`SafeModeBulkShieldTest::setUp()` resets "Safe Mode static state" between tests.
If that reset includes `$plugins_cache`, then every test pays the walk again,
and a per-request cache becomes a per-test filesystem scan.

**Not confirmed.** Confirming it means instrumenting the stub or the cache reset
and measuring, which is a task of its own. It is recorded here with the
measurements and the eliminated candidates so the next pass starts from evidence
rather than from a profile run.

## What to do about the gate meanwhile

`bin/harness verify` is the pre-push gate and is not budgeted; `pre-commit` is.
Until the suite is fast, the honest options are to skip the unit suite in
`pre-commit` for this project or to raise its budget explicitly — not to lower a
threshold and call the hook green.
