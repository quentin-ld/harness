# ADR 0051 — the scaffold ships Nunito and a peashup token preset

Status: accepted
Relates to: DESIGN.md sections 2 and 6; `harness/scaffold.py`; `sources/scaffold/fonts/`; `sources/scaffold/presets/`; `tests/test_scaffold.py`; ADR 0040, ADR 0043, ADR 0045

## Context

ADR 0043 made the tokens file the theme's design source, and ADR 0040 made
the scaffold a pure function of (slug, tokens). Two things were still true:
the only font the generator shipped was Jost
(`sources/scaffold/fonts/Jost-VariableFont_wght.woff2`), because
`_font_files()` refuses a token that names a font the generator does not
carry — a scaffolded theme can only embed fonts the scaffold ships. And the
only presets were `default` and `solarized`, both placeholders.

The first real theme to scaffold is peashup-v2, whose design system
(`peashup.com/peashup-v2-design/`, open-design export `3e67f53f-…`, DESIGN.md
v2.0) specifies **Nunito** as the single family ("Une seule famille", weight
200–1000 variable, latin + latin-ext subsets as local WOFF2). A scaffold that
could not embed the client's own font would be a scaffold that cannot build
the client's theme — the token contract would be theoretical exactly where it
matters.

## Decision

**The generator's font directory gains the two Nunito WOFF2 subsets the design
already ships as local files, and `sources/scaffold/presets/` gains a
`peashup.json` preset carrying the design-system tokens.**

1. `sources/scaffold/fonts/nunito-latin.woff2` and `nunito-latin-ext.woff2`
   are copied byte-identical from the design export
   (`peashup-v2-design/3e67f53f-…/assets/fonts/`), and `OFL.txt` gains the
   Nunito copyright line above the Jost one — the licence file ships beside
   every embedded font, and both fonts are OFL 1.1, so one notice file
   carrying both copyright lines is the honest artefact.
2. `sources/scaffold/presets/peashup.json` carries the design tokens:
   palette (ink/night/off/paper/lilas/violet family/butter family/soft/sand/
   sky/vert family/error/line-strong), the Nunito family with two `fontFace`
   entries (latin, latin-ext, `fontWeight: "200 1000"`), the fluid type scale
   (`micro` … `display`), the spacing scale (`3xs` 0.25rem … `xl` 5.5625rem),
   layout (`contentSize` 46rem, `wideSize` 78rem — the design's
   `--home-content-width`), the `custom` block with radii, hard shadows, focus
   ring, gutters and the translucent line colour (rgba is not a palette value,
   so it lives in `custom`, where the schema allows any CSS), and two
   `core/button` style variations (`button-primary` violet, `button-pay`
   butter).
3. **Tests before sources, applied:** `test_scaffold.py` now validates
   *every* preset file under `presets/` (the old test enumerated two names and
   would not have seen a third), and a new test scaffolds from `peashup` and
   asserts both Nunito files land beside an OFL notice that names the Nunito
   authors and that `theme.json` carries both font faces.

## Consequences

- `harness scaffold peashup-v2 --preset peashup` produces a theme whose
  identity, palette, type scale, spacing, layout and fonts are the design
  system's, byte-identical across runs (ADR 0040's acceptance still holds —
  the preset is data, not a timestamp).
- Any future theme can add its font the same way: drop the WOFF2 + licence
  line into `sources/scaffold/fonts/`, name it in a preset. The refusal in
  `_font_files()` stays: a token naming a font the generator does not ship
  is still an error, never a silent remote fetch (zero remote resources).
- The accent faces the design also exports (Concert One, Libre Caslon Text,
  Open Sans) are deliberately **not** shipped: DESIGN.md v2.0's rule is one
  family, and the preset is the statement of that rule. If a page later needs
  an accent face, that is a token change with its own ADR.

## Rejected alternatives

**Reference Google Fonts at runtime.** Zero remote resources is a fixed rule
of the rebuild; a `@import` or a remote `src` would also break the offline/DDEV
and airgapped proofs.

**Copy the fonts into the theme by hand after scaffolding.** The ledger
(ADR 0040) only tracks what the scaffold wrote; hand-copied fonts would be
invisible to `--regen`, and a tokens file naming them would fail
`_font_files()` on every regeneration. Fonts the tokens name must ship with
the generator.

**A per-theme font directory outside the generator.** That is the project
depending on the generator for an asset — the exact inversion of DESIGN
section 0.

## Proof

```bash
$ python3 -m unittest tests.test_scaffold -v
Ran 20 tests in 0.97s
OK   # includes test_every_shipped_preset_is_valid and
     # test_the_peashup_preset_fonts_land_with_their_licence

$ python3 -m unittest discover -s tests -t .
Ran 968 tests … OK   # full suite, recorded at commit time
```
