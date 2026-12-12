# ADR 0072 — the font stock: a mockup family enters the pipeline licensed

Status: accepted
Relates to: `harness/fonts.py` (new), `harness/cli.py` (`font-ingest`), `harness/scaffold.py` (`_font_files`), `sources/scaffold/fonts/FONTS.md`; `tests/test_font_ingest.py`; the 2026-12-12 grilling record (T-12, from the second pass: "the scaffold raises on any family it does not ship — the pipeline has no step that brings a mockup family in as local woff2 + licence")

## Context

The scaffold embeds a font only when the tokens name it and the file
already sits in the stock (`sources/scaffold/fonts/`) — it raises
otherwise, by design, because an unshipped family is a theme that renders
with the wrong font. Until now the only way into the stock was a
hand-placed file, and a hand-placed file is also how a licence gets
forgotten: the scaffold ships whatever licence texts happen to sit in the
directory and never asks whether one exists. A mockup arrives with
woff2 files and no licence texts at all — web exports strip them — so
"bring the design's fonts in" had no honest path: the file could be
copied by hand and the licence would be nobody's job.

## Decision

A generator command, `bin/harness font-ingest <file.woff2> --family
<name> --licence <OFL|path>`:

- **magic verified**: the bytes must carry the woff2 signature — the
  stock embeds local woff2, and a renamed ttf is not one;
- **the family is named, not guessed**: a woff2's name table is
  brotli-compressed and unreadable without a decoder, so the family
  argument is the record the tokens will declare against;
- **the licence is mandatory**: `--licence=OFL` ships the stock's own
  OFL.txt with the font; a path is copied into the stock as its own
  `.txt`. A missing licence is refused with the stock's available options
  and the one sentence the whole step exists for: *a font without its
  licence is a licence violation waiting for a distribution*;
- **provenance is recorded**: the stock's `FONTS.md` carries one row per
  font — file, family, licence, where it came from, the day it entered —
  so the tree answers "whose font is this and under what terms" without
  asking anyone's memory;
- **idempotent**: the same bytes, family and licence ingest again as a
  no-op; different bytes under the same name refuse without `--force`.

The scaffold's side of the control: `_font_files` now refuses to embed a
font when the stock carries no licence text at all — the violation the
ingest command exists to prevent is also impossible to ship by deleting
a file.

The tokens stay the project's plan: the command brings the font into the
stock (the pipeline's prerequisite), the tokens declare the face
(`fontFace[].src`), the scaffold ships the file with the licence texts.
The command's report names the `src` the tokens want.

## Consequences

- A mockup's font enters the theme the way everything else does — as
  data through a command that owns the invariants — and every shipped
  font answers for its licence in the tree itself.
- The stock is small and honest: what is in it is in `FONTS.md`, and the
  scaffold ships only what tokens name, so a font ingested for a design
  that later dropped it costs nothing to any theme.
- The peashup pilot proved it live: the export's `concert-one.woff2`
  (the older design's display family, OFL) ingested from the real
  mockup directory with its provenance row written; the current Accord
  design uses one family (Nunito, already shipped), so the stock carries
  the proof, not a theme change.
