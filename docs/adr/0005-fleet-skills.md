# ADR 0005 — fleet skills, and where a distilled skill lands

Status: accepted
Relates to: DESIGN.md sections 7 and 10, D2 and D5

## Context

Two frozen decisions met on a missing piece of plumbing.

**D5** asked for skills discovered on skills.sh to be distilled for these
projects. The pipeline existed — search, quarantine, deterministic scan, brief,
`promote` — but `promote` pointed at an `--agents-dir` and nothing consumed it.

**D2** asked for `.agents/skills/` to be canonical and `.reasonix/skills/`
generated from it. That worked, but only for skills somebody had already
hand-written **in the project**. Nothing could produce `.agents/skills/`
itself, so a skill distilled once had no path to the other twelve projects.

The question the two decisions left open: is a skill that applies to every
project a *project* file or a *harness* file?

## Decision

**Fleet skills are authored in `sources/skills/<name>/SKILL.md` and synced into
every project as class `owned`.**

- `owned`, not `mirror`, and not hand-written per project. A fleet skill that
  differs between projects is not a fleet skill; alignment is the whole point.
- Project-specific skills keep working exactly as before: hand-written in
  `.agents/skills/`, mirrored into `.reasonix/skills/`, never touched by the
  generator. The rule is now explicit: **if it must agree everywhere it lives in
  `sources/`; if it is about one project it lives in that project.**
- A distilled skill reaches the fleet by being promoted into `sources/skills/`,
  at which point it is a fleet skill like any other and the provenance in
  `distilled/<name>.md` is its record of where it came from.

**Mirrors read what the current run has already produced, not the disk.**

`for_project` orders fleet skills before mirrors, and `sync_root` keeps a
`written` map keyed by destination. A mirror whose canonical file is itself
generated is resolved from that map.

Without it: a newly declared fleet skill made its own mirror fail with "missing
project file", and in `--check` mode it failed **permanently**, because nothing
is ever written. Ordering alone was not enough — it fixes the write path and
does nothing for the check path.

## Consequences

- `updatronix` and `updatronix-pro` now carry eight skills: seven hand-written
  in the project, one from the fleet. The first `mutation-testing` skill is a
  real distillate of `trailofbits/skills/mutation-testing`, which targets the
  `mewt`/`muton` tools and was roughly ninety per cent inapplicable here — a
  useful demonstration of what "distil" means and why copying would have been
  worse than not fetching it.
- The site control plane's fleet table depends on the projects' state, and the
  same run changes that state. `cmd_sync` therefore re-discovers before syncing
  the site instead of reusing the list taken at the start. Reusing it produced a
  table that was wrong the moment it was written, and the next `--check`
  reported drift on the site the previous run had just synced.

## Rejected alternatives

**Have `promote` write straight into each project's `.agents/skills/`.** It
would mean writing to thirteen repositories from a command whose input is one
markdown file, with no manifest entry and no way to detect the drift that
follows.

**Make fleet skills `mirror` from the harness repository.** Then a project would
depend on a file outside itself, which DESIGN section 0 forbids.

**Copy the upstream skill verbatim and call it a distillation.** The brief
template already refuses it — `promote` will not accept a document with an
unresolved `TODO(`, and the template's own sections ("what survives", "what is
dropped, and why") make copying an explicit act rather than an oversight.
