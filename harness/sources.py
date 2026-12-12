"""Declared sources: what the generator produces, and how it may touch it.

Declared in Python rather than a config format so that a missing template or a
typo in a scope is a test failure instead of a silent no-op at sync time.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from harness import HARNESS_VERSION
from harness import render as R
from harness.project import Project
from harness.skilldoc import Problem, SkillDoc, SkillDocError

SOURCES_DIR = Path(__file__).resolve().parent.parent / "sources"

OWNED = "owned"
BLOCK = "block"
MERGE = "merge"
ADOPT = "adopt"
MIRROR = "mirror"
LINES = "lines"

# Written once, then the project's. Distinct from `adopt`, which is never
# written at all: a seeded file starts as the harness's suggestion and ends as
# the project's decision, so no sync after the first may touch it and no
# disagreement is drift.
SEED = "seed"

CLASSES = (OWNED, BLOCK, MERGE, ADOPT, MIRROR, LINES, SEED)
PLUGIN = "plugin"
THEME = "theme"
ALL = "all"

# Canonical skills live here, agent-agnostic and hand-written.
AGENTS_SKILLS_DIR = ".agents/skills"
SKILL_FILENAME = "SKILL.md"
# A skill may carry `references/**/*.md` beside its document. They are opened on
# demand by the body's pointer rather than inlined into the description, which is
# the part of a skill that is loaded on every turn (ADR 0030).
SKILL_REFERENCES_DIR = "references"
# Fleet skills: authored once in this repository, synced into every project.
FLEET_SKILLS_DIR = "skills"


@dataclass(frozen=True)
class SourceFile:
    """One generated artifact.

    ``klass`` decides how the target is written (see DESIGN.md section 2).
    ``scope`` is the set of project kinds this applies to.
    ``from_project`` means ``src`` is a path inside the project rather than a
    template under ``sources/``: the file is a mirror of something the project
    already owns.
    """

    klass: str
    src: str
    dest: str
    scope: frozenset[str]
    mode: int | None = None
    condition: Callable[[Project], bool] | None = None
    from_project: bool = False
    # The managed region's name, for a `block` source that shares its
    # destination with another one. `None` is the default unnamed region, which
    # is what every marker already committed in a project uses.
    region: str | None = None
    note: str = ""

    def applies_to(self, project: Project) -> bool:
        if ALL not in self.scope and project.kind not in self.scope:
            return False
        return self.condition is None or self.condition(project)


def _scopes(*kinds: str) -> frozenset[str]:
    return frozenset(kinds)


SOURCES: tuple[SourceFile, ...] = (
    # --- the runtime: the one file every developer actually calls -------------
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__harness",
        dest="bin/harness",
        scope=_scopes(ALL),
        mode=0o755,
        note="backend resolution + gate dispatch, bash, no dependencies",
    ),
    # Plugins only, and ADR 0009 is why. It was generated for every project at
    # stage 4 so a theme could have an integration suite — the reasoning is in
    # the comment that used to stand over `tests/bootstrap.php` below. A theme
    # carries no test layer now, so the installer that exists only to serve one
    # goes with it. Three plugins each carried a hand-written copy before this
    # existed, differing by one comment.
    SourceFile(
        klass=OWNED,
        src="common/runtime/install-wp-tests.sh",
        dest="bin/install-wp-tests.sh",
        scope=_scopes(PLUGIN),
        mode=0o755,
        note="the WordPress test library and a matching core (plugins only)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-prose-drift.php",
        dest="bin/check-prose-drift.php",
        scope=_scopes(ALL),
        note="comments that change while the code does not",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-test-antipatterns.php",
        dest="bin/check-test-antipatterns.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="tokenizer scan for assertions that cannot fail",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-user-docs.php",
        dest="bin/check-user-docs.php",
        scope=_scopes(ALL),
        note="the user guide's links, image alt text and heading hierarchy",
    ),
    # --- the block-theme gates (ADR 0041) ------------------------------------
    #
    # Scoped to `theme` and conditioned on `shape == "theme-block"`, the one
    # branch on shape the sources carry: a classic theme has no block markup to
    # scan, and a plugin has none either. Until the scaffolded theme exists no
    # project satisfies the condition, which is the parked case the
    # ships-somewhere guard exempts for a kind the fleet holds none of.
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-block-markup.php",
        dest="bin/check-block-markup.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="canonical block markup, scanned at commit and push",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-block-roundtrip.php",
        dest="bin/check-block-roundtrip.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="parse_blocks() -> serialize_blocks() drift, on demand, never a hook (ADR 0047)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__blocks-catalog.php",
        dest="bin/blocks-catalog.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="the live block registry as JSON, for agents and design-slice work (ADR 0053)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-block-validity.mjs",
        dest="bin/check-block-validity.mjs",
        scope=_scopes(ALL),
        mode=0o644,
        note="the editor's save() comparison via the installed site's own dist scripts under jsdom (ADR 0054)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__design-slice.php",
        dest="bin/design-slice.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="the mockup pre-cut: sections, effects, the correspondence table skeleton (ADR 0056)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__visual-check.mjs",
        dest="bin/visual-check.mjs",
        scope=_scopes(ALL),
        mode=0o644,
        note="screenshots against a baseline, two viewports, the host's own chromium (ADR 0056)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-page-weight.php",
        dest="bin/check-page-weight.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="rendered page weight: html, inline css against the 40 KB line, script count; a report (ADR 0057)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__cart-seed.php",
        dest="bin/cart-seed.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="the cart fixture: a seeded shopper account whose persistent cart the capture gates log in as, so cart routes render their documents (ADR 0071)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__layout-report.mjs",
        dest="bin/layout-report.mjs",
        scope=_scopes(THEME),
        condition=lambda project: project.shape == "theme-block",
        mode=0o644,
        note="gutters: theme.json layout vs .config/layout-targets.json vs the live render at 1440x900/390x844; host-side like visual (ADR 0062)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__render-blocks.php",
        dest="bin/render-blocks.php",
        scope=_scopes(THEME),
        condition=lambda project: project.shape == "theme-block",
        mode=0o644,
        note="in-memory render: parse_blocks -> do_blocks, the HTML a file produces with the site's real callbacks; a report, never a gate (ADR 0069)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__css-audit.php",
        dest="bin/css-audit.php",
        scope=_scopes(THEME),
        condition=lambda project: project.shape == "theme-block",
        mode=0o644,
        note="CSS arbitration audit: block-styles contract, one global sheet, no <style> in markup; violations exit 1 (ADR 0062)",
    ),
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-contrast.php",
        dest="bin/check-contrast.php",
        scope=_scopes(THEME),
        condition=lambda project: project.shape == "theme-block",
        mode=0o644,
        note="WCAG AA contrast per style variation; a report, never a failure",
    ),
    SourceFile(
        klass=OWNED,
        src="common/stylelint/stylelintrc.json",
        dest=".stylelintrc.json",
        scope=_scopes(THEME),
        condition=lambda project: project.shape == "theme-block",
        note="extends @wordpress/stylelint-config; lint-style reads it",
    ),
    SourceFile(
        klass=OWNED,
        src="common/stylelint/nesting.css",
        dest=".config/stylelint/nesting.css",
        scope=_scopes(THEME),
        condition=lambda project: project.shape == "theme-block",
        note="the committed native-nesting fixture the lint includes",
    ),
    # `.config/zip.js` stood here: a hand-written packager that existed only
    # because `wp dist-archive` was believed uninstallable. It was not — v3
    # needs WP-CLI 3.0 and v2.0.1 does not — so packaging went back to the
    # official command and the second exclusion mechanism went with it. See
    # `cmd_zip` in the runtime, which installs the command on demand.
    # --- the WordPress test stack: plugins only ------------------------------
    #
    # `tests/bootstrap.php` and `.config/phpunit.integration.xml.dist` stood
    # here. Stage 4 added them for themes, deliberately, and this is why:
    #
    #     A plugin's bootstrap requires its main file on `muplugins_loaded` and
    #     needs nothing from wp-content; a theme has to be switched to, which is
    #     a different file with a different job. Before these existed, a theme
    #     could not have tests at all: `setup` had no bootstrap to point PHPUnit
    #     at, and no suite for it to run.
    #
    # That was true, and it was the right answer to the question stage 4 was
    # asking -- can the harness onboard a theme at all? It could not, and these
    # two templates fixed the plumbing. It was the wrong answer to the question
    # the owner has since decided: does a theme earn a test layer? It does not,
    # and ADR 0009 records the reversal and why the plumbing argument does not
    # settle it. A theme carries no test layer: no generated scaffolds, no
    # anti-tautology gate, no E2E or JS suite.
    #
    # The three plugins' `tests/bootstrap.php` are hand-written project files.
    # The generator never wrote them and does not start.
    # --- git hooks: three stages, see DESIGN.md section 4 ---------------------

    SourceFile(
        klass=OWNED,
        src="common/hooks/pre-commit",
        dest=".githooks/pre-commit",
        scope=_scopes(ALL),
        mode=0o755,
    ),
    SourceFile(
        klass=OWNED,
        src="common/hooks/pre-push",
        dest=".githooks/pre-push",
        scope=_scopes(ALL),
        mode=0o755,
    ),
    SourceFile(
        klass=OWNED,
        src="common/hooks/pre-release",
        dest=".githooks/pre-release",
        scope=_scopes(ALL),
        mode=0o755,
    ),
    # --- agent instructions: managed region inside hand-written files ---------
    SourceFile(
        klass=BLOCK,
        src="common/blocks/AGENTS.harness.md",
        dest="AGENTS.md",
        scope=_scopes(ALL),
        note="harness contracts; the rest of AGENTS.md stays hand-written",
    ),
    SourceFile(
        klass=BLOCK,
        src="common/blocks/workflow.harness.md",
        dest="workflow.md",
        scope=_scopes(ALL),
        condition=lambda project: (project.root / "workflow.md").is_file(),
    ),
    # The README is the onboarding, and most of it is prose only the project can
    # write. Two sources on one file, in this order: a skeleton seeded once
    # where there is none, then the marked region the harness keeps current. A
    # seeded skeleton comes out complete because the block is applied second.
    SourceFile(
        klass=SEED,
        src="common/blocks/README.skeleton.md",
        dest="README.md",
        scope=_scopes(ALL),
        note="seeded once, then owned by the project",
    ),
    SourceFile(
        klass=BLOCK,
        src="common/blocks/README.harness.md",
        dest="README.md",
        scope=_scopes(ALL),
        note="development onboarding; the rest of the README stays hand-written",
    ),
    # The second region on the same destination, and the reason the block class
    # grew a name. Its facts come from the plugin/theme header, so the version,
    # the WordPress and PHP floors and the licence a README announces are the
    # ones the code carries. The project's own prose stays outside the markers.
    # A project that has no `compat` region yet is reported, never guessed at:
    # the markers are placed once, by hand, from `docs/README-CONTRACT.md`.
    SourceFile(
        klass=BLOCK,
        src="common/blocks/README.compat.md",
        dest="README.md",
        scope=_scopes(ALL),
        region="compat",
        note="requirements/version facts from the header; prose stays hand-written",
    ),
    # The licence and the WordPress.org readme are seeded once, then the
    # project's. The licence text is GPLv2 and identical across the fleet; the
    # readme's facts come from the header, so a new project starts aligned with
    # the same contract the README carries.
    SourceFile(
        klass=SEED,
        src="common/blocks/LICENSE.gpl2",
        dest="LICENSE",
        scope=_scopes(ALL),
        note="GPLv2; seeded once, then the project's",
    ),
    SourceFile(
        klass=SEED,
        src="common/blocks/readme-txt.skeleton.txt",
        dest="readme.txt",
        scope=_scopes(ALL),
        note="WordPress.org readme; seeded once, then the project's",
    ),
    # The user guide starts as a title and a TODO. Seeded once, so a project
    # that already wrote its guide is never touched.
    SourceFile(
        klass=SEED,
        src="common/seed/docs-user/index.md",
        dest="docs/user/index.md",
        scope=_scopes(ALL),
        note="the user guide starts here; seeded once, then the project's",
    ),
    SourceFile(
        klass=SEED,
        src="common/seed/docs-user/images.gitkeep",
        dest="docs/user/images/.gitkeep",
        scope=_scopes(ALL),
        note="keeps the screenshots directory",
    ),
    # --- package scripts: merged, never replaced ------------------------------
    #
    # One file per kind. The runtime makes a theme's test commands print a line
    # and exit 0 rather than fail (ADR 0009), so a theme's scripts that named
    # one would not break -- but a generated script is a statement that the
    # project has the thing it runs, and a theme does not. The two variants
    # differ only in the test keys.
    SourceFile(
        klass=MERGE,
        src="common/merge/composer.scripts.plugin.json",
        dest="composer.json",
        scope=_scopes(PLUGIN),
        condition=lambda project: project.has_composer,
    ),
    SourceFile(
        klass=MERGE,
        src="common/merge/composer.scripts.theme.json",
        dest="composer.json",
        scope=_scopes(THEME),
        condition=lambda project: project.has_composer,
    ),
    SourceFile(
        klass=MERGE,
        src="common/merge/package.scripts.plugin.json",
        dest="package.json",
        scope=_scopes(PLUGIN),
        condition=lambda project: project.has_package_json,
    ),
    SourceFile(
        klass=MERGE,
        src="common/merge/package.scripts.theme.json",
        dest="package.json",
        scope=_scopes(THEME),
        condition=lambda project: project.has_package_json,
    ),
    # Line-based exclusion lists: append what is missing, never remove or
    # reorder. The harness adds paths that must not ship, and `.distignore` is
    # the only list the packaging tools actually read.
    SourceFile(
        klass=LINES,
        src="common/lines/distignore.txt",
        dest=".distignore",
        scope=_scopes(ALL),
        note="the harness's own files must not reach a release archive",
    ),
    # The audit checklists the `qa`, `reviewer` and `security` skills grep by
    # category. It was hand-written in updatronix and referenced by all three
    # skills in every project -- so in Pro, zenpress and both themes those
    # references pointed at a file that did not exist. Generic WordPress, owned
    # here, identical everywhere.
    # The rules a third-party skill has to pass, and the record of what has been
    # distilled and rejected. They lived in skilldoc.py, where the person
    # deciding whether to promote a skill could not read them.
    SourceFile(
        klass=OWNED,
        src="common/docs/DISTILLATION.md",
        dest=".agents/docs/DISTILLATION.md",
        scope=_scopes(ALL),
        note="what came from skills.sh, and the rules for what may",
    ),
    SourceFile(
        klass=OWNED,
        src="common/docs/audit-checklists.md",
        dest=".agents/docs/audit-checklists.md",
        scope=_scopes(ALL),
        note="the checklists the audit skills grep by category",
    ),
    SourceFile(
        klass=LINES,
        src="common/lines/gitignore.txt",
        dest=".gitignore",
        scope=_scopes(ALL),
        note="the harness's local artifacts must not reach a commit",
    ),
    # --- mutation testing: the anti-tautology gate (DESIGN section 5) --------
    # Plugins only. The condition was `bool(project.phpunit_dir)` and the scope
    # is now `plugin` on top of it, because a theme no longer has a PHPUnit
    # directory for the condition to read (ADR 0009). Two guards rather than one
    # is deliberate: the scope states the decision, the condition still refuses
    # a plugin that has not laid out a suite yet.
    SourceFile(
        klass=OWNED,
        src="php/infection.json5",
        dest="infection.json5",
        scope=_scopes(PLUGIN),
        condition=lambda project: bool(project.phpunit_dir),
        note="owns the paths; the thresholds live in bin/harness mutation",
    ),
    # `.config/webpack.config.js` stood here, for the plugin that has more than
    # one bundle. It is gone: `wp-scripts build` takes more than one entry as
    # more than one positional argument, so the config was never needed for
    # that. The bundle list is derived in `project.detect_build_targets` and
    # rendered into `npm run build`, which is why the file can go.
    # --- PHP standards: one ruleset for every project (DESIGN section 6) -----
    # WordPress Coding Standards are not optional, and a project that never had
    # a phpcs.xml had no gate at all. Generated so the standard cannot drift
    # between projects; the paths are passed by the runtime.
    #
    # These three were `plugin`-only, and that was the last thing standing
    # between the harness and stage 4: a theme received the runtime, the hooks
    # and the skills, and none of the gates. A theme needs the standard, the
    # escape hatch and the infection config for the reasons a plugin does.
    SourceFile(
        klass=OWNED,
        src="php/config__phpcs.xml",
        dest=".config/phpcs.xml",
        scope=_scopes(ALL),
        note="the standard, not the paths: bin/harness derives those",
    ),
    # --- static analysis: the floor, generated --------------------------------
    # `.config/phpstan.neon` was the one toolchain file the harness did not
    # write, and thirteen hand-written copies drifted: three plugins at level 6
    # while four themes were at level 5, with nothing comparing them, and the
    # floor's strict rule packages installed everywhere and included nowhere.
    # Generated now, so the level and the includes change in one place (ADR 0018).
    SourceFile(
        klass=OWNED,
        src="php/phpstan.neon",
        dest=".config/phpstan.neon",
        scope=_scopes(ALL),
        note="the level and the includes, not the project's own parameters",
    ),
    # --- the escape hatch (class `seed`) -------------------------------------
    # A generated standard cannot anticipate every project's deliberate
    # conventions. This file is seeded once and then belongs to the project:
    # every sync after the first leaves it alone and reports nothing.
    # `.config/phpcs.xml` includes it, so a project adds an exception there
    # instead of fighting a file that gets overwritten.
    SourceFile(
        klass=SEED,
        src="php/phpcs-project.xml",
        dest=".config/phpcs-project.xml",
        scope=_scopes(ALL),
        note="seeded once, then owned by the project",
    ),
    # PHPStan's half of the same pair. The generated `.config/phpstan.neon`
    # includes this file, so a project's `ignoreErrors` and `scanFiles` live
    # where a sync cannot overwrite them -- which is what every project already
    # had, in the file the generator now owns.
    SourceFile(
        klass=SEED,
        src="php/phpstan-project.neon",
        dest=".config/phpstan-project.neon",
        scope=_scopes(ALL),
        note="seeded once, then owned by the project",
    ),
)


def by_class(klass: str) -> list[SourceFile]:
    return [source for source in SOURCES if source.klass == klass]


def skill_of(path: str) -> str:
    """The skill a `.agents/skills/…` path belongs to.

    Read from the declaration's third path segment, never from the file's parent
    directory. A reference sits in `references/`, so a parent-directory guess
    would name every one of them `references` (or `word-list`) and the mirrors
    would land in a folder that is not the skill.
    """
    return Path(path).parts[2]


def _fleet_file(name: str, relative: str) -> SourceFile:
    return SourceFile(
        klass=OWNED,
        src=f"{FLEET_SKILLS_DIR}/{name}/{relative}",
        dest=f"{AGENTS_SKILLS_DIR}/{name}/{relative}",
        scope=frozenset({ALL}),
        note="fleet skill: identical in every project, by contract",
    )


def fleet_skills() -> list[SourceFile]:
    """Skills authored in this repository and synced into every project.

    Ownership is `owned`, not a mirror: a fleet skill must be identical
    everywhere or it stops being a fleet skill. Project-specific skills stay hand-written in the project.

    A skill may carry `references/**/*.md` beside its document, and they are
    declared here too — the whole file list of one skill, document first, then
    its references sorted. Declaring them in the same list is what keeps the
    ordering guarantee in ``for_project`` true for them: the document is
    written first and its references follow, sorted.
    """
    root = SOURCES_DIR / FLEET_SKILLS_DIR
    if not root.is_dir():
        return []

    declared: list[SourceFile] = []
    for folder in sorted(root.iterdir()):
        if not folder.is_dir() or not (folder / SKILL_FILENAME).is_file():
            continue
        declared.append(_fleet_file(folder.name, SKILL_FILENAME))
        references = folder / SKILL_REFERENCES_DIR
        if not references.is_dir():
            continue
        declared.extend(
            _fleet_file(folder.name, path.relative_to(folder).as_posix())
            for path in sorted(references.rglob("*.md"))
        )
    return declared


def for_project(project: Project) -> list[SourceFile]:
    """Everything to write, in the order it must be written.

    Fleet skills come first so two syncs of the same input produce the same
    order, which is part of what makes the output byte-identical.
    """
    return fleet_skills() + [s for s in SOURCES if s.applies_to(project)]


def prepare_skill(raw: str, facts: dict[str, str], folder: str) -> SkillDoc:
    """Render, parse and validate one canonical skill document.

    Shared by the mirror class and by ``audit_skills`` so that what the sync
    refuses to write is the same thing the audit complains about.
    """
    return SkillDoc.parse(R.render_tokens(raw, facts), fallback_name=folder)


def audit_skills(project: Project) -> list[tuple[str, Problem]]:
    """Validate every canonical skill, without writing anything.

    The audit exists so that warnings are not decorative: a description with no
    trigger is a real problem (the agent cannot decide when to load the skill)
    but it is not a correctness bug, so it should be visible without blocking a
    sync.
    """
    skills_dir = project.root / AGENTS_SKILLS_DIR
    if not skills_dir.is_dir():
        return []

    facts = project.facts(HARNESS_VERSION)
    findings: list[tuple[str, Problem]] = []
    descriptions: dict[str, list[str]] = {}

    for folder in sorted(skills_dir.iterdir()):
        document = folder / SKILL_FILENAME
        if not folder.is_dir() or not document.is_file():
            continue
        label = f"{AGENTS_SKILLS_DIR}/{folder.name}"
        try:
            parsed = prepare_skill(
                document.read_text(encoding="utf-8"), facts, folder.name
            )
        except (R.RenderError, SkillDocError) as exc:
            findings.append((label, Problem("error", str(exc))))
            continue
        findings.extend((label, problem) for problem in parsed.problems(folder=folder.name))
        descriptions.setdefault(parsed.description.strip().lower(), []).append(folder.name)

    for shared in sorted(name for name, folders in descriptions.items() if len(folders) > 1):
        folders = descriptions[shared]
        problem = Problem(
            "warn",
            "identical description to " + ", ".join(sorted(folders))
            + "; the agent picks a skill by its description, so a shared one makes "
            "the choice ambiguous",
        )
        for folder in folders:
            findings.append((f"{AGENTS_SKILLS_DIR}/{folder}", problem))

    return findings
