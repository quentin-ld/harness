# The README contract

The canonical specification every project README conforms to. Phase 1 of the
README alignment program (`docs/README-PLAN.md`); the fleet is measured in
`docs/README-CONFORMANCE.md`.

**Status: enforced.** §12 marks each clause `enforced` or `specified`. An enforced
clause is implemented twice — by `harness readme check`, for the owner's
fleet-wide view, and by the runtime's `bin/harness readme check`, which runs in
every project's `pre-push` (`ADR 0033`). A `specified` clause is written down and
not implemented, and §12 names what blocks it.

**Recorded by `ADR 0032` and `ADR 0033`.** `ADR 0015` requires a decision to be
recorded as an ADR *and* a `DESIGN.md` edit in the same commit: 0032 for the
named region the compatibility facts live in, 0033 for the gate. The fleet is
measured in `docs/README-CONFORMANCE.md`.

---

## 1. How to read a clause

Every clause is exactly one of:

- **`[STn]` `[DRn]` `[LKn]` `[PRn]`, marked *enforced* in §12** — checkable, and
  checked today. `ST` structure, `DR` drift, `LK` links, `PR` prose.
- **the same ids, marked *specified* in §12** — written down, checkable, and not
  yet implemented. It is a promise, and the one thing it must not be taken for is
  a gate: until it is enforced, a violation passes silently.
- **(judgement)** — a rule a human applies. Named, but never a gate: a gate that
  fires on a judgement call is a gate people route around (`ADR 0021`).

The contract is written so that two people, given it and one project, produce the
same structure. That is its only success test.

---

## 2. Tiers

Decision D2. Tiers are a property of the project, not of the reader.

| tier | projects | rationale |
|---|---|---|
| **full** | `updatronix`, `updatronix-pro`, `zenpress`, `peashup-ai-product-manager`, `basecoat`, `basecoat-gp` | published or publishable; a reader arrives deciding whether to use it |
| **reduced** | `holdmywp-theme`, `peashup-theme`, `atelierdudome-theme`, `holidayinarles-theme`, `le-bal-des-temps-daeli-theme`, `trolinenn-theme` | site-specific; a reader arrives to build or maintain it |

The reduced tier is not a lower standard. It drops the marketing funnel (nav,
comparison table, quick start, FAQ, docs index) because there is no acquisition
funnel to serve, and keeps everything a maintainer needs.

---

## 3. Shapes

The variant dimension is the **five shapes** `project.py` already detects
(`PROJECT_SHAPE`), not plugin/theme:

| shape | what it changes in the README |
|---|---|
| `plugin` | Installation is a WordPress plugin install; `readme.txt` exists |
| `plugin-multi-entry` | same; nothing extra in the README |
| `theme-block` | Installation is a theme install; no Plugin Check claim |
| `theme-child` | Installation names the parent theme as a prerequisite |

Two clauses vary by shape and are marked `(shape)`: the Installation steps
(block 9) and the Plugin Check row (block 12).

---

## 4. Canonical order

Blocks appear in this order. A block that is not required may be omitted; one
that is present may not move. `[ST3]`

| # | block | full | reduced | canonical heading | accepted synonyms |
|---|---|---|---|---|---|
| 1 | title | required | required | `# <Name>` | — |
| 2 | hero | required | required | *(no heading)* | — |
| 3 | nav | optional | — | *(no heading)* | — |
| 4 | promise | required | required | *(no heading)* | — |
| 5 | quick start | optional | — | `## Quick start` | `## Getting started`, `## 30-second start` |
| 6 | why | optional | — | `## Why <Name>` | `## Why` |
| 7 | features | optional | optional | `## Features` | `## What it does` |
| 8 | compatibility | required | required | `## Compatibility` | `## Requirements`, `## Compatibility & multisite` |
| 9 | install | required | required | `## Installation` | `## Install`, `## Setup` |
| 10 | faq | optional | — | `## FAQ` | `## Troubleshooting`, `## Frequently asked questions` |
| 11 | docs index | optional | — | `## Documentation` | `## Docs`, `## Documentation index` |
| 12 | development | generated | generated | `## Development` | — (generated) |
| 13 | support | required | optional | `## Support & Contribution` | `## Support`, `## Contributing` |
| 14 | footer | required | optional | *(no heading)* | — |

