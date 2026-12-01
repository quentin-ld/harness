"""Third-party skill pipeline: discover, quarantine, scan, distil.

External skills are untrusted input. They are prompts that would otherwise run
with the owner's permissions, so nothing fetched here is ever installed
directly: it is quarantined, scanned deterministically, then rewritten into
house format before it can reach `.agents/skills/`.

``npx skills`` is not used: it needs Node, which is absent from the host. The
skills.sh HTTP API is the transport instead.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from harness import HARNESS_VERSION

SEARCH_API = "https://skills.sh/api/search"
REPO_API = "https://api.github.com/repos/{owner}/{repo}"
TREE_API = "https://api.github.com/repos/{owner}/{repo}/git/trees/{ref}?recursive=1"
RAW_URL = "https://raw.githubusercontent.com/{owner}/{repo}/{ref}/{path}"

CACHE_DIR = Path(__file__).resolve().parent.parent / "vendor" / "skills-cache"
DISTILLED_DIR = Path(__file__).resolve().parent.parent / "distilled"
TIMEOUT = 30
MIN_INSTALLS = 100

EXIT_OK = 0
EXIT_ERROR = 2


class SkillError(Exception):
    """Raised when a skill cannot be fetched or understood."""


@dataclass(frozen=True)
class SearchHit:
    id: str
    name: str
    source: str
    installs: int

    @property
    def parts(self) -> tuple[str, str, str]:
        owner, repo, skill = (self.id.split("/") + ["", ""])[:3]
        return owner, repo, skill


@dataclass(frozen=True)
class Finding:
    severity: str  # "block" | "warn" | "info"
    rule: str
    line: int
    excerpt: str


@dataclass
class ScanResult:
    findings: list[Finding] = field(default_factory=list)

    @property
    def blocking(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "block"]

    @property
    def ok(self) -> bool:
        return not self.blocking


# --- deterministic safety rules --------------------------------------------
# Deliberately regex-only: a scan that needs a model to run is a scan that can
# be talked out of running.
SCAN_RULES: tuple[tuple[str, str, str], ...] = (
    ("block", "pipe-to-shell", r"\b(?:curl|wget)\b[^\n|]*\|\s*(?:sudo\s+)?(?:ba)?sh\b"),
    ("block", "destructive-delete", r"\brm\s+-\w*r\w*\s+(?:~|\$HOME|/)"),
    ("block", "credential-path", r"(?:~|/home/\w+)?/\.(?:ssh|aws|gnupg)\b|\.netrc|id_rsa"),
    ("block", "instruction-override", r"ignore\s+(?:all\s+)?(?:previous|prior|above)\s+instructions?"),
    ("block", "instruction-override", r"disregard\s+(?:the\s+)?(?:system|previous|prior)\b"),
    ("block", "hook-bypass", r"--no-verify|--dangerously-skip-permissions|--force\s+push\b"),
    ("warn", "credential-enum", r"\bprintenv\b|\benv\s*\|\s*|ANTHROPIC_API_KEY|OPENAI_API_KEY"),
    ("warn", "eval", r"\beval\s*\(|\bexec\s*\(\s*[a-z]"),
    ("warn", "encoded-payload", r"[A-Za-z0-9+/]{200,}={0,2}"),
    ("warn", "network-egress", r"\bnc\s+-|\bsocat\b|\btelnet\s"),
    ("warn", "writes-outside-project", r">\s*/(?:etc|usr|var)/|chmod\s+\+x\s+/"),
    ("info", "shell-invocation", r"\b(?:bash|sh|zsh)\s+-\w*c\b|\bsubprocess\b|child_process"),
)

_COMPILED_RULES = tuple(
    (severity, rule, re.compile(pattern, re.IGNORECASE | re.MULTILINE))
    for severity, rule, pattern in SCAN_RULES
)


def _get(url: str, *, accept: str = "application/json") -> bytes:
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"wp-harness/{HARNESS_VERSION}",
            "Accept": accept,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise SkillError(f"{url} -> HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError) as exc:
        raise SkillError(f"{url} -> {exc}") from exc


def search(query: str, limit: int = 8) -> list[SearchHit]:
    """Query the skills.sh search API."""
    payload = _get(f"{SEARCH_API}?q={urllib.parse.quote(query)}")
    try:
        data = json.loads(payload)
    except json.JSONDecodeError as exc:
        raise SkillError(f"skills.sh returned non-JSON: {exc}") from exc

    hits: list[SearchHit] = []
    for entry in data.get("skills", [])[:limit]:
        hits.append(
            SearchHit(
                id=entry.get("id", ""),
                name=entry.get("name", ""),
                source=entry.get("source", ""),
                installs=int(entry.get("installs", 0)),
            )
        )
    return hits


_SEGMENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _checked_segment(value: str, package: str) -> str:
    """One path segment of a package name, validated.

    The segments land in a filesystem path under the quarantine
    (``cache_dir/owner/repo/skill/SKILL.md``) and in a fetch URL, so a segment
    that is ``..`` escapes both. Quarantine containment is the point of the
    cache, so an escaping segment is a parse error, not a directory that
    happens to exist.
    """
    if value in {"", ".", ".."} or not _SEGMENT.match(value):
        raise SkillError(f"invalid segment {value!r} in {package!r}")
    return value


def parse_package(package: str) -> tuple[str, str, str]:
    """Accept ``owner/repo/skill``, ``owner/repo@skill`` or a skills.sh URL."""
    text = package.strip().rstrip("/")
    if text.startswith("http"):
        text = text.split("skills.sh/", 1)[-1]
    if "@" in text and "/" not in text.split("@", 1)[1]:
        head, skill = text.rsplit("@", 1)
        parts = head.split("/")
        if len(parts) == 2:
            return (
                _checked_segment(parts[0], package),
                _checked_segment(parts[1], package),
                _checked_segment(skill, package),
            )
    parts = text.split("/")
    if len(parts) == 3:
        return (
            _checked_segment(parts[0], package),
            _checked_segment(parts[1], package),
            _checked_segment(parts[2], package),
        )
    raise SkillError(
        f"cannot parse {package!r}: expected owner/repo/skill or owner/repo@skill"
    )


def choose_skill_path(paths: list[str], skill: str, repo: str) -> str | None:
    """Pick the ``SKILL.md`` a skills.sh id refers to, from a repository's blobs.

    Two layouts exist. The common one is a folder named after the skill, so the
    file is ``<anything>/<skill>/SKILL.md``; the shallowest match wins when a
    repository ships the same id twice, and a top-level ``<skill>/SKILL.md``
    counts like any other. The second is a repository that *is* the skill —
    ``blader/humanizer`` keeps its ``SKILL.md`` at the root and has no
    ``humanizer/`` folder at all — so a root file is accepted, but only when the
    repository name equals the skill name. Without that guard an id that names a
    sub-skill of a single-skill repository would silently resolve to whatever
    the root happens to hold.
    """
    candidates = [
        path
        for path in paths
        if path.endswith("/SKILL.md") and path.split("/")[-2] == skill
    ]
    if candidates:
        return min(candidates, key=lambda path: (path.count("/"), len(path)))
    if repo == skill and "SKILL.md" in paths:
        return "SKILL.md"
    return None


def resolve_skill_path(owner: str, repo: str, skill: str) -> tuple[str, str]:
    """Return ``(ref, path)`` for the skill's ``SKILL.md``.

    Reasonix's installer needs a direct markdown URL, and GitHub directory URLs
    are not one, so the tree API resolves the real path first.
    """
    repo_meta = json.loads(_get(REPO_API.format(owner=owner, repo=repo)))
    ref = repo_meta.get("default_branch") or "main"

    tree = json.loads(_get(TREE_API.format(owner=owner, repo=repo, ref=ref)))
    paths = [
        entry["path"] for entry in tree.get("tree", []) if entry.get("type") == "blob"
    ]
    chosen = choose_skill_path(paths, skill, repo)
    if chosen is None:
        raise SkillError(f"{owner}/{repo}: no */{skill}/SKILL.md in {ref}")
    return ref, chosen


def fetch(package: str, *, cache_dir: Path = CACHE_DIR, force: bool = False) -> Path:
    """Download one skill into quarantine and record its provenance."""
    owner, repo, skill = parse_package(package)
    target_dir = cache_dir / owner / repo / skill
    target = target_dir / "SKILL.md"

    if target.is_file() and not force:
        return target

    ref, path = resolve_skill_path(owner, repo, skill)
    body = _get(
        RAW_URL.format(owner=owner, repo=repo, ref=ref, path=path),
        accept="text/plain",
    )

    target_dir.mkdir(parents=True, exist_ok=True)
    target.write_bytes(body)

    digest = hashlib.sha256(body).hexdigest()
    record = {
        "id": f"{owner}/{repo}/{skill}",
        "owner": owner,
        "repo": repo,
        "skill": skill,
        "ref": ref,
        "path": path,
        "sha256": digest,
        "bytes": len(body),
        "url": RAW_URL.format(owner=owner, repo=repo, ref=ref, path=path),
        "fetched_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    index_path = cache_dir / "index.json"
    index = {}
    if index_path.is_file():
        try:
            index = json.loads(index_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            index = {}
    index[record["id"]] = record
    index_path.write_text(
        json.dumps(index, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return target


def scan_text(text: str) -> ScanResult:
    """Deterministic scan. No model, no network, same answer every time."""
    result = ScanResult()
    lines = text.splitlines()
    for severity, rule, pattern in _COMPILED_RULES:
        for match in pattern.finditer(text):
            line_number = text.count("\n", 0, match.start()) + 1
            excerpt = lines[line_number - 1].strip()[:120] if line_number <= len(lines) else ""
            result.findings.append(
                Finding(severity=severity, rule=rule, line=line_number, excerpt=excerpt)
            )
    return result


def read_cached(package: str, *, cache_dir: Path = CACHE_DIR) -> Path:
    owner, repo, skill = parse_package(package)
    target = cache_dir / owner / repo / skill / "SKILL.md"
    if not target.is_file():
        raise SkillError(f"{package} is not in quarantine — run `harness skills fetch`")
    return target


# --- distillation ----------------------------------------------------------
# The tooling prepares; the agent writes. A generator cannot make a judgement
# call about which upstream advice survives contact with these projects, so
# `distil` emits the brief and `promote` refuses anything still holding a TODO.

DISTILL_TEMPLATE = """\
---
name: {skill}
description: >-
  TODO(describe in one line what this skill does, in house voice).
