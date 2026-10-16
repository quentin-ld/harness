# README conformance — the fleet, measured

Phase 0 of the README alignment program (`docs/README-PLAN.md`). This is the
ground truth the contract will be checked against, and it is a **measurement**,
not a decision: every cell below is re-derivable with the command printed beside
it. Measured at generator commit `c187d47`.

Nothing in this pass changed a project. The two files this produces are
`docs/README-PLAN.md` and this one.

---

## 1. What the block inventory is

The contract (Phase 1) reads a README as twelve blocks:

| # | block | what it is |
|---|---|---|
| 1 | hero | logo/banner image + badge row + a bold one-line promise |
| 2 | nav | languages · docs · website · support |
| 3 | promise | one sentence, then two or three of context |
| 4 | quick start | three steps, copy-pasteable, no hidden prerequisite |
| 5 | why | a comparison table (without/with) |
| 6 | features | one `###` per feature, every bullet opening with a bold lead-in |
| 7 | compatibility | requirements + edge cases (multisite, uninstall/data) |
| 8 | install | numbered steps, plus what activation and deletion touch |
| 9 | faq | a "what you see → what to do" table |
| 10 | docs index | "topic → link" |
| 11 | support | forum, issues, reviews, sponsors |
| 12 | footer | licence + one signature line, centered, small, italic |

Only blocks 1–3, 8, 11 and 12 are required by either tier; the rest are
optional per project. "Quick start" and "install" overlap by design — a plugin
needs both, a reduced-tier theme needs only install.

---

## 2. Matrix

Legend: `Y` present · `~` partial · `-` missing · `n/a` not required at this tier.
`dev` is where the generated `## Development` region sits.

| project | kind | tier | hero | nav | promise | start | why | feat | compat | install | faq | docs | support | footer | dev | readme.txt |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| updatronix | plugin | full | Y | - | Y | ~ | - | Y | ~ | Y | - | - | Y | Y | OK | Y |
| updatronix-pro | plugin-multi-entry | full | Y | - | Y | ~ | - | Y | ~ | Y | - | - | Y | Y | OK | Y |
| zenpress | plugin | full | - | - | Y | - | - | - | - | Y | - | - | Y | - | BAD | Y |
| peashup-ai-product-manager | plugin | full | - | - | Y | - | - | ~ | - | Y | - | - | Y | - | BAD | Y |
| basecoat | theme-block | full | - | - | Y | - | - | - | - | Y | - | - | Y | - | BAD | Y |
| basecoat-gp | theme-child | full | - | - | Y | - | - | - | - | Y | - | - | Y | - | BAD | Y |
| holdmywp-theme | theme-block | reduced | - | n/a | Y | n/a | n/a | n/a | - | Y | n/a | n/a | Y | - | BAD | Y |
| peashup-theme | theme-child | reduced | - | n/a | ~ | n/a | n/a | n/a | - | Y | n/a | n/a | - | - | last | - |
| atelierdudome-theme | theme-child | reduced | - | n/a | Y | n/a | n/a | n/a | - | Y | n/a | n/a | Y | - | BAD | Y |
| holidayinarles-theme | theme-child | reduced | - | n/a | Y | n/a | n/a | n/a | - | Y | n/a | n/a | Y | - | BAD | - |
| le-bal-des-temps-daeli-theme | theme-child | reduced | - | n/a | Y | n/a | n/a | n/a | - | Y | n/a | n/a | Y | - | BAD | Y |
| trolinenn-theme | theme-child | reduced | - | n/a | Y | n/a | n/a | n/a | - | Y | n/a | n/a | Y | - | BAD | Y |

**Read: 2 of 12 carry any of the presentation layer; 0 carry a FAQ or a docs
index; 10 carry no badge row; 9 place the managed region before Installation.**

`dev` values:

- **OK** — the region sits after Installation and before Support (`updatronix`,
  `updatronix-pro`). These two were positioned by hand.
- **BAD** — the region sits between the intro and Installation. This is the
  `README.skeleton.md` marker position, not an authoring mistake; the fix is the
  template (see `README-PLAN.md` §2, C4).
- **last** — appended at the end with no Support section after it
  (`peashup-theme`).

Per-project heading and marker inventory:

```bash
cd wp-content
grep -nE "^#{1,3} |harness:(start|end)" <kind>/<slug>/README.md
```

The `~` on `peashup-ai-product-manager` is `## What is in place`, a status list
that is not a features block but is content to preserve. The `~` on
`updatronix`/`updatronix-pro` `start` is that Installation is complete but the
promise-before-explanation ordering is not: the reader meets WordPress's update
engine before being told what to do in the next thirty seconds.

---

## 3. Marker and generator inventory

```bash
grep -rn "harness:start" <project>/README.md <project>/AGENTS.md <project>/workflow.md
```

| fact | value |
|---|---|
| marker syntax | `<!-- harness:start -->` / `<!-- harness:end -->`, **unnamed** |
| regions per file | exactly one — `render.py:replace_block` raises on two |
| files carrying one | `README.md`, `AGENTS.md`, `workflow.md` |
| README sources | `seed` from `common/blocks/README.skeleton.md`, then `block` from `common/blocks/README.harness.md` |
| what the block contains | the `## Development` section only |
| validation today | `harness sync --check` (exit 2 on drift); nothing checks prose |

