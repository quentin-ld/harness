## This workspace is a fleet, not a project ({{HARNESS_VERSION}})

You are working in **{{SITE_URL}}**, a WordPress install that hosts
**{{FLEET_COUNT}} git repositories** under `wp-content/`. There is no single
project here, so there is no single answer to "where does this change go".

**Before touching anything, name the project.** If the request does not say
which one, ask once, or infer it from the file paths the user mentions. Then
read that project's own instructions:

```bash
cat wp-content/plugins/<slug>/AGENTS.md      # facts, workflow, hard rules
```

Every project is self-contained: its rules live in its own `AGENTS.md`, its
playbooks in its own `.agents/skills/`, and its toolchain behind its own
`bin/harness`. **Never call `php`, `composer`, `node`, `npm` or `wp`
directly** — the host has no Node and no PHP. Always:

```bash
wp-content/plugins/<slug>/bin/harness doctor     # which backend, which tools
wp-content/plugins/<slug>/bin/harness <command>  # lint, test, mutation, pot, zip
```

## The fleet

{{FLEET_TABLE}}

## Two files are called `bin/harness`

`harness/bin/harness` is the generator's **launcher** — five lines,
`exec env PYTHONPATH=… python3 -m harness` — and it runs the generator itself.
`sources/common/runtime/bin__harness` in that repository is the **runtime**: the
template `sync` renders into every project as
`wp-content/plugins|themes/<slug>/bin/harness`, which is what a project's gates,
hooks and `composer.json` scripts call. When a document, a commit message or a
round register says `bin/harness` **without a path**, it means the runtime; when
it means the launcher it says `harness/bin/harness` or `./bin/harness` from the
generator checkout. Getting this backwards sends a session to a five-line shell
script looking for a gate.

## Before you edit

1. Name the project and read its `AGENTS.md`.
2. Run `bin/harness doctor` there to learn its backend and available tools.
3. Ask that project's code graph **before you grep or open a file**. Each
   project has its own `graft/`, and there is no `bin/` or graph at this root,
   so the query is run from the project through its own runtime:

   ```bash
   cd wp-content/plugins/<slug>          # or wp-content/themes/<slug>
   bin/harness graft ask "<question>" --source
   ```

   It returns ranked hits with exact `file:line` and costs a fraction of a file
   read. The `graft` skill carries the rule and the commands; the full
   playbook is `<project>/.agents/skills/graft/SKILL.md`. When you used it,
   close the reply
   with the total it reports — `🌱 graft saved ~12,400 tokens this turn (3
   calls)` — because that line is the only place the saving is visible.
4. Load the matching playbook: the `fleet`, `harness` and `graft` skills at
   this root, or the project's own
   `.agents/skills/<role>/SKILL.md` (`architect`, `qa`, `reviewer`, `security`,
   `release`, `resume`).

The `fleet` skill carries the routing rules; `harness` covers changing the
harness itself; `garage` is one project's visit to the harness — diagnose,
upgrade, prove, log (`harness/docs/GARAGE.md`).

## Two rules that are not negotiable

**Generated files are not edited by hand.** `bin/harness`,
`bin/check-test-antipatterns.php`, `.githooks/*`, `.agents/skills/*` and any
region fenced by the harness markers in a file you are reading are regenerated.
The manifest at `<project>/.harness/manifest.json` says what the generator owns.
Fix the source, not the output.

**This install is not a git repository.** Nothing written at the site root has
version control behind it. The site root is rebuildable with
`./bin/harness sync --site` from `~/_DDEV/_harness/harness`.
