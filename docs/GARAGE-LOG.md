# Garage log

One entry per passage, newest last. The protocol is in `GARAGE.md`; this file is
the record of what actually went through it. An entry that cannot fill a line
says why — a missing proof is a finding, not a formatting choice.

## Entry template

```markdown
### <slug> — YYYY-MM-DD

- **Kind:** plugin | theme
- **Checkout:** `<path>` — branch `<branch>`, commit `<sha>`
- **Work:** factory-driven | project-driven | both
- **Proofs:** `sync --check` <result> · `doctor` <result> · `verify` <result> ·
  `git status` <result>
- **Harvested:** what moved to `sources/`, with the ADR that records it
- **Stayed specific:** what did not generalize, and why
- **Rollback:** `<from>..<to>`, and the one command that reverses it
```

## Passages

### zenpress — 2026-11-01

- **Kind:** plugin
- **Checkout:** `/home/quentin/_DDEV/_harness/wp-content/plugins/zenpress` —
  branch `main`, commit `7d52bfa`
- **Work:** factory-driven (mirror retirement, generated block) and
  project-driven (AGENTS delta, docs skeleton)
- **Proofs:** `sync --check` `in sync.` · `doctor` only the `replicated at`
  line · `verify` green (WPCS, PHPStan 92 files, ESLint, Stylelint, build,
  integration 10 tests/185 assertions) · `git status` clean
- **Harvested:** ADR 0036 (the mirror has no subject); `sync --prune` and the
  unmanaged-file doctor report (phases 1–2); the AGENTS block no longer lists
  `.reasonix/`
- **Stayed specific:** the AGENTS delta wording, the `workflow.md` command
  table, the `docs/user/` skeleton, and the `docs/user/` negation in
  `.gitignore`
- **Rollback:** `git revert 7d52bfa` in zenpress; the factory changes are in the
  `harness/` tree

### updatronix + updatronix-pro — 2026-11-01

- **Kind:** plugin and add-on
- **Checkouts:** `_DDEV/updatronix/wp-content/plugins/updatronix` — branch
  `chore/harness-cleanup`, commit `66cf382`; `_DDEV/updatronix/wp-content/
  plugins/updatronix-pro` — branch `chore/harness-cleanup`, commit `4e561fe`.
  Both forked from `major/wpds` (`9622beb` / `94506cc`), which is untouched.
- **Work:** factory-driven (mirror retirement, generated block) and
  project-driven (AGENTS delta, docs skeleton, runtime warning policy)
- **Proofs:** `sync --check` `in sync.` (both) · `doctor` only the
  `replicated at` lines · `verify` green (updatronix: WPCS, PHPStan 45 files,
  build, unit 346 tests/1583 assertions; Pro: WPCS, PHPStan 60 files, build,
  unit 488 tests/1812 assertions) · `git status` clean (both)
- **Harvested:** ADR 0036; the `--warning-severity=0` fork was resolved without
  a fleet change because the seeded `.config/phpcs-project.xml` already carried
  `ignore_warnings_on_exit` and `warning-severity`; `prune_decision` now drops
  an entry whose file is already absent, so the eleven mirrors removed by hand
  were dropped instead of kept as errors
- **Stayed specific:** the updatronix/Pro AGENTS delta wording, the Pro
  inheritance note, the test-book scripts in `package.json`, the Pro
  `package-lock.json` refresh, and the `.cache/wp-tests/tmp` fixture checkouts
  the doctor lists as replicas
- **Rollback:** `git revert 66cf382` in updatronix and `git revert 4e561fe` in
  updatronix-pro; `major/wpds` is the untouched base

### Fleet sync — 2026-11-01

- **Scope:** the 12 explicit slugs, in two `sync --prune --project` passes: the
  DDEV-only runtime and the mirror retirement, then the `docs/user/` seed,
  `bin/harness docs check` and the `user-docs` skill.
- **Branches:** `main` for the ten plugins and themes; `major/wpds` for
  updatronix and updatronix-pro. Their `chore/harness-cleanup` branches were
  fast-forwarded into `major/wpds`, and the checkouts now sit there (tips
  `d4888d9` and `e055311` at the time of the sync).
- **Proofs:** `sync --check` in sync for the 12 and the site; `doctor` without
  an unmanaged generated file; updatronix 346/1583, Pro 488/1812, zenpress
  10/185, peashup-ai 300/2146; the eight themes lint green.
- **Not passed:** the nine non-pilot projects are synced, not garaged; their
  `AGENTS.md` prose is still the older one.
- **Integration:** peashup-ai (3/41) and peashup-theme (3/9) were rebased onto
  `origin/main`. peashup-ai's two harness-only drifts (`bin/harness`,
  `package.json`) were resynced and committed as `65ff214`; peashup-theme was
  already in sync after its rebase.
- **Replicas:** the site copies of updatronix and updatronix-pro are behind
  their declared checkouts; they are read-only replicas and are not pushed.

### Fleet sync — 2026-12-10

- **Scope:** the twelve explicit slugs in one `sync --prune --project` pass plus
  the bare site pass, rolling out ADR 0038: the control plane at
  `<site>/.agents/skills/`, the runtime PCP exclude list without `.reasonix`,
  and the `humaniseur-fr` wording. The dead `.reasonix/`, `.reasonix` and
  `reasonix.toml` lines were dropped from each project's `.gitignore` and
  `.distignore` by hand — the `lines` class never removes, and the templates no
  longer carry them.
- **Branches:** `main` for the twelve and the factory.
- **Proofs:** `sync --check` in sync for the twelve and the site; `doctor` with
  no finding other than `replicated at`; the five declared checkouts pushed
  green through the pre-push gate.
- **Replicas:** the site-root copies are synced and committed locally
  (`chore(harness): sync generated output`, five files each) and are not
  pushed — the standing doctrine.
- **Left:** `peashup-maintenance-mode` is not managed and still carries a
  `.reasonix` line in its `.gitignore` beside uncommitted work; it is the
  owner's to clean.
