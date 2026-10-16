# Text control — every claim, every sentence, every copy in the harness and all twelve projects

A **verification** pass over the text this fleet carries. It re-reads every claim a
document makes against the code, the config or the file it describes; it judges the
writing against the fleet's own rules (US English, the WordPress Documentation Style
Guide, the house voice); it judges the form the Markdown renders to; it hunts the
same fact written twice and disagreeing; and it leaves a signed-off register so the
owner can see what was checked rather than be told everything is fine.

It follows `docs/DOCS-PROMPT.md` (which took the generator's name out of the
documents it writes) and `docs/PLUMBING-CONTROL.md` (which asked whether the
*machinery* still worked). This one asks about the **text itself**: is it true, does
it read, does it render, and do the twelve copies still agree.

**This pass corrects nothing.** Its output is `docs/TEXT-TASKS.md`, a register of
findings each carrying the command behind it. The correction is a separate round,
run from `docs/TEXT-PROMPT.md`.

---

## 1. Where you are

- **The site** `/home/quentin/_DDEV/_harness` — a WordPress install under DDEV,
  reachable at `https://harness.ddev.site`, and **not a git repository**.
- **The generator** `/home/quentin/_DDEV/_harness/harness` — a git repository on
  `main`, at `1eb2b93` when this control was written. It owns `sources/` (every
  template), `harness/*.py` (the engine), `tests/`, `docs/`, `rollout.toml`. It is a
  *sibling* of `wp-content/`, never below it.
- **Twelve projects** under `wp-content/`: four plugins and eight themes, all at
  rollout stage 5. The live list is `./bin/harness projects`; read it, do not carry
  a count forward.

| slug | kind | text domain |
|---|---|---|
| `peashup-ai-product-manager` | plugin | `peashup-ai-product-manager` |
| `updatronix` | plugin | `updatronix` |
| `updatronix-pro` | plugin | `updatronix-pro` |
| `zenpress` | plugin | `zenpress` |
| `atelierdudome-theme` | theme | `atelierdudome` |
| `basecoat` | theme | `basecoat` |
| `basecoat-gp` | theme | `basecoat-gp` |
| `holdmywp-theme` | theme | `holdmywp` |
| `holidayinarles-theme` | theme | `homey` |
| `le-bal-des-temps-daeli-theme` | theme | `lbdt` |
| `peashup-theme` | theme | `peashup` |
| `trolinenn-theme` | theme | `trolinenn` |

There is no `bin/` at the site root and no code graph above a project. Inside a
project, the runtime is that project's `bin/harness`; at the generator, `./bin/harness`
is the launcher for `python3 -m harness`. The host has **no PHP, no Node, no npm, no
`wp`** — never call them directly.

---

## 2. Read before your first command

1. `docs/TEXT-TASKS.md` — **the register.** Every finding, its id, and the command
   that settles it.
2. `harness/AGENTS.md` — the generator's own rules, and the ownership classes.
3. `harness/DESIGN.md` — the contract; §2 is the ownership rule the DRIFT dimension
   turns on.
4. `docs/MANIFEST.md` — what `sync` writes, and §5 the defect catalogue the fleet
   keeps reproducing.
5. `docs/PLUMBING-CONTROL.md` — the previous pass, whose §5 is the shape this one
   follows and whose §7 shows how a "known gap" itself goes stale.
6. `docs/DOCS-PROMPT.md` — the previous documentation pass, and its §5.1 scope line.
7. The mechanisms already here, so this round does not duplicate them:
   `tests/test_doc_claims.py` (a number in prose read back from its module),
   `harness/inspect.py` (twenty-two declaration-vs-reality checks),
   `sources/common/runtime/bin__check-prose-drift.php` (a diff that changes comments
   and no code), `harness/doctor`.

---

## 3. The contract

**Change templates, not output.** A generated file is never edited by hand: fix
`sources/**` or `harness/*.py`, then `sync`. A file the generator does not own — a
project's `readme.txt`, `style.css` or plugin header, its `tests/`, its `.agents/`
extras — is edited in the project, and that is the only way.

**Read the claim back from its source.** A figure, a version, a slug, a command name,
a path or a link is checked against the code or the config that carries the fact, not
against another sentence. A count in prose is a copy of a fact, and a copy drifts.

**Evidence or it is not done.** One line per finding with the command and its actual
output. A verdict you did not run is not a verdict; a green cell in a table is not a
passing command.

