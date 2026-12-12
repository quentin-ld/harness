"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from harness import HARNESS_VERSION
from harness import docs as docs_pkg
from harness import fonts as fonts_pkg
from harness import readme as readme_pkg
from harness import scaffold as scaffold_pkg
from harness.project import Project, ProjectError
from harness.registry import (
    DEFAULT_SITE,
    default_search_roots,
    find_replicas,
    load_projects,
    replica_standing,
    resolve_checkouts,
    site_copy,
)
from harness.render import RenderError
from harness.rollout import RolloutError, load as load_rollout
from harness.inspect import (
    generated_files_disagree_with_the_manifest,
    inspect as inspect_project,
)
from harness.sources import audit_skills
from harness.sync import (
    UNCHANGED,
    SyncError,
    check_drift,
    sync_project,
    unmanaged_files,
)
from harness import skills as skills_pkg
from harness.site import Discovery, sync_site
from harness.skills import SkillError
from harness.sync import SyncResult, mark_drift

EXIT_OK = 0
EXIT_DRIFT = 1
EXIT_ERROR = 2


def _select(projects: list[Project], names: list[str] | None) -> list[Project]:
    if not names:
        return projects
    wanted: set[str] = set()
    for entry in names:
        wanted.update(part for part in entry.replace(",", " ").split() if part)
    chosen = [
        project
        for project in projects
        if project.slug in wanted or project.root.name in wanted
    ]
    missing = wanted - {p.slug for p in chosen} - {p.root.name for p in chosen}
    if missing:
        raise SystemExit(f"error: unknown project(s): {', '.join(sorted(missing))}")
    return chosen


def _refuse_retired(names: list[str] | None, rollout) -> None:
    """A named run refuses a retired slug (ADR 0039).

    Naming a project is the deliberate act that overrides the rollout order;
    naming a retired one would override retirement itself, so it is an error
    that says how to un-retire, rather than a silent write into a repository
    the generator has stopped managing.
    """
    if not names:
        return
    wanted = {
        part for entry in names for part in entry.replace(",", " ").split() if part
    }
    retired = wanted.intersection(rollout.retired)
    if retired:
        raise SystemExit(
            f"error: {', '.join(sorted(retired))} is retired (ADR 0039) — not "
            "synced, not gated, not reported on. Remove its slug from "
            "[retired] in rollout.toml to manage it again."
        )


def cmd_docs_find(args: argparse.Namespace) -> int:
    """Ranked excerpts with line references — DESIGN.md section 8.

    A lookup, never a load. Exit 1 when nothing matched, so a shell can tell a
    miss from an empty mirror.
    """
    excerpts = docs_pkg.find(args.query, limit=args.limit, context=args.context)
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "file": e.path,
                        "line": e.line,
                        "score": e.score,
                        "text": e.text,
                    }
                    for e in excerpts
                ],
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK if excerpts else EXIT_DRIFT
    if not excerpts:
        print(f"no excerpt for {args.query!r}", file=sys.stderr)
        return EXIT_DRIFT
    for excerpt in excerpts:
        print(f"--- {excerpt.label}")
        print(excerpt.text)
        print()
    return EXIT_OK


def cmd_readme_check(args: argparse.Namespace) -> int:
    """Announced README facts, read back from each header.

    Reports by default. The fleet is mid-migration: nine READMEs have no
    compatibility region yet on purpose, and a command that failed on all twelve
    before the work is finished is one people route around (ADR 0021). `--gate`
    makes the findings the exit status, which is how this joins a push once the
    fleet is aligned — decision D7 of `docs/README-PLAN.md`.
    """
    site = Path(args.site)
    projects, skipped = load_projects(site)
    projects = _select(projects, args.project)

    if not projects:
        print("no project to check.", file=sys.stderr)
        return EXIT_ERROR

    findings: dict[str, list[readme_pkg.Finding]] = {}
    for slug, finding in readme_pkg.check_fleet(projects):
        findings.setdefault(slug, []).append(finding)

    print(f"wp-harness readme check — {len(projects)} project(s)")
    for project in projects:
        issues = findings.get(project.slug, [])
        if not issues:
            print(f"  ok   {project.slug}")
            continue
        print(f"  FIND {project.slug}")
        for issue in issues:
            print(f"       {issue}")
    for line in skipped:
        print(f"  skipped: {line}")

    total = sum(len(issues) for issues in findings.values())
    if not total:
        print("\nno findings.")
        return EXIT_OK
    print(f"\n{total} finding(s).")
    return EXIT_DRIFT if args.gate else EXIT_OK


