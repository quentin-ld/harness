"""The font stock: how a mockup's family becomes shippable local woff2.

The scaffold embeds a font only when the tokens name it and the file
already sits in the stock; until the ingest command existed, the only way
in was a hand-placed file -- which is also how a licence gets forgotten.
This module holds:

- the ingest verifies the woff2 magic and refuses anything else (the
  stock embeds local woff2, and a renamed ttf is not one);
- the licence is mandatory: a stem of one the stock ships (OFL for the
  stock's OFL.txt) or a path to the licence text, copied in;
- idempotence: the same bytes, family and licence ingest again as a
  no-op; different bytes under the same name refuse without --force;
- provenance: one row per font in the stock's FONTS.md, the source and
  the date on the line;
- the scaffold refuses to embed a font when the stock carries no licence
  text at all (the violation the whole step exists to prevent).
"""

from __future__ import annotations

import unittest
from pathlib import Path

from harness.fonts import FontIngestError, ingest_font
from harness.scaffold import FONTS_DIR, ScaffoldError, _font_files

REPO = Path(__file__).resolve().parent.parent

# A real woff2: the stock's own nunito latin subset. Its bytes carry the
# signature the ingest verifies; the stock ships it today.
REAL_WOFF2 = FONTS_DIR / "nunito-latin.woff2"


def font_face_tokens(src: str) -> dict:
    return {
        "typography": {
            "fontFamilies": [
                {
                    "slug": "test",
                    "name": "Test",
                    "fontFamily": "Test, sans-serif",
                    "fontFace": [{"fontFamily": "Test", "src": [src]}],
                }
            ]
        }
    }


class FontIngestTest(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.stock = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        (self.stock / "OFL.txt").write_text("SIL OPEN FONT LICENSE", encoding="utf-8")

    def ingest(self, **kwargs):
        return ingest_font(self.stock, **kwargs)

    def test_a_real_woff2_ingests_with_its_licence_and_row(self) -> None:
        result = self.ingest(
            font=REAL_WOFF2,
            family="Concert One",
            licence="OFL",
            source="the peashup mockup's assets/fonts",
        )
        self.assertEqual(result.action, "ingested")
        self.assertEqual(result.licence, "OFL.txt")
        self.assertTrue((self.stock / "nunito-latin.woff2").is_file())
        row = (self.stock / "FONTS.md").read_text(encoding="utf-8")
        self.assertIn("| nunito-latin.woff2 | Concert One | OFL.txt |", row)
        self.assertIn("the peashup mockup's assets/fonts", row)

    def test_the_same_font_again_is_a_no_op(self) -> None:
        first = self.ingest(font=REAL_WOFF2, family="Concert One", licence="OFL")
        second = self.ingest(font=REAL_WOFF2, family="Concert One", licence="OFL")
        self.assertEqual(first.action, "ingested")
        self.assertEqual(second.action, "already ingested")

    def test_different_bytes_under_the_same_name_refuse_without_force(self) -> None:
        self.ingest(font=REAL_WOFF2, family="Concert One", licence="OFL")
        # Same name, different bytes: one byte flipped inside the file.
        data = bytearray((self.stock / "nunito-latin.woff2").read_bytes())
        data[-1] ^= 0xFF
        imposter = self.stock / "imposter.woff2"
        imposter.write_bytes(bytes(data))
        imposter.rename(self.stock / "nunito-latin.woff2")
        with self.assertRaises(FontIngestError) as ctx:
            self.ingest(font=REAL_WOFF2, family="Concert One", licence="OFL")
        self.assertIn("different bytes", str(ctx.exception))

    def test_a_non_woff2_file_is_refused_by_its_magic(self) -> None:
        fake = self.stock / "not-a-font.woff2"
        fake.write_bytes(b"PK\x03\x04 a zip is not a woff2")
        with self.assertRaises(FontIngestError) as ctx:
            self.ingest(font=fake, family="Test", licence="OFL")
        self.assertIn("is not a woff2 file", str(ctx.exception))

    def test_a_missing_licence_is_refused_with_the_stocks_options(self) -> None:
        with self.assertRaises(FontIngestError) as ctx:
            self.ingest(font=REAL_WOFF2, family="Concert One", licence="MIT")
        self.assertIn("no licence named 'MIT'", str(ctx.exception))
        self.assertIn("available in the stock: OFL", str(ctx.exception))
        self.assertIn("licence violation waiting for a distribution", str(ctx.exception))

    def test_a_licence_path_is_copied_into_the_stock(self) -> None:
        licence = self.stock / "apache-2.0.txt"
        licence.write_text("Apache License 2.0 text", encoding="utf-8")
        result = self.ingest(font=REAL_WOFF2, family="Open Sans", licence=str(licence))
        self.assertEqual(result.licence, "apache-2.0.txt")
        self.assertTrue((self.stock / "apache-2.0.txt").is_file())

    def test_the_family_is_required_not_guessed(self) -> None:
        with self.assertRaises(FontIngestError) as ctx:
            self.ingest(font=REAL_WOFF2, family="  ", licence="OFL")
        self.assertIn("family name is required", str(ctx.exception))
        self.assertIn("brotli", str(ctx.exception))


class FontStockScaffoldControlTest(unittest.TestCase):
    """The scaffold's side of the licence control."""

    def test_the_stock_ships_its_fonts_with_a_licence_text(self) -> None:
        files = _font_files(font_face_tokens("assets/fonts/nunito-latin.woff2"))
        destinations = [dest for dest, _ in files]
        self.assertIn("assets/fonts/nunito-latin.woff2", destinations)
        self.assertIn("assets/fonts/OFL.txt", destinations)

    def test_a_stock_without_licence_text_is_refused(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            stock = Path(tmp)
            stock.mkdir(exist_ok=True)
            (stock / "nunito-latin.woff2").write_bytes(REAL_WOFF2.read_bytes())
            from harness import scaffold

            original = scaffold.FONTS_DIR
            scaffold.FONTS_DIR = stock
            try:
                with self.assertRaises(ScaffoldError) as ctx:
                    scaffold._font_files(
                        font_face_tokens("assets/fonts/nunito-latin.woff2")
                    )
                self.assertIn("font-ingest", str(ctx.exception))
                self.assertIn("no licence text", str(ctx.exception))
            finally:
                scaffold.FONTS_DIR = original
