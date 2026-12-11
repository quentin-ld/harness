"""Read a WordPress project and derive the facts the generator renders with.

Detection is header-driven, never directory-name-driven: the same theme is
checked out as ``holdmywp-theme`` in one site and ``holdmywp`` in another, so
the directory is not an identity.
"""

from __future__ import annotations

import functools
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

from harness.graft import GRAFT_PACKAGE, GRAFT_REQUIREMENT, GRAFT_SPEC

HEADER_BYTES = 8192


class ProjectError(Exception):
    """Raised when a directory cannot be understood as a WordPress project."""


def _header(text: str, key: str) -> str | None:
    pattern = rf"^[ \t/*#@]*{re.escape(key)}[ \t]*:[ \t]*(.+?)[ \t]*$"
    match = re.search(pattern, text, re.MULTILINE | re.IGNORECASE)
    return match.group(1).strip() if match else None


# `lru_cache` rather than a hand-rolled memo. `Project.load` reads `origin` and
# `HEAD` with two `git` calls, and one generator command runs discovery more than
# once — `cli.py` loads the registry for the command and again for the site, and
# `site.py` again for the site root — while the two facts cannot change while the
# process is alive. Measured over the fleet: three `load_projects` calls spawned
# 78 `git` processes before this, 26 after.
#
# A failure is cached as well, and that is deliberate: `git` refusing to answer
# returns `None` once instead of being retried by every later caller. The callers
# turn that into `""` (`or ""`), so the empty string is a cached answer too rather
# than a hole a loop can fall into.
@functools.lru_cache(maxsize=None)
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
    # The PHP floor as two separate declarations. They are not required to be
    # equal by anything but the check in `inspect.py`, and until ADR 0017 nothing
    # compared them at all — which is how `Requires PHP: 5.7`, a version that
    # never existed, sat beside `"php": ">=7.4"` in six themes.
    header_php_min: str
    composer_php_min: str
    wp_min: str
    # The WordPress version the project has been tested against, the version it
    # ships as, and its licence. All three come from the same header block as
    # `wp_min`, so the README's compatibility region can announce a version the
    # code actually carries rather than one a person typed twice.
    wp_tested: str
    version: str
    license: str
    version_const: str
    remote: str
    commit: str
    web_root: Path | None

    # Capability flags, used to decide which gates the runtime exposes.
    has_agents: bool
    has_phpcs: bool
    has_phpstan: bool
    has_phpstan_bootstrap: bool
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

    # True when `composer.json` requires something that is not a platform
    # package, i.e. something that has to be present for the code to run.
    #
    # This decides whether a release archive ships `vendor/`, which is the
    # opposite of what `.distignore` declared for thirteen projects: `vendor/`
    # and `vendor` are on the never-ship list, append-only, so the generator can
    # never take them back off it. The list was written when no project had a
    # runtime dependency and `vendor/` was 176 MB of static analysis tooling.
    # That is a fact about the fleet's history, not a rule about vendor
    # directories.
    #
    # Derived from the manifest rather than declared, so the day another project
    # adds a runtime dependency it is packaged correctly without anyone
    # remembering to say so.
    ships_vendor: bool = False

    # One of the five shapes in docs/MANIFEST.md section 1: plugin,
    # plugin-multi-entry, theme, theme-block, theme-child. Derived from files
    # already present, so a new project is classified without being told about,
    # and overridable through `.harness/shape`, so a detector that guesses wrong
    # is not a dead end.
    #
    # It exists because shape-specific behaviour was expressed as a condition on
    # one file existing -- `webpack.config.js` is generated when
    # `assets/src/js/safe-mode-augment.js` is present, which was true of Pro and
    # of no other plugin by coincidence rather than by rule.
    shape: str = ''

    # Directory holding the PHPUnit configuration, or "" when there is none.
    # Infection needs it explicitly: it looks for `phpunit.xml` at the project
    # root and this fleet keeps it under `.config/`.
    phpunit_dir: str = ""

    # Front-end sources, for the lint, format and build scripts the harness
    # owns. Derived rather than declared, so a project that adds a bundle is
    # covered without editing the generator -- which is the whole point of
    # taking these scripts away from the project.
    asset_dirs: tuple[str, ...] = ()

    # Stylesheet roots, wider than the JavaScript roots: a zero-JS block theme
    # keeps its CSS under `assets/css` and `assets/blocks`, where no script
    # lives, and the style lint and the CSS build key on this instead (ADR
    # 0042). For every other project it equals `asset_dirs`.
    style_dirs: tuple[str, ...] = ()

    # True when the project has stylesheet roots and no JavaScript bundle to
    # build: the build is postcss + cssnano rather than `wp-scripts build`
    # (ADR 0042), derived from the tree the way `build_targets` is.
    css_build: bool = False

    # The release archive's file name and the directory inside it, which are one
    # string because `wp dist-archive` makes them one: it names the archive's
    # root after `basename(realpath($path))` -- the project directory -- and
    # takes the file name as its second argument, with no flag for either.
    #
    # Empty means "the project directory's own name", which is right for
    # thirteen of them. `holdmywp-theme` is the exception and it is not a defect
    # to fix: the deployed theme directory is `holdmywp`, the updater's asset
    # filter names `holdmywp.zip`, and the repository has been checked out under
    # two different directory names since it was created.
    #
    # Declared in `.harness/archive`, the same way `.harness/shape` overrides
    # `detect_shape`: a fact only the project knows, in the directory the
    # harness already owns and never ships.
    archive_name: str = ""

    # Extra directories `wp plugin check` must not scan, declared in
    # `.harness/pcp-exclude` the same way `.harness/archive` carries a fact
    # only the project knows. Rendered into the runtime's
    # `--exclude-directories` list, so a hand edit of the generated
    # `bin/harness` is never needed to keep Plugin Check off a directory.
    pcp_exclude_dirs: tuple[str, ...] = ()

    # Whether the project is distributed through WordPress.org. The header's
    # `Plugin URI` is not a reliable signal: three plugins carry `.wordpress-org`
    # assets, while only two are public. The declaration lives in
    # `.harness/public`, the same way `.harness/archive` and `.harness/shape`
    # carry facts only the project knows. Absent means private.
    public: bool = False

    # One entry per `wp-scripts build` invocation. A tuple of a NamedTuple
    # rather than a dict so the dataclass stays hashable and comparable, which
    # the sync layer relies on.
    build_targets: tuple[BuildTarget, ...] = ()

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
        # Both, not just the winner: the header and `composer.json` are two
        # declarations of one thing, and nothing compared them. Six themes
        # declared `Requires PHP: 5.7` — a version that never existed — beside
        # `"php": ">=7.4"`, and the header won. That reported nothing until the
        # generated ruleset started referencing PHPCompatibilityWP (ADR 0017),
        # whose `testVersion` comes from the header, and then it reported 63
        # findings against a floor the themes never supported.
        header_php_min = _header(header_text, "Requires PHP") or ""
        composer_php_min = _composer_php_min(root) or ""
        php_min = header_php_min or composer_php_min
        wp_min = _header(header_text, "Requires at least") or ""
        wp_tested = _header(header_text, "Tested up to") or ""
        version = _header(header_text, "Version") or ""
        licence = _header(header_text, "License") or ""

        return cls(
            root=root,
            kind=kind,
            slug=root.name,
            name=name,
            main_file=main_file,
            text_domain=text_domain,
            php_min=php_min,
            header_php_min=header_php_min,
            composer_php_min=composer_php_min,
            wp_min=wp_min,
            wp_tested=wp_tested,
            version=version,
            license=licence,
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
            # The analysis bootstrap defines the constants PHPStan cannot infer.
            # The generated `.config/phpstan.neon` names it only when it exists,
            # so a theme does not reference a file it does not carry.
            has_phpstan_bootstrap=(root / ".config/phpstan-bootstrap.php").is_file(),
            has_composer=(root / "composer.json").is_file(),
            has_package_json=(root / "package.json").is_file(),
            has_tests=(root / "tests").is_dir(),
            has_integration_tests=(root / "tests/Integration").is_dir(),
            has_bin=(root / "bin").is_dir(),
            uses_php_cs_fixer=(root / ".config/php-cs-fixer.php").is_file(),
            uses_custom_frontend=(root / ".config/esbuild.config.js").is_file(),
            source_dirs=detect_source_dirs(root),
            ships_vendor=_composer_ships_vendor(root),
            archive_name=detect_archive_name(root),
            pcp_exclude_dirs=detect_pcp_exclude_dirs(root),
            public=detect_public(root),
            phpunit_dir=detect_phpunit_dir(root),
            shape=detect_shape(root, kind),
            asset_dirs=detect_asset_dirs(root),
            style_dirs=detect_style_dirs(root),
            css_build=detect_css_build(root),
            build_targets=detect_build_targets(root),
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
            # The compatibility facts, all from the header. `PROJECT_COMPAT_ROWS`
            # is the bullet list pre-assembled, because `render_tokens`
            # substitutes and does nothing else -- a line that must appear only
            # when the header declares it has to be built here, not branched in
            # the template.
            "PROJECT_WP_TESTED": self.wp_tested,
            "PROJECT_VERSION": self.version,
            "PROJECT_LICENSE": self.license or "GPL-2.0-or-later",
            "PROJECT_COMPAT_ROWS": _compat_rows(self),
            "PROJECT_VERSION_CONST": self.version_const,
            "PROJECT_REMOTE": self.remote,
            "PROJECT_WEB_ROOT_REL": self.rel_web_root,
            "PROJECT_KIND_LABEL": "plugin" if self.kind == "plugin" else "theme",
            "PROJECT_SHAPE": self.shape,
            "PROJECT_PHPUNIT_DIR": self.phpunit_dir,
            # graft is the one third-party tool the harness pins. The npm
            # install in the DDEV image and the `devDependency` in every
            # `package.json` read the same declaration in `harness/graft.py`, so
            # the binary that answers and the version the project records cannot
            # disagree. The spec is what `npm install -g` takes; the requirement
            # is what `package.json` records.
            "GRAFT_PACKAGE": GRAFT_PACKAGE,
            "GRAFT_SPEC": GRAFT_SPEC,
            "GRAFT_REQUIREMENT": GRAFT_REQUIREMENT,
            # The PHP the code is written for, from the same declaration the
            # generated ruleset's `testVersion` comes from.
            "PROJECT_PHPSTAN_VERSION": _phpstan_version(self.php_min or "8.1"),
            # The `bootstrapFiles:` block of the generated `.config/phpstan.neon`,
            # or nothing at all. A line that renders to empty is how one template
            # serves both kinds without a second file.
            "PROJECT_PHPSTAN_BOOTSTRAP": (
                "    bootstrapFiles:\n        - phpstan-bootstrap.php"
                if self.has_phpstan_bootstrap
                else ""
            ),
            "PROJECT_SOURCE_DIRS": " ".join(self.source_dirs),
            "PROJECT_SOURCE_DIRS_JSON": ", ".join(
                f'"{name}"' for name in self.source_dirs
            ),
            # "1" or "0" rather than a word: the runtime asks it with `[[ … == 1 ]]`
            # in four places, and a template that renders a phrase into a string
            # the shell then compares is how `_require_test_layer`'s sentence got
            # run as a command once.
            "PROJECT_SHIPS_VENDOR": "1" if self.ships_vendor else "0",
            # The release archive's name, and the directory inside it. Falls back
            # to the slug, which is the project directory's own name, which is
            # what `wp dist-archive` would have used on its own.
            "PROJECT_ARCHIVE_NAME": self.archive_name or self.slug,
            # Pre-computed with its leading comma, so a project that declares
            # nothing renders byte-identical to the template's old fixed list.
            "PROJECT_PCP_EXCLUDE_DIRS": (
                "," + ",".join(self.pcp_exclude_dirs) if self.pcp_exclude_dirs else ""
            ),
            # A public plugin gets the WordPress.org badges. The fact is
            # declared, not inferred: `.wordpress-org/` exists in three plugins
            # and only two are public, so an asset directory is not evidence.
            "PROJECT_PUBLIC": "1" if self.public else "0",
            # The hero's banner, the link its badges point at, and the optional
            # badges a public plugin carries. A template cannot branch, so the
            # two conditional rows render as "" when they do not apply.
            "PROJECT_BANNER": _banner_path(self),
            "PROJECT_BADGE_URL": self.remote or "#",
            "PROJECT_TESTED_BADGE": _tested_badge(self),
            "PROJECT_DOWNLOADS_BADGE": _downloads_badge(self),
            "PROJECT_TESTED_LINE": (
                f"Tested up to: {self.wp_tested}\n" if self.wp_tested else ""
            ),
            # WordPress spells the licence `GPLv2 or later` in `readme.txt` and
            # `GPL-2.0-or-later` in package metadata; the seed template needs
            # the first spelling.
            "PROJECT_LICENSE_WP": (
                "GPLv2 or later"
                if "gpl" in (self.license or "").lower()
                else (self.license or "GPLv2 or later")
            ),
            # Front-end tooling. These exist so the lint, style, format and
            # build scripts can be generated into `package.json` instead of
            # hand-written per project: a hand-written one is free to point at a
            # private ESLint config, and five of them did.
            "PROJECT_ASSET_DIRS": " ".join(self.asset_dirs),
            "PROJECT_STYLE_DIRS": " ".join(self.style_dirs),
            # The JavaScript commands are whole facts rather than bare globs,
            # so a project with no JavaScript -- the zero-JS block theme, by
            # design -- gets a script that says so instead of a linter handed
            # an empty pattern, which reads as a broken project. For every
            # project with assets the facts render byte-identically to the
            # template text they replace.
            "PROJECT_LINT_JS": _lint_js_cmd(self.asset_dirs),
            "PROJECT_LINT_JS_FIX": _lint_js_cmd(self.asset_dirs, fix=True),
            # JavaScript only. Prettier and Stylelint hold opposite opinions on
            # SCSS: `@wordpress/prettier-config` removes the blank line before a
            # nested rule and `@wordpress/stylelint-config` requires it, so
            # running both over a stylesheet makes each undo the other and
            # `npm run format` reintroduced 32 errors that `lint:css:fix` had
            # just cleared. Verified by running them in both orders.
            #
            # Prettier owns the scripts and Stylelint owns the stylesheets,
            # which is the split the two tools were built for.
            "PROJECT_ASSET_GLOBS": _glob_list(
                self.asset_dirs, "**/*.{js,jsx,ts,tsx}"
            )
            + (" theme.json" if (self.root / "theme.json").is_file() else ""),
            # Prettier over the JavaScript globs above, or the sentence.
            "PROJECT_FORMAT_JS": (
                f"wp-scripts format {_glob_list(self.asset_dirs, '**/*.{js,jsx,ts,tsx}')}"
                + (" theme.json" if (self.root / "theme.json").is_file() else "")
                if self.asset_dirs
                else _NO_JS_FORMAT
            ),
            "PROJECT_STYLE_GLOBS": _glob_list(
                self.style_dirs, "**/*.{scss,css}"
            ),
            # Tests and gates. A plugin carries a test layer and a theme does
            # not (ADR 0009), and the generated prose has to say which. These
            # two facts are the only place the kind reaches a document: every
            # other template that branches uses `scope`, and the runtime asks
            # `PROJECT_KIND` directly.
            #
            # A theme that listed `bin/harness test` in its onboarding would
            # document a command that prints one line and exits 0. The command
            # does not fail -- that is the point of the guard -- but the
            # documentation would describe a layer the project does not have,
            # which is the exact class of drift this repository keeps finding.
            "PROJECT_TEST_LAYER": _test_layer(self.kind),
            "PROJECT_GATE_ROWS": _gate_rows(self.kind),
            "PROJECT_BUILD_CMD": build_command(self.build_targets, self.css_build),
            "PROJECT_START_CMD": start_command(self.build_targets, self.css_build),
        }


