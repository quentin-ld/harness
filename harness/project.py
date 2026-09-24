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
        )

    def facts(self, harness_version: str) -> dict[str, str]:
        """Token mapping handed to the renderer."""
        return {
            "HARNESS_VERSION": harness_version,
            "PROJECT_KIND": self.kind,
            "PROJECT_SLUG": self.slug,
            "PROJECT_NAME": self.name,
            "PROJECT_TEXT_DOMAIN": self.text_domain,
            "PROJECT_MAIN_FILE": self.main_file,
            "PROJECT_PHP_MIN": self.php_min or "8.1",
            "PROJECT_WP_MIN": self.wp_min or "6.2",
            "PROJECT_VERSION_CONST": self.version_const,
            "PROJECT_REMOTE": self.remote,
            "PROJECT_WEB_ROOT_REL": self.rel_web_root,
            "PROJECT_KIND_LABEL": "plugin" if self.kind == "plugin" else "theme",
            "PROJECT_GRAFT_SCOPE": self.rel_web_root or self.slug,
        }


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
