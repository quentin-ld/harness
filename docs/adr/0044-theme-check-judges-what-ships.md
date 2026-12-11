# ADR 0044 — Theme Check judges what ships

Status: accepted
Relates to: DESIGN.md section 4; `sources/common/runtime/bin__harness` (`cmd_themecheck`); ADR 0015, ADR 0041

## Context

ADR 0041 placed Theme Check as a soft pre-release report and left one question
unasked: what does the walk judge? The command Theme Check ships walks the
theme directory it is given, and the first real run answered by accident — the
working tree. Its REQUIRED findings were `exec` and `fwrite` inside the
toolchain's own `bin/`, and a `validation-block.zip` finding for the archive
the hook's own packaging step had built moments earlier. None of that ships:
`.distignore` is the project's declaration of what does, and the archive
verifier had just proved 35 entries against it.

Is changing what the walk judges a decision or a correction? ADR 0015's line:
a correction fixes the document being *wrong about the system* — a stale count,
a command name. This is neither. ADR 0041's decision — "Theme Check as a soft,
non-blocking gate" — was true and remains true; nothing it states was wrong.
What the prune changes is the *scope* of a gate, which is what the gate is.
That is a decision, and it gets an ADR.

## Decision

`cmd_themecheck` prunes the tree for the walk, through the packaging machinery
already in the file: every `_ARCHIVE_NEVER_AT_ROOT` entry (the toolchain, the
dependency directories, the development docs) plus the any-depth entries plus
the root-level release zips — what `.distignore` marks as never-shipping — is
moved aside for the walk and restored by the same trap the archive walk
installs, on success, failure and interrupt alike. `.git` is the one entry left
in place: nothing inside it is a theme file, and a gate that moves a
repository's own directory is a gate one failed restore turns into a disaster.

## Consequences

- The findings that remain are the theme's own: a missing screenshot, a readme
  spelling, a copyright notice. The toolchain noise is gone from every future
  release.
- The gate's semantics and the archive's are one declaration — `.distignore` —
  not two. A project that widens what it ships widens what is judged, without
  a second place to remember.
- The prune is a walk-scope change only: Theme Check still reports soft, exit
  0, findings printed for a human to weigh (ADR 0041).

## Proof

The validation theme, after the change: the run moves 17 entries aside,
restores them, and reports exactly four findings — a copyright notice, a
screenshot, a text-domain INFO that is actually good news, and one readme
spelling. Every one is either fixed at the seed (ADR 0045) or genuinely the
project's to decide. `git status --porcelain` after the run is empty: the tree
ended exactly as it started.
