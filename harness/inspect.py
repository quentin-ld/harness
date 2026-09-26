"""Declarations that disagree with reality.

Eight checks, each read from files and compared, none of which runs anything.
They exist because the four migrations this fleet has completed turned up ten
defects in projects whose WPCS, PHPStan and test suites were all green — and six
of those ten are the same *kind* of defect: a declaration in one file and its use
in another, with nothing comparing them.

The text domain is in `style.css` and again in `load_theme_textdomain()`. The
version is in a header, a constant and two manifests. The package name is in a
docblock. The slug is in a directory name and again in `composer.json`. When they
disagree, nothing anywhere says so.

`doctor` reports these. It does not fail on them: a check that fires wrongly in a
push gate is worse than no check, and these earn the gate by being trusted first.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from harness.project import Project


def _has_uncommitted(root: Path, relative: str) -> bool:
    """Whether git reports the file as modified. Cheap, and no git is a no."""
    import subprocess

    try:
        result = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain", "--", relative],
            capture_output=True, text=True, timeout=10, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return True
    return bool(result.stdout.strip())

# PHPUnit configs, in the order a project is likely to name them.
_PHPUNIT_CONFIGS = (
    ".config/phpunit.xml.dist",
    ".config/phpunit.xml",
    "phpunit.xml.dist",
    "phpunit.xml",
    ".config/phpunit.integration.xml.dist",
    ".config/phpunit.integration.xml",
    "phpunit.integration.xml.dist",
)


# docs/TOOLCHAIN.md, in the one form a machine can check. The document is the
# contract; this is the part of it that is a number.
PHPSTAN_LEVEL_FLOOR = 8


@dataclass(frozen=True)
class Finding:
    """One disagreement, with the file that would be edited to settle it."""

    check: str
    detail: str
    where: str

    def __str__(self) -> str:
        return f"{self.check}: {self.detail} ({self.where})"


def inspect(project: Project) -> list[Finding]:
    """Every check, in order. Returns findings, never raises."""
    found: list[Finding] = []
    for check in (
        _phpunit_suite_without_tests,
        _composer_name_matches_slug,
        _package_json_version_is_a_string,
        _text_domain_matches_its_use,
        _lock_newer_than_manifest,
        _tests_directory_without_a_config,
        _phpstan_level_at_or_above_the_floor,
        _legacy_toolchain_beside_the_wordpress_one,
    ):
        found.extend(check(project))
    return found


def _read_json(path: Path) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


# --- 1 · a suite that runs nothing ------------------------------------------
# A PHPUnit config naming a directory with no test file in it reports OK, which
# is indistinguishable from a suite that passes. zenpress carried
# `<directory>../tests/Unit</directory>` from 2.6.0 with no `tests/` at all.
def _phpunit_suite_without_tests(project: Project) -> list[Finding]:
    found: list[Finding] = []
    for name in _PHPUNIT_CONFIGS:
        config = project.root / name
        if not config.is_file():
            continue
        try:
            text = config.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        # Only inside <testsuite>. The first version matched every <directory>
        # tag, so the <exclude> list under <coverage> — node_modules, build,
        # assets, .cache — was read as four suites with no tests in each.
        suites = re.findall(
            r"<testsuite\b[^>]*>(.*?)</testsuite>", text, re.DOTALL | re.IGNORECASE
        )
        for suite in suites:
            for directory in re.findall(r"<directory[^>]*>([^<]+)</directory>", suite):
                # Relative to the config's own directory, as PHPUnit resolves it.
                target = (config.parent / directory.strip()).resolve()
                if not target.is_dir():
                    found.append(
                        Finding(
                            "phpunit-suite",
                            f"<testsuite> names <directory>{directory.strip()}</directory>, "
                            "which does not exist",
                            name,
                        )
                    )
                elif not any(target.rglob("*Test.php")):
                    found.append(
                        Finding(
                            "phpunit-suite",
                            f"<testsuite> names <directory>{directory.strip()}</directory>, "
                            "which holds no *Test.php — a suite that runs nothing "
                            "reports OK",
                            name,
                        )
                    )
    return found


# --- 2 · a package named after another project ------------------------------
# peashup-theme/composer.json was named holdmywp-theme/holdmywp-theme: a hand
# copy between projects during a pilot. `composer validate` passes.
def _composer_name_matches_slug(project: Project) -> list[Finding]:
    manifest = project.root / "composer.json"
    if not manifest.is_file():
        return []
    data = _read_json(manifest)
    if data is None:
        return [Finding("composer-name", "does not parse", "composer.json")]
    name = data.get("name")
    if not isinstance(name, str) or not name:
        return [
            Finding("composer-name", "no name declared", "composer.json"),
        ]
    # `vendor/package`. The package half must relate to this project. It does
    # not have to equal the directory: `basecoat-gp-theme/basecoat-gp-theme` in
    # a directory called `basecoat-gp` is a naming choice. What was a defect —
    # and what this looks for — is a name belonging to a *different* project,
    # which is what a hand copy between repos produces.
    package = name.split("/")[-1]
    if project.slug not in package:
        return [
            Finding(
                "composer-name",
                f"declares {name!r}, which does not name this project "
                f"({project.slug!r}) — copied from elsewhere?",
                "composer.json",
            )
        ]
    return []


# --- 3 · package.json fields the toolchain acts on --------------------------
# basecoat declared `"version": 2` — a number. The old toolchain never read it;
# `read-pkg`, which @wordpress/scripts uses, requires a string and threw. And
# `"type": "module"` made CommonJS `.config/zip.js` unloadable, which broke
# `harness zip` only, and only after every other gate had passed.
def _package_json_version_is_a_string(project: Project) -> list[Finding]:
    manifest = project.root / "package.json"
    if not manifest.is_file():
        return []
    data = _read_json(manifest)
    if data is None:
        return [Finding("package-json", "does not parse", "package.json")]

    found: list[Finding] = []
    version = data.get("version")
    if "version" in data and not isinstance(version, str):
        found.append(
            Finding(
                "package-json",
                f"version is {type(version).__name__} {version!r}, must be a string",
                "package.json",
            )
        )
    # Only `module` matters. `"type": "wordpress-plugin"` is a WordPress
    # convention and is in three projects; flagging it was this check's own
    # false positive, caught by running it on the fleet before trusting it.
    if data.get("type") == "module":
        found.append(
            Finding(
                "package-json",
                "'type': 'module' makes the CommonJS files in .config/ unloadable "
                "— `harness zip` fails with 'require is not defined'",
                "package.json",
            )
        )
    return found


# --- 4 · the text domain declared and the one loaded ------------------------
# basecoat-gp, a child theme, called `load_theme_textdomain( 'basecoat', … )` —
# its parent's domain. Its strings would have been looked up in a catalogue that
# does not contain them and rendered untranslated, silently, with nothing to
# notice until a user switched language.
def _text_domain_matches_its_use(project: Project) -> list[Finding]:
    if project.kind != "theme":
        return []

    found: list[Finding] = []
    declared = project.text_domain

    for php in project.root.rglob("*.php"):
        parts = set(php.relative_to(project.root).parts)
        if parts & {"vendor", "node_modules", "build", ".cache"}:
            continue
        try:
            text = php.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in re.finditer(
            r"""load_(?:theme|plugin)_textdomain\(\s*['"]([^'"]+)['"]""", text
        ):
            used = match.group(1)
            if used != declared:
                relative = php.relative_to(project.root)
                found.append(
                    Finding(
                        "text-domain",
                        f"loads {used!r} but the theme declares {declared!r}",
                        str(relative),
                    )
                )
    return found


# --- 5 · a lock older than the manifest it locks ----------------------------
# updatronix's `composer.lock` was stale and nothing read it until
# `composer install` warned.
def _lock_newer_than_manifest(project: Project) -> list[Finding]:
    found: list[Finding] = []
    for manifest_name, lock_name in (
        ("composer.json", "composer.lock"),
        ("package.json", "package-lock.json"),
    ):
        manifest = project.root / manifest_name
        lock = project.root / lock_name
        if not manifest.is_file() or not lock.is_file():
            continue
        # Only while the manifest is settled. The merge rewrites composer.json
        # on every sync, so mtime alone would fire permanently and teach
        # everyone to ignore this line.
        if _has_uncommitted(project.root, manifest_name):
            continue
        try:
            if manifest.stat().st_mtime > lock.stat().st_mtime:
                found.append(
                    Finding(
                        "stale-lock",
                        f"{lock_name} is older than {manifest_name}",
                        manifest_name,
                    )
                )
        except OSError:
            continue
    return found


# --- 6 · tests that no config points at -------------------------------------
# The other direction from check 1: a project with a `tests/` directory and no
# PHPUnit config at all. A plugin gets its own config or none, and this is a
# real defect for a plugin. A theme carries no test layer (ADR 0009), so a
# theme's own `tests/` files with no config are the decision, not a gap -- this
# check used to fire on every theme the moment the generated config went.
def _tests_directory_without_a_config(project: Project) -> list[Finding]:
    if project.kind != "plugin":
        return []
    if not (project.root / "tests").is_dir():
        return []
    if any((project.root / name).is_file() for name in _PHPUNIT_CONFIGS):
        return []
    return [
        Finding(
            "phpunit-config",
            "tests/ exists but no PHPUnit config declares a suite",
            "tests/",
        )
    ]


# --- 7 · a PHPStan level below the floor ------------------------------------
# Not a defect anyone would have caught by looking: the three plugins were on
# level 6 and the four themes on 5, and nothing compared them, because a level
# is a number in a file that no gate had an opinion about. Raising the themes
# cost nothing -- zero findings in all four -- so the drift was purely
# accidental, which is the sort that never gets noticed and never gets fixed.
def _phpstan_level_at_or_above_the_floor(project: Project) -> list[Finding]:
    config = project.root / ".config/phpstan.neon"
    if not config.is_file():
        return []
    try:
        text = config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []

    match = re.search(r"^[ \t]*level:[ \t]*(\d+)", text, re.MULTILINE)
    if not match:
        # `level` is optional in PHPStan; its absence means 0, which is below
        # any floor. A config that sets rules instead of a level is a different
        # shape and does not trip this.
        if "rules:" in text or "includes:" in text:
            return []
        return [
            Finding(
                "phpstan-level",
                f"no level declared; PHPStan defaults to 0, floor is {PHPSTAN_LEVEL_FLOOR}",
                ".config/phpstan.neon",
            )
        ]

    level = int(match.group(1))
    if level < PHPSTAN_LEVEL_FLOOR:
        return [
            Finding(
                "phpstan-level",
                f"level {level}, floor is {PHPSTAN_LEVEL_FLOOR} (docs/TOOLCHAIN.md)",
                ".config/phpstan.neon",
            )
        ]
    return []


# --- 8 · a second toolchain beside the WordPress one -------------------------
#
# The fleet has one front-end toolchain: `@wordpress/scripts` for lint, format
# and build, and WordPress Coding Standards for PHP. Six projects predate that
# and carry their own — an esbuild graph, a gulp file, a private ESLint or
# Stylelint config, PHP-CS-Fixer in a theme — and they are exactly the six the
# rollout defers, so nothing has flagged them yet.
#
# This reports rather than fails, like every check here. The point is that
# adopting one of them should surface the work it still needs instead of
# silently syncing a harness on top of a toolchain that ignores it.
#
# What the harness replaced, and why each one is worth naming:
#
#   php-cs-fixer        a second PHP formatter beside WPCS. Two formatters
#                       disagree, and the one that runs second wins.
#   esbuild/gulp        a build graph the harness's `npm run build` does not
#                       drive, so the two produce different bundles.
#   eslint/stylelint    a private ruleset. One project's was looser than the
#                       WordPress preset and hid 650 problems behind 649.
#   prettier            same, and it also edited files during a gate.
#   webpack.config.js   unnecessary: `wp-scripts build` takes several entries.
_LEGACY_TOOLCHAIN = (
    (".config/php-cs-fixer.php", "php-cs-fixer", "PHPCS via WPCS"),
    (".php-cs-fixer.php", "php-cs-fixer", "PHPCS via WPCS"),
    (".php-cs-fixer.dist.php", "php-cs-fixer", "PHPCS via WPCS"),
    ("gulpfile.js", "gulp", "@wordpress/scripts"),
    (".config/esbuild.config.js", "esbuild", "@wordpress/scripts"),
    (".config/esbuild-js.js", "esbuild", "@wordpress/scripts"),
    (".config/esbuild-css.js", "esbuild", "@wordpress/scripts"),
    (".config/eslint.config.mjs", "a private ESLint config", "the WordPress preset"),
    (".config/.eslintrc.js", "a private ESLint config", "the WordPress preset"),
    (".eslintrc.js", "a private ESLint config", "the WordPress preset"),
    (".eslintrc", "a private ESLint config", "the WordPress preset"),
    (".config/stylelintrc.json", "a private Stylelint config", "the WordPress preset"),
    (".config/.prettierrc.js", "a private Prettier config", "the WordPress preset"),
    (".prettierrc.js", "a private Prettier config", "the WordPress preset"),
    (".config/webpack.config.js", "a webpack config", "`wp-scripts build` entries"),
)


def _legacy_toolchain_beside_the_wordpress_one(project: Project) -> list[Finding]:
    found: list[Finding] = []
    for relative, custom, replacement in _LEGACY_TOOLCHAIN:
        if not (project.root / relative).is_file():
            continue
        found.append(
            Finding(
                "legacy-toolchain",
                f"{custom} beside the fleet's toolchain; use {replacement} instead "
                "(docs/TOOLCHAIN.md)",
                relative,
            )
        )
    return found
