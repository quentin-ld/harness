# Running the generator audit — the playbook

Paste this file into a fresh agent session. It is the job. The register it runs
is `docs/AUDIT-TASKS.md` — **read it before your first command**. You are
auditing the generator itself (`~/_DDEV/_harness/harness`), not a project.

---

## 1. Where you are, before anything else

1. **The workspace root is the site, not the generator.** `/home/quentin/_DDEV/_harness`
   is a WordPress install with thirteen git repositories under `wp-content/`.
   The generator is the `harness/` subdirectory, and it is the only repository
   whose own sources you edit. Everything under `wp-content/` is generated
   *from* it.
2. **The host has no Node and no PHP.** Every project command runs through that
   project's `bin/harness`, which resolves DDEV, then LocalWP, then the host.
   `bin/harness doctor` is the answer to "is this tool here", not your `PATH`.
   In the generator, `bin/harness` is a five-line launcher for `python3 -m harness`
   — see B4, which exists because two different programs have that name.
3. **The generator has no remote; the thirteen projects do.** `git push` runs,
   and the credential store cannot be written, so push with an askpass script
   that reads `~/.git-credentials` and never puts the token in argv:

   ```bash
   cat > /tmp/askpass.sh <<'EOS'
   #!/usr/bin/env bash
   case "$1" in
       *[Uu]sername*) sed -n 's#^https://\([^:/]*\):.*#\1#p' "$HOME/.git-credentials" | head -1 ;;
       *[Pp]assword*) sed -n 's#^https://[^:]*:\(.*\)@github\.com$#\1#p' "$HOME/.git-credentials" | head -1 ;;
   esac
   EOS
   chmod 700 /tmp/askpass.sh
   GIT_ASKPASS=/tmp/askpass.sh GIT_TERMINAL_PROMPT=0 \
       git -C <project> -c credential.helper= push
   ```

   `credential.helper=` (empty) resets the helper list, so the store is never
   consulted. **Ask before pushing.**
4. **A long command dies at about two minutes.** Anything that runs a project's
   suite, a `counterfactual`, a `mutation` or a `push` goes in the background and
   is read with the job tool. Do not `sleep` in the foreground to wait for one.

## 2. Read first

| what | why |
|---|---|
| `docs/AUDIT-TASKS.md` | the register; each item's *Done when* is its acceptance test |
| `DESIGN.md` §4, §5, §6 | the gates, the anti-tautology rules, the toolchain |
| `docs/MANIFEST.md` §2, §3, §5 | what a source owns, and the defect table the items come from |
| `harness/inspect.py` | the eighteen checks, `CHECKS`, `FLOOR_CHECKS`, the docstring that counts them |
| `harness/sync.py` | `_write`, the manifest, `mark_drift` — the mechanism every consistency item is about |
| `.githooks/pre-commit` | what the generator's own gate does, which is C5's subject |
| `docs/GATES-ROUND-2-TASKS.md` §0–§1 | the round whose defects R9 and S8 re-found, which C4 is about |

## 3. Order

1. **A1, A2, A3** — the triage. It is cheap, it is measured already, and C5
   cannot be built until A1 and A2 are clean. Do A2 before A1's remaining
   findings: untracking three files settles three of the twenty-one.
2. **B1, B2, B4** — pure consistency, each with a fixture and no fleet work.
3. **B3** — the guard whose subject is already clean. Say so in the commit.
4. **C1, C4** — small, precise guards in the suite and the runtime.
5. **C2, C3** — one document sentence plus a report; one new check.
6. **C5** — last, because it turns the fleet's checks into the fleet's gate and
   is only honest once the fleet is clean.

## 4. Rules that are not negotiable here

- **Sources, never outputs.** `bin/harness`, `sources/common/hooks/*`,
  `sources/php/*`, `sources/skills/*` and the fenced blocks are the sources;
  everything under `wp-content/` is generated. Fix the source, run
  `./bin/harness sync`, commit the source and the regenerated trees together.
- **The generator's own gate.** Before every commit:
  `python3 -m unittest discover -s tests -t .` and `./bin/harness sync --check`,
  both run by `.githooks/pre-commit`. **Every generator commit needs a full sync
  first**, so the projects are dirty while you work and the sync is the last
  thing before the commit.
- **No `--no-verify`.** If a gate is wrong, the gate's source is the fix, in a
  commit of its own, and the message says out loud that the gate was wrong.
- **Measure before and after, and put the numbers in the commit message.** A
  threshold, a cost or a count without a measurement is the defect this whole
  repository keeps producing.
- **One concern per commit**, message in the house voice: what was wrong, what
  the evidence was, what changed, what was measured.
- **Probe, do not assume.** Where the register says a behaviour is right, run it
  and watch it. Where a probe cannot be made cheaply, say so in the commit
  message rather than implying you ran it.
- **A guard's proof is watching it fire.** Break the thing it guards, watch the
  check report it, put it back. A guard whose subject is clean passes for a
  reason you have not tested.