**Distinguish a live instruction from a dated record.** A `*-PROMPT.md` or
`*-CONTROL.md` is re-run against the fleet as it is now, so a stale fleet count in it
is a defect. A `*-TASKS.md` or `ETAT-DES-LIEUX*.md` records what was true when it was
written; a stale count there is history, and rewriting it edits the log. Say which,
per file.

**Never lower a gate, never bypass a hook.** No check deleted, no threshold moved, no
test skipped, no `--no-verify`.

**No new dependency.** `pyproject.toml`'s `dependencies` stays empty. Stdlib only.

**Language.** Everything written into the repository is US English (the fleet's own
`writing` skill, and the guide it ships, decide what that means). Chat replies to the
owner may follow the owner's language.

---

## 4. Your licence, and its limit

**This pass records only.** It writes `docs/TEXT-TASKS.md` and nothing else. It
touches no project, no source and no generated file.

It may:

- run every read-only command the register's items name, and paste the output;
- read every file it needs, and query the code graph through a project's runtime;
- correct its own register when a probe contradicts it, saying so in the line.

It may **not**:

- edit `sources/**`, `harness/**`, a project or a document — the correction round
  does that, and it is a separate order;
- commit, stage, push, or bump anything;
- add a gate, a check or a skill;
- widen the scope in §5 without saying so in the register.

**If you meet a fork the register does not settle** — a British spelling that may be
deliberate, a pointer that may be a convention, a figure you cannot re-derive — record
it as `UNCERTAIN`, with what you could and could not check, and move on. The owner
decides, not the auditor.

---

## 5. The checks — six dimensions across four surfaces

Each finding is one id in `docs/TEXT-TASKS.md`. Four surfaces, addressed by id family:

| family | surface |
|---|---|
| **G** | the generator's own documents — `DESIGN.md`, `AGENTS.md`, `README.md`, `docs/**`, `docs/adr/**` |
| **S** | the generator's `sources/**` — the templates `sync` renders into the projects |
| **P** | the projects — their own documents, and the generated text they carry |
| **X** | the site control plane — `_harness/AGENTS.md`, `.reasonix/skills/**` — and facts that span the fleet |

Within each, six dimensions:

- **TRUTH** — a figure, count, version, slug, text domain, path, command name,
  function name, ADR or section reference, or link, that does not match the code,
  config, header or file it describes. The fleet's sharpest instance is the
  `documentation` skill's own: a docblock or a document that disagrees with the code,
  which no gate reads.
- **WRITING** — not US English, or not the WordPress Documentation Style Guide the
  `writing` skill carries; a no-op instruction; one meaning said twice; a word the
  guide's word list bans; a negation where a positive phrasing exists; tone or voice
  that breaks the house style.
- **FORM** — Markdown that does not render as intended: a heading-level jump, a table
  whose columns do not match its separator, a fenced block with no language, a
  frontmatter missing or wrong (a skill needs `name` and `description`), a broken
  list, trailing whitespace, an anchor that does not exist.
- **DRIFT** — one fact in two places that disagree: a project's generated file against
  its `sources/` template, `.agents/skills/<name>` (canonical) against
  `.reasonix/skills/<name>` (mirror), a README seed against its block, a `sources/`
  copy against `mirrors/`. Report once, at the canonical copy.
- **POINTER** — a pointer (`see X`, a relative link, a doc index) naming a file that
  does not exist, or a document nothing points to. Every pointer resolves; every
  document is reachable.
- **SEDIMENT** — text that outlived its subject: a removed project, a renamed skill, a
  superseded round, "thirteen projects" where the fleet is twelve, a deprecated
  toolchain still described as current, a dated note that reads as current.

**Out of scope, and reported as such:** `.agents/tasks/**` and `.agents/notes/**`
(dated records), the replicas of other checkouts on this machine, and the generated
`graft/**` cards except where a card's own text is wrong about its file.

---

## 6. Method

1. Run the check. Paste the command and its output into `docs/TEXT-TASKS.md`.
2. Decide **which side is wrong** — the code, the config, or the claim — and say so
   in the line.
