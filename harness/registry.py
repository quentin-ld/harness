"""Project discovery.

Per DESIGN.md section 0, ``_harness`` is the single authoritative
development checkout. The registry therefore reflects what is in it, and any
other checkout of the same repository is treated as a *replica* to be reported,
never silently written to.
"""

from __future__ import annotations

import functools
import json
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


# Memoised for the same reason as `project._git`: this copy answers the same two
# questions about the same directories, and the replica scan and the discovery
# that precedes it run in one process. A failure is cached as `None` too.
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


def resolve_checkouts(
    projects: list[Project], checkouts: dict[str, Path]
) -> list[Project]:
    """Replace the site-root copy of a named project with its real checkout.

    `checkouts` is the explicit table from ``rollout.toml``, and it is applied
    only to a run that names its projects: a bare `sync` still writes the
    site-root copy the generator is answerable for. Naming a project is the
    deliberate act, and it must name the repository the owner pushes -- the
    first scoped sync on this machine reported on the site-root fixture while
    the hook that mattered was copied by hand into another checkout.

    A declared path that is missing, is not a project, or is a different slug
    is an error. Falling back to the site-root copy would make the wrong
    checkout look like the right one, which is the defect this closes.
    """
    if not checkouts:
        return list(projects)

    resolved: list[Project] = []
    for project in projects:
        target = checkouts.get(project.slug)
        if target is None:
            resolved.append(project)
            continue
        try:
            checkout = Project.load(target)
        except ProjectError as exc:
            raise ProjectError(
                f"{project.slug}: declared checkout {target} cannot be read: {exc}"
            ) from exc
        if checkout.slug != project.slug:
            raise ProjectError(
                f"{project.slug}: declared checkout {target} is `{checkout.slug}`, "
                f"not `{project.slug}`"
            )
        resolved.append(checkout)
    return resolved


# The replica scan's `path -> origin` map, kept between runs.
#
# `doctor` walks every site under `~/_DDEV` for `.git` directories and asks each
# one for its `origin`, which is one `git` process per candidate. The answer for
# a checkout does not change until the checkout does, so it is kept here.
#
# **What this saves is the `remote get-url` calls, and nothing else.** The walk
# is the work the register priced at ~16 s, and the key below names each
# checkout's `HEAD`, so the `rev-parse` still happens for every candidate — the
# cache removes one `origin` lookup for each candidate that is *not* a replica,
# which is every candidate on a machine with no second checkouts.
#
# `.cache/` beside the package, and gitignored: it is this machine's state about
# this machine's filesystem, not something to commit or to ship to a project.
CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache"
REPLICA_CACHE = CACHE_DIR / "replica-origins.json"


def _read_replica_cache() -> dict:
    try:
        data = json.loads(REPLICA_CACHE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_replica_cache(key: dict[str, str], origins: dict[str, str]) -> None:
    """Best-effort: a cache that cannot be written is a slow run, not a failure."""
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        REPLICA_CACHE.write_text(
            json.dumps({"key": key, "origins": origins}, indent=1, sort_keys=True),
            encoding="utf-8",
        )
    except OSError:
        return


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

    # The walk itself, and the key: the set of checkouts found under every root
    # **and each one's HEAD**.
    #
    # The set alone is the wrong key — a clone created *below* a root changes no
    # cached `HEAD` anywhere, so a set-only key would suppress exactly the
    # `DIVERGED` case this scan exists to report. "root + HEAD" is no better: a
    # replica that moves keeps its root and its set membership, and the report
    # would name the commit it used to be at.
    # A scan is a snapshot, and the walk below reads every checkout's HEAD.
    #
    # `_git` carries a process-wide memo (it exists so one command does not
    # spawn `git` for the same fact twice), and without this the second scan in
    # a process would read the HEADs the *first* one read — so the key would not
    # move, the cached origins would be reused, and the report would name the
    # commit a replica used to be at. That is the stale-commit defect this key
    # exists to close, made by the cache in front of it. `find_replicas` runs
    # once per command, so clearing costs nothing.
    _git.cache_clear()

    candidates: list[Path] = []
    heads: dict[str, str] = {}
    for search_root in search_roots:
        if not search_root.is_dir():
            continue
        for git_dir in search_root.glob("**/.git"):
            worktree = git_dir.parent
            candidates.append(worktree)
            heads[str(worktree)] = _git(worktree, "rev-parse", "--short", "HEAD") or ""

    cached = _read_replica_cache()
    origins: dict[str, str] = cached.get("origins", {}) if cached.get("key") == heads else {}

    for worktree in candidates:
        path = str(worktree)
        if path not in origins:
            origins[path] = _git(worktree, "remote", "get-url", "origin") or ""
        remote = origins[path]
        if not remote or remote not in by_remote:
            continue
        if worktree.resolve() == by_remote[remote]:
            continue
        replicas[by_remote[remote]].append(
            Replica(path=worktree, remote=remote, commit=heads.get(path, ""))
        )

    # Only what the walk found is kept, so a checkout that has gone stops being
    # remembered and the file cannot grow without bound.
    _write_replica_cache(heads, {path: origins[path] for path in heads})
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


# What the generator is to a second checkout of a project's repository.
#
# The rule is DESIGN.md section 0: the generator writes the checkout under the
# site root, and every other copy of the same repository on this machine is a
# *replica* -- read, reported, never written. What the report was missing was not
# the rule but the conclusion, line by line: a reader could not tell a stale copy
# to delete from a site awaiting an adoption from a repository the fleet was
# never told about. The stage is what answers it, and `rollout.toml` is where the
# stages are written down -- so this is stated here, in the one place both the
# report and its test read, and it takes the stage rather than loading the
# rollout so that "not in the rollout" is a value it can be handed.
def replica_standing(slug: str, stage: int | None) -> str:
    """Whether the generator owns a copy of `slug`'s repository at a replica."""
    if stage is None:
        return (
            f"the generator owns no copy here: `{slug}` is not in the rollout, so "
            "this repository has never been declared part of the fleet and the "
            "copy is only observed"
        )
    return (
        "the generator owns no copy here: it writes the checkout under the site "
        f"root, and `{slug}` is stage {stage} of the rollout, so this is a second "
        "checkout of a project it does own"
    )
