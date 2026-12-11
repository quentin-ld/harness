"""Declarations that disagree with reality.

Twenty-four checks, each read from files and compared, none of which runs anything.
They exist because the four migrations this fleet has completed turned up ten
defects in projects whose WPCS, PHPStan and test suites were all green — and six
of those ten are the same *kind* of defect: a declaration in one file and its use
in another, with nothing comparing them.

The text domain is in `style.css` and again in `load_theme_textdomain()`. The
version is in a header, a constant and two manifests. The package name is in a
docblock. The slug is in a directory name and again in `composer.json`. The ignore
rules in `.gitignore` say a mirror is local and the index says it is committed.
A rule nested in an SCSS `%placeholder` declares a modifier the stylesheet will
never carry unless another file `@extend`s it. When they disagree, nothing
anywhere says so.

Nine of these are the toolchain floor in `docs/TOOLCHAIN.md`, in the one
form a machine can check: the standards the generated ruleset references, the
rule packages the generated PHPStan config includes, a script naming a file the
project does not have, a front-end package that shadows the copy
`@wordpress/scripts` ships, and the PHP floor declared twice — in the header and
in `composer.json`. Each of those describes something the harness installs or
reads and that nothing compared to reality, which is how the floor came to
promise a strictness the code did not have, and how six themes came to advertise
a PHP version that has never existed.

Three are not declarations at all. A `counterfactual` run that was killed leaves
its substitution in a project's source file, and the gates after it report on a
tree nobody edited — a phantom finding, then a phantom survivor, which is where
the time goes. A project's generated `bin/harness` can be the runtime that
resolved the two diff-scoped gates' base from `origin/HEAD`, which is
`origin/main` in every project here, so those gates judge the whole branch
rather than the push. And the manifest beside that runtime records what each
generated file hashed to when `sync` wrote it, which nothing *in the project*
compared — a hand-edited, half-written or older-round `bin/harness` is a gate
running code no round describes.

`doctor` reports these. It does not fail on them: a check that fires wrongly in a
push gate is worse than no check, and these earn the gate by being trusted first.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from harness import themejson
from harness.project import Project
# The same hash `sync` records, imported rather than re-implemented: this check
# compares a file to the manifest's entry, and two spellings of the algorithm
# would be a second declaration to keep in agreement with the first.
from harness.sync import sha256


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

# The standards the generated `.config/phpcs.xml` has to reference. A package
# that is installed and never referenced is a package nothing runs, which is how
# the strict half of the floor sat unused until ADR 0017: `phpcs -i` listed all
# of them and the ruleset named one.
PHPCS_FLOOR_RULES = ("WordPress", "PHPCompatibilityWP", "VariableAnalysis")

# The same, for PHPStan. `rules.neon`, not `extension.neon` — the WordPress stub
# package is the only one of the three that ships an extension.
PHPSTAN_FLOOR_INCLUDES = (
    "szepeviktor/phpstan-wordpress/extension.neon",
    "phpstan/phpstan-strict-rules/rules.neon",
    "phpstan/phpstan-deprecation-rules/rules.neon",
)

# Everything here shadows what `@wordpress/scripts` ships, so the merge deletes
# it rather than declaring it — including `prettier` itself, which the tool
# installs as an alias of `wp-prettier`.
#
# Declaring any of them is a resolution hazard, and three carry a **peer**
# (`eslint`; `stylelint` and `stylelint-scss`; `prettier`). Both halves are
# measured rather than argued:
#
#   - declaring `@wordpress/stylelint-config@^26` beside a lock holding
#     stylelint 16 makes `npm install` fail outright with ERESOLVE;
#   - declaring `@wordpress/prettier-config` makes npm hoist a **bare**
#     `prettier` to satisfy its peer, which is exactly what makes
#     `wp-scripts format` exit 1 with "Incompatible version of Prettier was
#     found in your project".
#
# Neither buys anything: `wp-scripts lint-js`, `lint-style` and `format` all run
# against the config and the binaries `@wordpress/scripts` resolves, not a
# project's copy.
#
# `test_sources.py` asserts this tuple and the merge templates agree, so the two
# cannot drift apart.
FRONT_END_SHADOWS = (
    "eslint",
    "stylelint",
    "prettier",
    "@wordpress/eslint-plugin",
    "@wordpress/prettier-config",
    "@wordpress/stylelint-config",
    "eslint-config-prettier",
    "eslint-plugin-import",
    "eslint-plugin-jsx-a11y",
    "eslint-plugin-prettier",
    "eslint-plugin-react",
)

# A tool path inside a generated script. `package.json` scripts may only name
# files the project has: the residue of the pre-harness toolchain was eight
# scripts in `tdf-theme` naming `.config/*.js` files a migration had deleted, and
# nothing reported them because the *files* were gone and the references were
# not files.
_SCRIPT_FILE_REFERENCE = re.compile(r"(?<![\w.-])\.config/([A-Za-z0-9._/-]+)")

# The journal the runtime writes before it substitutes a line, and removes after
# it puts the line back (DESIGN.md section 5, `cmd_counterfactual`). Under
# `.cache/` because that directory is gitignored in every project — which is
# also why nothing else reports it: it never shows up in `git status`, and the
# only evidence of a killed run is a source file that is not what it was.
COUNTERFACTUAL_JOURNAL = ".cache/counterfactual-journal"

# The one-writer lock that guards the journal, its JUnit log and the coverage
# directory a run deletes and recreates. A directory holding a `pid` — the only
# atomic primitive available without `flock`, which not every supported host has.
COUNTERFACTUAL_LOCK = ".cache/counterfactual-lock"

# The generated runtime, which is where the two diff-scoped gates read the ref
# they judge from. Named here so the check and the message cannot disagree
# about which file they are talking about.
RUNTIME = "bin/harness"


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
    for check in CHECKS:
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
#
# The trees this check does not report on, pruned *while* walking rather than
# filtered after it. `basecoat` carries 6441 `.php` files and nine of them are
# its own; 4760 of the rest are in `vendor/`, and the `rglob` this replaced
# descended into all of them to discard the lot — 20.6 s over the fleet's nine
# themes, against 0.05 s here.
#
# The set is exactly the four names the path-component filter carried. It is
# deliberately **not** `_SCSS_SKIP_DIRS` or `_INSTRUCTION_SKIP_DIRS`: each of
# those is wider (one adds `tests`, `dist`, `release`, `graft`; the other `artifacts`
# and `graft`) and adopting either would stop this check
# reporting on directories it reports on today.
_TEXT_DOMAIN_SKIP_DIRS = frozenset({"vendor", "node_modules", "build", ".cache"})


def _text_domain_matches_its_use(project: Project) -> list[Finding]:
    if project.kind != "theme":
        return []

    found: list[Finding] = []
    declared = project.text_domain

    for directory, subdirectories, files in os.walk(project.root):
        subdirectories[:] = sorted(
            name for name in subdirectories if name not in _TEXT_DOMAIN_SKIP_DIRS
        )
        for name in sorted(files):
            if not name.endswith(".php"):
                continue
            php = Path(directory) / name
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


# --- 5 · a lock that does not record the manifest it locks ------------------
# updatronix's `composer.lock` was stale and nothing read it until
# `composer install` warned -- and the check built for that compared **mtimes**,
# which by 2026-09-27 was answering a different question than it claimed.
#
# Measured on the fleet: `sync` had last written `composer.json` at 21:05:33 and
# the lock beside it at 19:26:06 in nine themes, so the check reported a clock;
# and `anrh-theme`'s two files share an mtime to the second (09:13:14), which is
# the direction a clock is worst at -- a lock can be stale with a *newer* mtime
# and current with an older one. Measured with Composer's own
# `Locker::getContentHash` over the thirteen projects: three match, ten differ;
# the ten are exactly the projects whose `composer.json` requires `php: >=8.1`
# while the lock records, in `platform`, the `>=7.4` it was resolved for -- the
# ADR 0017 floor raise with no `composer update --lock` after it.
#
# The decision, and the two answers considered and not taken:
#
# - **Content, not a clock.** A lock carries its own statement that it records
#   this manifest -- Composer's `content-hash`, which is what `composer install`
#   compares before it warns. That is what this reads now. npm has no such hash,
#   so its half compares the dependency maps the lock's root entry mirrors,
#   which is what `npm ci` refuses on.
# - **Not "skip a file the merge owns".** The merge owns three `scripts` keys of
#   `composer.json`, and the hash covers the whole manifest including the
#   `require` the harness itself raised. Skipping the file would have been the
#   one answer that cannot see the defect it was built for.
# - **Not `composer update --lock` inside this check.** `composer` here is a
#   project command that needs the project's backend, and a check that writes is
#   not a check. It reports; the project runs `bin/harness exec composer update
#   --lock`, which on `holdmywp-theme` changed exactly two lines of the lock --
#   `content-hash` and `platform.php`.
def _lock_records_the_manifest(project: Project) -> list[Finding]:
    found: list[Finding] = []
    for manifest_name, lock_name, repair in (
        ("composer.json", "composer.lock", "bin/harness exec composer update --lock"),
        ("package.json", "package-lock.json", "npm install --package-lock-only"),
    ):
        manifest = project.root / manifest_name
        lock = project.root / lock_name
        if not manifest.is_file() or not lock.is_file():
            continue
        data = _read_json(manifest)
        recorded = _read_json(lock)
        if data is None or recorded is None:
            continue
        if manifest_name == "composer.json":
            expected, kind = _composer_content_hash(data), "`content-hash`"
            actual = recorded.get("content-hash")
            # A lock older than `content-hash` itself has nothing to compare, and
            # a check that fires on a shape it cannot read is a check that cries
            # wolf.
            if not isinstance(actual, str) or not actual:
                continue
        else:
            expected, kind = _npm_dependency_maps(data), "the dependency maps at its root"
            if recorded.get("lockfileVersion") is None:
                # Lock format 1 carries no root entry to compare against.
                continue
            root_entry = (recorded.get("packages") or {}).get("")
            if not isinstance(root_entry, dict):
                continue
            actual = _npm_dependency_maps(root_entry)
        if actual != expected:
            found.append(
                Finding(
                    "stale-lock",
                    f"{lock_name} does not record this {manifest_name}: its {kind} "
                    f"is not what {manifest_name} declares, so the tool that reads "
                    f"it refuses or warns. Refresh it in the project: `{repair}`",
                    manifest_name,
                )
            )
    return found


# Composer's `Locker::getContentHash`, which is the definition of "this lock
# records this manifest" rather than a second opinion about it. Verified against
# Composer 2.10.1 on 2026-09-27: it agrees with the hash in all thirteen locks
# that carry one, and `composer update --lock` in `holdmywp-theme` wrote exactly
# the hash this function computes. Re-derive it with
# `php -r 'require "<a project>/vendor/autoload.php"; echo
# Composer\Package\Locker::getContentHash(file_get_contents("composer.json"));'`.
_COMPOSER_CONTENT_KEYS = (
    "name",
    "version",
    "require",
    "require-dev",
    "conflict",
    "replace",
    "provide",
    "minimum-stability",
    "prefer-stable",
    "repositories",
    "extra",
)


def _composer_content_hash(manifest: dict) -> str:
    """`md5(json_encode($relevant, 0))` over the keys a lock records."""
    relevant = {
        key: manifest[key] for key in _COMPOSER_CONTENT_KEYS if key in manifest
    }
    platform = manifest.get("config")
    platform = platform.get("platform") if isinstance(platform, dict) else None
    if platform is not None:
        relevant.setdefault("config", {})["platform"] = platform
    # `ksort()` is the top level only, and it happens before the encoding.
    encoded = json.dumps(
        _php_json(dict(sorted(relevant.items()))), separators=(",", ":")
    )
    # PHP's compact encoding escapes `/`; `ensure_ascii` (the default) is the
    # other half of it, `\uXXXX` for every non-ASCII character.
    return hashlib.md5(encoded.replace("/", "\\/").encode("utf-8")).hexdigest()


def _php_json(value: Any) -> Any:
    """A decoded JSON value in the shape `json_encode(..., 0)` would print.

    The one difference that matters: Composer reads `composer.json` with
    `json_decode($json, true)`, so an empty JSON *object* becomes a PHP array and
    encodes as `[]` rather than `{}`.
    """
    if isinstance(value, dict):
        if not value:
            return []
        return {key: _php_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_php_json(item) for item in value]
    return value


# The dependency maps an npm lock's root entry mirrors, in the order npm writes
# them. `npm ci` fails when any of the four disagrees with `package.json`, which
# is the same statement Composer's hash makes -- measured on the fleet before
# this check was written: all thirteen pairs agree, and the merge's
# `devDependencies` are the keys that would make them disagree.
_NPM_DEPENDENCY_MAPS = (
    "dependencies",
    "devDependencies",
    "peerDependencies",
    "optionalDependencies",
)


def _npm_dependency_maps(manifest: dict) -> dict[str, dict]:
    """The four maps, present or empty, so a missing key and an empty one compare."""
    maps = {}
    for name in _NPM_DEPENDENCY_MAPS:
        declared = manifest.get(name)
        maps[name] = declared if isinstance(declared, dict) else {}
    return maps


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


# --- 9 · a PHPStan config that lost the floor --------------------------------
# The generated `.config/phpstan.neon` includes the WordPress extension and the
# two rule packages the floor installs. Reading them back matters because the
# file a project edits and the file the harness owns were the SAME file in
# thirteen projects, and that is how it drifted silently: three plugins on level
# 6, four themes on 5, and the strict rules installed everywhere and included
# nowhere. Check 7 reads the level; this reads the includes.
def _phpstan_config_carries_the_floor(project: Project) -> list[Finding]:
    config = project.root / ".config/phpstan.neon"
    if not config.is_file():
        return []
    try:
        text = config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    return [
        Finding(
            "phpstan-floor",
            f"does not include {include!r}, which the floor installs — a package "
            "that is installed and unreferenced is one nothing runs "
            "(docs/TOOLCHAIN.md)",
            ".config/phpstan.neon",
        )
        for include in PHPSTAN_FLOOR_INCLUDES
        if include not in text
    ]


# --- 10 · a PHPCS ruleset that lost the floor -------------------------------
# And the same for PHPCS. `phpcs -i` listed `PHPCompatibilityWP` and
# `VariableAnalysis` in every project while the generated ruleset named
# `WordPress` alone, so `testVersion` was inert and the two standards never ran.
def _phpcs_ruleset_carries_the_floor(project: Project) -> list[Finding]:
    config = project.root / ".config/phpcs.xml"
    if not config.is_file():
        return []
    try:
        text = config.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found: list[Finding] = []
    for rule in PHPCS_FLOOR_RULES:
        # The closing quote is the whole point of this comparison:
        # `<rule ref="WordPress"` must not be satisfied by `ref="WordPress-Core"`.
        if f'<rule ref="{rule}"' not in text:
            found.append(
                Finding(
                    "phpcs-floor",
                    f"does not reference {rule!r} (docs/TOOLCHAIN.md)",
                    ".config/phpcs.xml",
                )
            )
    return found


# --- 11 · a script naming a file the project does not have -------------------
# `tdf-theme` kept eight scripts naming `.config/eslint.js`,
# `.config/esbuild-js.js`, `.config/i18n.js` and `.config/zip.js` after those
# files were deleted. Check 8 looks for the *files*, and the files were gone; the
# references to them are not files, so nothing looked. A command in a manifest is
# a statement that the project has the thing it runs.
def _scripts_name_files_that_exist(project: Project) -> list[Finding]:
    manifest = project.root / "package.json"
    if not manifest.is_file():
        return []
    data = _read_json(manifest)
    if data is None:
        return []
    scripts = data.get("scripts")
    if not isinstance(scripts, dict):
        return []

    found: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for name, command in sorted(scripts.items()):
        if not isinstance(command, str):
            continue
        for target in _SCRIPT_FILE_REFERENCE.findall(command):
            if (name, target) in seen:
                continue
            seen.add((name, target))
            # A directory resolves as well as a file: the reference the regex
            # extracts from a glob cuts at the first `*`, which leaves the
            # directory the glob is rooted in -- the block theme's committed
            # stylelint fixture under `.config/stylelint/`. The residue this
            # check exists for was *deleted* paths, and a deleted path is
            # neither file nor directory.
            if (project.root / ".config" / target).exists():
                continue
            found.append(
                Finding(
                    "script-target",
                    f"script {name!r} runs {command!r}, which names "
                    f".config/{target}; no such file",
                    "package.json",
                )
            )
    return found


# --- 12 · a front-end package that shadows what @wordpress/scripts ships -----
# Measured on the fleet before ADR 0017: three majors of
# `@wordpress/eslint-plugin` (22, 25, 27), two of `stylelint` (16, 17), and five
# projects resolving a bare `prettier`, where `wp-scripts format` requires a
# package named `wp-prettier` and exits 1 otherwise.
#
# The check reports a declared package that the tool already ships. It does not
# require a project to declare anything: the tool ships its own copies, and a
# project that declares nothing is the correct shape — that is what "inherit the
# tool's rules" means, and a second copy is not an inheritance.
def _front_end_toolchain_agrees_with_the_scripts(project: Project) -> list[Finding]:
    manifest = project.root / "package.json"
    if not manifest.is_file():
        return []
    data = _read_json(manifest)
    if data is None:
        return []
    declared = data.get("devDependencies")
    if not isinstance(declared, dict):
        return []

    found: list[Finding] = []
    for name in FRONT_END_SHADOWS:
        if name in declared:
            found.append(
                Finding(
                    "front-end-shadow",
                    f"declares {name!r}, which shadows what @wordpress/scripts "
                    "ships — `wp-scripts` runs the copy it resolves, and a bare "
                    "`prettier` makes `format` exit 1",
                    "package.json",
                )
            )
    return found


# --- 13 · the PHP floor declared twice --------------------------------------
# `Requires PHP:` in the header and `"php"` in `composer.json` are two
# declarations of one number, and nothing compared them. Six themes carried
# `Requires PHP: 5.7` — a version that has never existed, so nothing could be
# incompatible with it — beside `"php": ">=7.4"`.
#
# The cost stayed invisible until ADR 0017 referenced PHPCompatibilityWP, whose
# `testVersion` is built from the header: 63 findings, every one of them a
# construct the code legitimately uses on the 7.4 that both the code and
# `composer.json` require — `void` return types, nullable types, `mb_chr()`. The
# declaration was wrong, not the code.
def _php_floor_declaration_agrees(project: Project) -> list[Finding]:
    header, composer = project.header_php_min, project.composer_php_min
    if not header or not composer or header == composer:
        return []
    where = "style.css" if project.kind == "theme" else project.main_file
    return [
        Finding(
            "php-floor",
            f"declares `Requires PHP: {header}` but composer.json requires "
            f"{composer!r} — one of the two is wrong, and the generated "
            "PHPCompatibility `testVersion` follows the header",
            where,
        )
    ]


# --- 14 · a counterfactual run that was killed mid-substitution --------------
# `cmd_counterfactual` substitutes one token on one changed line, runs the
# suite, and puts the line back — and it now journals the pre-image first, so
# the *next* run can repair what a kill left behind. This is the report that
# saves the next run from being necessary: without it the first symptom is a
# `lint` finding in a file nobody edited, and the second is a `counterfactual`
# survivor on a line that is already a mutation. Both were chased in the raise
# this comes from, and the journal was two directories from the symptom.
#
# Named with the file and the line rather than merely present: "a journal
# exists" sends the reader looking, and the four-line journal already knows.
def _counterfactual_journal_left_behind(project: Project) -> list[Finding]:
    journal = project.root / COUNTERFACTUAL_JOURNAL
    if not journal.is_file():
        return []
    try:
        lines = journal.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        lines = []
    where = "an unnamed line"
    if lines and lines[0].strip():
        where = lines[0].strip()
        # Four lines: file, line number, the substitution, the pre-image. A
        # journal cut short by a full disk is still a journal, and it still
        # names the file.
        if len(lines) >= 2 and lines[1].strip():
            where = f"{where}:{lines[1].strip()}"
    return [
        Finding(
            "counterfactual-journal",
            f"a counterfactual run was killed with its substitution still in the "
            f"tree ({where}), so that line may not be what git recorded. Repair "
            "with `bin/harness counterfactual`, which restores the pre-image "
            "before it reads the diff",
            COUNTERFACTUAL_JOURNAL,
        )
    ]


# The lock that guards the journal, in either of the two states it can hold.
#
# R4 chose the lock over suffixing the journal's two paths, and with it the other
# half of the sentence — "or to report that a run is in progress" — went unbuilt.
# `doctor` reports the journal a killed run leaves and said nothing about the
# lock around it, so a *held* lock (a run in progress, the next one waiting) read
# as nothing, and the silent takeover of a *stale* one — what a `kill -9` leaves,
# which the next run takes over without a word — passed unreported too. The lock
# is what the journal's one-writer assumption rests on, so a reader that cannot
# see it cannot tell "a run is in progress" from "a run died here".
#
# Neither state fails anything: the first is the mechanism working and the second
# is one the next run repairs by taking the lock. `doctor` reports and never
# fails, and these checks report by design — a check that fires wrongly in a push
# gate is worse than no check.
def _counterfactual_lock_left_behind(project: Project) -> list[Finding]:
    lock = project.root / COUNTERFACTUAL_LOCK
    if not lock.is_dir():
        return []
    try:
        pid = (lock / "pid").read_text(encoding="utf-8").strip()
    except OSError:
        pid = ""

    if pid and _pid_is_alive(pid):
        return [
            Finding(
                "counterfactual-lock",
                f"a counterfactual run is in progress, pid {pid} — another run "
                "waits for it and nothing is wrong. If it is not a "
                "counterfactual run, stop it or remove the lock",
                COUNTERFACTUAL_LOCK,
            )
        ]
    owner = f"pid {pid} " if pid else "no pid "
    return [
        Finding(
            "counterfactual-lock",
            f"a killed run left its lock ({owner}is gone), so a counterfactual "
            "run died here — the next run takes the lock over without a word. "
            "Nothing to repair",
            COUNTERFACTUAL_LOCK,
        )
    ]


def _pid_is_alive(pid: str) -> bool:
    """Whether a process with that pid is still running.

    `os.kill(pid, 0)` is the probe, and a permission error is a live process
    this one cannot signal — which is the honest answer for "is it running".
    A pid that is not a number is not a running process either.
    """
    import errno
    import os

    try:
        target = int(pid)
    except ValueError:
        return False
    try:
        os.kill(target, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError as exc:
        return getattr(exc, "errno", None) != errno.ESRCH
    return True


# The generated runtime judges a diff, and this one judged the wrong one.
#
# `bin/harness mutation` and `bin/harness counterfactual` scope themselves with
# `--git-diff-lines` and resolve the ref they diff against from the branch's
# upstream. Before 2026-09-27 they resolved `origin/HEAD`, which is `origin/main`
# in every project of this fleet, so a one-line edit was judged against the whole
# `major/harness` migration: `counterfactual` read "94 substitutable changed
# line(s), 12 executed" for a diff that touched one line, and the two plugins'
# pre-push cost 130 s and 421 s mostly for it.
#
# A project whose generated runtime still carries that default judges the branch
# rather than the push, and nothing else in the project says so: `sync --check`
# lives in the generator checkout, and `git diff` cannot say which of two refs a
# script means. Read rather than resolved, deliberately — this compares the file
# against the decision and does not ask git anything.
def _diff_base_comes_from_the_branch_upstream(project: Project) -> list[Finding]:
    runtime = project.root / RUNTIME
    if not runtime.is_file():
        return []
    try:
        text = runtime.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    if "HARNESS_MUTATION_BASE:-origin/HEAD" not in text:
        return []
    return [
        Finding(
            "diff-base",
            "`bin/harness` here still resolves the diff base from `origin/HEAD`, "
            "which is `origin/main`, so `mutation` and `counterfactual` judge the "
            "whole branch rather than the commits a push would send. The runtime "
            "resolves the branch's upstream now — regenerate this file with "
            "`harness sync` from the generator checkout (DESIGN.md section 5)",
            RUNTIME,
        )
    ]


def _git(project: Project, *args: str, stdin: str | None = None) -> str:
    """The output of a git command in the project, or "" when git cannot run.

    `""` is the answer for "no git" as well as for "nothing to report": a check
    that fires when it cannot read is a check that cries wolf, and these earn
    their place by being trusted first.
    """
    import subprocess

    try:
        result = subprocess.run(
            ["git", "-C", str(project.root), *args],
            capture_output=True,
            text=True,
            input=stdin,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout


# The classes whose whole content the harness owns, so the manifest's `sha256`
# is the hash of the file itself and a disagreement means the file is not what
# `sync` wrote. `seed` is the project's after its first write; `merge`, `lines`
# and `block` files are half the project's, and their manifest entry hashes the
# part the template contributed — comparing those to the file on disk would
# report every project that made a decision, which is a check that cries wolf.
#
# `owned` is where the expensive instance lives: `bin/harness` is a gate's own
# runtime, and a copy left behind by an older round, hand-edited or half-written
# runs a different gate than the one the round describes.
_MANIFEST_WHOLE_FILE_CLASSES = ("owned", "mirror")

# The manifest `sync` writes into every project, and the only thing that knows
# which generated files a project has and what they hashed to when they were
# written.
MANIFEST = ".harness/manifest.json"


def _generated_files_match_the_manifest(project: Project) -> list[Finding]:
    """Every file the harness owns in a project, against the manifest's hashes."""
    return generated_files_disagree_with_the_manifest(project.root)


