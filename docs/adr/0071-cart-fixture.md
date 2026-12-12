# ADR 0071 — the cart fixture: capture gates seed the shopper they need

Status: accepted
Relates to: `sources/common/runtime/bin__cart-seed.php` (new), `bin__visual-check.mjs`, `bin__check-page-weight.php`, `bin__harness` (`cmd_cart_seed`, `cmd_visual`, `cmd_perf`); `tests/test_cart_fixture.py`; the 2026-12-12 grilling record (T-9, closing the audit's cart-route finding); the project page list's own comment ("a sessionless request redirects to /panier/, so seed a cart to see/measure the checkout document itself")

## Context

The visual pair and the weight report read the project's page list, and a
store's page list carries the cart and checkout routes. Those routes answer
a lie to a sessionless request: `/cart/` renders the empty-cart shell and
`/checkout/` redirects to it, so a screenshot pair or a weight row taken
against them judges a document the template never produced — the gate runs
green on the one page it exists to catch. The page list cannot fix this:
which pages matter is the owner's question, and the state those pages
render under is the store's fact.

## Decision

A **cart fixture**: a project-owned `.config/cart-fixture.json`
(`customer` + `items` of `{"sku","qty"}` — which products make an honest
cart is the owner's question, like the page list) and the customer's
password in the gitignored `.config/wp-tests.env` (`WP_CART_PASSWORD`,
the file the e2e credentials already use — the committed fixture carries
no secret). `bin/harness cart-seed` makes the state true:

- the customer account is the fixture's own (`customer` role, password
  reset to the env file's when the two disagree, created when missing) —
  idempotent, because the seed runs before every capture, not once;
- the cart is the persistent-cart user meta `_woocommerce_persistent_cart_<blog_id>`
  written in the shape WooCommerce's own `persistent_cart_update()` writes,
  which the cart-session loader merges for a logged-in customer whose
  session cart is empty — every fresh capture context. Item `data_hash`es
  are computed against the live product at seed time, so a product that
  changed under the fixture is dropped by the loader, not rendered stale;
- SKUs resolve against the live catalog: a missing or unpurchasable
  product is a line and a skipped item, never a silent empty capture.

It is a **state command**, not a report: exit 0 when seeded, exit 1 with a
sentence when not (`no .config/cart-fixture.json`, `WooCommerce is not
active on this site`, `no WP_CART_PASSWORD…`), and every skip says
`nothing was changed`. A caller that cannot know whether the cart exists
cannot say what its captures are looking at.

The capture session is **minted, not logged in**. The seed's last line is
the site's own `logged_in` auth cookie (`wp_generate_auth_cookie()` with a
short TTL), signed for the fixture customer. A login form is a human's
path and the antispam plugins guard it — a honeypot, a JS-incremented
timeout field — so a headless capture that fills the form in a second is
a spammer by the form's own definition (verified live: the antispam
marked the fixture's form login, and the login limiter counted the
attempts). `visual` and `perf` seed first whenever the fixture file
exists, then carry the minted cookie: the visual tool presents it as a
browser cookie in every capture context, the weight tool passes it as
`--session-cookie=` on every fetch. A seed that cannot run is a sentence
and a **guest capture**, never a stop — the report never fails, and the
output names which session the rows carry either way. No hook runs the
seed: a site mutation belongs to a command a person or a capture flow
asks for, never to a commit.

## Consequences

- The cart and checkout routes are capturable: the pair judges the
  document the template produces with a shopper's cart in it, and the
  weight rows measure the checkout document instead of its redirect.
- The fixture is data, not code: a store answers which SKUs make an
  honest cart by writing the file; the harness answers what "seeded"
  means by owning the account and the meta it writes.
- The capture session is deterministic and plugin-independent: no login
  form shape to break, no antispam filter to trip, no failed attempts
  feeding the login limiters — the site signs its own fixture's session.
- The seed runs against the WordPress above the project — the fixture
  means what the page list means only when that WordPress is the store
  the list points at (the project's dev checkout, `rollout.toml
  [checkouts]`); anywhere else the captures run as a guest and say so.
- Determinism is preserved: baseline and current both run seeded or both
  run guest, and the fallback is named in the output either way.
