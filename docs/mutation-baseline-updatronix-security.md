# Mutation baseline — `Updatronix_Security`

Measured on 2026-09-24, against `inc/classes/class-updatronix-security.php`.
Reproduce with:

```bash
cd ~/_DDEV/_harness/wp-content/plugins/updatronix
bin/harness exec php -d zend_extension=xdebug.so -d xdebug.mode=coverage \
  -d opcache.jit=disable vendor/bin/infection --configuration=infection.json5 \
  --filter=inc/classes/class-updatronix-security.php \
  --min-msi=0 --min-covered-msi=0 --no-progress --threads=4 \
  --initial-tests-php-options="-d zend_extension=xdebug.so -d xdebug.mode=coverage -d opcache.jit=disable"
```

| | before | after |
|---|---|---|
| mutants generated | 76 | 76 |
| killed | 56 | **62** |
| escaped | 20 | **14** |
| mutation code coverage | 100 % | 100 % |
| covered MSI | 73.68 % | **81 %** |

The gate is `--min-msi=70 --min-covered-msi=80`, so it went from failing to
passing. The four tests that did it are in `tests/Unit/SecurityTest.php`; each
one names the mutation it kills.

The shape of the original problem is worth keeping: **100 % line coverage and a
failing mutation score**. Nine of the twenty survivors were `LogicalAnd`
variants. The suite executed every line and could not tell whether the Boolean
logic was inverted.

## Why the 20 survived

| cause | mutants | fixed by |
|---|---|---|
| truncation tested with ASCII only | 3 | multibyte input, asserting both `mb_strlen` and `strlen` |
| entity decoding tested with a **numeric** entity | 1 | a quote entity, which needs `ENT_QUOTES` to decode |
| the default limit never pinned | 2 | calling without an explicit limit and asserting 65535 exactly |
| guards unreachable in this topology | 11 | nothing — see below |
| provably equivalent | 3 | nothing — see below |

`&#8230;` is the interesting one. Numeric entities decode regardless of the
flag argument, so the existing test could not distinguish `ENT_QUOTES | ENT_HTML5`
from `ENT_QUOTES & ENT_HTML5` — and the latter is zero. A test that looks like it
covers the feature covered everything except the flag.

## The 14 that remain, classified

### Provably equivalent (3)

**`mb_substr( $clean ? $clean : '', 0, 64 )` in `sanitize_version`.**
The line above is `preg_replace( '/[^a-zA-Z0-9._-]/', '', $value )`, so the
subject is ASCII by construction and `substr` cannot differ from `mb_substr`.
Not worth a test; worth knowing, because the same line would matter without the
`preg_replace`.

**`usort( $path_prefixes, … )` — `Spaceship` and `FunctionCallRemoval`.**
The regex built from the sorted list is `/(alt1|alt2)[^\s"]*/i`. Both
alternatives begin at the same offset, the greedy `[^\s"]*` consumes to the same
first whitespace whichever alternative matched, and the replacement string does
not depend on the match. **The sort cannot change the output.** The comment
above it explains an intent the greedy quantifier already guarantees.

### Unreachable in every supported topology (11)

`defined( 'X' ) && X !== ''` for `ABSPATH` (1), `WP_PLUGIN_DIR` (5) and
`WP_CONTENT_DIR` (5).

These are **not** provably equivalent — the mutants are distinguishable in
principle. They are unreachable: the unit bootstrap defines all three as
non-empty (`tests/bootstrap.php`), and real WordPress does too. No test can
reach the false branch, because a constant cannot be redefined in the same
process.

The guard itself is load-bearing and must stay. If the constant were empty,
`preg_quote( '' )` yields `''`, the alternation gains an empty branch, and
`/(|foo)[^\s"]*/` matches at every position — the whole message would be
destroyed. The `!== ''` half is what prevents that.

**Do not "fix" this by lowering the threshold.** 81 % is the honest number, and
the remaining 14 % is one dead comparison plus a defensive guard. If the ratio
needs improving later, the lever is more code under test, not a smaller
denominator.

## What would change this classification

- A unit-test topology that can exercise a partially-loaded WordPress would make
  the 11 reachable. That is a test-infrastructure change, not a test change.
- Removing the `usort` would make its two mutants disappear rather than be
  killed, which is the same outcome by a different route — and it is the
  author's call, because the comment documents a real belief about ordering.