def detect_shape(root: Path, kind: str) -> str:
    """Which of the fleet's five shapes this project is.

    Derived from files that are already there, the way `detect_source_dirs` and
    `detect_phpunit_dir` work, so a project added tomorrow is classified without
    anyone remembering to classify it.

    The five are not taxonomy for its own sake. Each one changes what the
    harness should do, and before this existed each difference was expressed as
    a condition on one file existing somewhere else in the codebase:

      plugin               one bundle, readme.txt, Plugin Check applies
      plugin-multi-entry   more than one bundle, so a webpack config is needed
      theme                a classic theme
      theme-block          a block theme: theme.json, templates/
      theme-child          declares a Template: parent

    `plugin-multi-entry` is the one that was a coincidence. `webpack.config.js`
    was generated when `assets/src/js/safe-mode-augment.js` existed, which is
    true of updatronix-pro and of no other plugin -- true by accident, and it
    would have stopped being true the day a second plugin added a second entry.

    `.harness/shape` overrides the derivation. A detector that guesses wrong
    should not be a dead end, and the file is deliberately in `.harness/`, which
    is the directory the harness already owns.
    """
    override = root / ".harness/shape"
    if override.is_file():
        declared = override.read_text(encoding="utf-8").strip()
        if declared:
            return declared

    if kind == "theme":
        style = root / "style.css"
        if style.is_file():
            try:
                header = style.read_text(encoding="utf-8", errors="replace")[:2000]
            except OSError:
                header = ""
            if re.search(r"^[\s/*#@]*Template\s*:", header, re.MULTILINE | re.IGNORECASE):
                return "theme-child"

        if (root / "theme.json").is_file() or (root / "templates").is_dir():
            return "theme-block"
        return "theme"

    # A plugin needs a webpack config only when `wp-scripts build`'s single
    # entry is not enough. More than one top-level module under assets/src/js
    # means a second bundle that has to be its own file.
    entries = root / "assets/js"
    modules = root / "assets/src/js"
    for candidate in (modules, entries):
        if candidate.is_dir() and any(p.is_file() for p in candidate.glob("*.js")):
            return "plugin-multi-entry"
    return "plugin"


