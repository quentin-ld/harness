# ADR 0008 — packaging is `wp dist-archive`, and `.config/zip.js` is gone

Status: accepted
Supersedes: ADR 0004
Relates to: DESIGN.md section 6 (D8)

## Context

ADR 0004 decided to **generate `.config/zip.js`** because `wp dist-archive`
appeared uninstallable: `wp package install wp-cli/dist-archive-command` pulled
`dev-main`, which requires `wp-cli/wp-cli ^3.0`, and the DDEV web image ships
WP-CLI 2.12.0.

That conclusion was **right about the constraint and wrong about the package**.
The constraint belongs to the branch, not to the command: `v2.0.1` requires
WP-CLI `^2` and installs and runs on the 2.12.0 this environment ships. The
check had been made once, against the wrong ref, and never revisited — so the
fleet carried a second exclusion mechanism (a hand-written JavaScript array that
had to be kept in agreement with `.distignore`, and had already diverged) for
months, on the strength of a measurement that no longer described anything.

The work of removing it was done in a previous session: `.config/zip.js` was
deleted from `sources/` and from every project, `cmd_zip` was rewritten to call
`wp dist-archive` (installing the command on demand, because the package lands
in the container user's home, which `ddev restart` does not preserve), and a
post-condition was added that inspects the archive it just built. **No ADR was
written for it.** `DESIGN.md` says changing a frozen decision requires a new
entry in `docs/adr/`, so the record and the code disagreed. This closes the
record.

## Decision

**Packaging is `wp dist-archive`, reads `.distignore`, and is pinned to
`v2.0.1` through `HARNESS_DIST_ARCHIVE`.** `.config/zip.js` is not generated,
and no project carries one.

There is exactly one exclusion list, and it is the file the WordPress packaging
tools also read.

`bin/harness zip` still **verifies the archive it just built**, anchored to the
archive root, and fails on a leak. That check is not decoration: `dist-archive`
turns each `.distignore` line into `zip --exclude '*/<line>'`, so a leading
slash becomes `*//build/*` and matches nothing, and a bare `build` matches
`assets/build/index.js` as readily as `build/infection.json`. Both mistakes
shipped. The command reports success either way, which is why the harness does
not trust the exit status.

## Consequences

- ADR 0004's decision is **superseded in full**. Its diagnosis of `wp-scripts
  plugin-zip` (it does not read `.distignore`) stands and is still the reason
  plugins also go through `dist-archive` here.
- The `archiver` npm dependency and the `.config/zip.js` matcher go with it; the
  `lines` ownership class introduced by ADR 0004 stays, because `.distignore` is
  still maintained append-only.
- The verifier's knowledge of "what must never ship" is a list that lives in the
  runtime, and it has been wrong once (see ADR 0009's note on `test-results/`).
  It now names the paths it checked, so the next missing entry is visible.
- `docs/TOOLCHAIN.md` already describes this; `MANIFEST.md` §2's "what the
  harness no longer generates" table records the removal. Neither is the
  decision record — this is.

## Proof

Reproduce with:

```bash
cd wp-content/<project>
bash bin/harness zip          # builds, then verifies the archive
```

Measured on `updatronix` at the revision this ADR was written: 57 entries,
`verified: 57 entries, none of the 37 development paths checked`, and
`unzip -Z1 updatronix.zip` contains no `test-results/` and no `artifacts/`.

`tests/test_runtime.py::PackagingTest` asserts the command is `wp dist-archive`,
that it is installed on demand, that `.config/zip.js` is gone and not written,
and that the archive is verified after it is built.
`tests/test_sync.py::LineAppendTest::test_packaging_ships_no_script_of_its_own`
asserts no `.config/zip.js` source is declared.

## Rejected alternatives

**Keep `.config/zip.js` and drop the ADR.** Two exclusion lists is the defect
ADR 0004 was written to remove, and it was written to remove it by adding a
third. Keeping the script keeps the divergence.

**Pin `dev-main` and vendor WP-CLI 3.** More moving parts than the problem, and
the problem is a version that already works.
