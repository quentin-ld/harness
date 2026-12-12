# wp-harness — design

Generator, registry and skill distillery that produces and maintains the agent
harness of every WordPress project on this machine.

**This is the current design** — what the harness does now, not what was decided
first. Each section names the ADR that decided it; `docs/adr/` holds the
reasoning, the alternatives that were rejected, and the proof, which belong to a
moment rather than to the system.

A decision is changed by **writing an ADR and updating this document in the same
commit** (ADR 0015). A stale count, a command name or a file that no longer
exists is a *correction*, not a decision, and is fixed here directly.

`docs/ETAT-DES-LIEUX.md` is the situation report — dated, with the command that
produced each figure next to it. `docs/MANIFEST.md` §2 is the sources contract.
Where either disagrees with this document, this document wins and the other is
the bug.

| section | decided by |
|---|---|
| 0 the constraint that shapes everything | ADR 0007, 0039 |
| 1 layers | ADR 0001, 0007, 0011 |
| 2 ownership classes | ADR 0001, 0013, 0018, 0019, 0032 |
| 3 backend resolution | ADR 0003, 0014, 0031 |
| 4 gates | ADR 0002, 0009, 0010, 0021, 0023, 0027, 0033, 0041, 0044, 0046, 0047, 0049, 0053, 0054, 0064 |
| 5 anti-tautology rules | ADR 0006, 0009 |
| 6 WordPress-native toolchain | ADR 0003, 0004, 0008, 0009, 0016, 0017, 0022 |
| 7 skill pipeline | ADR 0005, 0012, 0020, 0048 |
| 8 documentation mirrors | ADR 0012 |
| 9 the harness harnesses itself | ADR 0011, 0012 |
| 10 rollout | ADR 0001, 0002, 0039 |

---

## 0. The constraint that shapes everything

The owner is the only person who has this repository. Every other developer
clones **one** project and must be able to build, lint, test, translate and
package it **without ever seeing this repo**.

Consequences, and they are non-negotiable:

- Projects never reference the generator. No symlinks, no `../harness` paths, no
  cross-project inheritance. Not even in a message: the one place an absolute
  path survived was a `fail` string in the generated `bin/harness`, which is how
  a rule gets quietly relaxed.
- Everything a project needs is **materialised** into it and committed.
- This repo is a **generator + scaffold + registry + distillery** for the owner. It is never
  a runtime dependency of a project.

`updatronix-pro`'s `../updatronix/AGENTS.md` inheritance was a **bug**, not a
pattern: a developer who clones `updatronix-pro` alone got a broken pointer. It
is fixed.

**The generator is answerable for one copy of a repository and observes the
rest.** `~/_DDEV/_harness/wp-content/{plugins,themes}/<dir>` is the checkout it
writes. Every other checkout of the same repository on this machine — the
`~/_DDEV/<site>` installs — is a **replica**: read, reported, never written. A replica is not a defect. It is a site the project
ships to, or a copy from an earlier stage of the rollout, or one this generator
has never been told about, and what is not allowed is leaving that unsaid: every
`replicated` line `doctor` prints names the project's rollout stage, or says the
repository is not in the rollout at all (`harness/registry.py`,
`replica_standing`). Measured 2026-09-27: nine replicas, all nine of a project
the rollout knew, which is the case the sentence has to get right first.

**A named project may name its checkout.** The rule above is what a bare `sync`
obeys. Naming a project with `--project` is a deliberate act — the same act that
overrides the rollout order (ADR 0002) — and it must reach the repository the
owner actually pushes: `rollout.toml`'s `[checkouts]` maps a slug to that
checkout, and only an explicit `--project` reads it (ADR 0035). A bare run keeps
writing the site root, `doctor` keeps reporting the other checkout as a replica,
and a declared path that is missing or names a different slug is an error rather
than a silent fallback.

**Retirement is from management, not existence.** A project leaves the fleet by
an entry in `rollout.toml`'s `[retired]` table (ADR 0039) — the one file
retirement can change without writing into a project. Discovery stops picking
the checkout up, `sync` refuses it by name, the generator's gates stop holding
it, and `doctor` and `projects` report it in their own retired section with one
sentence a reader can act on — never as a finding, never as a broken replica.
Nothing is written into a retired repository: no marker, no strip, no hook
unwiring. The toolchain it carries stays in place and works standalone, which
is this section's own guarantee, and un-retiring is removing the slug from the
table. `holdmywp-theme` is the case the mechanism was shaped around: the live
theme of holdmywp.com, deployed under the name `holdmywp`, retired with zero
changes to its repository.

The repository obeys the constraint on itself too. It lives **inside** the site
it generates (ADR 0007) so that one workspace holds the generator, the site and
every project, and nothing outside `~/_DDEV/_harness` is needed to work on the
fleet.

---

## 1. Layers

```
~/_DDEV/_harness/                   the WordPress site (DDEV) — the workspace
   ├── .agents/skills/              the site control plane, generated (ADR 0001, ADR 0038)
   ├── harness/                     the generator, a git repository
   │   ├── harness/                 sixteen Python modules, all of them modules
   │   ├── sources/                 the source of truth for everything generated
   │   ├── tests/                   the unittest suite
   │   ├── mirrors/                 the upstream documentation mirrors (§8)
   │   ├── docs/adr/                the decision log
   │   └── rollout.toml             the adoption order, enforced (§10)
   └── wp-content/plugins|themes/   five project repositories
       ├── bin/harness              generated runtime, bash, no deps
       ├── .harness/manifest.json   what the generator owns + content hashes
       ├── .agents/                 canonical skills, docs, notes, tasks
       ├── .githooks/               generated, wired through core.hooksPath
       └── .config/                 tooling configuration
```

The generator is a **sibling** of `wp-content/`, never below it: project
discovery reads `wp-content/plugins` and `wp-content/themes`, so the generator is
not a project and `rollout.toml` never lists it (ADR 0007).

Two runtimes, deliberately different:

| | language | who runs it | why |
|---|---|---|---|
| `harness` (this repo) | Python 3.11+, stdlib only | the owner | file generation, drift detection, skill I/O, registry, the documentation lookup |
| `bin/harness` (in projects) | bash | any developer | must work with zero installs, in DDEV or on the host |

Python is used where the artifact is *management*; bash where the artifact must
*run anywhere*. A project never needs Python.

The **site root** is a sync target as well as the projects (ADR 0001). The
orchestrator resolves skills from the workspace root, and the owner's workspace
is the site, so the fleet's own playbooks are generated into
`<site>/.agents/skills/` and not only into the projects (ADR 0038).

**The site also carries the agents' write path** (ADR 0055). The site root is
the one WordPress every checkout of every project ships to, so the editing
contract's server side is a mu-plugin there, `wp-content/mu-plugins/harness-bridge.php`:
seven abilities on the WordPress Abilities API (6.9+) — read environment,
registry catalog, markup validation, post structure and raw content, the
contract write, revision restore. Read-only abilities are public (discovery
shows them to an MCP client); raw content and every mutation are not — they
answer to an authenticated session whose `permission_callback` checks
`read_post`/`edit_post` on the id the input names, never a global capability.
The write is the contract `docs/ai-blocks/04-mcp-contract.md` states, made
executable: content hash refused on drift, dry run that touches nothing, one
revision per save verified and its id returned, idempotent replay by
`operation_id`, `post_content` written as an opaque string. The bridge no-ops
on a WordPress older than 6.9 and needs no MCP plugin to run — the Abilities
API's REST routes and WP-CLI 3's `wp ability` answer without one; the MCP
Adapter plugin is the transport that lets Claude, Cursor and friends discover
the public half, and `doctor` reports its presence rather than installing it.

---

## 2. Ownership classes

`harness sync` writes files, and it must never destroy hand-written work. Every
managed file is assigned exactly one class, of **seven** (ADR 0001, ADR 0013):

| class | behavior | example |
|---|---|---|
| `owned` | fully generated; hand edits are overwritten | `bin/harness`, `.githooks/*`, `.agents/skills/**` |
| `block` | only the region between `<!-- harness:start -->` / `<!-- harness:end -->` is rewritten | `AGENTS.md`, `workflow.md`, `README.md` |
| `merge` | a declared set of keys is merged into a structured file, and a declared list of keys is deleted; everything else is untouched | `composer.json` `scripts`, `package.json` `scripts` and `devDependencies` |
| `lines` | **appends** what is missing; never removes, never reorders | `.distignore`, `.gitignore` |
| `seed` | written **once** if absent, then the project's; never rewritten, never drift | `.config/phpcs-project.xml`, `.config/phpstan-project.neon`, `README.md` |
| `mirror` | generated from another file **in the same project** | — (no subject today; ADR 0036) |
| `adopt` | never written; only checked against a policy and reported as drift | — |

**`lines`, not `adopt`, is the class of an exclusion list** (ADR 0013). A line
list has no structure to merge into and no comment syntax worth relying on, so
the only safe operation is append: add what is missing, never remove, never
reorder. It also has to be *written* — a project that never had a `.distignore`
must be given one, or every packaging gate is unreachable for it, which is what
happened to every theme before this class existed. `adopt` means "never written",
so it cannot be the class of the one file the harness must create.

