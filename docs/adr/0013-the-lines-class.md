# ADR 0013 — the `lines` ownership class, and `adopt` with no subject

Status: accepted
Relates to: DESIGN.md section 2; `docs/MANIFEST.md` section 2

## Context

`DESIGN.md` §2 fixes the ownership classes as a table of five — `owned`,
`block`, `merge`, `adopt`, `seed` — and gives `.distignore` as an example of
`adopt`:

| class | behaviour | example |
|---|---|---|
| `adopt` | never written; only checked against a policy and reported as drift | `.config/phpstan.neon`, `.distignore` |

The code declares seven, and one of them is the file §2 calls `adopt`:

```bash
$ python3 -c "from harness.sources import CLASSES; print(len(CLASSES), CLASSES)"
7 ('owned', 'block', 'merge', 'adopt', 'mirror', 'lines', 'seed')
$ python3 -c "
from harness import sources as s
for k in s.CLASSES: print(k, [x.dest for x in s.SOURCES if x.klass == k])"
owned  ['bin/harness', … '.config/phpcs.xml']
block  ['AGENTS.md', 'workflow.md', 'README.md']
merge  ['composer.json', 'composer.json', 'package.json', 'package.json']
adopt  []
mirror []                       # declared per project, from .agents/skills/**
lines  ['.distignore', '.gitignore']
seed   ['README.md', '.config/phpcs-project.xml']
```

Two things are wrong with the table, and they are different in kind.

**`.distignore` is `lines`, not `adopt`.** An exclusion list has no structure to
merge into and no comment syntax worth relying on, so the only safe operation on
it is *append*: add what is missing, never remove, never reorder. It also has to
be **written** — a project that never had a `.distignore` must be given one, or
every packaging gate is unreachable for it, which is exactly what happened to
every theme before this class existed. `adopt` means "never written", so it
cannot be the class of the one file the harness must create.

**`adopt` has no subject at all.** `.config/phpstan.neon` — the other example —
is not declared in `sources.py` and is not checked: it is the project's own
file, and the harness neither writes it nor reports on it. A file that is
*checked* is checked through `.harness/manifest.json`, which records a class and
a hash for everything written; there is nothing left for `adopt` to hold.

## Decision

**`lines` is an ownership class: append what is missing, never remove, never
reorder.** `.distignore` and `.gitignore` are `lines`. The class is declared, it
has two subjects, and both are files this fleet broke by treating them as
something else.

**`adopt` stays in the vocabulary with no subject.** It is the name for
"checked against a policy and never written", and it is kept because the
alternative — deleting a class from a frozen vocabulary to make a table add up —
trades a word for a contract. Nothing uses it today.

§2's table is corrected by this ADR rather than by an edit: the `lines` row is
added, and `.distignore` moves out of the `adopt` row.

## Consequences

- `MANIFEST.md` §2 already carries the `lines` row, with the destinations and
  the two scopes; it is the contract, and §2 of `DESIGN.md` is now one class
  short of it rather than two.
- The append-only rule is load-bearing, and `docs/PLUMBING-CONTROL.md` §9 warns
  about it for the same reason: **removing a line from a project's
  `.distignore` is a hand edit and needs a reason.** The engine will not do it,
  and a template that declares a line twice ships it twice — which
  `_apply_lines` did with `.harness` until this pass, and
  `tests/test_sources.py::test_line_lists_declare_no_duplicate` now refuses.
- `adopt` appearing in the class list with no source is not a defect and does
  not fail `test_every_declared_class_is_implemented`, which asserts the
  converse (every source's class is declared).

## Proof

```bash
$ python3 -c "from harness.sources import by_class; print([s.dest for s in by_class('lines')])"
['.distignore', '.gitignore']
$ python3 -c "from harness.sources import by_class, ADOPT; print(len(by_class(ADOPT)))"
0
$ grep -n '^| lines' docs/MANIFEST.md
83:| lines | `.distignore`, `.gitignore` | all | appends what is missing |
$ cd wp-content/plugins/updatronix && bash bin/harness doctor | grep -A1 '\.distignore'
```

## Rejected alternatives

**Give `.distignore` the `merge` class.** There is no structure to merge into.
A line list is not a mapping, and pretending otherwise is how a set of keys ends
up compared with a set of lines.

**Give it `seed`.** `seed` is written once and then never touched again, so a
fleet-wide exclusion line added next year would never reach a project that
already had the file. `.distignore` is the one list the packaging tools read,
and it has to keep up.

**Remove `adopt` from `CLASSES`.** It would make the code's class list match
§2's table by shrinking both, and it would delete a word from the design's
vocabulary to win an argument about a table.
