# ADR 0040 — the scaffold writes once and keeps a ledger

Status: accepted
Relates to: DESIGN.md sections 0, 1, 2 and 10; `docs/MANIFEST.md` section 2; `harness/sources.py`; `harness/sync.py` (`prune_decision`); `tests/test_sources.py`; `tests/test_no_generator_leak.py`; ADR 0013, ADR 0039

## Context

Until now the harness has only ever **adopted**: it writes an agent toolchain
into a project that already exists. `sync` renders `sources/` into a checkout
that somebody else created, and its whole safety model — seven ownership
classes, `_resolve_within`, `prune_decision`'s licence to delete — exists to
protect work the harness did not write.

The block theme (ADR 0043) changes that boundary: for the first time the
generator writes **project content** — `style.css`, `theme.json`, templates,
parts, patterns, per-block stylesheets, `functions.php`. Content is not a
toolchain. It is the product the client ships, the thing the ownership classes
exist to protect, and the thing `sync` must never overwrite once it exists.

Two facts shape the mechanism:

- **Adoption has preconditions.** The `merge` class errors on a missing
  target ("target file does not exist"), so a project the scaffold creates
  must already carry `package.json` and `composer.json`, or the first
  `sync --project <slug>` fails rather than adopting. The `lines` class
  appends to what exists, `seed` writes once where there is nothing, and
  `block` creates a file that has no markers. The scaffold's file set is
  therefore not free: it must satisfy the adoption contract the sources
  already encode.
- **The coverage contract is per-channel.** `tests/test_sources.py` renders
  every declared source for a plugin's facts and a theme's facts and asserts
  no `{{` survives; `SourceShipsSomewhereTest` asserts every source in
  `SOURCES` reaches at least one project in the registry. A scaffold template
  renders from different facts — a slug, a theme name, a token configuration
  (ADR 0043) — and ships once, into a project that does not exist yet. Put
  its templates in `SOURCES` and both halves of that contract are wrong about
  them on the same day.

## Decision

**The scaffold is a third output channel, beside `sources/` (sync) and
`sources/site/` (the control plane): a one-shot write into a directory that
does not exist yet, recorded in a ledger only the scaffold itself reads.**

1. `sources/scaffold/**` holds the templates; `harness/scaffold.py` declares
   them in its own list (`SCAFFOLD_SOURCES`) and renders them. They are never
   declared in `SOURCES` — a test asserts the two lists are disjoint, because
   the failure mode is silent: a scaffold template in `SOURCES` would ship on
   every sync and `test_sources.py` would try to render it with plugin facts.

2. `harness scaffold <slug>` is a **pure function of (slug, tokens)**. Same
   inputs, byte-identical tree: no timestamps, no randomness, no host paths
   (the hard rules), and file modes from the declaration the way
   `SourceFile.mode` works. It refuses a slug that already exists on disk,
   managed or not, and creates `wp-content/themes/<slug>/` only — every write
   resolved within the new root, the same `_resolve_within` refusal the sync
   engine enforces. It does not `git init` and does not commit: the first
   commit is the owner's deliberate act, the disposable-theme workflow wants
   to inspect the tree first, and VCS semantics stay with the human.

3. **The boundary is seed-like with a ledger.** Content files are written
   once and become the project's — no `sync` after adoption ever rewrites
   them, and no drift gate ever reads them (the manifest records none of
   them). What the project gets instead is
   `.harness/scaffold.json`: the tokens' hash, and a `sha256` per file the
   scaffold wrote. Nothing in the project reads it; it exists so the
   regeneration path can tell its own output from the project's edits.

4. **One-shot by default, regeneration as a deliberate act.**
   `harness scaffold <slug> --regen` re-renders from `.config/tokens.json`
   (ADR 0043) and the current templates, and rewrites **only** the files whose
   on-disk hash still matches the ledger. A hand-edited file is skipped and
   named, never overwritten — the same licence `prune_decision` grants before
   it deletes, applied to rewriting instead. The file set is fixed by the
   templates, so regeneration can change contents but never adds, removes or
   renames files. The default is one-shot because adoption must be able to
   trust that the content is the project's; the regen exists because a design
   change otherwise means hand-editing every CSS custom property in a tree
   the generator once wrote — precisely the mechanical work the scaffold
   exists to remove.

5. **Adoption follows unchanged.** After the owner's `git init` and first
   commit, the scaffolded directory is a project like any other: detection
   reads the `style.css` header, `detect_shape` returns `theme-block`
   (`theme.json` + `templates/`), and `setup` / `sync` write the toolchain
   into it — merges into the `package.json` and `composer.json` the scaffold
   wrote, blocks into an `AGENTS.md` it creates, seeds where the project has
   nothing. The scaffold's file set is whatever the adoption contract needs
   to find: the two manifests, the identity files (`style.css`, `theme.json`,
   `templates/`), the content (`functions.php`, `parts/`, `patterns/`,
   `styles/`, `assets/`), `.config/tokens.json`, and `.gitignore` /
   `.distignore` starters. `README.md`, `LICENSE` and `readme.txt` are left to
   the seeds, which exist to write them.