**`adopt` has no subject today.** Nothing in `sources.py` uses it: every file the
harness cares about is either written or is the project's own. `.config/phpstan.neon`
was its last example, and it is `owned` now (ADR 0018) — leaving it to the
project is how the three plugins came to be on level 6 and the four themes on
level 5 with nothing comparing them. The class stays in the vocabulary because
deleting a word from a frozen vocabulary to make a table add up is the worse
trade.

**`mirror` has no subject today either** (ADR 0036). It was the
`.agents/skills/**` → `.reasonix/skills/**` re-render, written because Reasonix
was believed to read skills only from the workspace root. The binary's discovery
table lists `<repo>/.agents/skills` among its project roots, so the second copy
was removed; the class stays in the vocabulary for the same reason `adopt` does.

**A `merge` may delete a key it supersedes** (ADR 0019). Adding keys alone was
not enough: a script the harness replaced survived every sync, so `tdf-theme`
kept `build-js`, `build-i18n` and `zip-theme` pointing at `.config/*.js` files the
migration had already deleted. The removal list is a reserved `x-harness` key
inside the merge template, it names keys individually — never a pattern — and it
only ever names something the harness generated or superseded. It is reportable
and idempotent like the rest of the class: a merge is satisfied only when the
declared keys are present *and* the deleted ones are absent.

The `block` class already existed in these repos as `<!-- graft:start -->`; it is
generalised, not invented. A `block` source may **name** its region — `README.md`
carries the unnamed default and a `compat` region — so one file can hold two
managed regions without either knowing about the other (ADR 0032). The name slot
is only a marker when a second colon closes it, so `<!-- harness:start-notes -->`
stays ordinary prose.

One destination carries **three** sources when they are ordered rather than
competing. `README.md` is `seed`ed once with a skeleton — a project with no
README has no onboarding at all — and the two marked regions inside it are then
`block`-managed: the development onboarding, then the compatibility facts read
from the plugin or theme header. The skeleton is written first on purpose,
because the blocks fill the empty markers it leaves behind, and a test asserts
that order. Any other pair on one destination is two sources disagreeing about
one file.

The **default** region is the unnamed `<!-- harness:start -->` pair, and it is
the only one the engine will insert. A `block` written into a document that has
no region yet lands where a reader would look for it: before the earliest of
`## Support`, `## Contributing`, `## License` or `## Changelog` if the document
has one, appended only when it does not. Appending put the development section
of a README after its colophon, where it read as an afterthought.

A **named** region is never inserted. Where a requirements table belongs is a
decision about the document that the payload cannot make, so a document without
the markers is reported rather than guessed at, and the markers are placed once,
by hand, from `docs/README-CONTRACT.md`.

**The scaffold is a third channel, and its content behaves like a seed with a
ledger (ADR 0040).** `harness scaffold <slug>` writes a block theme's first
files — `style.css`, `theme.json`, templates, parts, patterns, per-block
stylesheets, `functions.php`, the two manifests the merges need — from a token
configuration committed in the project (ADR 0043), once, into a directory that
does not exist yet. The files are declared in `harness/scaffold.py`, never in
`SOURCES`: a sync source ships on every run, a scaffold file ships once, and
the two lists are asserted disjoint. Nothing re-renders scaffold content after
the first write — no drift gate reads it, and the sync manifest records none
of it — but the project carries `.harness/scaffold.json`, a ledger of the
tokens' hash and a hash per file, so `scaffold --regen` can re-render a design
change while refusing every file the project has edited since. The command is a
pure function of (slug, tokens): two scaffolds from the same configuration are
byte-identical, which the suite asserts. It creates no repository and commits
nothing; adoption follows the owner's `git init` and first commit unchanged.

---

## 3. Backend resolution (DDEV first, host fallback)

**The runtime resolves it, for both levels, with no per-project helper**
(ADR 0003, ADR 0014, ADR 0037):

```
1. .ddev/config.yaml present AND ddev responds -> ddev exec  (preferred)
2. otherwise                                   -> host shell
```

- DDEV is the target platform. The host is a **last resort**, not a second
  implementation: it answers when DDEV is not running or the project has no
  `.ddev/`, and a command that needs PHP or Node fails there with the tool
  named. LocalWP was removed as a backend (ADR 0037).
- `php`, `composer`, `node`, `npm`, `wp` all resolve through the backend. The
  host is never used implicitly when a project backend exists.
- **graft resolves through the backend too** (ADR 0026). It used to be the one
  exemption — an nvm-installed Node binary under
  `~/.nvm/versions/node/*/bin/graft`, run on the host against a checkout the
  runtime otherwise refuses to touch from outside. The DDEV web image installs
  it now, from a generated `.ddev/web-build/Dockerfile`, so one install serves
  every project in the site; each project also declares the same version as a
  `devDependency`, which is what makes a single-clone checkout standalone
  (DESIGN 0). Both read one declaration, `harness/graft.py`. Measured, the
  container path is faster than the one it replaced (1.5 s against 1.9 s per
  query): resolving the newest nvm node cost more than entering the container.
  The runtime prefers the project's own `node_modules/.bin/graft` because that
  is the version the project declares.
- **The backend is resolved once per command, and the entry point crosses the
  boundary once** (ADR 0031). When the backend is a container, `main` re-invokes
  the runtime inside it, with the argument vector unchanged, and *replaces* the
  process: the exit status and the stdout/stderr split stay the inner runtime's
  own, which is what the hooks read. Every step after that is an ordinary `exec`
  at about 10 ms instead of its own `ddev exec` at 0.8–1.3 s. Measured on
  `updatronix`, `doctor` went from 16 crossings to **2** and from 25.5–26.9 s to
  **8.9 s**; the two remaining crossings are the probe that decides whether DDEV
  is running, and the re-entry itself. Four output lines differ, and all four are
  facts about *where* the runtime is running rather than about what it found —
  the two root paths and the two backend labels. `help` is answered outside the
  container: it crosses nothing, and needing DDEV up to print the usage text
  would be a regression bought with a speedup. The `HARNESS_*` knobs are
  forwarded explicitly, because `ddev exec` carries no arbitrary host variables
  into the container; a knob read inside the runtime and not named at the entry
  point would read as unset there, so the list is derived from the file by
  `tests/test_runtime.py` rather than trusted.

### The code graph is part of the toolchain

`graft ask` is not a convenience; it is how an agent reads a project without
reading it whole. Three things in the runtime exist for that and nothing else:

- `bin/harness graft ensure` builds the graph **only if there is none**. It runs
  in `pre-commit`, where it is a no-op on a checkout that has ever answered a
  query and the 10 s budget is untouched.
- `bin/harness graft check` **refreshes, then verifies**. Upstream `graft check`
  never refreshes, so a plain call reports drift for every file edited since the
  last query — every push that changes code — and a gate that fires wrongly is a
  gate that gets bypassed. The pair answers what a push can: does the cache
  describe this tree, and can it be rebuilt when it does not? It runs in
  `pre-push` (ADR 0027).
- `bin/harness setup` builds it, so the cost is paid once, visibly, instead of
  inside the first answer that needed it.

A missing graph is a **warning** in `setup` and a **failure** in the gates. That
asymmetry is deliberate: `setup` is the command you run when something is
already wrong, and turning it into a second failure is how a broken checkout
stops being repairable.

---

## 4. Gates (no external CI for verification)

Verification is local-only. GitHub Actions is not a CI: three projects carry a
release workflow — the WordPress.org deploy for `updatronix` and `zenpress`, a
release asset for `holdmywp-theme` — and the other ten carry none. That is
packaging, which runs on a release, not verification, which runs before a push.

Three stages, wired through `.githooks/` + `core.hooksPath` (ADR 0010):

| stage | budget (a target) | contents |
|---|---|---|
| `pre-commit` | < 10 s | lint on staged files only, AST anti-pattern scan, the suite when PHP changed |
| `pre-push` | < 270 s | `lint` (WPCS + PHPStan, over the project), `readme check`, the project's suite, `mutation`, `counterfactual` |
| `pre-release` | unbounded | integration suite, PHP matrix, coverage, Plugin Check, i18n, packaging |

**The budgets are targets.** The hooks report what they cost and do not fail when
they are missed; `pre-commit` prints the overrun, `pre-push` prints nothing.

**`pre-push` lints the project, not the diff** (ADR 0010). PHPStan resolves types
across the project, so a diff-scoped run reports types it cannot infer from what
it was given and misses the finding the change caused in a file it did not touch.
The diff scope lives where it means something — in `mutation` and
`counterfactual`, which ask about the changed lines.

**These describe a plugin.** A theme carries no test layer (ADR 0009): its
`pre-commit` is staged lint and the anti-pattern scan, its `pre-push` is the full
lint, and its `pre-release` is the full lint, i18n and packaging. A theme still
receives all three hooks; each branches on `PROJECT_KIND`, rendered into it,
rather than asking the runtime.

