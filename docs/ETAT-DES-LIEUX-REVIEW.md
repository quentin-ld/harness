# Prompt de review — `docs/ETAT-DES-LIEUX.md`

À coller tel quel dans un agent ayant accès au même workspace.
Le prompt est en anglais parce qu'il sera lu par un agent ; la réponse attendue
peut être en français.

---

## Le prompt

```
You are reviewing a state-of-play document for a WordPress tooling project. Your
job is to find where it is WRONG, not to summarise it or praise it.

Read, in this order:

  1. /home/quentin/_DDEV/_harness/harness/docs/ETAT-DES-LIEUX.md  — the document
  2. /home/quentin/_DDEV/_harness/harness/docs/DESIGN.md, MANIFEST.md,
     TOOLCHAIN.md, REQUIREMENTS.md, GAP-ANALYSIS.md, QUESTIONS.md
  3. /home/quentin/_DDEV/_harness/harness/docs/adr/0001..0007
  4. the code it describes: harness/*.py, sources/**, tests/**

The document is a briefing for the project owner, written from a long working
session. It makes roughly 120 factual claims: version numbers, counts, file
paths, command names, table contents, and a numbered list of 22 problems that
were found and fixed. Every one of those is checkable against the repository.

## What to do

**Verify every factual claim.** Run the commands. Do not reason about what the
value "should" be — read it. Specifically:

- Counts: 73 commits, 13 Python files, 23 templates, 12 skills, 319 tests,
  8 inspect checks, 3 hooks, 2307 lines of runtime, 7 adopted / 6 deferred.
- Versions: the 13 Composer packages, `@wordpress/scripts ^36`, `vitest ^5`,
  `vite ^8`, PHPStan level 8, `wp-cli/dist-archive-command:v2.0.1`.
- Paths and names: every file path, every `bin/harness` subcommand, every
  ownership class, every skill name, every project slug.
- The two tables in sections 5 and 11: is every row real, and is anything
  missing from them?

**Check the 22 problems for accuracy of diagnosis, not just of existence.**
For each one, decide: is the described cause the actual cause? One of them
(section 13, item 21) is a bug the author introduced himself and then fixed —
confirm it is described honestly. Item 6 and item 7 are claims about what did
NOT happen (hooks never ran, a gate never ran front-end checks); confirm those
are supportable from the repository rather than assumed.

**Look for what is missing.** The document claims to be complete. Compare it
against the repository and name anything material that it does not mention:
a file, a decision, a command, a gate, a known defect, a constraint.
The `docs/` directory has per-stage notes the document does not cite —
say whether they should be in it.

**Check the "still open" section (15) both ways.** Anything listed as open that
is in fact done is as much an error as the reverse.

**Check internal consistency.** Do the numbers agree with each other? Section 14
says 0 ESLint and 0 Stylelint everywhere; section 13's table says 760 → 0. Are
those the same measurement, and is either overstated?

**Flag over-claiming.** The document says "verified" in several places. For each,
is it verified by a command that was actually run, or is it asserted?

## Rules

- Read-only. Do not edit any file, do not run `harness sync`, do not commit.
- `ddev exec` is how you reach the container; the host has no PHP or Node.
- If a claim cannot be verified from this workspace, say so explicitly rather
  than guessing either way.
- Do not propose improvements to the harness. This is a review of whether the
  document is TRUE, not of whether the project is good.

## Output

A single ordered list of findings, most severe first. Each finding:

  - the exact claim or omission, quoted or cited by section
  - the command you ran
  - what you observed
  - VERDICT: WRONG | UNSUPPORTED | OVERSTATED | MISSING | CONFIRMED

End with a one-paragraph assessment: is this document safe to rely on as a
description of the system, and what is the single weakest part of it?
```

---

## Pourquoi ces choix

- **« Trouve où c'est faux, pas de résumé »** — sinon un relecteur rend un
  résumé reformulé, ce qui ne vaut rien ici.
- **Vérifier par commande** — le document prétend être factuel ; la seule
  review utile est celle qui exécute.
- **Les 22 problèmes nommément** — c'est la section la plus facile à écrire de
  mémoire et donc la plus susceptible d'être fausse. Un de mes diagnostics au
  moins s'est déjà révélé faux : j'avais écrit « cinq skills identiques »
  quand il y en a dix, et « 12 modules » quand il y en a 13.
- **Les vérifications « qui n'ont PAS eu lieu »** — ce sont les affirmations les
  plus fragiles : on ne peut pas les constater, seulement les inférer. Elles
  méritent un examen séparé.
- **Lecture seule** — sinon le relecteur corrige et on perd la trace de ce qui
  était faux.
- **Interdire les propositions d'amélioration** — la question est « le document
  est-il vrai », pas « le projet est-il bon ».
