"""Declared sources: what the generator produces, and how it may touch it.

Declared in Python rather than a config format so that a missing template or a
typo in a scope is a test failure instead of a silent no-op at sync time.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from harness.project import Project

SOURCES_DIR = Path(__file__).resolve().parent.parent / "sources"

OWNED = "owned"
BLOCK = "block"
MERGE = "merge"
ADOPT = "adopt"

CLASSES = (OWNED, BLOCK, MERGE, ADOPT)

PLUGIN = "plugin"
THEME = "theme"
ALL = "all"


@dataclass(frozen=True)
class SourceFile:
    """One generated artifact.

    ``klass`` decides how the target is written (see DESIGN.md section 2).
    ``scope`` is the set of project kinds this applies to.
    """

    klass: str
    src: str
    dest: str
    scope: frozenset[str]
    mode: int | None = None
    condition: Callable[[Project], bool] | None = None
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
    SourceFile(
        klass=OWNED,
        src="common/runtime/bin__check-test-antipatterns.php",
        dest="bin/check-test-antipatterns.php",
        scope=_scopes(ALL),
        mode=0o644,
        note="tokenizer scan for assertions that cannot fail",
    ),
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
    # --- package scripts: merged, never replaced ------------------------------
    SourceFile(
        klass=MERGE,
        src="common/merge/composer.scripts.json",
        dest="composer.json",
        scope=_scopes(ALL),
        condition=lambda project: project.has_composer,
    ),
    SourceFile(
        klass=MERGE,
        src="common/merge/package.scripts.json",
        dest="package.json",
        scope=_scopes(ALL),
        condition=lambda project: project.has_package_json,
    ),
)


def by_class(klass: str) -> list[SourceFile]:
    return [source for source in SOURCES if source.klass == klass]


def for_project(project: Project) -> list[SourceFile]:
    return [source for source in SOURCES if source.applies_to(project)]
