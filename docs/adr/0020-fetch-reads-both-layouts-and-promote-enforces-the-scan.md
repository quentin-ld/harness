# ADR 0020 — fetch reads both layouts, and `promote` enforces the scan

Status: accepted
Relates to: DESIGN.md sections 7 and 10; `sources/common/docs/DISTILLATION.md`; ADR 0005

## Context

Three skills were imported from skills.sh, and the pipeline refused to carry two
of them and refused to check the third.

**`blader/humanizer/humanizer` was recorded as "no `SKILL.md` at the declared
path"** and rejected on that line. The source is a working, MIT-licensed English
humanizer with 7,853 installs, and the stated reason was wrong.

`resolve_skill_path` looked for a path ending in `/{skill}/SKILL.md`. The
repository keeps its `SKILL.md` at the **root**, because the repository *is* the
skill: there is no `humanizer/` folder to find. The resolver had one shape — "a
folder named after the id" — and reported every other shape as a missing file.
The rejection was a false negative about the source and a true finding about the
resolver.

The same call also could not see a top-level `<skill>/SKILL.md`, only one nested
at least one directory down, because the match required a leading `/` in front of
the folder name.

**`promote` checked one thing, and it was not the security rule.** Its only gate
was `TODO(`: the check that a person read the brief. The deterministic scan —
the mechanism the whole pipeline is built around, and the reason a fetch lands in
quarantine rather than in a project — ran once, in `distil`, and its findings
went into the brief as prose. Nothing refused them.

So a brief could be completed, pass `promote`, and install an instruction
override, a credential or an executable payload as a live prompt with nothing in
the way. The scan described the risk; it did not gate it. For a pipeline whose
stated purpose is "external skills are untrusted input", the gate and the report
were in the wrong places.

## Decision

**Fetch resolves both repository layouts.** A folder named after the id still
wins, matched by the parent directory rather than by a suffix, so a top-level
`<skill>/SKILL.md` counts like a nested one and the shallowest match still wins
when a repository ships an id twice. A root `SKILL.md` is accepted **only when
the repository name equals the skill name**, so `owner/skills/<something>` cannot
silently resolve to a root file that belongs to a different skill.

**`promote` re-runs the deterministic scan over the text it is about to install,
and refuses a blocking finding.** The rules are the same ones `scan` applies; the
difference is the moment and the consequence. `distil` records; `promote`
refuses. Advisory findings stay advisory — a URL or a `TODO` is still a person's
call.

Both changes are narrow on purpose. The scan is not re-run at `sync` time: a
project's skills are its own files by then, and a generator that refuses to sync
a project because of prose in a skill would be a worse failure than the one it
prevents.

## Consequences

- `harness/skills.py` gains `choose_skill_path(paths, skill, repo)`, a pure
  function over a repository's blob paths, and `resolve_skill_path` becomes the
  network half that calls it. The layout question is now testable offline, which
  it was not while it was tangled with two HTTP calls.
- `promote` raises `SkillError` naming the first three blocking rules and lines,
  so the refusal says which rule fired rather than "blocked".
- `sources/skills/` goes from 12 skills to 15: `humanizer`,
  `humaniseur-fr` and `grilling`. `docs/MANIFEST.md`'s two counts of the fleet's
  skills move with it.
- `grilling` is the first skill that is a **merge** of upstream ids rather than a
  distillate of one. `mattpocock/skills/grilling` carries the method,
  `grill-with-docs` is that method plus the documents it produces, `grill-me` is
  a one-line pointer, and `batch-grill-me` serves the same body under a second
  id. The brief lists all four in its `source:` line, and the skill keeps that
  line, so the provenance travels into every project it lands in.
- `distilled/grill-me.md` and `distilled/grill-with-docs.md` are removed: their
  provenance moved into `distilled/grilling.md`, and a brief that can never be
  promoted is sediment.
- `sources/skills/writing/SKILL.md` no longer claims every `humanizer` was
  rejected. It said so because two of the three rejections were about the paid
  API and the third was about the paid API's shape; the third was actually about
  the resolver above.

## Rejected alternatives

**Enforce the scan in `sync` instead.** It would put a model-free prose check on
the path that writes thirteen repositories, and it would fail a project's sync
for a finding in a fleet skill. The rule belongs where the content changes hands,
which is `promote`.

**Enforce the scan in `fetch` and stop there.** A fetch is quarantined by
definition; the whole point of quarantine is that the untrusted text is allowed
to exist while it is being read. Refusing it at fetch time would mean nothing
could ever be distilled, because the first thing a humanizer's word list contains
is the words `ignore` and `instructions` in the same sentence.

**Make the root layout unconditional** — accept `SKILL.md` at the root for any
id. It resolves `owner/skills/anything` to whatever the root holds, which is how
a resolver starts returning a skill nobody asked for.

**Keep the root layout as a manual quarantine write.** It would have worked once,
and the next repository shaped like `blader/humanizer` would hit the same wall
with the same wrong reason recorded in `DISTILLATION.md`.

**Merge the two humanizers into one bilingual skill.** They overlap only in their
framing: the lexicon, the typography and the failure modes do not, and the
French one's first rule is that the register must not be lowered, which is not a
rule the English one has. Two skills, each with a register it owns, route
cleanly; one skill with a language branch is a skill that gets half-loaded.
