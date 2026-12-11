"""Command line tests.

The CLI is the only interface the owner and the agent actually use, and it is
where two separate `--site` flags once collided in the same argparse namespace,
storing a boolean where every command expected a path. The parser is
exercised here so that class of bug fails a test instead of a command.
"""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from harness.cli import build_parser, main
from harness.project import Project
from harness.registry import Replica
from harness.rollout import Rollout

REPO = Path(__file__).resolve().parent.parent

PLUGIN_MAIN = """<?php
/**
 * Plugin Name: Fixture
 * Requires PHP: 8.1
 * Text Domain: fixture
 */
"""


class CliFixture(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        (self.site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        (self.site / ".ddev").mkdir()
        (self.site / ".ddev/config.yaml").write_text(
            "name: fixture-site\ntype: wordpress\n", encoding="utf-8"
        )

    def add_project(self, slug: str = "fixture") -> Path:
        root = self.site / "wp-content/plugins" / slug
        root.mkdir(parents=True)
        # The registry deliberately only adopts git repositories: a directory
        # in wp-content is not a project until it has a history to protect.
        (root / ".git").mkdir()
        (root / f"{slug}.php").write_text(PLUGIN_MAIN, encoding="utf-8")
        return root

    def add_theme(self, slug: str = "fixture-theme") -> Path:
        root = self.site / "wp-content/themes" / slug
        root.mkdir(parents=True)
        (root / ".git").mkdir()
        (root / "style.css").write_text(
            "/*\nTheme Name: Fixture\nText Domain: fixture\n*/\n", encoding="utf-8"
        )
        return root

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--site", str(self.site), *argv])
        return code, out.getvalue(), err.getvalue()


class ParserTest(unittest.TestCase):
    def test_global_site_flag_is_a_path(self) -> None:
        args = build_parser().parse_args(["--site", "/tmp/x", "projects"])
        self.assertEqual(args.site, "/tmp/x")

    def test_sync_site_flag_does_not_shadow_the_path(self) -> None:
        # The regression this file exists for.
        args = build_parser().parse_args(
            ["--site", "/tmp/x", "sync", "--site"]
        )
        self.assertEqual(args.site, "/tmp/x")
        self.assertIs(args.include_site, True)

    def test_site_only_is_its_own_attribute(self) -> None:
        args = build_parser().parse_args(["--site", "/tmp/x", "sync", "--site-only"])
        self.assertEqual(args.site, "/tmp/x")
        self.assertIs(args.site_only, True)
        self.assertIs(args.include_site, False)


class ProjectsCommandTest(CliFixture):
    def test_lists_detected_projects(self) -> None:
        self.add_project("updatronix")
        code, out, _ = self.run_cli("projects")
        self.assertEqual(code, 0)
        self.assertIn("updatronix", out)

    def test_json_output_is_parseable(self) -> None:
        self.add_project()
        _, out, _ = self.run_cli("projects", "--json")
        data = json.loads(out)
        self.assertEqual(data[0]["slug"], "fixture")
        self.assertEqual(data[0]["kind"], "plugin")


class SyncCommandTest(CliFixture):
    def test_sync_writes_the_project(self) -> None:
        root = self.add_project()
        code, out, _ = self.run_cli("sync")
        self.assertEqual(code, 0)
        self.assertTrue((root / "bin/harness").is_file())
        self.assertIn("bin/harness", out)

    def test_sync_includes_the_site_control_plane_by_default(self) -> None:
        self.add_project()
        self.run_cli("sync")
        self.assertTrue((self.site / ".agents/skills/fleet/SKILL.md").is_file())
        self.assertTrue((self.site / "AGENTS.md").is_file())

    def test_check_reports_drift_and_writes_nothing(self) -> None:
        self.add_project()
        code, out, err = self.run_cli("sync", "--check")
        self.assertEqual(code, 1)
        self.assertIn("out of date", err)
        self.assertFalse((self.site / ".agents/skills/fleet/SKILL.md").exists())

    def test_check_returns_clean_after_sync(self) -> None:
        self.add_project()
        self.run_cli("sync")
        code, out, _ = self.run_cli("sync", "--check")
        self.assertEqual(code, 0)
        self.assertIn("in sync", out)

    def test_site_only_skips_projects(self) -> None:
        root = self.add_project()
        code, _, _ = self.run_cli("sync", "--site-only")
        self.assertEqual(code, 0)
        self.assertTrue((self.site / ".agents/skills/fleet/SKILL.md").is_file())
        self.assertFalse((root / "bin/harness").exists())

    def test_project_restriction_skips_the_site(self) -> None:
        root = self.add_project("chosen")
        self.add_project("other")
        self.run_cli("sync", "--project", "chosen")
        self.assertTrue((root / "bin/harness").is_file())
        self.assertFalse((self.site / ".agents/skills/fleet/SKILL.md").exists())

    def test_unknown_project_exits_with_an_error(self) -> None:
        self.add_project()
        with self.assertRaises(SystemExit):
            self.run_cli("sync", "--project", "nope")

    def test_only_restricts_the_destination(self) -> None:
        root = self.add_project()
        self.run_cli("sync", "--project", "fixture", "--only", "bin/harness")
        self.assertTrue((root / "bin/harness").is_file())
        self.assertFalse((root / "AGENTS.md").exists())


class NamedCheckoutTest(CliFixture):
    """`--project` reaches the declared checkout, not the site-root copy.

    The defect this closes was a scoped sync that reported on the site-root
    fixture while the hook that mattered was copied by hand into the checkout
    the owner actually pushes.
    """

    def add_checkout(self, slug: str) -> Path:
        checkout = self.site / "elsewhere" / slug
        checkout.mkdir(parents=True)
        (checkout / ".git").mkdir()
        (checkout / f"{slug}.php").write_text(PLUGIN_MAIN, encoding="utf-8")
        return checkout

    def rollout(self, slug: str, checkout: Path) -> Rollout:
        return Rollout(
            current=9,
            stages={2: (slug,)},
            checkouts={slug: checkout},
        )

    def test_named_project_writes_to_the_declared_checkout(self) -> None:
        fixture = self.add_project("chosen")
        checkout = self.add_checkout("chosen")
        with mock.patch(
            "harness.cli.load_rollout", return_value=self.rollout("chosen", checkout)
        ):
            code, _, _ = self.run_cli(
                "sync", "--project", "chosen", "--only", "bin/harness"
            )
        self.assertEqual(code, 0)
        self.assertTrue((checkout / "bin/harness").is_file())
        self.assertFalse((fixture / "bin/harness").exists())

    def test_a_bare_sync_keeps_the_site_root_checkout(self) -> None:
        fixture = self.add_project("chosen")
        checkout = self.add_checkout("chosen")
        with mock.patch(
            "harness.cli.load_rollout", return_value=self.rollout("chosen", checkout)
        ):
            code, _, _ = self.run_cli("sync", "--only", "bin/harness")
        self.assertEqual(code, 0)
        self.assertTrue((fixture / "bin/harness").is_file())
        self.assertFalse((checkout / "bin/harness").exists())

    def test_a_missing_declared_checkout_fails_loudly(self) -> None:
        self.add_project("chosen")
        missing = self.site / "elsewhere" / "chosen"
        with mock.patch(
            "harness.cli.load_rollout", return_value=self.rollout("chosen", missing)
        ):
            code, _, err = self.run_cli("sync", "--project", "chosen", "--check")
        self.assertEqual(code, 2)
        self.assertIn("declared checkout", err)
        self.assertIn("chosen", err)

    def test_doctor_names_the_declared_checkout_and_the_site_copy(self) -> None:
        # The report used to inspect the site-root copy for a project developed
        # elsewhere, so its findings belonged to a checkout nobody was editing.
        copy = self.add_project("chosen")
        checkout = self.add_checkout("chosen")
        with mock.patch(
            "harness.cli.load_rollout", return_value=self.rollout("chosen", checkout)
        ):
            code, out, _ = self.run_cli("doctor", "--project", "chosen")
        self.assertEqual(code, 0)
        self.assertIn(f"chosen authoritative: {checkout}", out)
        self.assertIn(f"chosen: replicated at {copy}", out)
        self.assertIn(f"authoritative checkout is `{checkout}`", out)


class SiteControlPlaneTest(CliFixture):
    def render(self, relative: str) -> str:
        return (self.site / relative).read_text(encoding="utf-8")

    def test_agents_md_names_every_project(self) -> None:
        self.add_project("updatronix")
        self.add_project("zenpress")
        self.run_cli("sync", "--site-only")
        agents = self.render("AGENTS.md")
        self.assertIn("updatronix", agents)
        self.assertIn("zenpress", agents)

    def test_agents_md_states_the_project_count(self) -> None:
        self.add_project()
        self.run_cli("sync", "--site-only")
        self.assertIn("**1 git repositories**", self.render("AGENTS.md"))

    def test_agents_md_resolves_the_site_url(self) -> None:
        self.add_project()
        self.run_cli("sync", "--site-only")
        self.assertIn("https://fixture-site.ddev.site", self.render("AGENTS.md"))

    def test_fleet_skill_is_loadable_shape(self) -> None:
        self.add_project()
        self.run_cli("sync", "--site-only")
        lines = self.render(".agents/skills/fleet/SKILL.md").splitlines()
        self.assertEqual(lines[0], "---")
        self.assertEqual(lines[1], "name: fleet")
        self.assertTrue(lines[2].startswith("description: "))
        self.assertEqual(lines[3], "---")

    def test_no_unrendered_tokens_anywhere(self) -> None:
        self.add_project()
        self.run_cli("sync", "--site-only")
        for relative in (
            "AGENTS.md",
            ".agents/skills/fleet/SKILL.md",
            ".agents/skills/harness/SKILL.md",
        ):
            with self.subTest(relative=relative):
                self.assertNotIn("{{", self.render(relative))

    def test_site_sync_is_idempotent(self) -> None:
        self.add_project()
        self.run_cli("sync", "--site-only")
        first = self.render("AGENTS.md")
        code, out, _ = self.run_cli("sync", "--site-only")
        self.assertEqual(code, 0)
        self.assertEqual(self.render("AGENTS.md"), first)
        self.assertIn("0 file(s) written", out)

    def test_hand_written_site_agents_md_survives(self) -> None:
        self.add_project()
        agents = self.site / "AGENTS.md"
        agents.write_text("# Notes I wrote myself\n\nKeep this.\n", encoding="utf-8")
        self.run_cli("sync", "--site-only")
        text = agents.read_text(encoding="utf-8")
        self.assertIn("Keep this.", text)
        self.assertIn("harness:start", text)


class RolloutGuardTest(CliFixture):
    """The generator refuses to run ahead of `rollout.toml`.

    This is a regression guard: the first full `harness sync` touched all
    thirteen projects because the order was prose in DESIGN.md and nothing
    enforced it.
    """

    def defer(self, slug: str) -> None:
        patch = mock.patch(
            "harness.cli.load_rollout",
            return_value=Rollout(current=2, stages={2: (), 3: (slug,)}),
        )
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_deferred_project_is_skipped(self) -> None:
        root = self.add_project("deferred-one")
        self.add_project("free-one")
        self.defer("deferred-one")
        code, _, err = self.run_cli("sync")
        self.assertEqual(code, 0)
        self.assertFalse((root / "bin/harness").exists())
        self.assertIn("deferring", err)

    def test_an_unscheduled_project_still_syncs(self) -> None:
        root = self.add_project("free-one")
        self.defer("some-other-project")
        self.run_cli("sync")
        self.assertTrue((root / "bin/harness").is_file())

    def test_all_overrides_the_rollout(self) -> None:
        root = self.add_project("deferred-one")
        self.defer("deferred-one")
        code, _, _ = self.run_cli("sync", "--all")
        self.assertEqual(code, 0)
        self.assertTrue((root / "bin/harness").is_file())

    def test_naming_the_project_overrides_the_rollout(self) -> None:
        root = self.add_project("deferred-one")
        self.defer("deferred-one")
        code, _, _ = self.run_cli("sync", "--project", "deferred-one")
        self.assertEqual(code, 0)
        self.assertTrue((root / "bin/harness").is_file())

    def test_check_mode_uses_the_same_filter(self) -> None:
        # Otherwise the pre-commit hook would report deferred projects as stale
        # forever, and the hook would be turned off.
        self.add_project("deferred-one")
        self.defer("deferred-one")
        self.run_cli("sync", "--site-only")  # the site is never deferred
        code, out, _ = self.run_cli("sync", "--check")
        self.assertEqual(code, 0)
        self.assertNotIn("deferred-one", out)

    def test_doctor_does_not_nag_about_deferred_projects(self) -> None:
        self.add_project("deferred-one")
        self.defer("deferred-one")
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn("1 deferred", out)
        self.assertNotIn("deferred-one: never synced", out)


class RetirementGuardTest(CliFixture):
    """ADR 0039 — a retired project is refused and reported, never managed.

    Discovery excludes it, so a bare `sync` neither writes it nor reports it
    as drift; a named run refuses rather than overriding retirement the way it
    overrides the rollout order; and `doctor` carries a retired section that
    says what retirement means instead of letting nine checkouts under the
    site root look like a broken fleet.
    """

    def retire(self, *slugs: str) -> None:
        rollout = Rollout(current=3, stages={3: ()}, retired=tuple(slugs))
        # Two seams, deliberately: the registry reads the rollout for
        # discovery and the CLI reads it for the guard, and a test that
        # patched one would be asserting a world the other contradicts.
        for seam in ("harness.cli.load_rollout", "harness.registry.load_rollout"):
            patch = mock.patch(seam, return_value=rollout)
            patch.start()
            self.addCleanup(patch.stop)

    def test_a_bare_sync_writes_nothing_into_a_retired_checkout(self) -> None:
        gone = self.add_project("gone")
        self.add_project("live")
        self.retire("gone")
        code, _, _ = self.run_cli("sync")
        self.assertEqual(code, 0)
        self.assertFalse((gone / "bin/harness").exists())

    def test_a_bare_check_reports_no_drift_for_a_retired_checkout(self) -> None:
        # `sync --check` is the generator's own pre-commit; a retired project
        # reported there forever would be a finding nobody may fix.
        self.add_project("gone")
        self.retire("gone")
        self.run_cli("sync", "--site-only")  # the site is never retired
        code, out, _ = self.run_cli("sync", "--check")
        self.assertEqual(code, 0)
        self.assertNotIn("gone", out)

    def test_all_does_not_reach_a_retired_slug(self) -> None:
        # `--all` overrides the *order*, not retirement: the escape hatch is
        # for deferrals, and a retired project is not deferred.
        gone = self.add_project("gone")
        self.retire("gone")
        code, _, _ = self.run_cli("sync", "--all")
        self.assertEqual(code, 0)
        self.assertFalse((gone / "bin/harness").exists())

    def test_a_named_sync_refuses_a_retired_slug(self) -> None:
        gone = self.add_project("gone")
        self.retire("gone")
        with self.assertRaises(SystemExit) as caught:
            self.run_cli("sync", "--project", "gone")
        self.assertIn("retired (ADR 0039)", str(caught.exception))
        self.assertIn("[retired]", str(caught.exception))
        self.assertFalse((gone / "bin/harness").exists())

    def test_doctor_refuses_a_named_run_for_a_retired_slug(self) -> None:
        self.add_project("gone")
        self.retire("gone")
        with self.assertRaises(SystemExit) as caught:
            self.run_cli("doctor", "--project", "gone")
        self.assertIn("retired (ADR 0039)", str(caught.exception))

    def test_projects_names_the_retired_fleet(self) -> None:
        self.add_project("live")
        self.retire("gone")
        _, out, _ = self.run_cli("projects")
        self.assertIn("1 project(s)", out)
        self.assertIn("1 retired, not managed (ADR 0039): gone", out)

    def test_doctor_reports_a_retired_section_and_no_findings(self) -> None:
        self.add_project("gone")
        self.add_project("live")
        self.retire("gone")
        self.run_cli("sync")
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn("0 deferred, 1 retired", out)
        self.assertIn("retired (ADR 0039)", out)
        self.assertIn("    gone", out)
        self.assertIn("[retired] in", out)
        # Retired is its own standing, not a finding and not a silence.
        self.assertNotIn("gone: never synced", out)
        self.assertNotIn("gone: ", out.replace("    gone", ""))


class DoctorCommandTest(CliFixture):
    def test_reports_a_missing_control_plane(self) -> None:
        self.add_project()
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn("no fleet control plane", out)

    def test_is_quiet_about_the_control_plane_once_synced(self) -> None:
        self.add_project()
        self.run_cli("sync")
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertNotIn("no fleet control plane", out)

    def test_reports_a_project_never_synced(self) -> None:
        self.add_project()
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn("never synced", out)

    def test_a_plugin_without_tests_is_reported(self) -> None:
        self.add_project()
        self.run_cli("sync")
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn("no tests/ directory", out)

    def test_a_theme_without_tests_is_not_reported(self) -> None:
        # ADR 0009. A theme carries no test layer, so `doctor` saying it is
        # missing something would be wrong ten times over. The check is the
        # generator-side half of the runtime guard.
        self.add_theme()
        self.run_cli("sync")
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertNotIn("no tests/ directory", out)


class ReplicationReportTest(CliFixture):
    """A3 — the report said a copy existed and nothing about what it is.

    Nine replicas were printed on the fleet, and a reader could not tell a stale
    copy from a site awaiting an adoption from a repository the fleet had never
    been told about. The line carries the conclusion now — the project's rollout
    stage, or that the repository is not in the rollout — and this watches it
    against the same `rollout.toml` the rest of the generator reads.
    """

    def doctor_with_a_replica(self, rollout: Rollout) -> str:
        root = self.site / "wp-content/plugins/updatronix"
        if not root.exists():
            # One project, because a second `add_project` on the same site is a
            # directory that is already there, and the point of the last test is
            # the same report under two rollouts.
            self.add_project("updatronix")
            self.run_cli("sync")
        project = Project.load(root)
        replicas = {
            project.root: [
                Replica(
                    path=Path("/elsewhere/updatronix"),
                    remote="git@example.invalid:updatronix.git",
                    commit="0123456",
                )
            ]
        }
        with mock.patch("harness.cli.find_replicas", return_value=replicas), \
                mock.patch("harness.cli.load_rollout", return_value=rollout):
            _, out, _ = self.run_cli("doctor")
        return out

    def test_a_project_in_the_rollout_has_its_stage_named(self) -> None:
        out = self.doctor_with_a_replica(Rollout(current=9, stages={2: ("updatronix",)}))
        self.assertIn("replicated at /elsewhere/updatronix", out)
        self.assertIn("(DIVERGED, 0123456)", out)
        self.assertIn("the generator owns no copy here", out)
        self.assertIn("`updatronix` is stage 2 of the rollout", out)

    def test_a_project_the_rollout_does_not_list_says_so(self) -> None:
        out = self.doctor_with_a_replica(Rollout(current=9, stages={}))
        self.assertIn("replicated at /elsewhere/updatronix", out)
        self.assertIn("is not in the rollout", out)

    def test_the_two_answers_are_the_same_sentence_about_different_facts(self) -> None:
        # Both name the same rule: the generator owns the checkout under the
        # site root and nothing else. A line that only said which stage a
        # project is on would leave out *whether* the copy is the generator's.
        for rollout in (
            Rollout(current=9, stages={2: ("updatronix",)}),
            Rollout(current=9, stages={}),
        ):
            with self.subTest(stages=rollout.stages):
                self.assertIn(
                    "the generator owns no copy here", self.doctor_with_a_replica(rollout)
                )


class SiteRootManifestTest(CliFixture):
    """B2 — the site root's manifest, which no walk reached.

    `load_projects` reads `wp-content/`, so the site root is not a project and
    the per-project manifest check never saw it, while `AGENTS.md` there is the
    first file a session reads. The measured half: a *hand edit* to a site skill
    was already reported, by name — `site root: … is drift`, `sync --check`'s
    pass — so this is not a new class of defect, it is the same question asked
    against the record instead of against the template. These tests fail if the
    manifest reading is removed; the drift one would still pass.
    """

    SKILL = ".agents/skills/fleet/SKILL.md"

    def write_site(self, files: dict, present: dict) -> None:
        manifest = self.site / ".harness/manifest.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"kind": "site", "files": files}), encoding="utf-8")
        for relative, text in present.items():
            path = self.site / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def test_a_site_file_that_is_not_what_the_manifest_records_is_reported(self) -> None:
        self.write_site(
            {self.SKILL: {"class": "owned", "sha256": "0" * 64}},
            {self.SKILL: "# a skill, hand written\n"},
        )
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn("site root: generated-file:", out)
        self.assertIn(self.SKILL, out)

    def test_the_check_is_silent_on_a_site_root_with_no_manifest(self) -> None:
        # A target nobody has synced has nothing to compare, and a check that
        # fires when it cannot read is one that cries wolf.
        (self.site / self.SKILL).parent.mkdir(parents=True)
        (self.site / self.SKILL).write_text("# anything\n", encoding="utf-8")
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertNotIn("generated-file", out)

    def test_a_block_class_entry_is_not_compared(self) -> None:
        # At the site root, `AGENTS.md` is a `block`: the region is the
        # harness's and the rest is the owner's, so comparing the whole file to
        # a hash would report every session that wrote a paragraph.
        self.write_site(
            {"AGENTS.md": {"class": "block", "sha256": "0" * 64}},
            {"AGENTS.md": "# the owner's own notes\n"},
        )
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertNotIn("generated-file", out)

    def test_a_hand_edit_to_a_site_skill_is_reported_by_name(self) -> None:
        # The register's acceptance case, measured: the drift pass catches it
        # first (`sync --check` renders the template and compares), and the
        # manifest pass catches it too, because the file is neither what the
        # template renders nor what the manifest records.
        manifest = self.site / ".harness/manifest.json"
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(json.dumps({"kind": "site", "files": {}}), encoding="utf-8")
        self.run_cli("sync", "--site-only")
        target = self.site / self.SKILL
        self.assertTrue(target.is_file(), "the site sync wrote no skill to edit")
        target.write_text(
            target.read_text(encoding="utf-8") + "\n<!-- a session's own note -->\n",
            encoding="utf-8",
        )
        _, out, _ = self.run_cli("doctor", "--no-replicas")
        self.assertIn(self.SKILL, out)
        # Both readings name it: the drift pass and the manifest pass.
        self.assertIn(f"site root: {self.SKILL} is drift", out)
        self.assertIn("site root: generated-file:", out)


class FleetLintCommandTest(CliFixture):
    """`harness lint` — the step the raise process was missing.

    Step 3 measures every project before a raise; nothing measured after it, so
    two projects carried 167 and 54 PHPStan findings through a pass that
    reported itself finished. The command loops the registry and runs each
    project's own `bin/harness lint`; what matters here is that a broken project
    makes it *fail*, because a fleet command that reports and exits 0 is a
    report, not a gate.
    """

    def add_runtime(self, slug: str, exit_code: int = 0, output: str = "") -> Path:
        root = self.add_project(slug)
        runtime = root / "bin/harness"
        runtime.parent.mkdir(parents=True, exist_ok=True)
        # Records the arguments it was given, so the test can show the command
        # the fleet runs is the project's own `lint` and not something else.
        runtime.write_text(
            "#!/usr/bin/env bash\n"
            'printf "%s\\n" "$*" > "$(dirname "$0")/../.lint-args"\n'
            f'printf "%s\\n" {output!r}\n'
            f"exit {exit_code}\n",
            encoding="utf-8",
        )
        runtime.chmod(0o755)
        return root

    def test_every_project_is_linted_with_its_own_runtime(self) -> None:
        first = self.add_runtime("first")
        second = self.add_runtime("second")
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 0, out)
        for root in (first, second):
            with self.subTest(project=root.name):
                self.assertEqual(
                    (root / ".lint-args").read_text(encoding="utf-8").strip(), "lint"
                )
                self.assertIn(root.name, out)

    def test_a_broken_project_makes_the_fleet_command_fail(self) -> None:
        self.add_runtime("fine")
        self.add_runtime("broken", exit_code=1, output="phpstan: 3 findings")
        code, out, err = self.run_cli("lint")
        self.assertEqual(code, 1)
        self.assertIn("FAIL broken", out)
        # The finding itself, not just the project's name: a fleet command that
        # says "broken" and not what is broken sends the reader to thirteen
        # repositories.
        self.assertIn("phpstan: 3 findings", out)
        self.assertIn("broken", err)

    def test_a_project_that_was_never_synced_is_a_finding(self) -> None:
        self.add_project("unsynced")
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 1)
        self.assertIn("MISS unsynced", out)

    def test_the_command_covers_the_whole_registry(self) -> None:
        # Not the rollout's adopted projects: the projects a raise breaks are
        # the ones nobody is looking at, and those are the deferred ones.
        self.add_runtime("a")
        self.add_runtime("b")
        code, out, _ = self.run_cli("lint")
        self.assertEqual(code, 0, out)
        self.assertIn("2 project(s)", out)
        self.assertIn("a", out)
        self.assertIn("b", out)

    def test_naming_one_project_restricts_the_run(self) -> None:
        chosen = self.add_runtime("chosen")
        self.add_runtime("broken", exit_code=1)
        code, out, _ = self.run_cli("lint", "--project", "chosen")
        self.assertEqual(code, 0, out)
        self.assertIn("1 project(s)", out)
        self.assertTrue((chosen / ".lint-args").is_file())

    def test_an_empty_fleet_is_an_error_not_a_pass(self) -> None:
        # Nothing to lint is not "no findings": it means the command was pointed
        # somewhere wrong, and exiting 0 there is how a raise reports itself
        # complete having run on nothing.
        code, _, err = self.run_cli("lint")
        self.assertEqual(code, 2)
        self.assertIn("no project to lint", err)


class RaiseProcessTest(unittest.TestCase):
    """The raise process names the command each step is performed with.

    Step 5 exists because the last raise had none, and a step with no command
    in it is the step that gets skipped. The document and the CLI are two
    halves of one instruction, so both are read here.
    """

    RAISE_SECTION = REPO / "docs/TOOLCHAIN.md"

    def raise_section(self) -> str:
        text = self.RAISE_SECTION.read_text(encoding="utf-8")
        start = text.index("## Raising the floor")
        end = text.find("\n## ", start + 1)
        return text[start:] if end == -1 else text[start:end]

    def test_the_re_measure_step_exists_and_names_the_fleet_command(self) -> None:
        section = self.raise_section()
        self.assertIn("Re-measure", section)
        self.assertIn("./bin/harness lint", section)

    def test_the_fleet_command_the_step_names_is_the_one_that_exists(self) -> None:
        choices = next(
            action.choices
            for action in build_parser()._subparsers._group_actions  # type: ignore[attr-defined]
            if hasattr(action, "choices")
        )
        self.assertIn("lint", choices)


if __name__ == "__main__":
    unittest.main()
