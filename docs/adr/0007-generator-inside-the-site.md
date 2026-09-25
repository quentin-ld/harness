# ADR 0007 — the generator lives inside the site it generates

Status: accepted
Relates to: DESIGN.md sections 0 and 1

## Context

The generator was a checkout at `~/_DDEV/harness` and the site it works on was
a different directory, `~/_DDEV/_harness`. Two paths that differ by one
underscore, and everything worth editing was in the one nobody was looking at.

The cost was not cosmetic. The work happens inside the site's workspace, so
every operation on the generator crossed a boundary: a write needed an
explicitly granted path, a command needed an absolute path typed out in full,
and `../harness` versus `./wp-content/themes/peashup-theme` had to be held in
mind at the same time. Worse, it made the generator easy to forget. Four of the
thirteen projects still carry the pre-harness layout, and the reason is that
looking at the fleet and looking at the thing that generates the fleet were two
different places.

## Decision

The generator is a repository at `~/_DDEV/_harness/harness` — inside the site,
one level above `wp-content/`, a sibling of the fleet rather than part of it.

One workspace now contains the generator, the site, and every project it
generates. `bin/harness sync`, `doctor` and the test suite were checked from
the new location before anything else was changed: all three are location
independent, because `sources/` is resolved relative to the Python package and
projects are discovered through `wp-content/`, not through the generator's own
path.

Sibling and not child, deliberately. Project discovery reads
`wp-content/plugins` and `wp-content/themes`; a generator below either would be
found as a project. At the site root it is found as nothing, which is correct,
and `rollout.toml` never lists it.

## Consequences

**The site now serves the generator.** It is inside the web root, and nginx
served it: `harness/DESIGN.md` and `harness/rollout.toml` both answered 200.
`.ddev/nginx/harness.conf` returns 404 for `^~ /harness/`. `^~` rather than a
plain prefix on purpose — `location ~ \.php$` would otherwise win, and the
generator's `.php` files under `sources/` are templates, not scripts anyone
should be able to execute.

**The generated runtime no longer names a path at all.** DESIGN.md section 0
says projects never reference the generator, and one place was quietly
breaking it: `fail "… run harness sync from ~/_DDEV/harness"` in
`bin/harness`, shipped into every project. A rule that survives everywhere
except in an error message is a rule that has already been relaxed. It now
says "from the generator repository", which is true for the owner and
meaningless to a developer who only has one project — as it should be.

**The move is not itself a project change.** No project file was regenerated
because of it beyond that one string. If a future move *does* require touching
projects, that is evidence the boundary is wrong again.
