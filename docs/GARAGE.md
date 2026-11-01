# The garage — one project in, one project out

The harness already has what a garage needs: a manifest that says what it owns,
`sync --check` for the blast radius, `sync` for the write, and each project's
`bin/harness verify` for the proof. What was missing was the order they are
used in, and the record of what came back.

A project enters, is upgraded, and leaves with four proofs. Nothing else
changes: no site is created, no repository moves, and the mirror stays until its
replacement is proved.

## The four proofs

A project has left the garage only when all four are true:

1. `./bin/harness sync --check --project <slug>` prints `in sync.`
2. `./bin/harness doctor --project <slug>` reports no finding other than a
   `replicated at` line; a replica is information, not a failed exit.
3. `<checkout>/bin/harness verify` is green.
4. `git -C <checkout> status --porcelain` is empty.

The doctor line `authoritative: <path>` names the checkout all four were read
from. A declared checkout is the authority; the site-root copy is a replica.

## The ten steps

### Entry

1. **Name the project.** Read its `AGENTS.md` and `workflow.md` before anything
   else. If the request does not name one, ask once; a change applied to the
   wrong checkout is a rollback, not a typo.

2. **Record the baseline.** Branch, `git log -1`, `git status -sb`, the manifest's
   `harness_version` and `commit`, and the result of `bin/harness verify`. The
   baseline is what makes "nothing broke" a claim instead of a hope.

3. **Measure the gap.** From the factory checkout:

   ```bash
   ./bin/harness doctor --project <slug>
   ./bin/harness sync --check --project <slug>
   ```

   Neither writes. Keep both outputs in the task file.

4. **Classify the work.** It is factory-driven, project-driven, or both. The
   three kinds are below, and mixing them in one commit is how a template change
   becomes untraceable.

5. **Open the task file.** `.agents/tasks/YYYY-MM-DD-garage-<slug>.md` with the
   goal, the observed drift, the commits planned, the gates, and the rollback.
   The task file is the contract the next session resumes from.

### Upgrade

6. **One subject per commit.** Factory-driven work changes `sources/`, runs the
   generator suite, then `./bin/harness sync --project <slug>`. Project-driven
   work is edited in the project. If the project's change generalizes, it is
   harvested before the commit that sends it to a second project.

7. **Prove each commit.** After the project-side commit, `bin/harness verify`.
   After the factory-side commit, `sync --check` for the named project. A red
   gate is the next work item, not a note for later.

### Exit

8. **Run the four proofs.** If a generated file is no longer managed,
   `./bin/harness sync --prune --project <slug>` removes it, but only when the
   manifest proves the harness wrote it and nobody edited it since. A refusal
   means a person decides.

9. **Write the log entry.** Append to `docs/GARAGE-LOG.md`: the project, the
   branch and commit, the four proofs, what was harvested, and what stayed
   specific.

10. **Only then does the next project enter.** A pattern proved once is promoted
    to `sources/` before it is repeated. That is the rollout rule applied per
    change instead of per stage.

## The three kinds of work

**Factory-driven.** The template moved; the project is behind. Fix `sources/`,
run `python3 -m unittest discover -s tests -t .`, then
`./bin/harness sync --project <slug>`. Never copy a generated file from one
project to another by hand: that is drift nobody will notice until it breaks a
build.

**Project-driven.** The project needs something the factory does not have.
Build it in the project first. If it generalizes, harvest it: change `sources/`,
add an ADR, and let the sync carry it. If it does not, say so in the log and
leave it in the project.

**Both.** Split the commits. The factory change lands first and is synced; the
project's own part follows. A single commit that changes both is a commit whose
rollback is a guess.

## Syncing the fleet

A bare `sync` writes the site-root copy of every project. For a fleet pass, name
every project explicitly, because `updatronix` and `updatronix-pro` live in
their declared checkouts and `--all` would write the site copies instead:

```bash
./bin/harness sync --prune --project \
  peashup-ai-product-manager updatronix updatronix-pro zenpress \
  atelierdudome-theme basecoat basecoat-gp holdmywp-theme \
  holidayinarles-theme le-bal-des-temps-daeli-theme peashup-theme \
  trolinenn-theme
```

`--prune` removes the stale `.reasonix` mirrors; a refusal means a file was
edited after the manifest was written, and a person removes it deliberately.
Never use `--all` for this fleet: it resolves the site-root copies for the two
plugins, which are replicas, not the WPDS checkouts.

## Harvest before broadcast

A pattern proved in one project is promoted to `sources/` and recorded in an ADR
**before** a second project receives it. The reverse direction is not a copy: the
factory's source changes, and the project re-renders. A change that only makes
sense for one project stays there and is named in the log.

## Rollback

- **Factory commit:** `git revert <sha>`, then `./bin/harness sync --project
  <slug>` to put the project back on the reverted template.
- **Project commit:** `git revert <sha>`. A file removed by a prune comes back
  with `git checkout <sha>^ -- <path>`.
- **Worktree:** `git worktree remove <path>`, then `git branch -D <branch>`.
- **Never** `git reset --hard` on a checkout with uncommitted work.
- **A refused prune is not a failure to work around.** The file was edited after
  the manifest was written; the operator decides whether to keep it, re-record
  it, or remove it deliberately.

## What the three passages taught

Three projects went through the protocol before the factory changed further:
zenpress, then updatronix and updatronix-pro together. Their entries are in
`GARAGE-LOG.md`.

- **The mirror retirement is proved.** Reasonix reads `.agents/skills`; the
  second copy was deleted on all three, and `/garage` routed to the project's own
  file in each passage. The `mirror` class stays in the vocabulary.
- **A project may carry a fork in a generated file.** Updatronix's runtime had
  `--warning-severity=0`, which the factory lacks. The fork was resolved by
  reading the project's seeded `.config/phpcs-project.xml`: it already carried
  `ignore_warnings_on_exit` and `warning-severity`, so the factory runtime could
  replace the file without losing the gate. When a fork has no project-owned
  home, harvest it before syncing.
- **A refusal is a decision, not an error.** Eleven pro mirrors had been edited
  after the manifest was written; the prune refused them. They were removed by
  hand, and `prune_decision` now treats an absent file as prunable so the entry
  can be dropped. A prune that guesses is a prune that loses work.
- **The `.cache` replicas are noise.** `doctor` lists the test library's
  temporary git repositories under `.cache/wp-tests/tmp` as replicas. They are
  fixtures, not checkouts. A future change should skip `.cache/`,
  `node_modules/` and `vendor/` in the replica walk; it is not done here.

## Decisions left for the next pass

- **LocalWP.** Removed in ADR 0037. The runtime is DDEV, then host, and the
  registry no longer scans `~/Local Sites`; this pass carries the DDEV-only
  runtime to every project.
- **`harness garage <slug>`.** The manual checks were enough for three
  passages. Revisit if the four proofs become error-prone.
- **`docs check`.** The user-docs spaces exist but carry no pages. The gate waits
  for the first real page.
- **The other nine projects.** `doctor` reports their unmanaged `.reasonix`
  mirrors. They enter one at a time; never run a bare `sync --prune`.
