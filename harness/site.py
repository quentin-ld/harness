"""The site root as a sync target.

The owner works by opening the **whole WordPress install** as the agent
workspace, not an individual project. Orchestrators resolve skills from the
workspace root's discovery roots — ``.agents/skills`` among them (ADR 0036) —
so the skills that actually load during real work are the ones under
``<site>/.agents/skills/``.

This was verified, not assumed: a probe skill written to the workspace root
loaded with ``scope: project`` through the workspace, while the same file
under a project root is invisible from the site workspace. Per-project skills
are still generated, because a developer who
clones one project alone needs them; but they are not what the owner's own
sessions load, and building only those would have shipped a harness that never
runs.

Two further facts that shape this module:

- The pinned skill index is built at launch. A skill written mid-session is
  loadable but will not appear in the index until the orchestrator restarts.
- The site root is not a git repository, so anything written there has no
  version control safety net. Everything here is therefore reproducible from
  this repository, which is versioned.
"""

from __future__ import annotations

import re
from pathlib import Path

from harness import HARNESS_VERSION
from harness.graft import GRAFT_SPEC
from harness.project import Project
from harness.registry import load_projects
from harness.sources import ALL, BLOCK, OWNED, SourceFile
from harness.sync import SyncResult, sync_root

SITE_AGENTS_BLOCK = "site/blocks/AGENTS.site.md"
FLEET_SKILL = "site/agents/fleet/SKILL.md"
GRAFT_SKILL = "site/agents/graft/SKILL.md"
HARNESS_SKILL = "site/agents/harness/SKILL.md"
GARAGE_SKILL = "site/agents/garage/SKILL.md"
DDEV_DOCKERFILE = "site/ddev/web-build/Dockerfile"
DDEV_NGINX_HARNESS_CONF = "site/ddev/nginx/harness.conf"
SITE_BRIDGE = "site/mu-plugins/harness-bridge.php"

# What `registry.load_projects` returns: the projects it understood, and the
# directories it skipped. Carried together because the fleet table reports both.
Discovery = tuple[list[Project], list[str]]

DEFAULT_SITE_URL_SUFFIX = "ddev.site"


def site_sources() -> list[SourceFile]:
    """What the generator writes at the site root."""
    scope = frozenset({ALL})
    return [
        SourceFile(
            klass=BLOCK,
            src=SITE_AGENTS_BLOCK,
            dest="AGENTS.md",
            scope=scope,
            note="fleet control plane: what this workspace is and how to onboard",
        ),
        SourceFile(
            klass=OWNED,
            src=FLEET_SKILL,
            dest=".agents/skills/fleet/SKILL.md",
            scope=scope,
            note="routing and onboarding across the fleet",
        ),
        SourceFile(
            klass=OWNED,
            src=HARNESS_SKILL,
            dest=".agents/skills/harness/SKILL.md",
            scope=scope,
            note="managing the harness itself",
        ),
        SourceFile(
            klass=OWNED,
            src=GRAFT_SKILL,
            dest=".agents/skills/graft/SKILL.md",
            scope=scope,
            note="the code graph: which project's, how to invoke it, when",
        ),
        SourceFile(
            klass=OWNED,
            src=GARAGE_SKILL,
            dest=".agents/skills/garage/SKILL.md",
            scope=scope,
            note="one project's visit to the harness: diagnose, upgrade, prove, log",
        ),
        # The container, not a project. graft has to answer where the projects
        # are read, and the site root is the only place the fleet shares an
        # image: one install here serves all fourteen projects, and the runtime
        # resolves it through the backend like every other tool.
        SourceFile(
            klass=OWNED,
            src=DDEV_DOCKERFILE,
            dest=".ddev/web-build/Dockerfile",
            scope=scope,
            note="graft in the DDEV web image, so no command leaves the container",
        ),
        # The generator repository sits in this web root, so nginx would serve
        # it. This file 404s /harness/ — and it is generated because the site
        # root is rebuilt by `sync --site-only`: a hand-written conf there
        # would be the one security file a rebuild silently dropped.
        SourceFile(
            klass=OWNED,
            src=DDEV_NGINX_HARNESS_CONF,
            dest=".ddev/nginx/harness.conf",
            scope=scope,
            note="404 the generator checkout; rebuilt with the rest of the site",
        ),
        # The site's abilities for agents (ADR 0055): read, validate, write and
        # restore block content under the editing contract -- content hash,
        # dry run, one revision per save, idempotent replay. A mu-plugin, not a
        # project file: it serves the site every checkout of every project
        # ships to, and it no-ops on a WordPress older than 6.9.
        SourceFile(
            klass=OWNED,
            src=SITE_BRIDGE,
            dest="wp-content/mu-plugins/harness-bridge.php",
            scope=scope,
            note="the site's abilities on the WordPress Abilities API (ADR 0055)",
        ),
    ]


