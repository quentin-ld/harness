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
