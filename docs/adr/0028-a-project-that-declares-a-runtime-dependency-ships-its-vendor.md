# ADR 0028 — a project that declares a runtime dependency ships its vendor tree

Status: accepted
Relates to: ADR 0004 and ADR 0008 (packaging), ADR 0013 (the `lines` class), ADR 0019 (a reference and its use)
Supersedes: the `.distignore` clause that made `vendor/` never-ship

## Context

`.distignore` declared `vendor/` and `vendor` as never-ship, and three things in
the runtime enforced it:

| where | what |
|---|---|
| `.distignore` (`lines`, append-only) | `zip --exclude '*/vendor/*'` |
| `_prune_before_packaging` | moves root `vendor/` out of the tree for the walk |
| `_ARCHIVE_NEVER_AT_ROOT` | fails the build if the archive still has one |

That was right for as long as it was written for, and it was measured: **thirteen
projects, thirteen `require` maps, every one of them `{"php": ">=8.1"}`.** With no
runtime dependency anywhere, `vendor/` was 176 MB of PHPStan, PHPCS, PHPUnit,
Infection and WP-CLI — measured with `du -sh` on `holdmywp-theme` — and no release
should carry it.

`holdmywp-theme` then needed `yahnis-elsts/plugin-update-checker` at run time. The
theme carried the library as a hard copy under `inc/plugin-update-checker/` (132
tracked files), the owner asked for it to become a Composer dependency at
`vendor/`, and the three mechanisms above each refused the result: the exclusions
would drop it from the archive, and the verifier would fail the build for
containing it.

**The list is append-only.** ADR 0013 fixed `lines` as append-only precisely so a
project's own entries survive a sync, which means the generator cannot take
`vendor/` back off thirteen `.distignore` files. Whatever replaces those two lines
has to work *around* them rather than remove them.

### What the packaging actually did, measured

`wp dist-archive` v2.0.1 compiles each `.distignore` line to `--exclude '*/<line>'`
for `zip`, appending `/*` only when the path is a directory **at the project
root**. In a zip pattern `*` crosses `/`. So the two lines compile to
`*/vendor/*` while a root `vendor/` exists — matching a `vendor/` at **any** depth
— and to a bare `*/vendor` once it does not, matching only the directory entry.

`bin/harness zip` moved the root `vendor/` aside *before* `dist-archive` read the
file. Reproduced on a fixture whose `.distignore` held one line, `vendor`:

| root `vendor/` | `nested/vendor/lib/thing.php` in the archive |
|---|---|
| present | **no** |
| absent | **yes** |

And then on the theme itself, which carries a nested `vendor/` inside its
hard-copied library:

| run | entries | under `inc/plugin-update-checker/vendor/` |
|---|---|---|
| `bin/harness zip` | 243 | 17 |
| `HARNESS_ZIP_KEEP=1 bin/harness zip` (root `vendor/` present) | 231 | **0** |

Both printed `Success: Created holdmywp-theme.zip` and
`verified: … none of the 37 development paths checked`. The second ships the
library without `Parsedown.php`, `ParsedownModern.php`, `PucReadmeParser.php` and
its own autoloader.

`HARNESS_ZIP_KEEP=1` is not a corner: **it is what the release workflow set.** CI
escaped the defect only because it never ran Composer, so there was no root
`vendor/` on the runner to make the pattern bite. The correct archive depended on
which of two mechanisms had last run.

## Decision

**A project ships `vendor/` exactly when its `composer.json` requires a package
that is not part of the platform.** `PROJECT_SHIPS_VENDOR`, derived at render time
from the manifest, and four behaviours follow it:

1. `_prune_before_packaging` moves `vendor` aside **only when the project does not
   ship it**.
2. `_ARCHIVE_NEVER_AT_ROOT` gains `'vendor/'` **only when the project does not ship
   it**.
3. `cmd_zip` **stages** a runtime-only tree: the development `vendor/` goes into
   the existing stash, `composer install --no-dev --optimize-autoloader
   --classmap-authoritative --no-scripts --no-interaction` runs, the archive is
   built, and the existing `EXIT INT TERM` trap deletes the staged tree and puts
   the development one back.
4. `_verify_shipped_vendor` asserts on the **archive**: `vendor/autoload.php` is
   present, `vendor/composer/installed.json` is present, and Composer's own `dev`
   flag in it is `false`.

And `.distignore`'s `vendor/` and `vendor` lines **leave the template**. The class
is append-only, so this removes nothing from the thirteen projects that carry
them; what changes is that a project will no longer be *given* them.

The distinction is platform versus package, and it is the reason the naive answer
is wrong: `php`, `ext-*`, `lib-*`, `hhvm` and the two `composer-*-api` entries are
satisfied by the interpreter and by the tool reading the manifest, so a project
whose whole `require` is those has nothing to ship.

### Why the tree is rebuilt rather than filtered

`.distignore` cannot express this. The difference between the two `vendor/` trees
is not a path — both are `vendor/` — it is one boolean inside a file they share.
A deny list of paths has no way to say "this directory, but only without the
development packages", and the alternatives were worse:

