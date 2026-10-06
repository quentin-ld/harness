# ADR 0029 — the release archive is named by the project, not by its checkout

Status: accepted
Relates to: ADR 0008 (packaging is `wp dist-archive`), ADR 0028 (a project that ships its vendor ships it here)

## Context

`cmd_zip` built the archive as `"${PROJECT_SLUG}.zip"` and handed `wp dist-archive`
the project directory. Both of those are the same fact — the project directory's
name — and `dist-archive` makes it one fact itself:

```php
$path         = rtrim( realpath( $path ), '/' );
$archive_base = basename( $path );                 // the directory inside the archive
...
$cmd = "zip -r {$archive_file} {$archive_base} {$excludes}";
```

There is **no flag for `$archive_base`**. The archive's root directory is
`basename(realpath($path))`, full stop, and the file name is whatever is passed as
the second argument.

For thirteen of the fourteen projects that is right, because the checkout
directory is the deployed directory. `holdmywp-theme` is the exception, and it has
been since before the harness existed:

| | |
|---|---|
| this repository's checkout | `wp-content/themes/holdmywp-theme` |
| the deployed site's theme directory | `wp-content/themes/holdmywp` |
| what the updater has always looked for | `holdmywp.zip` |

The owner's requirement is that the archive keep matching the **deployed** name:
the theme directory inside the ZIP is `holdmywp/` and the file is `holdmywp.zip`.
This is recorded technical debt, not a defect to repair — the repository is
checked out under two different directory names depending on which site it is in,
and renaming either is a bigger change than the problem.

### What it was costing, measured

The updater's release-asset filter was `/holdmywp\.zip($|[?&#])/i` — written in
1.4.0, and correct. PUC matches it against the asset's **file name**
(`GitHubApi::getFilterableAssetName`), and `REQUIRE_RELEASE_ASSETS` does not fall
back: `getLatestRelease()` does `return null;` when nothing matches.

```
preg_match( '/holdmywp\.zip($|[?&#])/i', 'holdmywp-theme.zip' )  =>  0
preg_match( '/holdmywp\.zip($|[?&#])/i', 'holdmywp.zip' )        =>  1
```

When packaging moved to `bin/harness`, `cmd_zip` named the archive after the
checkout directory, and every release published from then on was invisible to the
updater — with no error, no log line, and a Themes screen that reads "you have the
latest version". The regex was the one thing that was right; the archive's name is
what had to change.

## Decision

**`.harness/archive` declares the archive's file name and its root directory**, and
`bin/harness zip` builds the archive to match it.

- The derivation is unchanged: absent the file, the archive is named after the
  project directory, which is what `dist-archive` would have done anyway.
- The declaration is read exactly the way `.harness/shape` is (ADR 0002's
  override idiom), for the same reason: a derived fact the project may need to
  correct, in the directory the harness owns and `.distignore` excludes.
- An empty value, a value containing a path separator, or `.`/`..` is treated as
  absent. The value becomes a directory name and an argument to `zip`.
- When the declared name differs from the project directory, `cmd_zip` **stages**
  the tree under that name and points `dist-archive` at the copy. `HARNESS_ZIP_KEEP`
  does not skip this: that flag means "the tree is already prepared", and this is
  not preparation — it is the name of the artifact, and skipping it would build a
  correct archive under the wrong name.
- The staging copy is a **hardlink farm** (`cp -al`, instant, no space, and
  nothing in the walk writes to it). `node_modules` and `.git` are skipped by
  name rather than by `.distignore`, because the walk is what the prune exists to
  keep away from 2.2 GB of them.
- **Every place that named the archive from the slug now names it from this
  fact**: the file `cmd_zip` writes, the root prefix `_verify_archive` anchors its
  post-conditions to, and the exclude list `cmd_pcp` hands Plugin Check.

## Consequences

- Thirteen projects are unaffected: the declared name is absent, the fact falls
  back to the slug, `_stage_archive_root` returns before doing anything, and
  `dist-archive` is handed `.` exactly as before.
- `holdmywp-theme` is the only project with a file in `.harness/` that the
  generator does not own. It is committed, so the fact travels with the
  repository — which is the point: a fresh clone must build the same artifact.
- The updater's regex and the workflow's `files:` are still a coupled pair, but the
  fact they have to agree with now has a name and a home rather than being
  implicit in a directory listing. `AGENTS.md` says so where an agent will read it.
- `prefix="${PROJECT_SLUG}/"` in `_verify_archive` was the sharpest of the three
  hardcodings: with a staged root it would have missed every entry and reported
  "none of the development paths checked" over an archive it never looked at —
  the exact failure ADR 0008's verifier exists to prevent.

## Proof

```bash
cd wp-content/themes/holdmywp-theme
bash bin/harness zip
unzip -Z1 holdmywp.zip | head -1        # holdmywp/
unzip -Z1 holdmywp.zip | tail -1
```

Tests: `tests/test_project.py::ArchiveNameTest` (the fallback, a declared name, and
the three refusals), and `tests/test_runtime.py::PackagingTest`'s "the name of the
artifact" group — which asserts each of the three places the slug used to be
hardcoded, and that `HARNESS_ZIP_KEEP` does not gate the staging.

## Rejected alternatives

**Rename the checkout to `holdmywp`.** The generator identifies projects by header
rather than by directory name precisely because this repository is checked out
under two names, and changing one of them would make the two sites disagree about
which directory the theme lives in — a bigger, riskier change than naming the
archive correctly.

**Rename the archive inside the ZIP after building it.** `zip` cannot rename an
entry; it would mean unpacking and rebuilding the archive, which is the staging
step with more ways to go wrong.

**Symlink the project to a directory called `holdmywp` and package through it.**
`dist-archive` starts with `realpath()`, which resolves the symlink, so
`basename()` returns the target's name and the archive is rooted at
`holdmywp-theme/` again.

**Change the updater's regex to match `holdmywp-theme.zip`.** It was the cheaper
edit and it is the wrong one: it makes the archive disagree with the deployed
directory, and PUC's `fixDirectoryName` would then have to rename the extracted
tree on every update. The name of the artifact is what the requirement is about.
