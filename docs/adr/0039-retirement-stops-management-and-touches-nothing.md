# ADR 0039 — retirement stops management and touches nothing

Status: accepted
Relates to: DESIGN.md sections 0 and 10; `harness/registry.py`; `harness/rollout.py`; `harness/cli.py`; `docs/theme-pilot-stage-4.md`; ADR 0002, ADR 0029, ADR 0035

## Context

The registry finds twelve projects: four plugins and eight themes. The stage-4
survey's "all ten" themes are eight surviving checkouts — `anrh-theme` and
`tdf-theme` were renamed out after the pilot — and the owner's fleet is now
`updatronix`, `updatronix-pro`, `zenpress`, and one scaffolded block theme
(ADR 0040). Reaching it retires nine repositories that exist on this machine:
the eight theme checkouts, and `peashup-ai-product-manager`, which the fleet
list no longer names.

These are live client projects. `holdmywp-theme` is the live theme of
holdmywp.com, deployed under the directory name `holdmywp` (ADR 0029), and its
authoritative checkout is the site-root copy — `[checkouts]` deliberately does
not name it. Nothing in a retired repository may be destroyed, moved, renamed
or stripped: an edit there is an edit to a client's live site, and the
acceptance for this decision is a diff of every retired repository that shows
zero changes.

What the harness does to a managed project, all of which must stop:

- **discovery** picks it up (`registry.authoritative_roots` — `.git` plus a
  readable header, minus `IGNORED_DIRS`);
- **sync** writes into it, bare up to the rollout stage, named beyond it;
- **gates** hold it: `tests/test_fleet_state.py` runs `GATE_CHECKS` over every
  project the registry returns, and `harness lint` loops the same list;
- **reports** describe it: `doctor` findings, the replica scan, the site
  control plane's fleet table, and `projects`.

DESIGN section 0 already carries the fact that makes the mechanism cheap: a
project never depended on this repository. Everything a retired project has —
`bin/harness`, the hooks, the skills, the configs — is materialised and
committed inside it and works standalone. The generator is not a runtime
dependency it can lose.

## Decision

**Retirement is declared in the generator, in `rollout.toml`, and the
generator stops writing, gating and reporting. Nothing is written into any
retired repository, ever.**

1. `rollout.toml` gains a `[retired]` table of slugs. It is the only place
   retirement lives, because it is the only place fleet membership is already
   declared, and because it is the one file retirement can change without
   touching a project. Stages 4 and 5 empty out into it: their slugs move to
   `[retired]`, the stage keys go, and `current` becomes `3` (the highest
   stage that still names a project). `peashup-maintenance-mode` is deleted
   rather than retired — it never existed, and retiring a repository that was
   never created would be a record of nothing.

2. **Discovery excludes retired slugs.** `load_projects` filters them out the
   way it filters `IGNORED_DIRS` today, but for a different reason and in a
   different place: `IGNORED_DIRS` is third-party code that was never a
   project; a retired slug *was* a project and stopped being managed. The
   retired set is read from the rollout, one source of truth, so a slug
   removed from `[retired]` returns to the fleet on the next command —
   un-retiring is deleting one line, which is the reversibility the owner's
   starting position asked for.

3. **A named run refuses a retired slug.** `sync --project <retired>` and
   `doctor --project <retired>` error rather than defer, naming the ADR and
   the one-line un-retire. `--all` does not reach them either: `--all`
   overrides the *order*, not retirement. A retired slug in `[checkouts]` is
   an error at load time, the same way a checkout for an unscheduled slug is
   (ADR 0035) — a declared path for a project nobody may write is a stale
   declaration.

