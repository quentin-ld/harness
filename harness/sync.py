"""Sync engine.

Writes generated artifacts into projects without ever destroying hand-written
work, and records what it owns so drift can be detected later.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from harness import HARNESS_VERSION
from harness import render as R
from harness.project import Project
from harness.skilldoc import SkillDocError
from harness.sources import (
    BLOCK,
    LINES,
    MERGE,
    MIRROR,
    OWNED,
    SEED,
    SKILL_FILENAME,
    SOURCES_DIR,
    SourceFile,
    for_project,
    prepare_skill,
    skill_of,
)

MANIFEST_REL = Path(".harness/manifest.json")

CREATED = "created"
UPDATED = "updated"
UNCHANGED = "unchanged"
DRIFT = "drift"
ERROR = "error"
# A stale generated file the prune path removed (or would remove, in --check).
# It counts as a change, not as a problem: `--check --prune` is drift, and the
# CLI's exit 3 is the signal that something is out of date.
PRUNED = "pruned"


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
            PRUNED: "-",
        }.get(self.status, "?")
        text = f"  {marker} {self.dest} [{self.klass}] {self.status}"
        return f"{text}  ({self.detail})" if self.detail else text


@dataclass
class SyncResult:
    root: Path
    label: str
    actions: list[Action]
    manifest_path: Path | None = None

    @property
    def changed(self) -> list[Action]:
        return [a for a in self.actions if a.status in (CREATED, UPDATED, PRUNED)]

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
    """Write a generated file whole, or not at all.

    `write_text` truncates in place, and another process may be reading the file
    this one replaces: a push runs a project's `bin/harness`, a sync rewrites it,
    and the reader gets a partial file. Observed while working on the second gate
    round — `bin/harness: ligne 2884: erreur de syntaxe` from a pre-push whose
    sync was a second ahead of it, on a file that parsed before and after.

    A temporary beside the target and `os.replace`, which is atomic within a
    filesystem, is the fix: the reader sees the old file or the new one, and the
    writes that matter most are the ones a gate is about to execute.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.sync-tmp")
    temporary.write_text(content, encoding="utf-8")
    if mode is not None:
        temporary.chmod(mode)
    os.replace(temporary, path)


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
    # Through `_write`, so the manifest is replaced whole too: `doctor` and
    # `inspect.py` read it, and half of a manifest reads as drift.
    path = root / MANIFEST_REL
    _write(
        path,
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        None,
    )
    return path


# The classes a prune may delete from. `owned` and `mirror` are the two whose
# whole file belongs to the harness; `block`, `merge`, `lines` and `seed`
# contain or are the project's work, and deleting one is how a prune destroys
# somebody's file.
PRUNABLE_CLASSES = (OWNED, MIRROR)


def prune_decision(root: Path, dest: str, entry: dict[str, Any]) -> tuple[bool, str]:
    """Whether a stale manifest entry may be deleted, and why when it may not.

    The licence to delete is the entry itself: the harness wrote the file, the
    class says the whole file is its own, and the recorded hash says nobody has
    edited it since. Every other case is a refusal with a sentence a reader can
    act on, because a prune that guesses is a prune that loses work.
    """
    klass = entry.get("class")
    if klass not in PRUNABLE_CLASSES:
        return False, f"class {klass!r} is not owned by the harness"
    recorded = entry.get("sha256")
    if not isinstance(recorded, str) or not recorded:
        return False, "the manifest records no hash"
    try:
        path = _resolve_within(root, dest)
    except SyncError as exc:
        return False, str(exc)
    if not path.is_file():
        # The mirror was removed by hand, or by an earlier prune that could not
        # finish. There is nothing left to delete, and the entry is the only
        # thing keeping the record alive, so it may go.
        return True, "the file is already absent"
    if sha256(path.read_bytes()) != recorded:
        return False, "the file was edited after the manifest was written"
    return True, "unchanged since the manifest"