Blocks 2, 4 and 14 carry no heading: they are addressed by position, not by
title, so a synonym list would be noise. `[ST3]` matches a heading against the
canonical name **or** a synonym; a heading matching neither is a block the check
cannot place, which is a finding rather than a pass.

---

## 5. Block specifications

### 1 · Title `[ST1]`

One `# ` line, the first non-blank line of the file. The project's display name,
optionally with a short tagline after an em dash. Not the directory slug and not
the title of a document inside it — `peashup-theme`'s `# Theme Development
Workflow` was the one case, and the owner resolved it in favour of `# Peashup`.

### 2 · Hero `[ST2]`

In order, and all three parts required on both tiers:

1. a banner image, referenced by a relative path that resolves (see §6 on where
   the asset lives);
2. the badge row (§7), directly after the banner, with no prose in between;
3. a bold one-line promise — a single line wrapped in `**`, one sentence.

The reduced tier used to allow a text-only hero because ten projects had no
icon. That was an assumption about assets, not a tier rule: every theme carries
`screenshot.png`, and every plugin but one carries a WordPress.org banner. A
text-only hero is now a finding rather than a permitted shape.

The hero must not carry a second paragraph. Context belongs to block 4.

### 3 · Navigation *(optional, full tier)*

A single centered line of links: languages · docs · website · support. Omitted
where there is nothing to point at. Multilingual navigation is per-project, never
a default (program assumption A3).

### 4 · Promise

One sentence, then at most three of context — the problem before the solution.
No bullets, no headings. **(judgement)** on length; the structure is not gated.

### 5 · Quick start *(optional, full tier)*

At most three numbered steps, copy-pasteable, with no hidden prerequisite. If a
step needs a tool the reader may not have, the block is the wrong block —
that belongs in block 9. **(judgement)**

### 6 · Why *(optional, full tier)*

A comparison table (without/with, or before/after). Table conventions in §8.
**(judgement)** on content; `[ST3]` places it.

### 7 · Features *(optional, both tiers)*

One `###` per feature. Each bullet opens with a bold lead-in (`**Lead-in.**`)
followed by one sentence. `[PR2]` checks the bold lead-in; the sentence count is
**(judgement)**.

### 8 · Compatibility *(required, both tiers)*

The generated `compat` region (§10) followed by optional hand-written edge-case
subsections (`### Multisite`, `### Privacy`, `### Uninstall and data`). The
region carries the numbers; the prose around it carries the qualifications, and
never repeats a number the region already states. `[DR1]`–`[DR4]`

**The `### Requirements` heading is the project's, and the region holds bullets
only.** A requirements list can hold a bullet the header cannot supply —
`updatronix-pro`'s first is "the free Updatronix plugin installed and active" —
and a region that owned the heading would force every such bullet below the
generated floors. The project keeps its own order; the harness owns its own
numbers.

**The licence stays hand-written, outside the region.** The header states it in
WordPress's spelling (`GPL v2 or later`) while a GitHub README and its badge use
the SPDX id (`GPL-2.0-or-later`). Generating the header's spelling into the
README would import one convention into the other and make the badge disagree
with the region, and it would drop the link to the project's own `LICENSE` file,
which the region cannot carry.

### 9 · Installation *(required, both tiers)* `(shape)`

A numbered list of the steps a user takes, then one sentence on what activation
and deletion touch. The plugin shape installs a plugin; both theme shapes install
a theme, and `theme-child` names its parent as a prerequisite. `[DR9]` requires
the facts to agree with `readme.txt`'s `== Installation ==` where that file
exists; the wording may differ.

### 10 · FAQ *(optional, full tier)*

A two-column table: "what you see" → "what to do". §8.

### 11 · Documentation *(optional, full tier)*

A two-column table: topic → link. Every link resolves. `[LK3]`

### 12 · Development *(generated, both tiers)*

Owned entirely by the harness. Rendered from `common/blocks/README.harness.md`
into the **default region** — the existing unnamed `<!-- harness:start -->` /
`<!-- harness:end -->` pair. Never edited by hand. **(cannot be edited: `sync`
overwrites it and `sync --check` reports a hand edit)**