4. **`projects` and `doctor` say something true.** `projects` prints the
   managed projects, then a `retired (not managed): …` line naming them. 
   `doctor`'s header becomes `N adopted, D deferred, R retired · rollout
   stage X`, and a retired section lists each slug once with one sentence a
   reader can act on:

   > `holdmywp-theme`: retired (ADR 0039) — not synced, not gated, not
   > reported on; the toolchain inside it stays in place and works standalone;
   > un-retire by removing the slug from `[retired]` in rollout.toml.

   No findings are raised against a retired project, its replica lines
   disappear from the report, and it is never counted as a broken or drifted
   replica. Its other checkouts — holdmywp.com's deployed `holdmywp` — stop
   being fleet facts: the fleet no longer manages the repository, so a
   second copy of it is none of its business. Silence about them is the truth
   now, and the retired section is what says so.

5. **The generated files stay, inert.** No marker is written into a retired
   project (a marker is a write, and the acceptance is zero diff), no files
   are stripped, no hooks are unwired. `core.hooksPath` is local
   configuration, so the hooks a retired project already has keep firing on
   its own commits, and the gates they run still work — section 0 is the
   guarantee, and sabotaging a working toolchain to make retirement look
   cleaner would break exactly the promise this harness is built on. What
   stops is *this repository's* half: `test_fleet_state.py` no longer holds a
   retired project to `GATE_CHECKS`, `harness lint` no longer loops it,
   `doctor` no longer inspects it, `sync --check` no longer sees it.

6. **The manifests inside retired projects are frozen records.** Nothing
   reads them again; nothing deletes them. A retired repository that is ever
   un-retired resumes with its manifest as it was left, and `sync --check`
   reports the drift the retirement froze — which is the correct resumption
   behaviour, not a defect.

## The one defect that leaves with them

`holdmywp-theme` carries **35 `WordPress.WP.I18n.TextDomainMismatch` findings**
(theme-pilot stage 4: 358 WPCS findings remained after `phpcbf`, and those 35
are the real-defect residue). They are reported to the owner here and are not
fixed by this decision: fixing them is a write into a live client repository.
After retirement, the generator's gates no longer hold that project, so nothing
in this repository will surface them again; the project's own wired hooks
still lint its own commits, standalone, per point 5.

## Consequences

- The fleet is three projects until the scaffolded theme exists (ADR 0040),
  four once it does. Every count that claims a fleet size — the layer diagram
  in DESIGN section 1, `AGENTS.site.md`'s `{{FLEET_COUNT}}`, the `fleet` skill's
  routing table and its near-duplicate warnings, `docs/TOOLCHAIN.md`'s raise
  process — is corrected in the same commit, with `tests/test_doc_claims.py`
  reading the new truth from the registry.
- `tests/test_fleet_state.py`, `tests/test_no_generator_leak.py`'s fleet half
  and `SourceShipsSomewhereTest` all walk `load_projects`, so they
  automatically stop reading retired projects. That is deliberate, and this
  ADR is the record: a leak inside a retired project would have no actor, because
  the generator has no write path to fix it — the files were clean at
  retirement or they were not, and either way retirement froze them.
- The replica cache (`registry.py`) keeps entries for checkouts that are no
  longer reported; the cache is keyed by what a walk finds and prunes itself
  of what it does not.
- Retirement is per-repository, not per-directory: a retired slug whose
  checkout is renamed on disk returns as an unmanaged discovery (a new slug
  nobody scheduled), not as the retired project. `IGNORED_DIRS` is not
  involved and does not change.
- The site control plane is regenerated once (`sync --site-only`) after the
  retired table lands, so the fleet table and the skills stop routing agents
  to projects the generator no longer manages.

## Rejected alternatives

**Add the retired slugs to `IGNORED_DIRS`.** The list means "third-party code
that happens to live in the tree" — `homey`, `generatepress`, `akismet` — code
the harness never managed. Conflating "never ours" with "was ours, no longer
managed" puts client history in a frozenset of vendor names, gives it no
`doctor` sentence, no un-retire path and no ADR reference, and makes the
retirement invisible rather than truthful.

**Write a `.harness/retired` marker into each project.** A marker is a commit
in a live client repository, which violates the zero-diff acceptance before
it does anything else. It also says nothing the generator cannot say better
from its own file, and it would need nine writes to record a fact that is one
table in `rollout.toml`.

**Move the checkouts out of `wp-content/`.** The one guaranteed way to break
`holdmywp.com`: the deployed directory name is load-bearing (ADR 0029's
`.harness/archive` exists for exactly that), the site reads its themes from
`wp-content/themes/`, and the goal states no move and no rename. Moving is
also the least reversible option available — a path change on a live site
cannot be reverted by deleting a line from a TOML file.

**Strip the toolchain from the retired projects.** The most "thorough" option
and the worst: it writes nine repositories' worth of deletions into live
client checkouts, breaks the standalone toolchain a developer cloning one of
them relies on (section 0), and destroys the reversibility that makes
retirement safe to do at all. Inertness is not untidiness; it is the
mechanism.

**Keep managing them at a frozen stage.** A stage nobody advances through, a
`doctor` that reports nine projects nobody may write to, and gates that fire
on repositories whose findings nobody is allowed to fix. That is a fleet that
looks managed while being unable to act, which is worse than an honest
retired section.

## Proof

```bash
$ ./bin/harness projects
wp-harness 0.1.0 — 3 project(s) under /home/quentin/_DDEV/_harness
  updatronix                   plugin  domain=updatronix             php>=8.1   4e8be5b
  updatronix-pro               plugin  domain=updatronix-pro         php>=8.1   3177c59
  zenpress                     plugin  domain=zenpress               php>=8.1   0d01d37
  9 retired, not managed (ADR 0039): atelierdudome-theme, holidayinarles-theme,
  le-bal-des-temps-daeli-theme, trolinenn-theme, peashup-theme, basecoat,
  basecoat-gp, holdmywp-theme, peashup-ai-product-manager

$ ./bin/harness doctor
wp-harness doctor — 3 adopted, 0 deferred, 9 retired · rollout stage 3
  … the retired section, one line per slug, no findings, no replica lines …

$ ./bin/harness sync --project holdmywp-theme
error: holdmywp-theme is retired (ADR 0039) — not synced, not gated, not
reported on. Remove its slug from [retired] in rollout.toml to manage it again.

$ for slug in atelierdudome-theme holidayinarles-theme \
              le-bal-des-temps-daeli-theme trolinenn-theme peashup-theme \
              basecoat basecoat-gp holdmywp-theme peashup-ai-product-manager; do
    git -C wp-content/*/"$slug" status --porcelain | wc -l; done
0 0 0 0 0 0 0 0 0

$ ./bin/harness sync --site-only   # the control plane re-renders: 3 repositories
$ python3 tools/run-tests.py
19 module(s), 889 test(s), 24.8s with 4 worker(s)
OK
```

The nine zero-diff counts above are the acceptance: retirement wrote
nothing, moved nothing, renamed nothing — including `holdmywp-theme`, whose
authoritative checkout this is and whose 35 text-domain findings are reported
to the owner rather than fixed.