def site_name(site: Path) -> str:
    """The DDEV project name, which is also the site's hostname."""
    config = site / ".ddev/config.yaml"
    if config.is_file():
        match = re.search(
            r"^name:\s*(\S+)", config.read_text(encoding="utf-8"), re.MULTILINE
        )
        if match:
            return match.group(1)
    return site.name


def fleet_table(site: Path, discovery: Discovery | None = None) -> str:
    """A markdown table of every project the generator manages.

    The onboarding column reports what exists, not what should exist: sending an
    agent to a file that is not there reads as a broken repository rather than
    an unfinished one.
    """
    projects, skipped = discovery if discovery is not None else load_projects(site)
    rows = [
        "| directory | kind | text domain | php | onboarding |",
        "|---|---|---|---|---|",
    ]
    for project in projects:
        if project.has_agents:
            onboarding = f"`{project.rel_web_root or project.slug}/AGENTS.md`"
        else:
            onboarding = "not yet written"
        rows.append(
            f"| `{project.root.name}` | {project.kind} | `{project.text_domain}` "
            f"| {project.php_min or '?'} | {onboarding} |"
        )
    if skipped:
        rows.append("")
        rows.append("Not managed (no plugin or theme header, or third-party):")
        rows.append("")
        for line in skipped:
            rows.append(f"- {line}")
    return "\n".join(rows)


def site_facts(site: Path, discovery: Discovery | None = None) -> dict[str, str]:
    """Facts for the site control plane.

    ``discovery`` is accepted because scanning the fleet spawns git twice per
    project. It must always be the **unfiltered** result: passing a list already
    narrowed by the rollout would make the generated table depend on how the
    command was invoked, and the same file would render differently on two runs.
    """
    projects, _ = discovery if discovery is not None else load_projects(site)
    name = site_name(site)
    return {
        "HARNESS_VERSION": HARNESS_VERSION,
        "SITE_NAME": name,
        "SITE_URL": f"https://{name}.{DEFAULT_SITE_URL_SUFFIX}",
        "SITE_PATH": str(site),
        "FLEET_COUNT": str(len(projects)),
        "FLEET_TABLE": fleet_table(site, discovery),
        "FLEET_SLUGS": ", ".join(f"`{p.root.name}`" for p in projects),
        # The image installs what `harness/graft.py` pins; the runtime and the
        # projects' `package.json` read the same declaration.
        "GRAFT_SPEC": GRAFT_SPEC,
    }


def sync_site(
    site: Path,
    *,
    apply: bool = True,
    discovery: Discovery | None = None,
) -> SyncResult:
    """Render the fleet control plane at the site root."""
    if discovery is None:
        discovery = load_projects(site)
    return sync_root(
        site,
        label=f"{site.name} (site root)",
        facts=site_facts(site, discovery),
        sources=site_sources(),
        meta={"slug": site.name, "kind": "site", "text_domain": ""},
        apply=apply,
    )
