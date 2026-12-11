# 05 — The heavy gates, specified and off by default

Three checks are stronger than what the harness ships and cost more than a
local commit may spend. Each is specified here so a project that needs it can
adopt it deliberately, and none is wired: no dependency enters `pyproject.toml`,
no Node tool enters a project's gates, and `pre-commit` keeps its 10 s budget.
ADR 0049 records the "off by default" decision; this document records the
trigger, the cost and the way back.

## 1. The editor's own validator — shipped, as `bin/harness validate` (ADR 0054)

**What it proves.** The structural scan reads markup for the rules it can see,
and the round-trip gate asks whether WordPress's parser is lossless. Neither
runs the block's `save()` function. `validate` does: it loads the installed
site's own `wp-includes/js/dist/` block library under jsdom and diffs each
block's `save()` output against the stored markup — the same comparison the
editor makes in the browser, which is the only validator that can say "this
block would open with a recovery notice".

**What changed to ship it.** ADR 0049 kept this off because `block-runner`
meant a Node toolchain against a pinned Gutenberg. Three facts moved, all
measured against the peashup site's WordPress 7.1.5: the `save()`
implementations are already on disk in `wp-includes/js/dist/` with their
dependency graph machine-readable beside them; jsdom is a transitive
dependency of `@wordpress/scripts`, so a theme that ran `npm install` already
carries the DOM; and loading the site's own dist scripts costs seconds, not
the tens of seconds a pinned toolchain boots for. Nothing was installed,
pinned or vendored — the oracle is the site the theme serves.

**Where it runs.** On demand (`bin/harness validate`), never a hook: a
project with no site above it, no node, or no `npm install` skips with a
sentence — the rule this document set for a heavy gate. The exit code is the
verdict: 0 no invalid block, 1 any invalid block, with the editor's
`validationIssues` printed per block.

**What stays off.** The two sections below are unchanged: the markup database
MCP and the browser recovery-notice check. The browser check remains the next
rung — it also catches registration-time failures a parse never reaches, and
it still costs a browser, an admin session and a site per run.

## 2. A verified-markup database for agents: `wp-blockmarkup-mcp`

**What it proves.** `pluginslab/wp-blockmarkup-mcp` keeps a two-tier validator
(official `@wordpress/block-serialization-default-parser` plus a `save()` AST
check) over an index of core blocks — 121 at the time of writing — and a
`theme.json` preset validator. An agent asks it whether a fragment is valid
before writing it.

**Why it is off.** It is a separate MCP server process with its own model of
core blocks; the fleet's structural scan and round-trip gate answer the same
question for the files a project actually carries, and the contract
(`04-mcp-contract.md`) says the agent should convert rather than compose markup
by hand. A second opinion that can disagree with the gate is a second thing to
keep in agreement.

**Trigger.** A site where models write a **large volume of markup that no file
gate reads** — an agency site with many editors and no theme repository — or a
project that wants validation before WordPress sees the content.

**Cost.** One MCP server, its own update cadence against core's block registry,
and the usual per-connection cost on the editor side.

## 3. A browser test for the absence of the notice

**What it proves.** The end of the chain: generated pages open in the editor and
no block shows "Attempt Block Recovery". A Playwright test can assert exactly
that, with `@wordpress/e2e-test-utils-playwright`:
`admin.createNewPost()`, `editor.insertBlock({ name, attributes })`,
`editor.getEditedPostContent()`, and a locator assertion that the recovery
notice never appears.

**Why it is off.** It is the only check that needs a browser and an editor
session, so it belongs to a project that already has an e2e layer — the plugins
do (`bin/harness e2e`), a theme does not (ADR 0009: a theme carries no test
layer). Adding an e2e suite to the block theme to test content the gates already
read would be a fourth stage the design does not have.

**Trigger.** A project with e2e already, and a requirement that content written
by a model is verified in the editor rather than in a file. The first real
theme, once it exists, is the natural candidate — with a suite the project
owns, not the theme layer.

**Cost.** A browser, a WP environment, a seeded admin (`bin/harness e2e` already
creates one on first run, from `.config/wp-tests.env`), and minutes per run.

## Core Web Vitals budgets — specification

The rendered-page report names weight; the vitals name experience: LCP
≤ 2.5 s, INP ≤ 200 ms, CLS ≤ 0.1. They need a browser session with
timing, which the visual gate already pays for — so the natural shape is a
`--cwv` report on the captures it takes, and the natural placement is
beside it: on demand, a report, never a hook. Nothing ships for it today;
this paragraph is the trigger and the cost, written where the next round
will look first.

## The soft gate that already ships, and how it degrades

Theme Check is the one pre-release check that can be *unavailable* rather than
slow, so its degradation is part of this document. It is soft: findings print,
the exit stays 0. When the plugin cannot be installed at all — the airgapped
client box — the gate says so and still exits 0, which was proven by removing
the plugin and naming an uninstallable slug:

```
$ bin/harness exec wp plugin delete theme-check
$ HARNESS_THEME_CHECK=no-such-plugin-proof bin/harness themecheck
==> Theme Check (soft)
    wp theme-check is absent; installing the no-such-plugin-proof plugin.
    wp theme check could not be installed; the soft gate reports nothing.
EXIT=0
stderr: Warning: no-such-plugin-proof: Plugin not found. / Error: No plugins installed.
```

A network-cut install fails at the same `wp plugin install` and takes the same
branch. The plugin was reinstalled afterwards; the site is left as it was found.

## 4. A per-block reference, mirrored rather than vendored

**What it gives.** ross-mulcahy's authoring skill ships `block-reference.json`
— about 115 KB of per-block recipes generated from the Gutenberg `wp/7.0`
branch at a pinned commit. It is the deepest per-block detail available, and
the distillate in this fleet (`gutenberg-content`) keeps only the rules that
survive contact with these projects.

**Why it is not vendored.** Three costs, each real and none of them a hook's
business:

- **Determinism.** A 115 KB artifact generated from a git commit is a second
  thing whose bytes have to be pinned and re-pinned; the harness already pins
  one upstream artifact per mirror (ADR 0012), with a sha256 and a rebuild tool,
  and the block reference is not needed by any gate.
- **Budget.** It is not read by a scan; it would be read by *an agent*, on
  demand, in whichever turn asks for a block's exact recipe. A skill body is
  loaded whole, so 115 KB in a skill is 30k tokens on every turn that loads it.
- **Subject.** The rules that matter — JSON-object attributes, no freestanding
  comments, `className` reflection, image dimensions — are already in the
  structural scan and in `gutenberg-content`. The reference is a lookup table
  on top of them.

**The opt-in shape, if a project needs it.** Fetch it once into
`mirrors/block-reference.json` through the ADR 0012 mechanism (URL + sha256 in
`mirrors/manifests/`, a stdlib rebuilder that refuses bytes that do not match
the pin), and let an agent look it up from the generator with
`./bin/harness docs find` — outside every project, loaded only when asked. That is the mirror pattern the harness already uses for
handbook pages, and it keeps the artifact's update cadence out of the hooks.

**Trigger.** A project writing custom static blocks, where an agent needs the
exact `save()` shape of a core block that the distillate does not cover.

## What "off by default" means here

- **Not installed, not referenced, not skipped-with-a-warning.** A gate that
  prints "skipped" on every push is noise that trains people to ignore the
  output.
- **Specified with a trigger.** The section above is the adoption note: what
  has to be true, what it costs, and where it goes.
- **Promoted by an ADR, not by a hook edit.** If one of these becomes the
  default, it is because a project needed it and the cost was paid once, not
  because a template gained a conditional line.
