"""The scaffold: a block theme's first files, written once (ADR 0040).

The third output channel, beside ``sources/`` (sync) and ``sources/site/``
(the control plane). Its templates live under ``sources/scaffold/`` and are
declared here, never in ``SOURCES``: a sync source ships into every project on
every run, and a scaffold file ships once, into a project that does not exist
yet. ``tests/test_sources.py`` asserts the two lists are disjoint for that
reason.

The command is a pure function of (slug, tokens): no timestamps, no
randomness, no host paths, so two scaffolds from the same configuration are
byte-identical — which is the acceptance the owner set. Content files are
seed-like (written once, then the project's) but carry a ledger,
``.harness/scaffold.json``, so the regeneration path can tell its own output
from the project's edits — the same licence ``sync.prune_decision`` grants
before it deletes, applied to rewriting instead.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

from harness import render as R
from harness.sources import SOURCES_DIR

SCAFFOLD_DIR = SOURCES_DIR / "scaffold"
PRESETS_DIR = SCAFFOLD_DIR / "presets"
FONTS_DIR = SCAFFOLD_DIR / "fonts"

LEDGER_REL = ".harness/scaffold.json"
TOKENS_REL = ".config/tokens.json"

THEMES_SUBDIR = "wp-content/themes"


class ScaffoldError(Exception):
    """Raised when a scaffold cannot be written or a config is invalid."""


@dataclass(frozen=True)
class ScaffoldFile:
    """One file the scaffold writes.

    ``src`` is relative to ``sources/scaffold/`` for a template, and empty for
    a file whose content the module assembles from the tokens — theme.json and
    the style variations are rendered JSON, not text with holes in it, because
    the tokens are structured and the output must be valid the first time.
    """

    src: str
    dest: str
    mode: int | None = None
    binary: bool = False
    generated: str = ""  # key into the generated-content map


def _sha(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _dump(document: object) -> str:
    """Deterministic JSON: fixed order, tabs, no ASCII mangling, one newline."""
    return json.dumps(document, indent="\t", ensure_ascii=False) + "\n"


# The file set. Fixed by the templates, so regeneration can change contents but
# never adds, removes or renames a file (ADR 0040).
TEMPLATES: tuple[ScaffoldFile, ...] = (
    ScaffoldFile(src="style.css", dest="style.css"),
    ScaffoldFile(src="functions.php", dest="functions.php"),
    ScaffoldFile(src="templates/index.html", dest="templates/index.html"),
    ScaffoldFile(src="templates/page.html", dest="templates/page.html"),
    ScaffoldFile(src="parts/header.html", dest="parts/header.html"),
    ScaffoldFile(src="parts/footer.html", dest="parts/footer.html"),
    ScaffoldFile(src="patterns/header.php", dest="patterns/header.php"),
    ScaffoldFile(src="patterns/footer.php", dest="patterns/footer.php"),
    ScaffoldFile(src="patterns/hero.php", dest="patterns/hero.php"),
    ScaffoldFile(src="patterns/reassurance.php", dest="patterns/reassurance.php"),
    ScaffoldFile(src="patterns/cta.php", dest="patterns/cta.php"),
    ScaffoldFile(src="assets/css/global.css", dest="assets/css/global.css"),
    ScaffoldFile(src="assets/blocks/core-button.css", dest="assets/blocks/core-button.css"),
    ScaffoldFile(src="assets/blocks/core-navigation.css", dest="assets/blocks/core-navigation.css"),
    ScaffoldFile(src="package.json", dest="package.json"),
    ScaffoldFile(src="composer.json", dest="composer.json"),
    ScaffoldFile(src="gitignore", dest=".gitignore"),
    ScaffoldFile(src="distignore", dest=".distignore"),
)

GENERATED: tuple[ScaffoldFile, ...] = (
    ScaffoldFile(src="", dest="theme.json", generated="theme.json"),
    # The screenshot placeholder: a deterministic PNG drawn from the tokens'
    # own palette (ADR 0045). The ledger is what makes the replacement path
    # work -- a real screenshot stops matching the ledger, and regeneration
    # leaves it alone, the same licence every hand edit gets.
    ScaffoldFile(src="", dest="screenshot.png", generated="screenshot.png"),
    # One style variation per tokens entry, in declared order; see
    # `_generated_content`, which keys these by destination.
)

SCAFFOLD_SOURCES: tuple[ScaffoldFile, ...] = TEMPLATES + GENERATED


def template_paths() -> list[Path]:
    """Every template on disk, sorted — the coverage contract walks this."""
    return sorted(path for path in SCAFFOLD_DIR.rglob("*") if path.is_file())


def load_preset(name: str = "default") -> dict:
    path = PRESETS_DIR / f"{name}.json"
    if not path.is_file():
        known = sorted(p.stem for p in PRESETS_DIR.glob("*.json"))
        raise ScaffoldError(f"no token preset named {name!r} (have: {', '.join(known)})")
    return load_tokens(path)


def load_tokens(path: Path) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ScaffoldError(f"cannot read tokens at {path}: {exc}") from exc
    errors = validate_tokens(data)
    if errors:
        raise ScaffoldError("invalid token configuration:\n  " + "\n  ".join(errors))
    return data


# ---------------------------------------------------------------- validation

_PALETTE_SLUGS = re.compile(r"^[a-z0-9-]+$")


def validate_tokens(data: object) -> list[str]:
    """Fail loudly and specifically: a value the renderer does not understand
    is an error, never a guess (ADR 0043)."""
    if not isinstance(data, dict):
        return ["the configuration must be a JSON object"]
    errors: list[str] = []
    known = {
        "version",
        "meta",
        "color",
        "typography",
        "spacing",
        "layout",
        "custom",
        "variations",
    }
    for key in data:
        if key not in known:
            errors.append(f"unknown key {key!r} (have: {', '.join(sorted(known))})")
    if data.get("version") != 1:
        errors.append("'version' must be 1")

    # The author, the author URI and the year are design facts like the
    # colours (ADR 0045): the generator renders them, it does not know them.
    # The year is a token and not the clock -- a date taken at scaffold time
    # would break the byte-identity contract every January.
    meta = data.get("meta")
    if not isinstance(meta, dict):
        errors.append("'meta' must be an object with author, authorUri and year")
        meta = {}
    if not isinstance(meta.get("author"), str) or not meta["author"]:
        errors.append("'meta.author' must be a non-empty string")
    if not isinstance(meta.get("authorUri"), str) or not meta["authorUri"]:
        errors.append("'meta.authorUri' must be a non-empty string")
    if not isinstance(meta.get("year"), int) or isinstance(meta.get("year"), bool):
        errors.append("'meta.year' must be an integer")

    color = data.get("color")
    if not isinstance(color, dict):
        errors.append("'color' must be an object")
        color = {}
    palette = color.get("palette")
    if not isinstance(palette, list) or not palette:
        errors.append("'color.palette' must be a non-empty list")
    else:
        for index, entry in enumerate(palette):
            if not isinstance(entry, dict):
                errors.append(f"'color.palette[{index}]' must be an object")
                continue
            if set(entry) != {"slug", "name", "color"}:
                errors.append(
                    f"'color.palette[{index}]' must have exactly slug, name, color"
                )
            elif not re.match(r"^[a-f0-9]{3,8}$", str(entry["color"]).lstrip("#"), re.I):
                errors.append(f"'color.palette[{index}].color' must be a hex colour")
    for key in ("text", "background"):
        if key in color and not isinstance(color[key], str):
            errors.append(f"'color.{key}' must be a palette slug (string)")

    typography = data.get("typography")
    if not isinstance(typography, dict):
        errors.append("'typography' must be an object")
        typography = {}
    families = typography.get("fontFamilies")
    if not isinstance(families, list) or not families:
        errors.append("'typography.fontFamilies' must be a non-empty list")
    else:
        for index, family in enumerate(families):
            if not isinstance(family, dict):
                errors.append(f"'typography.fontFamilies[{index}]' must be an object")
                continue
            for required in ("slug", "name", "fontFamily"):
                if required not in family:
                    errors.append(
                        f"'typography.fontFamilies[{index}]' misses {required!r}"
                    )
            faces = family.get("fontFace", [])
            if not isinstance(faces, list):
                errors.append(
                    f"'typography.fontFamilies[{index}].fontFace' must be a list"
                )
                faces = []
            for face_index, face in enumerate(faces):
                if not isinstance(face, dict) or not isinstance(face.get("src"), list):
                    errors.append(
                        f"'typography.fontFamilies[{index}].fontFace[{face_index}]'"
                        " must carry a 'src' list of local paths"
                    )
    sizes = typography.get("fontSizes")
    if not isinstance(sizes, list) or not sizes:
        errors.append("'typography.fontSizes' must be a non-empty list")

    spacing = data.get("spacing")
    if not isinstance(spacing, dict) or not isinstance(
        spacing.get("spacingSizes"), list
    ) or not spacing["spacingSizes"]:
        errors.append("'spacing.spacingSizes' must be a non-empty list")

    layout = data.get("layout")
    if not isinstance(layout, dict):
        errors.append("'layout' must be an object with contentSize and wideSize")
    else:
        for key in ("contentSize", "wideSize"):
            if not isinstance(layout.get(key), str) or not layout[key]:
                errors.append(f"'layout.{key}' must be a size string")

    variations = data.get("variations")
    if variations is not None:
        if not isinstance(variations, list):
            errors.append("'variations' must be a list")
        else:
            for index, variation in enumerate(variations):
                if not isinstance(variation, dict) or not isinstance(
                    variation.get("blockTypes"), list
                ) or not variation["blockTypes"]:
                    errors.append(
                        f"'variations[{index}]' must carry a non-empty 'blockTypes'"
                        " list (the root property the editor keys the style on)"
                    )
                elif not isinstance(variation.get("slug"), str):
                    errors.append(f"'variations[{index}]' must carry a 'slug'")
                elif not isinstance(variation.get("styles"), dict):
                    errors.append(f"'variations[{index}]' must carry a 'styles' object")
    return errors


# ------------------------------------------------------------------ rendering

def scaffold_facts(slug: str, tokens: dict) -> dict[str, str]:
    """The token mapping a scaffold template renders with.

    Slugs, names and domains derive from the one argument the owner chose, and
    everything a design value needs comes from the tokens — a raw value in a
    template is the defect requirement 2 bans, so the facts carry none.
    """
    name = " ".join(part.capitalize() for part in slug.split("-"))
    return {
        "PROJECT_SLUG": slug,
        # A slug with hyphens is a fine theme name and an impossible PHP
        # function prefix: `validation-block_style_source` is a syntax error,
        # which is exactly what the first lint run over the scaffold caught.
        # The function prefix is the slug with hyphens as underscores.
        "PROJECT_FUNCTION_PREFIX": slug.replace("-", "_"),
        "PROJECT_NAME": name,
        # The theme's identity, from the tokens (ADR 0045): the header's
        # Author and Author URI and the GPL notice line the copyright check
        # reads. The templates carry no author of their own.
        "PROJECT_AUTHOR": tokens["meta"]["author"],
        "PROJECT_AUTHOR_URI": tokens["meta"]["authorUri"],
        "PROJECT_YEAR": str(tokens["meta"]["year"]),
        "PROJECT_TEXT_DOMAIN": slug,
        "PROJECT_VERSION": "0.1.0",
        "PROJECT_WP_MIN": "7.0",
        "PROJECT_PHP_MIN": "8.1",
        # The font files the tokens declare, for the header comment that names
        # what the theme embeds — provenance a reader of the tree needs.
        "PROJECT_FONT_FILES": " ".join(
            src
            for family in tokens["typography"]["fontFamilies"]
            for face in family.get("fontFace", [])
            for src in face["src"]
        ),
    }


def _style_variations(tokens: dict) -> list[tuple[str, str]]:
    """``(destination, content)`` for every ``/styles/*.json`` file."""
    out: list[tuple[str, str]] = []
    for variation in tokens.get("variations", []):
        document = {"blockTypes": variation["blockTypes"], "styles": variation["styles"]}
        out.append((f"styles/{variation['slug']}.json", _dump(document)))
    return out


def _theme_json(slug: str, tokens: dict) -> str:
    """Assemble theme.json v3 from the tokens (ADR 0043).

    Rendered JSON rather than a text template: the tokens are structured, the
    trunk schema is strict, and the file has to be valid on the first write.
    Presets carry every design value; ``settings.custom`` carries the rest as
    CSS custom properties; nothing here invents a value the tokens lack.
    """
    color = tokens["color"]
    palette_slugs = {entry["slug"] for entry in color["palette"]}
    for key in ("text", "background"):
        slug_value = color.get(key)
        if slug_value is not None and slug_value not in palette_slugs:
            raise ScaffoldError(
                f"'color.{key}' names {slug_value!r}, which color.palette"
                " does not declare"
            )
    document = {
        "$schema": "https://schemas.wp.org/trunk/theme.json",
        "version": 3,
        "settings": {
            "appearanceTools": True,
            "layout": {
                "contentSize": tokens["layout"]["contentSize"],
                "wideSize": tokens["layout"]["wideSize"],
            },
            "color": {
                "defaultPalette": False,
                "palette": color["palette"],
            },
            "typography": {
                "defaultFontSizes": False,
                "fontFamilies": tokens["typography"]["fontFamilies"],
                "fontSizes": tokens["typography"]["fontSizes"],
            },
            "spacing": {
                "defaultSpacingSizes": False,
                "spacingSizes": tokens["spacing"]["spacingSizes"],
            },
            "custom": tokens.get("custom", {}),
        },
        "styles": {
            "color": {
                "text": f"var:preset|color|{color.get('text', color['palette'][0]['slug'])}",
                "background": f"var:preset|color|{color.get('background', color['palette'][-1]['slug'])}",
            },
            "typography": {
                "fontFamily": tokens["typography"]["fontFamilies"][0]["fontFamily"],
                "fontSize": f"var:preset|font-size|{tokens['typography']['fontSizes'][0]['slug']}",
            },
            # H-5 (ADR 0068): the button base, pre-registered. Every block
            # theme with a design system ships a button -- the element is
            # where a site's actions get their look, and a scaffold without
            # it leaves gap B1: the first integration discovers the base is
            # missing only when a styled button renders unstyled. The values
            # are the tokens' own inverted pair (the text color as the
            # button's ground, the ground as its text) plus the smallest
            # declared size -- nothing invented, everything referenced.
            "blocks": {
                "core/button": {
                    "color": {
                        "text": f"var:preset|color|{color.get('background', color['palette'][-1]['slug'])}",
                        "background": f"var:preset|color|{color.get('text', color['palette'][0]['slug'])}",
                    },
                    "typography": {
                        "fontSize": f"var:preset|font-size|{tokens['typography']['fontSizes'][0]['slug']}",
                    },
                },
            },
        },
        "templateParts": [
            {"name": "header", "title": "Header", "area": "header"},
            {"name": "footer", "title": "Footer", "area": "footer"},
        ],
    }
    return _dump(document)


def render_set(slug: str, tokens: dict) -> dict[str, str]:
    """Every destination the scaffold writes, with its content.

    Text templates render with the scaffold facts; generated files come from
    the tokens. Fonts are copied as bytes and are not part of this map — they
    are the one asset class the generator cannot synthesize, and the tokens
    name the files it embeds (ADR 0043). The screenshot placeholder is bytes
    too and rides beside them, but unlike a font it is the generator's own
    synthesis, so the ledger tracks it like any generated file.
    """
    facts = scaffold_facts(slug, tokens)
    files: dict[str, str] = {}
    for entry in TEMPLATES:
        path = SCAFFOLD_DIR / entry.src
        if not path.is_file():
            raise ScaffoldError(f"missing scaffold template: {entry.src}")
        files[entry.dest] = R.render_tokens(path.read_text(encoding="utf-8"), facts)
    files["theme.json"] = _theme_json(slug, tokens)
    files[TOKENS_REL] = _dump(tokens)
    for dest, content in _style_variations(tokens):
        files[dest] = content
    return files


# --- the screenshot placeholder (ADR 0045) ----------------------------------

_SCREENSHOT_WIDTH = 1200
_SCREENSHOT_HEIGHT = 900


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    digits = value.lstrip("#")
    if len(digits) == 3:
        digits = "".join(char * 2 for char in digits)
    return (
        int(digits[0:2], 16),
        int(digits[2:4], 16),
        int(digits[4:6], 16),
    )


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    return (
        struct.pack(">I", len(data))
        + tag
        + data
        + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    )


def _screenshot_png(tokens: dict) -> bytes:
    """A 1200×900 RGBA PNG, drawn from the tokens' own palette.

    The layout is the theme's schematic — a header band, a hero, three
    reassurance columns, a footer — in the palette's colours, so the
    placeholder reads as "this theme, unbuilt" rather than as a grey box
    from a generator. Pure stdlib: zlib compresses the scanlines, struct
    frames the chunks, zlib.crc32 checksums them. Deterministic by the same
    contract as every other generated file: the same tokens, the same bytes.
    """
    palette: dict[str, tuple[int, int, int]] = {}
    fallback = (255, 255, 255)
    for index, entry in enumerate(tokens["color"]["palette"]):
        rgb = _hex_to_rgb(str(entry["color"]))
        palette.setdefault(str(entry["slug"]), rgb)
        if index == 0:
            fallback = rgb

    def color(slug: str) -> tuple[int, int, int]:
        return palette.get(slug, fallback)

    background = color("background")
    surface = color("surface")
    primary = color("primary")
    secondary = color("secondary")

    # (top, bottom, colour); None is the reassurance band — three columns of
    # surface on the background, the pattern the theme ships.
    bands = (
        (0, 120, surface),
        (120, 140, background),
        (140, 520, primary),
        (520, 545, background),
        (545, 745, None),
        (745, 775, background),
        (775, 900, surface),
    )
    margin = 24
    column_width = (_SCREENSHOT_WIDTH - 4 * margin) // 3

    def band_color(y: int) -> tuple[int, int, int] | None:
        for top, bottom, band in bands:
            if top <= y < bottom:
                return band
        return background

    background_rgba = bytes(background) + b"\xff"
    surface_rgba = bytes(surface) + b"\xff"
    rows = bytearray()
    for y in range(_SCREENSHOT_HEIGHT):
        rows.append(0)  # filter type: None
        band = band_color(y)
        if band is not None:
            rows += (bytes(band) + b"\xff") * _SCREENSHOT_WIDTH
        else:
            row = bytearray(background_rgba * _SCREENSHOT_WIDTH)
            for column in range(3):
                start = margin + column * (column_width + margin)
                row[start * 4 : (start + column_width) * 4] = surface_rgba * column_width
            rows += row

    header = struct.pack(">IIBBBBB", _SCREENSHOT_WIDTH, _SCREENSHOT_HEIGHT, 8, 6, 0, 0, 0)
    return b"".join(
        (
            b"\x89PNG\r\n\x1a\n",
            _png_chunk(b"IHDR", header),
            _png_chunk(b"IDAT", zlib.compress(bytes(rows), 9)),
            _png_chunk(b"IEND", b""),
        )
    )


def _font_files(tokens: dict) -> list[tuple[str, Path]]:
    """``(destination, generator-side source)`` for every embedded font.

    Every licence text beside a declared font file ships with it: a font
    without its licence is a licence violation waiting for a distribution,
    and the tokens cannot know which files the licences are. A stock with
    no licence text at all is refused outright -- the ingest command is
    the only way a font enters it, and it refuses an unlicensed font.
    """
    out: list[tuple[str, Path]] = []
    # The stock's licence texts, read once: every font ships with all of
    # them, and a stock that carries none while a font waits to ship is a
    # licence violation waiting for a distribution -- refused before the
    # first file is written.
    licences = sorted(FONTS_DIR.glob("*.txt"))
    for family in tokens["typography"]["fontFamilies"]:
        for face in family.get("fontFace", []):
            for src in face["src"]:
                source = FONTS_DIR / Path(src).name
                if not source.is_file():
                    raise ScaffoldError(
                        f"the tokens embed {src!r} and no such font ships with"
                        f" the scaffold ({source} is missing)"
                    )
                if not licences:
                    raise ScaffoldError(
                        "the scaffold's font stock carries no licence text --"
                        " ingest the fonts with `bin/harness font-ingest`"
                        " (a font without its licence is a licence violation"
                        " waiting for a distribution)"
                    )
                out.append((src, source))
                for licence in licences:
                    if licence.name != source.name:
                        out.append((f"assets/fonts/{licence.name}", licence))
    return out


def _resolve_within(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    root_resolved = root.resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise ScaffoldError(f"target escapes the project root: {relative}")
    return candidate


def _write(path: Path, content: str | bytes, mode: int | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.scaffold-tmp")
    if isinstance(content, bytes):
        temporary.write_bytes(content)
    else:
        temporary.write_text(content, encoding="utf-8")
    if mode is not None:
        temporary.chmod(mode)
    os.replace(temporary, path)


def theme_root(site: Path, slug: str) -> Path:
    if not slug or not re.match(r"^[a-z0-9][a-z0-9-]*$", slug):
        raise ScaffoldError(
            f"invalid slug {slug!r}: lowercase letters, digits and hyphens"
        )
    return site / THEMES_SUBDIR / slug


def scaffold(
    site: Path,
    slug: str,
    tokens: dict | None,
    *,
    apply: bool = True,
    regen: bool = False,
) -> list[str]:
    """Write the theme (or report, with ``apply=False``); returns the report.

    Refuses an existing directory on the first run; on ``--regen`` rewrites
    only the files whose on-disk hash still matches the ledger, and names
    every file it left alone because the project edited it (ADR 0040).
    ``tokens`` is the preset for a first scaffold and ignored on regen,
    which reads the project's own ``.config/tokens.json``.
    """
    root = theme_root(site, slug)
    ledger_path = root / LEDGER_REL

    if regen:
        if not ledger_path.is_file():
            raise ScaffoldError(
                f"{slug} has no scaffold ledger — it was never scaffolded, or"
                " the ledger was removed; write the files by hand or re-scaffold"
                " into an empty directory"
            )
        tokens = load_tokens(_resolve_within(root, TOKENS_REL))

    files = render_set(slug, tokens)
    fonts = _font_files(tokens)

    report: list[str] = []
    written: dict[str, str] = {}

    if regen:
        ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        recorded: dict[str, str] = ledger.get("files", {})
        for dest in sorted(files):
            path = _resolve_within(root, dest)
            content = files[dest]
            previous = recorded.get(dest)
            if previous is None:
                report.append(f"= {dest} (not in the ledger — left alone)")
                continue
            if not path.is_file():
                report.append(f"! {dest} (the ledger records it, the tree does not carry it)")
                written[dest] = _sha(content)
                if apply:
                    _write(path, content)
                continue
            if _sha(path.read_text(encoding="utf-8")) != previous:
                report.append(f"~ {dest} (hand-edited — left alone)")
                written[dest] = previous
                continue
            if content == path.read_text(encoding="utf-8"):
                report.append(f"= {dest}")
                written[dest] = previous
                continue
            if apply:
                _write(path, content)
            written[dest] = _sha(content)
            report.append(f"+ {dest} (regenerated)")
        for dest, source in fonts:
            report.append(f"= {dest} (font bytes are never rewritten)")
            written[dest] = recorded.get(dest, "")
        # The screenshot is generated bytes, but unlike a font it is the
        # generator's own synthesis: the ledger tracks it, regeneration
        # rewrites it while it still matches, and a real screenshot
        # committed over it is a hand edit the ledger leaves alone.
        shot_path = _resolve_within(root, "screenshot.png")
        shot_previous = recorded.get("screenshot.png")
        if shot_previous is None:
            report.append("= screenshot.png (not in the ledger — left alone)")
            written["screenshot.png"] = ""
        elif not shot_path.is_file():
            shot = _screenshot_png(tokens)
            if apply:
                _write(shot_path, shot)
            written["screenshot.png"] = _sha(shot)
            report.append("+ screenshot.png (restored)")
        elif _sha(shot_path.read_bytes()) != shot_previous:
            written["screenshot.png"] = shot_previous
            report.append("~ screenshot.png (hand-edited — left alone)")
        else:
            shot = _screenshot_png(tokens)
            if _sha(shot) != shot_previous:
                if apply:
                    _write(shot_path, shot)
                written["screenshot.png"] = _sha(shot)
                report.append("+ screenshot.png (regenerated)")
            else:
                written["screenshot.png"] = shot_previous
                report.append("= screenshot.png")
    else:
        if root.exists():
            raise ScaffoldError(
                f"{root} already exists — the scaffold refuses to touch a"
                " directory that is already there; scaffold into an empty name"
                " or run with --regen against the ledger"
            )
        for dest in sorted(files):
            path = _resolve_within(root, dest)
            if apply:
                _write(path, files[dest])
            written[dest] = _sha(files[dest])
            report.append(f"+ {dest}")
        shot = _screenshot_png(tokens)
        shot_path = _resolve_within(root, "screenshot.png")
        if apply:
            _write(shot_path, shot)
        written["screenshot.png"] = _sha(shot)
        report.append("+ screenshot.png")
        for dest, source in fonts:
            path = _resolve_within(root, dest)
            if apply:
                _write(path, source.read_bytes())
            written[dest] = _sha(source.read_bytes())
            report.append(f"+ {dest} (font, embedded)")

    if apply:
        ledger = {
            "version": 1,
            "config_sha256": _sha(_dump(tokens)),
            "files": {dest: written[dest] for dest in sorted(written)},
        }
        _write(ledger_path, _dump(ledger))
    return report
