"""Tests for the sync engine against the real templates.

The contract under test is non-destruction: the generator may rewrite what it
owns and must leave everything else exactly as it found it.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness.project import Project
from harness.render import BLOCK_END, BLOCK_START
from harness.sync import (
    CREATED,
    MANIFEST_REL,
    UNCHANGED,
    UPDATED,
    SyncError,
    _resolve_within,
    _template_text,
    sha256,
    sync_project,
)

COMPOSER = """{
\t"name": "quentin-ld/updatronix",
\t"require": {
\t\t"php": ">=8.1"
\t},
\t"scripts": {
\t\t"lint:wpcs": "vendor/bin/phpcs --standard=.config/phpcs.xml",
\t\t"test": "phpunit --configuration=.config/phpunit.xml.dist"
\t}
}
"""

PACKAGE = """{
  "name": "updatronix",
  "scripts": {
    "build": "wp-scripts build"
  }
}
"""

AGENTS = """# Updatronix — Agent Instructions

## Communication

Hand-written prose that must survive every sync.

## Hard Rules

- Never bump the version without authorization.
"""


class SyncFixture(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        project_root = self.root / "wp-content/plugins/updatronix"
        project_root.mkdir(parents=True)
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        (project_root / "updatronix.php").write_text(
            "<?php\n/**\n * Plugin Name: Updatronix\n * Requires PHP: 8.1\n"
            " * Requires at least: 6.2\n * Text Domain: updatronix\n */\n"
            "define( 'UPDATRONIX_VERSION', '1.0.3' );\n",
            encoding="utf-8",
        )
        (project_root / "composer.json").write_text(COMPOSER, encoding="utf-8")
        (project_root / "package.json").write_text(PACKAGE, encoding="utf-8")
        (project_root / "AGENTS.md").write_text(AGENTS, encoding="utf-8")
        self.project_root = project_root
        self.project = Project.load(project_root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def read(self, relative: str) -> str:
        return (self.project_root / relative).read_text(encoding="utf-8")


class FirstSyncTest(SyncFixture):
    def test_creates_the_runtime_and_makes_it_executable(self) -> None:
        sync_project(self.project)
        runtime = self.project_root / "bin/harness"
        self.assertTrue(runtime.is_file())
        self.assertTrue(runtime.stat().st_mode & 0o111, "bin/harness must be executable")
        self.assertIn("PROJECT_SLUG=\"updatronix\"", self.read("bin/harness"))

    def test_creates_the_hooks(self) -> None:
        sync_project(self.project)
        for hook in ("pre-commit", "pre-push", "pre-release"):
            path = self.project_root / ".githooks" / hook
            self.assertTrue(path.is_file(), hook)
            self.assertTrue(path.stat().st_mode & 0o111, f"{hook} must be executable")

    def test_writes_a_manifest(self) -> None:
        result = sync_project(self.project)
        manifest = json.loads((self.project_root / MANIFEST_REL).read_text("utf-8"))
        self.assertEqual(manifest["slug"], "updatronix")
        self.assertEqual(manifest["kind"], "plugin")
        self.assertIn("bin/harness", manifest["files"])
        self.assertTrue(result.manifest_path)

    def test_block_is_appended_and_the_hand_written_text_survives(self) -> None:
        sync_project(self.project)
        agents = self.read("AGENTS.md")
        self.assertIn("Hand-written prose that must survive every sync.", agents)
        self.assertIn("Never bump the version without authorization.", agents)
        self.assertIn(BLOCK_START, agents)
        self.assertIn(BLOCK_END, agents)
        self.assertLess(agents.index("Hard Rules"), agents.index(BLOCK_START))

    def test_composer_scripts_merge_without_touching_existing_ones(self) -> None:
        sync_project(self.project)
        composer = json.loads(self.read("composer.json"))
        self.assertEqual(
            composer["scripts"]["test"],
            "phpunit --configuration=.config/phpunit.xml.dist",
        )
        self.assertIn("lint:wpcs", composer["scripts"])
        self.assertEqual(composer["scripts"]["harness"], "bash bin/harness")
        self.assertEqual(composer["require"]["php"], ">=8.1")

    def test_composer_keeps_tab_indentation(self) -> None:
        sync_project(self.project)
        self.assertIn('\n\t"name"', self.read("composer.json"))

    def test_package_json_is_merged_independently(self) -> None:
        sync_project(self.project)
        package = json.loads(self.read("package.json"))
        self.assertEqual(package["scripts"]["build"], "wp-scripts build")

    def test_deterministic_output_has_no_timestamp(self) -> None:
        sync_project(self.project)
        manifest = (self.project_root / MANIFEST_REL).read_text("utf-8")
        self.assertNotIn("generated_at", manifest)
        self.assertNotIn("2026", manifest)


class IdempotenceTest(SyncFixture):
    def test_second_sync_changes_nothing(self) -> None:
        sync_project(self.project)
        before = {
            path.relative_to(self.project_root): sha256(path.read_bytes())
            for path in self.project_root.rglob("*")
            if path.is_file()
        }
        result = sync_project(self.project)
        after = {
            path.relative_to(self.project_root): sha256(path.read_bytes())
            for path in self.project_root.rglob("*")
            if path.is_file()
        }
        self.assertEqual(before, after)
        self.assertEqual(result.changed, [])
        self.assertTrue(all(action.status == UNCHANGED for action in result.actions))


class NonDestructionTest(SyncFixture):
    def test_owned_files_are_regenerated_when_hand_edited(self) -> None:
        sync_project(self.project)
        runtime = self.project_root / "bin/harness"
        runtime.write_text("#!/bin/sh\necho sabotage\n", encoding="utf-8")
        result = sync_project(self.project)
        self.assertIn("PROJECT_SLUG=\"updatronix\"", runtime.read_text("utf-8"))
        action = next(a for a in result.actions if a.dest == "bin/harness")
        self.assertEqual(action.status, UPDATED)
        self.assertIn("hand-edited", action.detail)

    def test_a_pristine_file_is_not_reported_as_hand_edited(self) -> None:
        # When only the template changed, nobody needs to be asked anything.
        sync_project(self.project)
        real = _template_text

        def patched(source):
            text = real(source)
            if source.dest == "bin/harness":
                return text.replace("HARNESS_VERSION=", "HARNESS_TEMPLATE_REVISED=")
            return text

        with mock.patch("harness.sync._template_text", patched):
            result = sync_project(self.project)

        action = next(a for a in result.actions if a.dest == "bin/harness")
        self.assertEqual(action.status, UPDATED)
        self.assertEqual(action.detail, "")

    def test_block_edit_outside_the_markers_is_never_reverted(self) -> None:
        sync_project(self.project)
        agents = self.project_root / "AGENTS.md"
        agents.write_text(
            agents.read_text("utf-8") + "\n## New hand-written section\n\ntext\n",
            encoding="utf-8",
        )
        sync_project(self.project)
        self.assertIn("## New hand-written section", agents.read_text("utf-8"))

    def test_hand_edit_inside_the_block_is_reverted(self) -> None:
        sync_project(self.project)
        agents = self.project_root / "AGENTS.md"
        text = agents.read_text("utf-8")
        agents.write_text(
            text.replace(BLOCK_START, f"{BLOCK_START}\nrogue line"), encoding="utf-8"
        )
        sync_project(self.project)
        self.assertNotIn("rogue line", agents.read_text("utf-8"))

    def test_composer_keys_outside_the_patch_are_never_touched(self) -> None:
        sync_project(self.project)
        composer = self.project_root / "composer.json"
        data = json.loads(composer.read_text("utf-8"))
        data["scripts"]["team:custom"] = "echo mine"
        composer.write_text(json.dumps(data, indent="\t") + "\n", encoding="utf-8")
        sync_project(self.project)
        self.assertEqual(
            json.loads(composer.read_text("utf-8"))["scripts"]["team:custom"],
            "echo mine",
        )


class SafetyTest(SyncFixture):
    def test_never_writes_outside_the_project(self) -> None:
        with self.assertRaises(SyncError):
            _resolve_within(self.project_root, "../escaped.txt")

    def test_allows_the_root_itself(self) -> None:
        self.assertEqual(_resolve_within(self.project_root, "."), self.project_root)

    def test_check_mode_writes_nothing(self) -> None:
        before = sorted(p.name for p in self.project_root.rglob("*"))
        sync_project(self.project, apply=False)
        after = sorted(p.name for p in self.project_root.rglob("*"))
        self.assertEqual(before, after)
        self.assertFalse((self.project_root / MANIFEST_REL).exists())

    def test_unknown_token_in_a_template_is_reported_not_ignored(self) -> None:
        # Guards the real risk: a template that references a fact nobody
        # provides would otherwise render a hole into every project.
        from harness import render

        with self.assertRaises(render.RenderError):
            render.render_tokens("{{PROJECT_DOES_NOT_EXIST}}", self.project.facts("0"))


class ClassifyStatusTest(SyncFixture):
    def test_first_sync_reports_created_for_new_owned_files(self) -> None:
        result = sync_project(self.project, apply=False)
        statuses = {action.dest: action.status for action in result.actions}
        self.assertEqual(statuses["bin/harness"], CREATED)
        self.assertEqual(statuses[".githooks/pre-commit"], CREATED)

    def test_first_sync_updates_a_pre_existing_hand_written_file(self) -> None:
        # AGENTS.md already exists in every real project, so the honest status
        # is "updated", not "created". Saying "created" would hide the fact
        # that we are modifying someone else's file.
        result = sync_project(self.project, apply=False)
        statuses = {action.dest: action.status for action in result.actions}
        self.assertEqual(statuses["AGENTS.md"], UPDATED)

    def test_no_source_reports_an_error(self) -> None:
        result = sync_project(self.project, apply=False)
        self.assertEqual([str(a) for a in result.problems], [])


if __name__ == "__main__":
    unittest.main()