def generated_files_disagree_with_the_manifest(root: Path) -> list[Finding]:
    """Every file the harness owns under `root`, against the hash the manifest recorded.

    `sync` records a `sha256` per generated file in the target's own
    `.harness/manifest.json`, and nothing *in the project* compared the two:
    `sync --check` does, and it lives in the generator checkout. So a project
    whose `bin/harness` was hand-edited, half-written, or left behind by an
    older round reported nothing — and the `diff-base` check reads one string
    out of that file rather than its identity, so a runtime from two rounds ago
    is invisible unless it happens to carry the string that check names.

    `root` rather than a `Project`, because the site root has a manifest too and
    is not a project: `load_projects` reads `wp-content/`, so the one target
    whose files a session loads first was the one the walk never reached. Asked
    the other way round, it is the same question the drift pass asks — disk
    against the *record* rather than disk against the template — and it is the
    record the generator has when the sources are not at hand.

    Measured before writing it, so the claim is the one that holds: a hand-edit
    to `../.reasonix/skills/fleet/SKILL.md` was *already* reported, by name, as
    `site root: .reasonix/skills/fleet/SKILL.md is drift` (`sync --check`'s
    pass, which `doctor` runs). This is not a new class of defect. What was
    missing is the half that reads the manifest, which is what the site root
    shares with a project and nothing had compared.

    Reported rather than failing, like every check here, and silent without a
    manifest: a target nobody has synced has nothing to compare.
    """
    manifest = root / MANIFEST
    if not manifest.is_file():
        return []
    data = _read_json(manifest)
    if data is None:
        return [
            Finding(
                "generated-file",
                "does not parse, so no generated file here can be compared "
                "against what it records",
                MANIFEST,
            )
        ]
    files = data.get("files")
    if not isinstance(files, dict):
        return []

    differed: list[str] = []
    missing: list[str] = []
    for relative in sorted(files):
        entry = files[relative]
        if not isinstance(entry, dict):
            continue
        if entry.get("class") not in _MANIFEST_WHOLE_FILE_CLASSES:
            continue
        recorded = entry.get("sha256")
        if not isinstance(recorded, str) or not recorded:
            continue
        try:
            actual = sha256((root / relative).read_bytes())
        except OSError:
            missing.append(relative)
            continue
        if actual != recorded:
            differed.append(relative)

    if not differed and not missing:
        return []

    groups: list[str] = []
    if differed:
        groups.append(f"{len(differed)} differ from it ({_named(differed)})")
    if missing:
        groups.append(f"{len(missing)} are not on disk ({_named(missing)})")
    return [
        Finding(
            "generated-file",
            f"{' and '.join(groups)} — the file the harness owns is not the one "
            "this manifest records, so a gate in this project may be running "
            "something no round describes. Regenerate it with `harness sync` "
            "from the generator checkout",
            (differed or missing)[0],
        )
    ]


