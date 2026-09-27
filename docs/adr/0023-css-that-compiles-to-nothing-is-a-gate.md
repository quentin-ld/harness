# ADR 0023 — CSS that compiles to nothing is a gate

Status: accepted
Relates to: DESIGN.md section 4; `harness/inspect.py` (`_placeholder_modifiers_have_an_extender`, `CHECKS`, `GATE_CHECKS`); docs/MANIFEST.md sections 5 and 6; ADR 0021 (the checks are gates or reports); ADR 0022 (the same adoption's other half)

## Context

`holdmywp-theme`'s `.card--cta` stopped working at the harness adoption, and
every gate was green. The adoption converted `.card` into `%card` for
`scss/at-extend-no-missing-placeholder` and rewrote the `@extend`s to match. A
rule nested inside a placeholder is a placeholder too, so `&--cta` became
`%card--cta`; nothing extended it, and Sass emits nothing for a placeholder no
rule extends. Five modifiers left the bundle — `.card--cta`, `.card--special`,
`.card--widget`, `.card--no-tag`, `.card--meta` — with the `.taxonomy-category`
rules nested in the last one: 173 classes before the refactor, 167 after. The
site's pages wear them; `card--no-tag` alone is on 85 published posts. The same
edit dropped the two `@extend .card--cta` calls in `_block--query.scss` that gave
the query post cards their cta look.

Nothing could see it. stylelint ran over the SCSS and was satisfied — the rule it
enforces is what caused the change. The build ran and produced a bundle. WPCS ran
over the PHP. The loss exists only in the *compiled* CSS, and nothing in the
fleet reads a stylesheet.

Measured over `_harness/wp-content/{themes,plugins}`, excluding `node_modules`,
`vendor`, `build`, `.cache` and `dist`: **five** `%placeholder` definitions in
thirteen projects — one in `holdmywp-theme` (`%card`, five nested modifiers) and
four in `peashup-theme`, none of them with a nested modifier. The defect has one
instance in the fleet, and it is the one that shipped.

The gate shipped reading a placeholder definition as the single name on the line
its brace sits on and a nested rule as the single selector in front of it. Sass
reads both as **lists**, and four shapes came out of the difference. Each was
compiled with the project's own `sass` before it was written down, and each is
the defect this ADR exists for:

| shape | what Sass compiled | what the gate said |
|---|---|---|
| `&--cta, &--special { … }`, only `%card--cta` extended | `.card` and `.card--cta`, and no `%card--special` rule | nothing: the first item was found among the extenders and the list was skipped |
| `&:hover, &--no-tag { … }` | `.card--no-tag` absent | nothing: the *first* item keeps the compound, and the whole string was dropped with it |
| `%pink,\n%white { &--cta { … } }`, only `%pink` extended | neither `%pink--cta` nor `%white--cta` reached the output | one name read, so one modifier compared, and `%pink--cta` was never looked for |
| `%grid { @include bp-up { &--wide { … } } }` | `%grid--wide` kept nothing | nothing: the walk stopped at the `@include` |

`peashup-theme` carries the third shape — `%button-pink,\n%button-white { … }` —
which is where that one came from.

## Decision

**`harness/inspect.py` gains `placeholder-modifier`, and it is a gate.** For every
`.scss` in a project, a rule nested *directly* in a `%placeholder` whose selector
is `&` followed by anything other than `:`, `.`, `,`, `[`, `>`, `+`, `~`, `#`,
`%` or a space names a placeholder of its own. If no `@extend %<placeholder><suffix>`
exists anywhere in the project, the check reports it.

**And it reads each of those three things the way Sass reads it, which is as a
list.**

- A nested selector is a **selector list**: `&--cta, &--special` nests two
  compounds and names two placeholders. Each item is judged on its own, so an
  item that keeps the compound (`&:hover`) no longer hides the items after it.
- A placeholder definition is a **selector list** too: `%pink,\n%white { … }`
  declares two placeholders sharing one block, and the brace sitting on the
  second name's line says nothing about the first. Every name in the head is read.
- The walk is transparent through an **at-rule** and stops at a **rule**. An
  at-rule carries no selector, so `&` inside it still resolves against the
  placeholder: `%card { @media (…) { &--cta {} } }` compiles to `%card--cta`, and
  `@include`, `@each`, `@if` and `@supports` carry their contents the same way. A
  nested rule *does* become the parent: inside `.child { &--x {} }` the `&` is
  `.child`, so the selector is `%card .child--x`, which still contains the
  placeholder and is reached by an extender of it.

- The rest of the nesting rule is unchanged. `&:hover`, `&::before`, `&.is-open`,
  `& > .child` and `& .child` all resolve to selectors that still contain the
  placeholder, so its extenders do reach them and nothing is lost. Only a new
  compound is a placeholder of its own, which is the mechanism that lost the
  five classes.
- Reading the **extenders** rather than the compiled CSS is what covers both
  halves of the defect: the dropped `@extend .card--cta` calls left exactly the
  same signature in `_block--query.scss`, an unextended modifier placeholder.
- `@extend %#{$name}` anywhere in a project silences the check. It can reach a
  modifier no reader can name, so there is nothing to compare against, and a
  check that guesses is a check that cries wolf. This is the one place the check
  declines to answer.
- It is a gate because it reports a **state** rather than a moment — ADR 0021's
  criterion — and because the fleet is measurably silent under it:
  `tests/test_fleet_state.py` runs the gates over the thirteen projects, and the
  one placeholder family in the fleet has an extender for every modifier.

## Rejected alternatives

**A stylelint rule.** The property is not per-declaration or per-selector: it is
"nothing in this project extends that name", which no single file can see. The
fleet inherits the WordPress preset and nothing else (DESIGN section 6), and a
private plugin would be a second rule set beside it — the thing every ADR in this
directory has been removing.

**A check in the project's runtime instead.** It would fail a project's own push
sooner. It also costs a bespoke Sass reader in every project's `bin/harness`,
beside the `wp-scripts lint-style` that already reads those files, for a defect
class the fleet has met exactly once — in a generator-authored edit. The
generator's gate runs where the migration is written. If a project ever
reintroduces it by hand, adding the project-side guard is then a measured change
rather than a speculation.

**A compiled-CSS baseline.** Record each project's class set and compare after a
build: the general detector, and it would have caught this one too, because it
reports the symptom. It needs a committed baseline per project and a build in the
loop, and the generator does not build projects — `doctor` and the fleet suite
read files and run nothing. The static rule needs neither, and it names the cause
rather than the missing class.

**Reading every nested block, at-rule and rule alike.** It is one condition less
to write, and it cries wolf: inside `%card { .child { &--x { … } } }` the `&` is
`.child`, so Sass compiles `%card .child--x` — a selector that still contains the
placeholder and that an extender of `%card` reaches. The walk stops where Sass
stops, and the test for it is `test_a_rule_nested_in_a_rule_is_still_left_alone`.

## Consequences

- `CHECKS` is twenty, `GATE_CHECKS` eighteen, `REPORT_CHECKS` two. The counts
  that copy `len()` move with it: `inspect.py`'s docstring, `docs/TOOLCHAIN.md`
  ("has twenty checks", "Nine of its twenty checks"), and
  `tests/test_doc_claims.py`'s number lexicon, which stopped at nineteen.
- Three counts in this area were already stale by one and are corrected where the
  change touched them: `inspect.py` said the suite runs "the sixteen below" for
  seventeen gates, `tests/test_fleet_state.py` said "three checks are not gates"
  for two, and `inspect.py`'s docstring called nine floor checks "nine of the
  eighteen" — a subset count with no source, which is now a count of nothing.
- `tests/test_fleet_state.py` holds every project's stylesheets to the new gate,
  so the next migration that converts a class into a placeholder without
  converting the modifiers under it fails a generator commit instead of a site.
  The gate reads sources, so it fires whether or not the bundle was rebuilt.
- Five tests pin the four shapes and the boundary the walk must keep:
  `PlaceholderModifierTest` is thirteen tests now, and the suite 630.
- `docs/MANIFEST.md` section 5 gains the row, which is where the next migration
  reads it, and section 6's list of encoded checks gains the name.
- The ADR 0022 change and this one come from the same adoption commit; neither
  gate would have fired on the other's defect. A build that loses a block module
  and a stylesheet that loses a class are two different silences.

## Proof

```bash
$ python3 -m unittest tests.test_inspect.PlaceholderModifierTest -v
Ran 13 tests in 0.164s
OK

$ python3 -m unittest discover -s tests -t .
Ran 630 tests in 38.460s
OK
```

The four shapes, against the pre-change `inspect.py` loaded beside this one from
the working tree (`git show <the revision before>:harness/inspect.py`), each on a
temporary project of its own:

```
&--cta, &--special, only %card--cta extended   before 0  after 1  (%card--special)
&:hover, &--no-tag, nothing extends the modifier
                                              before 0  after 1  (%card--no-tag)
%pink,\n%white { &--cta }, only %pink extended before 1  after 2  (both names)
@include bp-up { &--wide }, nothing extends it before 0  after 1  (%grid--wide)
%card { .child { &--x } }  (must stay silent)  before 0  after 0
the pre-fix %card, five modifiers              before 5  after 5
```

The check against the real files, before and after the fix, on a temporary
project built from `git show <rev>:assets/src/scss/components/…`:

```
before the fix (a280694^): 5 finding(s)
  placeholder-modifier: `%card` nests `&--cta`, which Sass compiles to
  `%card--cta` — a placeholder of its own, and no rule extends it, so none of its
  declarations reach the stylesheet. … (assets/src/scss/components/_pattern--card.scss)
  … the same for &--special, &--widget, &--no-tag, &--meta
after the fix (a280694): 0 finding(s)
```

And the fleet, where a gate that fires wrongly costs more than it catches:
`tests/test_fleet_state.py` is green over all thirteen projects, and the source
scan finds five `%placeholder` definitions, one family with nested modifiers, and
no missing extender.

Measured, so "cheap" is not a claim: the check costs **0.06 s** over the thirteen
projects — 193 `.scss` files, with `node_modules` and `vendor` pruned during the
walk rather than filtered afterwards. The widened read did not move it: 0.061 s
re-measured after it. The eighteen gates together cost **14 to 15 s**, which is
the figure DESIGN.md section 4 quotes and mostly the two `git` calls per project
that `tracked-but-ignored` makes; re-measured at 13.6 s.
