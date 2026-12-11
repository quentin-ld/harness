# ADR 0042 — a zero-JS theme builds with postcss

Status: accepted
Relates to: DESIGN.md section 6; `harness/project.py` (`detect_build_targets`, `build_command`, `start_command`); `sources/common/merge/package.scripts.*.json`; `sources/common/lines/*`; `sources/scaffold/**` (ADR 0040); ADR 0009, ADR 0017, ADR 0022, ADR 0026, ADR 0028, ADR 0037

## Context

DESIGN section 6 says there is one front-end toolchain and it is
`@wordpress/scripts`. That is true for every managed project with JavaScript
and it stays true: the retired themes' esbuild builds and the previously
planned wp-scripts migration for them are out of scope and untouched wherever
those repositories are — frozen by retirement (ADR 0039), not migrated.

The scaffolded block theme (ADR 0040) has **no JavaScript at all**: no
scripts, no modules, no Interactivity usage, nothing for a bundler to bundle.
What it has is plain CSS with native nesting, and one build job: emit
`.min.css` beside the sources. The Core precedent is changesets 60934/60935 on
Twenty Twenty-Two/Twenty-Five: `postcss` + `cssnano` producing minified
stylesheets, served unless `SCRIPT_DEBUG` is on. Reaching for `wp-scripts
build` here would run a webpack to copy text files — the entire weight of
ADR 0022's two-pass machinery for a project that declares no script field a
webpack pass could read.

Two constraints fix the shape of the build:

- **Minified files are never committed.** The tree in git carries sources
  only; `.min.css` exists on a machine that built it, which is the DDEV
  container the theme lives in (the build resolves through the backend like
  every other tool, ADR 0037 — graft is already there, ADR 0026).
- **A theme update must bust the browser cache.** With `wp_enqueue_style`'s
  default `ver`, the query string is the *WordPress* version, so a theme
  update never changes the URL. `'ver' => wp_get_theme()->get('Version')` on
  every enqueue — global sheet and every per-block stylesheet — is a hard
  requirement, not a preference.

## Decision

**The build is `postcss` + `cssnano`, declared in the project, run through
the backend, and nothing bundles anything.**

1. **Dependencies, all dev, all in the project:** `postcss`,
   `postcss-cli`, `cssnano`, plus `@wordpress/scripts` — narrowed to the lint
   vehicle (`wp-scripts lint-style`, ADR 0041) — and the graft pin every
   project declares (ADR 0026). No webpack, no esbuild, no sass, no
   `postcss-scss`, no custom syntax: the sources are plain CSS with native
   nesting, which postcss parses as-is.

2. **The generated `build` script** is shape-derived, the way the entry list
   is today: a `theme-block` project with no `assets/src/index.js` and CSS
   to process gets a postcss invocation over its stylesheet roots, writing
   `.min.css` beside each source with `--no-map`; every other shape keeps
   `wp-scripts build` unchanged. `start` becomes the same invocation with
   `--watch`. `PROJECT_BUILD_CMD` keeps being the one fact the merge renders
   — its derivation gains a second case, its consumers change not at all.

3. **Enqueue rule, rendered into `functions.php`:** serve `<file>.min.css`
   when it exists and `SCRIPT_DEBUG` is off, the plain source otherwise; and
   **always** `'ver' => wp_get_theme()->get('Version')` — on
   `wp_enqueue_style` for the global sheet and on every
   `wp_enqueue_block_style()`, which the theme uses with `path` for each
   `assets/blocks/*.css` so small stylesheets inline and large ones fall back
   to files (the inline budget watches that, ADR 0041). A missing min file
   is a fallback, never a broken enqueue.

4. **`.gitignore` gains `*.min.css`** — never committed, never scaffolded,
   never in the ledger. **`.distignore` does not exclude them**: the release
   order is build then archive, so the archive carries the min files the tree
   just built and git never saw. That is the ADR 0028 lesson in reverse —
   what the packaging step reads must match what the build step produced,
   and here the two steps share one tree on purpose.