**A block theme nests a second branch inside the theme's** (ADR 0041). The
`theme-block` shape adds staged CSS lint to `pre-commit`, and two soft
pre-release reports — WCAG AA contrast per style variation, and Theme Check,
which judges what ships: the never-ship tree is pruned aside for its walk
(ADR 0044) — to `pre-release`. Two further checks never reach the hooks at all
because they are generator-side: `theme.json` against the vendored trunk schema
(a `GATE_CHECKS` entry, §8) and the ~40 KB inline budget over the block
stylesheets (a `REPORT_CHECKS` entry — over budget triggers core's designed
fallback to external files, and accepting that trade is an owner's decision,
not a push's verdict).

**Two heavier checks are specification, not gates** (ADR 0049, amended by
ADR 0054). A verified-markup database for agents (`wp-blockmarkup-mcp`) and a
browser assertion that no recovery notice appears each buy a guarantee these
stages cannot, and each costs a toolchain the fleet does not carry — a second
MCP process, or a browser. They are written down with their trigger and cost in
`docs/ai-blocks/05-optional-gates.md`
and wired nowhere: no dependency, no stage, no conditional line in a template.
A project adopts one in its own hook, and its absence is a skip with a sentence.

**One gate sits outside the three stages on purpose** (ADR 0047).
`bin/harness roundtrip` asks WordPress itself whether content survives
`parse_blocks()` → `serialize_blocks()` byte for byte, and reports the first
differing line when it does not. It needs a running WordPress and a database,
so it is a command a person runs before writing or releasing content, never a
hook: `tests/test_runtime.py` asserts that no hook calls it, because a gate
that drifts back into `pre-commit` is a budget regression nobody notices. It
catches *lost* content — an attribute the parser dropped, a delimiter it
auto-closed, an escape it re-encoded — and cannot see *wrong* content, which is
the structural scan's half of the pair. Its **coverage is monotone per
machine** (ADR 0068): the last subject count lives in
`.cache/roundtrip-subject-count`, the run prints the trend, and a silent
drop — a template removed from the tree — fails with the deliberate accept
(delete the cache file) named in the message. `docs/ai-blocks/03-roundtrip-gate.md`
holds the recorded runs and the reason `wp post block *` is not the engine
(WP-CLI 2.12 does not register it).

**The round-trip has its second half** (ADR 0054). `bin/harness validate`
performs the comparison only the editor can make: each block's `save()` is
re-run over the parsed attributes and diffed against the stored markup — the
test behind "This block contains unexpected or invalid content". The engine is
the installed site's own `wp-includes/js/dist/` block library, loaded under
jsdom (a transitive dependency of `@wordpress/scripts`, so nothing is
installed, pinned or vendored), with the dependency graph read from the site's
own `script-loader-packages.php`. A theme checked against one WordPress is
checked by that WordPress's `save()`s, which is what made ADR 0049's cost
argument fall: the toolchain was never absent, it was a transitive dependency
nobody had asked a question of. On demand, never a hook — it needs a Node
process and a DOM, and a project with no site above it skips with a sentence
rather than failing a push it cannot check. ADR 0049's other two heavy checks
stay specification.

**Two commands read the site rather than the tree, on the same on-demand
terms** (ADR 0053, 0054). `bin/harness blocks` dumps the live block registry to
`.cache/blocks-catalog.json` — name, apiVersion, dynamic/static, supports,
attribute types — because an agent's allowlist and the design-slice work read
facts of the *installed* WordPress and plugins, not of anyone's memory; the
catalog is a gitignored cache an agent may delete, never state. And the Theme
Check soft gate **leaves the site as it found it**: the plugin it installs on
demand is deactivated and deleted after the walk, only when the gate itself
installed it — a gate that changes the plugin list it ran against is a gate
every later measurement has to explain, and the peashup site's plugin-count
invariant was broken twice by exactly this residue before the cleanup lived
in the command. `doctor` reports the site facts both commands and the agents
depend on — WordPress and WP-CLI versions, whether `wp post block` is
registered, whether the Abilities API is compiled in, whether the MCP Adapter
plugin is active, how many block types the registry holds — in one batched
crossing, and acts on none of them: DDEV owns the container's WP-CLI, and a
runtime that upgrades its own backend broke a fact-and-not-a-project rule it
cannot repair on the next rebuild.

**The work around the gates has its own two commands** (ADR 0056).
`bin/harness slice <mockup>` pre-cuts the design into the correspondence
table the integration fills — one row per section past the wrapper chain,
one row per effect with the `needs` column pre-filled by what the effect
requires from a zero-JS block theme (a css class for sticky, a JS decision
or drop for a marquee), the plan column left to the agent because a
proposal in a generated column gets copied, not checked. `docs/design-slice.md`
is project-owned and protected: a second run without `--force` never
overwrites the filled plan, and the table's own header says what it is —
a map, not a gate; `roundtrip` and `validate` judge the markup it plans.
`bin/harness visual` is the other bracket: captures at 1440×900 and
390×844 against `.cache/visual/baseline/`, diffed by imagemagick, a report
that fails only when `--fail-above` names the threshold — and the one
host-side command in the dispatch, because the browser lives where the
user is (the DDEV web image carries no chromium) the same way `ddev exec`
itself does. Neither is a hook, by test; both are the on-demand placement
the round-trip gate set.

**The page budget reads the delivery, too** (ADR 0057). `inline-budget`
(ADR 0041) reads the build — `assets/blocks/*.css` against the ~40 KB
line core inlines before it externalizes; `bin/harness perf` reads what
the URL actually answers with: the HTML bytes, the inline `<style>` bytes
as a share of the same line, the linked stylesheets fetched and weighed,
and the script count the zero-JS default answers to. A report, never a
failure — weight crossing the line triggers the designed fallback, which
is a trade — and it reads `.config/site-urls.txt`, the page list the
visual gate owns, renamed from 0056's first printing because the pages
that matter are one question, asked in pixels and in weight.

**The second pass closed what the research still owed** (ADR 0059). The
bridge gained `harness/read-post-markdown` — the token-cheap prose view
between the outline and the raw string — and a one-megabyte payload bound
on the write, refused before anything else happens to it: the security
skill's "bounded writes" became true of the file it describes. Three more
upstream skills were distilled with the same provenance discipline
(`wp-patterns` — the fleet's most-written artifact; `wp-ability-development`
and `wp-abilities-verify` — the design and adversarial halves the bridge's
existence makes current), the theme skill gained the advanced theme.json
section (bindings, overrides, `templateLock`, per-block stylesheets), and
the visual doc settled the two questions the reports left at the door:
which routes a storefront theme owes captures of, and why the reference
environment is DDEV rather than a wasm build — a pair against the real
store answers the client's question. The refused items carry their
reasoning in the ADR: `base_revision_id` (the hash is the content
identity), rate limiting (a local bridge with one authenticated reader),
and the server-side AI client (the harness runs agents that bring their
own models).

**The third pass audited what the first two built, and found the source
of the defect family** (ADR 0060). The hostile audit's worst finding: the
scaffold itself shipped group and button markup whose attribute JSON
declared paddings and colours the wrapper HTML never carried — the pilot
theme measured 9 subjects, 9 invalid under `validate`, every earlier gate
green on all of them, which is the clearest demonstration the L4 oracle
earned its place. The scaffold now writes save()'s exact serialization
and `tests/test_scaffold_markup.py` holds the agreement structurally: the
style attribute, the conditional classes, the double dashes of a preset
reference (a single dash is a silent style miss — the variable does not
exist). The audit's other findings closed in the same pass: the public
validate ability parses within the same one-megabyte bound as the write,
the visual command reports a dead URL as a line instead of a crash, the
markdown view walks the list blocks the editor actually emits, the replay
record is written the moment a write lands, and `04-mcp-contract.md`
carries the REST surface measured live — including the fact that a
private ability answers 404 there, which is the exposure model working,
not a missing ability. The full findings, the retraction, and the probes
live in `docs/ai-blocks/09-hostile-audit.md`.

**The markup scan answers to files, not to a shape** (ADR 0046, amended). It
runs for every project that carries `templates/`, `parts/`, `patterns/` or
`styles/` — a plugin that registers patterns has block markup to gate, and a
theme with none has nothing to report, so `pre-commit` collects those staged
files for every shape and `pre-push` runs the tree scan unconditionally, the
command itself saying when there is nothing to read. The theme-block branch
keeps what was always shape-specific: the staged CSS lint and the two
pre-release reports.

**The markup scan reads structure as well as shape** (ADR 0046). A production
defect gave it its first six rules; an AI-written `post_content` gave it the
next nine, because `parse_blocks()` is a tokenizer that never reports an error
and the editor is the only validator — in the browser, after the write. It
walks the file once (PHP regions, comments, tags, text) and reports, by rule
name: an opener whose attributes are not a JSON object, delimiters that do not
balance or nest, a PHP tag inside a block comment (inert in the database,
*executed* in a pattern file), a `className` missing from the block's own
markup, `width`/`height` on an `<img>` inside `wp:image`, HTML outside every
delimiter, a bare comment between blocks, Markdown where blocks belong. A
`styles/*.json` variation is judged for shape only — its JSON parses, it
carries no PHP tag — because design values are what that file is for. One rule
reports without failing: a block outside `core/`, since no scan can know a
site's plugin blocks. And one rule reads the markup **after decoding it for
HTML entities and percent escapes** (ADR 0064): `executable-construct` catches
what a browser runs — a forbidden element (script, iframe, object, embed,
applet, base, link, meta, the style element), an SVG script-capable element
(`foreignObject`, `animate`, `set`), an inline event handler or `srcdoc`, or a
script URL in `href`/`src`/`action` — in the form it runs in, not the form it
ships in, because a parser decodes attribute values before acting on them. The
zero-JS rule (ADR 0042) is a gate from that rule, not an intention, and a
mockup bought as a template ships its analytics snippet the same way it ships
a heading. The eight failure modes and the bytes that fail are
`docs/ai-blocks/02-markup-failure-modes.md`; the executable fixtures sit beside
them in `tests/fixtures/ai-blocks/`.

**The README is gated too, and the gate lives in the runtime** (ADR 0033, ADR
0034). `bin/harness readme check` reads four facts back from the project header —
the WordPress floor, the version it was tested against, the PHP floor, and the
version it ships as — and compares them with what the README's `compat` region
announces, with its shields.io badges, and with `readme.txt`. The region cannot
drift, because it is generated; the badges and `readme.txt` are typed by a
person, which is how a version badge came to sit at `1.1.5` while the plugin was
`1.2.0`. It reads the README's own shape as well: the H1 is the first non-blank
line (`ST1`), a banner precedes a contiguous badge row (`ST2`), the minimum
badges are present (`ST6`), `readme.txt` exists (`ST7`), the licence is GPLv2 in
the file, the header and the package metadata (`LIC1`), a table has a separator
row (`ST5`), a relative image path resolves (`LK1`), and a features or docs
bullet opens with a bold lead-in (`PR2`).

**A public plugin carries two more badges.** `updatronix` and `zenpress` are
distributed through WordPress.org; `updatronix-pro` and
`peashup-ai-product-manager` are not. The fact is declared in `.harness/public`
rather than inferred from `.wordpress-org/`, because three plugins carry that
directory. The public row adds the tested version and the live downloads count.

**The skeleton and the seeds are the same contract.** `README.skeleton.md`
starts with the H1, the banner and the badge row; `LICENSE.gpl2` and
`readme-txt.skeleton.txt` are seeded once. Editing the skeleton does not touch
the existing READMEs — a `seed` is written once, then the project's — so
the fleet was normalised in its own commits.

**Absent is not a finding, with one exception.** A project that declares nothing
has nothing to disagree with, and inventing a value for it is the defect rather
than the repair — so a header with no `Tested up to` raises nothing, and the
`compat` region renders no line for a floor the header does not state. The
exception is `readme.txt`'s `Stable tag` (`DR7`): that file is what WordPress.org
parses and the tag is part of its header block, so a `readme.txt` without one is
a gap rather than a silence, and the six themes that carried none are reported
and now declare it.

It sits in the runtime rather than only in the generator because a push is gated
in the project, and no project may depend on this repository (§0). The
generator's own `readme check` stays, and reports: it is the owner's fleet-wide
view, over every project at once.

Hooks are bash, not Husky: Husky needs `node_modules` in every repo, and the
project toolchain lives inside DDEV. `.githooks/` is committed and works for a
standalone developer with one setup command.

`core.hooksPath` is **local** configuration and lives in `.git/config`, which is
neither committed nor cloned — so wiring is a per-clone action performed by
`bin/harness setup`, never something `sync` could do.

### The generator's own gate, and what its checks are for

The generator is not exempt from the gates it ships, and until `C5` of
`docs/AUDIT-TASKS.md` it very nearly was: its `pre-commit` ran the suite and
`sync --check`, and neither can see a project. `doctor` was the only caller of
`harness/inspect.py`'s checks, `doctor` was typed by hand, and the measurement of
what that costs is twenty-one findings — three `tracked-but-ignored`, nine
`stale-lock`, nine `replicated` — sitting in a fleet whose last register called
itself finished.

The checks are one partition now (ADR 0021):

| | what it is | who fails on it |
|---|---|---|
| `GATE_CHECKS` | a declaration and its use disagreeing, in a file the fleet is answerable for | the generator's suite, over every project in the registry |
| `REPORT_CHECKS` | a **moment**, not a state: a killed run's substitution still in the tree, a run in progress, a lock the next run takes over | nobody — `doctor` prints it and the next `counterfactual` run repairs it |

`tests/test_fleet_state.py` runs the gates over every project `load_projects`
returns and asserts no findings, so a project's generated config that lost an
include fails a commit without anyone running `doctor`. It is deliberately not
`doctor` in `pre-commit`: `doctor` reports and never fails, which is the
judgement the fleet's trust in it rests on, and it carries the replication scan.
The suite test cannot be skipped by a `--no-verify` on a project, and it costs
**13.8 s** against a **38 s** suite — most of it the two git calls per project
that `tracked-but-ignored` makes.

`placeholder-modifier` is the only gate that reads a stylesheet (ADR 0023), and
it was written for a defect this class had never held: a rule nested in an SCSS
`%placeholder` whose selector is a *new* compound is a placeholder of its own,
and Sass emits nothing for one no rule extends. The adoption converted `.card`
into `%card` for `scss/at-extend-no-missing-placeholder`, so `&--cta` became
`%card--cta`, and five classes the site's pages wear left a bundle that stylelint,
the build and WPCS had all passed.

It reads the three things it compares the way Sass reads them, which is as
**lists**: a nested selector is a selector list, so `&--cta, &--special` names two
placeholders and an item that keeps the compound does not hide the items after
it; a placeholder definition is a selector list, so `%pink,\n%white { … }` declares
both names whatever line the brace sits on; and the walk is transparent through an
at-rule while it stops at a nested rule — a `&` inside `@media` or `@include` still
resolves against the placeholder, whereas inside `.child { … }` it is `.child`, and
that rule keeps the placeholder as an ancestor.

---

## 5. Anti-tautology rules (machine-enforced)

A test that cannot fail is worse than no test, because it reports coverage.

**This section describes a plugin.** A theme carries no test layer (ADR 0009), so
it has no anti-tautology gate to enforce these rules on — the runtime says so in
one place, `_require_test_layer`, and the hooks branch on `PROJECT_KIND` rather
than running a suite that carries nothing.

Enforced by tooling, not by prose:

- **Infection PHP on the diff only** (`--git-diff-lines`), `minMsi: 70`, scoped
  to changed files. Never global at the start.
- **AST bans** (deterministic, no LLM): `assertTrue(true)`, `assertFalse(false)`,
  `assertNotNull` on a literal, `markTestSkipped()` with no reason,
  `expectException()` with no message, assertions inside a `try { } catch { }`.
- **Hand-written WordPress stubs are banned in the integration suite.** The unit
  suite may stub, but the stub file is generated from the real signatures and
  reviewed, never typed by hand. The integration suite loads real core.
- **A test that survives a mutation is a finding**, not a warning.

**Both diff-scoped gates judge the push, and the base is the branch's
upstream.** `mutation` and `counterfactual` do not carry a base each: one helper,
`_mutation_base`, resolves `git rev-parse --abbrev-ref --symbolic-full-name
@{upstream}` — the commits a push would send — and hands it to both, so the two
cannot disagree about which diff they are judging. `HARNESS_MUTATION_BASE`
overrides it, and a branch with no upstream falls back to `HEAD`, its own
working tree, saying so.

It used to be `origin/HEAD`, and that is `origin/main` in every project of this
fleet. Measured on 2026-09-27: a one-line edit was judged against the whole
`major/harness` migration — `counterfactual` read "94 substitutable changed
line(s), 12 executed" and hit its cap on the first substitution, and the two
plugins' pre-push cost 130 s and 421 s mostly for it. `--git-diff-lines` is there
to judge the change, and a base that makes it judge the migration is the wrong
base.

### What the MSI floor is expected to absorb, and where the classification lives

Two decisions, recorded here because both surprise an author and the register
that produced the counterfactual marker found them implicit:

1. **The MSI floor absorbs equivalent mutants by design.** `--min-msi=70
   --min-covered-msi=80` is a *ratio over the diff's mutants*, not a count, and
   the margin exists so that a change can carry mutants no test can kill. A
   mechanical sweep — which is what a floor raise forces — is what spends it:
   `CastBool` removal on any `(bool)` in a condition, `(string)` on a
   concatenation operand, and an integer clamp standing behind another clamp.
   Measured in the raise this section is written from: `updatronix`'s one swept
   file went from 14 mutants to 67 and the covered MSI fell from 92 % to 58 %
   **with no test regression at all** — the tests that brought it back to 82 %
   are part of the sweep's cost, not of any feature.
2. **The classification lives in the test file that covers the line**, as a
   docblock on the test, which is what `test-author` step five asks for and what
   a reviewer reads next to the assertion. A mutant that survives is classified
   as equivalent, unreachable or a gap *there*, in the file, not in a report.

**The alternative was considered and not taken: grouping the surviving mutator
names in `bin/harness mutation`'s summary.** It would make the margin legible at
the point of failure, and it is not worth the cost — Infection already prints
its own survivor list and its own log, a second summary of the same fact is
another thing to keep in agreement, and the classification would still be
nowhere the next person looks. Said out loud here so the next round does not
take it by accident.

**`counterfactual` is not the same gate, and it does have a machine-readable
place.** Infection owns its report format and its verdict; the substitution
command reads a line of source, so it reads a claim written on that line —
`// counterfactual: equivalent — <reason>`, which reports the mutation as
classified rather than survived. A mutant Infection skips needs no such marker;
a substitution that survives on a shape `docs/TOOLCHAIN.md` calls the wrong
default does, and it fails until someone says which it is.

**The marker and `@infection-ignore-all` are two gates' claims, and a sweep runs
both.** The marker is what `counterfactual` reads on the line;
`@infection-ignore-all` is what Infection reads, statement-granular, which is the
granularity Infection works at. A line classified for one is not classified for
the other, and S3's first push is the measurement: `mutation` put the covered MSI
at 69 % against a 70 % floor — 36 mutants, 25 killed, 11 escaped — and every
escaped mutant was a `TrueValue`, `CastString`, `Coalesce` or `Foreach_` twin on a
line `counterfactual` had just classified. The run says so now: a `CLASSIFIED
equivalent` line that carries no `@infection-ignore-all`, in a project that has an
Infection config, prints one line naming the gate that was not run. A report and
not a failure, because the gate that can decide is `mutation`.

### What the reader accepts on a changed line

The substitution command reads a line of source, so where the token is replaced
and what a classification covers are its two decisions, and both have a shape
worth writing down — round two changed several of them and round three changed
the rest. The reader accepts:

- **The pattern is chosen from the code, outside the classification comment.**
  A reason is prose and may name a token the substitution list knows, so the
  comment is stripped before the first match is taken: otherwise the gate
  mutates the sentence rather than the line, and `false in the reason` decides
  a substitution the line never carried.
- **A `//` or a `/* … */` inside a string literal is not a comment, and a
  `// counterfactual:` inside one is not a marker.** The scan steps over a quoted
  region whole, with `\` escaping the next character as it does in PHP. Read
  without that, `$s = '// counterfactual: equivalent'; if ( (bool) $x ) {` was
  cut at the `//` and the `(bool)` — the token the line had been changed for —
  was thrown away, so the line was silently not substituted. A substitution
  expected and not seen reads exactly like a mutation that was killed.
- **A block comment is a marker like any other**, and what follows its `*/` is
  code rather than comment; dropping the tail was the same defect one turn
  along.
- **The token is replaced where it is code.** The substitution is made at the
  offset of the first occurrence outside the string literals and outside the
  comment, not at the first occurrence on the line. `sed s|pattern|twin|`
  replaces wherever the text is, and `$s = '(bool) is not it'; $x = (bool) $v;`
  was mutated inside the quotes — a change no assertion can observe, reported as
  a survivor, with the `(bool)` the change was about never asked.
- **A line the gate did not ask about is a number, not an absence.** A token
  carried only by the classification comment is counted (`comment_only`), and so
  is one carried only by a string literal or a comment (`outside_code`). An
  absence reads exactly like a line that was asked about and answered.
- **A classification covers a substitution, and a line can carry two.** The
  marker is per line and the substitution is per pattern, so a line with more
  than one substitution token is classified only by a marker that names the pair
  it speaks about — `// counterfactual: equivalent (bool) -> (int) — <reason>`. A
  line with a single pair keeps the bare form. Without that, first match wins and
  a claim about one token excuses whichever pair the gate applied, which is how
  `updatronix`'s delay line kept a real gap classified for two rounds.

### What a run reports

The numbers a reader needs to decide whether to trust the run, and whether the
optimisation is still paying for itself:

| line | what it says |
|---|---|
| `N substitutable changed line(s), M of them executed by the suite` | what the diff holds, before the cap |
| `C of them carry the token only inside their classification comment …` | lines the gate could not ask about (`comment_only`) |
| `C of them carry the token only inside a string literal or a comment …` | the same for a quoted string or a comment (`outside_code`) |
| `C of them carry \`<=\` only inside a \`<=\>\` …` | the spaceship operator, which the gate refuses to substitute (`spaceship_only`) |
| `X ran the covering tests alone, Y ran the whole suite` | which suite answered each substitution |
| `P covering subset(s) proved green on their own, Q answered from the cache — Q run(s) saved` | what the proof that precedes a substitution cost, and what the cache saved |
| `W substitution(s) fell back to the whole suite` | the coverage report named no test PHPUnit could select for the line |
| `U covering subset(s) do not pass on their own` + `fell back for: <filter>` | red subsets, named rather than only counted |
| `only C of the T executed changed line(s) were checked` + the lines + the cap that would cover the diff | the cap, named the way the red subsets are |

**The gate has a structural limit, measured on 2026-09-24.** Infection builds
mutants only for **class methods**: its `ReflectionVisitor` returns early when no
class is in scope ("No need to traverse outside of classes"), so a plain
function's body is never eligible. A project written as global functions
therefore produces no mutants at all, whatever its coverage, and no amount of
testing changes it.

| project (source) | files | with a class |
|---|---|---|
| `updatronix/inc` | 33 | 23 (69%) |
| `updatronix-pro/inc` | 14 | 11 (78%) |
| `zenpress/inc` | 90 | 4 (4%) |
| `holdmywp-theme` | 55 | 33 (60%) |
| the other **9 themes** | | **0** |

`bin/harness mutation` says so when it finds nothing to mutate, rather than
letting Infection report "Improve your tests!" for a gap the tests cannot
express.

**The runtime produces the coverage; Infection consumes it** (ADR 0006). Infection
would otherwise run the initial tests itself, using the config it finds in
`phpUnit.configDir` — a directory that holds both a unit and an integration
config, so it takes whichever sorts first. The runtime runs the suite the project
actually has, writes the report to `.cache/`, and hands it over with
`--skip-initial-tests`. Infection owns only the mutation policy; the runtime owns
the coverage run, so the two can never disagree about which tests were asked.

**The two gates share one coverage pass.** `mutation` and `counterfactual` ask
the same question of the same tree — which lines did this suite execute, and
which tests executed them — so the report is a function of the tree, and the
pass that produced it is keyed on the tree and kept in
`.cache/gate-coverage/<key>`. The key names every input that can change the
answer: the coverage driver (whose *identity* changes it), the runtime file's
own bytes, the PHP version and the loaded extensions, PHPUnit's version, the
config, the sources the config declares, the whole test tree — the report says
which tests covered which line, so an edited test changes it — the diff base and
the changed lines.

It is **a cache with a fallback, never a hand-off**: a gate that finds no valid
artifact runs a pass of its own, so either command still works alone. The
artifact is a directory of XML, which cannot be written atomically, so it is
staged beside its destination and moved into place with `mv -T`, and the
`COMPLETE` marker inside the stage carries the key. A reader takes a directory
only when that marker names the key it asked for, so a run killed mid-write
leaves a staging directory nobody reads. Neither gate deletes the location, and
the shared invocation is the *stricter* of the two the gates used to make: it is
bounded by `HARNESS_COVERAGE_TIMEOUT`, its stdin is detached, and a non-zero exit
fails the gate with PHPUnit's 124 told apart from a red suite — which `mutation`
did not do before, and which is why both commands now emit the same two
messages. Measured on `updatronix` on 2026-10-07: a cold `counterfactual`, which
ran its own pass, took 8.97 s; the same command against a warm artifact took
5.55 s and ran no PHPUnit at all.

**`bin/harness counterfactual` is the mechanism for the code Infection cannot
reach.** It substitutes one token on one changed line of the diff, runs the
fastest suite that has tests, and reverts — in a `trap`, because it edits source
files. If the suite still passes, nothing it asserts depended on that line.

It is deliberately blunt and weaker than Infection: Infection rewrites an AST node
and knows the mutant parses, this rewrites text and has to check, so `php -l` runs
after each substitution and a mutation that does not parse is discarded rather
than counted as a kill. The patterns are the unambiguous ones; bare `<` and `>`
are absent because they also occur in `=>` and `->`. `<=` stays, and it is
refused where it is half of a `<=>`: substituting there produces `<>`, which
parses and compares differently, so the gate would have checked an operator the
line does not carry — measured on `updatronix`, whose line 190 carries a
spaceship and came out as a survivor for it. A line the refusal passes over is
counted (`spaceship_only`), like every other line the gate did not ask about.

**It is wired into `pre-push`, next to `mutation`.** The two hand over to each
other: when Infection has nothing to judge it says so and exits 0, and
`counterfactual` answers for the lines the suite does execute. Without that split
the gate was impossible to satisfy — zenpress generated zero mutants and could
therefore never pass `pre-push`.

It asks only about lines **the coverage report marks as executed**, which is what
makes it a gate rather than a report. A mutation on a line nothing runs is not a
weak assertion, it is no test at all, and counting it as a survivor hides the
difference between "your suite is weak" and "your suite is absent". Measured:
without the filter zenpress read "12 survivors out of 12"; with it, "2 of 2
killed" and pass.

The one thing it still fails on, and it is not a threshold anyone invented: the
diff changes substitutable lines and the suite executes **none** of them. That is
a coverage finding, and it exits 1 rather than passing quietly.

**The cap, and why it is twelve.** `HARNESS_COUNTERFACTUAL_MAX` bounds how many
substitutions one run performs, because each is a run of the covering tests and
the command cannot go below the coverage run that decides which lines are worth
asking about at all. Measured on `updatronix-pro` on 2026-09-27: the coverage run
is 93 s, twelve substitutions are 98 s (8.2 s each), and the whole command is
191 s. The pre-push of a push that touches twelve covered lines in that project
measured 317 s, against a 360 s target.

So the cap is a cost decision rather than a coverage one, and it is old enough to
have outlived its cost: it was set when a substitution cost a whole suite — 31 s
on that project, so twelve of them were 372 s on their own. The covering tests
made a substitution cheap and the cap stayed where it was, which is the shape of
decision this document exists to record rather than to leave implicit. It stays
at twelve: the coverage run is now the floor of the command, the remaining
seconds buy the *first* twelve lines rather than all of them, and raising the
default puts the fleet's slowest push over its own budget instead of in it — 12 ×
8.2 s is 98 s of a 360 s target that is already spent on the project's own suite.

What was missing was not a bigger cap, it was the report. The command said how
many lines it had not asked about and nothing about which, which is a number
nobody can act on: twelve of thirty-two does not say whether to raise the cap for
this run or to go and read the code. It names them now — up to ten, then how many
more — and names the cap that would cover the whole diff.

**What bounds `mutation`, and the answer is nothing in this harness.** The cap
above exists because `counterfactual` runs the covering tests once per
substitution and cannot go below the coverage run that decides which lines are
worth asking about. `mutation` has no equivalent: Infection builds a mutant for
every operator on every line the diff changed and runs the project's suite once
per mutant, and nothing here bounds either the lines or the mutants per line.
Measured on 2026-09-27 on `updatronix-pro`, the two stages timed apart on a
working tree that touches a stated number of covered lines of PHP:

| changed covered lines | `counterfactual` | `mutation` |
|---|---|---|
| 50 | 690 s | 198 s |
| 100 | 915 s | 249 s |

Which is the register's premise corrected by the measurement rather than
confirmed: `mutation` is the *cheaper* of the two at both sizes. Infection runs
its mutants in parallel across `nproc` threads and one push's diff is a small
part of a project, so its cost grows with the diff and stays under a stage that
spends a coverage run plus one suite per substitution in series.

The decision is to leave it unbounded, and the reason is what the gate is for.
The diff scope is the whole point of `--git-diff-lines`: it judges the change,
and the alternative to judging all of it is judging part of it. A cap shaped
like `HARNESS_COUNTERFACTUAL_MAX` would name the lines it did not judge, and it
would still be a mutation gate declining to answer the question it was asked.
`counterfactual`'s cap is a *cost* decision over lines Infection cannot reach at
all, and it is affordable to raise and to report for exactly that reason;
`mutation`'s cost is the project's own suite, which is a property of the project
rather than of the diff.

What holds the cost is the budget, and the budget is now a measurement of the
diff size it claims to hold: `sources/common/hooks/pre-push` names the twelve
covered lines its target was measured at and carries these figures beside it. A
larger push costs more and the hook says so on the way out rather than failing
on it — which is what "the budget is a target" has always meant, and it is now
written down next to the numbers it is about.

Version constraints verified, not assumed: Infection `>= 0.32.7` for PHP 8.4,
supports PHPUnit 9 through 12, requires Xdebug/phpdbg/**pcov** plus
`pcntl`/`posix` in the container.

---

## 6. WordPress-native toolchain (maximum strictness)

**There is one toolchain, it is WordPress's, and nothing bespoke sits beside
it.** Every project runs exactly this and nothing else:

| need | tool |
|---|---|
| JS/TS build | `@wordpress/scripts` |
| CSS build, a theme with no JavaScript | `postcss` + `cssnano`, no bundler (ADR 0042) |
| JS lint/format | `wp-scripts lint-js`, `wp-scripts format` |
| CSS lint | `wp-scripts lint-style` |
| PHP standards | WPCS 3.x (`WordPress` ruleset: Core + Extra + Docs) **+ `PHPCompatibilityWP` + `VariableAnalysis`** |
| Static analysis | PHPStan level **8** + `szepeviktor/phpstan-wordpress` + `phpstan/phpstan-strict-rules` + `phpstan/phpstan-deprecation-rules`, in a **generated** `.config/phpstan.neon` |
| i18n | `wp i18n make-pot` / `make-mo` / `make-json` / `make-php` |
| Packaging | `wp dist-archive`, driven by `.distignore` |
| Plugin compliance | `wp plugin check` |

The CSS row is a scope narrowing for `wp-scripts`, not a widening of the
toolchain: postcss was already inside the dependency lists `@wordpress/scripts`
drags in, a zero-JS theme's build is flatten-and-minify with nothing to bundle,
and the condition is derived from the tree — a project that later adds
JavaScript moves to the `wp-scripts` row the day the file appears.

This table used to carry a third column naming what each tool *replaced* —
`custom esbuild*.js`, `custom eslint.js`, `custom zip.js` — and it was read,
more than once, as a description of what the projects still run. It is gone.
What a migration removed is the record of a moment: it belongs in the ADRs and
in `docs/MANIFEST.md` section 4, both of which say so in their own titles. This
document describes the system as it is, and a cell reading `custom …` in it is a
bug in this document.

Two ways to check that without opening thirteen repositories: every
`package.json` script in the fleet begins with `wp-scripts`, `bash bin/harness`,
`composer` or `npm` — never `node`, `eslint`, `prettier` or `gulp` — and
`harness/inspect.py`'s `legacy-toolchain` and `script-target` checks report
nothing on any project.

**A block that declares a script module is built by its own scan** (ADR 0022).
`@wordpress/scripts` builds scripts and modules in two webpack passes, and entry
points listed on the command line reach only the script pass:
`getWebpackEntryPoints` returns an empty set for the module pass whenever
`WP_ENTRY` is set, so a `viewScriptModule` is compiled by the wrong pass, as a
classic bundle, against `wp-interactivity` — a handle WordPress stopped
registering in 6.7. A scan returns *only* what `block.json` declares, so the
entry list cannot simply be dropped either: the theme's own `assets/build/index.css`
is absent from the output. `project.detect_build_targets` emits two targets for
that one shape and no other — the project's own bundles with the entry list, and
the block left to scan with `--experimental-modules` — and `build_command` runs
them in that order, because the flag is also what turns `output.clean` off and
the invocation that may clean has to come first. `start_command` watches both
targets rather than the first, with the flag on both: a watch never returns, and
two concurrent watchers sharing one `--output-path` clean each other's files. No
project carries a `webpack.config.js` for this, and a block that declares only
classic fields keeps the single invocation and its entry list.

**"Maximum strictness" is a reference, not an adjective** (ADR 0017). The floor
already installed the strict packages —
`phpcompatibility/phpcompatibility-wp`, `sirbrillig/phpcs-variable-analysis`,
`phpstan/phpstan-strict-rules`, `phpstan/phpstan-deprecation-rules` — and the
generated configuration referenced none of them, so `testVersion` was inert and
the rules were never loaded. The generated `.config/phpcs.xml` now references
`PHPCompatibilityWP` and `VariableAnalysis`, and `.config/phpstan.neon` includes
`phpstan-strict-rules/rules.neon` and `phpstan-deprecation-rules/rules.neon` at
level 8 — **generated rather than hand-written** (ADR 0018), because a config no
one owns is the config that drifted from level 6 and 5 with nothing comparing it.

`WordPressVIPMinimum` is deliberately **not** in the fleet's ruleset, and
`automattic/vipwpcs` is not installed either: the standard is written for
WordPress.com VIP hosting rather than for a project that ships anywhere, and it
fires on a plain child theme. Nothing references it, so the package is off the
floor list and out of every `composer.json`. `.config/phpcs-project.xml` and
`.config/phpstan-project.neon` are the two escape hatches; an exclusion in either
says why, and excludes the narrowest thing that covers the case.

The strict rules disagree with WordPress's own API on purpose — `get_option()`
returns `mixed`, `$wpdb` properties are dynamic — so what they report is mostly
the type system asking to be told something, and the fix is to type the value
where it enters the code. What each project pays is measured and recorded in
`docs/TOOLCHAIN.md`.

**A lock is read by its content, not by its clock** (ADR 0021). `stale-lock`
compared mtimes until 2026-09-27, and the fleet measured the two ways a clock is
wrong at once: nine themes reported because a `sync` had written `composer.json`
later than `composer.lock` without changing anything the lock records, and
`anrh-theme` stale and unreported because its two files share an mtime to the
second. Measured with Composer's own `Locker::getContentHash` over the thirteen
projects: **three match, ten differ** — the ten are the projects whose
`composer.json` requires `php: >=8.1` while the lock recorded the `>=7.4` it was
resolved for, the ADR 0017 floor raise with no `composer update --lock` after it.
The check reads the lock's `content-hash` now, and for npm the four dependency
maps its root entry mirrors, which is what `npm ci` refuses on. The merge does
not own that file — it owns three `scripts` keys, and the hash covers the whole
manifest — so "skip a file the merge owns" was the one answer that could not see
the defect it was built for.

**Packaging is `wp dist-archive` — for a plugin and a theme alike** (ADR 0004,
ADR 0008). `wp-scripts plugin-zip` does not read `.distignore` at all; a second
exclusion list kept in agreement by hand is what `zip.js` was, and it is gone.
Two `.distignore` rules came out of shipping a broken archive, and both are why
the list is `lines` and unanchored: **no leading slash** (`dist-archive` compiles
each line to `zip --exclude '*/<line>'`, so `/build` becomes `*//build/*` and
matches nothing) and **no bare `build`** (in a zip pattern `*` crosses `/`, so an
unanchored `build` swallows `assets/build/` as readily as `build/infection.json`).
The reports that made someone try the second one live in `.cache/` now.

**A project that declares a runtime dependency ships its vendor tree** (ADR
0028). `vendor/` was on the never-ship list, because in thirteen projects
`vendor/` was 176 MB of PHPStan, PHPCS and PHPUnit and no `require` named
anything but `php`. That list is `lines`, so the generator cannot take the two
lines back off a project — what it can do is stop handing them out, and let the
runtime decide per project from the manifest it can read: the prune moves a
development `vendor/` aside only for a project that does not ship one, the
archiver refuses one at the archive root for the same set, and for a project that
does ship one `bin/harness zip` installs a `--no-dev` tree for the duration of the
archive and the verifier checks Composer's own `dev` flag in what came out. The
two mechanisms are not redundant: with `vendor/` both excluded by pattern and
moved aside, each was hiding the other's absence, and the archive was correct
only because the pruning happened first.

**The archive is named by the project, not by its checkout** (ADR 0029).
`wp dist-archive` roots an archive at `basename(realpath($path))` and offers no
flag for it, so a project whose deployed directory is not its checkout directory
cannot be packaged correctly by handing the command that checkout. `.harness/archive`
declares the name — the same override idiom as `.harness/shape` — and `cmd_zip`
stages a hardlink farm of the tree under it to build the archive from. One project
needs this: `holdmywp-theme` deploys as `holdmywp/`, which is also the only name
its updater has ever looked for.

PHPUnit stays on **9.6** on purpose. It is what `wordpress-tests-lib` and
`yoast/phpunit-polyfills` expect, it runs on PHP 8.1 through 8.4, and Infection
supports it. Moving to 10+ would drop the PHP 8.1 leg, which is the leg worth
having. Revisit only when PHP 8.1 support is dropped.

**Coverage uses PCOV, not Xdebug** (roughly 10x faster); Xdebug stays available
on demand for step debugging, off by default. The driver is chosen at run time —
pcov if loaded, xdebug if loaded, otherwise `xdebug.so` for that invocation
(ADR 0003) — and it is named in an `.ini` on PHP's scan path with
`PHP_INI_SCAN_DIR` exported, so PHPUnit's `@runInSeparateProcess` children
inherit it (ADR 0016). `-d` reaches only the process it is passed to, which is
how a project with eight isolated test classes came to fail coverage with "No
code coverage driver available".

**Every tool in this table applies to a plugin and a theme alike, except the test
tooling.** A theme carries no test layer (ADR 0009), so it has no PHPUnit, no
Infection and no `bin/install-wp-tests.sh`; WPCS, PHPStan, ESLint, Stylelint, the
i18n commands and the packaging all apply unchanged.

---

## 7. Skill pipeline

The owner's skills are canonical in `.agents/skills/<name>/SKILL.md`, written in
an agent-agnostic frontmatter. That is the only copy a project carries:
orchestrators list `<repo>/.agents/skills` among their project discovery roots
(ADR 0036), so the mirror that used to sit at `.reasonix/skills/<name>/SKILL.md`
was removed.

**Fleet skills are authored once here and identical in every project** (ADR 0005).
They live in `sources/skills/` and are synced like any other source; a skill that
applies to every project is a harness file, not thirteen project files.

**A fleet skill may carry `references/`** (ADR 0030). The WordPress
Documentation Style Guide is 417 KB of rules, and a skill that names a standard
and carries none of it is the variance bug the `documentation` skill itself
describes — four skills name the guide today and not one rule is reachable from a
project. So `sources/skills/<name>/references/**/*.md` is declared like the rest
of the skill: class `owned`, written to `.agents/skills/<name>/references/`. A
reference is reached from the skill body's pointer and never inlined, which is
where the guide's 100k tokens would otherwise land on every turn.

**The references are projection, not source.** They are cut from
`mirrors/wordpress-documentation-style-guide-consolidated.md` by
`mirrors/tools/build_style_guide_references.py`, which maps each page by the URL
path on its `**Source:**` line — never by page order — and exits non-zero on a
page it cannot place, because a short rebuild must not look complete. A rebuild
therefore changes every project in the fleet, so a test asserts the checked-in
files are byte-identical to a fresh build: a hand-edited reference is a failure,
and an upstream revision cannot reach the fleet unseen.

Third-party skills from skills.sh never land in a project directly:

```
harness skills search <query>    skills.sh HTTP API (npx skills needs node, absent on the host)
harness skills fetch <pkg>       into vendor/skills-cache, sha256 + provenance recorded
harness skills scan <pkg>        deterministic safety scan, no LLM
harness skills distil <pkg>      rewrite into house format with attribution
harness skills promote <pkg>     accept a completed distillation brief
harness skills list              show the quarantine
```

Only the distillate reaches `.agents/skills/`, and only `harness sync` reaches a
project. `install_source` requires a **direct `SKILL.md` URL**, not a GitHub
directory, so fetch resolves `owner/repo/skill` through the GitHub tree API
first.

**Fetch reads both repository layouts** (ADR 0020). The common one is a folder
named after the id — `<anything>/<skill>/SKILL.md`, shallowest match wins. The
second is a repository that *is* the skill: `blader/humanizer` keeps its
`SKILL.md` at the root and has no `humanizer/` folder, so a root file is accepted
when the repository name equals the skill name. Treating that as "no `SKILL.md`
at the declared path" is what kept a working English humanizer out of the
catalog for two rounds.

**The pipeline also takes skills from a GitHub repository** (ADR 0048). `fetch`
already resolves a direct `SKILL.md` URL through the tree API, which is exactly
what `owner/repo/skill` is, so the AI-block round's four sources —
`wp-block-development`, `wp-block-themes` and `wp-abilities-api` from
WordPress's own `agent-skills`, and `gutenberg-content` from a
community authoring skill — went through the same four steps as any other
third-party input. The distillate is rewritten rather than trimmed: the
upstream skills call Node scripts and read `references/*.md` beside them, and
neither exists in a project of this fleet, so what survives is the advice that
is true here and the tooling is dropped. Provenance (URL, sha256, fetch date)
stays in the frontmatter, one line above the advice it vouches for. One of the
five new skills, `ai-block-integration`, is authored here rather than distilled:
the contract for machine-written block content, which is a fleet rule and not
a third party's opinion.

**`promote` has two gates, and both refuse** (ADR 0020). A brief still containing
`TODO(` is an unread brief. A brief the deterministic scan blocks — a credential,
an instruction override, an executable payload — is a live prompt that would run
with the owner's permissions, so the same rules are re-run over the text being
installed rather than left in the report `distil` wrote. An advisory finding is
still a finding a person decides on.

External skills are treated as **untrusted input**: they are prompts that would
otherwise execute with the owner's permissions.

The generator's **own** playbooks are not here. The orchestrator resolves skills
from the workspace root, and the workspace is the site, so `sync`, `doctor` and
`distil` are the `harness` skill and routing and onboarding are the `fleet`
skill, generated into `<site>/.agents/skills/` from `sources/site/agents/`
(ADR 0012, ADR 0001, ADR 0038).

---

## 8. Documentation mirrors

The large upstream documentation mirrors live **here**, not in the projects
(ADR 0012) — and, since the block theme, one upstream *spec* does too (ADR 0041):

```
mirrors/
  docs-library.md                                      2.2 MB — the WordPress.org handbook pages
  wordpress-documentation-style-guide-consolidated.md  1.0 MB — the style guide and glossary
  theme-json-schema.json                               114 KB — the trunk theme.json schema
  manifests/                                           the URL lists the rebuilders consume
  tools/                                               the rebuilders, with tests
```

The schema is the mirror that is not prose. The handbooks are a lookup service;
the schema is what `harness/themejson.py` validates every `theme.json` against,
so it carries a `sha256` in `mirrors/manifests/theme-json-schema.json` and its
fetcher refuses bytes that do not match it — an upstream spec the gate depends
on changes as a deliberate two-step (update the manifest, fetch), never as a
surprise on someone's network. The validator implements a subset of draft-07 and
refuses to load the schema at all if upstream adopts a keyword it does not
implement: the subset cannot quietly stop validating a keyword.

**Access is by lookup, never by load:**

```bash
./bin/harness docs find "<query>"          # ranked excerpts with line references
./bin/harness docs find "<query>" --limit 5 --json
```

Every result carries the `file:line` that proves where it came from, because an
excerpt without a reference cannot be checked. The command exits 1 when nothing
matched, so a shell can tell a miss from an empty mirror. An agent that opens a
2.2 MB mirror has destroyed its own context, which is why the mirrors are not in
the projects any more.

**A project keeps the half it wrote.** Its `.agents/docs/docs-library.md` holds
the sections, the `### Key Resources` lists, the Agent Directives and the project
pointers — 1238 lines in the two projects that carry one — and the fetched page
text those links point at is the mirror. The two projects' appendices turned out
to be the same document apart from the marker name, so one mirror serves both.

**A project also keeps files the harness never writes.** `.agents/HOW_TO_USE.md`,
`.agents/README.md`, `.agents/templates/**` and the extras under `.agents/docs/`
(`BUILD.md`, a `README.md`, a reference document) exist in some projects and not
in others. None is a `sync` source and none is in the manifest; they are the
project's own, and a project that has none of them is not incomplete. The only
file under `.agents/docs/` the harness touches is `docs-library.md`, above.

The rebuilders are stdlib-only, take `--manifest` and `--out`, and write a page
that could not be fetched into the mirror as a visible `FETCH FAILED` section
rather than leaving it out: a short rebuild must not look complete. A host with
no Markdown export — GitHub, W3C, `web.dev` — gets a stub that says so, because
this does not scrape third-party HTML. `mirrors/README.md` is the map.

---

## 9. The harness harnesses itself

This repo is not exempt from its own rules. It gets:

- `AGENTS.md` with project facts, workflow and hard rules of its own.
- **`unittest` suites for every module, wired into its own `pre-commit`**
  (ADR 0011). A test framework is exactly the kind of thing the stdlib-only rule
  exists to refuse: the suite has to run in a fresh checkout with nothing
  installed, for the same reason the projects' runtime is bash.
- `.githooks/pre-commit`, which runs the suite and `sync --check`.
- The fleet's own playbooks, generated into the **site control plane** rather
  than into a `.agents/` here (ADR 0012, ADR 0001).

Two things it deliberately does not have. It has **no `.agents/skills/`**: a
skill in this repository is invisible in the owner's own sessions, because
the orchestrator resolves from the workspace root. And it is **not indexed by `graft`**:
the projects are what the graph is pointed at, and `doctor` reports the resolved
binary and index for each.

The reason this file used to give for that — "graft builds a code graph for PHP
and JavaScript, and the generator is Python" — was wrong, and was wrong when it
was written. graft parses Python at full fidelity (twenty-three languages, since
0.21.1). Nothing about the decision changes: the generator's own navigation is
`AGENTS.md`, its Layout table and its test suite, and it is 5,757 lines of
straight-line stdlib Python whose graph would be read by nobody. The reason it
is recorded here is that a decision defended by a false premise is a decision
that reopens the wrong way the next time someone checks the premise.

The repository has **one** hook and generates **three**. That is recorded as G2
in `docs/PLUMBING-CONTROL.md`, not acted on: adding a `pre-push` here would be
adding a gate to the harness's own set, which is a decision rather than a repair.

A generator that is not tested generates untested projects.

---

## 10. Rollout

The adoption order is **`rollout.toml`, and the generator enforces it** (ADR
0002). It is a file rather than a paragraph because the order was prose, and the
prose lost: the first `harness sync` with no arguments touched all thirteen
projects of the pre-retirement fleet.

| stage | scope |
|---|---|
| 1 | this repo: generator, runtime, tests, own harness |
| 2 | `updatronix` + `updatronix-pro` (fix the cross-repo inheritance, retire LocalWP) |
| 3 | `zenpress` |
| 4 | `validation-block` — the scaffold's disposable proof (ADR 0040) |
| 5 | `peashup-theme-v2` — the first real scaffolded theme, developed in the peashup.com checkout (ADR 0050, ADR 0052) |

The theme pilot's remaining themes plus
`peashup-ai-product-manager` it had not reached are **retired, not pending**
(ADR 0039). Those slugs live in the same file's `[retired]` table, their
repositories stay untouched where they stand — `holdmywp-theme` above all, the
live theme of holdmywp.com — and the generator neither discovers, writes, gates
nor reports on them. `peashup-maintenance-mode`, which never existed, is
deleted rather than retired. Stage 4 returned as what retirement emptied it
for: the scaffolded block theme (ADR 0040), whose first project is a
disposable validation theme — every gate green on a real install before any
real theme exists — replaced by the real theme once the pattern is proved.

```bash
$ head -8 rollout.toml               # current = 5
$ ./bin/harness sync                 # defers anything past `current`, and says how many
```

- `sync` with no arguments syncs only the projects up to `current`, plus the site
  control plane, and reports on stderr how many it deferred.
- `--project <slug>` overrides the order, because naming a project is a
  deliberate act. `--all` overrides it entirely, so the escape hatch is a
  decision rather than an accident. Neither reaches a retired slug: retirement
  is a declaration, not a deferral, and a named run against one is an error
  that says how to un-retire.
- A slug that appears in **no** stage and in no `[retired]` entry is not blocked:
  new work must not need a rollout edit before it can use the harness. Only a
  deliberate deferral stops a sync.

The stage-4 pilot happened and is history. It was widened by the owner —
`basecoat` and `basecoat-gp` joined before the two original pilots were green,
because they are the themes the fleet's own conventions came from — and what it
cost and found is recorded in `docs/theme-pilot-stage-4.md`, and reversed where
it was wrong (ADR 0009). Nothing in a later stage blocks an earlier one, and
stage 2 was fully green before stage 3 started. That is what keeps this from
becoming a fifth maturity tier.

## 11. Integration methodology, CSS arbitration, gutters (ADR 0062, ADR 0063)

A mockup is integrated **pattern by pattern, then assembled** — never page by
page. Each unit (a file in `patterns/`, `parts/`, `templates/`, or a
directory in `blocks/`) carries a control sheet in `docs/patterns/<name>.md`
(`bin/harness pattern new <name>`). The sheet's boxes are the contract:
`markup`, `roundtrip` and `validate` are ticked only by
`bin/harness pattern check <name>`, which runs the three existing checkers on
the unit's files and appends a dated line to the check log; `visual 1440x900`,
`visual 390x844`, `gutters + alignment`, `back office parity`,
`css arbitration` and `approved` are ticked by a human with evidence on the
same line. `bin/harness pattern gate` fails on any sheet with an unticked box
or an empty check log, and `verify` runs it whenever `docs/patterns/` exists,
so an unfinished pattern cannot ride a push.

`bin/harness css decide` prints it and `bin/harness css audit` enforces
it, and `verify` runs the audit on block themes: tokens and element
defaults in `theme.json`, per-block defaults in `styles.blocks`,
registered variations in `styles/*.json`, anything theme.json cannot
express in a per-block `assets/blocks/<block>.css` registered through
`wp_enqueue_block_style`, global chrome in the single
`assets/css/global.css` — and never an inline `style="…"` beyond canonical
`save()` output, never a `<style>` tag in markup. A sheet in a
**subdirectory** of `assets/css/` is the template-scoped class (ADR 0065),
reported by the audit and never judged by it — a conditional enqueue is
composed in PHP, not spelled out, and a scan that cannot prove it must
not pretend to; a loose sheet at the root of `assets/css/` is the second
global stylesheet the audit can prove. The audit also reports **class
reuse** (ADR 0066): the classes a unit's own sheet would serve better
(single-unit tenants of `global.css`, named with their one file), the
classes only the code carries (render-time, php or js), and the classes
nothing carries — a number the placement arbitration is argued with,
never a gate; on peashup it reads 111 classes across 13 sheets, 42
referenced by markup, and names the footer and hero classes `global.css`
ships to every page that never uses them.

`bin/harness layout [--live]` is the gutters report (host-side like `visual`):
theme.json `settings.layout` and root `layout` against
`.config/layout-targets.json`, and with `--live` the measured default /
alignwide / alignfull widths at 1440x900 and 390x844 — including whether
`.wp-site-blocks` is `is-layout-constrained`, which an unset root `layout`
silently drops, and with it every alignwide width on the front end.

A composition's **sync term is a decision, not a habit** (ADR 0063): file +
reference (code only), file + overrides — the default (code the base, the
editor the named fields per placement), `wp_block` synced (the client edits
it without a deploy, and the file gates cannot see it — which is why it is
not the default), or a copy into `post_content` (one-off editorial). The
header and footer are template parts, never `wp_block`; a component inside
a query loop is never a `core/pattern` reference, because the context is
not passed — a theme pattern `require`s the card file instead. The
arbitration is stated per unit in the pattern sheet, and the plan ladder
names the plugin-block rung a mockup's form needs.
