# ADR 0015 — `DESIGN.md` is the current design; an ADR records every decision

Status: accepted
Supersedes: the freeze declared in `DESIGN.md`'s status line (rounds 1 and 2)
Relates to: `DESIGN.md` throughout; every ADR in this directory

## Context

Rounds 1 and 2 froze `DESIGN.md`: "Changing a decision below requires a new
entry in `docs/adr/`, not an edit in place." The freeze had a real purpose —
the document was written before the harness ran against a project, so a decision
recorded in it had to be argued rather than quietly edited by whoever hit the
first inconvenience.

Fourteen ADRs later, that arrangement had stopped working. The document
described the system *as designed* and the ADRs described what it *became*, so
answering "how does packaging work?" meant reading §6, noticing it says
`wp-scripts plugin-zip`, then finding ADR 0008 to learn it is `wp dist-archive`.
A pointer table at the top helped, and the pass before this one added one; it
made the document *honest* without making it *current*. Six sections were wrong
on their face: five ownership classes where there are seven, a
`.config/local-wp-cli.sh` that every project had deleted, `plugin-zip` packaging,
`pytest`, a `pre-push` that lints the diff, and an unimplemented §8.

The freeze's cost had also inverted. It protected a decision from being changed
without argument; by now it was protecting a *stale sentence* from being
corrected, which is the opposite.

## Decision

**`DESIGN.md` states the current design. A decision is changed by writing an ADR
and updating `DESIGN.md` in the same commit.**

- `DESIGN.md` is what the harness does now. Each section names the ADR that
  decided it, so the provenance is one click away.
- `docs/adr/` stays exactly as it is: the decision log. It holds the context,
  the alternatives that were rejected, and the proof — the parts a design
  document should not carry inline, because they are about a moment rather than
  about the system.
- A new decision gets a new ADR **and** the document is corrected. Neither alone
  is the change: an ADR with a stale document is what the last fifteen commits
  had to work around, and an edited document with no ADR is what the freeze
  existed to prevent.
- This supersedes the freeze. The older ADRs' sentences saying "`DESIGN.md` is
  frozen and is not edited" stay as written: they describe the process at the
  time, and this is the entry that changes it.

## Consequences

- The status line no longer says frozen, and the "Amended by …" pointers are
  gone — the text they pointed past is now the text.
- `DESIGN.md` may be edited directly when it is *wrong about the system*
  (a stale count, a command name, a deleted file). That is a correction, not a
  decision, and it needs no ADR; this document's own §7 spelled `distill` where
  the command is `distil`, and that is the class of change.
- `docs/ETAT-DES-LIEUX.md` stays the situation report — dated, with the command
  next to each figure — and `docs/MANIFEST.md` §2 stays the sources contract.
  Where either disagrees with this document, this document wins and the other is
  the bug.
- `docs/PLUMBING-CONTROL.md`, the generator's `AGENTS.md` and the register all
  say `DESIGN.md` is frozen. They are corrected in the same pass.

## Proof

```bash
$ sed -n '6,10p' DESIGN.md
**This is the current design.** …
$ ls docs/adr/ | wc -l          # 16, unchanged by the merge
$ grep -c 'Amended by' DESIGN.md
0
$ python3 -m unittest discover -s tests -t .
OK
```

## Rejected alternatives

**Keep the freeze and the pointer table.** It is what the last two commits did
and it is honest, but it makes the *current* answer a two-step lookup for every
reader, forever, to protect text that no longer describes anything.

**Delete `docs/adr/` once the decisions are merged.** The decisions survive the
merge; the arguments do not. "Why is packaging `wp dist-archive`?" is answered
by ADR 0008 and by nothing in a document that only states the result — and that
question is the one this fleet keeps having to answer again.

**Unfreeze and stop writing ADRs.** Then the next reversal has no record, and
the fleet's most expensive mistakes have all been reversals — the theme test
layer, the bespoke packager, the second exclusion list.
