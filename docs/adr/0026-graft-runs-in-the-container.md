# ADR 0026 — graft runs in the container, and its version is declared once

Status: accepted
Supersedes: the graft exemption in DESIGN.md section 3 (and the premise ADR 0012 used to keep the generator out of the graph)
Relates to: DESIGN.md sections 0, 3 and 9; `harness/graft.py`; `sources/site/ddev/web-build/Dockerfile`; `sources/common/merge/package.scripts.*.json`; `sources/common/runtime/bin__harness` (`_graft_bin`); ADR 0003, ADR 0014

## Context

`DESIGN.md` section 3 carried one exemption from the rule that a project is read
by the toolchain in its own container:

> One command is exempt: **graft runs on the host**, because it is an
> nvm-installed Node binary (`~/.nvm/versions/node/*/bin/graft`) that does not
> exist inside the container.

The runtime implemented it in `_resolve_graft`, which globbed
`~/.nvm/versions/node/*/bin/graft` and ran the newest one against a checkout it
otherwise refuses to touch from outside the container.

Three measurements retired the exemption, and the third is the one that matters:

1. **The container can hold it.** The DDEV web image already has Node 24 and npm
   11 (`nodejs_version: "24"`), and `@nanonets/graft` resolves from inside it.
   `npm install -g` fails only for the want of a compiler — `gyp ERR! stack
   Error: not found: make` — and `build-essential` fixes that in one line.
2. **The exemption was slower, not faster.** A query through
   `ddev exec` measured 1.5 s against 1.9 s for the nvm path it replaced, on the
   same project with the same graph: resolving the newest nvm node cost more
   than entering the container does.
3. **The exemption was the only thing the fleet actually did with graft.** Twelve
   of fourteen projects had no graph at all. The host binary was reachable, the
   path was documented, and nothing was asking it a question — which is the
   subject of ADR 0027, and is why this one could not be settled by moving a
   line.

The fleet is one DDEV project: all fourteen repositories are under one site root
and therefore share one web container. That is what makes an image install
viable — one copy of a 392 MB tool serves every project, where a host install
serves the one machine it was installed on and nothing else.

## Decision

**graft is installed in the DDEV web image, pinned per project, and resolved
through the backend like every other tool.**

- The image install is generated: `sources/site/ddev/web-build/Dockerfile` →
  `<site>/.ddev/web-build/Dockerfile`, an `owned` site source, so it is
  reproducible from this repository the way the rest of the site control plane
  is.
- Every project declares the same version as a `devDependency`, through the
  existing `package.json` merge templates. This is not redundant with the image:
  DESIGN 0 promises that a developer who clones one project alone gets a working
  toolchain, and that developer has no image.
- Both read one declaration, `harness/graft.py`. A pin copied into a Dockerfile
  is a second declaration, and the point of the pin is that the binary which
  answers a query is the version the project asked for.
- The runtime resolves the project's own `node_modules/.bin/graft` first, then
  `graft` on the backend's `PATH`, then fails with both remediations named.
  `_resolve_graft` and the nvm glob are deleted; no generated file mentions
  `~/.nvm` any more.
- graft is run with `DO_NOT_TRACK=1`. Its version check and its batched usage
  ping are network chatter in the middle of the output an agent is reading.

## Consequences

- The container is rebuilt once, and a second WordPress site would need its own
  generated Dockerfile — the image is per DDEV project, not per machine. That is
  the price of the container rule, and it is paid once per site instead of once
  per tool.
- `build-essential` enters the web image. It is there for a Node install, not
  for the projects, and the projects' own lint and test stacks do not see it.
- The per-project pin costs 392 MB per project — `du` in the container says the
  package is `392M`, `388M` of it tree-sitter grammars with no way to omit the
  languages this fleet does not write, because npm installs every declared
  dependency of the package. About 5.5 GB across fourteen checkouts. It is
  recorded as a real cost rather than defended: the image alone satisfies every
  other part of this ADR, and dropping the pin is a one-line revert in the merge
  templates if the price is judged too high.
- `harness/graft.py` is now the only place a third-party version is declared in
  this repository. A future tool that needs the same treatment has a precedent
  and a home.
- **DESIGN.md section 9's reason for keeping the generator out of the graph was
  false.** It said "graft builds a code graph for PHP and JavaScript, and the
  generator is Python". graft parses Python at full fidelity — twenty-three
  languages, since 0.21.1. The decision stands on the reason that was always
  doing the work (the generator's navigation is its `AGENTS.md`, its Layout
  table and its suite), and section 9 says so now.

## Rejected alternatives

**Keep the host exemption and fix only the skills.** The smallest change, and it
would have worked. It leaves a second toolchain that the projects do not have, in
the one place this design called an exception, and it is slower — the trade the
exemption was written for no longer exists.

**`npx -y @nanonets/graft` per invocation.** No install, no image, and every
query pays a registry check or a cache lookup. It also puts the version in the
command line rather than in a lockfile, which is the drift this ADR exists to
prevent.

**Pin only in the image.** Cheapest by 5.5 GB, and it breaks DESIGN 0 for the
developer who clones one plugin. Recorded here because it is the alternative the
cost of the pin makes attractive.

**Pin only per project, no image.** Then twelve of fourteen projects need an
`npm install` before they can answer a query at all, and the runtime has to fail
where it used to work.

**Fork the `Dockerfile.example` DDEV ships.** DDEV ignores a second file and
reads only `web-build/Dockerfile`; the example stays where it is, untouched.
