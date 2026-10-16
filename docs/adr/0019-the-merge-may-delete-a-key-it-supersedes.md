# ADR 0019 — the merge may delete a key it supersedes

Status: accepted
Relates to: DESIGN.md section 2; docs/MANIFEST.md section 4; ADR 0013 (the ownership classes)

## Context

`merge` writes a declared set of keys and leaves every other key alone. A key the
harness supersedes therefore survives forever.

`tdf-theme/package.json` still declares `lint-js`, `lint-scss`, `build-css`,
`build-js`, `build-i18n`, `zip-theme`, `watch-scss` and `watch`. Each one points
at a `.config/*.js` file the migration deleted — `.config/eslint.js`,
`.config/esbuild-js.js`, `.config/esbuild-css.js`, `.config/i18n.js`,
`.config/zip.js`, `.config/esbuild-watch.js`. They are dangling commands in a
repository whose design says the bespoke toolchain is gone, and
`bin/harness`'s own `package.json` was the only place they were ever true.

`docs/MANIFEST.md` section 4 makes removing them a hand step, and for one of
thirteen projects it did not happen. `harness/inspect.py`'s `legacy-toolchain`
check looks for files, so it saw nothing: the files are gone, and the references
to them are not files.

The same class of leftover has a quieter form. `eslint` and `prettier` are
declared as bare devDependencies in five projects and resolve to something other
than what `@wordpress/scripts` expects — `@wordpress/scripts/scripts/format.js`
exits 1 unless the resolved package is `wp-prettier`, so `npm run format` does
not run there at all. Nothing the merge can currently do removes the wrong
declaration.

## Decision

**A `merge` template may declare a list of keys to delete, under a reserved
top-level key `x-harness`.** `sync` removes that key from the patch, deletes
exactly the named keys, reports what it deleted, and merges everything else.

```json
{
	"scripts": { "…": "…" },
	"devDependencies": { "…": "…" },
	"x-harness": {
		"remove": {
			"scripts": ["lint-js", "build-js", "build-i18n", "zip-theme"],
			"devDependencies": ["eslint", "prettier"]
		}
	}
}
```

The license is narrow, and each limit is a rule rather than an intention:

- **Named keys only.** One path, one name. No wildcard, no prefix match, no
  "delete the whole `scripts` object" — a pattern that removes by shape is how a
  generator deletes something it never declared.
- **Only what the harness generated or superseded.** A script the merge now
  generates, or a dependency the merge now pins. A key a project wrote for itself
  is not on the list and cannot be.
- **Idempotent, and part of drift detection.** A merge counts as satisfied only
  when every declared key is present *and* every removed key is absent, so
  `sync --check` reports a project still carrying a superseded key instead of
  calling it in sync.
- **Reported.** `sync` prints `removed: …` next to `keys: …`, so a deletion is
  never silent.

**Rejected: leaving removal to a hand step.** Measured: it was skipped in one
project out of thirteen, and nothing reported the omission.

**Rejected: a new ownership class.** The vocabulary is frozen at seven. This is a
widened license on `merge`, not a new behavior on a file, and the file's other
keys keep the guarantee they had.

**Rejected: a second source for the same destination.** `DESIGN.md` section 2
allows one destination two sources only when they are ordered rather than
competing (`README.md`), and a removal list beside a merge list is a second
source disagreeing about one file's ownership.

## Consequences

- `harness/render.py` gains the removal handling in `json_contains`, which now
  reads the removal key as well as comparing; `harness/sync.py`'s `_apply_merge`
  pops the reserved key and applies the deletions before merging.
- `sources/common/merge/package.scripts.plugin.json` and its theme twin carry the
  first removal lists, which is what retires `tdf-theme`'s dangling scripts and
  the five projects' bare `eslint`/`prettier` declarations.
- `harness/inspect.py` gains a check for a generated script pointing at a file
  that does not exist, which is the shape that was invisible here.
- **What a removal buys that a declaration does not, measured.** The front end
  was first written the other way round: the merge *declared*
  `@wordpress/eslint-plugin`, `@wordpress/stylelint-config` and the `wp-prettier`
  alias at the versions `@wordpress/scripts` pins, on the theory that naming them
  is how a project inherits the rules. It is not. Each of those packages carries a
  **peer** (`eslint`; `stylelint` and `stylelint-scss`), so declaring
  `@wordpress/stylelint-config@^26` beside a lock holding stylelint 16 makes
  `npm install` fail outright:

  ```
  npm error Could not resolve dependency:
  npm error dev @wordpress/stylelint-config@"^26.0.0" from the root project
  npm error Conflicting peer dependency: stylelint@17.15.0
  ```

  and it buys nothing, because `wp-scripts lint-style` lints with the config
  `@wordpress/scripts` ships rather than the project's copy. Removing the shadow
  is what makes a project inherit the rules; declaring it adds a second copy that
  the config being used does not read.

  The one whose peer looked harmless is the sharpest case. Declaring
  `@wordpress/prettier-config` — whose only peer is `prettier >= 3` — makes npm
  hoist a **bare** `prettier` to the root to satisfy that peer, and a root
  `prettier` is exactly what `wp-scripts format` refuses:

  ```
  $ npx wp-scripts format probe.js
  Incompatible version of Prettier was found in your project
  ```

  So the merge declares **no** front-end package beside `@wordpress/scripts`, and
  the `"prettier"` key goes with the package it named. That is why the removal
  paths include `.` — the document itself — for a key that is not inside a named
  object.
- `harness/inspect.py` also gains a check for a front-end package that shadows
  what `@wordpress/scripts` ships, or that disagrees with the range it pins.
- `DESIGN.md` section 2's `merge` row is amended: a declared set of keys is
  merged, a declared list is deleted, everything else is untouched.
- The reserved key is `x-harness` and nothing else may use it. A project that
  wants to store its own metadata beside these scripts should not: the key is
  consumed by `sync`, and a project's own key with the same name would be
  deleted.
- A `merge` template may not both write and delete one key. The engine refuses it
  rather than choosing a winner by ordering, and a test asserts that every
  template in the fleet passes.
