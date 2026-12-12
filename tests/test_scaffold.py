"""The scaffold, held to its own contract (ADR 0040, ADR 0043).

What these tests protect is the acceptance the owner stated: two scaffolds
from the same configuration are byte-identical, the command refuses what
exists, and regeneration rewrites only what the project has not edited —
the same licence `sync.prune_decision` grants before it deletes.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness import scaffold as S
from harness.project import Project
from harness.sources import SOURCES_DIR, SOURCES
from harness.sync import sync_project


def make_site(test: unittest.TestCase | None = None) -> Path:
    tmp = tempfile.TemporaryDirectory()
    if test is not None:
        test.addCleanup(tmp.cleanup)
    root = Path(tmp.name)
    (root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
    return root


def tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


class ScaffoldTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        (self.site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        self.tokens = S.load_preset("default")

    def test_two_scaffolds_from_the_same_config_are_byte_identical(self) -> None:
        # The acceptance, stated by the owner. Determinism covers the bytes;
        # anything less is a theme that renders differently depending on
        # which machine wrote it.
        S.scaffold(self.site, "alpha", self.tokens)
        other = make_site(self)
        S.scaffold(other, "alpha", self.tokens)
        self.assertEqual(
            tree(self.site / "wp-content/themes/alpha"),
            tree(other / "wp-content/themes/alpha"),
        )

    def test_the_command_refuses_an_existing_directory(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        with self.assertRaises(S.ScaffoldError):
            S.scaffold(self.site, "alpha", self.tokens)

    def test_a_report_run_writes_nothing(self) -> None:
        report = S.scaffold(self.site, "alpha", self.tokens, apply=False)
        self.assertTrue(report)
        self.assertFalse((self.site / "wp-content/themes/alpha").exists())

    def test_regeneration_rewrites_only_what_the_project_did_not_edit(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        root = self.site / "wp-content/themes/alpha"
        # A hand edit: the ledger no longer matches the tree.
        (root / "assets/css/global.css").write_text("/* hand edit */\n", encoding="utf-8")
        (root / ".config/tokens.json").write_text(
            (root / ".config/tokens.json").read_text(encoding="utf-8").replace(
                "42rem", "44rem"
            ),
            encoding="utf-8",
        )
        report = S.scaffold(self.site, "alpha", None, regen=True)
        joined = "\n".join(report)
        self.assertIn("~ assets/css/global.css (hand-edited — left alone)", joined)
        # The layout change reached every file the tokens drive.
        self.assertIn("+ theme.json (regenerated)", joined)
        theme = json.loads((root / "theme.json").read_text(encoding="utf-8"))
        self.assertEqual(theme["settings"]["layout"]["contentSize"], "44rem")
        # The hand edit survives.
        self.assertEqual(
            (root / "assets/css/global.css").read_text(encoding="utf-8"),
            "/* hand edit */\n",
        )

    def test_regen_without_a_ledger_is_an_error(self) -> None:
        with self.assertRaises(S.ScaffoldError):
            S.scaffold(self.site, "never-scaffolded", None, regen=True)

    def test_the_ledger_records_the_tokens_and_every_file(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        ledger = json.loads(
            (self.site / "wp-content/themes/alpha/.harness/scaffold.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(ledger["version"], 1)
        self.assertTrue(ledger["config_sha256"])
        self.assertIn("theme.json", ledger["files"])
        self.assertIn("assets/fonts/Jost-VariableFont_wght.woff2", ledger["files"])

    def test_the_font_lands_with_its_licence(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        root = self.site / "wp-content/themes/alpha"
        self.assertTrue((root / "assets/fonts/Jost-VariableFont_wght.woff2").is_file())
        self.assertTrue((root / "assets/fonts/OFL.txt").is_file())

    def test_theme_json_preregisters_the_button_base(self) -> None:
        # H-5 (ADR 0068): every block theme with a design system ships a
        # button, and the scaffold pre-registers its base -- the tokens'
        # own inverted pair, nothing invented. Gap B1 on peashup was a
        # scaffold omission; a theme born after this test cannot have it.
        S.scaffold(self.site, "alpha", self.tokens)
        theme = json.loads(
            (self.site / "wp-content/themes/alpha/theme.json").read_text(
                encoding="utf-8"
            )
        )
        button = theme["styles"]["blocks"]["core/button"]
        self.assertTrue(
            button["color"]["background"].startswith("var:preset|color|")
        )
        self.assertTrue(button["color"]["text"].startswith("var:preset|color|"))
        self.assertTrue(
            button["typography"]["fontSize"].startswith("var:preset|font-size|")
        )
        # The inversion is the point: the button's ground is the theme's
        # text color and its text the theme's ground, so a default button
        # is legible on the default background without a new token.
        self.assertNotEqual(
            button["color"]["background"], theme["styles"]["color"]["background"]
        )

    def test_theme_json_declares_v3_the_trunk_schema_and_no_defaults(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        theme = json.loads(
            (self.site / "wp-content/themes/alpha/theme.json").read_text(
                encoding="utf-8"
            )
        )
        self.assertEqual(theme["$schema"], "https://schemas.wp.org/trunk/theme.json")
        self.assertEqual(theme["version"], 3)
        self.assertFalse(theme["settings"]["typography"]["defaultFontSizes"])
        self.assertFalse(theme["settings"]["spacing"]["defaultSpacingSizes"])
        self.assertTrue(theme["settings"]["typography"]["fontFamilies"][0]["fontFace"])

    def test_the_scaffolded_directory_is_a_project_the_registry_understands(self) -> None:
        # The adoption precondition: after the owner's `git init`, discovery
        # must find a theme whose shape is theme-block — nothing in the
        # scaffold may need a hand-written file sync expects to read.
        S.scaffold(self.site, "alpha", self.tokens)
        root = self.site / "wp-content/themes/alpha"
        (root / ".git").mkdir()
        project = Project.load(root)
        self.assertEqual(project.kind, "theme")
        self.assertEqual(project.shape, "theme-block")
        self.assertTrue(project.has_package_json)
        self.assertTrue(project.has_composer)

    def test_adoption_rewrites_the_scripts_without_breaking_the_manifests(self) -> None:
        # The first real adoption caught this: the merge template embeds the
        # build command, whose shell quotes are JSON source to a raw render —
        # `template is not JSON`, and a theme that could not be adopted until
        # the renderer learned that merge facts travel escaped. And the values
        # the merge re-declares must be the ones the scaffold shipped, so the
        # adoption changes behaviour in nothing it did not come to add.
        S.scaffold(self.site, "alpha", self.tokens)
        root = self.site / "wp-content/themes/alpha"
        before = json.loads((root / "package.json").read_text(encoding="utf-8"))
        (root / ".config/stylelint").mkdir(parents=True)
        (root / ".config/stylelint/nesting.css").write_text(
            "a { &:hover { color: red; } }\n", encoding="utf-8"
        )

        project = Project.load(root)
        sync_project(project)

        merged = json.loads((root / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(merged["scripts"]["build"], before["scripts"]["build"])
        self.assertEqual(merged["scripts"]["start"], before["scripts"]["start"])
        self.assertEqual(merged["scripts"]["lint"], before["scripts"]["lint"])
        self.assertEqual(merged["scripts"]["format"], before["scripts"]["format"])
        # The committed nesting fixture stays inside the lint the merge owns.
        self.assertIn(".config/stylelint/**/*.{scss,css}", merged["scripts"]["lint:css"])

    def test_invalid_tokens_are_refused_by_name(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "tokens.json"
        path.write_text(
            json.dumps({"version": 2, "colour": [], "layout": {}}), encoding="utf-8"
        )
        with self.assertRaises(S.ScaffoldError) as caught:
            S.load_tokens(path)
        message = str(caught.exception)
        self.assertIn("unknown key 'colour'", message)
        self.assertIn("'version' must be 1", message)
        self.assertIn("'color.palette'", message)

    def test_every_shipped_preset_is_valid(self) -> None:
        # ADR 0051: a preset is a source — every file under presets/ is
        # validated, so a new one cannot ship broken.
        names = sorted(p.stem for p in S.PRESETS_DIR.glob("*.json"))
        self.assertIn("peashup", names)
        for name in names:
            with self.subTest(preset=name):
                self.assertTrue(S.validate_tokens(S.load_preset(name)) == [])

    def test_the_peashup_preset_fonts_land_with_their_licence(self) -> None:
        # ADR 0051: the peashup preset embeds Nunito (latin + latin-ext); the
        # font bytes the tokens name must exist in the generator's fonts dir
        # and land in the project beside the OFL notice.
        tokens = S.load_preset("peashup")
        S.scaffold(self.site, "alpha", tokens)
        root = self.site / "wp-content/themes/alpha"
        self.assertTrue((root / "assets/fonts/nunito-latin.woff2").is_file())
        self.assertTrue((root / "assets/fonts/nunito-latin-ext.woff2").is_file())
        licence = (root / "assets/fonts/OFL.txt").read_text(encoding="utf-8")
        self.assertIn("Nunito Project Authors", licence)
        theme = json.loads((root / "theme.json").read_text(encoding="utf-8"))
        faces = theme["settings"]["typography"]["fontFamilies"][0]["fontFace"]
        self.assertEqual(len(faces), 2)

    def test_the_tokens_carry_the_author_and_the_year(self) -> None:
        # ADR 0045: the author, the author URI and the year are design facts
        # of the same kind as the colours -- the generator's business is to
        # render them, never to know them. The year is a token and not the
        # clock: the clock would break byte-identity every January.
        data = dict(self.tokens)
        data.pop("meta")
        errors = S.validate_tokens(data)
        self.assertIn("'meta' must be an object with author, authorUri and year", errors)
        data["meta"] = {"author": "X", "authorUri": "https://x.example/", "year": "2030"}
        self.assertIn("'meta.year' must be an integer", S.validate_tokens(data))
        data["meta"] = {"author": "", "authorUri": "https://x.example/", "year": 2030}
        self.assertIn("'meta.author' must be a non-empty string", S.validate_tokens(data))

    def test_the_born_theme_carries_the_author_and_the_copyright(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        style = (self.site / "wp-content/themes/alpha/style.css").read_text(encoding="utf-8")
        meta = self.tokens["meta"]
        self.assertIn(f"Author: {meta['author']}", style)
        self.assertIn(f"Author URI: {meta['authorUri']}", style)
        self.assertIn(f"Copyright (C) {meta['year']} {meta['author']}", style)

    def test_the_style_template_carries_no_hardcoded_author(self) -> None:
        # The generator does not know who owns the theme: the header renders
        # the tokens' meta block (ADR 0045). The preset's placeholder data
        # ("the owner") is config; a hardcode in the template would be the
        # generator speaking for every project it scaffolds.
        template = (SOURCES_DIR / "scaffold/style.css").read_text(encoding="utf-8")
        self.assertIn("Author: {{PROJECT_AUTHOR}}", template)
        self.assertNotIn("the owner", template)

    def test_the_screenshot_is_a_deterministic_png_drawn_from_the_tokens(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        shot = self.site / "wp-content/themes/alpha/screenshot.png"
        self.assertTrue(shot.is_file())
        head = shot.read_bytes()[:24]
        self.assertEqual(head[:8], b"\x89PNG\r\n\x1a\n")
        # 1200x900, 8-bit RGBA: the dimensions WordPress recommends.
        self.assertEqual(head[16:20], (1200).to_bytes(4, "big"))
        self.assertEqual(head[20:24], (900).to_bytes(4, "big"))
        other = make_site(self)
        S.scaffold(other, "alpha", self.tokens)
        self.assertEqual(
            shot.read_bytes(),
            (other / "wp-content/themes/alpha/screenshot.png").read_bytes(),
        )

    def test_the_screenshot_changes_with_the_tokens(self) -> None:
        S.scaffold(self.site, "alpha", self.tokens)
        shot = self.site / "wp-content/themes/alpha/screenshot.png"
        dark = dict(self.tokens)
        dark = json.loads(json.dumps(self.tokens))
        dark["color"]["palette"][0]["color"] = "#101010"
        other = make_site(self)
        S.scaffold(other, "alpha", dark)
        self.assertNotEqual(
            shot.read_bytes(),
            (other / "wp-content/themes/alpha/screenshot.png").read_bytes(),
        )

    def test_the_function_prefix_survives_a_hyphenated_slug(self) -> None:
        # A slug with hyphens is a fine theme name and a PHP syntax error as a
        # function prefix: the first lint run over the scaffolded theme died
        # on `validation-block_style_source` — unexpected token "-". The
        # prefix is the slug with hyphens as underscores, and the template
        # renders function names from it, never from the slug.
        facts = S.scaffold_facts("validation-block", self.tokens)
        self.assertEqual(facts["PROJECT_FUNCTION_PREFIX"], "validation_block")
        S.scaffold(self.site, "validation-block", self.tokens)
        functions = (
            self.site / "wp-content/themes/validation-block/functions.php"
        ).read_text(encoding="utf-8")
        self.assertIn("function validation_block_style_source", functions)
        self.assertNotIn("validation-block_style_source", functions)

    def test_scaffold_sources_are_disjoint_from_sync(self) -> None:
        # The two channels must never share a *declaration*: a scaffold
        # template declared in SOURCES would ship on every sync, the exact
        # opposite of the boundary. Destinations may overlap on purpose —
        # the scaffold writes composer.json and package.json precisely so
        # the merges have a file to merge into (ADR 0040).
        sync_srcs = {source.src for source in SOURCES}
        self.assertEqual(
            sorted(
                f"{entry.src} (also declared for sync)"
                for entry in S.TEMPLATES
                if entry.src in sync_srcs
            ),
            [],
        )
