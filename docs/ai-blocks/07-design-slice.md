# The design slice and the visual pair — mockup preparation, pixel verification

The gates judge markup that exists (`markup`, `roundtrip`, `validate`).
This file holds the two commands around that moment: the one that prepares
the work — the mockup, pre-cut into a correspondence table — and the one
that verifies the result — a screenshot pair against a baseline.

## `bin/harness slice <mockup>` — the table the integration fills

```bash
bin/harness slice mockups/            # a directory of mockup files
bin/harness slice mockups/home.html   # one file
bin/harness slice --force mockups/    # regenerate; notes are lost
```

The slice inventories; it does not plan. What it writes:

- `docs/design-slice.md` — one row per section, one row per effect, the
  `plan` column empty, the `needs` column pre-filled with facts;
- `.cache/design-slice.json` — the same inventory as a deletable cache.

**Sections** are cut past the wrapper chain (`.page > .inner` packaging is
never a row) and only through plain containers — descending into a
semantic element would cut a section into pieces. Each row carries the
signals an agent plans from: tag counts, the first heading, and the
strongest pattern signal there is — three or more consecutive siblings
sharing a class, reported as a repeating unit.

**Effects** are the decision list, pre-filled with what each requires from
a zero-JS block theme:

| the design declares | the pre-filled `needs` |
|---|---|
| `position: sticky` / `fixed` | css class — no block setting sets it |
| `@keyframes` / `animation` | css — runs without js; interactivity only when state toggles it |
| `transition` | css |
| scroll-driven `animation-timeline` | css scroll-driven or js — support is the decision |
| behaviour class tokens (marquee, carousel, slider, modal, burger, parallax, count-up, lottie…) | js decision (interactivity API) or drop |

The plan column accepts the ladder the skills teach, in preference order:
native blocks · pattern · synced pattern · pattern+overrides · plugin
block · template part · custom block (last resort). A plugin block is the
substrate a mockup's form needs — the forms plugin's own block inside a
styled pattern — and the design's composition sync arbitration (DESIGN
section 11) is the second decision every plan row implies: which of the
four sync terms the composition ships as.

Two protections are built in. A filled table is work the slice never
throws away: without `--force`, a second run reports the existing file and
exits 0. And the table is a map, not a gate — it says so in its own
header: `roundtrip` and `validate` judge the markup this plan produces.

## `bin/harness visual` — the pair the client asks about

```bash
bin/harness visual --baseline         # capture the reference set
bin/harness visual                   # capture + diff against the baseline
bin/harness visual --fail-above=1    # exit 1 past 1% of pixels
```

URLs come from `.config/site-urls.txt` — a project-owned file, because
which pages matter is the owner's question, and the page-weight report
reads the same list — or from the arguments. The matrix a block theme
typically owes, storefront routes included:

```
/  /page/  /archive/  /single/  /search/  /404
/single-product/  /archive-product/  /product-search-results/
/cart/  /checkout/  /order-confirmation/
```

A capture against the **real** site — DDEV with the project's plugins and
data — beats a synthetic one: the storefront routes render nothing honest
without the store's data, which is why the reference environment here is
DDEV and not a wasm build. A visual pair against the real environment
answers the question the client asks; a pair against a synthetic one
answers a question nobody asked. Each
URL is captured at 1440×900 and 390×844 into `.cache/visual/baseline/`
(`--baseline`) and `.cache/visual/current/`, and each pair is diffed by
imagemagick's `compare` when it answers, as a percentage of differing
pixels.

Determinism is applied to both sides of every pair: animations paused,
transitions disabled, caret hidden — a pair differs only when the page
does. The report never fails, unless `--fail-above=<pct>` names the
threshold that makes it one: a screenshot diff that blocks without a
decision behind it is a flake wearing a gate's name.

The command runs host-side — the one exemption in the dispatch — because
the browser lives where the user is: the DDEV web image carries no
chromium, and installing one is a container image decision the harness does
not make for a site. `HARNESS_CHROMIUM` names an executable explicitly when
the machine's paths do not.