### 13 · Support *(required full, optional reduced)*

Where to ask, how to contribute, and — where the project takes them — reviews and
sponsors. Links resolve. `[LK3]`

### 14 · Footer

A horizontal rule (`---`) and one italic signature line: the licence, then one
sentence. See §9 for the exact form. **(judgement)** on the sentence.

---

## 6. Assets

Where the hero image lives, resolved by `ADR`-worthy decision F4:

- **plugins** — `.wordpress-org/icon-256x256.png`, the same asset WordPress.org
  uses, so one file serves both and cannot diverge.
- **themes** — `screenshot.png` at the theme root, the WordPress theme
  convention; the same file WordPress.org shows.

`updatronix-pro` kept its icon and banners in `assets/img/` until the contract
settled them here; it and `updatronix` both point at `.wordpress-org/` now.
`[LK1]` requires every relative image path to resolve inside the project.

---

## 7. Badges

Shields.io flat badges, one row. The row is **hand-written** (it is markdown, not
a generated region) but every value it asserts is **checked against the header**.

| badge | value source | required |
|---|---|---|
| WordPress requires | header `Requires at least` | every project |
| PHP | header `Requires PHP` | every project |
| version | header `Version` | every project |
| licence | `LICENSE` / the header `License:` | every project |
| WordPress tested | header `Tested up to` | public plugins |
| downloads | WordPress.org, live plugin count | public plugins |

A **public plugin** is one distributed through WordPress.org. The fact is
declared in `.harness/public`, not inferred: three plugins carry
`.wordpress-org/` assets and only `updatronix` and `zenpress` are public. The
downloads badge is the one live value in the row, so the local check asserts its
presence and its endpoint, never its number.

Every link in the document must have a target. `[]()` is a link the reader can
see and cannot follow, and one project's version badge carried it until `[LK2]`
was implemented. `[LK2]` `[DR5]` `[DR6]` `[ST6]`

That a badge points at the project's **own** page — the plugin page or the
repository, either one — is **(judgement)**: no local check can tell the project's
page from another's, and a plausible destination is not wrong.

---

## 8. Tables

GitHub-flavoured Markdown, no HTML tables. A header row and a separator row are
required `[ST5]`. Two-column tables are the default; a comparison table (block 6)
uses the two states as the column headers. Aligned pipes are not required — an
unaligned table is not restyled.

---

## 9. Footer

```markdown
---

*<One sentence. The licence, then a signature.>*
```

One rule, one italic line. Centered HTML is not used: it renders inconsistently
and the corpus's centered footers carry no information the italic line does not.

---

## 10. Generated regions

The generate/write-by-hand boundary (decision D3). Two regions in `README.md`,
and the harness owns exactly their contents. `[ST4]`

| region | markers | content | source of truth |
|---|---|---|---|
| default | `<!-- harness:start -->` … `<!-- harness:end -->` | the `## Development` section | `common/blocks/README.harness.md` + `project.facts()` |
| `compat` | `<!-- harness:compat:start -->` … `<!-- harness:compat:end -->` | the requirement bullets — the WordPress and PHP floors, and the version | the plugin/theme header, through `PROJECT_COMPAT_ROWS` |

**The unnamed pair stays the default region**, so no project's existing markers
change (decision D9). `harness:compat:*` is the first named region; the renderer
gains per-name uniqueness while the default keeps its strictly-one rule
(Phase 2).

**One source per fact.** The compat region and the badges both draw from the
header (`[DR2]` `[DR3]` `[DR4]`); `readme.txt` draws from the same header
(`[DR7]` `[DR8]`). Nothing is synthesized, because a fabricated `Tested up to`
is what WordPress.org rejects (risk R3).

**Never inside a region:** prose only a human can write — a feature description,
an edge case, an install note. If it is not derivable from the header or a
template, it does not belong between the markers. **(enforced by `sync`, which
overwrites the region, and by `sync --check`.)**

---

## 11. Prose rules

The fleet register is **US English, conclusion first, no preamble**
(`DESIGN.md`, the `writing` skill). A reviewer applies every rule below; exactly
one of them is a gate.

