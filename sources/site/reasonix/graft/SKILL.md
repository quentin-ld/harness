---
name: graft
description: >-
  Locate and understand code in any project of this fleet before grepping or
  reading files. Use for any task that starts from "where is X", "how does Y
  work", "what calls Z", "what does this change break", or a file that is not
  yours to guess about — the answer is a graph query, not a file read.
---

# graft across the fleet

This workspace holds fourteen repositories under `wp-content/`, and **each has
its own `graft/` graph**. There is no graph at the site root and no `bin/`
here: a query is always run *in a project*, through that project's runtime.

```bash
cd wp-content/plugins/<slug>          # or wp-content/themes/<slug>
bin/harness graft ask "<question>" --source
```

`bin/harness graft <args…>` is the only supported invocation. It resolves the
container, builds the graph on first use, and passes everything else straight to
graft. A bare `graft ask` is a different command with a different failure mode:
in a project whose graph has not been built it answers *"no matching nodes — try
different words"* and exits `0`, which reads like a bad question rather than a
missing index.

**Before raw `grep` or a file read, ask the graph.** A query costs a few hundred
tokens and returns the `file:line` of every hit with the crux inlined; rebuilding
that from source costs thousands and misses the edges.

| you want | call |
|---|---|
| to understand a flow or find where a change belongs | `bin/harness graft ask "<flow>" --source` |
| every occurrence of a symbol or literal | `bin/harness graft grep "<literal>"` |
| one file's API, no bodies | `bin/harness graft skeleton <file>` |
| who calls a symbol, or what it calls | `bin/harness graft callers <sym> [--direction out\|--depth 2]` |
| orientation in a project you have not read | `bin/harness graft map` |
| the blast radius of what you just changed | `bin/harness graft callers <sym> --depth all` |
| a symbol you can already name | `bin/harness graft grep "<symbol>"` — skip `ask` |

One call usually answers. Do not chain tools hoping for more, and do not re-ask
the same question in new words: weak hits mean switch tool, not reword.

**`graft/` is a local cache, not a commit.** It is gitignored, regenerable in
about two seconds, and rebuilt by `bin/harness setup`; the graph the tools read
is always refreshed before they answer, so an edit you made this turn is already
in it.

## Where the full reference is

Each project carries the complete playbook at
`.agents/skills/graft/SKILL.md` (mirrored to `.reasonix/skills/graft/SKILL.md`),
and it is the authority on flags, `--in <dir>/` scoping, `--full`, and what to
do when a span is truncated. This file is the routing layer: which project's
graph, how to invoke it, and when not to reach for something else.

## Report what it saved

Every graft retrieval opens with `[graft] tokens saved ≈ N`. Close the turn with
the total, as the project playbook requires:

```
🌱 graft saved ~12,400 tokens this turn (3 calls)
```

The number is the point: it is the only visible accounting for why the agent
read three nodes instead of forty files.