def _prune_empty_dirs(path: Path, root: Path) -> None:
    """Remove the empty directories a pruned file leaves, never the first one.

    A pruned file at ``<dir>/<name>/SKILL.md`` leaves two directories once the
    file is gone. The first segment (``<dir>/``) survives: it is a top-level
    directory the project may use for something else, and a prune that walks up
    into it would eventually remove a directory it never created.
    """
    parts = path.relative_to(root).parts
    for depth in range(len(parts) - 1, 1, -1):
        try:
            root.joinpath(*parts[:depth]).rmdir()
        except OSError:
            break


def sync_project(
    project: Project,
    *,
    apply: bool = True,
    only: Iterable[str] | None = None,
    prune: bool = False,
) -> SyncResult:
    """Render every applicable source into ``project``.

    With ``apply=False`` nothing is written and the result describes what would
    change, which is what the ``--check`` mode of the CLI reports.
    """
    return sync_root(
        project.root,
        label=f"{project.root.name} ({project.kind}, {project.text_domain})",
        facts=project.facts(HARNESS_VERSION),
        sources=for_project(project),
        meta={
            "slug": project.slug,
            "kind": project.kind,
            "text_domain": project.text_domain,
            "remote": project.remote,
            "commit": project.commit,
        },
        apply=apply,
        only=only,
        prune=prune,
    )


def sync_root(
    root: Path,
    *,
    label: str,
    facts: dict[str, str],
    sources: list[SourceFile],
    meta: dict[str, Any],
    apply: bool = True,
    only: Iterable[str] | None = None,
    prune: bool = False,
) -> SyncResult:
    """Render a set of sources into a root.

    Shared by projects and by the site root. The site root is not a WordPress
    plugin or theme, but it is where the agent's workspace actually points, so
    it needs the same guarantees.
    """
    manifest = _load_manifest(root)
    files: dict[str, Any] = dict(manifest.get("files") or {})
    actions: list[Action] = []
    written: dict[str, str] = {}

    selected = set(only) if only else None

    if selected is not None:
        # A scoped run is how a rollout names the files it may touch. A name
        # no source declares is a typo, and a typo that writes nothing must
        # not read as a successful rollout: fail closed before touching a
        # file, so a bad `--only` cannot leave half the fleet regenerated.
        declared = {source.dest for source in sources}
        unknown = sorted(selected - declared)
        if unknown:
            return SyncResult(
                root=root,
                label=label,
                actions=[
                    Action(dest, "only", ERROR, "no source declares this destination")
                    for dest in unknown
                ],
            )

    for source in sources:
        if selected is not None and source.dest not in selected:
            continue
        actions.append(
            _apply_source(root, source, facts, files, apply=apply, written=written)
        )

    # A destination the harness used to manage and no longer does.
    #
    # The manifest is carried forward entry by entry, so a source that is
    # removed leaves its record behind: `.config/zip.js` and
    # `.config/webpack.config.js` were both still listed in all seven projects
    # long after the files were gone. It is only a record, so nothing broke --
    # but the manifest is what `sync --check` and drift detection read, and a
    # stale entry describes a file that cannot drift.
    #
    # Pruning is skipped for a filtered run. `only=` is how the hooks sync one
    # destination at a time, and a partial view of the sources must not be
    # mistaken for the whole set. Conditions are ignored on purpose: a source
    # that is skipped today because the project lacks its precondition is still
    # a source, and its entry has to survive until the precondition is met.
    stale: dict[str, dict[str, Any]] = {}
    pruned: set[str] = set()
    if selected is None:
        live = {source.dest for source in sources}
        # Captured with their class and hash before the loop drops them: the
        # prune path decides from exactly those two fields, and once the entry
        # is gone nothing on disk says the file was ever generated.
        stale = {dest: files[dest] for dest in files if dest not in live}
        if prune:
            for dest, entry in sorted(stale.items()):
                klass = str(entry.get("class") or MERGE)
                allowed, reason = prune_decision(root, dest, entry)
                if not allowed:
                    # Keep the entry: the file is still there, and the record is
                    # the only thing left that says the harness wrote it.
                    actions.append(Action(dest, klass, ERROR, f"not pruned: {reason}"))
                    continue
                if apply:
                    path = _resolve_within(root, dest)
                    if path.exists() or path.is_symlink():
                        try:
                            path.unlink()
                        except OSError as exc:
                            actions.append(
                                Action(dest, klass, ERROR, f"not pruned: {exc}")
                            )
                            continue
                        _prune_empty_dirs(path, root)
                    actions.append(Action(dest, klass, PRUNED, reason))
                else:
                    actions.append(
                        Action(dest, klass, PRUNED, f"would be pruned — {reason}")
                    )
                pruned.add(dest)
        for dest in sorted(stale):
            if prune and dest not in pruned:
                continue
            del files[dest]
            if not prune:
                actions.append(Action(dest, MERGE, UPDATED, "manifest entry pruned"))

    if apply:
        manifest.update(
            {
                "harness_version": HARNESS_VERSION,
                "files": files,
                **meta,
            }
        )
        manifest_path = _dump_manifest(root, manifest)
    else:
        manifest_path = None

    return SyncResult(root=root, label=label, actions=actions, manifest_path=manifest_path)


