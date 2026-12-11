"""The theme.json gate's own halves: the vendored schema and the subset.

Two failure modes these tests exist to prevent, and both are quiet. The first
is an upstream schema revision that introduces a keyword the validator never
implemented: without the load-time refusal, the gate would keep validating
eleven of twelve keywords and report the document clean. The second is a
scaffold change that emits a theme.json upstream rejects -- the project's
own `$schema` property catches that live in an editor, but the generator's
push must catch it offline, in `tests/test_fleet_state.py`'s walk and here.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from harness import scaffold as S
from harness import themejson


# A schema exercising every keyword the validator implements, on purpose: a
# keyword that regresses into "silently ignored" fails the negative control
# below rather than passing documents it should reject.
MINI_SCHEMA = {
    "$schema": "http://json-schema.org/draft-07/schema#",
    "definitions": {
        "named": {"type": "string"},
    },
    "type": "object",
    "required": ["version"],
    "properties": {
        "version": {"type": "integer", "minimum": 1},
        "schema": {"$ref": "#/definitions/named"},
        "ratio": {"type": "number", "exclusiveMinimum": 0},
        "slug": {"type": "string", "pattern": "^[a-z]+$"},
        "shape": {"enum": ["flat", "tall"]},
        "mode": {"const": "native"},
        "list": {"type": "array", "items": {"type": "string"}, "uniqueItems": True, "minItems": 1},
        "either": {
            "oneOf": [
                {"type": "string"},
                {"type": "integer"},
            ]
        },
        "conditional": {
            "if": {"properties": {"kind": {"const": "wide"}}, "required": ["kind"]},
            "then": {"required": ["wideSize"]},
            "else": {"required": ["contentSize"]},
        },
    },
    "patternProperties": {"^custom[A-Z]": {"type": "string"}},
    "additionalProperties": False,
}


class VendoredSchemaTest(unittest.TestCase):
    def test_the_vendored_schema_loads(self) -> None:
        # The load-time refusal is the mechanism that keeps the subset honest:
        # this test is what makes an upstream keyword the validator does not
        # know a failing commit rather than a silent validation gap.
        themejson.load_schema()

    def test_a_schema_with_an_unimplemented_keyword_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "schema.json"
            path.write_text(
                json.dumps({"type": "object", "dependentSchemas": {}}), encoding="utf-8"
            )
            with self.assertRaises(themejson.SchemaError):
                themejson.load_schema(path)


class ValidateTest(unittest.TestCase):
    def errors(self, document: object) -> list[str]:
        return themejson.validate(document, MINI_SCHEMA, MINI_SCHEMA)

    def test_a_valid_document_passes(self) -> None:
        self.assertEqual(
            self.errors(
                {
                    "version": 3,
                    "schema": "a-name",
                    "ratio": 0.5,
                    "slug": "alpha",
                    "shape": "flat",
                    "mode": "native",
                    "list": ["one", "two"],
                    "either": "a string, not an integer",
                    "conditional": {"kind": "wide", "wideSize": "90vw"},
                    "customHeading": "matched by patternProperties",
                }
            ),
            [],
        )

    def test_every_keyword_it_implements_can_reject(self) -> None:
        # One document wrong in every keyword at once, and each keyword's
        # error in the list -- the negative controls in a single fixture,
        # because the point is coverage of the subset, not the messages.
        errors = self.errors(
            {
                "version": 0,  # minimum
                "schema": 3,  # $ref to a string type
                "ratio": 0,  # exclusiveMinimum
                "slug": "Alpha",  # pattern
                "shape": "round",  # enum
                "mode": "classic",  # const
                "list": ["one", "one"],  # uniqueItems
                "either": True,  # oneOf matches none
                "conditional": {"kind": "wide"},  # then-branch required
                "unknown": "additionalProperties: false",
            }
        )
        self.assertIn("$.version: below the minimum 1", errors)
        self.assertIn("$.schema: expected string, found int", errors)
        self.assertIn("$.ratio: must be greater than 0", errors)
        self.assertIn("$.slug: 'Alpha' does not match '^[a-z]+$'", errors)
        self.assertIn("$.shape: 'round' is not one of the allowed values", errors)
        self.assertIn("$.mode: must equal 'native'", errors)
        self.assertIn("$.list: duplicate items in a list that must be unique", errors)
        self.assertIn("$.either: matches 0 of the oneOf shapes, exactly one required", errors)
        self.assertIn("$.conditional: misses required key 'wideSize'", errors)
        self.assertIn("$: unknown key 'unknown'", errors)

    def test_a_missing_required_key_is_named(self) -> None:
        self.assertIn("$: misses required key 'version'", self.errors({}))

    def test_the_else_branch_applies_when_the_if_does_not_match(self) -> None:
        self.assertIn(
            "$.conditional: misses required key 'contentSize'",
            self.errors({"version": 3, "conditional": {"kind": "narrow"}}),
        )


class ScaffoldedThemeJsonTest(unittest.TestCase):
    """Both shipped presets, held to the vendored trunk schema.

    The scaffold assembles theme.json from the tokens file, so a token the
    schema rejects -- a font size as a string, a palette entry without a slug
    -- reaches this test as a schema disagreement rather than as a theme
    that fails on activation with no pointer to the key.
    """

    def test_both_presets_validate_clean(self) -> None:
        for preset in ("default", "solarized"):
            document = json.loads(S._theme_json("validation-block", S.load_preset(preset)))
            errors = themejson.validate_theme_json(document)
            self.assertEqual(errors, [], f"preset {preset!r} disagrees with the schema")

    def test_the_trunk_schema_rejects_a_misplaced_boolean(self) -> None:
        # The real bug this gate caught while being written: the scaffold put
        # text/background *colors* under settings.color, where the schema
        # allows only the boolean flags of those names. A regression to that
        # shape fails here with the path, not on a live site.
        document = json.loads(S._theme_json("validation-block", S.load_preset("default")))
        document["settings"]["color"]["text"] = "#1a1a1a"
        errors = themejson.validate_theme_json(document)
        self.assertTrue(any("settings.color.text" in error for error in errors))