def cmd_scaffold(args: argparse.Namespace) -> int:
    """Write a block theme's first files, once (ADR 0040).

    The disposable-validation workflow is: scaffold, inspect, `git init`,
    first commit, then `sync --project <slug>` adopts it like any other
    theme. The scaffold itself creates no repository and commits nothing —
    VCS stays with the human.
    """
    site = Path(args.site)
    try:
        if args.regen:
            report = scaffold_pkg.scaffold(
                site, args.slug, None, apply=not args.check, regen=True
            )
        else:
            tokens = scaffold_pkg.load_preset(args.preset)
            report = scaffold_pkg.scaffold(
                site, args.slug, tokens, apply=not args.check, regen=False
            )
    except scaffold_pkg.ScaffoldError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    verb = "would write" if args.check else ("regenerated" if args.regen else "wrote")
    print(f"scaffold {args.slug} — {verb} {len(report)} file(s)")
    for line in report:
        print(f"  {line}")
    print(
        "\nnext: cd into the theme, inspect the tree, `git init` and commit;\n"
        "then `harness sync --project "
        f"{args.slug}` adopts it like any other theme."
    )
    return EXIT_OK


def cmd_font_ingest(args: argparse.Namespace) -> int:
    """Bring a mockup's font into the scaffold's stock, licensed (ADR 0072).

    The pipeline had no step between "the mockup ships a woff2" and "the
    tokens name it": the scaffold raises on any family it does not ship,
    and the only way in was a hand-placed file -- the way a licence gets
    forgotten. This is the step: one font, its family, its licence, its
    provenance row.
    """
    try:
        result = fonts_pkg.ingest_font(
            scaffold_pkg.FONTS_DIR,
            Path(args.font),
            args.family,
            args.licence,
            source=args.source,
            force=args.force,
        )
    except fonts_pkg.FontIngestError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR

    print(
        f"font-ingest: {result.action} {result.font} (family {result.family!r},"
        f" licence {result.licence}) into the scaffold's stock"
    )
    if result.action == "ingested":
        print(
            "font-ingest: next: declare the face in the project's tokens"
            f" (src: assets/fonts/{result.font}) and the scaffold ships it"
            " with its licence"
        )
    return EXIT_OK


def cmd_projects(args: argparse.Namespace) -> int:
    rollout = load_rollout()
    projects, skipped = load_projects(Path(args.site))
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "slug": p.slug,
                        "kind": p.kind,
                        "name": p.name,
                        "text_domain": p.text_domain,
                        "remote": p.remote,
                        "commit": p.commit,
                        "php_min": p.php_min,
                        "rel": p.rel_web_root,
                    }
                    for p in projects
                ],
                indent=2,
                ensure_ascii=False,
            )
        )
        return EXIT_OK

    print(f"wp-harness {HARNESS_VERSION} — {len(projects)} project(s) under {args.site}")
    for project in projects:
        print(
            f"  {project.root.name:<28} {project.kind:<7} "
            f"domain={project.text_domain:<22} php>={project.php_min or '?':<5} "
            f"{project.commit or '-'}"
        )
    if rollout.retired:
        # A retired checkout is still a directory under the site root an agent
        # can walk into, so `projects` is the one command that must say the
        # fleet is smaller than the filesystem (ADR 0039).
        print(
            f"  {len(rollout.retired)} retired, not managed (ADR 0039): "
            f"{', '.join(rollout.retired)}"
        )
    for line in skipped:
        print(f"  skipped: {line}")
    return EXIT_OK