def detect_style_dirs(root: Path) -> tuple[str, ...]:
    """Stylesheet roots, for the style lint and the CSS build.

    The JavaScript roots plus the two directories a zero-JS block theme keeps
    its stylesheets in (ADR 0042): a project with `assets/css` and
    `assets/blocks` but no `assets/src` still has styles to lint, and
    `PROJECT_ASSET_DIRS` -- which the JavaScript lint keys on -- is correctly
    empty for it. The committed stylelint fixture sits in `.config/stylelint`
    (ADR 0041), and it is a stylesheet root like any other because
    `npm run lint:css` globs exactly these: a fixture the detection does not
    name stops being linted the day the merge rewrites `lint:css`. For every
    existing project the answer equals `detect_asset_dirs`, byte-for-byte.
    """
    found = list(detect_asset_dirs(root))
    for name in ("assets/css", "assets/blocks", ".config/stylelint"):
        directory = root / name
        if not directory.is_dir():
            continue
        if any(child.is_file() and child.suffix == ".css" for child in directory.iterdir()):
            found.append(name)
    return tuple(dict.fromkeys(found))


def detect_css_build(root: Path) -> bool:
    """Whether the build is postcss rather than `wp-scripts build`.

    True for stylesheet roots with no bundle to build -- the zero-JS block
    theme's shape (ADR 0042). The condition is what the tree holds, never a
    declaration: the day the project adds `assets/src/index.js`,
    `detect_build_targets` starts returning a target and the build moves to
    the standard invocation.
    """
    if (root / "assets/src/index.js").is_file():
        return False
    return any(
        (root / name).is_dir() for name in ("assets/css", "assets/blocks")
    )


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


