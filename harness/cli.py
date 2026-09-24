"""Command line entry point."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from harness import HARNESS_VERSION
from harness.project import Project, ProjectError
from harness.registry import (
    DEFAULT_SITE,
    default_search_roots,
    find_replicas,
    load_projects,
)
from harness.render import RenderError
from harness.sync import UNCHANGED, SyncError, check_drift, sync_project
from harness import skills as skills_pkg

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


def cmd_projects(args: argparse.Namespace) -> int:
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
    for line in skipped:
        print(f"  skipped: {line}")
    return EXIT_OK


def cmd_sync(args: argparse.Namespace) -> int:
    projects, skipped = load_projects(Path(args.site))
    projects = _select(projects, args.project)
    if not projects:
        print("error: no project matched", file=sys.stderr)
        return EXIT_ERROR

    only = [part for part in (args.only or "").replace(",", " ").split() if part] or None
    problems = 0
    changed = 0

    for project in projects:
        result = (
            check_drift(project)
            if args.check
            else sync_project(project, apply=True, only=only)
        )
        print(f"{project.root.name} ({project.kind}, {project.text_domain})")
        for action in result.actions:
            if action.status == UNCHANGED and not args.verbose:
                continue
            print(str(action))
        if result.manifest_path and not args.check:
            print(f"  manifest -> {result.manifest_path.relative_to(project.root)}")
        changed += len(result.changed)
        problems += len(result.problems)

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


def cmd_doctor(args: argparse.Namespace) -> int:
    projects, skipped = load_projects(Path(args.site))
    projects = _select(projects, args.project)

    replicas = (
        find_replicas(projects, default_search_roots()) if not args.no_replicas else {}
    )

    findings: list[str] = []
    for project in projects:
        manifest = project.root / ".harness/manifest.json"
        if not manifest.is_file():
            findings.append(f"{project.slug}: never synced (no manifest)")
        elif not project.has_agents:
            findings.append(f"{project.slug}: no .agents/ — skills absent")
        elif project.kind == "plugin" and not project.has_phpcs:
            findings.append(f"{project.slug}: WPCS not wired (no phpcs.xml)")
        if project.uses_php_cs_fixer:
            findings.append(
                f"{project.slug}: uses php-cs-fixer — target is WPCS (DESIGN 6)"
            )
        if project.uses_custom_frontend:
            findings.append(
                f"{project.slug}: custom esbuild toolchain — target is @wordpress/scripts (DESIGN 6)"
            )
        if not project.has_tests:
            findings.append(f"{project.slug}: no tests/ directory")
        for replica in replicas.get(project.root, []):
            same = "same commit" if replica.commit == project.commit else "DIVERGED"
            findings.append(
                f"{project.slug}: replicated at {replica.path} ({same}, {replica.commit})"
            )

    print(f"wp-harness doctor — {len(projects)} project(s)")
    if not findings:
        print("  no findings.")
    for finding in findings:
        print(f"  ! {finding}")
    for line in skipped:
        print(f"  skipped: {line}")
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

    p_sync = sub.add_parser("sync", help="render the harness into projects")
    p_sync.add_argument("--project", nargs="*", help="restrict to these slugs")
    p_sync.add_argument("--only", help="restrict to these destination paths")
    p_sync.add_argument("--check", action="store_true", help="report drift, write nothing")
    p_sync.add_argument("-v", "--verbose", action="store_true", help="show unchanged")
    p_sync.set_defaults(func=cmd_sync)

    p_doctor = sub.add_parser("doctor", help="report drift, gaps and replicas")
    p_doctor.add_argument("--project", nargs="*", help="restrict to these slugs")
    p_doctor.add_argument("--no-replicas", action="store_true")
    p_doctor.set_defaults(func=cmd_doctor)

    p_env = sub.add_parser("env", help="show resolved project facts")
    p_env.add_argument("--project", nargs="+", required=True)
    p_env.set_defaults(func=cmd_env)

    p_skills = sub.add_parser("skills", help="discover, fetch and distil third-party skills")
    skills_pkg.add_parser(p_skills)
    p_skills.set_defaults(func=cmd_skills)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except (SyncError, ProjectError, RenderError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return EXIT_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