| rule | how it is held |
|---|---|
| `[PR2]` Every bullet in a features or docs block opens with a bold lead-in, then one sentence. | **gate** — structural, detectable without judging the sentence |
| Exactly one idea per sentence. Two independent clauses joined by "and" are two sentences. | judgement |
| Jargon is defined inline at first use. | judgement |
| Numbers instead of adjectives: "46% fewer tool calls", not "much faster". | judgement |
| Second person throughout; first person only in the footer signature. | judgement |
| Limits are stated, not hidden. | judgement |
| Prose is not reflowed without a reason — a prose-only change is a finding, not a fix, mirroring `bin/check-prose-drift.php`. | judgement |

`[PR2]` is the only prose rule that is a gate, because it is structural: a
bullet that does not open with `**` is detectable without judging the sentence.
Everything else in this section is **(judgement)** and never blocks a push.

---

## 12. Check catalogue

Each id maps to one assertion. **`enforced`** means both implementations carry
it, so a violation is a finding and, in the runtime, a failed push.
**`specified`** means it is written down and not implemented, with the reason — a
check with no blocker is a check nobody has got to yet, and saying so is cheaper
than pretending.

| id | asserts | scope | status |
|---|---|---|---|
| `[ST1]` | exactly one H1, first non-blank line | structure | enforced |
| `[ST2]` | title, then a resolving banner, then the badge row, then the promise | structure | enforced |
| `[ST3]` | required blocks present, present blocks in canonical order, headings matched against the synonym set | structure | enforced for the one part built: the `compat` region's presence |
| `[ST4]` | each region present at most once | structure | specified — `render` already refuses a second region of a name, so a check would restate a sync-time error |
| `[ST5]` | every table has a header and separator row | structure | enforced |
| `[ST6]` | the minimum badge row, plus tested and downloads for a public plugin | structure | enforced |
| `[ST7]` | `readme.txt` exists | structure | enforced |
| `[DR1]` | compat WordPress-requires == header `Requires at least` | drift | enforced |
| `[DR2]` | compat WordPress-tested == header `Tested up to` | drift | enforced |
| `[DR3]` | compat PHP == header `Requires PHP` | drift | enforced |
| `[DR4]` | compat version == header `Version` | drift | enforced |
| `[DR5]` | version badges == header `Version` | drift | enforced |
| `[DR6]` | requirement badges == the header | drift | enforced |
| `[DR7]` | `readme.txt` declares a `Stable tag`, and it == header `Version` (where the file exists) | drift | enforced |
| `[DR8]` | `readme.txt` requirements == the header | drift | enforced |
| `[DR9]` | README install facts agree with `readme.txt` `== Installation ==` | drift | specified — comparing two prose lists is a judgement, and §11 keeps a judgement out of the gates |
| `[LK1]` | every relative image path resolves | links | enforced |
| `[LK2]` | every link has a non-empty target | links | enforced |
| `[LK3]` | docs-index and support links resolve | links | specified — "resolve" needs the network for an external URL, and verification here is local-only (`DESIGN.md` §4) |
| `[LIC1]` | `LICENSE`, the header and the package metadata all say GPLv2 | licence | enforced |
| `[PR2]` | features/docs bullets open with a bold lead-in | prose | enforced |

**`[ST1]` is no longer blocked.** `peashup-theme`'s H1 was `# Theme Development
Workflow` while the theme is named `Peashup`. The owner resolved that in this
round: the title is the project's name, and the workflow document keeps its
heading below the hero. The check is enforced in both implementations.

**`[ST2]` and `[ST6]` replace the tier-dependent hero rule.** The tier remains a
useful distinction for the marketing blocks, but it no longer decides whether a
banner or a badge row exists. Every project carries both; a public plugin carries
two more badges. The public fact is declared in `.harness/public` (ADR 0034).

---

## 13. Sign-off required

Two items are proposed here and need the owner's word before Phase 2 builds
against them:

1. **The reduced block list (§2, §4).** Which blocks the reduced tier keeps —
   the proposal is title, hero (promise only), promise, compatibility, install,
   development, footer, with support optional. Program assumption A4.
2. **The prose rules (§11).** The set above, and specifically that only `[PR2]`
   is a gate while the rest stay judgement.

Everything else follows from decisions D1–D12 already taken.