`harness:pot`, `harness:zip`, `harness:verify` and `harness:mutation` in a
project are **npm/composer script names**, not markers. Confirmed in
`package.json` and `composer.json`.

---

## 4. Version and requirements drift inventory

Three sources claim the same four facts: the plugin/theme header, `readme.txt`,
and — where they exist — the README badges. This is the surface the "no drift"
success criterion is about.

```bash
cd wp-content
grep -m1 -iE "^Version:"            <plugin>.php            # or style.css
grep -m1 -iE "^Stable tag:"         <project>/readme.txt
grep -m1 -iE "^Requires at least:"  <project>/readme.txt
```

| project | header `Version` | `Stable tag` | `Requires at least` | `Tested up to` | `Requires PHP` | README badges |
|---|---|---|---|---|---|---|
| updatronix | 1.2.0 | 1.2.0 | 6.2 | 7.1 | 8.1 | 6 (version `1.2.0`) |
| updatronix-pro | 0.6.0 | 0.6.0 | 6.2 | 7.1 | 8.1 | 5 (version `0.6.0`) |
| zenpress | 2.3.0 | 2.3.0 | 6.0 | 7.1 | 8.1 | — |
| peashup-ai-product-manager | 0.2.0 | 0.2.0 | 6.2 | 7.1 | 8.1 | — |
| basecoat | 2.0.1 | **absent** | 6.8 | 6.8 | 8.1 | — |
| basecoat-gp | 2.0.1 | **absent** | 6.8 | 6.8 | 8.1 | — |
| le-bal-des-temps-daeli-theme | 1.2.1 | **absent** | 6.8 | 6.8 | 8.1 | — |
| holdmywp-theme | 2.0.3 | **absent** | 6.0 | 6.8 | 8.1 | — |
| trolinenn-theme | 1.1.2 | **absent** | 6.0 | 6.6 | 8.1 | — |
| atelierdudome-theme | 1.1.2 | **absent** | 6.0 | 6.4 | 8.1 | — |
| holidayinarles-theme | 1.1.2 | n/a (no `readme.txt`) | — | — | — | — |
| peashup-theme | 1.2.3 | n/a (no `readme.txt`) | — | — | — | — |

### Findings

- **F1 — no theme `readme.txt` carries a `Stable tag`.** All four plugins do,
  and it matches the header exactly. The six themes with a `readme.txt` do not,
  which is a WordPress.org format gap for any theme that ships there.
- **F2 — `Tested up to` splits the fleet in two.** Every plugin says `7.1`; every
  theme says `6.4`–`6.8`. One of the two populations is wrong, or they are
  measured differently, and nothing says which. The contract's compatibility
  block needs one source for this value.
- **F3 — `Requires at least` has no declared rule.** It ranges 6.0–6.8 with
  nothing tying it to the project shape.
- **F4 — the hero asset lives in two different places.** `updatronix` points its
  icon and banner at `.wordpress-org/`; `updatronix-pro` points its icon at
  `assets/img/`. The two most mature READMEs disagree, which is the contract's
  call to make.
- **F5 — `updatronix-pro`'s version badge has an empty link.** `[![...]()]`
  targets nothing, while the same badge on `updatronix` points at the plugin
  page.
- **F6 — two themes declare no site requirements at all.** `holidayinarles-theme`
  and `peashup-theme` have no `readme.txt` and no `Requires at least` / `Tested
  up to` in the header.
- **F7 — the drift is real, not theoretical.** `docs/TEXT-TASKS.md` P11, P15 and
  P10 found a README badge at the wrong version and five `readme.txt` floors
  wrong, and closed them **by hand**. F1–F6 are the same class of defect, one
  release away from recurring.

---

## 5. Visual assets

The hero block needs an image that exists.

| project | `.wordpress-org/` | theme `screenshot.png` |
|---|---|---|
| updatronix | banner 1544×500, banner 772×250, icon 128, icon 256, 11 screenshots | — |
| zenpress | banner 1544×500, banner 772×250, icon 128, icon 256, 10 screenshots | — |
| the other 10 | none | present |

Only `updatronix` references its assets from the README. No theme references
`screenshot.png` from its README. Creating banner and icon assets for the ten
projects that lack them is a design task, outside this program (assumption A2).

---

## 6. How to re-derive this document

```bash
cd wp-content
# matrix columns
grep -cE "^### " <project>/README.md                 # features (H3), minus the generated ones
grep -c "img.shields.io" <project>/README.md         # badges
grep -cE "^## (Table of Contents|Contents)" <project>/README.md
grep -cE "^---$" <project>/README.md                 # footer rule
# marker position
grep -nE "^#{1,3} |harness:(start|end)" <project>/README.md
# drift
grep -m1 -iE "^Stable tag:" <project>/readme.txt
```

Every number in §2 and §4 came from one of these. Phase 0 is complete when each
cell has a command behind it, which is the state above.
