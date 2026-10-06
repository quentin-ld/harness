"""graft: the one third-party tool the harness installs, and where its pin lives.

graft builds the code graph an agent reads before it reads source, and this
fleet uses it from two places at once:

- the **runtime**, which resolves it inside the project's container and answers
  `bin/harness graft ask "…"` there; and
- each **project's `package.json`**, where the same version is a declared
  `devDependency`, so a developer who clones one project alone gets a graph
  without the DDEV image and the version the project is tested against is
  recorded in the project.

Two destinations, one declaration: the version is written here and rendered into
both, because a package pin that is copied into a Dockerfile is a second
declaration, and the whole point of the pin is that the binary which answers a
query is the binary the project asked for.

The npm package is `@nanonets/graft`. Its repository moved to `trailhq/Graft`,
and the npm name did not follow it — `npm view @trailhq/graft` is a 404, which is
the mistake this comment exists to stop someone repeating.

`GRAFT_REQUIREMENT` is exact rather than a range on purpose. The graph format is
versioned and local: a project whose lockfile says `^0.21.1` and whose container
runs `0.24.0` would be readable only by accident.
"""

from __future__ import annotations

GRAFT_PACKAGE = "@nanonets/graft"
GRAFT_VERSION = "0.21.1"

#: What `npm install -g` takes.
GRAFT_SPEC = f"{GRAFT_PACKAGE}@{GRAFT_VERSION}"

#: What a project's `devDependencies` records.
GRAFT_REQUIREMENT = GRAFT_VERSION
