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

### Toolchain floor and reconcile — 2026-12-10

- **Scope:** the twelve explicit slugs: the PHPStan family lock repair, the
  findings the repaired analyser surfaced, and the reconcile of every copy to
  pushed `main`.
- **Root cause:** the locks carried phpstan 2.2.16 with
  phpstan-deprecation-rules 2.0.5, whose `rules.neon` references
  `PHPStan\Rules\Deprecations\DeprecatedScopeHelper` — absent from 2.2.16 — so
  every cold PHPStan run failed at container compile; the green gates before
  this were passing on warm October containers only. The locks move to the
  family's published maximum — phpstan 2.4.0, deprecation-rules 2.0.7,
  strict-rules 2.1.3, phpstan-wordpress 2.0.5 — with the `composer.json` pins
  unchanged (`^2.1`/`^2.0`), lock-only.
- **Findings surfaced and settled:** updatronix: one `cast.useless` on
  `DateTimeImmutable::getTimestamp()` — the cast is dropped (`fb44043`).
  holdmywp-theme: 29 in the 2.6.x pattern library, all behaviour-neutral —
  11 `echo (int) hmwp_translated_id()` casts (useless to strict-rules, but
  also the WPCS-sanctioned output escaping) became
  `echo absint( hmwp_translated_id() )`, the one idiom both tools accept;
  18 `esc_url( get_permalink() )` calls, where `get_permalink()` is
  `string|false` and PHP already coerces `false` to the empty string inside
  `esc_url()`, got an explicit `(string)` cast stating what the runtime does
  (`21a29d1`). The `#SOLIW_functions#` ignore stays: the push gate analyses
  the WooCommerce templates that call the licence plugin, so the pattern is
  exercised on every gate run — an ad-hoc run over the narrower neon
  `paths:` reports it unmatched because that run never reaches the templates,
  which is the run being narrower, not the entry being dead.
- **Pushes:** the twelve, each through its pre-push gate — updatronix
  `fb44043`, updatronix-pro `74731ef`, zenpress `f634684`,
  peashup-ai-product-manager `e883c4f`, peashup-theme `b2924ad`,
  atelierdudome-theme `513fa28`, basecoat `47d6e10`, basecoat-gp `7f07307`,
  holidayinarles-theme `6d344ee`, le-bal-des-temps-daeli-theme `eda557e`,
  trolinenn-theme `fb88371`, holdmywp-theme `21a29d1`.
- **Reconcile:** the five declared projects' site-root copies were reset to
  `origin/main` — their sync surfaces were content-equal, so the local sync
  commits were redundant. holdmywp-theme's site-root copy turned out to be a
  stale replica, not an authoritative line: its origin had moved 56 commits
  ahead (Releases 2.6.0–2.6.3) while the copy's tracking ref was stale, and a
  push was rejected `fetch first` rather than overwriting the owner's line.
  It was reset to `origin/main`, resynced (two files), the toolchain re-applied
  on the real base, and pushed. The "theme copies are authoritative" doctrine
  no longer holds for holdmywp-theme; its site-root copy is a replica like the
  declared five, and any future stale-`origin/main` reading must `git fetch`
  before trusting `behind 0`. The `holdmywp.com` live checkout ff-pulled to
  `21a29d1`; its two 755→644 mode-only changes under `tools/` were restored.
- **Proofs:** `sync --check` `in sync.` bare and for the twelve; `doctor`
  exit 0, no DIVERGED — only `replicated at` lines, all same-commit.
- **Untracked:** the release line had committed two `.agents/notes/` files
  against the repository's own `.gitignore` (`2026-11-13-pods-migration.md`,
  `2026-11-17-en-maintenance-refurbishment.md`); the factory's fleet-state
  gate rejects a tracked-but-ignored mirror, so they left version control in
  `4ae3e5e`. The content stays on disk everywhere it matters: ignored on the
  site-root copy, and restored from history as ignored copies on the live
  checkout after its pull deleted its tracked ones.
- **Left:** `peashup-maintenance-mode` remains unmanaged with its `.reasonix` line and
  uncommitted work. `peashup-ai`'s `composer audit` reports one high advisory
  on `symfony/filesystem` (CVE-2026-135803); the owner takes advisories via
  Dependabot. An untracked `.agents/scripts/` sits in the live checkout.
- **Rollback:** revert the toolchain commit in each repo (for holdmywp-theme,
  `git revert 21a29d1`); the replicas undo with
  `git reset --hard <old-tip>`.

### Security sweep and the last Reasonix line — 2026-12-10

- **Scope:** the three decisions the toolchain passage left open, taken on the
  owner's standing authorization.
- **Reasonix:** `peashup-maintenance-mode` carried the fleet's last trace — a
  `.gitignore` whose only line was `.reasonix`. The file went with the line
  (`9393ca9`, pushed); the release-prep WIP in `peashup-maintenance-mode.php`
  and `languages/` was left uncommitted where the owner left it.
- **Audit:** the peashup-ai advisory was not alone — `composer audit --locked`
  over the twelve found `symfony/filesystem` v8.1.6 (CVE-2026-135803, high)
  everywhere and `composer/composer` 2.9.3/2.10.3 (six to twelve advisories)
  in nine. All sit in `packages-dev` behind wp-cli/package-command and
  infection. Each repo got a lock-only
  `composer update <affected> --with-all-dependencies` — composer/composer to
  2.11.4, symfony/filesystem to v8.2.1, pins untouched — and a
  `chore(security): clear the composer audit advisories` commit: trolinenn
  `ba692a5` (proved first, solo, so the gate validated the new toolchain
  before the batch), then updatronix `4e8be5b`, updatronix-pro `3177c59`,
  zenpress `0d01d37`, peashup-ai-product-manager `838e5ac`, peashup-theme
  `8a79e4d`, atelierdudome-theme `f0ee145`, basecoat `54a91c0`,
  basecoat-gp `9dd3201`, holidayinarles-theme `668b468`,
  le-bal-des-temps-daeli-theme `d8815ee`, holdmywp-theme `5ccbe01` — all
  pushed green through the pre-push gate.
- **Notes and scripts:** the two untracked `.agents/notes/` files stay
  untracked (the doctrine the previous passage enforced); the live
  checkout's `.agents/scripts/taxonomy-repair.php` stays exactly where it
  is — the owner's 2026-11-23 taxonomy-repair runbook invokes it by path
  (`bin/harness wp --user=1 eval 'require ".agents/scripts/…"'`), so it is
  live tooling, not residue, and its untracked `??` is the honest state.
- **Reconcile:** the five declared replicas were reset to the new
  `origin/main`; the `holdmywp.com` live checkout ff-pulled to `5ccbe01`.
- **Proofs:** `sync --check` `in sync.` bare and for the twelve; `doctor`
  exit 0; `composer audit --locked` clean in all twelve.
- **Rollback:** revert the `chore(security)` commit in each repo; the
  replicas undo with `git reset --hard <old-tip>`.
