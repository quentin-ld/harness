# ADR 0043 — the tokens file is the theme's design source

Status: accepted
Relates to: DESIGN.md sections 0, 2 and 6; `harness/scaffold.py` (ADR 0040); `sources/scaffold/**`; `docs/MANIFEST.md` section 2; ADR 0041, ADR 0042

## Context

Requirement 3 fixes the input: a token configuration — colours, typography,
spacing, layout widths — committed **in the generated project**, and a
deterministic scaffold: same config in, byte-identical theme out. A Solarized
preset ships as an optional input for internal projects.

Everything the tokens feed is already fixed by the requirements:

- `theme.json` v3, `$schema` on the trunk schema, `defaultFontSizes: false`
  and `defaultSpacingSizes: false`;
- every design value reaches the page as a **preset** or a
  `settings.custom` CSS custom property — never a raw value in a template or
  a pattern (the markup scan reads for that, ADR 0041);
- block style variations live in `/styles/*.json` with a root `blockTypes`
  property, and the contrast gate reads their palettes (ADR 0041);
- fonts are embedded locally and declared via `fontFace` in `theme.json`; no
  remote resource of any kind;
- `theme.json` stays lean: the CSS it generates is inlined by WordPress in
  the head, and nothing on this side minifies it.

The open question is not whether the tokens exist — it is where the file
lives, what its schema is, and who owns the rendering.

## Decision

**`.config/tokens.json`, committed in the project, is the design source; the
scaffold is its only reader, and it renders the whole tree from it.**

1. **Location: `.config/tokens.json`.** Beside the toolchain configuration
   the harness already seeds, visible to a developer, invisible to
   WordPress. It is input, not runtime state: a standalone clone never reads
   it — it builds from `theme.json` and the CSS (section 0) — and only
   `harness scaffold --regen` (ADR 0040) consumes it.

2. **Schema, versioned and validated at scaffold time.** Version 1 is:

   - `color`: a palette (slug, name, hex) and semantic roles mapping onto it;
   - `typography`: font families with their `fontFace` declarations
     (`fontFamily`, `fontWeight`, `fontStyle`, local `src` paths under
     `assets/fonts/`), font sizes, line heights;
   - `spacing`: spacing sizes and any custom properties;
   - `layout`: `contentSize`, `wideSize`;
   - `styles`: per-variation overrides, one entry per `/styles/*.json`
     the tree will carry.

   The scaffold validates with the stdlib, refuses unknown keys with the
   offending path, and normalises nothing silently: a value the renderer
   does not understand is an error, not a guess. Determinism is total —
   fixed key order, no timestamps, sorted where the file does not carry an
   explicit order — because "same config in, byte-identical theme out" is the
   acceptance, tested by scaffolding twice and diffing (ADR 0040).

3. **Rendering, once, into three surfaces:**
   - `theme.json`: the palette as `color.palette` presets, the typography and
     spacing presets with the `default*` flags off, `settings.custom` for
     every value that is not a preset, `fontFace` for the embedded fonts, the
     trunk `$schema`;
   - `/styles/*.json`: one file per token variation, each with the root
     `blockTypes` it styles;
   - the CSS and the patterns: only preset classes and
     `var(--wp--preset--*)` / `var(--wp--custom--*)` references — no raw
     value anywhere a template or pattern can carry it.

   `theme.json` itself is scaffold output like the rest: hand-edited, the
   regen path skips it and says so (ADR 0040); the fleet's schema gate holds
   it (ADR 0041).

4. **The fonts are files the tokens name.** A `fontFace` entry names a
   `src` under `assets/fonts/`; the scaffold renders the declaration and
   expects the bytes there. The default preset ships one embedded family —
   `sources/scaffold/fonts/`, one OFL-licensed woff2 with its licence file,
   copied in at scaffold time so the acceptance ("activates, no remote
   resource") holds on day one. Which family is an owner choice recorded at
   execution; swapping it is one file and one tokens entry, and it is the
   only binary the generator ships into a project.

5. **The Solarized preset is an optional input, not a dependency.**
   `sources/scaffold/presets/solarized.json` is a full version-1 tokens file;
   `harness scaffold <slug> --preset solarized` copies it to
   `.config/tokens.json` and the copy is the project's from the first commit.
   The generated theme never references the preset, the generator, or
   anything upstream — the tokens file is self-contained by the time it
   lands, which is what makes "internal projects only" a routing fact rather
   than a dependency.

6. **Text domain and strings are tokens-adjacent facts, fixed at scaffold
   time:** the theme's text domain is the slug, `__()` wraps every pattern
   string from day one, the strings are French, and nothing in the scaffold
   translates `wp_template` — the Polylang wall was hit in production, and
   the door that stays open is the patterns' PHP and later localized parts,
   not template translation.

## Consequences

- A design change on a live theme is: edit `.config/tokens.json`, run
  `harness scaffold <slug> --regen`, read the skip report, commit. The
  tokens file is to the theme what `theme.json` is to WordPress: the one
  place a design decision lives.
- `theme.json` is generated output with a generator-side gate (ADR 0041) —
  the fleet's first file that is both project content and gateable
  declaration. The boundary holds because the gate reads and never writes.
- The regen path makes the byte-identical guarantee testable for the
  project's whole life, not only at birth: same tokens, same templates, same
  bytes, on any machine, any day.
- `docs/MANIFEST.md` section 2's scaffold subsection documents the tokens
  schema alongside the file list — the contract a future onboarding reads.

## Rejected alternatives

**Tokens in the generator, not the project.** Breaks section 0 twice: the
regen path would be the only way to change a client's design, and a
standalone clone could not even document where its own colours came from.
The file belongs to the project; the generator keeps only the presets it
offers as inputs.

**Theme.json as the token source (regen reads theme.json).** It is output —
merged, normalised by WordPress, and hand-editable by design. Reading design
intent back out of rendered output is the declaration/use confusion this
fleet's defect table is made of, and a hand edit would silently become the
new design.

**CSS custom properties in a hand-written sheet as the source.** The palette
must reach the editor UI, the presets and the style variations, not just the
stylesheets; a source that only CSS reads cannot render `theme.json`.

**A second format (YAML/TOML) for readability.** The renderer, the validator
and the diffing all work on JSON; the file is edited rarely and diffed often,
and JSON diffs are the reviewable ones.

**Generating CSS custom properties by hand into the stylesheet.** WordPress
emits `settings.custom` as `--wp--custom--*` variables on its own; emitting
them twice is the drift the requirement's "presets or settings.custom, never
a raw value" exists to prevent.

## Proof

The tokens file is committed in the project it styles —
`.config/tokens.json` in the validation theme, version 1, the schema the
loader refuses to widen — and the theme.json assembled from it validates clean
against the vendored trunk schema, both presets, pinned by
`test_both_presets_validate_clean`.

The determinism the decision rests on is the owner's own acceptance criterion,
proved live: two scaffolds from the same tokens into two clean site roots are
byte-identical, and the live theme differs from a fresh scaffold only by its
build artifacts. The Solarized preset ships as the second input
(`--preset solarized`) and is held to the same validation as the default; the
live validation theme runs the default, which is where every gate was proved.