6. **The coverage contract grows a third channel, explicitly.**
   `tests/test_sources.py` gains `ScaffoldSourceIntegrityTest`: every
   scaffold template exists, renders for a scaffold fixture (a theme-block
   project with a token file), leaves no `{{` behind, declares no destination
   that another scaffold source claims, and none of it appears in `SOURCES`.
   The plugin/theme render tests do not change: a scaffold template does not
   render for a plugin's facts, and pretending it must would be the wrong
   contract, not a wider one. `tests/test_no_generator_leak.py` gains a
   scaffold half with the same markers and the same rule — the scaffold is
   the widest new surface the rule has, because its output is a project that
   must work with this repository absent (section 0) — and once the
   scaffolded theme exists, the fleet half reads it like any other project.

7. **Retirement is orthogonal** (ADR 0039): a scaffolded theme is retired the
   way any project is, and the disposable validation theme's end is a rollout
   edit plus deleting a directory the generator created for that purpose.

## Consequences

- `harness scaffold` is the first generator command that creates a project
  root. Its blast radius is bounded by three refusals: an existing directory,
  a slug already managed, and a path that escapes the new root.
- Two scaffolds from the same tokens are byte-identical — asserted by a test
  that scaffolds twice and compares trees, which is the acceptance the owner
  stated. Determinism extends to modes; `.min.css` files do not exist at
  scaffold time (ADR 0042) and are never part of the tree compared.
- A project hand-edits a scaffold-owned file and later regenerates: the file
  is reported as skipped, the design change lands in the files it did not
  edit, and nothing is lost. That trade — manual merge by the owner, no
  silent overwrite — is the same one the `seed` class makes every day.
- `docs/MANIFEST.md` section 2 gains a scaffold subsection beside the sources
  table: what the channel writes, once, and what it never rewrites. It is the
  contract the next onboarding reads, so it lands with the code.
- The token configuration's schema is ADR 0043's subject; this ADR only fixes
  where the tokens live once rendered (`.config/tokens.json`, committed in the
  project, the project's from the first commit).

## Rejected alternatives

**Scaffold templates as sync sources, scoped to `theme-block`.** `sync` would
re-render project content forever, which is the exact opposite of the
boundary; the first hand edit would report as drift and the second would be
silently overwritten. The `seed` class alone does not fit either: a seed's
origin is forgotten after the first write, and the regen path needs the
ledger to be honest about what it may touch.

**Regenerate on every sync.** Convenient, and it makes the harness the author
of a client's theme.json with no human in the loop. Rejected for the same
reason the `merge` class refuses to own whole files: a generator that rewrites
content destroys the work the classes exist to protect.

**No regeneration at all.** The strictest reading of "seed-like", and it
converts every design change into a hand migration of CSS custom properties.
The hash-licenced regen keeps the one-shot safety while keeping the scaffold
useful after day one; refusing to build it would be protecting the boundary
by making the feature worse at its job.

**Scaffold into a temporary directory and move into place.** A move is the
riskiest filesystem operation available in a workspace with near-duplicate
checkouts (the `fleet` skill exists because of them). Write in place, refuse
what exists.

**`git init` inside the scaffold.** It couples the generator to VCS state it
cannot verify, races a human's own `git init`, and buys nothing: discovery
needs one `.git` the owner creates once.

## Proof

The first scaffold wrote a real project, and its adoption is the record.

```bash
$ ./bin/harness scaffold validation-block
scaffold validation-block — wrote 24 file(s)
```

`git init` stayed with the owner, as decided: the theme's first commit is the
raw scaffold, the second is the adopted toolchain, and the ledger
(`.harness/scaffold.json`) rides between them untouched. The regen path is
proved the same day, rewriting the scaffold's own files after the generator
fixed the function-prefix defect — and reporting the adoption's edits as
exactly what the licence grants:

```bash
  ~ .distignore (hand-edited — left alone)
  ~ package.json (hand-edited — left alone)
  = functions.php
```

The acceptance criterion the owner named, proved live: two scaffolds from the
same tokens, into two clean site roots, are byte-identical (`diff -r` empty);
the live theme differs from a fresh scaffold only by its built `.min.css`
artifacts, which are git-ignored by design.

The boundary held where it was most at risk: adoption's `package.json` merge
lands the orchestration keys beside the scaffold's own without changing one
value both declare — `build`, `start`, `lint`, `format` and `lint:css` are
byte-equal before and after the merge, pinned by
`test_adoption_rewrites_the_scripts_without_breaking_the_manifests`.
