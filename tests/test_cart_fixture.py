"""The cart fixture: the seeded shopper the capture gates need.

The cart and checkout routes answer an empty-cart shell to a sessionless
request -- the project's own page list says so in a comment -- so a visual
pair or a weight report taken against them judges a document the template
never produced. The fixture is the state that fixes it: a dedicated
customer account, a deterministic cart, seeded from a project-owned file
before every capture. What this module holds:

- the seed writes the persistent-cart user meta WooCommerce itself writes,
  and its password stays in the gitignored env file the e2e credentials
  already use, never in the committed fixture;
- the capture session is minted, not logged in: the seed's last line is
  the site's own `logged_in` auth cookie, because a login form is a
  human's path and the antispam plugins guard it (a honeypot, a
  JS-incremented timeout field -- a headless capture that fills the form in
  a second is a spammer by the form's own definition);
- the seed is a state command (0 seeded, 1 with a sentence), and the two
  capture commands seed first when the fixture file exists, so nobody
  captures an empty cart by forgetting to seed one;
- no hook may run the seed: a site mutation belongs to a command a person
  or a capture flow asks for, never to a commit;
- the two capture tools carry the minted cookie (env for the browser,
  `--session-cookie=` for the fetcher) and fall back to a guest with a
  sentence -- never a stop -- when the fixture is absent.
"""

from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

from harness.render import render_tokens
from harness.sources import SOURCES

REPO = Path(__file__).resolve().parent.parent
SOURCES_DIR = REPO / "sources"
RUNTIME = SOURCES_DIR / "common/runtime/bin__harness"
SEED = SOURCES_DIR / "common/runtime/bin__cart-seed.php"
VISUAL = SOURCES_DIR / "common/runtime/bin__visual-check.mjs"
WEIGHT = SOURCES_DIR / "common/runtime/bin__check-page-weight.php"

FIXTURE_FILE = ".config/cart-fixture.json"
PASSWORD_KEY = "WP_CART_PASSWORD"


def source_by_dest(dest: str) -> Path:
    for entry in SOURCES:
        if entry.dest == dest:
            assert entry.src is not None
            return SOURCES_DIR / entry.src
    raise AssertionError(f"no source file for dest {dest}")


class CartSeedShapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = render_tokens(
            SEED.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "test"},
        )
        cls.runtime = RUNTIME.read_text(encoding="utf-8")

    def test_the_fixture_is_a_project_owned_file_the_seed_names(self) -> None:
        self.assertIn(FIXTURE_FILE, self.text)
        self.assertIn('"customer"', self.text)
        self.assertIn('"sku"', self.text)

    def test_the_password_lives_in_the_env_file_not_the_fixture(self) -> None:
        # The committed fixture carries no secret: the password is read from
        # the same gitignored env file the e2e credentials use, and its
        # absence is a sentence, not a guess.
        self.assertIn(PASSWORD_KEY, self.text)
        self.assertIn(".config/wp-tests.env", self.text)
        self.assertIn("no WP_CART_PASSWORD", self.text)

    def test_the_seed_writes_the_meta_woocommerce_itself_writes(self) -> None:
        self.assertIn("_woocommerce_persistent_cart_", self.text)
        self.assertIn("wc_get_cart_item_data_hash", self.text)
        # The loader drops an item whose hash no longer matches the live
        # product, so the hash is computed against the product at seed time.
        self.assertIn("data_hash", self.text)
        # A cart item carries its own key the way add_to_cart() stores it:
        # the store's own integrations read it (polylang-wc's cart-language
        # persistence does `$item['key']`, and a PHP warning mid-boot breaks
        # the block cart's hydration).
        self.assertIn("'key'", self.text)

    def test_the_seed_clears_the_stored_session(self) -> None:
        # A logged-in customer's WooCommerce session survives capture
        # contexts (keyed by user id, not cookie), and a session cart that
        # is not null SHADOWS the persistent cart in the loader's merge --
        # so a changed fixture would keep rendering the previous run's cart.
        self.assertIn("delete_session", self.text)
        self.assertIn("SHADOWS", self.text)

    def test_the_seed_mints_the_capture_session_not_a_login(self) -> None:
        # A login form is a human's path and the antispam plugins guard it;
        # the capture session is the site's own signed cookie.
        self.assertIn("wp_generate_auth_cookie", self.text)
        self.assertIn("auth-cookie", self.text)
        self.assertIn("wordpress_logged_in_", self.text)
        self.assertNotIn("wp-login.php", self.text)

    def test_the_seed_is_a_state_command_not_a_report(self) -> None:
        self.assertIn("Exit: 0 when the fixture is seeded", self.text)
        self.assertIn("exit( 1 )", self.text)
        self.assertIn("nothing was changed", self.text)

    def test_the_seed_skips_honestly_without_woocommerce(self) -> None:
        self.assertIn("WooCommerce is not active on this site", self.text)

    def test_the_seed_command_dispatches_and_stays_out_of_the_hooks(self) -> None:
        self.assertIn("cmd_cart_seed() {", self.runtime)
        self.assertIn("\tcart-seed) cmd_cart_seed \"$@\" ;;", self.runtime)
        self.assertIn("bin/harness cart-seed", self.runtime)
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            self.assertNotIn("cart-seed", body, f"{hook} must not seed a cart")


class CartSeedSyntaxTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which("php"), "php is not on this machine")
    def test_the_seed_parses(self) -> None:
        result = subprocess.run(
            ["php", "-l", str(SEED)], capture_output=True, text=True, check=False
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("No syntax errors", result.stdout)


class CaptureSessionTest(unittest.TestCase):
    """The visual and weight tools carry the minted session or say so."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.visual = render_tokens(
            VISUAL.read_text(encoding="utf-8"), {"HARNESS_VERSION": "0.0.0"}
        )
        cls.weight = render_tokens(
            WEIGHT.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "test"},
        )
        cls.runtime = RUNTIME.read_text(encoding="utf-8")

    def test_visual_carries_the_cookie_as_a_browser_cookie(self) -> None:
        self.assertIn("HARNESS_WP_AUTH_COOKIE", self.visual)
        self.assertIn("addCookies", self.visual)
        self.assertIn("as the cart-fixture customer", self.visual)
        # No login form: the antispam-guarded human path is not the fixture's.
        self.assertNotIn("wp-login.php", self.visual)
        self.assertNotIn("#user_login", self.visual)

    def test_weight_carries_the_cookie_as_a_fetch_cookie(self) -> None:
        self.assertIn("--session-cookie=", self.weight)
        self.assertIn("CURLOPT_COOKIE", self.weight)
        self.assertIn("as the cart-fixture customer", self.weight)
        self.assertNotIn("wp-login.php", self.weight)
        # The cookie crosses as an argument; a named option is not a page
        # to weigh, so the URL collection skips it or the report shrinks
        # to the cookie itself.
        self.assertIn("are not pages to weigh", self.weight)

    def test_the_two_capture_commands_seed_and_pass_the_session(self) -> None:
        self.assertIn("cart-seed: auth-cookie", self.runtime)
        for command in ("cmd_visual() {", "cmd_perf() {"):
            start = self.runtime.index(command)
            end = self.runtime.index("\n}\n", start)
            body = self.runtime[start:end]
            self.assertIn("_cart_seed_session", body, command)
            self.assertIn("run as a guest", body, command)
        # The session crosses to the browser tool as a defined-and-exported
        # env var (the outer process owns `visual`), and to the fetch tool as
        # an argument -- the one env the container does not carry.
        self.assertIn(
            'HARNESS_WP_AUTH_COOKIE="$_CART_SESSION"', self.runtime
        )
        self.assertIn("--session-cookie=\"$_CART_SESSION\"", self.runtime)

    def test_the_seed_output_is_shown_even_when_the_cookie_is_not_taken(self) -> None:
        # A seed that failed or did not mint must not be silent: its report
        # is printed before the guest sentence.
        self.assertIn('printf \'%s\\n\' "$seed_out"', self.runtime)


class CartSeedRegistrationTest(unittest.TestCase):
    def test_the_seed_is_a_synced_runtime_file(self) -> None:
        path = source_by_dest("bin/cart-seed.php")
        self.assertTrue(path.is_file(), f"{path} must exist to be registered")