## 5. How an audit actually gets done here

1. **Baseline in the first commit message**: the suite, `sync --check`,
   `doctor`'s findings *counted by category*, and every project's
   `git status -sb`. If any of it is not green, that is the first item.
2. **One item at a time: source, test, sync, commit.** Several items in one file
   is normal; when you want a commit per item, build the intermediates with a
   script rather than by hand — save the finished file, cut the *later* items'
   blocks out by their anchors, assert the suite still passes on the cut, commit,
   then apply the next item's blocks back.
3. **Prove the dangerous paths with a real probe**, in a real project: a
   `counterfactual` sweep is a trailing-space edit on each covered line that
   carries a token, then `HARNESS_MUTATION_BASE=HEAD bin/harness counterfactual`;
   a `mutation` run on the same tree is the other gate and **must be run too**
   (C2).
4. **Sync, then commit per item, then the fleet**, and only commit a project's
   tree once the generator's source is committed: the project commit's message
   names the generator's tip, so it has to exist first.
5. **Keep the scratch out of the repository.** Probes, backups and logs live in
   `/tmp`; a project's `.cache/` is gitignored, so a leftover there is invisible
   rather than harmless.

## 6. Traps that cost time, with the mechanism

- **The file-writing tool writes on the host; the shell's `/tmp` is a session
  directory.** A script saved to `/tmp/x.sh` by the tool is *not* there for
  `bash`. Write scripts with a quoted heredoc (`cat > /tmp/x.sh <<'EOS' … EOS`)
  inside the command that uses them.
- **A revert loop must reverse its own naming.** A sweep that backs files up as
  `"$(echo "$f" | tr / _)"` and restores with `${f//__//}` copies to a bogus path
  and leaves the real file edited *plus* stray files in the project root — which
  the project's own lint then reports as a class-file-name error. Revert with
  `${f//_//}`, and check `git status` for files that should not exist.
- **A sweep's revert must not restore a pre-sweep backup.** If the tree gained
  markers or tests since the backup was taken, restoring it wipes them. Take the
  backup immediately before the probe.
- **`git checkout -- .` throws away the synced generated files.** A project's tree
  carries the round's `bin/harness` uncommitted until the adoption commit;
  restoring the tree reverts it and `sync` will not put it back, because its
  manifest already matches. Restore what you edited.
- **A heredoc that is not quoted runs backticks.** Commit messages containing
  `` `inc/file.php:131` `` execute that path. Write the message with `<<'MSG'`
  to a file, pass it with `-F`, and read it back with `git log -1 --format=%B`.
- **The project's `pre-commit` lints staged files, and WPCS errors are not
  warnings.** The generated ruleset sets `ignore_warnings_on_exit`, so a
  pre-existing unused-parameter warning will not fail your commit — but a
  multi-item array literal on one line is an error, and so is an inline comment
  that does not end in a full stop, which is what a `// counterfactual:
  equivalent — …` marker is. Run `./bin/harness lint` in the project before you
  commit to it.
- **A classification satisfies one gate.** A `// counterfactual: equivalent`
  marker says nothing to Infection, and `@infection-ignore-all` says nothing to
  `counterfactual`. Adding one and pushing runs the other, and the push is where
  you find out.
- **`git add -A` in a project takes whatever else is in the tree.** Another
  session may have run `sync` against a generator checkout you have not read.
  Look at `git status` before you stage, and say in the message what you are
  carrying.
- **`bin/harness suite` prints the suite's name; it does not run it.** Use
  `bin/harness test`.
- **The diff base is the branch's upstream, not `origin/HEAD`**, so
  `HARNESS_MUTATION_BASE=HEAD` is how you scope a measurement to your own edit —
  and `git diff <base>` includes *unstaged* edits, so a temporary edit is enough
  to make a candidate.

## 7. Where to stop and ask

- **A change to the floor** — the level, the packages, or
  `strictRules.booleansInConditions` — is the user's decision. Bring the
  measurement and the two options, not a preference.
- **A change to a check's semantics** where the current behaviour is
  *defensible*: A1's `stale-lock` is the one in this register. Say which way you
  read it and why, or ask.
- **Anything that would alter a project's runtime behaviour** rather than its
  toolchain. A project's tests are its answer; at most a comment in the source.
- **Rewriting history, pushing, or untracking files.** Ask once, early, and say
  what you intend. A commit that has reached a remote is not yours to rewrite.
- **If an item's acceptance test passes on the untouched tree**, the item is
  either already done or the register is wrong. Say which; do not invent a
  failing case to justify the work.

## 8. When you are done

Report, in the register's item order:

- for each item: what changed, where, and the command that proves it — including
  the deliberate break for each guard;
- the measurements, before and after, each in the commit message that made the
  change;
- anything you found that the register does not contain;
- `git log --oneline` for the generator, and every project's branch by name:
  clean or dirty, how many commits ahead of its remote, and whether the remote
  matches;
- what you did not do, and why — an item you left, a route you did not take, a
  rewrite you performed and disclosed.
