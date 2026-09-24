# ADR 0004 — packaging reads `.distignore`, not a second list

Status: accepted
Relates to: DESIGN.md section 6 (D8)

## Context

D8 fixed the packaging story as: `wp-scripts plugin-zip` for plugins,
`wp dist-archive` for themes, both driven by `.distignore`.

Both were tried against a real release, and neither works in this environment:

- **`wp dist-archive`** is the right answer — it reads `.distignore` and handles
  plugins and themes alike. `wp package install wp-cli/dist-archive-command`
  fails: the command requires `wp-cli/wp-cli ^3.0`, and the DDEV web image
  ships WP-CLI 2.12.0. It cannot be installed here.
- **`wp-scripts plugin-zip`** does not read `.distignore` at all. Verified the
  hard way: it produced a 57 KB archive containing `build/infection.log`,
  `build/infection.json` and `build/coverage/unit.xml`.

The project's own `.config/zip.js` was the only path that worked. It carried a
hardcoded `ignore` array duplicating `.distignore` by hand — and the two had
already diverged, because the harness added paths that only the `.distignore`
side ever learned about. Release archives were shipping `.githooks/pre-commit`,
`.githooks/pre-push`, `.githooks/pre-release`, `.harness/manifest.json` and
`infection.json5`.

## Decision

**Generate `.config/zip.js` (class `owned`), and make it read `.distignore`.**

- One exclusion list. It is the list the WordPress tooling also reads, so the
  two can no longer disagree.
- The script **refuses to package** when `.distignore` is absent, and **refuses
  a pattern it cannot honour**. A missing list or an unhandled glob must fail
  loudly: silent under-exclusion ships files.
- The matcher implements four forms and refuses everything else: a bare name
  (any segment), a leading slash (anchored), a middle separator (anchored —
  gitignore's rule), and `*.ext` (suffix, any depth).
- `.distignore` itself is maintained through a new **`lines` ownership class**:
  append what is missing, never remove and never reorder. The file belongs to
  the project; the generator is a guest in it. Comment lines in the template are
  skipped, because the explanation belongs in `sources/`, not in every project.

`bin/harness zip` still probes `wp dist-archive` first. If it ever becomes
installable, it takes over with no change to any project.

## Consequences

- D8's packaging clause is **amended**: WordPress-native where it works, a
  generated script where it does not, and the deviation is recorded here. The
  rest of D8 (WPCS everywhere, `@wordpress/scripts`, PO via WP-CLI) is
  unaffected.
- `.config/zip.js` is now generated. Hand edits are overwritten, by contract.
- The `lines` class is available for other append-only lists. It is deliberately
  narrow: it only ever adds.

## Proof

Diffing the two archives is the whole verification, and it is reproducible:

| | entries |
|---|---|
| before (hardcoded list) | 52 |
| after (`.distignore`) | 47 |

The five that disappeared are exactly the harness's own files. Nothing was
added, nothing else was removed.

The first version of the matcher missed gitignore's middle-separator rule and
shipped 37 `assets/src/**` files instead. The same archive diff caught it, which
is the argument for comparing artifacts rather than reading code.

## Rejected alternatives

**Generate a `files` allowlist in `package.json` for `wp-scripts plugin-zip`.**
`files` is an allowlist and `.distignore` is a denylist; inverting one into the
other across thirteen projects is where the mistakes would live, and any file
added later would silently stop shipping.

**Patch `.config/zip.js`'s hardcoded array from the generator.** It keeps two
lists that must agree, which is the defect, and it would mean editing a
JavaScript array literal by pattern — a generator that rewrites code it does not
own.

**Ship `.distignore` entries only and accept the leak.** Rejected: these are
release archives of a published plugin.