def cmd_sync(args: argparse.Namespace) -> int:
    site = Path(args.site)
    rollout = load_rollout()
    discovery = load_projects(site)
    all_projects, skipped = discovery

    if args.project:
        # A retired slug is refused before `_select` reports it as unknown:
        # "unknown" is not the truth about a project the generator retired on
        # purpose, and the message has to say how to un-retire (ADR 0039).
        _refuse_retired(args.project, rollout)
        projects = _select(all_projects, args.project)
        # A named run is the deliberate act: it must reach the checkout the
        # owner pushes, not the site-root copy. A bare run keeps writing the
        # site root (see rollout.toml's [checkouts]).
        projects = resolve_checkouts(projects, rollout.checkouts)
    elif not args.all:
        # The rollout order is enforced, not documented. Syncing ahead of it is
        # how the fleet ends up with a fifth maturity tier.
        deferred = [p for p in all_projects if not rollout.covers(p.slug)]
        projects = [p for p in all_projects if rollout.covers(p.slug)]
        if deferred:
            print(
                f"rollout stage {rollout.current}: deferring {len(deferred)} project(s) "
                f"({', '.join(p.slug for p in deferred[:3])}"
                f"{', …' if len(deferred) > 3 else ''}) — use --all to override",
                file=sys.stderr,
            )
    else:
        projects = list(all_projects)

    only = [part for part in (args.only or "").replace(",", " ").split() if part] or None
    results = []

    if args.site_only:
        results.append(sync_site(site, apply=not args.check, discovery=discovery))
    else:
        # No "no project matched" guard here: `_select` already fails loudly on
        # a name that does not exist, so an empty list means the rollout
        # deferred everything, which is a normal state and not an error.
        for project in projects:
            results.append(
                check_drift(project, prune=args.prune, only=only)
                if args.check
                else sync_project(project, apply=True, only=only, prune=args.prune)
            )
        if args.include_site or not args.project:
            if args.check:
                # Nothing was written, so the discovery taken at the start still
                # describes the disk.
                results.append(_check_site(site, discovery))
            else:
                # Re-discover rather than reuse: the projects were written
                # during this run, and the fleet table reports their onboarding
                # state. Reusing the stale list baked a table that was wrong the
                # moment it was written, so the very next `sync --check`
                # reported drift on the site the previous run had just synced.
                results.append(sync_site(site))

    problems = sum(len(result.problems) for result in results)
    changed = sum(len(result.changed) for result in results)

    for result in results:
        print(result.label)
        for action in result.actions:
            if action.status == UNCHANGED and not args.verbose:
                continue
            print(str(action))
        if result.manifest_path and not args.check:
            print(f"  manifest -> {result.manifest_path.relative_to(result.root)}")

    for line in skipped:
        print(f"skipped: {line}")

    if problems:
        print(f"\n{problems} problem(s).", file=sys.stderr)
        return EXIT_ERROR
    if args.check and changed:
        print(
            f"\n{changed} file(s) out of date — run `harness sync`.",
            file=sys.stderr,
        )
        return EXIT_DRIFT
    if args.check:
        print("\nin sync.")
    else:
        print(f"\n{changed} file(s) written.")
    return EXIT_OK


def _check_site(site: Path, discovery: Discovery | None = None) -> SyncResult:
    """Report site drift against the previous manifest, same as a project."""
    result = sync_site(site, apply=False, discovery=discovery)
    return mark_drift(result, _read_manifest(site).get("files") or {})