def _named(paths: list[str]) -> str:
    """`a`, `b` and N more — enough to start, bounded so the line stays readable."""
    shown = ", ".join(paths[:3])
    if len(paths) > 3:
        shown += f" and {len(paths) - 3} more"
    return shown


# A file in version control that the repository's own ignore rules exclude.
#
# Ten of the thirteen projects carried `.reasonix/` — twelve files each — while
# their own `.gitignore` excluded it. The mirror is local by nature: it is
# regenerated from the canonical `.agents/skills/` copy on every sync, and the
# rule that says so was written by the projects rather than by the harness.
#
# Nothing else could notice, which is why it lasted. `git status` says nothing —
# a tracked file that is ignored is still tracked. `sync --check` is satisfied,
# because the files on disk are current. And the next sync rewrites them either
# way. It is the defect this module exists for, one file further out: the same
# declaration in two places, `.gitignore` saying local and the index saying
# committed, with nothing comparing them.
#
# `--no-index` is load-bearing: without it git answers "no" for every tracked
# file, which is the one question being asked.
def _tracked_files_the_ignore_rules_exclude(project: Project) -> list[Finding]:
    tracked = [
        path for path in _git(project, "ls-files", "-z").split("\0") if path
    ]
    if not tracked:
        return []
    excluded = _git(
        project,
        "check-ignore",
        "--no-index",
        "-z",
        "--stdin",
        stdin="".join(f"{path}\0" for path in tracked),
    )
    paths = sorted(path for path in excluded.split("\0") if path)
    if not paths:
        return []
    shown = ", ".join(paths[:3])
    if len(paths) > 3:
        shown += f" and {len(paths) - 3} more"
    return [
        Finding(
            "tracked-but-ignored",
            f"{len(paths)} file(s) are in version control and excluded by this "
            f"repository's own `.gitignore` ({shown}) — a local mirror is local, "
            "so untrack them with `git rm --cached` and let `harness sync` write "
            "them again on disk",
            paths[0],
        )
    ]


