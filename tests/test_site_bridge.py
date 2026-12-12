"""The site bridge: the abilities file, its shape and its contract.

The bridge is a mu-plugin generated into the site root, so it has no suite of
its own: no project carries it, and the site root has no test layer. What
these tests hold is everything that can break silently:

- the file renders and parses (``php -l`` wherever PHP answers on the host);
- every ability the contract names is registered, with the namespace;
- the write and rollback abilities are **not** public, and the read-only ones
  are -- the exposure is the security model, and a `'public' => true` that
  drifts onto `commit-write` is a finding that cannot wait for an audit;
- nothing in the file calls `wp_kses`, `wp_kses_post` or `wpautop`: the
  contract writes ``post_content`` as an opaque string, and the three calls
  are the corruption the phase-3 lessons measured;
- every permission question goes through ``current_user_can`` with the
  target's id: a global capability on a write ability grants every post.
"""

from __future__ import annotations

import shutil
import subprocess
import unittest
from pathlib import Path

from harness.render import render_tokens

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "sources/site/mu-plugins/harness-bridge.php"

READ_ABILITIES = (
    "harness/get-environment",
    "harness/list-registered-blocks",
    "harness/validate-markup",
    "harness/read-post-structure",
)
WRITE_ABILITIES = (
    "harness/read-post-raw",
    "harness/read-post-markdown",
    "harness/commit-write",
    "harness/create-draft",
    "harness/restore-revision",
)


class SiteBridgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = render_tokens(SOURCE.read_text(encoding="utf-8"), {"HARNESS_VERSION": "0.0.0"})

    def test_it_parses_where_php_answers(self) -> None:
        php = shutil.which("php")
        if php is None:
            self.skipTest("php is not on this machine")
        result = subprocess.run([php, "-l", str(SOURCE)], capture_output=True, text=True, check=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_every_ability_the_contract_names_is_registered(self) -> None:
        for name in READ_ABILITIES + WRITE_ABILITIES:
            self.assertIn(f"'{name}'", self.text, f"{name} is not registered")

    def test_the_exposure_model_holds(self) -> None:
        # Read-only abilities are public (discovery shows them); raw content
        # and every mutation are not (an authenticated client only). The
        # write ability granting itself public exposure is the one mistake
        # this file can make that no runtime would ever report.
        for name in WRITE_ABILITIES:
            start = self.text.index(f"'{name}'")
            marker = self.text.index("'public'", start)
            assignment = self.text[marker : self.text.index("\n", marker)]
            self.assertNotIn("=> true", assignment, f"{name} must not be public")
        for name in READ_ABILITIES:
            start = self.text.index(f"'{name}'")
            marker = self.text.index("'public'", start)
            assignment = self.text[marker : self.text.index("\n", marker)]
            self.assertIn("=> true", assignment, f"{name} must be public")

    def test_the_write_path_touches_no_corrupting_filter(self) -> None:
        for forbidden in ("wp_kses", "wp_kses_post", "wpautop"):
            self.assertNotIn(forbidden, self.text, f"the bridge must never call {forbidden}")

    def test_every_permission_question_names_the_target(self) -> None:
        # `harness_bridge_can` is the one place a permission is decided, and
        # it reads `{read|edit}_post` with the id from the input: the file has
        # no other current_user_can call site to keep in agreement with it.
        self.assertIn('return current_user_can( "{$capability}_post", $post_id );', self.text)
        self.assertEqual(self.text.count("current_user_can"), 1)

    def test_the_write_verifies_exactly_one_revision(self) -> None:
        self.assertIn("harness_bridge_revision_count", self.text)
        self.assertIn("The write created", self.text)

    def test_the_stale_hash_is_refused(self) -> None:
        self.assertIn("harness_bridge_stale_hash", self.text)
        self.assertIn("re-read and re-diff, never force", self.text)

    def test_the_write_is_bounded_by_a_markup_size(self) -> None:
        # A runaway agent must not be able to push megabytes through one
        # ability call: the bound is checked before anything else happens to
        # the payload, and 413 is the honest status for a payload this large.
        self.assertIn("HARNESS_BRIDGE_MAX_MARKUP", self.text)
        self.assertIn("harness_bridge_markup_too_large", self.text)
        self.assertIn("'status' => 413", self.text)

    def test_the_markdown_view_is_the_token_cheap_read(self) -> None:
        # The prose view two research reports asked for: delimiters, attribute
        # JSON and wrapper classes stripped, headings and structure kept, the
        # content hash of the source beside it. Not public -- the body of a
        # draft is content, and content answers to a reader with permission.
        self.assertIn("harness_bridge_to_markdown", self.text)
        self.assertIn("harness_bridge_read_markdown", self.text)
        start = self.text.index("'harness/read-post-markdown'")
        marker = self.text.index("'public'", start)
        assignment = self.text[marker : self.text.index("\n", marker)]
        self.assertIn("=> false", assignment, "the markdown view must not be public")

    def test_the_commit_names_the_rollback_target(self) -> None:
        # WordPress stores each save as a revision of the state that save
        # produced, so the pre-write state is the revision that was newest
        # before it -- the id a rollback needs, returned by the commit that
        # made the write it undoes.
        self.assertIn("'rollback_revision_id' => $rollback_revision_id", self.text)
        self.assertIn("$previous_revisions   = wp_get_post_revisions", self.text)

    def test_creation_is_draft_first(self) -> None:
        # Q8, the grilling's draft-first rule: the agent writes, the person
        # publishes. The default status is draft; publish is the explicit
        # opt-out the journaled migrations pass, and the report names the
        # status so a log read can tell the two apart.
        self.assertIn("harness/create-draft", self.text)
        self.assertIn("'post_status'  => $publish ? 'publish' : 'draft'", self.text)
        self.assertIn("'status'       => $publish ? 'publish' : 'draft'", self.text)

    def test_creation_replay_is_the_post_it_created_never_a_second_one(self) -> None:
        # Creation has no post to hang meta on, so the replay ledger is an
        # option keyed by operation_id: a retried operation returns the
        # post it created, with replayed=true on the report.
        self.assertIn("'harness_bridge_creates'", self.text)
        self.assertIn("$report['replayed'] = true;", self.text)

    def test_the_replay_is_a_no_op(self) -> None:
        self.assertIn("'replayed'   => true", self.text)
        self.assertIn("_harness_bridge_last_operation", self.text)