## What neither command is

Neither is a hook, by test: a slice is written when a mockup arrives, a
visual pair is compared when a template changed, and the pre-commit budget
would notice both. Neither is a converter — the slice never writes block
markup, only the table the plan column fills. And neither replaces the
`validate` gate: a template can be canonical, valid, and wrong against the
design — these two commands bracket that fact from both sides instead of
papering over it.

## The cart fixture — the shopper the store routes need

A store's page list carries `/cart/` and `/checkout/`, and both answer a
lie to a sessionless request: the cart renders its empty shell, the
checkout redirects to it. A pair or a weight row taken that way judges a
document the template never produced. The fixture is the state that fixes
it, project-owned like the page list itself:

- `.config/cart-fixture.json` — `customer` + `items` of `{"sku","qty"}`:
  which products make an honest cart is the owner's question, and the
  committed file carries no secret;
- `WP_CART_PASSWORD=` in `.config/wp-tests.env` — the gitignored file the
  e2e credentials already use;
- `bin/harness cart-seed` — makes the state true: the fixture's own
  `customer`-role account (created, password-aligned, idempotent) and its
  persistent cart written in the shape WooCommerce itself writes, which
  the cart-session loader merges for a logged-in customer whose session
  cart is empty — every fresh capture context. A state command: 0 when
  seeded, 1 with a sentence when not, and every skip says
  `nothing was changed`.

`visual` and `perf` seed first whenever the fixture file exists, then
carry the minted session (a browser cookie in every capture context for
the screenshots, `--session-cookie=` on every fetch for the weight
report). The session is minted, not logged in: the seed's last line is
the site's own `logged_in` auth cookie, because a login form is a
human's path and the antispam plugins guard it — a honeypot, a
JS-incremented timeout field — so a headless capture that fills the form
in a second is a spammer by the form's own definition. A seed that
cannot run is a sentence and a **guest capture** — the report never
fails, and the output names which session the rows carry either way. The
seed runs against the WordPress above the project, so the fixture means
what the page list means from the project's dev checkout (`rollout.toml
[checkouts]`); anywhere else the captures run as a guest and say so.

## The font stock — a mockup family enters the pipeline licensed

A mockup arrives with woff2 files and no licence texts — web exports
strip them — and the scaffold raises on any family it does not ship. The
step between the two is the generator's `bin/harness font-ingest
<file.woff2> --family <name> --licence <OFL|path>`: the woff2 magic is
verified, the family is named (a woff2's name table is brotli-compressed
and unreadable without a decoder, so it is not guessed), the licence is
mandatory — `OFL` ships the stock's own text, a path is copied in — and
the stock's `FONTS.md` records one provenance row per font: file, family,
licence, source, day. The tokens stay the project's plan: the command
fills the stock, the tokens declare the face, the scaffold ships the
file with its licence. A stock with no licence text refuses to embed at
all, so a deleted licence cannot ship a violation either.

## Greenfield navigation — the header's links come from the mockup

The grilling settled Q9 (2026-12-12): when a mockup defines a nav and
no legacy site exists to inherit a menu from, the header part ships
`wp:navigation-link` blocks written from the mockup — hardcoded
`href`/`label`, in the part file, not a `wp_navigation` fixture created
in the database at the content stage.

The reasoning is the sync arbitration's own: the header is theme
chrome, a file the gates can see (`markup`, `roundtrip`, `validate`,
the pattern sheet). Links in a file are reviewable, diffable and
versioned; links in a `wp_navigation` post are database state a checkout
cannot prove and a fresh site does not have. In the editor afterwards
the links are what they always were — blocks: detachable into a synced
pattern, editable one by one, or replaced wholesale by assigning a
menu, exactly the detach-and-override freedom the sync terms trade in.

Peashup is the counter-case that proves the rule: a legacy site exists,
its menu lives in the database, and the header part references it —
which is why its sheet's sync term is `file + overrides`. Greenfield is
the other row of the same table, not a different method.
