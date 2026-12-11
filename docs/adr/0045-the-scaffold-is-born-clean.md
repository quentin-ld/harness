# ADR 0045 — the scaffold is born clean: the author is a token, the screenshot is a placeholder

Status: accepted
Relates to: DESIGN.md sections 4 and 6; `harness/scaffold.py`; `sources/scaffold/**`; `sources/common/blocks/readme-txt.skeleton.txt`; ADR 0040, ADR 0043, ADR 0044

## Context

Theme Check's first honest run — judging what ships (ADR 0044) — reported three
findings that trace not to any design choice but to the scaffold's own seed
files: no copyright notice, no screenshot, and a lowercase `Tags: wordpress`
line in the readme seed. A theme must be *born* clean; the alternative is
every scaffolded project starting life with a red report its owner did not
cause.

Two of the three are corrections to seed files: the readme seed loses the
lowercase tag line, and the copyright notice is emitted from the tokens. The
third is a real decision.

**The author is a token, never a hardcode.** The tokens file is the theme's
design source (ADR 0043); the author, the author URI and the year are design
facts of exactly the same kind — they are not the generator's to know. The
token schema gains a required `meta` block (`author`, `authorUri`, `year`).
The year is a token and *not* derived from the clock: the scaffold's contract
is that the same configuration yields byte-identical output, and a date
derived at scaffold time would break it every January. The style.css header
renders `Author`, `Author URI` and the GPL notice line
(`Copyright (C) <year> <author>`) from the tokens — the line Theme Check's
copyright check reads in `style.css` combined with the readme.

**The screenshot.** Two mechanisms were on the table.

A documented post-scaffold step that fails the release gate until a real
screenshot is committed forces the human act and can never ship a placeholder
— but it also means every pre-release is red until a design exists, and the
disposable validation theme, whose entire job is to close its stage with every
gate green, could then never close it. A gate that fails on absence is a gate
people route around, and this fleet's whole design has been the opposite bet.

So the scaffold ships a **deterministic placeholder PNG** — 1200×900, written
by a stdlib writer (`zlib` + `struct`, CRCs included), drawn from the tokens'
own palette: the header band, the hero, the footer, in the theme's colors.
Byte-identical like everything else the scaffold writes, and different tokens
make a different placeholder. It enters the scaffold ledger like any
generated file, which is what makes the replacement path work by design: the
day a real screenshot is committed, the file's hash stops matching the ledger
and regeneration leaves it alone — the project's decision, protected by the
same licence as every other hand edit. The residual risk — a placeholder
shipping to a client because nobody replaced it — is accepted and visible:
the placeholder is flat schematic bands, unmistakably not a design, and the
theme distributes client-side where a human reviews before delivery.

## Consequences

- A freshly scaffolded theme's Theme Check report is empty or carries only
  genuinely optional findings.
- The token schema is widened once (v1 gains `meta`); the loader still refuses
  unknown keys, and both shipped presets carry the block.
- `sources/common/blocks/readme-txt.skeleton.txt` loses its `Tags:` line for
  future seeds; existing projects own their readme.txt and are untouched.

## Proof

The validation theme is re-scaffolded from scratch and re-adopted; its Theme
Check report after the seed fixes carries no finding that traces to a seed
file — the remaining screenshot finding of the interim runs is the placeholder
doing its job and is gone the moment a real screenshot replaces it.