# --- 19 · a WordPress shim that answers more eagerly than Core --------------
#
# The oracle problem, in the one file the harness never looked at. `sources/
# skills/test-author/SKILL.md` already carries the rule — "a stub for a
# WordPress function must answer, the way core does, the input shapes the code
# under test guards against" — and nothing read a project's bootstrap to see
# whether it holds.
#
# Measured while sweeping `updatronix-pro`: seven survivors sat on
# `is_object( $t ) && isset( $t->last_checked )` guards and the three-fold
# conjunction that follows, and the suite could not see them, because the shim
# writes `last_checked` unconditionally where Core returns early on a recent
# one. Making the check visible needed the transient seeded in the legacy single
# slot the keyed store does not hold — work a report would have named.
#
# What is asked is the shape, not the semantics: the body mentions
# `last_checked` and **every** mention is a write. A shim that reads it first —
# `isset( $current->last_checked )`, `time() - $current->last_checked < …` — is
# a shim that answers the guard, and is not reported.
#
# The read may sit in a helper the body calls, one hop away in the same file,
# which is how `updatronix-pro` answers it: three shims call
# `updatronix_test_update_is_recent( '<key>' )`, one guard for three. That shape
# was measured as a false positive of the first version of this check — it
# reported three shims that read `last_checked` — and a check that fires on
# correct code is worse than no check. One hop, same file, called from the body:
# a chain of two is not followed, and would be reported.
_WORDPRESS_SHIMS = ("wp_update_plugins", "wp_update_themes", "wp_version_check")
_BOOTSTRAP = "tests/bootstrap.php"
_SHIM_WRITE = re.compile(r"last_checked\s*=")
_CALLED_NAME = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*\(")


def _shim_body(text: str, name: str) -> str:
    """The body of `function name(...)`, up to the closing brace in column 0."""
    match = re.search(rf"function\s+{name}\s*\([^)]*\)[^{{]*\{{", text)
    if not match:
        return ""
    rest = text[match.end():]
    end = re.search(r"^\}", rest, re.MULTILINE)
    return rest[: end.start()] if end else rest


def _a_called_function_reads_last_checked(text: str, body: str) -> bool:
    """Whether a function the body calls reads `last_checked` in this file."""
    for name in set(_CALLED_NAME.findall(body)):
        helper = _shim_body(text, name)
        if helper and "last_checked" in helper:
            return True
    return False


def _wordpress_shim_writes_last_checked_unconditionally(project: Project) -> list[Finding]:
    bootstrap = project.root / _BOOTSTRAP
    if not bootstrap.is_file():
        return []
    try:
        text = bootstrap.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    found: list[Finding] = []
    for name in _WORDPRESS_SHIMS:
        body = _shim_body(text, name)
        if not body:
            continue
        mentions = len(re.findall(r"last_checked", body))
        if not mentions or len(_SHIM_WRITE.findall(body)) != mentions:
            continue
        if _a_called_function_reads_last_checked(text, body):
            continue
        found.append(
            Finding(
                "wordpress-shim",
                f"{name}() writes `last_checked` and never reads it, so no test "
                "can see a branch that depends on a recent one — Core returns "
                "early on a fresh `last_checked` and this shim never does. A stub "
                "answers the input shapes the code under test guards against "
                "(.agents/skills/test-author/SKILL.md)",
                _BOOTSTRAP,
            )
        )
    return found


# --- 20 · a modifier that a placeholder hides --------------------------------
# `holdmywp-theme`'s `card--cta` stopped working at the harness adoption, and
# every gate was green: stylelint ran, the build ran, WPCS ran. The declaration
# was in one place and its *use* was expected in another, with nothing comparing
# them — this module's oldest defect, in a language none of its other checks
# reads.
#
# The migration had converted `.card` into `%card` for
# `scss/at-extend-no-missing-placeholder`, and rewrote the `@extend`s to match.
# A rule nested inside a placeholder is a placeholder too: `&--cta` in `%card`
# compiles to `%card--cta`, not `.card--cta`. Sass emits *nothing* for a
# placeholder no rule extends, so `.card--cta`, `--special`, `--widget`,
# `--no-tag` and `--meta` left the bundle — 173 classes before the refactor, 167
# after — and the site's pages wear them (`card--no-tag` alone on 85 published
# posts). The second half of the same edit dropped two `@extend .card--cta`
# calls, which is why the check reads extenders instead of the compiled CSS: an
# unused modifier placeholder is the signature of *both* halves.
#
# The nesting rule is the whole check. `&:hover`, `&.is-open`, `&::before`,
# `& > .child` and `& .child` keep the placeholder's compound, so extenders of
# `%card` do reach them and nothing is lost. Only a nested selector that starts
# with `&` followed by anything else — `&--cta`, `&_item`, `&live` — names a
# placeholder of its own.
_SCSS_SKIP_DIRS = frozenset(
    {
        ".git",
        ".cache",
        "build",
        "dist",
        "graft",
        "node_modules",
        "release",
        "test",
        "tests",
        "vendor",
    }
)

# A rule starting with `&` and one of these keeps the parent's compound.
_SCSS_KEEPS_THE_COMPOUND = ":.,[>+~ #%"

_SCSS_PLACEHOLDER_BLOCK = re.compile(r"(?:^|\n)[\t ]*(%[A-Za-z0-9_-]+)[\t ]*\{")
# One placeholder name, wherever a selector writes it. A selector *list* names
# as many placeholders as it holds, and Sass gives every one of them the same
# block: `%button-pink,\n%button-white { … }` compiles to nothing at all when
# nothing extends either. A reader that stops at the name on the brace's own
# line reads half of what Sass read.
_SCSS_PLACEHOLDER_NAME = re.compile(r"%[A-Za-z0-9_-]+")
_SCSS_EXTEND = re.compile(r"@extend\s+(%[A-Za-z0-9_-]+)")
_SCSS_EXTEND_BY_INTERPOLATION = re.compile(r"@extend\s+%[^\s;]*#\{")
_SCSS_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.S)
# `(?<!:)` so a `url(http://…)` in a value is not read as a comment.
_SCSS_LINE_COMMENT = re.compile(r"(?<!:)//[^\n]*")


