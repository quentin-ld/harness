"""Rollout stages, encoded and enforced.

DESIGN.md section 10 fixes the order in which projects adopt the harness. The
reason is not aesthetic: applying the generator fleet-wide before the first
projects are green is how a fleet ends up with a fifth maturity tier instead of
an aligned one.

That rule used to be prose, and prose lost — the first `harness sync` with no
arguments touched all thirteen projects. It is a list now, read from
``rollout.toml``, and the generator refuses to run ahead of it without an
explicit ``--all``.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ROLLOUT_FILE = Path(__file__).resolve().parent.parent / "rollout.toml"


class RolloutError(Exception):
    """Raised when the rollout file cannot be read or does not make sense."""


@dataclass(frozen=True)
class Rollout:
    current: int
    stages: dict[int, tuple[str, ...]]
    # Slug -> the checkout a *named* run must use. A bare `sync` still writes
    # the site root; this table only redirects an explicit `--project`, which
    # is the deliberate act that names the repository the owner pushes.
    checkouts: dict[str, Path] = field(default_factory=dict)

    @property
    def adopted(self) -> tuple[str, ...]:
        """Slugs allowed to be synced right now: every stage up to `current`."""
        slugs: list[str] = []
        for stage in sorted(self.stages):
            if stage <= self.current:
                slugs.extend(self.stages[stage])
        return tuple(slugs)

    @property
    def pending(self) -> tuple[str, ...]:
        """Slugs planned for a later stage."""
        slugs: list[str] = []
        for stage in sorted(self.stages):
            if stage > self.current:
                slugs.extend(self.stages[stage])
        return tuple(slugs)

    def covers(self, slug: str) -> bool:
        if slug in self.pending:
            return False
        # A project nobody scheduled is not blocked: new work should not need a
        # rollout edit before it can use the harness. Only deliberate deferral
        # stops a sync.
        return True

    def stage_of(self, slug: str) -> int | None:
        for stage, slugs in sorted(self.stages.items()):
            if slug in slugs:
                return stage
        return None


def load(path: Path = ROLLOUT_FILE) -> Rollout:
    if not path.is_file():
        raise RolloutError(f"missing rollout file: {path}")
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, OSError) as exc:
        raise RolloutError(f"{path}: {exc}") from exc

    current = data.get("current")
    if not isinstance(current, int):
        raise RolloutError(f"{path}: 'current' must be an integer")

    stages: dict[int, tuple[str, ...]] = {}
    for key, slugs in (data.get("stages") or {}).items():
        if not isinstance(slugs, list) or not all(isinstance(s, str) for s in slugs):
            raise RolloutError(f"{path}: stage {key} must be a list of slugs")
        stages[int(key)] = tuple(slugs)

    if stages and current not in stages and any(s < current for s in stages):
        raise RolloutError(f"{path}: 'current' = {current} names no stage")

    known = {slug for slugs in stages.values() for slug in slugs}
    checkouts: dict[str, Path] = {}
    raw_checkouts = data.get("checkouts") or {}
    if not isinstance(raw_checkouts, dict):
        raise RolloutError(f"{path}: 'checkouts' must be a table of slug = path")
    for slug, value in raw_checkouts.items():
        if not isinstance(value, str) or not value.strip():
            raise RolloutError(f"{path}: checkout for `{slug}` must be a non-empty path")
        target = Path(value).expanduser()
        if not target.is_absolute():
            raise RolloutError(f"{path}: checkout for `{slug}` must be absolute")
        if slug not in known:
            raise RolloutError(
                f"{path}: checkout for `{slug}`, which no stage names"
            )
        checkouts[slug] = target

    return Rollout(current=current, stages=stages, checkouts=checkouts)
