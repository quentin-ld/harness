# README alignment program — plan

A single, durable README pattern for every project in the fleet, kept in sync
mechanically. Phase 0 is measured in `docs/README-CONFORMANCE.md`; this document
is the plan and the decisions behind it.

**Status: the plan as planned, kept as written.** Its status line read "Phase 0
complete. No project `README.md` has been edited and no generator source has
changed." That was true when it was written and false from the program's first
commit onward: this is what was planned, not what exists. The outcome is the
contract (`docs/README-CONTRACT.md`), the generated `compat` region and the
check that reads it back (`ADR 0032`), the gate in every project's `pre-push`
(`ADR 0033`), twelve aligned READMEs, and a fleet that reports zero findings.
`docs/README-CONFORMANCE.md` is the same split in two halves: its §1–§6 are the
Phase 0 measurement at `c187d47`, and its §7 says where each of its findings
stands today. The phases below are marked as the record of what each one did.

**This is alignment, not rollback of the harness `rollout.toml`.** The word
"rollout" already means the harness *adoption* order (`DESIGN.md` §10, enforced
by `ADR 0002`). README alignment is a different axis over the same projects.

---

## 1. Decisions

### Taken by the owner

| # | decision |
|---|---|
| D1 | All projects in the fleet are in scope. |
| D2 | Two tiers: **full** (product) and **reduced** (install + development, no marketing funnel). |
| D3 | Harness **generates** a second managed block for the facts that must never drift, **and** checks the hand-written sections against the same source. |
| D4 | `readme.txt` stays hand-written; a check enforces that it agrees with `README.md` and the header. |
| D5 | Success = machine conformance (every project passes the check) **and** no drift (version/requirements/compatibility cannot diverge across `README.md`, `readme.txt`, code) **and** a reviewer's first impression. |
| D6 | The contract lives in this repository: `docs/README-CONTRACT.md`, an ADR, and the `sources/` templates. |
| D7 | The check **reports first**, then flips to blocking once the fleet is green (ADR 0021's gate-or-report principle). |
| D8 | This is a new round shaped like the TEXT round (`*-CONTROL.md` / `*-PROMPT.md` / `*-TASKS.md`), sequenced **after** the TEXT correction round lands. |

### Taken here, no confirmation needed

| # | decision |
|---|---|
| D9 | Marker vocabulary `<!-- harness:<name>:start -->` / `<!-- harness:<name>:end -->`; the existing **unnamed** pair stays the default region, so nothing in the fleet changes until a second region is needed. |
| D10 | The generated compatibility region is named `compat`. |
| D11 | The check is `harness readme check`, implemented in a new `harness/readme.py`, with the `sync`/`lint` exit-code conventions. |
| D12 | One commit per project, README-only; harness changes land in their own commits. |

### Tier assignment (D2)

| tier | projects |
|---|---|
| full | `updatronix`, `updatronix-pro`, `zenpress`, `peashup-ai-product-manager`, `basecoat`, `basecoat-gp` |
| reduced | `holdmywp-theme`, `peashup-theme`, `atelierdudome-theme`, `holidayinarles-theme`, `le-bal-des-temps-daeli-theme`, `trolinenn-theme` |

Reduced tier = hero (text-only title + one-line promise), promise, compatibility,
install, the generated Development region, support, footer. No nav bar, no
comparison table, no FAQ, no docs index. Phase 1 proposes the exact block list
for sign-off (A4).

---

## 2. Reconciliation — where the brief and the code disagreed

The brief was written from outside the repository. The code wins on every point
below; the ones in **bold** changed the plan's architecture.

| # | brief | code |
|---|---|---|
| C1 | 4 public repos + a fork | **A fleet of twelve in this workspace**, all with `github.com/quentin-ld` remotes; `smallweb` absent. |
| C2 | "rollout projects" | **`rollout.toml` already means harness adoption** (`current = 5`, all adopted). Renamed this program "alignment". |
| C3 | `zenpress` grouped with themes | `zenpress` is a **plugin**. |
| C4 | READMEs "lead with `## Development`" — an authoring flaw | **`## Development` is generated.** It leads because `README.skeleton.md` puts the markers between the intro and `## Installation`; `render.py`'s placement rule is bypassed when a region already exists. **Fix is one template file**, not twelve READMEs. |
| C5 | make the harness the source of truth (greenfield) | **Half-built:** `README.md` is already `seed` + `block`. |
| C6 | "extend the markers to a compatibility block" | **`render.py` allows exactly one region per file** and raises on two. A second block is a renderer change (D9). |
| C7 | marker syntax to confirm | `<!-- harness:start -->` / `<!-- harness:end -->`, unnamed. `harness:pot` etc. are script names. |
| C8 | `readme.txt` generated/hybrid | **Not generated anywhere**; not a sync source. |
| C9 | `.wordpress-org/` assets exist "for the plugin projects" | Only `updatronix` and `zenpress`; themes use `screenshot.png`. |
| C10 | prose rules → `check-prose-drift` | That script is about **PHP comments vs code**. False friend. |
| C11 | the drift risk is theoretical | **Proven:** `docs/TEXT-TASKS.md` P10/P11/P15 found the exact drift and fixed it by hand. |
| C12 | — | **A live TEXT workstream already covers README/readme.txt text.** This program must extend it, not fork it (D8). |
| C13 | plugin variant vs theme variant | **Five shapes already exist** in `project.py` (`detect_shape`, `PROJECT_SHAPE`). Variants key on shape. |
| C14 | migration risk from releases/tags | **No project has a tag**, but all twelve are ahead of origin with an uncommitted `.harness/manifest.json`. |
| C15 | needs a check mode | **`sync --check` (exit 2) and `cmd_lint` already exist.** |

Confirmed from the brief: `basecoat` is a standalone block theme and
`basecoat-gp` is a GeneratePress child; `updatronix` is the closest to target.

---

## 3. The contract shape

One contract, twelve blocks (listed in `README-CONFORMANCE.md` §1), two tiers,
and a variant dimension keyed to the **five shapes** already detected by
`project.py`, not to plugin/theme:

- a plugin's Installation differs from a theme's;
- the `lint:pcp` / Plugin Check row exists only where the project ships through
  WordPress.org;
- a child theme depends on a parent; a standalone block theme does not.

Every clause in `docs/README-CONTRACT.md` is labelled **checkable** (with a
check id) or **judgement**. That labelling is what makes it enforceable and what
lets two people produce the same structure from it.

---

## 4. Phases

### Phase 0 — Discovery and reconciliation `DONE`

- **Objective:** freeze ground truth.
- **Artefacts:** `docs/README-CONFORMANCE.md` (matrix, drift inventory,
  reproducible commands); the C1–C15 corrections recorded above.
- **Owner:** orchestrator.
- **Completion test:** a row per in-scope project, a state per block, each cell
  re-derivable by a stated command. **Met.**

### Phase 1 — The README contract

- **Objective:** a specification prescriptive enough to be checkable.
- **Inputs:** the conformance matrix; the twelve-block corpus skeleton.
- **Artefacts:** `docs/README-CONTRACT.md` — block list and order, what each
  block must and must not contain, prose rules (US English, conclusion-first),
  table/badge/footer conventions; the full and reduced tiers; the shape variants.
  An ADR recording the decision, per ADR 0015.
- **Owner:** orchestrator; owner signs off the tier boundary and prose rules.
- **Completion test:** two independent dry-run constructions from the contract
  produce structurally identical READMEs; every clause is checkable or marked
  judgement.

### Phase 2 — Harness integration

- **Objective:** state the generate/write-by-hand boundary and enforce it.
- **Inputs:** `render.py`, `sources.py`, `project.py`, the contract.
- **Artefacts:**
  - `render.py` — **named regions**. The unnamed pair stays the default region;
    add `harness:<name>:start|end`. The invariant becomes one region *per name*,
    the default keeping its strictly-one rule. The existing renderer test is
    extended, not replaced.
  - `sources/common/blocks/README.compat.md` → `README.md`, region `compat`:
    versions, supported/tested WP + PHP, licence. **Source of truth: the plugin
    or theme header**, surfaced through `project.facts()` tokens (`Version`,
    `Requires at least`, `Tested up to`, `Requires PHP`).
  - `sources/common/blocks/README.skeleton.md` — move the default markers to
    before `## Support & Contribution` (the C4 fix).
  - `harness/readme.py` + `harness readme check`: required regions/headings per
    tier; hand-written version/requirement/install claims vs the header;
    `README.md` ↔ `readme.txt`.
- **Failure modes, defined:** missing marker → inserted at the anchor; duplicate
  region name → error; hand-edited region → overwritten and reported by
  `sync --check`; unknown token → `RenderError` (already the rule).
- **Owner:** orchestrator.
- **Completion test:** `sync` then `sync --check` clean on the fleet;
  `readme check` reports exactly the §4 drift of the conformance document and
  nothing else; renderer and source tests green.

### Phase 3 — Alignment, in order

- **Objective:** realign twelve READMEs reviewably.
- **Artefacts:** the sequence. **First target: `updatronix`** (already the
  reference). Then one per shape before repeating: `updatronix-pro`
  (plugin-multi-entry) → `zenpress` (plugin) → `basecoat` (theme-block) →
  `basecoat-gp` (theme-child) → `peashup-ai-product-manager`; then the reduced
  tier: `holdmywp-theme` → `peashup-theme` → `atelierdudome-theme` →
  `trolinenn-theme` → `le-bal-des-temps-daeli-theme` → `holidayinarles-theme`.
- **Rule for what NOT to change:** preserve every substantive sentence; only
  insert and reorder blocks; never reflow prose (that is the TEXT round's job);
  never hand-edit inside a marker.
- **Owner:** owner + orchestrator.
- **Completion test:** each project passes `readme check` at its tier; `git log`
  shows one self-contained, revertable commit per README.

### Phase 4 — `readme.txt` alignment

- **Objective:** the consistency contract and its check.
- **Artefacts:** a README-CONTRACT section mapping `Stable tag` ↔ header
  `Version:`, `Requires at least` / `Tested up to` / `Requires PHP` ↔ the compat
  region, `== Installation ==` ↔ the README's install steps (agree on **facts**,
  not word-for-word). The check consumes both files plus the header and covers
  the F1–F6 findings. Conditional: two projects have no `readme.txt`.
- **Owner:** orchestrator.
- **Completion test:** a deliberately introduced `Stable tag` mismatch is
  flagged; the aligned fleet is silent.

### Phase 5 — Governance

- **Objective:** every future project inherits it with no manual step.
- **Artefacts:** the contract versioned in this repository — a revision is one
  ADR plus a `DESIGN.md` update in the same commit (ADR 0015). New-project path:
  the `seed` skeleton is contract-conformant, `sync` inserts the default region
  at the anchor, `readme check` runs in `pre-push`. A pointer from the site
  `AGENTS.md` / `harness` skill to `README-CONTRACT.md`. The round trio
  (`README-CONTROL.md` / `-PROMPT.md` / `-TASKS.md`) mirroring TEXT.
- **Owner:** owner + orchestrator.
- **Completion test:** a scratch project scaffolded by `sync` has a conformant
  README and a green check with no manual edit.

---

## 5. Risk register

| # | risk | severity | mitigation |
|---|---|---|---|
| R1 | Widening `render.py` to named regions silently picks a winner | high | per-name uniqueness, explicit error, tests; report mode first (D7) |
| R2 | Marker vocabulary churn touches all twelve projects | high | keep the unnamed pair as the default region; never rewrite existing markers |
| R3 | WordPress.org rejects an invented `Tested up to` | high | compat values come from the header only; never synthesised |
| R4 | Every repo is ahead of origin with an uncommitted `M .harness/manifest.json` | medium | settle the manifest in its own commit before any README work; never bundle them |
| R5 | Ten projects have no banner/icon — heroes cannot be filled | medium | contract allows a text-only hero; asset creation is a design task |
| R6 | The consistency check compares prose and becomes noisy | medium | compare **facts** only; a gate that fires wrongly gets routed around |
| R7 | Collision with the live TEXT round editing the same sentences | medium | sequence after TEXT (D8); this round owns structure, TEXT owns sentences |
| R8 | No release tags exist | low | the usual "do not fight a tag" risk is absent — checked |

---

## 6. Minimal-diff migration

Fix the template first, so the defect stops recurring at the source. Land
harness changes (renderer, skeleton, compat block, `readme.py`) as commits
separate from any project README, so a project diff is only readable prose. Per
project: one README-only commit, plus `readme.txt` where the check demands it.
Move markers rather than rewrite text. Leave the two already-correct marker
positions alone. Never edit inside a marker by hand.

---

## 7. Assumptions

- **A1** — `holidayinarles-theme` and `peashup-theme` have no `readme.txt`; the
  Phase 4 check is conditional until it is decided whether they ship to
  WordPress.org.
- **A2** — heroes ship text-only until banner/icon assets exist for the ten
  projects that lack them.
- **A3** — the multilingual nav bar stays out (per-project, none today).
- **A4** — the exact reduced-tier block list is proposed in Phase 1 for sign-off.
- **A5** — the compat region is generated for themes too; a theme's `readme.txt`
  carries the same version fields.
- **A6** — `docs/MANIFEST.md` §1 still says the generator "does not classify
  [shapes] itself" while `project.py` does (C13). A one-line correction, outside
  this program's scope.