def _scss_without_comments(text: str) -> str:
    """`.scss` with its comments removed, because braces in prose are not blocks."""
    return _SCSS_LINE_COMMENT.sub("", _SCSS_BLOCK_COMMENT.sub("", text))


def _scss_block(text: str, brace_at: int) -> str:
    """The body of the block whose opening brace is at `brace_at`."""
    depth, index = 1, brace_at + 1
    while index < len(text) and depth:
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
        index += 1
    return text[brace_at + 1 : index - 1]


def _scss_nested_selectors(body: str) -> list[str]:
    """Selector text of every rule nested directly in a block body.

    A nested **rule** ends the walk: inside `.child { &--x {} }` the `&` is
    `.child`, so the rule keeps the placeholder as an ancestor and an extender of
    the placeholder reaches it either way.

    A nested **at-rule** does not end it: an at-rule carries no selector of its
    own, and a `&` inside one still resolves against the placeholder, so
    `%card { @media (…) { &--cta {} } }` compiles to `%card--cta` — measured, it
    compiles to no rule at all under an extender of `%card`, the same loss as the
    direct nesting. `@include`, `@each`, `@if` and `@supports` carry their
    contents the same way.
    """
    selectors: list[str] = []
    index, buffer = 0, ""
    while index < len(body):
        char = body[index]
        if char == "{":
            head = buffer.strip()
            buffer = ""
            block = _scss_block(body, index)
            if head.startswith("@"):
                selectors.extend(_scss_nested_selectors(block))
            else:
                selectors.append(head)
            index += len(block) + 2
            continue
        if char in ";}":
            buffer = ""
        else:
            buffer += char
        index += 1
    return selectors


