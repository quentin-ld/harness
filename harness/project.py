"""Read a WordPress project and derive the facts the generator renders with.

Detection is header-driven, never directory-name-driven: the same theme is
checked out as ``holdmywp-theme`` in one site and ``holdmywp`` in another, so
the directory is not an identity.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

HEADER_BYTES = 8192


class ProjectError(Exception):
    """Raised when a directory cannot be understood as a WordPress project."""


def _header(text: str, key: str) -> str | None:
    pattern = rf"^[ \t/*#@]*{re.escape(key)}[ \t]*:[ \t]*(.+?)[ \t]*$"
    match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
    return match.group(1).strip() if match else None


def _git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() if result.returncode == 0 else None


@dataclass(frozen=True)
class Project:
    """Everything the generator needs to know about one project."""

    root: Path
    kind: str  # "plugin" | "theme"
    slug: str
    name: str
    main_file: str
    text_domain: str
    php_min: str
    wp_min: str
    version_const: str
    remote: str
    commit: str
    web_root: Path | None

    # Capability flags, used to decide which gates the runtime exposes.
    has_agents: bool
    has_phpcs: bool
    has_phpstan: bool
    has_composer: bool
    has_package_json: bool
    has_tests: bool
    has_integration_tests: bool
    has_bin: bool
    uses_php_cs_fixer: bool
    uses_custom_frontend: bool

    # Derived once at load time rather than recomputed: `facts()` is called on
    # every render, in every loop, and walking directories there turned a five
    # second test suite into a fourteen second one.
    source_dirs: tuple[str, ...] = ()

    # Directory holding the PHPUnit configuration, or "" when there is none.
    # Infection needs it explicitly: it looks for `phpunit.xml` at the project
    # root and this fleet keeps it under `.config/`.
    phpunit_dir: str = ""

    @property
    def rel_web_root(self) -> str:
        """Path of the project relative to the WordPress install, or ``""``."""
        if self.web_root is None:
            return ""
        try:
            return str(self.root.resolve().relative_to(self.web_root.resolve()))
        except ValueError:
            return ""

    @classmethod
    def load(cls, root: str | Path) -> "Project":
        root = Path(root).resolve()
        if not root.is_dir():
            raise ProjectError(f"not a directory: {root}")

        kind, name, main_file, header_text = _identify(root)

        style_css = root / "style.css"
        if kind == "theme" and style_css.is_file():
            header_text = style_css.read_text(encoding="utf-8", errors="replace")[
                :HEADER_BYTES
            ]

        text_domain = _header(header_text, "Text Domain") or root.name
        php_min = _header(header_text, "Requires PHP") or _composer_php_min(root) or ""
        wp_min = _header(header_text, "Requires at least") or ""

        return cls(
            root=root,
            kind=kind,
            slug=root.name,
            name=name,
            main_file=main_file,
            text_domain=text_domain,
            php_min=php_min,
            wp_min=wp_min,
            version_const=_version_const(root, main_file),
            remote=_git(root, "remote", "get-url", "origin") or "",
            commit=_git(root, "rev-parse", "--short", "HEAD") or "",
            web_root=_find_web_root(root),
            has_agents=(root / ".agents").is_dir(),
            has_phpcs=(root / ".config/phpcs.xml").is_file()
            or (root / "phpcs.xml").is_file()
            or (root / "phpcs.xml.dist").is_file(),
            has_phpstan=(root / ".config/phpstan.neon").is_file()
            or (root / "phpstan.neon").is_file()
            or (root / "phpstan.neon.dist").is_file(),
            has_composer=(root / "composer.json").is_file(),
            has_package_json=(root / "package.json").is_file(),
            has_tests=(root / "tests").is_dir(),
            has_integration_tests=(root / "tests/Integration").is_dir(),
            has_bin=(root / "bin").is_dir(),
            uses_php_cs_fixer=(root / ".config/php-cs-fixer.php").is_file(),
            uses_custom_frontend=(root / ".config/esbuild.config.js").is_file(),
            source_dirs=detect_source_dirs(root),
            phpunit_dir=detect_phpunit_dir(root),
        )

    def facts(self, harness_version: str) -> dict[str, str]:
        """Token mapping handed to the renderer."""
        return {
            "HARNESS_VERSION": harness_version,
            "PROJECT_KIND": self.kind,
            "PROJECT_SLUG": self.slug,
            "PROJECT_NAME": self.name,
            "PROJECT_TEXT_DOMAIN": self.text_domain,
            # The hook and function prefix: the text domain with hyphens turned
            # into underscores and one trailing underscore, so `updatronix` is
            # `updatronix_` and `updatronix-pro` is `updatronix_pro_`. A skill
            # that tells an agent to prefix its hooks has to name the prefix,
            # and hard-coding one project's into a shared skill is how the fleet
            # ends up writing `updatronix_` hooks inside a licence plugin.
            "PROJECT_PREFIX": self.text_domain.replace("-", "_") + "_",
            "PROJECT_MAIN_FILE": self.main_file,
            "PROJECT_PHP_MIN": self.php_min or "8.1",
            "PROJECT_WP_MIN": self.wp_min or "6.2",
            "PROJECT_VERSION_CONST": self.version_const,
            "PROJECT_REMOTE": self.remote,
            "PROJECT_WEB_ROOT_REL": self.rel_web_root,
            "PROJECT_KIND_LABEL": "plugin" if self.kind == "plugin" else "theme",
            "PROJECT_GRAFT_SCOPE": self.rel_web_root or self.slug,
            "PROJECT_PHPUNIT_DIR": self.phpunit_dir,
            "PROJECT_SOURCE_DIRS": " ".join(self.source_dirs),
            "PROJECT_SOURCE_DIRS_JSON": ", ".join(
                f'"{name}"' for name in self.source_dirs
            ),
        }


def detect_phpunit_dir(root: Path) -> str:
    """Directory holding the PHPUnit configuration, or ``""``.

    Ordered most-specific first so a project that keeps its config under
    `.config/` is not shadowed by a stray root-level file.

    Matched by pattern rather than by name. A project with more than one suite
    -- `phpunit.xml.dist` for unit tests and `phpunit.integration.xml.dist` for
    integration ones, which is what a theme receives -- was reported as having
    no config at all, and every gate conditioned on this was silently skipped.
    """
    for directory in (".config", ""):
        base = root / directory if directory else root
        if any(base.glob("phpunit*.xml*")):
            return directory
    return ""


def detect_source_dirs(root: Path) -> tuple[str, ...]:
    """Top-level directories holding PHP, for tools that take a path list.

    Derived rather than configured: a project that adds an `src/` next year
    should not also need a harness change. Directories that never hold shipping
    code are excluded by name, so a fixture or a vendored tree cannot end up
    analysed as source.
    """
    ignored = {
        "tests",
        "test",
        "vendor",
        "node_modules",
        "assets",
        "languages",
        "bin",
        "graft",
        "build",
        "dist",
    }
    found: list[str] = []
    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith("."):
            continue
        if child.name in ignored or child.is_symlink():
            continue
        if next(child.rglob("*.php"), None) is not None:
            found.append(child.name)
    return tuple(found)


def _identify(root: Path) -> tuple[str, str, str, str]:
    """Return ``(kind, name, main_file, header_text)`` for a project root."""
    style_css = root / "style.css"
    if style_css.is_file():
        head = style_css.read_text(encoding="utf-8", errors="replace")[:HEADER_BYTES]
        theme_name = _header(head, "Theme Name")
        if theme_name:
            return "theme", theme_name, "style.css", head

    for candidate in sorted(root.glob("*.php")):
        head = candidate.read_text(encoding="utf-8", errors="replace")[:HEADER_BYTES]
        plugin_name = _header(head, "Plugin Name")
        if plugin_name:
            return "plugin", plugin_name, candidate.name, head

    raise ProjectError(
        f"{root} is neither a plugin (no 'Plugin Name:' header) "
        "nor a theme (no 'Theme Name:' header)"
    )


def _composer_php_min(root: Path) -> str | None:
    composer = root / "composer.json"
    if not composer.is_file():
        return None
    try:
        data = json.loads(composer.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    requirement = (data.get("require") or {}).get("php")
    if not isinstance(requirement, str):
        return None
    match = re.search(r"(\d+\.\d+)", requirement)
    return match.group(1) if match else None


def _version_const(root: Path, main_file: str) -> str:
    path = root / main_file
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"define\(\s*['\"]([A-Z0-9_]*VERSION[A-Z0-9_]*)['\"]", text)
    return match.group(1) if match else ""


def _find_web_root(root: Path) -> Path | None:
    """Walk up until the WordPress install root is found."""
    for candidate in (root, *root.parents):
        if (candidate / "wp-load.php").is_file():
            return candidate
    return None