- **Stage a modified `.distignore` for the walk.** It means `holdmywp-theme`'s
  `.distignore` says `vendor/` never ships while the archive ships it: a
  documented lie inside the file that *is* the exclusion list, and a second list
  beside the first — the defect ADR 0004 and ADR 0008 were each written to remove.
- **Refuse to package until a human runs `composer install --no-dev`.** Three
  commands in the right order, by hand, on release day. The release path here is a
  person running one command, which is why the staging exists.

### Why the check reads Composer's `dev` flag

`vendor/composer/installed.json` records `"dev": true` or `"dev": false` from the
same decision that produced the tree, so the two cannot disagree. The alternative
— listing the packages in `require-dev` in the runtime and comparing archive paths
— is a declaration and its use in two places, which section 5 of `docs/MANIFEST.md`
is a catalogue of. Measured on the theme before the change: `"dev": true`, 127
packages, 127 dev-package names.

`vendor/bin/` is deliberately **not** asserted absent. A runtime dependency that
ships a binary populates it under `--no-dev` too, and a check that fails a correct
archive is a check somebody switches off.

## Consequences

- **The thirteen projects behave identically on the normal path**, and that is a
  property of the derivation rather than a promise: with no runtime dependency,
  the three conditions reduce to exactly what they did before, and the only new
  work is a string comparison.
- **`HARNESS_ZIP_KEEP=1` with a development `vendor/` on disk changes from silently
  correct to loudly refused**, for a project that does not ship `vendor/`. Nothing
  was pruned, so the archive really did contain the development tree; the previous
  success came from the `.distignore` line, and the two mechanisms were each
  hiding the other's absence. The failure now names `HARNESS_ZIP_KEEP` when it is
  set, and the release workflow stops setting it.
- **A nested `vendor/` stops shipping by accident.** Today
  `inc/plugin-update-checker/vendor/` is in the archive for a reason written down
  nowhere; after this, a nested `vendor/` ships when the project ships `vendor/`
  and is refused otherwise. The accident is gone in both directions.
- `bin/harness zip` now runs Composer, and briefly swaps `vendor/`. The stash and
  the trap are the ones `node_modules` already used; the checkout ends the run as
  it started, which matters because `vendor/` is where `lint`'s tools live.
- `.distignore` is no longer the whole story for `vendor/`, and it says so in
  prose where the lines used to be — with the two mechanism names, so the next
  reader does not reinstate them as an obvious omission.
- ADR 0013 is unaffected and is what makes this safe: removing a line from the
  template removes nothing from a project.

## Proof

Reproduce with:

```bash
cd wp-content/themes/holdmywp-theme
bash bin/harness zip
unzip -Z1 holdmywp.zip | grep -c 'vendor/yahnis-elsts/'
```

`holdmywp.zip` and not `holdmywp-theme.zip`, because this project's archive is
named after the directory it is *deployed* as rather than the one it is checked
out as (ADR 0029). The measurements further up say `holdmywp-theme.zip`: they are
from before that, when `cmd_zip` named every archive after the checkout.

Tests: `tests/test_project.py::ShipsVendorTest` (platform versus package, a
malformed manifest, `require-dev`), `tests/test_runtime.py::PackagingTest`'s
"a project that ships its vendor tree" group (the four behaviours, the restore
order, the `dev`-flag check, and that the leak message names
`HARNESS_ZIP_KEEP`), and
`tests/test_sync.py::LineAppendTest::test_the_template_no_longer_declares_vendor`.

Rejected as proof: reading the runtime. The defect this replaces was a *correct*
archive produced by two mechanisms whose order mattered, and only an archive
shows that.

## Rejected alternatives

**Put the shipped dependency at a path that is not `vendor/`** (for example
`dependencies/`, installed with `COMPOSER_VENDOR_DIR`). It needs no generator
change at all — nothing in `.distignore`, the prune or the verifier names it — and
it was the recommendation that came with the smallest blast radius. The owner
chose `vendor/`: it is where a Composer dependency lives, and a fleet whose story
is "WordPress-native tooling, nothing bespoke beside it" should not invent a
second name for a directory Composer already has a name for.

**Declare it per project** (`.harness/ships-vendor`, the way `.harness/shape`
overrides detection). `composer.json` already states it, and a second declaration
of a fact the manifest carries is the shape this repository keeps finding: two
things that must agree, compared by nothing.

**Keep the `.distignore` lines and negate them.** `wp dist-archive` passes each
line to `zip --exclude`, and zip has no negation. There is no `!vendor/` to write.

**Commit `vendor/` and drop Composer from the release.** Rejected by the owner;
the tree is gitignored and built at packaging time from the committed lock, which
is also why `composer install --no-dev` runs inside `zip` rather than in the
workflow — one command, identical locally and in CI.

**Read `require-dev` and compare paths.** See "Why the check reads Composer's `dev`
flag" above.