def _read_manifest(root: Path) -> dict:
    path = root / ".harness/manifest.json"
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def cmd_lint(args: argparse.Namespace) -> int:
    """Every project's own `bin/harness lint`, and a non-zero exit on any finding.

    The raise process used to have no step *after* the pass. Step 3 measures
    before it — on every project, deliberately — and nothing measured after, so
    two projects sat at 167 and 54 PHPStan findings for a day and only `pre-push`
    found them, one project at a time, while someone was pushing. This is that
    step: the same command in every project, in one loop, reporting per project.

    Every project in the registry, not the ones the rollout has reached. The
    point of the command is to catch a project a raise broke, and the projects
    the rollout defers are exactly the ones nobody looks at.
    """
    site = Path(args.site)
    projects, skipped = load_projects(site)
    projects = _select(projects, args.project)

    if not projects:
        print("no project to lint.", file=sys.stderr)
        return EXIT_ERROR

    failed: list[str] = []
    print(f"wp-harness lint — {len(projects)} project(s)")
    for project in projects:
        runtime = project.root / "bin/harness"
        if not runtime.is_file():
            # A project with no runtime cannot be linted, which is a finding:
            # it is either unsynced or the file was deleted.
            failed.append(project.slug)
            print(f"  MISS {project.slug:<28} no bin/harness — run `harness sync`")
            continue

        started = time.monotonic()
        try:
            result = subprocess.run(
                [str(runtime), "lint"],
                cwd=str(project.root),
                capture_output=True,
                text=True,
                timeout=args.timeout,
                check=False,
            )
        except subprocess.TimeoutExpired:
            failed.append(project.slug)
            print(f"  STUCK {project.slug:<27} over {args.timeout}s")
            continue
        except OSError as exc:
            failed.append(project.slug)
            print(f"  ERROR {project.slug:<27} {exc}")
            continue
        elapsed = time.monotonic() - started

        # The tail rather than the whole run: `lint` prints what it checked and
        # then the findings, and the findings are what a reader needs. The
        # per-project elapsed time is the measurement the raise records.
        status = "ok  " if result.returncode == 0 else "FAIL"
        print(f"  {status} {project.slug:<28} {elapsed:6.1f}s")
        if result.returncode != 0:
            failed.append(project.slug)
            for line in _tail(result.stdout, args.context):
                print(f"       {line}")
            for line in _tail(result.stderr, args.context):
                print(f"       {line}")

    for line in skipped:
        print(f"  skipped: {line}")

    if failed:
        print(
            f"\n{len(failed)} project(s) with findings: {', '.join(failed)}",
            file=sys.stderr,
        )
        return EXIT_DRIFT
    print("\nno findings.")
    return EXIT_OK


def _tail(text: str, lines: int) -> list[str]:
    """The last `lines` non-empty lines of a command's output."""
    return [line for line in text.splitlines() if line.strip()][-lines:]