5. **No RTL files are generated.** The CSS uses logical properties only
   (`padding-inline`, `margin-block`, …); core's RTL machinery has nothing
   to flip and no `-rtl.css` is produced. The rule lives in the scaffold's
   own CSS convention, not in a new lint rule — a logical-property stylelint
   plugin would be a new dependency with false positives on every
   non-directional declaration.

## Consequences

- The `build`/`start` derivation in `harness/project.py` gains its first
  non-`wp-scripts` case. The condition is derived from the tree (shape +
  what exists), never declared, so a project that later adds JavaScript
  moves to the bundle case the day the file appears — the same property that
  retired the hand-written `webpack.config.js`.
- DESIGN section 6's one-toolchain table gains its second row: JS builds
  stay `@wordpress/scripts`; a zero-JS theme's CSS build is postcss +
  cssnano, no bundler. The row is a scope narrowing for `wp-scripts`, not a
  widening of the toolchain: postcss was already in the dependency lists this
  manifest removed, and what returns is two dev packages with one job
  apiece.
- The theme's `package.json` carries the two manifests the adoption needs and
  the four dev dependencies above; the merge keeps owning the orchestration
  names. `lint:css` and the stylelint config are ADR 0041's subject.
- A standalone clone builds with `npm install && npm run build` and nothing
  else (section 0); the `.min.css` files it produces stay out of its commits
  by the ignore rule the scaffold writes.
- The graft pin costs its documented 392 MB (ADR 0026) in the new theme as in
  every project; recorded, not re-litigated.

## Rejected alternatives

**`wp-scripts build` for the CSS.** A bundler for a project with nothing to
bundle: it adds a webpack pass, an output tree and a config surface the theme
does not need, to produce files postcss produces in one command. The
"one toolchain" sentence was written for projects with JavaScript; keeping
its letter here would mean importing ADR 0022's complexity for zero benefit.

**Commit the min files.** Builds in git are the drift this harness keeps
removing — a hand edit to a `.min.css`, an unbuilt commit that ships stale
styles. The Core precedent commits them because core ships from SVN; a
client theme ships from an archive built after a build, and the ignore rule
plus the archive order carries the same guarantee without the drift.

**A bundler "for later, when the project adds JS".** The scaffold emits no
JavaScript (requirement 8) and the derivation is tree-shaped: the day the
project adds an entry, it gets the standard build. Pre-installing the
machinery is speculative weight, the exact thing MANIFEST section 4's
removals exist to avoid.

**SCSS with a compile step.** Native nesting is in every supported browser
and postcss parses it directly; a preprocessor would add a syntax, a config
and a build order for nothing the theme needs. The fleet's SCSS era ends
with the retired themes that carry it.

**Minifying in PHP at runtime.** Moves the cost to every page view and
fights the cache-bust requirement: `ver` would have to encode the source
hash, and the whole point of `wp_get_theme()->get('Version')` is that the
theme's own version is the cache key the updater already understands.

## Proof

The build ran for real on the validation theme, and the first thing it taught
is in the record: postcss-cli refuses `--ext` and `--base` without `--dir`, so
the derived command carries `--dir .`, and the scaffold's own package.json
ships byte-identical `build` and `start` scripts to the ones adoption's merge
writes — `test_the_scaffold_ships_the_same_invocations` pins that equality.

The second lesson is the one the gate layer exists for: the input glob
`assets/**/*.css` matches the previous run's `.min.css` too, so every build
minified its own artifacts — the first release archive contained
`global.min.min.min.css`, one generation per build. The negated glob
(`!assets/**/*.min.css`) is the fix, and the proof is three consecutive builds
with exactly one `.min.css` beside each source and zero cascades.

The standalone proof (DESIGN section 0): a clone of the theme with no access
to this repository runs `npm install && npm run build` and produces the three
`.min.css` files, `npm run lint:css` passes on the committed config, `composer
install` brings WPCS and PHPCS exits 0, and `wp dist-archive` packages 33 files
with none of the development paths in them.

On the live site the built artifacts are what the theme serves: the front
page links `global.min.css?ver=0.1.0` — the theme's own version on the query
string, the cache-bust requirement — and inlines the navigation stylesheet
(built from `core-navigation.min.css`) only because a navigation block
rendered; no button rendered, and the button's stylesheet is absent from the
page.
