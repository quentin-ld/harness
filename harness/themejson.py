"""The theme.json gate: a vendored schema and a stdlib subset validator.

The trunk schema is vendored through the mirrors mechanism (ADR 0041): the
artifact lives in ``mirrors/``, out of the projects, fetched by a deliberate
run with the URL and its sha256 recorded beside it — the ADR 0012 pattern
applied to a spec rather than a handbook page. The validator is a **subset**
of JSON Schema draft-07: it implements the keywords the theme.json schema
actually uses, and it *refuses* the schema if the upstream file ever uses a
keyword it does not implement, so an upstream revision fails loudly instead
of silently validating less. The generator's fleet gate
(``tests/test_fleet_state.py``) runs it over every ``theme-block`` project;
the project's own ``$schema`` property gives a standalone editor live
validation against upstream, and section 0 keeps the two halves honest: the
project needs nothing from this repository to lint or build.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

MIRRORS = Path(__file__).resolve().parent.parent / "mirrors"
SCHEMA_PATH = MIRRORS / "theme-json-schema.json"

# The keywords this validator implements, plus the annotations it ignores.
# Anything else in the vendored schema is an error at load time — the whole
# point of the subset is that it cannot quietly stop validating a keyword.
IMPLEMENTED = {
    "type",
    "enum",
    "const",
    "properties",
    "patternProperties",
    "additionalProperties",
    "required",
    "items",
    "oneOf",
    "anyOf",
    "allOf",
    "minimum",
    "maximum",
    "exclusiveMinimum",
    "pattern",
    "propertyNames",
    "uniqueItems",
    "minItems",
    "if",
    "then",
    "else",
}
# `explainer`, `createTheme` and `reference` are the schema's own comment
# block — the `//` definition — and `$schema`/`definitions`/`title`/`default`
# assert nothing. The one annotation worth naming: WordPress's schema carries
# its upstream documentation links as keys, and a walker that refused them
# would refuse the schema for documenting itself.
ANNOTATIONS = {
    "title",
    "description",
    "default",
    "$schema",
    "definitions",
    "$ref",
    "explainer",
    "createTheme",
    "reference",
}


class SchemaError(Exception):
    """The vendored schema uses a keyword the validator does not implement."""


def load_schema(path: Path = SCHEMA_PATH) -> dict[str, Any]:
    """Load the vendored schema, refusing keywords the subset does not cover.

    The refusal is the load-bearing half: an upstream schema revision that
    introduces, say, ``dependentSchemas`` must fail a generator commit rather
    than validate eleven of its twelve keywords.
    """
    schema = json.loads(Path(path).read_text(encoding="utf-8"))
    unknown: set[str] = set()

    def walk(node: dict[str, Any]) -> None:
        """Recurse through the schema's *schema-valued* keywords only.

        `properties` and `patternProperties` map property names to schemas —
        the names are data, not keywords, and a walker that read them as
        keywords would refuse the very schema it was written for.
        """
        for key, value in node.items():
            if key in ("properties", "patternProperties", "definitions") and isinstance(value, dict):
                for child in value.values():
                    if isinstance(child, dict):
                        walk(child)
            elif key in ("items", "additionalProperties", "propertyNames", "if", "then", "else") and isinstance(value, dict):
                walk(value)
            elif key in ("allOf", "anyOf", "oneOf") and isinstance(value, list):
                for child in value:
                    if isinstance(child, dict):
                        walk(child)
            elif key not in IMPLEMENTED and key not in ANNOTATIONS:
                unknown.add(key)

    walk(schema)
    if unknown:
        raise SchemaError(
            f"the vendored theme.json schema uses keyword(s) this validator "
            f"does not implement: {', '.join(sorted(unknown))}"
        )
    return schema if isinstance(schema, dict) else {}


def _resolve(schema: dict[str, Any], root: dict[str, Any]) -> dict[str, Any]:
    """Follow one internal ``$ref``, the only reference shape used."""
    ref = schema["$ref"]
    if not ref.startswith("#/"):
        raise SchemaError(f"external $ref is not supported: {ref}")
    node: Any = root
    for part in ref[2:].split("/"):
        node = node[part.replace("~1", "/").replace("~0", "~")]
    return node


def _matches_type(value: Any, expected: str) -> bool:
    return {
        "object": lambda v: isinstance(v, dict),
        "array": lambda v: isinstance(v, list),
        "string": lambda v: isinstance(v, str),
        "boolean": lambda v: isinstance(v, bool),
        "null": lambda v: v is None,
        "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
        "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
    }.get(expected, lambda v: True)(value)


def validate(
    value: Any,
    schema: dict[str, Any],
    root: dict[str, Any] | None = None,
    path: str = "$",
    errors: list[str] | None = None,
) -> list[str]:
    """Validate ``value`` against ``schema``; return every error as a string.

    The error messages carry the path of the offending value, because the
    reader of a finding is a person editing one key in a theme.json.
    """
    if errors is None:
        errors = []
    if root is None:
        root = schema
    if "$ref" in schema:
        return validate(value, _resolve(schema, root), root, path, errors)

    if "allOf" in schema:
        for subschema in schema["allOf"]:
            validate(value, subschema, root, path, errors)
    if "anyOf" in schema:
        if not any(
            not validate(value, subschema, root, path, []) for subschema in schema["anyOf"]
        ):
            errors.append(f"{path}: matches none of the allowed shapes (anyOf)")
    if "oneOf" in schema:
        matched = sum(
            1
            for subschema in schema["oneOf"]
            if not validate(value, subschema, root, path, [])
        )
        if matched != 1:
            errors.append(
                f"{path}: matches {matched} of the oneOf shapes, exactly one required"
            )
    if "if" in schema:
        # A conditional schema asserts nothing by itself; `then` and `else`
        # apply only on the branch the `if` selects.
        branch = "then" if not validate(value, schema["if"], root, path, []) else "else"
        if branch in schema:
            validate(value, schema[branch], root, path, errors)

    expected = schema.get("type")
    if isinstance(expected, str) and not _matches_type(value, expected):
        errors.append(f"{path}: expected {expected}, found {type(value).__name__}")
        return errors
    if isinstance(expected, list) and not any(
        _matches_type(value, name) for name in expected
    ):
        errors.append(f"{path}: expected one of {', '.join(expected)}")
        return errors
    if "const" in schema and value != schema["const"]:
        errors.append(f"{path}: must equal {schema['const']!r}")
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: {value!r} is not one of the allowed values")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            errors.append(f"{path}: below the minimum {schema['minimum']}")
        if "maximum" in schema and value > schema["maximum"]:
            errors.append(f"{path}: above the maximum {schema['maximum']}")
        if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
            errors.append(
                f"{path}: must be greater than {schema['exclusiveMinimum']}"
            )
    if isinstance(value, str):
        if "pattern" in schema and not _regex_matches(schema["pattern"], value):
            errors.append(f"{path}: {value!r} does not match {schema['pattern']!r}")

    if isinstance(value, list):
        items = schema.get("items")
        if isinstance(items, dict):
            for index, item in enumerate(value):
                validate(item, items, root, f"{path}[{index}]", errors)
        if schema.get("uniqueItems") and len(value) != len({json.dumps(v, sort_keys=True) for v in value}):
            errors.append(f"{path}: duplicate items in a list that must be unique")
        if "minItems" in schema and len(value) < schema["minItems"]:
            errors.append(f"{path}: fewer than the {schema['minItems']} item(s) required")

    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                errors.append(f"{path}: misses required key {name!r}")
        properties = schema.get("properties", {})
        for name, subschema in properties.items():
            if name in value:
                validate(value[name], subschema, root, f"{path}.{name}", errors)
        for pattern, subschema in schema.get("patternProperties", {}).items():
            for name in value:
                if _regex_matches(pattern, name):
                    validate(value[name], subschema, root, f"{path}.{name}", errors)
        additional = schema.get("additionalProperties")
        if additional is not None:
            for name in value:
                if name in properties:
                    continue
                if any(_regex_matches(pattern, name) for pattern in schema.get("patternProperties", {})):
                    continue
                if "propertyNames" in schema and _regex_matches(
                    schema["propertyNames"].get("pattern", ""), name
                ):
                    continue
                if additional is False:
                    errors.append(f"{path}: unknown key {name!r}")
                elif isinstance(additional, dict):
                    validate(value[name], additional, root, f"{path}.{name}", errors)
    return errors


def _regex_matches(pattern: str, value: str) -> bool:
    return re.search(pattern, value) is not None


def validate_theme_json(document: object, schema_path: Path = SCHEMA_PATH) -> list[str]:
    """Validate a theme.json document against the vendored trunk schema."""
    schema = load_schema(schema_path)
    return validate(document, schema, schema)
