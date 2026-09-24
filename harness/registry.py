"""Project discovery.

Per DESIGN.md section 0 / decision D3, ``_harness`` is the single authoritative
development checkout. The registry therefore reflects what is in it, and any
other checkout of the same repository is treated as a *replica* to be reported,
never silently written to.
"""

from __future__ import annotations

import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from harness.project import Project, ProjectError

DEFAULT_SITE = Path.home() / "_DDEV" / "_harness"
CONTENT_SUBDIRS = ("wp-content/plugins", "wp-content/themes")

# Third-party code that happens to live in the tree. Never synced.
IGNORED_DIRS = frozenset(
    {
        "index.php",
        "homey",
        "generatepress",
        "twentytwentyfour",
        "twentytwentyfive",
        "plugin-check",
        "query-monitor",
        "akismet",
        "hello.php",
    }
)


@dataclass(frozen=True)
class Replica:
    """Another checkout of a repository that is authoritative elsewhere."""

    path: Path
    remote: str
    commit: str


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


def authoritative_roots(site: Path = DEFAULT_SITE) -> list[Path]:
    """Git repositories that the owner develops in, sorted for stable output."""
    roots: list[Path] = []
    for relative in CONTENT_SUBDIRS:
        parent = site / relative
        if not parent.is_dir():
            continue
        for child in sorted(parent.iterdir()):
            if not child.is_dir() or child.name in IGNORED_DIRS:
                continue
            if (child / ".git").exists():
                roots.append(child)
    return roots


def load_projects(site: Path = DEFAULT_SITE) -> tuple[list[Project], list[str]]:
    """Load every project under ``site``; return the projects and skipped paths."""
    projects: list[Project] = []
    skipped: list[str] = []
    for root in authoritative_roots(site):
        try:
            projects.append(Project.load(root))
        except ProjectError as exc:
            skipped.append(f"{root.name}: {exc}")
    return projects, skipped


def find_replicas(projects: list[Project], search_roots: list[Path]) -> dict[Path, list[Replica]]:
    """Map each authoritative project to its other checkouts on disk.

    Duplicated checkouts are a real hazard: writing a generated file into one of
    them without the other makes the second silently stale. Detection is by
    ``origin`` URL, not by directory name.
    """
    by_remote: dict[str, Path] = {
        project.remote: project.root for project in projects if project.remote
    }
    replicas: dict[Path, list[Replica]] = defaultdict(list)

    for search_root in search_roots:
        if not search_root.is_dir():
            continue
        for git_dir in search_root.glob("**/.git"):
            worktree = git_dir.parent
            remote = _git(worktree, "remote", "get-url", "origin")
            if not remote or remote not in by_remote:
                continue
            if worktree.resolve() == by_remote[remote]:
                continue
            replicas[by_remote[remote]].append(
                Replica(
                    path=worktree,
                    remote=remote,
                    commit=_git(worktree, "rev-parse", "--short", "HEAD") or "",
                )
            )

    return dict(replicas)


def default_search_roots() -> list[Path]:
    """Where replicas are looked for: the DDEV fleet and the LocalWP era."""
    roots: list[Path] = []
    ddev = Path.home() / "_DDEV"
    if ddev.is_dir():
        roots.extend(sorted(p for p in ddev.iterdir() if p.is_dir() and p.name != "_harness"))
    local_sites = Path.home() / "Local Sites"
    if local_sites.is_dir():
        roots.append(local_sites)
    return roots