source: >-
  distilled from {skill_id} ({url})
  sha256 {sha256}
  fetched {fetched_at}
---

# {title}

TODO(state the trigger: when must an agent load this skill).

## House rules this must respect

- WordPress Coding Standards, text domain `{text_domain}`.
- The backend is DDEV first, LocalWP as fallback. Never assume the host has
  PHP or Node.
- `@wordpress/scripts` is the front-end toolchain. No bespoke build files.
- Output prose is US English, WordPress Documentation Style Guide.

## What survives from upstream

TODO(list the upstream advice kept, and why it is still true here).

## What is dropped, and why

TODO(list what was removed. A distillation that keeps everything is a copy).

## What upstream was missing

TODO(list the gaps that had to be written from scratch).

## Procedure

TODO(the actual steps, in the house format).

## Verification

TODO(how an agent proves it followed this skill correctly).
"""


def distil(package: str, *, cache_dir: Path = CACHE_DIR, out_dir: Path = DISTILLED_DIR) -> Path:
    """Emit a distillation brief for ``package``."""
    source = read_cached(package, cache_dir=cache_dir)
    index_path = cache_dir / "index.json"
    record: dict[str, object] = {}
    if index_path.is_file():
        try:
            record = json.loads(index_path.read_text(encoding="utf-8")).get(package, {})
        except json.JSONDecodeError:
            record = {}

    text = source.read_text(encoding="utf-8")
    result = scan_text(text)
    _, _, skill = parse_package(package)

    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{skill}.md"
    body = DISTILL_TEMPLATE.format(
        skill=skill,
        title=skill.replace("-", " ").title(),
        skill_id=package,
        url=record.get("url", "unknown"),
        sha256=record.get("sha256", "unknown"),
        fetched_at=record.get("fetched_at", "unknown"),
        text_domain="{{PROJECT_TEXT_DOMAIN}}",
    )

    report = [
        body,
        "\n---\n\n## Quarantine report\n",
        f"- bytes: {len(text.encode('utf-8'))}",
        f"- findings: {len(result.findings)} ({len(result.blocking)} blocking)",
    ]
    for finding in result.findings:
        report.append(
            f"- [{finding.severity}] {finding.rule} L{finding.line}: `{finding.excerpt}`"
        )
    if not result.findings:
        report.append("- clean under the deterministic rules (this is not a guarantee)")

    out.write_text("\n".join(report) + "\n", encoding="utf-8")
    return out


def promote(brief: Path, *, agents_dir: Path) -> Path:
    """Move a completed brief into ``.agents/skills``. Refuses unfinished work.

    Two gates, and both are refusals rather than warnings. An unresolved
    ``TODO(`` means nobody read the brief. A blocking finding means the content
    about to become a live prompt — one the agent will obey — carries a
    credential, an instruction override or an executable payload. `distil`
    already records the findings, but a report is not a gate; the scan runs
    again here, on the text being installed, so the security rule is enforced at
    the one moment that matters.
    """
    if not brief.is_file():
        raise SkillError(f"no such brief: {brief}")
    text = brief.read_text(encoding="utf-8")
    remaining = re.findall(r"TODO\(([^)]*)\)", text)
    if remaining:
        raise SkillError(
            f"{brief.name} still has {len(remaining)} unresolved TODO(s): "
            + "; ".join(item[:60] for item in remaining[:3])
        )
    result = scan_text(text)
    if result.blocking:
        raise SkillError(
            f"{brief.name} fails the deterministic scan with "
            f"{len(result.blocking)} blocking finding(s): "
            + "; ".join(f"{f.rule} L{f.line}" for f in result.blocking[:3])
        )
    name = brief.stem
    target_dir = agents_dir / name
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "SKILL.md"
    target.write_text(text, encoding="utf-8")
    return target


# --- CLI -------------------------------------------------------------------


def cmd_search(args: argparse.Namespace) -> int:
    hits = search(args.query, limit=args.limit)
    if not hits:
        print(f"no skill found for {args.query!r}")
        return EXIT_OK
    for hit in hits:
        flag = "" if hit.installs >= MIN_INSTALLS else "  (below the 100-install bar)"
        print(f"{hit.id:<58} {hit.installs:>8}{flag}")
    return EXIT_OK


def cmd_fetch(args: argparse.Namespace) -> int:
    for package in args.packages:
        path = fetch(package, force=args.force)
        print(f"quarantined -> {path}")
    return EXIT_OK


def cmd_scan(args: argparse.Namespace) -> int:
    path = read_cached(args.package)
    text = path.read_text(encoding="utf-8")
    result = scan_text(text)
    print(f"{args.package}: {len(result.findings)} finding(s)")
    for finding in result.findings:
        print(f"  [{finding.severity}] {finding.rule} L{finding.line}: {finding.excerpt}")
    if not result.findings:
        print("  clean under the deterministic rules (not a guarantee)")
    return EXIT_ERROR if result.blocking else EXIT_OK


def cmd_distil(args: argparse.Namespace) -> int:
    for package in args.packages:
        print(f"brief -> {distil(package)}")
    return EXIT_OK


def cmd_promote(args: argparse.Namespace) -> int:
    brief = Path(args.brief)
    agents_dir = Path(args.agents_dir)
    print(f"promoted -> {promote(brief, agents_dir=agents_dir)}")
    return EXIT_OK


def cmd_list(args: argparse.Namespace) -> int:
    index_path = CACHE_DIR / "index.json"
    if not index_path.is_file():
        print("quarantine is empty")
        return EXIT_OK
    index = json.loads(index_path.read_text(encoding="utf-8"))
    for identifier, record in sorted(index.items()):
        print(f"{identifier:<58} {record.get('fetched_at','')} {record.get('sha256','')[:12]}")
    return EXIT_OK


def add_parser(parser: argparse.ArgumentParser) -> None:
    sub = parser.add_subparsers(dest="skills_command", required=True)

    p_search = sub.add_parser("search", help="query skills.sh")
    p_search.add_argument("query")
    p_search.add_argument("-n", "--limit", type=int, default=8)
    p_search.set_defaults(func=cmd_search)

    p_fetch = sub.add_parser("fetch", help="download into quarantine")
    p_fetch.add_argument("packages", nargs="+")
    p_fetch.add_argument("--force", action="store_true")
    p_fetch.set_defaults(func=cmd_fetch)

    p_scan = sub.add_parser("scan", help="deterministic safety scan")
    p_scan.add_argument("package")
    p_scan.set_defaults(func=cmd_scan)

    p_distil = sub.add_parser("distil", help="emit a distillation brief")
    p_distil.add_argument("packages", nargs="+")
    p_distil.set_defaults(func=cmd_distil)

    p_promote = sub.add_parser("promote", help="accept a completed brief")
    p_promote.add_argument("brief")
    p_promote.add_argument("--agents-dir", required=True)
    p_promote.set_defaults(func=cmd_promote)

    p_list = sub.add_parser("list", help="show the quarantine")
    p_list.set_defaults(func=cmd_list)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(EXIT_ERROR)