def cmd_doctor(args: argparse.Namespace) -> int:
    site = Path(args.site)
    rollout = load_rollout()
    # Before `_select` reports a retired slug as unknown: the refusal names the
    # ADR and the un-retire, which "unknown project" cannot (ADR 0039).
    _refuse_retired(args.project, rollout)
    projects, skipped = load_projects(site)
    projects = _select(projects, args.project)
    if args.project:
        # Naming a project is the deliberate act, and it must reach the checkout
        # the owner develops, exactly as `sync --project` does (ADR 0035). The
        # report used to describe the site-root copy for a project developed
        # elsewhere, so its findings belonged to a checkout nobody was editing.
        projects = resolve_checkouts(projects, rollout.checkouts)

    replicas = (
        find_replicas(projects, default_search_roots()) if not args.no_replicas else {}
    )
    for project in projects:
        copy = site_copy(project, site)
        if copy is None:
            continue
        known = {replica.path.resolve() for replica in replicas.get(project.root, [])}
        if copy.path.resolve() not in known:
            replicas.setdefault(project.root, []).append(copy)

    findings: list[str] = []

    adopted = [p for p in projects if rollout.covers(p.slug)]
    deferred = [p for p in projects if not rollout.covers(p.slug)]
    if not args.all:
        # Nagging about projects the rollout deliberately has not reached is
        # how a report becomes noise and stops being read.
        projects = adopted

    # The site root is where the owner's workspace points, so a missing control
    # plane means the agent starts every session with no idea which of the
    # projects it is looking at.
    if not (site / ".agents").is_dir() and not (site / ".harness/manifest.json").is_file():
        findings.append(
            "site root: no fleet control plane — run `harness sync --site-only`. "
            "Without it the agent gets no context when the workspace is the site"
        )
    else:
        site_result = _check_site(site)
        for action in site_result.problems:
            findings.append(f"site root: {action.dest} is {action.status}")
        # The site root's *manifest*, which is the half nothing read: the drift
        # pass above asks the disk against the template, and this asks it
        # against what `sync` recorded writing. `load_projects` reads
        # `wp-content/`, so the site root is the one target whose generated
        # files the per-project walk never reaches -- and `AGENTS.md` there is
        # the first file a session reads.
        for found in generated_files_disagree_with_the_manifest(site):
            findings.append(f"site root: {found}")

    for project in projects:
        manifest = project.root / ".harness/manifest.json"
        if not manifest.is_file():
            findings.append(f"{project.slug}: never synced (no manifest)")
        elif not project.has_agents:
            findings.append(f"{project.slug}: no .agents/ — skills absent")
        elif project.kind == "plugin" and not project.has_phpcs:
            findings.append(f"{project.slug}: WPCS not wired (no phpcs.xml)")
        stale = unmanaged_files(project)
        if stale:
            findings.append(
                f"{project.slug}: {len(stale)} generated file(s) no longer managed "
                f"— run `sync --prune --project {project.slug}`"
            )
        if project.uses_php_cs_fixer:
            findings.append(
                f"{project.slug}: uses php-cs-fixer — target is WPCS (DESIGN 6)"
            )
        if project.uses_custom_frontend:
            findings.append(
                f"{project.slug}: custom esbuild toolchain — target is @wordpress/scripts (DESIGN 6)"
            )
        # A plugin carries a test layer; a theme does not (ADR 0009), so a
        # theme with no tests/ is the decision rather than a finding. This is
        # the runtime guard's counterpart on the generator side: `doctor` used
        # to report every theme the moment its generated suite went.
        if project.kind == "plugin" and not project.has_tests:
            findings.append(f"{project.slug}: no tests/ directory")
        for label, problem in audit_skills(project):
            findings.append(
                f"{project.slug}: {label}: {problem.level}: {problem.message}"
            )
        # Declarations that disagree with reality. Read, never run: see
        # harness/inspect.py for why each one exists.
        for found in inspect_project(project):
            findings.append(f"{project.slug}: {found}")
        for replica in replicas.get(project.root, []):
            same = "same commit" if replica.commit == project.commit else "DIVERGED"
            # What the copy *is*, not only that it exists: the stage comes from
            # the rollout, and `replica_standing` is the one place the sentence
            # is written (harness/registry.py, DESIGN.md section 0).
            standing = replica_standing(
                project.slug, rollout.stage_of(project.slug), project.root
            )
            findings.append(
                f"{project.slug}: replicated at {replica.path} ({same}, "
                f"{replica.commit}) — {standing}"
            )

    print(
        f"wp-harness doctor — {len(adopted)} adopted, {len(deferred)} deferred, "
        f"{len(rollout.retired)} retired · rollout stage {rollout.current}"
    )
    for project in projects:
        print(f"  {project.slug} authoritative: {project.root}")
    if not findings:
        print("  no findings.")
    for finding in findings:
        print(f"  ! {finding}")
    for line in skipped:
        print(f"  skipped: {line}")
    if deferred:
        stages = sorted({rollout.stage_of(p.slug) or 0 for p in deferred})
        print(
            f"  deferred (stages {', '.join(str(s) for s in stages)}): "
            f"{', '.join(p.slug for p in deferred)}"
        )
    # The retired half of the truth (ADR 0039): these checkouts are still on
    # disk under this site root, nothing reports on them any more, and a
    # reader who wonders why `projects` shows three projects over a
    # `wp-content` full of repositories finds the answer here — one line each,
    # never a finding, never a broken replica.
    if rollout.retired:
        print(
            "  retired (ADR 0039): not synced, not gated, not reported on; the"
        )
        print("  toolchain each one carries stays in place and works standalone.")
        for slug in rollout.retired:
            print(f"    {slug}")
        print(
            "  un-retire a project by removing its slug from [retired] in"
            " rollout.toml."
        )
    return EXIT_OK


