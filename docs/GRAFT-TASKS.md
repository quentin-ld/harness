# graft in the fleet — audit and register

Written 2026-10-06, in the generator checkout at `2412a5d`, with all fourteen
projects adopted and the generator's suite green (`Ran 630 tests … OK`).

graft is the one tool in this harness whose *documentation* is complete and
whose *plumbing* is not. Fifteen skills mention it, three `AGENTS.md` files
carry a rule about it, `DESIGN.md` §3 grants it an exemption from the container
rule, and `harness/project.py` computes a fact for it that no template reads —
while twelve of the fourteen projects have no graph to query. The agent
follows the skill, gets a confident empty answer from a tool that exits `0`,
and greps instead. That is the whole defect: **the rule is written down and the
path is not built**, so the rule is skipped every time, silently.

This document is the audit (§1), the three decisions the owner took (§2), the
tasks (§3), what was rejected (§4), the order (§5) and — written after the round
had run — what executing it found (§6). Every *Done when* is an acceptance test;
do not mark one done from reading the code. All ten were executed on 2026-10-06.

---

## 0. The state you are inheriting, measured

| claim | command | result |
|---|---|---|
| the generator's suite is green | `python3 -m unittest discover -s tests -t .` | `Ran 630 tests … OK` |
| graft resolves on the host | `command -v graft` | `/home/quentin/.nvm/versions/node/v24.21.0/bin/graft` |
| what graft actually is | `readlink -f "$(command -v graft)"` | `…/lib/node_modules/@nanonets/graft/dist/cli.js`, version `0.21.1` |
| the npm name is not the repo name | `ddev exec -- npm view @trailhq/graft version` | `404`; the package is `@nanonets/graft` (`trailhq/Graft` is its home) |
| graft is **not** in the container *(before this audit's probe — see the note below)* | `ddev exec -- bash -lc 'command -v graft'` | nothing |
| but Node is | `ddev exec -- bash -lc 'node -v; npm -v'` | `v24.20.0`, `11.19.0` (`.ddev/config.yaml: nodejs_version: "24"`) |
| the container cannot build it as it stands | `ddev exec -- npm install -g @nanonets/graft` | `gyp ERR! stack Error: not found: make` |
| it can, with a compiler | `ddev exec -- bash -lc 'sudo apt-get install -y build-essential && npm install -g @nanonets/graft && graft --version'` | `0.21.1`, and `graft ask` answers |
| a first build is cheap | `time graft build` in `updatronix-pro` (42 files) | `1.9 s` — 477 nodes, 1168 edges, 42 cards |
| a query is cheap in the container | `time ddev exec -d … -- graft ask "update logger"` | `1.5 s` (host direct `0.8 s`; through `bin/harness` today `1.9 s`) |
| two of fourteen projects have a graph | `ls -d wp-content/*/*/graft` | `peashup-ai-product-manager`, `updatronix` |
| three of fourteen carry the rule | `grep -l 'graft:start' wp-content/*/*/AGENTS.md` | those two plus `updatronix-pro` |
| the other twelve have no graph — **and no error** | `graft ask "…"` in a tree with no `graft/` | exit `0`, and the answer is one line: *no matching nodes — try different words, or run `graft build` if `graft/` is empty* |
| the generated `bin/harness` can build one | `bin/harness graft ask "…"` in `updatronix-pro` | builds first (`no graft index yet — building one (first run only)`), then answers |
| the cache is not small | `du -sh updatronix/graft` | `7.7M` |
| the toolchain itself is not small | `ddev exec -- du -sh /usr/local/n/lib/node_modules/@nanonets/graft` | `392M`, of which `388M` is the tree-sitter grammars |

**Two of those rows were produced by hand, in the running container.** The
audit ran `apt-get install -y build-essential` and `npm install -g
@nanonets/graft` inside it to find out whether the image could hold the tool,
so `command -v graft` answered before `T1` existed. Both were container-local
and both were gone at the first rebuild. `T1` now does the same two steps at
image-build time, and from that point the rows are reproducible from the tree.

`DESIGN.md` is the current design; where this document and `DESIGN.md` disagree,
one of them is a bug, and §3 tells you which item that is.

---

## 1. What is actually wrong

Eight findings. F1–F4 are why the rule never fires in a session. F5–F8 are what
the harness never built.

### F1 — a missing graph is answered as "no hits", with exit `0`

`graft ask` in a tree with no `graft/` prints *"no matching nodes — try
different words"* and exits `0`. The wording blames the question. An agent that
follows the skill, reads that, and knows grep exists has no signal at all that
the index was never built — and the skill it read told it *not* to fall back to
grep, so it re-asks or silently drops to `grep -rn`. This is the failure mode
that makes the other seven findings permanent rather than transient: the
feature degrades into a no-op that reports success.

The runtime already knows the difference. `cmd_graft`
(`sources/common/runtime/bin__harness:235`) builds the index before answering
when `graft/` is absent. No skill in the fleet invokes that wrapper (F2), so
the code that fixes this never runs.

### F2 — every skill names the invocation that is not the supported one

Five of fifteen skills mention graft, and all five name it **bare**:

| skill | what it says |
|---|---|
| `architect` | `graft ask "<research question>" --source` … "Build context from **graft first**" |
| `qa` | "Locate the full blast radius with graft first (`graft ask …`)" |
| `reviewer` | "locate task scope and related edges with graft (`graft ask …`)" |
| `security` | "Locate every in-scope surface with graft first (`graft ask …`)" |
| `graft` | 43 occurrences, all bare |

The supported entry point is `bin/harness graft …`: it resolves the toolchain,
builds a missing index, and is what the project's own `AGENTS.md` documents.
Measured, the two commands are not equivalent in the case that matters —
`graft ask` on a project without a graph returns an empty answer; `bin/harness
graft ask` returns hits. A skill that names the first is a skill that fails
silently in 12 of 14 projects.

Ten of fifteen skills say nothing about graft at all. Two of those matter:
`resume`, whose whole job is rebuilding context in a fresh session — the exact
moment the graph pays for itself — and `mutation-testing`, which runs the
scoped gate that `callers`/`blast` are for.

### F3 — the standing rule is hand-written, absent in eleven projects, and wrong in a twelfth

The `<!-- graft:start -->` block is written by `graft init`, not by the harness:

```
$ grep -l 'graft:start' wp-content/*/*/AGENTS.md
wp-content/plugins/peashup-ai-product-manager/AGENTS.md
wp-content/plugins/updatronix/AGENTS.md
wp-content/plugins/updatronix-pro/AGENTS.md
```

Three of fourteen, in two different texts — a 30-line tutorial in two of them,
a single sentence in the third. `updatronix-pro`'s says *"This repo is indexed
in `graft/`"* while `ls updatronix-pro/graft` returns nothing. The other eleven
projects tell an agent nothing about graft in the file the agent reads first.

The harness has the fact for this and never uses it:

```
$ grep -rn PROJECT_GRAFT_SCOPE sources/ harness/
harness/project.py:213:            "PROJECT_GRAFT_SCOPE": self.rel_web_root or self.slug,
tests/test_project.py:257:            "PROJECT_GRAFT_SCOPE",
```

A token defined for the rule, asserted to exist by a test, read by no template.
That is a half-finished integration, not an oversight.

### F4 — the workspace-root instruction names a command that does not exist

The owner's sessions are rooted at the site, and the site control plane tells
them (generated into `AGENTS.md`, `sources/site/blocks/AGENTS.site.md:46`):

> 3. Use `bin/harness graft ask "<question>" --source` before reading source files.

At the site root there is no `bin/` directory at all. `harness/bin/harness` —
the launcher, which is what a reader of that sentence finds — has no `graft`
subcommand:

```
$ ./harness/bin/harness graft ask "x"
harness: error: argument command: invalid choice: 'graft'
  (choose from 'projects', 'sync', 'lint', 'doctor', 'env', 'skills', 'docs')
```

Line 50 of the same block then offers `.agents/skills/…/graft` as one of the
playbooks to load, and the site root's own `.reasonix/skills/` — which is where
a workspace session's catalog is built from — holds `fleet` and `harness` and
nothing else. So at the site root, where the owner actually works, graft is not
a command and not a loadable skill. The `/fleet` skill (line 45) is the only
text that gets the invocation right: `<project>/bin/harness graft ask …`.

### F5 — graft is the one tool that deliberately leaves the container

`DESIGN.md` §3 and the generated `AGENTS.md` both state the exemption as a
feature:

```
DESIGN.md:199   - One command is exempt: **graft runs on the host**, because it is an
AGENTS.harness.md:26   `bin/harness graft` is the one exception to the container rule
bin__harness:215   # graft — the one tool that deliberately does NOT run in the container
```

`_resolve_graft` (`bin__harness:221`) globs `~/.nvm/versions/node/*/bin/graft`
and runs the newest host binary against a project the runtime otherwise refuses
to touch from the host. Measured, the stated reason is no longer true: the
container has Node 24, `npm install -g @nanonets/graft` succeeds in it, and a
query through `ddev exec` costs `1.5 s` against `1.9 s` for today's host path.
The exemption costs more than it saves, and it is the one place where a project
is read by a toolchain the project does not have.

### F6 — a 7.7 MB local cache is not in the generated ignore list

`sources/common/lines/gitignore.txt` carries no `graft` line. The two projects
that have one got it from `graft build`, which appends the line itself
(`updatronix/.gitignore:396`) — so the one file in those projects that the
harness does not generate has a foreign block in it:

```
# graft's local graph cache — regenerable, not committed (run `graft build`).
/graft/
```

`.distignore` has excluded `graft/` and `graft` from every release since it was
written, so the two lists disagree about the same directory, and the first build
in the other twelve projects leaves 7.7 MB of untracked cache in `git status` —
the same defect the `.reasonix/` line above it was added for.

### F7 — nothing reports it, nothing gates it

`harness/inspect.py` has twenty checks and not one is about graft. The
generated `doctor` step prints the binary and the index (`bin__harness:3310`)
and raises no finding either way, so `./bin/harness doctor` calls a fleet in
which 12 of 14 projects cannot answer a graft query **healthy**. `sync --check`
cannot see it, the manifest has no subject for it, and no hook mentions it. This
is the same class of defect `tests/test_fleet_state.py` exists for: a
declaration nobody compares to reality.

### F8 — the first build happens inside the first query, and says so quietly

`bin/harness setup` installs Composer and npm dependencies and the WordPress
test stack. It does not build the graph, so the cost lands inside an answer:

```
$ bin/harness graft ask "…"        # no index yet
no graft index yet — building one (first run only)
```

That `info` line is the whole announcement, it arrives in the middle of tool
output, and it is the only sign an agent gets that the project had no graph.
Move it to `setup`, where it belongs, and the query path stays a pure read.

---

## 2. The three decisions

Taken by the owner on 2026-10-06. They are the constraints on §3, not
preferences to re-open.

| | decision | consequence |
|---|---|---|
| **D1** | **Both**: graft in the DDEV image, *and* pinned as a devDependency per project | The image gives the fleet one binary (`T1`); the devDependency is what makes a single project clone standalone, which is DESIGN §0's first rule (`T2`, at 392 MB per project — the price is stated in full there, and T2 is droppable if it is not worth it) |
| **D2** | `graft init` keeps ownership of the `<!-- graft:start -->` block; the harness only **checks** it and reports it | No second writer inside a hand-written file, no forked text; the check is `adopt` in spirit and lands in the module that reports rather than writes (`T6`) |
| **D3** | **Report and gate**: `doctor`/`setup` build the graph, and the gate fails when it is missing or drifted | A tree that cannot answer a graft query cannot be committed (`T7`); the cost is measured in §3, not assumed |

---

## 3. The items

Ordered by dependency, not by cost: `T1`–`T4` build the path, `T5`–`T7` make it
mandatory, `T8`–`T9` put it where the owner's sessions are. Every item names the
file to change and the command that settles it.

### T1 — put graft in the container image

- **Where** new site source `sources/site/ddev/web-build/Dockerfile` →
  `<site>/.ddev/web-build/Dockerfile` (`owned`, written by `sync`, asserted by
  `tests/test_sources.py::SiteSourceIntegrityTest`).
- **Why** F5. One container serves all fourteen projects, so one install serves
  them all. `build-essential` is required and not optional: `tree-sitter-kotlin`
  compiles, and without a toolchain the install fails with `not found: make`.
- **How** the image stage appends to DDEV's own, so `npm` is already on `PATH`
  at `/usr/local/n/bin`; use the absolute path `/usr/local/n/bin/npm` anyway,
  because a `PATH` that happens to be right in a `ddev exec` shell is not the
  same `ENV` the build ran under. The version is not written here: it comes from
  `{{GRAFT_VERSION}}`, rendered from the one declaration `T2` also uses (same
  token, two destinations, so the image and the lockfile cannot disagree).
- **Done when**
  `ddev debug rebuild && ddev exec -- bash -lc 'command -v graft && graft --version'`
  prints `/usr/local/n/bin/graft` and `0.21.1`, and
  `ddev exec -d /var/www/html/wp-content/plugins/updatronix -- graft ask "update logger"` returns hits.
- **Cost** one image rebuild, once. The rebuild itself was not measured; the
  two steps inside it were, by hand, and they are the whole of the build time.

### T2 — pin it per project

- **Where** `sources/common/merge/package.scripts.plugin.json` and
  `…theme.json`, plus the token declaration beside `PROJECT_*` in
  `harness/project.py` (or a new `harness/toolchain.py`, if the version wants a
  home that is not a project fact).
- **Why** D1, and DESIGN §0: *a developer who clones one project alone gets a
  working toolchain with no extra install*. That developer has no DDEV image
  install; `devDependencies` is where their graft comes from. It is also the
  only way the version the project is tested against is recorded in the project.
- **How** a new declared key in the merge templates. The class already merges
  nested keys and already removes superseded ones (`x-harness.remove`), so this
  is a declaration rather than new machinery. `package-lock.json` is *not*
  generatable and must be refreshed in each project through the container:
  `bin/harness exec npm install` (or `npm install --package-lock-only`), then
  confirm the `stale-lock` floor check is still silent — it is the check that
  reads the lock against the manifest (`_lock_records_the_manifest`).
- **Done when** `./bin/harness sync --check` reports all fourteen in sync,
  every `package.json` carries the devDependency at the declared version, a
  fresh `npm install` in the container leaves `node_modules/.bin/graft`
  executable, and `tests/test_fleet_state.py` reports no `stale-lock` finding.
- **Cost** fourteen lockfiles rewritten, one `npm install` each, in the
  container. **And 392 MB per project**, measured:
  `du -sh /usr/local/n/lib/node_modules/@nanonets/graft` in the container is
  `392M`, of which `node_modules` is `388M` — the tree-sitter grammars
  (`tree-sitter-wasm` alone is 128M, `tree-sitter-swift` 73M), with no way to
  omit the languages this fleet does not write. Fourteen projects therefore
  carry about 5.5 GB of duplicated parser to run a tool that answers in under a
  second. That is the price of D1's second half and it is worth stating in
  full, because the first half — one 392 MB install in the image — is what the
  fleet actually queries at run time. If 5.5 GB is not worth a pinned version
  in a project nobody clones alone, T2 is the item to drop, and `T1` + `T3`
  still satisfy every other item in this register.

### T3 — make the runtime's `graft` a container command

- **Where** `sources/common/runtime/bin__harness`: delete `_resolve_graft`
  (`:221`), rewrite `cmd_graft` (`:235`) on top of `run_sh`, and rewrite the
  doctor step (`:3310`) and the `usage` line (`:3420`).
- **Why** F5, and F8's second half: the wrapper is the only thing standing
  between an agent and the silent empty answer, so it has to resolve the tool
  the same way every other tool resolves.
- **How** resolution order, all through the backend: the project's own
  `node_modules/.bin/graft` first (pinned, what `T2` put there), then `graft` on
  the container `PATH` (what `T1` installed), then a failure that names both
  remediations — `bin/harness exec npm install` and a DDEV image rebuild — in
  that order, so the next agent does not have to rediscover which one applies.
  Set `DO_NOT_TRACK=1` on the invocation: the graph is a build cache and a
  version-check ping in the middle of tool output is noise the agent reads.
  Keep the pre-build warning, and keep it on `stderr`, not `stdout`, so the
  answer stays parseable.
- **Done when** `bin/harness doctor | grep -A3 graft` in a project names the
  in-container binary and whether an index exists (measured: `ok
  node_modules/.bin/graft`, `version 0.21.1`, `index present (99 files)`);
  `bin/harness graft ask` in a project with no index builds one and answers; and
  no generated file *reads* an nvm path — `grep -rn 'nvm' sources/ | grep -v
  ':#'` returns nothing, which leaves the two comments that say the exemption
  was removed and why, and nothing executable.

### T4 — the graph is ignored by the generated line list

- **Where** `sources/common/lines/gitignore.txt`.
- **Why** F6.
- **How** `/graft/`, root-anchored like `/build/` above it and like the line
  `graft build` writes itself, with the one-line reason the rest of that file
  carries. Do not add the bare `graft` form: that is `.distignore`'s business,
  where the pattern is matched at any depth by a packager that cannot anchor.
- **How, in practice, there are two lines.** `graft build` also writes
  `.ignore`, which re-admits the cards under `graft/` to ripgrep (ripgrep reads
  `.ignore` before `.gitignore`). Three projects had already written the ignore
  line for *that* by hand, in two spellings — `.ignore` in `updatronix` and
  `anrh-theme`, `/.ignore` in `peashup-ai-product-manager` — and the other
  eleven showed it as untracked junk the first time a graph was built in them.
  `/.ignore` joins the generated list; the two unanchored hand-written lines
  stay where they are, because the `lines` class never removes one, so those
  two projects carry a redundant pair. `.distignore` has excluded `.ignore`
  since the migration, so it never ships.
- **Done when** a sync adds the lines to all fourteen `.gitignore` files, no
  project carries a *duplicate* line, and `git status --porcelain` in a project
  with a freshly built graph is empty — measured across all fourteen, zero
  untracked entries.

### T5 — graft stops leaving the container, in the documents that say it does

- **Where** `DESIGN.md` §3 (the exemption paragraph at `:199`), `DESIGN.md` §3's
  bullet list, `sources/common/blocks/AGENTS.harness.md:26`,
  `sources/common/blocks/workflow.harness.md` if it repeats it, and the comment
  block above `cmd_graft`.
- **Why** a document that grants an exemption the code no longer takes is how
  the exemption comes back. The round carries two: **ADR 0026** — *graft runs
  in the container*, superseding that paragraph in §3 — and **ADR 0027** — *the
  code graph is part of the gate*, for `T7`. `DESIGN.md` §2's `adopt` row and
  ADR 0012's "graft is a project tool" are the two places that state the old
  order and have to be read against the new one.
- **Done when** `grep -rn 'nvm\|runs on the host\|exception to the container'
  sources/ DESIGN.md` names no graft invocation, and the regenerated
  `AGENTS.md` row reads `bin/harness graft ask …` with the backend it runs in.

### T6 — the rule in `AGENTS.md` becomes checked, not written

- **Where** `harness/inspect.py` (a new check, beside the twenty), `doctor`'s
  report, `tests/test_doc_claims.py`'s counts.
- **Why** D2 and F3. `graft init` owns the block; the harness owns the
  *assertion* that the block is there and that it names the supported command.
  This is what the `adopt` class is for, and it is currently the one class in
  the vocabulary with no subject.
- **How** the check reads `AGENTS.md`, requires a `<!-- graft:start -->` region,
  and requires the region to name `bin/harness graft` rather than a bare
  `graft` — the two things F2 and F3 cost. The eleven projects get the block
  with `bin/harness graft init --agents agents --no-global --no-build` (graft
  writes it; the harness never does), which is also what the remediation text
  should say. Adding a check moves three counts that tests read: the module
  docstring's "Twenty checks" (`harness/inspect.py:3`) and `docs/TOOLCHAIN.md`
  lines 235 and 269 ("twenty checks", "Nine of its twenty checks"). Whether it
  joins `FLOOR_CHECKS` is a separate question — the floor is about the
  toolchain, and this is about a document — but it must not join
  `REPORT_CHECKS`: it reports a settled fact.
- **Done when** for each project that lacks the block, `python3 -m harness
  doctor --all` (or the check's own command) prints a finding naming the
  project and the block; `tests/test_fleet_state.py` and
  `tests/test_doc_claims.py` are green *after* the eleven are onboarded, not
  before — land the check in `REPORT_CHECKS` in the commit that onboards them,
  and promote it to `GATE_CHECKS` in the next one.
- **Depends on** T1 and T3: `graft init` is invoked through the runtime.

### T7 — the first build moves into `setup`, and the graph becomes a gate

- **Where** `cmd_setup` and `cmd_doctor` in `sources/common/runtime/bin__harness`;
  `sources/common/hooks/pre-commit`; `sources/common/hooks/pre-push`; a new
  `ensure` / `check` verb on `cmd_graft`.
- **Why** D3 and F8.
- **How** three verbs, three costs:
  - `bin/harness graft ensure` — build only when `graft/` is absent, a no-op
    otherwise. `setup` runs it, and `pre-commit` runs it when PHP or JS is
    staged. On a tree that has a graph this costs nothing measurable.
  - `bin/harness graft build` — unchanged.
  - `bin/harness graft check` — **build, then `graft check`**. This is where
    D3's word "drifted" has to be read carefully, and the reading is worth
    stating rather than hiding: upstream `graft check` does not refresh, so on
    a working tree it reports drift for every file edited since the last query,
    which is every commit that changes code. A gate on that literal command
    fails a fleet that is doing the right thing. Refresh-then-check asks the
    question that is actually answerable at push time — *does the cache
    describe this tree, and can it be rebuilt if it does not?* — and fails when
    the rebuild cannot complete: no binary, an unparsable file, an unwritable
    directory. `pre-push` runs it; the fleet's slowest project pays about two
    seconds.
- **Done when** `rm -rf graft` followed by a commit that stages PHP rebuilds the
  graph inside `pre-commit` (measured on `trolinenn-theme`: 8 files, rc 0);
  `bin/harness setup` on a checkout with no graph leaves `graft/INDEX.md`;
  `graft ensure` on a checkout that has one costs nothing (`0.9 s`, all of it
  `ddev exec`); a `graft/` the process cannot write makes `graft check` exit 1
  (`EACCES: permission denied, open …/graft/.graph/wiring.json.…tmp`) rather
  than pass; and `graft check` on a clean tree exits 0.
- **Depends on** T3.

### T8 — the entry point exists where the owner's sessions actually are

- **Where** `sources/site/blocks/AGENTS.site.md:46` and
  `sources/site/reasonix/fleet/SKILL.md`.
- **Why** F4. The minimum fix is one sentence — `<project>/bin/harness graft …`
  is what works, and the site block currently prints a form that does not — but
  a session that has to remember which project it is in before it can ask a
  question will not ask.
- **How** the site block names the working form, and `T9`'s site skill carries
  the routing. Adding a `graft` subcommand to the **launcher** (so
  `./bin/harness graft --project <slug> ask …` works from the workspace root) is
  tempting and is deliberately deferred to §4: the launcher is the generator,
  ADR 0012 keeps the generator out of the projects' graphs, and a commands
  layer that picks a project for you is a new surface, not a repair.
- **Done when** no generated document contains a graft command that fails when
  pasted at the root it was generated into — `grep -rn 'graft' sources/site/ |
  grep -v 'bin/harness graft'` returns nothing but the routing table's prose.

### T9 — graft is loadable at the workspace root, and its tally is a rule

- **Where** new `sources/site/reasonix/graft/SKILL.md` (site source, `owned`),
  and one line in `sources/site/blocks/AGENTS.site.md`'s communication rules.
- **Why** F4's second half: the site block already tells the agent to load the
  `graft` playbook, and the site root's `.reasonix/skills/` does not contain
  it. It must be **thin** — which project's graph, how to invoke it,
  the "before raw grep" rule, and the tally — and it must *point at* the
  canonical per-project `SKILL.md` for depth rather than copy it, because two
  copies of that document is exactly the drift the harness exists to remove.
- **How** the tally rule (`🌱 graft saved ~N tokens this turn (N calls)`) is the
  one place where the saving is visible in the transcript, and graft prints it
  itself on every retrieval. It belongs in the standing communication rules,
  not only inside a skill that may not be loaded: without it the retrieval cost
  is invisible and the first query that looks slow gets skipped.
- **Done when** after a Reasonix restart, the workspace catalog lists `graft`,
  a session at the site root can load it by name, and one graft call in a
  project produces the tally line.

### T10 — the ten skills that were silent, and the five that were wrong

- **Where** `sources/skills/{architect,qa,reviewer,security,graft,resume,mutation-testing}/SKILL.md`.
- **Why** F2, which T6's check does *not* cover: that check reads the
  `AGENTS.md` block, and the commands an agent actually copies come from the
  skills. Five of them named `graft ask …` bare, which is the unsupported
  invocation, and two of the silent ten are the ones where it costs the most —
  `resume`, whose whole job is rebuilding context after a rotation, and
  `mutation-testing`, whose survivors are read through the caller graph.
- **How** every command becomes `bin/harness graft <verb> …`; `resume` gains the
  graph as step 2 of its start sequence; `mutation-testing` gains the `callers
  --depth 2` step before a survivor is judged; `architect` states the bare
  `graft` failure mode once, where a reader meets it first.
- **Done when** `grep -rn '`graft ' sources/skills/ | grep -v 'bin/harness graft'`
  returns only prose about graft itself (`graft/`, "graft first", the tool's
  name), and `bin/harness sync --check` is clean for fourteen projects.
- **Depends on** T3: the commands it names have to exist first.

---

## 4. What was rejected

**A launcher `graft` subcommand, now.** `./bin/harness graft --project <slug>
ask "…"` would fix F4 in one line of prose, and it is the obvious next move.
It is not this round's: the launcher is the generator, ADR 0012 keeps the
generator from being indexed, and a command that silently answers about one of
fourteen projects is a wrong-project mistake waiting to happen. Take it after
T8 has been in a real session.

**A federated workspace graph at the site root.** graft supports the shape
exactly — a folder of separate git repos auto-splits, each child gets its own
`graft/`, the parent gets `graft/workspace.json`, and queries from the parent
federate with `<child>/` labels. It would give the owner's session the `map`
and cross-project `callers` that today's per-project graphs cannot. It is out
of scope here for two reasons: the requirement is per-project graphs, and a
site-root build would have to be told what to skip, because that folder also
holds WordPress core and the generator. Revisit after this round lands.

**`graft build --deep`.** The LLM layer adds concept nodes and per-symbol
summaries, and costs a provider key and a bill per project. Every tool in §1's
measurements ran lexical, `$0`, and returned the code. Do not turn it on by
default; the graph that saves tokens is the one that costs none.

**Generating the `<!-- graft:start -->` body ourselves.** It is 30 lines of
graft's own documentation, it changes when graft changes, and `graft init`
rewrites it. D2 settled this: we check it, we do not write it.

**Making `graft check` blocking without a refresh** (the literal reading of
"fails when drifted"). See T7: on a working tree it fails every commit that
changes code, and a gate that fires wrongly in fourteen repositories is how a
gate gets switched off with `--no-verify`.

**Keeping the host exemption and only fixing the skills.** It would work today
and it is the smallest change — but it leaves a second toolchain that the
projects do not have, in the one place the harness's own documents call an
exception, and the container path is measured at `1.5 s` against `1.9 s`.
There is no longer a trade to make here.

---

## 5. The order

The rollout rule of this repository applies — a later stage never starts while
an earlier one is red — and this round has a hard dependency chain inside it.

| step | items | gate before moving on |
|---|---|---|
| 1 | T1 | `ddev exec -- graft --version` prints `0.21.1`; `ddev exec -d <project> -- graft ask` returns hits |
| 2 | T2, T3, T4, T10 | `python3 -m unittest discover -s tests -t .` green; `./bin/harness sync --check` in sync for fourteen and the site; `tests/test_fleet_state.py` silent |
| 3 | T5, T7, T8, T9 | `./bin/harness sync` then `./bin/harness doctor` clean; a fresh clone of one project runs `setup`, `graft ask` and the pre-push gate |
| 4 | T6 | the eleven projects onboarded with `bin/harness graft init --no-global --no-build`; the check lands as a report in that commit and as a gate in the next |
| 5 | — | `./bin/harness doctor`, `./bin/harness lint`, and one real session at the workspace root that answers a question with graft and prints the tally |

Two things this round must leave behind, because the harness's own rule is that
a rule without a gate is a note:

1. `harness/inspect.py` knows what a project's graft state is, and
2. the generator's suite fails when a project's block or graph is gone.

Everything else here is plumbing that makes those two possible.

---

## 6. What the round found, running it

Written after the items above were executed in one pass, on 2026-10-06.

**The container holds it, and the pin is the expensive half.** `ddev debug
rebuild` took 2 m 37 s and produced an image with `graft 0.21.1` in it; a query
through the runtime took 1.5 s. The per-project `npm install` took 45 s each and
added 636 lines to each `package-lock.json`. If the 5.5 GB the pin costs is
ever judged too high, `T2` is the item to drop and nothing else here depends on
it.

**Two of the register's own acceptance tests were wrong, and both were the same
mistake — writing what a gate *should* say instead of what it does.**

- `T7` said `rm -rf graft` makes `pre-commit` **fail**. It does not: `ensure`
  builds the graph, which is the point of the verb, and the commit passes.
  Measured on `trolinenn-theme`: 8 files, rc 0. The failing case is a graph the
  process cannot write, and that was measured too — `chmod -R a-w graft` makes
  `graft check` exit 1 with `EACCES: permission denied, open
  …/graft/.graph/wiring.json.…tmp`, and it returns to 0 when the mode is
  restored.
- `T6` asked the check to require that the block *name* `bin/harness graft`.
  It cannot: the block is `graft`'s own text, `graft init` rewrites it whenever
  graft's instructions change, and D2 says the harness does not write it. The
  check asserts presence; the corrected invocation lives in the harness's own
  generated block and in the skills (`T10`), which is where an agent copies a
  command from anyway.

**A third artifact turned up that `F6` did not name.** `graft build` writes
`.ignore` at the project root — the file that re-admits the cards under
`graft/` to ripgrep — so running the graph in fourteen projects created
untracked junk in eleven of them. It is in the generated `.gitignore` line list
now (`T4`), for the same reason `/graft/` is.

**This round's ADRs are 0026 and 0027, not 0024 and 0025.** A second session
was working in this repository at the same time and took 0024 for a different
decision; 0025 is left free rather than handed to whichever writer came second.

**Nothing in the fleet is committed by this round.** Every project carries the
adoption in its working tree: fourteen × (`bin/harness`, two hooks, `AGENTS.md`,
`package.json`, `package-lock.json`, `.gitignore`, fourteen skill files,
`.harness/manifest.json`). Committing them is the next step, and it is the
owner's — the harness never commits a project.