def _template_text(source: SourceFile) -> str:
    """Raw text of a template under ``sources/``."""
    path = SOURCES_DIR / source.src
    if not path.is_file():
        raise SyncError(f"missing template: {source.src}")
    return path.read_text(encoding="utf-8")


def _source_text(source: SourceFile, root: Path, written: dict[str, str]) -> str:
    """Raw text of the source file, wherever the declaration puts it.

    ``written`` holds what this run has already produced, keyed by destination.
    A mirror whose canonical file is itself generated is read from there rather
    than from disk, which removes the ordering dependency entirely: without it,
    a newly declared fleet skill made its own mirror fail, and in ``--check``
    mode it failed permanently because nothing is ever written.
    """
    if source.from_project:
        if source.src in written:
            return written[source.src]
        path = _resolve_within(root, source.src)
        if not path.is_file():
            raise SyncError(f"missing project file: {source.src}")
        return path.read_text(encoding="utf-8")
    return _template_text(source)


def _apply_source(
    root: Path,
    source: SourceFile,
    facts: dict[str, str],
    files: dict[str, Any],
    *,
    apply: bool,
    written: dict[str, str],
) -> Action:
    target = _resolve_within(root, source.dest)

    try:
        raw = _source_text(source, root, written)
    except SyncError as exc:
        return Action(source.dest, source.klass, ERROR, str(exc))

    existing = _read(target)

    if source.klass == MIRROR:
        return _apply_mirror(target, source, raw, facts, existing, files, apply=apply)

    # A merge template is parsed as JSON the moment it is rendered, so its
    # facts travel escaped: a build command's shell quotes are JSON source to
    # a raw render and a value to an escaped one (render.render_tokens_json).
    try:
        if source.klass == MERGE:
            rendered = R.render_tokens_json(raw, facts)
        else:
            rendered = R.render_tokens(raw, facts)
    except R.RenderError as exc:
        return Action(source.dest, source.klass, ERROR, str(exc))

    # Recorded before writing, so a later mirror can read it even in --check.
    written[source.dest] = raw

    if source.klass == OWNED:
        return _apply_owned(target, source, rendered, existing, files, apply=apply)
    if source.klass == BLOCK:
        return _apply_block(target, source, rendered, existing, files, apply=apply)
    if source.klass == MERGE:
        return _apply_merge(target, source, rendered, existing, files, apply=apply)
    if source.klass == LINES:
        return _apply_lines(target, source, rendered, existing, files, apply=apply)
    if source.klass == SEED:
        return _apply_seed(target, source, rendered, existing, files, apply=apply)

    return Action(source.dest, source.klass, ERROR, f"unknown class {source.klass}")


