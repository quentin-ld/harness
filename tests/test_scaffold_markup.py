"""The scaffold's markup must agree with its own attribute JSON.

The validity oracle (`bin/harness validate`, ADR 0054) re-runs each block's
save() and compares; the scaffold that generates new themes shipped seven
files whose attribute JSON declared spacing paddings and colours the
wrapper HTML never carried — every theme scaffolded from them opened with
recovery notices, and the pilot theme carried nine invalid subjects, its
every file, while every earlier gate stayed green. That defect class is
exactly what this test holds: **attributes and HTML must agree**, the rule
`gutenberg-content` teaches, verified here at the source that generates
new themes.

The full save() comparison stays where it belongs — the on-demand oracle,
proven live over the scaffold in ADR 0060's record; this is the structural
half that runs in seconds on every commit.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCAFFOLD = REPO / "sources/scaffold"

GROUP_OPENER = re.compile(r"<!-- wp:group (\{.*?\}) -->\n(<[a-z]+[^>]*>)")
BUTTON_OPENER = re.compile(
    r"<!-- wp:button (\{.*?\}) -->\n<div class=\"wp-block-button\"><a class=\"([^\"]*)\""
)


def preset_css(value: str, kind: str) -> str:
    """The CSS custom property save() writes for a preset reference."""
    if isinstance(value, str) and value.startswith(f"var:preset|{kind}|"):
        return f"var(--wp--preset--{kind}--{value.split('|')[-1]})"
    return value


def scaffold_files() -> list[Path]:
    return sorted(SCAFFOLD.rglob("*.php")) + sorted(SCAFFOLD.rglob("*.html"))


class ScaffoldMarkupAgreementTest(unittest.TestCase):
    def test_every_style_the_group_json_declares_is_in_the_wrapper(self) -> None:
        # save() serializes color first, then background-color, then the
        # paddings top/right/bottom/left — the order itself is part of the
        # comparison, so the scaffold writes it exactly.
        checked = 0
        for path in scaffold_files():
            for match in GROUP_OPENER.finditer(path.read_text(encoding="utf-8")):
                attrs = json.loads(match.group(1))
                style = attrs.get("style", {})
                padding = style.get("spacing", {}).get("padding", {})
                color = style.get("color", {})
                if not padding and not color:
                    continue
                checked += 1
                wrapper = match.group(2)
                expected: list[str] = []
                if color.get("text"):
                    expected.append(f"color:{preset_css(color['text'], 'color')}")
                if color.get("background"):
                    expected.append(
                        f"background-color:{preset_css(color['background'], 'color')}"
                    )
                for side in ("top", "right", "bottom", "left"):
                    if side in padding:
                        expected.append(
                            f"padding-{side}:{preset_css(padding[side], 'spacing')}"
                        )
                style_attr = re.search(r'style="([^"]*)"', wrapper)
                self.assertIsNotNone(
                    style_attr, f"{path.name}: group wrapper carries no style attribute"
                )
                self.assertEqual(
                    style_attr.group(1),  # type: ignore[union-attr]
                    ";".join(expected),
                    f"{path.name}: the style attribute must be save()'s exact serialization",
                )
                classes = re.search(r'class="([^"]*)"', wrapper)
                class_list = classes.group(1).split() if classes else []  # type: ignore[union-attr]
                if color.get("text"):
                    self.assertIn("has-text-color", class_list, f"{path.name}")
                if color.get("background"):
                    self.assertIn("has-background", class_list, f"{path.name}")
        self.assertGreater(checked, 0, "no scaffold group declares styles; the pattern moved")

    def test_every_colour_the_button_json_declares_is_in_the_link_classes(self) -> None:
        # The conditional classes are the comparison: textColor X and
        # backgroundColor Y must appear as has-X-color and
        # has-Y-background-color, with has-text-color and has-background.
        checked = 0
        for path in scaffold_files():
            for match in BUTTON_OPENER.finditer(path.read_text(encoding="utf-8")):
                attrs = json.loads(match.group(1))
                text_color = attrs.get("textColor")
                background = attrs.get("backgroundColor")
                if not text_color and not background:
                    continue
                checked += 1
                classes = match.group(2).split()
                if text_color:
                    self.assertIn(
                        f"has-{text_color}-color", classes, f"{path.name}"
                    )
                    self.assertIn("has-text-color", classes, f"{path.name}")
                if background:
                    self.assertIn(
                        f"has-{background}-background-color", classes, f"{path.name}"
                    )
                    self.assertIn("has-background", classes, f"{path.name}")
                self.assertIn("wp-block-button__link", classes, f"{path.name}")
                self.assertIn("wp-element-button", classes, f"{path.name}")
        self.assertGreater(checked, 0, "no scaffold button declares colours; the pattern moved")

    def test_the_preset_references_use_double_dashes(self) -> None:
        # var(--wp--preset--spacing--70): one dash between the kind and the
        # slug is a silent style miss — the CSS variable does not exist and
        # every padding quietly stops applying.
        for path in scaffold_files():
            text = path.read_text(encoding="utf-8")
            for bad in re.findall(r"--wp--preset--[a-z]+-[0-9a-z]+\"", text):
                self.fail(
                    f"{path.name}: '{bad}' — the preset reference lost a dash; "
                    "the variable must be --wp--preset--<kind>--<slug>"
                )

    def test_the_scaffold_still_carries_the_patterns_it_always_did(self) -> None:
        # The fixer rewrote wrappers; it must not have rewritten structure:
        # the same markup files, still present, none renamed away.
        names = {path.name for path in scaffold_files()}
        self.assertLessEqual(
            {"footer.html", "header.html", "cta.php", "footer.php", "header.php", "hero.php", "reassurance.php"},
            names,
        )