# Front-end source directories, and why each one is a candidate.
#
# `wp-scripts` ships one convention -- `src/index.js` into `build/` -- and every
# project in this fleet puts both somewhere else, so the entry and the output
# directory have to be stated. Stating them once, here, is what lets the lint,
# format and build scripts in `sources/common/merge/package.scripts.json` be
# generated rather than hand-written per project.
#
# Derived from directories that are already there, the way `detect_source_dirs`
# works, so a project that adds a second bundle next year is picked up without a
# harness change.
ASSET_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx", ".scss", ".css")

# Never a front-end source root. `tests` holds test code and its own Jest
# config, and `build` holds the compiler's output.
ASSET_SKIP_DIRS = frozenset(
    {
        "tests",
        "test",
        "node_modules",
        "vendor",
        "build",
        "dist",
        "languages",
        "graft",
        "release",
    }
)


def _asset_candidates(root: Path) -> list[Path]:
    """Directories that could hold front-end sources, in a stable order.

    `assets/src` first because it is the fleet's convention, then the
    alternatives seen in the wild, then block source trees one level down.
    """
    candidates: list[Path] = []
    for name in ("assets/src", "assets/js", "src"):
        candidates.append(root / name)
    for pattern in ("inc/*/src", "blocks/*/src", "src/*"):
        candidates.extend(sorted(p for p in root.glob(pattern) if p.is_dir()))
    return candidates


def _holds_assets(directory: Path) -> bool:
    """True when the directory holds front-end sources directly."""
    try:
        return any(
            child.is_file() and child.suffix in ASSET_EXTENSIONS
            for child in directory.iterdir()
        )
    except OSError:
        return False


def detect_asset_dirs(root: Path) -> tuple[str, ...]:
    """Front-end source directories, relative to the project root.

    These are the paths handed to `wp-scripts lint-js` and `wp-scripts format`.
    A directory with no source of its own is skipped rather than listed: an
    empty path makes ESLint fail with a pattern error, which reads as a broken
    project rather than an empty one.
    """
    found: list[str] = []
    seen: set[str] = set()
    for candidate in _asset_candidates(root):
        if not candidate.is_dir() or candidate.is_symlink():
            continue
        relative = candidate.relative_to(root).as_posix()
        if any(part in ASSET_SKIP_DIRS for part in relative.split("/")):
            continue
        if relative in seen or not _holds_assets(candidate):
            continue
        seen.add(relative)
        found.append(relative)
    return tuple(found)


class BuildTarget(NamedTuple):
    """One `wp-scripts build` invocation.

    `entries` are `name=path` pairs. The name decides the file that lands under
    `--output-path`, and stating it mirrors the source tree -- which is what
    lets a block built from `assets/src/mega-menu-block/` write
    `assets/build/mega-menu-block/index.js`. Passed bare, every entry would be
    named after its basename, and a tree with two `index.js` files would lose
    one of them.

    Empty `entries` is a target rather than an omission: with nothing listed,
    `@wordpress/scripts` scans `block.json` itself, which is the only way a
    `viewScriptModule` reaches its module pass. See the two-target case in
    `detect_build_targets` (ADR 0022).

    `flags` are the extra CLI options the invocation needs, derived from what
    the source tree contains.
    """

    entries: tuple[str, ...]
    output_dir: str
    source_dir: str = ""
    flags: tuple[str, ...] = ()