def _write_generated(
    target: Path,
    klass: str,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """Write a file whose whole content we own.

    The report distinguishes "the template changed" from "someone edited the
    generated file", because only the second one is worth asking about.
    """
    if existing == rendered:
        files[source.dest] = _manifest_entry(source, klass, rendered)
        return Action(source.dest, klass, UNCHANGED)

    previous = (files.get(source.dest) or {}).get("sha256")
    hand_edited = bool(existing) and previous is not None and previous != sha256(existing)

    status = UPDATED if existing else CREATED
    detail = "hand-edited copy replaced" if hand_edited else ""
    files[source.dest] = _manifest_entry(source, klass, rendered)
    if apply:
        _write(target, rendered, source.mode)
    return Action(source.dest, klass, status, detail)


def _manifest_entry(source: SourceFile, klass: str, rendered: str) -> dict[str, Any]:
    entry: dict[str, Any] = {"class": klass, "sha256": sha256(rendered)}
    if source.from_project:
        entry["from"] = source.src
    return entry


def _apply_owned(
    target: Path,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    return _write_generated(
        target, OWNED, source, rendered, existing, files, apply=apply
    )


def _apply_seed(
    target: Path,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """Write a file once, then hand it over to the project.

    The first sync creates it from the template. Every sync after that leaves
    it exactly as the project left it, and reports nothing — a project that
    disagrees with the seed has made a decision, not drifted. The report says
    so on the run that creates it, so the handover is visible rather than
    silent.
    """
    if existing:
        # Recorded so the manifest still explains where the file came from,
        # but never rewritten and never reported.
        files.setdefault(source.dest, _manifest_entry(source, SEED, existing))
        return Action(source.dest, SEED, UNCHANGED, "seeded once, now project-owned")

    files[source.dest] = _manifest_entry(source, SEED, rendered)
    if apply:
        _write(target, rendered, source.mode)
    return Action(source.dest, SEED, CREATED, "yours from now on")


def _apply_mirror(
    target: Path,
    source: SourceFile,
    raw: str,
    facts: dict[str, str],
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """Regenerate a project file from another file in the same project.

    This is the mirror transform, and the filename decides which of its two
    halves applies. A skill document is a near-identity, which is why it is
    validated instead of trusted: a skill whose frontmatter disagrees with its
    folder is loaded under the wrong name and nobody notices until the agent
    invokes the wrong playbook. A reference beside it has no frontmatter and is
    not loaded as a skill — the skill's body opens it on demand — so there is
    nothing to validate and it is copied.
    """
    if Path(source.src).name != SKILL_FILENAME:
        return _write_generated(
            target, MIRROR, source, raw, existing, files, apply=apply
        )

    folder = skill_of(source.src)

    try:
        document = prepare_skill(raw, facts, folder)
    except R.RenderError as exc:
        return Action(source.dest, MIRROR, ERROR, f"token error: {exc}")
    except SkillDocError as exc:
        return Action(source.dest, MIRROR, ERROR, str(exc))

    errors = document.errors(folder=folder)
    if errors:
        return Action(source.dest, MIRROR, ERROR, "; ".join(p.message for p in errors))

    return _write_generated(
        target, MIRROR, source, document.render(), existing, files, apply=apply
    )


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
        if source.region:
            # A named region is placed by the document, never by the payload.
            # Where a requirements table belongs is a decision the generator
            # cannot make, so a document without the markers is reported rather
            # than guessed at: the markers go in once, by hand, from
            # `docs/README-CONTRACT.md`. Not an error, because the fleet is
            # mid-migration and a red `sync --check` is a gate people route
            # around.
            if R.find_region(existing, source.region) is None:
                files[source.dest] = {"class": BLOCK, "sha256": sha256(rendered)}
                return Action(
                    source.dest,
                    BLOCK,
                    UNCHANGED,
                    f"no '{source.region}' region for {source.src} — place its markers",
                )
            updated = R.replace_region(existing, source.region, rendered)
        else:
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
    """A declared set of keys is ours; every other key is untouched.

    A template may also declare keys to *delete* under the reserved
    ``x-harness`` key — a script the harness replaced survives a merge forever
    otherwise, which is how `tdf-theme` kept `build-js` and `zip-theme` pointing
    at `.config/*.js` files a migration had already deleted. The licence is
    narrow and lives in `render.split_harness_directives`.
    """
    if not existing.strip():
        return Action(source.dest, MERGE, ERROR, "target file does not exist")

    try:
        patch = json.loads(rendered)
    except json.JSONDecodeError as exc:
        return Action(source.dest, MERGE, ERROR, f"template is not JSON: {exc}")

    if not isinstance(patch, dict):
        return Action(source.dest, MERGE, ERROR, "template must be a JSON object")

    try:
        body, remove = R.split_harness_directives(patch)
        # Both halves are part of "is this file in sync": a project that has
        # every generated key and still carries a superseded one has drifted,
        # and `--check` has to say so rather than call it unchanged.
        outstanding = R.outstanding_removals(existing, remove)
        satisfied = R.json_contains(existing, body) and not outstanding
    except R.RenderError as exc:
        return Action(source.dest, MERGE, ERROR, str(exc))

    if satisfied:
        files[source.dest] = {"class": MERGE, "sha256": sha256(rendered)}
        return Action(source.dest, MERGE, UNCHANGED)

    try:
        stripped, deleted = R.remove_keys(existing, remove)
        updated = R.merge_json(stripped, body)
    except R.RenderError as exc:
        return Action(source.dest, MERGE, ERROR, str(exc))

    files[source.dest] = {"class": MERGE, "sha256": sha256(rendered)}
    detail = f"keys: {', '.join(sorted(body))}"
    if deleted:
        detail += f"; removed: {', '.join(deleted)}"
    if apply:
        _write(target, updated, None)
    return Action(source.dest, MERGE, UPDATED, detail)


def mark_drift(result: SyncResult, recorded: dict[str, Any]) -> SyncResult:
    """Turn 'would change' into 'drifted', but only for files we already own.

    A file the manifest has never seen is a first write, not drift. Calling it
    drift would make every new template look like a regression.
    """
    for action in result.actions:
        if action.status == UNCHANGED:
            continue
        entry = recorded.get(action.dest)
        if entry and entry.get("class") == action.klass:
            action.status = DRIFT
    return result


def _apply_lines(
    target: Path,
    source: SourceFile,
    rendered: str,
    existing: str,
    files: dict[str, Any],
    *,
    apply: bool,
) -> Action:
    """Ensure every declared line is present, and change nothing else.

    Line-based exclusion files have no comment syntax worth relying on and no
    structure to merge into, so the only safe operation is append-only. Nothing
    is removed and nothing is reordered: the file belongs to the project, and
    the generator is a guest in it.

    An absent file is an empty one, and appending to an empty file is creating
    it. Refusing to create made this source, and everything gated on it,
    unreachable for a project that had never had a `.distignore` — which is
    every theme, because the plugins are where the file first appeared. The
    conditions that worked around it were a deadlock rather than a policy: they
    required the file to exist before writing it.

    Comment lines in the template are skipped. They explain the rule to whoever
    reads `sources/`, and shipping seven lines of prose into every project's
    exclusion file is noise, not documentation.
    """
    wanted = [
        line.strip()
        for line in rendered.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    present = {line.strip() for line in existing.splitlines()}
    missing = [line for line in wanted if line not in present]

    files[source.dest] = {"class": LINES, "sha256": sha256(rendered)}
    if not missing:
        return Action(source.dest, LINES, UNCHANGED)

    created = not existing.strip()
    updated = (existing.rstrip("\n") + "\n" if existing.strip() else "")
    updated += "\n".join(missing) + "\n"
    if apply:
        _write(target, updated, None)
    detail = f"{len(missing)} line(s) appended"
    return Action(source.dest, LINES, CREATED if created else UPDATED, detail)


def check_drift(
    project: Project,
    *,
    prune: bool = False,
    only: Iterable[str] | None = None,
) -> SyncResult:
    """Re-render without writing and compare against what is on disk.

    `only` is threaded through exactly as the write path does, so a scoped
    `--check` previews the same destinations a scoped `sync` would write —
    and fails closed on a name no source declares, instead of silently
    checking the whole project and reporting "in sync".
    """
    result = sync_project(project, apply=False, prune=prune, only=only)
    return mark_drift(result, _load_manifest(project.root).get("files") or {})


def unmanaged_files(project: Project) -> list[str]:
    """Destinations the manifest records that no source declares any more.

    Read-only, and the counterpart of `prune_decision`: this is what `doctor`
    reports, so a file the harness stopped generating is visible without a
    destructive run.
    """
    files = _load_manifest(project.root).get("files") or {}
    live = {source.dest for source in for_project(project)}
    return sorted(dest for dest in files if dest not in live)