def _scss_selector_items(selector: str) -> list[str]:
    """One entry per complex selector in a comma-separated selector list.

    Split at the commas that separate selectors rather than at the ones inside
    `:is(:hover, :focus)` or `[attr="a,b"]`, which belong to the selector they
    sit in. Each item is judged on its own: `&--cta, &--special` nests two
    compounds and therefore names two placeholders, and a list whose *first*
    item keeps the compound (`&:hover, &--no-tag`) hides the rest from a reader
    that only looks at the front of the string.
    """
    items: list[str] = []
    depth, buffer = 0, ""
    for char in selector:
        if char in "([":
            depth += 1
            buffer += char
        elif char in ")]":
            depth = max(0, depth - 1)
            buffer += char
        elif char == "," and depth == 0:
            items.append(buffer.strip())
            buffer = ""
        else:
            buffer += char
    if buffer.strip():
        items.append(buffer.strip())
    return items


def _scss_placeholder_names(text: str, brace_at: int) -> tuple[str, ...]:
    """The placeholders the selector list ending at `brace_at` declares.

    Read back to the start of the list — the previous `;`, `{` or `}` — rather
    than off the line the brace happens to sit on, because a list of five
    placeholders puts the brace on the fifth line and only that one is visible
    from there.
    """
    start = max(0, max(text.rfind(char, 0, brace_at) for char in ";{}"))
    return tuple(_SCSS_PLACEHOLDER_NAME.findall(text[start:brace_at]))


def _scss_sources(root: Path) -> list[Path]:
    """Every `.scss` in the project, with the trees that hold no stylesheet skipped.

    Pruned while walking rather than filtered afterwards: `rglob` descends into
    `node_modules`, which is thousands of files per project and none of them is
    the project's own stylesheet.
    """
    found: list[Path] = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = sorted(
            name for name in subdirectories if name not in _SCSS_SKIP_DIRS
        )
        found.extend(
            Path(directory) / name for name in sorted(files) if name.endswith(".scss")
        )
    return found