# The `file:` fields a `block.json` may declare, and whether the entry is an ES
# module. `viewScriptModule` is; the rest are classic bundles. The split is not
# cosmetic: `@wordpress/scripts` builds the two in separate webpack passes and
# only runs the module pass when `--experimental-modules` is passed, which is
# why one invocation prints two "compiled successfully" lines.
BLOCK_SCRIPT_FIELDS = (
    ("editorScript", False),
    ("script", False),
    ("viewScript", False),
    ("viewScriptModule", True),
    ("viewModule", True),
)


def _block_entries(source_root: Path) -> tuple[list[tuple[str, str]], bool]:
    """Entry pairs declared by every `block.json` under the source directory.

    `@wordpress/scripts` reads these itself, but only when it is left to scan --
    and a scan returns *only* the block entries, so a theme whose own bundle
    lives in the same tree would silently lose it. Verified: the theme's
    `assets/build/index.js` and `index.css` were absent from the output.

    The other half of the same coin: listing these entries instead reaches only
    the script pass. `getWebpackEntryPoints` hands the module pass an empty
    entry set whenever `WP_ENTRY` is set, so a `viewScriptModule` is compiled as
    a classic bundle -- against `wp-interactivity`, a handle WordPress stopped
    registering. Neither extreme builds both; `detect_build_targets` runs the
    project's own bundles and the block's scan as two invocations for that
    reason.

    Returns the pairs, relative to the source directory, and whether any block
    declares a script module.
    """
    pairs: list[tuple[str, str]] = []
    needs_modules = False
    for metadata in sorted(source_root.rglob("block.json")):
        try:
            data = json.loads(metadata.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(data, dict):
            continue

        block_dir = metadata.parent.relative_to(source_root)
        for field, is_module in BLOCK_SCRIPT_FIELDS:
            value = data.get(field)
            if not isinstance(value, str) or not value.startswith("file:"):
                continue
            target = Path(value[len("file:") :].lstrip("./"))
            if not (metadata.parent / target).is_file():
                continue
            relative = (block_dir / target).as_posix()
            name = relative[: -len(target.suffix)]
            pair = (name, relative)
            if pair not in pairs:
                pairs.append(pair)
            needs_modules = needs_modules or is_module
    return pairs, needs_modules


def detect_build_targets(root: Path) -> tuple[BuildTarget, ...]:
    """The builds the project needs, in the order they should run.

    One target, and therefore one builder, for every project in the fleet but
    one shape.

    holdmywp-theme used to run two commands -- its own bundle into
    `assets/build`, then its mega menu block into `inc/mega-menu-block/build` --
    which meant two invocations to keep in step, two output trees for PHP to
    point at, and a block build that was the only reason the fleet needed a
    `plugin-multi-entry` shape at all. Moving the block source under the theme's
    own tree lets one invocation cover both.

    A block that declares a **script module** is the exception, and it is not a
    return of that shape: the two targets below build one output tree, and the
    second exists because `@wordpress/scripts` cannot be asked for both bundles
    at once. It builds scripts and modules in two webpack passes, and a pass
    reads entry points from the command line only when it is the script pass:
    `getWebpackEntryPoints` returns an empty set for the module pass as soon as
    `WP_ENTRY` is set. Listing the entries therefore compiles the
    `viewScriptModule` as a classic bundle, against `wp-interactivity` -- a
    handle WordPress stopped registering in 6.7 -- and the block's module never
    prints at all. Measured on holdmywp-theme: the notice on the front page, a
    mega menu with no JavaScript, and, left to scan instead, a missing
    `assets/build/index.css`. Neither extreme builds both, so the project's own
    bundles keep the entry list and the block is left to scan.

    A `block.json` in the source tree is what decides the shape. It adds
    `--webpack-copy-php` and `--webpack-src-dir`, so the metadata and the PHP
    are copied beside the compiled bundles -- which is what makes the block
    loadable -- and a module field adds `--experimental-modules`.

    Why the paths differ between the two cases: `@wordpress/scripts` resolves
    an entry against the source directory when it has one and against the
    project root when it does not. The project's own target never passes
    `--webpack-src-dir`, so its entries are stated against the project root,
    which is the path shape every project without a block already uses.

    The order is not alphabetical and is not free: the project's target comes
    first because it is the one that may clean the output directory, and the
    block's does not. See `build_command`.
    """
    source_dir = "assets/src"
    source_root = root / source_dir
    if not (source_root / "index.js").is_file():
        return ()

    block_entries, needs_modules = _block_entries(source_root)
    # Only a block forces the source directory on the build, and it changes what
    # an entry path is relative to.
    prefix = "" if block_entries else f"{source_dir}/"

    if needs_modules:
        entries = [f"index={source_dir}/index.js"]
        entries.extend(_extra_entries(source_root, f"{source_dir}/"))
        return (
            BuildTarget(entries=tuple(entries), output_dir="assets/build"),
            BuildTarget(
                entries=(),
                output_dir="assets/build",
                source_dir=source_dir,
                flags=(
                    "--webpack-copy-php",
                    f"--webpack-src-dir={source_dir}",
                    "--experimental-modules",
                ),
            ),
        )

    entries = [f"index={prefix}index.js"]
    entries.extend(f"{name}={prefix}{relative}" for name, relative in block_entries)
    entries.extend(_extra_entries(source_root, prefix))

    flags: list[str] = []
    if block_entries:
        flags.extend(["--webpack-copy-php", f"--webpack-src-dir={source_dir}"])

    return (
        BuildTarget(
            entries=tuple(entries),
            output_dir="assets/build",
            source_dir=source_dir if block_entries else "",
            flags=tuple(flags),
        ),
    )


def _extra_entries(source_root: Path, prefix: str) -> list[str]:
    """Extra bundles: the top-level modules under `<prefix>js/` that nothing
    else imports.

    This is what used to justify a hand-written `webpack.config.js` in
    updatronix-pro.
    """
    extras = source_root / "js"
    if not extras.is_dir():
        return []
    imported = _imported_modules(source_root)
    return [
        f"{module.stem}={prefix}js/{module.name}"
        for module in sorted(extras.glob("*.js"))
        if module.is_file() and module.stem not in imported
    ]


def _imported_modules(directory: Path) -> set[str]:
    """Basenames of modules that something else in `directory` imports.

    An extra webpack entry is a module nothing imports: `index.js` is loaded by
    a PHP enqueue, so nothing in the tree points at it. Everything else under
    `assets/src/js/` -- `constants.js`, a `hooks/` module -- is reachable from
    an entry, and building it as its own bundle would produce a file no page
    ever loads.

    Reading the import specifiers rather than guessing from the filename is what
    keeps this honest: `safe-mode-augment.js` is an entry, `constants.js` sits
    beside it and is not, and nothing about the two names says so.
    """
    specifier = re.compile(
        r"""(?:from|require\s*\(|import\s*\()\s*['"]([^'"]+)['"]"""
    )
    names: set[str] = set()
    try:
        sources = sorted(directory.rglob("*.js")) + sorted(directory.rglob("*.jsx"))
    except OSError:
        return names
    for source in sources:
        if source.name.endswith(".min.js"):
            continue
        try:
            text = source.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for match in specifier.finditer(text):
            target = match.group(1).rstrip("/")
            names.add(Path(target).name)
    return names



# The old two-target derivation stood here, and holdmywp-theme is why it went.
# It sent a block's sources to `inc/<block>/build` and the theme's own bundle to
# `assets/build`, so the project needed two `wp-scripts build` invocations, two
# output trees for PHP to reference, and a special case here to know about the
# second one. The block moved under `assets/src/` and one invocation now covers
# both -- except for a block that declares a script module, where the tool
# cannot be asked for both at once and two invocations write one output tree
# (ADR 0022); see the `detect_build_targets` above.


def _invocation(
    verb: str, target: BuildTarget, *, no_clean: bool = False
) -> str:
    """One `wp-scripts <verb>` command line for one target.

    `no_clean` asks for the only lever `wp-scripts` offers over its own
    `output.clean`: with `--experimental-modules` it skips cleaning, because a
    build that runs the module pass would otherwise have its two passes clean
    each other's output. An invocation that already carries the flag needs
    nothing added.
    """
    parts = ["wp-scripts", verb, *target.entries, *target.flags]
    if no_clean and "--experimental-modules" not in parts:
        parts.append("--experimental-modules")
    parts.append(f"--output-path={target.output_dir}")
    return " ".join(parts)


def build_command(targets: tuple[BuildTarget, ...], css: bool = False) -> str:
    """The `npm run build` body for these targets.

    One `wp-scripts build` per target, run in order. For a block with a script
    module that order is load-bearing: the project's target comes first and is
    the one that cleans `assets/build`, and the block's target, carrying
    `--experimental-modules`, leaves the directory alone. Declared the other way
    round, the block would be built and then deleted.

    The entry list is what replaces the hand-written `webpack.config.js`:
    `@wordpress/scripts` takes named `name=path` pairs, so more than one bundle
    needs no config file, and naming them mirrors the source tree into the
    output instead of flattening it.

    With no target and `css`, the build is postcss + cssnano instead: a
    zero-JS block theme has stylesheets to minify and nothing for a bundler
    to bundle (ADR 0042). The command is the same one the scaffold writes
    into the theme's own `package.json`, so the merge that re-declares the
    orchestration name after adoption rewrites it with identical bytes.
    """
    if not targets:
        return CSS_BUILD_COMMAND if css else "wp-scripts build"
    return " && ".join(_invocation("build", target) for target in targets)


def start_command(targets: tuple[BuildTarget, ...], css: bool = False) -> str:
    """The `npm start` body, which watches every target the build builds.

    Same invocations as the build, with `start` in place of `build`: a watch
    that does not carry the flags builds different output from the build it is
    supposed to be previewing.

    A block with a script module has two, and they run at the same time rather
    than in sequence, because a watch never returns. Both are therefore asked
    not to clean: two watchers sharing one `--output-path` clean each other's
    files out from under each other, and the loser stays missing until the
    next edit. `wait` keeps `npm start` in the foreground with both watching.

    The CSS case watches the same inputs the build minifies (ADR 0042).
    """
    if not targets:
        return CSS_BUILD_COMMAND + " --watch" if css else "wp-scripts start"
    if len(targets) == 1:
        return _invocation("start", targets[0])
    return (
        " & ".join(_invocation("start", target, no_clean=True) for target in targets)
        + " & wait"
    )


# The build for a project with stylesheets and no JavaScript (ADR 0042): plain
# CSS with native nesting in, `.min.css` out, nothing bundled, no map (the
# sources ARE the tree). `--base .` with `--dir .` keeps the source tree's
# shape — both flags imply `--dir`, and postcss-cli refuses the command
# without it — so `assets/css/global.css` minifies to
# `assets/css/global.min.css` beside it: the file the theme's enqueue helper
# looks for, with the theme's own version on the query string. The negated
# glob is what makes the build idempotent: the input glob `assets/**/*.css`
# matches the previous run's output too, and without the negation every build
# minifies its own artifacts into `global.min.min.min.css` — the cascade the
# first validation theme shipped into its own release archive.
CSS_BUILD_COMMAND = (
    'postcss "assets/css/*.css" "assets/blocks/*.css"'
    ' "!assets/**/*.min.css"'
    " --base . --dir . --no-map --use cssnano --ext .min.css"
)


# A project with no JavaScript gets a script that says so, for the same
# reason a theme's `bin/harness test` prints a sentence and exits 0: a gate
# handed an empty pattern reports a broken project rather than an empty one.
_NO_JS_LINT = "printf 'no JavaScript sources to lint\\n'"
_NO_JS_FORMAT = "printf 'no JavaScript sources to format\\n'"


def _lint_js_cmd(dirs: tuple[str, ...], fix: bool = False) -> str:
    """The `lint` / `lint:fix` script body for the JavaScript roots."""
    if not dirs:
        return _NO_JS_LINT
    parts = ["wp-scripts", "lint-js", "--max-warnings=0", *dirs]
    if fix:
        parts.append("--fix")
    return " ".join(parts)


def _glob_list(dirs: tuple[str, ...], pattern: str) -> str:
    """Shell-quoted globs, one per directory.

    Quoted because `{js,scss}` is brace expansion to bash and a literal pattern
    to the tool only while the quotes hold. Unquoted, a shell with `nullglob`
    expands it and the tool is handed an empty argument list.
    """
    return " ".join(f"'{directory}/{pattern}'" for directory in dirs)


# The two prose facts, and why they are facts rather than a branch in a
# template. `render_tokens` substitutes and does nothing else -- there is no
# conditional in the engine, on purpose -- so a block that has to say something
# different for a theme says it through a token. See ADR 0009.
def _test_layer(kind: str) -> str:
    """The tests-and-anti-tautology section of the blocks.

    One fact rather than a branch, because the two belong together: the
    anti-tautology rules describe what the test layer is for, and a project
    without one has nothing for them to run against.
    """
    if kind == "plugin":
        return (
            "**Tests.** This project carries the harness's test layer: "
            "`bin/harness test` (unit), `bin/harness integration` (real "
            "WordPress, where the project has an integration suite), "
            "`bin/harness coverage`, `bin/harness test:js` (Vitest, where "
            "`tests/js/` exists), and `bin/harness e2e` (Playwright, where a "
            "config exists).\n"
            "\n"
            "**Anti-tautology.** A test that cannot fail is worse than no test, "
            "because it still reports coverage. This is machine-enforced:\n"
            "\n"
            "- `bin/harness mutation` runs Infection **on the diff only** "
            "(`--git-diff-lines`) and fails below **MSI 70**.\n"
            "- `bin/harness counterfactual` substitutes one token on one changed "
            "line, runs the fastest suite that has tests, and reverts -- for the "
            "lines Infection cannot reach.\n"
            "- `bin/check-test-antipatterns.php` runs on every commit. It is a "
            "tokenizer scan, not a style opinion, and it **blocks**: "
            "`assertTrue(true)` and friends on literals, `markTestSkipped()` "
            "with no reason, `expectException()` with no message, and any "
            "assertion inside a `try {} catch {}`.\n"
            "\n"
            "A test that survives a mutation is a finding to fix, not a warning "
            "to note."
        )
    return (
        "**Tests.** This project is a theme, and the harness carries no test "
        "layer for themes: `test`, `integration`, `coverage`, `mutation`, "
        "`counterfactual`, `test:js`, and `e2e` each print one sentence and exit "
        "0. A `tests/` directory the project already has stays in its repository "
        "and is not run; lint, the build and the hooks are unchanged."
    )


def _gate_rows(kind: str) -> str:
    """The `contents` column of the hook table, one row per stage."""
    if kind == "plugin":
        return "\n".join(
            (
                "| `pre-commit` | target < 10 s | staged-file lint, anti-pattern "
                "scan, unit tests when PHP changed |",
                "| `pre-push` | target < 270 s | full lint, the suite, Infection "
                "and counterfactual on the diff |",
                "| `pre-release` | unbounded | integration suite, Plugin Check, "
                "i18n, packaging |",
            )
        )
    return "\n".join(
        (
            "| `pre-commit` | target < 10 s | staged-file lint |",
            "| `pre-push` | target < 270 s | full lint |",
            "| `pre-release` | unbounded | full lint, i18n, packaging |",
        )
    )


def _compat_rows(project: Project) -> str:
    """The requirements bullets of the README's compatibility region.

    Built from the header alone, which is the point: the region announces the
    WordPress and PHP floors and the version the project declares, so an
    announced version cannot diverge from the code. A fact the header does not
    state is left out rather than guessed -- a fabricated `Tested up to` is
    exactly what WordPress.org's readme parser rejects, and the fleet has
    already shipped one wrong floor by hand (`docs/TEXT-TASKS.md`, P10).
    """
    rows: list[str] = []
    if project.wp_min:
        wp = f"- WordPress **{project.wp_min}+**"
        if project.wp_tested:
            wp += f" (tested up to **{project.wp_tested}**)"
        rows.append(wp)
    if project.php_min:
        rows.append(f"- PHP **{project.php_min}+**")
    if project.version:
        rows.append(f"- Version **{project.version}**")
    return "\n".join(rows)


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



def _phpstan_version(php_min: str) -> str:
    """``8.1`` -> ``80100``, the shape PHPStan's ``phpVersion`` wants.

    PHPStan otherwise analyses against the PHP it happens to be *running* on,
    which inside this container is 8.4 — so a project declaring a floor would go
    unchecked against it, while PHPCompatibilityWP checked the declaration. Two
    tools, two languages. This is the one that makes them agree.
    """
    parts = re.findall(r"\d+", php_min or "")
    if not parts:
        return "80100"
    major = int(parts[0])
    minor = int(parts[1]) if len(parts) > 1 else 0
    return f"{major}{minor:02d}00"

def detect_archive_name(root: Path) -> str:
    """`.harness/archive`, or ``""`` when the project has declared none.

    Read the same way `.harness/shape` is, and for the same reason: the
    derivation is right for most projects and the one it is wrong for must not be
    stuck with it. An empty file, a name with a separator in it, or a name that is
    a path traversal is treated as absent rather than honoured -- the value lands
    in a `zip` command line and in a directory name.
    """
    override = root / ".harness/archive"
    if not override.is_file():
        return ""
    try:
        declared = override.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if not declared or declared in {".", ".."} or "/" in declared or "\\" in declared:
        return ""
    return declared


def detect_pcp_exclude_dirs(root: Path) -> tuple[str, ...]:
    """`.harness/pcp-exclude`: extra dirs `wp plugin check` must not scan.

    Comma- or newline-separated directory names, read the way
    `.harness/archive` is: a fact only the project knows. Each entry must be
    a plain name — the value lands in a comma-separated shell list — so an
    entry with a separator, or `.`/`..`, is dropped rather than honoured.
    """
    override = root / ".harness/pcp-exclude"
    if not override.is_file():
        return ()
    try:
        declared = override.read_text(encoding="utf-8")
    except OSError:
        return ()
    dirs = []
    for item in declared.replace("\n", ",").split(","):
        item = item.strip()
        if not item or item in {".", ".."} or "/" in item or "\\" in item:
            continue
        dirs.append(item)
    return tuple(dirs)


def detect_public(root: Path) -> bool:
    """Whether the project is distributed through WordPress.org.

    Declared in `.harness/public` for the same reason `.harness/archive` is:
    the fleet has three plugins with `.wordpress-org/` assets and only two are
    public, so no file signature distinguishes them. An empty file means "yes";
    `0`, `false`, `no` and `off` mean "no"; an absent file means private.
    """
    marker = root / ".harness/public"
    if not marker.is_file():
        return False
    try:
        declared = marker.read_text(encoding="utf-8").strip().lower()
    except OSError:
        return False
    if not declared:
        return True
    return declared not in {"0", "false", "no", "off"}


# The banner order is the contract's asset rule: the WordPress.org banner when
# the plugin has one, the theme screenshot otherwise. The extra candidates are
# for a project that supplies a hand-made banner before it has a WP.org asset.
BANNER_CANDIDATES = (
    ".wordpress-org/banner-1544x500.png",
    ".wordpress-org/banner.svg",
    "assets/banner.svg",
    "assets/banner.png",
    ".wordpress-org/icon-256x256.png",
    "screenshot.png",
)


def _banner_path(project: Project) -> str:
    """The first banner the project carries, or the conventional fallback."""
    for candidate in BANNER_CANDIDATES:
        if (project.root / candidate).is_file():
            return candidate
    return (
        ".wordpress-org/banner-1544x500.png"
        if project.kind == "plugin"
        else "screenshot.png"
    )


def _badge(alt: str, url: str, target: str) -> str:
    return f"[![{alt}]({url})]({target})"


def _tested_badge(project: Project) -> str:
    """The WordPress-tested badge, plus the newline that keeps the row tight.

    Empty when the header declares no `Tested up to`: a badge with no value is
    worse than no badge, and the contract forbids inventing one.
    """
    if not project.wp_tested:
        return ""
    return (
        _badge(
            "WordPress tested",
            f"https://img.shields.io/badge/WordPress%20tested-{project.wp_tested}-21759b",
            project.remote or "#",
        )
        + "\n"
    )


def _downloads_badge(project: Project) -> str:
    """The WordPress.org downloads badge for a public plugin, or nothing."""
    if not project.public:
        return ""
    slug = project.slug
    return (
        "\n"
        + _badge(
            "WordPress downloads",
            f"https://img.shields.io/wordpress/plugin/dt/{slug}",
            f"https://wordpress.org/plugins/{slug}/",
        )
    )


def _composer_json(root: Path) -> dict:
    """The project's `composer.json`, or an empty map.

    A malformed manifest is treated as absent rather than fatal: this runs on
    every `Project.load()`, and a project with a typo in its manifest should
    still be readable enough to be diagnosed.
    """
    composer = root / "composer.json"
    if not composer.is_file():
        return {}
    try:
        data = json.loads(composer.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


# Requirements that are satisfied by the runtime itself, so they say nothing
# about whether the code needs a `vendor/` directory. PHP, its extensions and
# PHP's own libraries are declarations about the interpreter; the two
# `composer-*-api` entries are declarations about the tool that reads the
# manifest. Everything else is a package that has to be installed.
_PLATFORM_REQUIREMENT = re.compile(
    r"^(?:php(?:-64bit)?|hhvm|ext-\S+|lib-\S+|composer|composer-(?:plugin|runtime)-api)$"
)


def _composer_ships_vendor(root: Path) -> bool:
    """Does this project require a package that has to be there at run time?

    `php: >=8.1` is a declaration, not a dependency. `yahnis-elsts/plugin-update-checker`
    is a package: the code calls into it, so the archive has to carry it, and
    `vendor/` stops being development-only for this project.

    Measured before this existed: thirteen projects, thirteen `require` maps,
    every one of them `{"php": ">=8.1"}` — which is why `.distignore` could
    safely declare that `vendor/` never ships, and why it stopped being safe the
    first time one project needed a dependency.
    """
    require = _composer_json(root).get("require")
    if not isinstance(require, dict):
        return False
    return any(
        not _PLATFORM_REQUIREMENT.match(str(name)) for name in require
    )


def _composer_php_min(root: Path) -> str | None:
    requirement = _composer_json(root).get("require")
    if not isinstance(requirement, dict):
        return None
    requirement = requirement.get("php")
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