def cmd_env(args: argparse.Namespace) -> int:
    projects, _ = load_projects(Path(args.site))
    project = _select(projects, args.project)
    for item in project:
        print(f"{item.root.name}: kind={item.kind} rel={item.rel_web_root}")
        print(f"  web root  : {item.web_root}")
        print(f"  main file : {item.main_file}")
        print(f"  php >= {item.php_min}  wp >= {item.wp_min}")
    return EXIT_OK


def cmd_skills(args: argparse.Namespace) -> int:
    handler = getattr(skills_pkg, f"cmd_{args.skills_command}", None)
    if handler is None:
        print(f"error: unknown skills subcommand {args.skills_command}", file=sys.stderr)
        return EXIT_ERROR
    return handler(args)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="harness",
        description="Generator, registry and skill distillery for the WordPress fleet.",
    )
    parser.add_argument("--version", action="version", version=HARNESS_VERSION)
    parser.add_argument(
        "--site",
        default=str(DEFAULT_SITE),
        help="authoritative WordPress development checkout",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_projects = sub.add_parser("projects", help="list detected projects")
    p_projects.add_argument("--json", action="store_true")
    p_projects.set_defaults(func=cmd_projects)

    p_scaffold = sub.add_parser(
        "scaffold", help="write a block theme's first files, once"
    )
    p_scaffold.add_argument("slug", help="the theme's slug and text domain")
    p_scaffold.add_argument(
        "--preset",
        default="default",
        help="token preset to scaffold from (default: default)",
    )
    p_scaffold.add_argument(
        "--regen",
        action="store_true",
        help="re-render from the project's tokens, rewriting only files the "
        "project has not edited since (the ledger decides)",
    )
    p_scaffold.add_argument(
        "--check", action="store_true", help="report, write nothing"
    )
    p_scaffold.set_defaults(func=cmd_scaffold)

    p_font = sub.add_parser(
        "font-ingest",
        help="bring a mockup's woff2 into the scaffold's stock, licensed",
    )
    p_font.add_argument("font", help="the woff2 file to ingest")
    p_font.add_argument(
        "--family",
        required=True,
        help="the family name the tokens will declare (the woff2 name table cannot be read without brotli)",
    )
    p_font.add_argument(
        "--licence",
        required=True,
        help="a licence stem already in the stock (e.g. OFL for OFL.txt) or the path to the licence text to ship",
    )
    p_font.add_argument(
        "--source",
        help="where the font came from, for the provenance row (default: the file path)",
    )
    p_font.add_argument(
        "--force",
        action="store_true",
        help="replace a stock font whose bytes differ",
    )
    p_font.set_defaults(func=cmd_font_ingest)

    p_sync = sub.add_parser("sync", help="render the harness into projects")
    p_sync.add_argument("--project", nargs="*", help="restrict to these slugs")
    p_sync.add_argument("--only", help="restrict to these destination paths")
    # `dest` is explicit: a bare `--site` here would overwrite the global
    # `--site <path>` in the same namespace, and argparse would happily store a
    # boolean where every command expects a path.
    p_sync.add_argument(
        "--site",
        action="store_true",
        dest="include_site",
        help="also sync the site control plane",
    )
    p_sync.add_argument(
        "--site-only",
        action="store_true",
        dest="site_only",
        help="sync only the site control plane",
    )
    p_sync.add_argument("--check", action="store_true", help="report drift, write nothing")
    p_sync.add_argument(
        "--prune",
        action="store_true",
        help="delete generated files no source declares any more (owned/mirror only)",
    )
    p_sync.add_argument(
        "--all",
        action="store_true",
        dest="all",
        help="sync every project, ignoring the rollout order in rollout.toml",
    )
    p_sync.add_argument("-v", "--verbose", action="store_true", help="show unchanged")
    p_sync.set_defaults(func=cmd_sync)

    p_lint = sub.add_parser(
        "lint",
        help="run every project's own `bin/harness lint`, and fail on any finding",
    )
    p_lint.add_argument("--project", nargs="*", help="restrict to these slugs")
    p_lint.add_argument(
        "--timeout", type=int, default=900, help="seconds to allow one project"
    )
    p_lint.add_argument(
        "--context", type=int, default=12, help="lines of a failing project's output"
    )
    p_lint.set_defaults(func=cmd_lint)

    p_doctor = sub.add_parser("doctor", help="report drift, gaps and replicas")
    p_doctor.add_argument("--project", nargs="*", help="restrict to these slugs")
    p_doctor.add_argument("--no-replicas", action="store_true")
    p_doctor.add_argument(
        "--all",
        action="store_true",
        dest="all",
        help="include projects deferred by the rollout order",
    )
    p_doctor.set_defaults(func=cmd_doctor)

    p_env = sub.add_parser("env", help="show resolved project facts")
    p_env.add_argument("--project", nargs="+", required=True)
    p_env.set_defaults(func=cmd_env)

    p_skills = sub.add_parser("skills", help="discover, fetch and distil third-party skills")
    skills_pkg.add_parser(p_skills)
    p_skills.set_defaults(func=cmd_skills)

    p_docs = sub.add_parser(
        "docs", help="look up excerpts in the documentation mirrors"
    )
    docs_actions = p_docs.add_subparsers(dest="docs_action", required=True)
    p_find = docs_actions.add_parser(
        "find", help="ranked excerpts with line references"
    )
    p_find.add_argument("query", help="terms; all of them must appear on a line")
    p_find.add_argument("--limit", type=int, default=10, help="excerpts to return")
    p_find.add_argument("--context", type=int, default=1, help="lines around each hit")
    p_find.add_argument("--json", action="store_true", help="machine-readable output")
    p_find.set_defaults(func=cmd_docs_find)

    p_readme = sub.add_parser(
        "readme", help="check a README against docs/README-CONTRACT.md"
    )
    readme_actions = p_readme.add_subparsers(dest="readme_action", required=True)
    p_readme_check = readme_actions.add_parser(
        "check", help="announced facts in README.md and readme.txt vs the header"
    )
    p_readme_check.add_argument("--project", nargs="*", help="restrict to these slugs")
    p_readme_check.add_argument(
        "--gate", action="store_true", help="exit non-zero when there is a finding"
    )
    p_readme_check.set_defaults(func=cmd_readme_check)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (SyncError, ProjectError, RenderError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except scaffold_pkg.ScaffoldError as exc:
        # The scaffold's own failure mode: an invalid config, an existing
        # directory, a missing font. One sentence, the same as the others.
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except fonts_pkg.FontIngestError as exc:
        # One sentence, the same contract: a non-woff2 file, a missing
        # licence, a font that differs from the stock's copy.
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except RolloutError as exc:
        print(f"error: rollout configuration is broken: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except SkillError as exc:
        # Raised by the skills pipeline for anything from a bad package id to an
        # unfinished distillation brief. Letting it escape printed a Python
        # traceback where the user needed one sentence.
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