def _placeholder_modifiers_have_an_extender(project: Project) -> list[Finding]:
    sources = _scss_sources(project.root)
    texts: dict[Path, str] = {}
    for path in sources:
        try:
            texts[path] = _scss_without_comments(
                path.read_text(encoding="utf-8", errors="replace")
            )
        except OSError:
            continue

    # `@extend %#{$name}` can reach a modifier no reader can name, so there is
    # nothing to compare against and this check says nothing.
    if any(_SCSS_EXTEND_BY_INTERPOLATION.search(text) for text in texts.values()):
        return []

    extended = {
        name for text in texts.values() for name in _SCSS_EXTEND.findall(text)
    }

    found: list[Finding] = []
    for path, text in texts.items():
        for match in _SCSS_PLACEHOLDER_BLOCK.finditer(text):
            brace_at = match.end() - 1
            placeholders = _scss_placeholder_names(text, brace_at) or (
                match.group(1),
            )
            for selector in _scss_nested_selectors(_scss_block(text, brace_at)):
                for item in _scss_selector_items(selector):
                    if not item.startswith("&"):
                        continue
                    suffix = item[1:].strip()
                    if not suffix or suffix[0] in _SCSS_KEEPS_THE_COMPOUND:
                        continue
                    for placeholder in placeholders:
                        modifier = placeholder + suffix.split()[0]
                        if modifier in extended:
                            continue
                        found.append(
                            Finding(
                                "placeholder-modifier",
                                f"`{placeholder}` nests `{item}`, which Sass "
                                f"compiles to `{modifier}` — a placeholder of its "
                                f"own, and no rule extends it, so none of its "
                                f"declarations reach the stylesheet. Extend it "
                                f"from the class that wears it, or move the rule "
                                f"out of `{placeholder}`",
                                path.relative_to(project.root).as_posix(),
                            )
                        )
    return found


# --- 21 · a reference to a script that no longer exists ---------------------
# `script-target` (11) reads one direction: a `package.json` script naming a
# `.config/` file the project does not have. This reads the other, and it is the
# one that reached a pipeline rather than a reader.
#
# `holdmywp-theme`'s `.github/workflows/build-release.yml` still called the
# deleted `zip-theme` script, on a `release: published` trigger. `merge` deletes
# the keys it supersedes (ADR 0019), so the script went; the workflow is not a
# file the harness owns, is in no manifest, and is read by GitHub rather than by
# anything in this fleet — so the key and its one consumer were never compared.
# The job spent 33 s of its 50 s on `npm ci` for 1,513 packages, failed with
# `Missing script`, and the release went out with no archive attached.
#
# The same shape sat in four themes' own prose: `workflow.md` and `README.md`
# above the generated block, describing seven scripts that had not existed since
# the migration. It is the residue ADR 0019 retired from `package.json`, one file
# further out, and it is the "a declaration and its use are two things" class of
# `docs/MANIFEST.md` section 5.
#
# The surfaces are the files that carry an *instruction*: prose, CI, shell, and
# the files with no suffix, which in this fleet are the generated runtime and the
# git hooks. Not `.php`, where the same command reaches the user through a
# translated string rather than through this project's instructions.
_INSTRUCTION_SUFFIXES = frozenset({".md", ".yml", ".yaml", ".sh"})
_INSTRUCTION_NAMES = frozenset({"package.json", "composer.json"})

# Pruned while walking, for the reason `_scss_sources` prunes: `node_modules` is
# tens of thousands of files per project and `vendor` ships READMEs of its own,
# and a finding in either is one nobody can act on.
_INSTRUCTION_SKIP_DIRS = frozenset(
    {
        ".git",
        ".cache",
        "artifacts",
        "build",
        "dist",
        "graft",
        "node_modules",
        "release",
        "test-results",
        "vendor",
    }
)

# `npm run <name>` and `npm run-script <name>`. The name is read the way
# `package.json` keys it, colons included: `test:all` is one name, not a prefix
# of one.
_NPM_RUN_REFERENCE = re.compile(r"\bnpm\s+run(?:-script)?\s+([A-Za-z0-9:_-]+)")


def _instruction_files(root: Path) -> list[Path]:
    """Every file in the project a reader or a runner takes as an instruction."""
    found: list[Path] = []
    for directory, subdirectories, files in os.walk(root):
        subdirectories[:] = sorted(
            name for name in subdirectories if name not in _INSTRUCTION_SKIP_DIRS
        )
        for name in sorted(files):
            path = Path(directory) / name
            if (
                name in _INSTRUCTION_NAMES
                or path.suffix in _INSTRUCTION_SUFFIXES
                or not path.suffix
            ):
                found.append(path)
    return found


def _references_name_scripts_that_exist(project: Project) -> list[Finding]:
    manifest = project.root / "package.json"
    if not manifest.is_file():
        return []
    data = _read_json(manifest)
    if data is None:
        return []
    scripts = data.get("scripts")
    if not isinstance(scripts, dict):
        return []

    found: list[Finding] = []
    seen: set[tuple[str, str]] = set()
    for path in _instruction_files(project.root):
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        relative = path.relative_to(project.root).as_posix()
        for number, line in enumerate(text.splitlines(), 1):
            for name in _NPM_RUN_REFERENCE.findall(line):
                if name in scripts or (relative, name) in seen:
                    continue
                seen.add((relative, name))
                found.append(
                    Finding(
                        "script-reference",
                        f"line {number} tells a reader to run {name!r}, which "
                        "`package.json` does not declare. `merge` deletes the "
                        "keys it supersedes, so a migration can remove a script "
                        "and leave every reference to it standing",
                        relative,
                    )
                )
    return found


# --- 22 · the code graph, and the rule that tells an agent to use it --------
# The harness does not write the graft rule. `graft init` owns the region
# between its own `<!-- graft:start -->` / `<!-- graft:end -->` markers, and
# rewriting it here would be a second writer inside a hand-written file — the
# thing the `block` class exists to avoid, one marker pair over (ADR 0027).
#
# What the harness can see is whether the region is there at all, and in this
# fleet it was not: eleven of fourteen projects had no rule, while the graph
# those eleven did not have answered every question with "no matching nodes —
# try different words" and exit 0. An agent reads the missing index as a bad
# question and goes back to whole-file reads, which is the cost the graph exists
# to remove. Nothing reported it either — `doctor` printed the index state and
# raised no finding — so the fleet looked healthy at two graphs in fourteen.
#
# The block's *text* is not judged. It is graft's own documentation, it is
# rewritten whenever graft's instructions change, and a check that held it to a
# sentence would fail on the next release. The invocation the harness supports
# — `bin/harness graft …`, which builds a missing index instead of answering
# empty — is stated in the harness's own block, which is generated and therefore
# already compared by `_generated_files_match_the_manifest`.
def _graft_rule_is_written_down(project: Project) -> list[Finding]:
    agents = project.root / "AGENTS.md"
    if not agents.is_file():
        return []
    text = agents.read_text(encoding="utf-8", errors="replace")
    if "<!-- graft:start -->" in text:
        return []
    return [
        Finding(
            "graft-block",
            "no graft rule in AGENTS.md — the file every agent reads first says "
            "nothing about the code graph, and `graft ask` without one answers "
            "an empty index as 'no matching nodes'",
            "AGENTS.md",
        )
    ]


