"""The font stock: how a mockup's family becomes shippable local woff2.

The scaffold embeds a font only when the tokens name it and the file
already sits in the stock (`sources/scaffold/fonts/`); until now the only
way in was a hand-placed file, which is also the way a licence gets
forgotten -- and an unlicensed font in a distributed theme is a licence
violation waiting for a reader. This module is the pipeline step the
mockup needs: `font-ingest` brings one woff2 in, verifies its magic,
refuses it without a licence, and records where it came from.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

STOCK_FILE = "FONTS.md"
PROVENANCE_HEADER = """# The scaffold's font stock

Every font the tokens may embed, with the licence that ships with it and
where it came from. `bin/harness font-ingest <file> --family <name>
--licence <OFL|path>` is the only way a font enters this directory -- a
font without its licence is a licence violation waiting for a
distribution, and the scaffold refuses to embed a stock that carries no
licence text at all.

| file | family | licence | source | ingested |
|---|---|---|---|---|
"""


class FontIngestError(Exception):
    """One sentence, the same contract the scaffold's own errors carry."""


@dataclass(frozen=True)
class IngestResult:
    """What one ingestion did, for the report the CLI prints."""

    font: str
    licence: str
    family: str
    action: str  # "ingested", "already ingested"


def _woff2_magic(data: bytes) -> bool:
    """True when the bytes carry the woff2 signature (`wOF2`)."""
    return data[:4] == b"wOF2"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _stock_row(font: str, family: str, licence: str, source: str, day: str) -> str:
    return f"| {font} | {family} | {licence} | {source} | {day} |"


def _stock_table(text: str) -> str:
    """The rows of the provenance table, as written (no reformat)."""
    rows = [
        line
        for line in text.splitlines()
        if line.startswith("| ") and not line.startswith("| file")
    ]
    return "\n".join(rows)


def _row_for(text: str, font: str) -> str | None:
    for line in text.splitlines():
        if line.startswith(f"| {font} |"):
            return line
    return None


def ingest_font(
    stock: Path,
    font: Path,
    family: str,
    licence: str,
    *,
    source: str | None = None,
    force: bool = False,
) -> IngestResult:
    """Bring one woff2 into the stock, licensed and recorded.

    ``stock`` is the scaffold's font directory; ``font`` the file to
    ingest; ``family`` the family name the tokens will declare (a woff2's
    name table is brotli-compressed, so the family is not guessed);
    ``licence`` either the stem of a licence file already in the stock
    (``OFL`` for the stock's ``OFL.txt``) or a path to the licence text to
    ship. Refuses: a non-woff2 file, a missing licence, a font whose
    bytes differ from the stock's copy (without ``force``). Idempotent:
    the same font, family and licence ingest as ``already ingested``.

    Raises ``FontIngestError`` with one sentence.
    """
    if not font.is_file():
        raise FontIngestError(f"no such font file: {font}")
    data = font.read_bytes()
    if not _woff2_magic(data):
        raise FontIngestError(
            f"{font.name} is not a woff2 file (the bytes do not start with the woff2 signature) -- the stock embeds local woff2 only"
        )
    if not family or not family.strip():
        raise FontIngestError(
            "a family name is required (--family): the tokens declare it and the woff2 name table cannot be read without brotli"
        )

    # The licence: a stem of one the stock already ships, or a text file
    # to ship beside it. A font without its licence is the whole point of
    # this command's existence.
    stock.mkdir(parents=True, exist_ok=True)
    licence_path = stock / f"{licence}.txt"
    if licence_path.is_file():
        licence_name = licence_path.name
    else:
        candidate = Path(licence)
        if not candidate.suffix == ".txt" and candidate.is_file():
            raise FontIngestError(
                f"the licence at {licence} is not a .txt file -- the stock ships licence texts, not documents"
            )
        if not candidate.is_file():
            available = ", ".join(
                sorted(path.stem for path in stock.glob("*.txt"))
            )
            raise FontIngestError(
                f"no licence named {licence!r} in the stock and no such file"
                f" (available in the stock: {available or 'none'}) -- a font"
                " without its licence is a licence violation waiting for a"
                " distribution"
            )
        licence_name = candidate.name
        (stock / licence_name).write_bytes(candidate.read_bytes())

    # Idempotence: the same bytes, family and licence are a no-op; a
    # different file under the same name is a decision, not a default.
    target = stock / font.name
    if target.is_file():
        if target.read_bytes() == data:
            return IngestResult(
                font=font.name,
                licence=licence_name,
                family=family.strip(),
                action="already ingested",
            )
        if not force:
            raise FontIngestError(
                f"{font.name} is already in the stock with different bytes"
                " -- pass --force to replace it, or ingest under the name"
                " your tokens declare"
            )
    target.write_bytes(data)

    # The provenance record: the table in FONTS.md, one row per font.
    provenance = stock / STOCK_FILE
    day = datetime.now(UTC).date().isoformat()
    source_note = source if source else str(font)
    text = (
        provenance.read_text(encoding="utf-8")
        if provenance.is_file()
        else PROVENANCE_HEADER
    )
    row = _stock_row(font.name, family.strip(), licence_name, source_note, day)
    existing = _row_for(text, font.name)
    if existing:
        text = text.replace(existing, row)
    else:
        if not text.endswith("\n"):
            text += "\n"
        text += row + "\n"
    provenance.write_text(text, encoding="utf-8")

    return IngestResult(
        font=font.name,
        licence=licence_name,
        family=family.strip(),
        action="ingested",
    )