3. Mark it `OPEN` (true and unfixed), `CLOSED` (already correct, with the probe that
   shows it), `HISTORY` (a dated record, left on purpose) or `QUESTION` (the owner's).
4. After any correction, re-run the checks that a correction can move: the suite,
   `sync --check`, `doctor --all`.
5. At the end: the closing run in §10, then a report naming each finding, its verdict,
   and the command that proves it.

The register is a map, not a substitute for the command. A finding without the command
that produced it is not a finding.

---

## 7. Gaps already known — calibration, not the answer key

These were verified on the tree this control was written against. They show the
*class*: a document describing something the code contradicts.

**C1 — the fleet is twelve, and the documents still say thirteen.** The fleet shrank
when `anrh-theme` was removed and `tdf-theme` left (`1eb2b93`). Twenty-eight files
under `docs/` plus `DESIGN.md` still say "thirteen"; the re-runnable orders are wrong
about the fleet they address.

```bash
cd /home/quentin/_DDEV/_harness/harness
grep -rl thirteen docs/*.md DESIGN.md README.md | wc -l     # 28
./bin/harness projects | head -1                            # 12 project(s)
```

**C2 — a template fact the projects carry.** `sources/common/blocks/AGENTS.harness.md`
says the generated files are "`bin/harness`, `bin/check-test-antipatterns.php`,
`.githooks/*`" and "everything else … is hand-written". The manifest marks about ninety
more files owned. The same block claims the `pre-push` budget is "target < 90 s" while
the hook sets `BUDGET=270`.

```bash
grep -c 'stays as you leave it' wp-content/*/*/AGENTS.md | grep -c ':1'   # 12
grep -n 'BUDGET=' sources/common/hooks/pre-push                            # 85:BUDGET=270
```

Do not assume the fix is on the document's side. A claim can be right and the code
wrong; decide which, per item.

---

## 8. Decisions the owner has already taken — do not re-litigate

1. **This pass corrects nothing.** It produces a register; the correction is a
   separate round.
2. **Dated records are history.** `.agents/tasks/**`, `.agents/notes/**`, and the
   footer of a completed `*-TASKS.md`, are left as they were written.
3. **The replicas are never deleted** and never edited. `doctor` reports checkouts of
   these repositories in other sites; they are the owner's.
4. **Plugins and themes do not share a test layer** (ADR 0009). A theme's test commands
   print one sentence and exit 0 by design — that is not a defect.
5. **French is allowed where it is the product.** `sources/skills/humaniseur-fr` and a
   project's own French front-end copy are deliberate; the *repository's* prose is US
   English.

---

## 9. Traps, collected

- **Two files are called `bin/harness`.** The generator's is a launcher; a project's is
  the runtime. A register that says `bin/harness` means the runtime unless it says the
  launcher.
- **`.reasonix/**` is a gitignored mirror**, generated from `.agents/skills/**`. A
  mismatch there is a finding about the canonical copy, and `git status` will not show
  the edit.
- **`grep` is line-based.** `"the twenty-two\nsources"` does not match `grep 'twenty-two sources'`;
  read the line count, not a single-line pattern, before calling a claim false.
- **A figure moves as the tree moves.** Re-derive every count; never carry one forward
  from this document or from the register.
- **The suite is not green.** At `1eb2b93` it runs 751 tests and fails one
  (`peashup-ai-product-manager`, a stale `composer.lock`). A document that says the
  suite passes is false today, and the fix is in the project, not the document.
- **A `readme.txt` is the project's.** It is not a `sync` source, so its staleness is a
  project edit, not a template one — but the same staleness in twelve projects at once
  is a template's, so check which it is before choosing the side.

---

## 10. The closing run

```bash
cd /home/quentin/_DDEV/_harness/harness
./bin/harness projects                            # the fleet this pass is about
./bin/harness sync --check                        # in sync.
python3 -m harness doctor --all | head -1         # 12 adopted, 0 deferred · rollout stage 5
python3 tools/run-tests.py                        # 18 modules, the failing one named

cd /home/quentin/_DDEV/_harness
grep -rc 'thirteen\|fourteen' wp-content/*/*/AGENTS.md 2>/dev/null | grep -v ':0'
for d in wp-content/plugins/*/ wp-content/themes/*/; do
  [ -d "$d/.git" ] || continue
  printf '%-46s %s\n' "$d" "$(git -C "$d" status --porcelain | wc -l)"
done
```

## 11. Definition of done

1. `docs/TEXT-TASKS.md` exists, and **every item carries the command behind its
   verdict** — `OPEN`, `CLOSED`, `HISTORY` or `QUESTION`.
2. The four surfaces are covered: every project, the generator's documents, `sources/`,
   and the site control plane.
3. Every figure in this control and in the register is one a command produced.
4. No file is edited outside `docs/TEXT-TASKS.md`; no project is staged; nothing is
   committed.
5. A report to the owner: each finding family, its count, its worst instances, and the
   command that proves the worst instance.
