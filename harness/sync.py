"""Sync engine.

Writes generated artifacts into projects without ever destroying hand-written
work, and records what it owns so drift can be detected later.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from harness import HARNESS_VERSION
from harness import render as R
from harness.project import Project
from harness.sources import BLOCK, MERGE, OWNED, SOURCES_DIR, SourceFile, for_project

MANIFEST_REL = Path(".harness/manifest.json")

CREATED = "created"
UPDATED = "updated"
UNCHANGED = "unchanged"
DRIFT = "drift"
ERROR = "error"


class SyncError(Exception):
    """Raised when a write would leave the project root or corrupt a file."""


@dataclass
class Action:
    dest: str
    klass: str
    status: str
    detail: str = ""

    def __str__(self) -> str:
        marker = {
            CREATED: "+",
            UPDATED: "~",
            UNCHANGED: "=",
            DRIFT: "!",
            ERROR: "x",
        }.get(self.status, "?")
        text = f"  {marker} {self.dest} [{self.klass}] {self.status}"
        return f"{text}  ({self.detail})" if self.detail else text


@dataclass
class SyncResult:
    project: Project
    actions: list[Action]
    manifest_path: Path | None = None

    @property
    def changed(self) -> list[Action]:
        return [a for a in self.actions if a.status in (CREATED, UPDATED)]

    @property
    def problems(self) -> list[Action]:
        return [a for a in self.actions if a.status in (DRIFT, ERROR)]

    @property
    def ok(self) -> bool:
        return not self.problems


def sha256(data: bytes | str) -> str:
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _resolve_within(root: Path, relative: str) -> Path:
    """Resolve ``relative`` under ``root``, refusing any escape."""
    candidate = (root / relative).resolve()
    root_resolved = root.resolve()
    if candidate != root_resolved and root_resolved not in candidate.parents:
        raise SyncError(f"target escapes the project root: {relative}")
    return candidate


def _read(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8")


def _write(path: Path, content: str, mode: int | None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if mode is not None:
        path.chmod(mode)


def _load_manifest(root: Path) -> dict[str, Any]:
    path = root / MANIFEST_REL
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _dump_manifest(root: Path, manifest: dict[str, Any]) -> Path:
    path = root / MANIFEST_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def sync_project(
    project: Project,
    *,
    apply: bool = True,
    only: Iterable[str] | None = None,
) -> SyncResult:
    """Render every applicable source into ``project``.

    With ``apply=False`` nothing is written and the result describes what would
    change, which is what the ``--check`` mode of the CLI reports.
    """
    facts = project.facts(HARNESS_VERSION)
    manifest = _load_manifest(project.root)
    files: dict[str, Any] = dict(manifest.get("files") or {})
    actions: list[Action] = []

    selected = set(only) if only else None

    for source in for_project(project):
        if selected is not None and source.dest not in selected:
            continue
        actions.append(_apply_source(project, source, facts, files, apply=apply))

    if apply:
        manifest.update(
            {
                "harness_version": HARNESS_VERSION,
                "slug": project.slug,
                "kind": project.kind,
                "text_domain": project.text_domain,
                "remote": project.remote,
                "commit": project.commit,
                "files": files,
            }
        )
        manifest_path = _dump_manifest(project.root, manifest)
    else:
        manifest_path = None

    return SyncResult(project=project, actions=actions, manifest_path=manifest_path)


def _template_text(source: SourceFile) -> str:
    path = SOURCES_DIR / source.src
    if not path.is_file():
        raise SyncError(f"missing template: {source.src}")
    return path.read_text(encoding="utf-8")


def _apply_source(
    project: Project,
    source: SourceFile,
    facts: dict[str, str],
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    target = _resolve_within(project.root, source.dest)
    try:
        rendered = R.render_tokens(_template_text(source), facts)
    except (R.RenderError, SyncError) as exc:
        return Action(source.dest, source.klass, ERROR, str(exc))

    existing = _read(target)

    if source.klass == OWNED:
        return _apply_owned(target, source, rendered, existing, files, apply=apply)
    if source.klass == BLOCK:
        return _apply_block(target, source, rendered, existing, files, apply=apply)
    if source.klass == MERGE:
        return _apply_merge(target, source, rendered, existing, files, apply=apply)

    return Action(source.dest, source.klass, ERROR, f"unknown class {source.klass}")


def _apply_owned(
    target: Path,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """Whole file is ours. A hand edit is overwritten, by contract.

    The report distinguishes "the template changed" from "someone edited the
    generated file", because only the second one is worth asking about.
    """
    if existing == rendered:
        files[source.dest] = {"class": OWNED, "sha256": sha256(rendered)}
        return Action(source.dest, OWNED, UNCHANGED)

    previous = (files.get(source.dest) or {}).get("sha256")
    hand_edited = bool(existing) and previous is not None and previous != sha256(existing)

    status = UPDATED if existing else CREATED
    detail = "hand-edited copy replaced" if hand_edited else ""
    files[source.dest] = {"class": OWNED, "sha256": sha256(rendered)}
    if apply:
        _write(target, rendered, source.mode)
    return Action(source.dest, OWNED, status, detail)


def _apply_block(
    target: Path,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """Only the marked region is ours; the rest of the file is hand-written."""
    if not existing and not apply:
        files[source.dest] = {"class": BLOCK, "sha256": sha256(rendered)}
        return Action(source.dest, BLOCK, CREATED, "file would be created")

    try:
        updated = R.replace_block(existing, rendered)
    except R.RenderError as exc:
        return Action(source.dest, BLOCK, ERROR, str(exc))

    if updated == existing:
        files[source.dest] = {"class": BLOCK, "sha256": sha256(rendered)}
        return Action(source.dest, BLOCK, UNCHANGED)

    status = UPDATED if existing else CREATED
    files[source.dest] = {"class": BLOCK, "sha256": sha256(rendered)}
    if apply:
        _write(target, updated, None)
    return Action(source.dest, BLOCK, status)


def _apply_merge(
    target: Path,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """A declared set of keys is ours; every other key is untouched."""
    if not existing.strip():
        return Action(source.dest, MERGE, ERROR, "target file does not exist")

    try:
        patch = json.loads(rendered)
    except json.JSONDecodeError as exc:
        return Action(source.dest, MERGE, ERROR, f"template is not JSON: {exc}")

    if not isinstance(patch, dict):
        return Action(source.dest, MERGE, ERROR, "template must be a JSON object")

    if R.json_contains(existing, patch):
        files[source.dest] = {"class": MERGE, "sha256": sha256(rendered)}
        return Action(source.dest, MERGE, UNCHANGED)

    try:
        updated = R.merge_json(existing, patch)
    except R.RenderError as exc:
        return Action(source.dest, MERGE, ERROR, str(exc))

    files[source.dest] = {"class": MERGE, "sha256": sha256(rendered)}
    if apply:
        _write(target, updated, None)
    return Action(source.dest, MERGE, UPDATED, f"keys: {', '.join(sorted(patch))}")


def check_drift(project: Project) -> SyncResult:
    """Re-render without writing and compare against what is on disk."""
    result = sync_project(project, apply=False)
    manifest = _load_manifest(project.root)
    recorded = manifest.get("files") or {}

    for action in result.actions:
        if action.status == UNCHANGED:
            continue
        entry = recorded.get(action.dest)
        if entry and entry.get("class") == action.klass:
            action.status = DRIFT

    return result