# --- 23 · theme.json against the vendored trunk schema ----------------------
# The schema is the one mirror that is a spec rather than prose: fetched from
# schemas.wp.org, its sha256 pinned in `mirrors/manifests/theme-json-schema.json`,
# and validated against by `harness/themejson.py`. Two halves carry the gate:
# the project's own `$schema` property gives a standalone editor live validation
# upstream, and this check gives the generator's push the same answer offline.
#
# The validator is a deliberate *subset* of JSON Schema draft-07: it implements
# the keywords the theme.json schema uses and refuses to load the schema at all
# if upstream ever adopts a keyword it does not implement — an upstream
# revision must fail a generator commit, not quietly validate less of the
# document. That refusal, not this check, is the mechanism that keeps the
# subset honest; this check only reports what the validator says about the
# project's own bytes.
#
# A theme.json that does not parse is one finding, not a traceback: `doctor`
# walks the whole fleet and none of it may bring the walk down.
def _theme_json_matches_the_schema(project: Project) -> list[Finding]:
    path = project.root / "theme.json"
    if not path.is_file():
        return []
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return [
            Finding(
                "theme-json-matches-schema",
                f"theme.json does not parse: {exc}",
                "theme.json",
            )
        ]
    errors = themejson.validate_theme_json(document)
    return [
        Finding(
            "theme-json-matches-schema",
            f"theme.json disagrees with the trunk schema: {error}",
            "theme.json",
        )
        for error in errors[:5]
    ]


# --- 24 · the inline budget of the block stylesheets ------------------------
# A stylesheet registered with `wp_enqueue_block_style()` and a `path` is
# *inlined* by core when it is small, and a page's head carries the sum of the
# sheets the blocks it rendered asked for. The design holds that sum near
# 40 KB — not because crossing it breaks anything, but because past it the
# page pays real bytes on every view and core's own fallback (external files,
# one request each) is the better trade.
#
# That is why this check reports and never gates: over budget is a *decision*
# (split the sheet, drop the block, accept the requests), not a defect in a
# declaration. It counts the source files, not the `.min.css` artifacts, so it
# is stable under `SCRIPT_DEBUG` and never depends on a build having run. The
# static sum is every sheet in `assets/blocks/` — the honest upper bound of
# what one template shape can pull in, without pretending the generator knows
# which blocks a page rendered.
def _block_stylesheet_inline_budget(project: Project) -> list[Finding]:
    blocks = project.root / "assets/blocks"
    if not blocks.is_dir():
        return []
    sheets = [sheet for sheet in sorted(blocks.glob("*.css")) if not sheet.name.endswith(".min.css")]
    total = sum(sheet.stat().st_size for sheet in sheets)
    budget = 40 * 1024
    if total <= budget:
        return []
    return [
        Finding(
            "inline-budget",
            f"{len(sheets)} block stylesheet(s) sum to {total} bytes against the "
            f"~{budget}-byte page budget — core serves them as external files "
            "past it, which is the designed fallback, not a defect",
            "assets/blocks",
        )
    ]


# The checks that read the toolchain the floor installs, which
# `docs/TOOLCHAIN.md` lists under "What the checks do with this".
#
# Named here rather than counted in the document, because the document counted
# them by hand and the count had drifted: it said "Eight of its twelve checks"
# while the module ran fourteen and this tuple nine. Its list was missing
# `php-floor` for the same reason — a check added to the module and not to the
# sentence that counts the module.
FLOOR_CHECKS = (
    _phpstan_level_at_or_above_the_floor,
    _package_json_version_is_a_string,
    _lock_records_the_manifest,
    _legacy_toolchain_beside_the_wordpress_one,
    _phpstan_config_carries_the_floor,
    _phpcs_ruleset_carries_the_floor,
    _scripts_name_files_that_exist,
    _front_end_toolchain_agrees_with_the_scripts,
    _php_floor_declaration_agrees,
)


# Every check, in order, and in one place.
#
# `inspect()` walks this, and so does the test that reads the count out of the
# docstring above: a check added without updating that sentence is a failing
# test, not a number that drifts away from the code it describes.
CHECKS = (
    _phpunit_suite_without_tests,
    _composer_name_matches_slug,
    _package_json_version_is_a_string,
    _text_domain_matches_its_use,
    _lock_records_the_manifest,
    _tests_directory_without_a_config,
    _phpstan_level_at_or_above_the_floor,
    _legacy_toolchain_beside_the_wordpress_one,
    _phpstan_config_carries_the_floor,
    _phpcs_ruleset_carries_the_floor,
    _scripts_name_files_that_exist,
    _front_end_toolchain_agrees_with_the_scripts,
    _php_floor_declaration_agrees,
    _counterfactual_journal_left_behind,
    _diff_base_comes_from_the_branch_upstream,
    _tracked_files_the_ignore_rules_exclude,
    _generated_files_match_the_manifest,
    _counterfactual_lock_left_behind,
    _wordpress_shim_writes_last_checked_unconditionally,
    _placeholder_modifiers_have_an_extender,
    _references_name_scripts_that_exist,
    _graft_rule_is_written_down,
    _theme_json_matches_the_schema,
    _block_stylesheet_inline_budget,
)


# Which checks the fleet's own gate runs, and which only report — C5.
#
# `doctor` reports all twenty-four and fails on none of them, deliberately: a check
# that fires wrongly in front of thirteen repositories costs more than it
# catches. But nothing *ran* those checks either -- `doctor` was typed by hand,
# the generator's `pre-commit` ran a suite that cannot see a project at all, and
# that is what A1's twenty-one findings cost. The generator's suite now runs the
# gates below over every project in the registry (`tests/test_fleet_state.py`),
# so a declaration that disagrees with reality is a failing commit rather than a
# line nobody read.
#
# Three are not gates, in two families. Two report a *moment* rather than
# a state -- a killed run's substitution still in the tree, a run in progress, a
# lock the next run takes over without a word. Each is repaired by the next
# `counterfactual` run, and neither is a defect in a file, so a gate over them
# would fail a fleet that is doing the right thing. The third, the inline
# budget, reports an *advisory ceiling*: crossing it triggers core's designed
# fallback -- external requests instead of inlined bytes -- and whether to
# accept that trade is an owner's decision, not a push's verdict.
#
# `wordpress-shim` was the third and is a gate now. C3 asked for the report and
# said "do not fail the project's push", because a gate over it would ask the
# generator to rewrite a project's oracle. Measured after that round: the fleet
# had exactly three such findings, all `updatronix-pro`'s, and that project's
# three shims read `last_checked` first now -- so the gate covers it and a
# regression goes red instead of being reported. The decision, and the reason it
# changed, are in ADR 0021.
#
# The two tuples and `CHECKS` are read together: a check is one or the other, and
# `tests/test_fleet_state.py` asserts that rather than leaving the reader to
# infer it.
REPORT_CHECKS = (
    _counterfactual_journal_left_behind,
    _counterfactual_lock_left_behind,
    _block_stylesheet_inline_budget,
)

GATE_CHECKS = tuple(check for check in CHECKS if check not in REPORT_CHECKS)
