"""Tests for the sync engine against the real templates.

The contract under test is non-destruction: the generator may rewrite what it
owns and must leave everything else exactly as it found it.
"""

from __future__ import annotations

import json
import stat
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness.project import Project
from harness.render import BLOCK_END, BLOCK_START
from harness.sources import audit_skills, for_project, SEED, skill_mirrors
from harness.sync import (
    CREATED,
    ERROR,
    _dump_manifest,
    _write,
    MANIFEST_REL,
    UNCHANGED,
    UPDATED,
    SyncError,
    _resolve_within,
    _template_text,
    sha256,
    sync_project,
)

# The generator's own checkout, for assertions about the templates themselves
# rather than about what a project receives.
SOURCES_DIR = Path(__file__).resolve().parent.parent / "sources"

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

# A package.json carrying what the pre-harness toolchain left behind: scripts the
# migration deleted the target of, a dependency that shadows what
# `@wordpress/scripts` ships — and one key the project wrote for itself, which no
# removal may touch.
STALE_PACKAGE = """{
  "name": "updatronix",
  "scripts": {
    "build": "wp-scripts build",
    "lint-js": "eslint --config .config/eslint.js assets/js",
    "zip-theme": "node .config/zip.js",
    "deploy": "bash tools/deploy.sh"
  },
  "devDependencies": {
    "eslint": "^9.0.0",
    "@wordpress/scripts": "^36.0.0"
  }
}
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

    def test_composer_run_commands_are_repointed_at_the_runner(self) -> None:
        # These scripts used to invoke bare `phpunit`, `vendor/bin/phpcs` and
        # `.config/local-wp-cli.sh` directly, none of which resolve outside
        # LocalWP's Site Shell. Routing them through bin/harness is what makes
        # `composer run test` work under DDEV as well.
        sync_project(self.project)
        scripts = json.loads(self.read("composer.json"))["scripts"]
        for key in (
            "test",
            "test:integration",
            "test:coverage",
            "lint:php",
            "lint:wpcs",
            "lint:pcp",
            "make:pot",
            "setup",
        ):
            with self.subTest(key=key):
                self.assertTrue(
                    scripts[key].startswith("bash bin/harness"), scripts[key]
                )

    def test_composer_keys_the_harness_does_not_own_survive(self) -> None:
        # Overriding a declared set is the point; touching anything else is not.
        (self.project_root / "composer.json").write_text(
            COMPOSER.replace(
                '"lint:wpcs":', '"team:custom": "echo mine",\n\t\t"lint:wpcs":'
            ),
            encoding="utf-8",
        )
        self.project = Project.load(self.project_root)
        sync_project(self.project)
        composer = json.loads(self.read("composer.json"))
        self.assertEqual(composer["scripts"]["team:custom"], "echo mine")
        self.assertEqual(composer["name"], "quentin-ld/updatronix")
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


class PackageMergeTest(SyncFixture):
    """The merge class owns declared keys, never the whole file.

    `package.json` is where the fleet carries decisions the templates must not
    undo: a project-only script beside the harness's own, and nested objects
    such as `dependencies` that no template names. The deep merge is the guard
    — it recurses, so those keys survive — and this is its regression test.
    """

    def test_undeclared_keys_survive_a_full_sync(self) -> None:
        package = self.project_root / "package.json"
        data = json.loads(package.read_text(encoding="utf-8"))
        data["scripts"]["lint:tokens"] = "node tools/lint-tokens.js"
        data["scripts"]["deploy"] = "bash tools/deploy.sh"
        data["dependencies"] = {"@wordpress/element": "^8.5.0"}
        package.write_text(json.dumps(data, indent="\t") + "\n", encoding="utf-8")

        sync_project(self.project)

        merged = json.loads(package.read_text(encoding="utf-8"))
        self.assertEqual(merged["scripts"]["lint:tokens"], "node tools/lint-tokens.js")
        self.assertEqual(merged["scripts"]["deploy"], "bash tools/deploy.sh")
        self.assertEqual(merged["dependencies"], {"@wordpress/element": "^8.5.0"})
        # The harness's own declared keys landed beside the project's.
        self.assertEqual(merged["scripts"]["test:js"], "bash bin/harness test:js")
        self.assertIn("@nanonets/graft", merged["devDependencies"])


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


class SeedTest(SyncFixture):
    """`seed`: written once, then the project's, and never drift again.

    The class exists because a generated standard cannot anticipate every
    project's deliberate conventions. Without it a project either edits a file
    that gets overwritten, or lives with a rule it has already decided against.
    """

    RELATIVE = ".config/phpcs-project.xml"

    def action_for(self, result, relative: str = RELATIVE):
        return next(a for a in result.actions if a.dest == relative)

    def test_first_sync_creates_it_and_says_whose_it_is(self) -> None:
        result = sync_project(self.project)
        action = self.action_for(result)
        self.assertEqual(action.klass, SEED)
        self.assertEqual(action.status, CREATED)
        # The handover is announced on the run that performs it, so nobody
        # discovers months later that the file stopped being generated.
        self.assertIn("yours", action.detail)
        self.assertTrue((self.project_root / self.RELATIVE).is_file())

    def test_the_generated_ruleset_includes_it(self) -> None:
        sync_project(self.project)
        self.assertIn(
            '<rule ref="./.config/phpcs-project.xml"/>',
            self.read(".config/phpcs.xml"),
        )

    def test_a_second_sync_leaves_the_project_version_alone(self) -> None:
        sync_project(self.project)
        path = self.project_root / self.RELATIVE
        path.write_text('<ruleset name="ours"/>\n', encoding="utf-8")

        result = sync_project(self.project)

        self.assertEqual(self.action_for(result).status, UNCHANGED)
        self.assertEqual(path.read_text("utf-8"), '<ruleset name="ours"/>\n')

    def test_a_project_that_disagrees_with_the_seed_is_not_drifting(self) -> None:
        # The point of the class. An edited seed is a decision, not drift, so
        # --check has to stay quiet rather than fail a build over a project
        # exercising the escape hatch it was given.
        sync_project(self.project)
        (self.project_root / self.RELATIVE).write_text(
            '<ruleset name="ours"/>\n', encoding="utf-8"
        )

        result = sync_project(self.project, apply=False)

        self.assertEqual(result.problems, [])
        self.assertEqual(result.changed, [])

    def test_deleting_it_re_seeds_it(self) -> None:
        # Absent means "never handed over", so the next sync restores the
        # starting point rather than leaving the ruleset reference dangling.
        sync_project(self.project)
        (self.project_root / self.RELATIVE).unlink()

        result = sync_project(self.project)

        self.assertEqual(self.action_for(result).status, CREATED)
        self.assertTrue((self.project_root / self.RELATIVE).is_file())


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


class ScopedSyncTest(SyncFixture):
    """A scoped sync may write only the destinations it names.

    This is the guard the fleet rollout relies on: a template change to the
    runtime and the pre-push hook is rolled out with
    `only=("bin/harness", ".githooks/pre-push")`, and every project-owned file
    — the `package.json` merge keys, the seeded `.config/phpcs-project.xml`,
    code, tests and readmes — must come out byte-identical. Testing the filter
    here rather than trusting the call site is the point: `only=` is safe only
    while something proves it filters.
    """

    SELECTED = ("bin/harness", ".githooks/pre-push")

    def snapshot(self) -> dict[str, bytes]:
        return {
            path.relative_to(self.project_root).as_posix(): path.read_bytes()
            for path in self.project_root.rglob("*")
            if path.is_file()
        }

    def test_a_scoped_sync_touches_only_the_named_destinations(self) -> None:
        sync_project(self.project)

        # Project-owned content, made deliberately different from the
        # templates so any write would be visible.
        package = self.project_root / "package.json"
        data = json.loads(package.read_text(encoding="utf-8"))
        data["scripts"]["lint:tokens"] = "node tools/lint-tokens.js"
        data["scripts"]["test:all"] = "npm run lint:tokens && npm run test:js"
        data["dependencies"] = {"@wordpress/element": "^8.5.0"}
        package.write_text(json.dumps(data, indent="\t") + "\n", encoding="utf-8")

        project_owned = {
            ".config/phpcs-project.xml": '<ruleset name="project"/>\n',
            "updatronix.php": "<?php\n// project code\n",
            "tests/test-updatronix.php": "<?php\n// project test\n",
            "README.md": "# Updatronix\n\nProject prose.\n",
            "readme.txt": "=== Updatronix ===\n",
        }
        for relative, text in project_owned.items():
            path = self.project_root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

        # Drift exactly the two files the source change regenerates.
        for relative in self.SELECTED:
            (self.project_root / relative).write_text("stale\n", encoding="utf-8")

        before = self.snapshot()
        result = sync_project(self.project, only=list(self.SELECTED))
        after = self.snapshot()

        changed = {name for name in before if before[name] != after.get(name)}
        self.assertLessEqual(changed, {*self.SELECTED, str(MANIFEST_REL)})
        self.assertTrue(set(self.SELECTED) <= changed, changed)
        self.assertEqual({action.dest for action in result.changed}, set(self.SELECTED))

        # The two selected files were regenerated from the current templates.
        self.assertIn(
            'PROJECT_SLUG="updatronix"',
            (self.project_root / "bin/harness").read_text(encoding="utf-8"),
        )
        self.assertIn(
            '"$ROOT/bin/harness" lint:changed',
            (self.project_root / ".githooks/pre-push").read_text(encoding="utf-8"),
        )

        # Everything the owner listed as project-owned is byte-identical.
        merged = json.loads(package.read_text(encoding="utf-8"))
        self.assertEqual(merged["scripts"]["lint:tokens"], "node tools/lint-tokens.js")
        self.assertEqual(
            merged["scripts"]["test:all"], "npm run lint:tokens && npm run test:js"
        )
        self.assertEqual(merged["dependencies"], {"@wordpress/element": "^8.5.0"})
        for relative, text in project_owned.items():
            with self.subTest(relative=relative):
                self.assertEqual(
                    (self.project_root / relative).read_text(encoding="utf-8"), text
                )

        # A filtered run must not prune the manifest: the sources it did not
        # look at are still there, and this is the entry a prune would eat.
        manifest_before = json.loads(before[str(MANIFEST_REL)])
        manifest_after = json.loads(after[str(MANIFEST_REL)])
        self.assertEqual(
            set(manifest_before["files"]), set(manifest_after["files"])
        )
        self.assertIn("package.json", manifest_after["files"])
        self.assertIn("AGENTS.md", manifest_after["files"])

    def test_a_destination_no_source_declares_fails_before_writing(self) -> None:
        # A typo in a rollout must not read as success, and must not leave the
        # destinations that *did* match half-written.
        result = sync_project(
            self.project, only=["bin/harness", ".githooks/pre-pushh"]
        )

        self.assertFalse(result.ok)
        self.assertEqual(
            [(action.dest, action.status) for action in result.problems],
            [(".githooks/pre-pushh", ERROR)],
        )
        self.assertEqual(result.changed, [])
        self.assertFalse((self.project_root / "bin/harness").exists())
        self.assertFalse((self.project_root / MANIFEST_REL).exists())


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


class LineAppendTest(SyncFixture):
    """The `lines` class: append-only, for exclusion lists.

    `.distignore` is the only list the WordPress packaging tools read, and it
    has no comment syntax worth relying on and no structure to merge into. The
    generator may only add what is missing.
    """

    DISTIGNORE = "vendor/\nnode_modules/\n/build/\n\n*.zip\n"

    def setUp(self) -> None:
        super().setUp()
        (self.project_root / ".distignore").write_text(self.DISTIGNORE, encoding="utf-8")
        self.project = Project.load(self.project_root)

    def read(self) -> str:
        return (self.project_root / ".distignore").read_text(encoding="utf-8")

    def test_appends_the_missing_lines(self) -> None:
        sync_project(self.project)
        text = self.read()
        self.assertIn(".harness/", text)
        self.assertIn(".githooks/", text)
        self.assertIn("infection.json5", text)

    def test_never_removes_or_reorders_existing_entries(self) -> None:
        sync_project(self.project)
        text = self.read()
        self.assertTrue(text.startswith(self.DISTIGNORE.rstrip("\n")))
        for entry in ("vendor/", "node_modules/", "/build/", "*.zip"):
            self.assertIn(entry, text)

    def test_is_idempotent(self) -> None:
        sync_project(self.project)
        first = self.read()
        result = sync_project(self.project)
        self.assertEqual(self.read(), first)
        self.assertEqual(result.changed, [])

    def test_a_hand_removed_line_is_re_added(self) -> None:
        sync_project(self.project)
        (self.project_root / ".distignore").write_text(
            self.read().replace(".harness/\n", ""), encoding="utf-8"
        )
        sync_project(self.project)
        self.assertIn(".harness/", self.read())

    def test_an_already_complete_file_is_untouched(self) -> None:
        sync_project(self.project)
        before = self.read()
        result = sync_project(self.project)
        action = next(a for a in result.actions if a.dest == ".distignore")
        self.assertEqual(action.status, UNCHANGED)
        self.assertEqual(self.read(), before)

    def test_the_template_never_anchors_a_line(self) -> None:
        # `wp dist-archive` compiles each line to `zip --exclude '*/<line>'`, so
        # a leading slash survives as `*//build/*` and matches nothing. The two
        # template lines that had one were dead, and the Infection reports they
        # named shipped inside a release with the command reporting success.
        #
        # The template, not the merged file: a project is free to write an
        # anchored line of its own, and the append-only contract means the
        # generator may not rewrite it.
        template = (
            SOURCES_DIR / "common/lines/distignore.txt"
        ).read_text(encoding="utf-8")
        for line in template.splitlines():
            if line and not line.startswith("#"):
                self.assertFalse(
                    line.startswith("/"), f"anchored template line is dead: {line}"
                )

    def test_no_template_entry_names_a_shipped_build_directory(self) -> None:
        # In a zip pattern `*` crosses `/`, so an unanchored `build` compiles to
        # `*/build/*` and matches `assets/build/index.js` as readily as
        # `build/infection.json`. Adding it to stop the mutation reports leaking
        # also stopped the compiled CSS and JS from shipping.
        #
        # `assets/build/` must never appear either: it is the thing that ships.
        template = (
            SOURCES_DIR / "common/lines/distignore.txt"
        ).read_text(encoding="utf-8")
        entries = {
            line.strip()
            for line in template.splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        self.assertNotIn("build", entries)
        self.assertNotIn("build/", entries)
        self.assertNotIn("assets/build", entries)

    def test_the_archive_excludes_the_edge_config_directory(self) -> None:
        # `.config/` was missing from the template for as long as the template
        # has existed, and only updatronix had it, added by hand. Every other
        # project packaged `.config/wp-tests.env` — the integration suite's
        # database credentials — inside its release archive.
        #
        # Found by `bin/harness zip`, which verifies the archive it just built.
        # Nothing else looked: the file was listed in the template's own comment
        # as one of "the harness's own files", and the comment was wrong.
        sync_project(self.project)
        self.assertIn(".config/", self.read())
        self.assertIn(".config\n", self.read())

    def test_the_archive_excludes_every_source_tree(self) -> None:
        # `src/` covers a block built from `inc/<block>/src/`, whose sources
        # would otherwise ship beside the compiled output.
        sync_project(self.project)
        self.assertIn("src/\n", self.read())
        self.assertIn("assets/src/", self.read())

    def test_the_archive_excludes_test_and_end_to_end_artefacts(self) -> None:
        # W19: Playwright writes `test-results/` and `artifacts/` beside the
        # project that ran it, and neither name was in the template. updatronix
        # shipped `test-results/.last-run.json` — a tracked, staged run summary
        # whose own content is `{"status": "passed"}` — inside a release archive
        # while `bin/harness zip` reported "no development files". The two
        # directories reach a release by the same route.
        sync_project(self.project)
        text = self.read()
        for entry in ("test-results/", "test-results", "artifacts/", "artifacts"):
            self.assertIn(f"{entry}\n", text, entry)

    def test_the_archive_excludes_the_stray_files_the_owner_kept(self) -> None:
        # Three tracked files referenced by nothing the theme loads, on the
        # owner's decision: kept in their repositories, kept out of every
        # archive.
        sync_project(self.project)
        text = self.read()
        self.assertIn("generatepress-settings-all-2025-06-12.json\n", text)
        self.assertIn("generatepress-settings-all-2025-11-26.json\n", text)
        self.assertIn("screenshot-min.png\n", text)

    def test_a_project_without_distignore_gets_one(self) -> None:
        # This used to assert the opposite, and the assertion was the bug: the
        # source was gated on the file already existing, so a project that had
        # never had a `.distignore` could never be given one. Every theme was
        # in that state, because the plugins are where the file first appeared,
        # and `.config/zip.js` was gated on the same condition — so themes had
        # neither, and the bespoke zip script they carried instead went stale.
        (self.project_root / ".distignore").unlink()
        project = Project.load(self.project_root)
        result = sync_project(project)

        action = next(a for a in result.actions if a.dest == ".distignore")
        self.assertEqual(action.status, CREATED)
        self.assertTrue((self.project_root / ".distignore").is_file())
        self.assertIn(".harness/", self.read())

    def test_packaging_ships_no_script_of_its_own(self) -> None:
        # `.config/zip.js` stood here: a second exclusion mechanism beside
        # `.distignore`, kept in agreement by hand. `wp dist-archive` reads
        # `.distignore` itself, so there is one mechanism and nothing to keep
        # in agreement.
        self.assertFalse(
            any(s.dest == ".config/zip.js" for s in for_project(self.project))
        )

    def test_appending_keeps_what_the_project_added(self) -> None:
        # Append-only is the contract, and creating must not become an
        # exception to it.
        sync_project(self.project)
        with (self.project_root / ".distignore").open("a", encoding="utf-8") as handle:
            handle.write("something-the-project-added/\n")
        sync_project(self.project)
        self.assertIn("something-the-project-added/", self.read())

    def test_template_comments_never_reach_the_project(self) -> None:
        # The template explains why these lines exist. That explanation belongs
        # in sources/, not appended to somebody's exclusion file.
        sync_project(self.project)
        self.assertNotIn("#", self.read())

    def test_the_template_no_longer_declares_vendor(self) -> None:
        # `vendor/` and `vendor` were right for exactly as long as no project
        # had a runtime dependency: every `require` map in the fleet was
        # `{"php": ">=8.1"}`, so `vendor/` was 176 MB of PHPStan, PHPCS and
        # PHPUnit.
        #
        # A project that requires a package is the opposite case, and the two
        # lines are actively harmful there. `wp dist-archive` appends `/*` to a
        # line naming a directory at the project root, so `vendor` compiles to
        # `*/vendor/*` -- which in a zip pattern matches at any depth -- and the
        # dependency is dropped from the archive with the command reporting
        # success. A theme would update and then fail to load its updater.
        #
        # Removing them loses nothing for the thirteen: the list is append-only,
        # so a project that already carries them keeps them. What replaces them
        # is a decision the runtime makes from the manifest it can read.
        template = (SOURCES_DIR / "common/lines/distignore.txt").read_text(
            encoding="utf-8"
        )
        entries = {
            line.strip()
            for line in template.splitlines()
            if line.strip() and not line.strip().startswith("#")
        }
        self.assertNotIn("vendor", entries)
        self.assertNotIn("vendor/", entries)
        # The removal points at its replacement, so the next reader of this
        # template does not reinstate the line as an obvious omission.
        self.assertIn("_ARCHIVE_NEVER_AT_ROOT", template)
        self.assertIn("_verify_shipped_vendor", template)


class SkillMirrorTest(SyncFixture):
    """The `.agents/skills` -> `.reasonix/skills` transform.

    Reasonix resolves a skill by its folder and reads its frontmatter, so a
    wrong generated file means the agent loads a playbook under the wrong name
    or does not load it at all.
    """

    CANONICAL = (
        "---\n"
        "name: project-skill\n"
        "description: >-\n"
        "  Full dev cycle. Planning tier for clarify and plan; worker tier after\n"
        "  approval. Start every change here.\n"
        "---\n"
        "# Architect\n"
        "\n"
        "Body text that must survive verbatim.\n"
    )

    def add_skill(self, folder: str, text: str) -> Path:
        directory = self.project_root / ".agents/skills" / folder
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "SKILL.md"
        path.write_text(text, encoding="utf-8")
        return path

    def mirrored(self, folder: str) -> str:
        return (
            self.project_root / ".reasonix/skills" / folder / "SKILL.md"
        ).read_text(encoding="utf-8")

    def test_writes_the_mirror(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        self.assertTrue(
            (self.project_root / ".reasonix/skills/project-skill/SKILL.md").is_file()
        )

    def test_folds_the_description_onto_one_line(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        text = self.mirrored("project-skill")
        self.assertIn(
            "description: Full dev cycle. Planning tier for clarify and plan; "
            "worker tier after approval. Start every change here.\n",
            text,
        )
        self.assertNotIn(">-", text)

    def test_preserves_the_body_verbatim(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        self.assertIn("Body text that must survive verbatim.", self.mirrored("project-skill"))

    def test_result_starts_like_a_real_skill(self) -> None:
        # Shape check against the working skills in the owner's other project:
        # ---, name, description, ---, blank, then the body.
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        lines = self.mirrored("project-skill").splitlines()
        self.assertEqual(lines[0], "---")
        self.assertEqual(lines[1], "name: project-skill")
        self.assertTrue(lines[2].startswith("description: "))
        self.assertEqual(lines[3], "---")
        self.assertEqual(lines[4], "")
        self.assertEqual(lines[5], "# Architect")

    def test_folder_name_wins_over_a_disagreeing_frontmatter(self) -> None:
        self.add_skill("project-skill", self.CANONICAL.replace("name: project-skill", "name: not-the-folder"))
        result = sync_project(self.project)
        self.assertFalse(
            (self.project_root / ".reasonix/skills/project-skill/SKILL.md").is_file()
        )
        # By destination, not by "the first mirror action". Fleet skills are
        # mirrored into the same project now, so the first one is `architect`
        # and the assertion would be about a file this test never wrote.
        action = next(
            a
            for a in result.actions
            if a.dest.endswith("project-skill/SKILL.md")
        )
        self.assertEqual(action.status, "error")
        self.assertIn("does not match folder", action.detail)

    def test_a_document_without_frontmatter_is_an_error(self) -> None:
        self.add_skill("broken", "# No frontmatter\n\ntext\n")
        result = sync_project(self.project)
        action = next(a for a in result.actions if a.dest.endswith("broken/SKILL.md"))
        self.assertEqual(action.status, "error")

    def test_manifest_records_the_canonical_source(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        manifest = json.loads((self.project_root / MANIFEST_REL).read_text("utf-8"))
        entry = manifest["files"][".reasonix/skills/project-skill/SKILL.md"]
        self.assertEqual(entry["class"], "mirror")
        self.assertEqual(entry["from"], ".agents/skills/project-skill/SKILL.md")

    def test_is_idempotent(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        first = self.mirrored("project-skill")
        result = sync_project(self.project)
        self.assertEqual(self.mirrored("project-skill"), first)
        self.assertEqual(result.changed, [])

    def test_a_hand_edited_mirror_is_regenerated(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        target = self.project_root / ".reasonix/skills/project-skill/SKILL.md"
        target.write_text("sabotage\n", encoding="utf-8")
        sync_project(self.project)
        self.assertIn("Body text that must survive verbatim.", self.mirrored("project-skill"))

    def test_a_mirror_destination_is_not_synced_twice(self) -> None:
        # A fleet skill's references used to be listed twice — once from the
        # declarations and once from the scan of the disk, which holds the copies
        # sync wrote from them. A doubled action is not just a doubled line in
        # the report: the second pass read the digest the first pass had just
        # recorded and compared it with the file it had not written yet, so every
        # reference came back "hand-edited copy replaced" with nothing touched.
        #
        # Scoped to the mirrors, because one destination being claimed twice is
        # not wrong in itself: `README.md` is seeded when a project has none and
        # has its marked block replaced on every sync, two different jobs on one
        # file. No file should be *mirrored* twice.
        #
        # Twice, because the first sync is what puts the references on disk for
        # the scan to find: the bug is invisible on a project's first sync.
        sync_project(self.project)
        result = sync_project(self.project)
        dests = [a.dest for a in result.actions if a.dest.startswith(".reasonix/")]
        self.assertEqual(len(dests), len(set(dests)))

    def test_a_fleet_skill_reference_is_mirrored_once(self) -> None:
        sync_project(self.project)
        dests = [source.dest for source in skill_mirrors(self.project)]
        self.assertEqual(len(dests), len(set(dests)))
        # The mirror set is exactly what the skill declares, in the same shape:
        # a reference that is mirrored but not declared, or the other way round,
        # is a file one half of the fleet can open and the other cannot.
        references = SOURCES_DIR / "skills" / "writing" / "references"
        declared = sorted(
            path.relative_to(references).as_posix() for path in references.rglob("*.md")
        )
        mirrored = sorted(
            dest.split("/writing/references/", 1)[1]
            for dest in dests
            if "/writing/references/" in dest
        )
        self.assertEqual(mirrored, declared)

    def test_editing_the_canonical_file_propagates(self) -> None:
        self.add_skill("project-skill", self.CANONICAL)
        sync_project(self.project)
        self.add_skill("project-skill", self.CANONICAL + "\nAppended line.\n")
        sync_project(self.project)
        self.assertIn("Appended line.", self.mirrored("project-skill"))

    def test_a_skill_referencing_a_project_fact_gets_it_rendered(self) -> None:
        self.add_skill(
            "project-skill",
            "---\nname: project-skill\ndescription: Text domain is {{PROJECT_TEXT_DOMAIN}}.\n"
            "---\n\nBody.\n",
        )
        sync_project(self.project)
        self.assertIn("description: Text domain is updatronix.", self.mirrored("project-skill"))

    def test_a_project_with_nothing_still_gets_the_fleet_skills(self) -> None:
        # The old behaviour was "no .agents/skills on disk, no .reasonix/".
        # Fleet skills changed that on purpose: they are authored in the
        # generator and must reach an empty project in a single sync.
        sync_project(self.project)
        self.assertTrue(
            (self.project_root / ".reasonix/skills/mutation-testing/SKILL.md").is_file()
        )
        self.assertTrue(
            (self.project_root / ".agents/skills/mutation-testing/SKILL.md").is_file()
        )

    def test_a_fleet_skill_is_identical_to_its_source(self) -> None:
        sync_project(self.project)
        generated = (
            self.project_root / ".reasonix/skills/mutation-testing/SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn("name: mutation-testing", generated)
        self.assertNotIn("{{", generated)


class AuditSkillsTest(SyncFixture):
    def add_skill(self, folder: str, description: str) -> None:
        directory = self.project_root / ".agents/skills" / folder
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "SKILL.md").write_text(
            f"---\nname: {folder}\ndescription: {description}\n---\n\nBody.\n",
            encoding="utf-8",
        )
        self.project = Project.load(self.project_root)

    def test_clean_skills_produce_no_findings(self) -> None:
        self.add_skill("project-skill", "Full dev cycle. Start every change here.")
        self.assertEqual(audit_skills(self.project), [])

    def test_duplicate_descriptions_are_reported(self) -> None:
        self.add_skill("project-skill", "Same sentence for both.")
        self.add_skill("resume", "Same sentence for both.")
        findings = audit_skills(self.project)
        self.assertEqual(len(findings), 2)
        self.assertTrue(all(problem.level == "warn" for _, problem in findings))
        self.assertIn("ambiguous", findings[0][1].message)

    def test_a_missing_skill_directory_is_not_an_error(self) -> None:
        self.assertEqual(audit_skills(self.project), [])


THEME_STYLE = """/*
Theme Name: Fixture
Requires PHP: 7.4
Text Domain: fixture
*/
"""


class PluginThemeSplitSyncTest(unittest.TestCase):
    """What the split means for a project's files (ADR 0009).

    The declarations are checked in `test_sources.py`; this is what a sync puts
    on disk, which is the half that a declaration can get wrong.
    """

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        self.project_root = self.root / "wp-content/themes/fixture"
        self.project_root.mkdir(parents=True)
        (self.project_root / "style.css").write_text(THEME_STYLE, encoding="utf-8")
        (self.project_root / "composer.json").write_text(COMPOSER, encoding="utf-8")
        (self.project_root / "package.json").write_text(PACKAGE, encoding="utf-8")
        self.project = Project.load(self.project_root)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def read(self, relative: str) -> str:
        return (self.project_root / relative).read_text(encoding="utf-8")

    def test_a_synced_theme_receives_no_test_layer_file(self) -> None:
        sync_project(self.project)
        for relative in (
            "tests/bootstrap.php",
            ".config/phpunit.integration.xml.dist",
            "bin/install-wp-tests.sh",
            "infection.json5",
        ):
            with self.subTest(relative=relative):
                self.assertFalse(
                    (self.project_root / relative).exists(),
                    f"a theme must not receive {relative}",
                )

    def test_a_synced_theme_still_receives_the_lint_gates(self) -> None:
        sync_project(self.project)
        for relative in (
            "bin/harness",
            ".config/phpcs.xml",
            ".githooks/pre-commit",
            ".githooks/pre-push",
            ".githooks/pre-release",
        ):
            with self.subTest(relative=relative):
                self.assertTrue((self.project_root / relative).exists())

    def test_the_theme_merge_declares_no_test_key(self) -> None:
        # Asserted on the templates, because a merge only adds or overrides the
        # keys it declares -- a project's own stale `test:js` survives a sync,
        # which is why the migration removes it by hand.
        merge = SOURCES_DIR / "common/merge"
        composer = json.loads(
            (merge / "composer.scripts.theme.json").read_text(encoding="utf-8")
        )["scripts"]
        self.assertEqual(
            set(composer)
            & {
                "test",
                "test:integration",
                "test:coverage",
                "test:coverage:integration",
                "test:all",
                "harness:mutation",
            },
            set(),
        )
        package = json.loads(
            (merge / "package.scripts.theme.json").read_text(encoding="utf-8")
        )["scripts"]
        self.assertEqual(set(package) & {"test:js", "test:e2e"}, set())
        self.assertNotIn("test:js", package["test:all"])

    def test_the_plugin_merge_still_declares_the_test_commands(self) -> None:
        # The other direction, so the split cannot be satisfied by deleting the
        # commands from every project at once.
        merge = SOURCES_DIR / "common/merge"
        composer = json.loads(
            (merge / "composer.scripts.plugin.json").read_text(encoding="utf-8")
        )["scripts"]
        for key in ("test", "test:integration", "harness:mutation"):
            with self.subTest(key=key):
                self.assertIn(key, composer)
        package = json.loads(
            (merge / "package.scripts.plugin.json").read_text(encoding="utf-8")
        )["scripts"]
        self.assertEqual(package["test:js"], "bash bin/harness test:js")
        self.assertEqual(package["test:e2e"], "bash bin/harness e2e")
        self.assertIn("npm run test:js", package["test:all"])

    def test_the_generated_blocks_name_the_theme_split(self) -> None:
        # `render_tokens` substitutes and does nothing else, so the only way a
        # block says something different for a theme is through a fact. Both
        # facts are asserted here so a block that lost one fails loudly.
        sync_project(self.project)
        for relative in ("AGENTS.md", "workflow.md", "README.md"):
            path = self.project_root / relative
            if not path.is_file():
                continue
            text = path.read_text(encoding="utf-8")
            with self.subTest(relative=relative):
                self.assertIn("no test layer", text)
                self.assertNotIn("{{", text)
        package = json.loads(self.read("package.json"))
        self.assertIn("lint", package["scripts"]["test:all"])


class MergeRemovalTest(SyncFixture):
    """A merge template may declare the keys it supersedes (ADR 0019).

    The residue this exists for: `tdf-theme` kept eight scripts naming
    `.config/eslint.js`, `.config/esbuild-js.js`, `.config/i18n.js` and
    `.config/zip.js` after those files were deleted, because a merge only ever
    added keys and nothing that reads files could see a reference to one.
    """

    def seed_the_leftovers(self) -> None:
        (self.project_root / "package.json").write_text(
            STALE_PACKAGE, encoding="utf-8"
        )

    def package(self) -> dict:
        return json.loads(self.read("package.json"))

    def action_for(self, result, relative: str = "package.json"):
        return next(a for a in result.actions if a.dest == relative)

    def test_a_superseded_script_is_deleted(self) -> None:
        self.seed_the_leftovers()
        sync_project(self.project)
        scripts = self.package()["scripts"]
        self.assertNotIn("lint-js", scripts)
        self.assertNotIn("zip-theme", scripts)
        self.assertIn("lint", scripts)

    def test_a_key_the_project_wrote_is_never_on_the_list(self) -> None:
        self.seed_the_leftovers()
        sync_project(self.project)
        self.assertEqual(
            self.package()["scripts"]["deploy"], "bash tools/deploy.sh"
        )

    def test_a_shadowing_devdependency_is_deleted(self) -> None:
        self.seed_the_leftovers()

        sync_project(self.project)

        package = self.package()
        dev = package["devDependencies"]
        self.assertNotIn("eslint", dev)
        self.assertIn("@wordpress/scripts", dev)
        # `wp-scripts format` requires the resolved `prettier` to be named
        # `wp-prettier` and exits 1 otherwise, and the one `@wordpress/scripts`
        # ships is already that alias. Declaring one here — or declaring
        # `@wordpress/prettier-config`, which makes npm hoist a bare `prettier`
        # to satisfy the peer — is what stops it resolving. Measured on the five
        # projects where `format` could not run at all.
        self.assertNotIn("prettier", dev)
        # And the `prettier` key goes with the package it named.
        self.assertNotIn("prettier", package)

    def test_the_deletion_is_reported(self) -> None:
        self.seed_the_leftovers()
        detail = self.action_for(sync_project(self.project)).detail
        self.assertIn("removed:", detail)
        self.assertIn("scripts.lint-js", detail)

    def test_a_second_sync_is_idempotent(self) -> None:
        self.seed_the_leftovers()
        sync_project(self.project)
        once = self.read("package.json")
        result = sync_project(self.project)
        self.assertEqual(self.read("package.json"), once)
        self.assertEqual(self.action_for(result).status, UNCHANGED)

    def test_an_empty_run_reports_no_deletions(self) -> None:
        # Nothing was stale, so nothing is announced as deleted.
        detail = self.action_for(sync_project(self.project)).detail
        self.assertNotIn("removed:", detail)

    def test_check_reports_the_file_while_a_superseded_key_survives(self) -> None:
        self.seed_the_leftovers()
        sync_project(self.project)
        data = self.package()
        data["scripts"]["zip-theme"] = "node .config/zip.js"
        (self.project_root / "package.json").write_text(
            json.dumps(data, indent=2) + "\n", encoding="utf-8"
        )
        result = sync_project(self.project, apply=False)
        self.assertEqual(self.action_for(result).status, UPDATED)

    def test_check_mode_deletes_nothing_on_disk(self) -> None:
        self.seed_the_leftovers()
        before = self.read("package.json")
        sync_project(self.project, apply=False)
        self.assertEqual(self.read("package.json"), before)


class AtomicWriteTest(unittest.TestCase):
    """A generated file is replaced whole, because something may be reading it.

    Observed while working on the second gate round: a push runs a project's
    `bin/harness` while a `harness sync` rewrites it, and the reader was handed a
    partial file — `bin/harness: ligne 2884: erreur de syntaxe`, from a pre-push
    that had parsed the same file a second earlier and parsed it again a second
    later. `write_text` truncates in place, and the generated files are exactly
    the ones a gate is about to execute.
    """

    def test_a_reader_holding_the_file_keeps_the_old_content(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "bin/harness"
            _write(target, "old\n", 0o755)
            with target.open(encoding="utf-8") as reader:
                _write(target, "new\n", 0o755)
                # `os.replace` leaves an open descriptor on the old inode. A
                # truncate-and-write would have handed this reader "new", or the
                # first half of it.
                self.assertEqual(reader.read(), "old\n")
            self.assertEqual(target.read_text(encoding="utf-8"), "new\n")
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755)

    def test_a_write_leaves_no_temporary_and_no_other_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "inc/harness"
            _write(target, "one\n", None)
            _write(target, "two\n", None)
            self.assertEqual(
                sorted(p.name for p in target.parent.iterdir()), [target.name]
            )

    def test_the_manifest_is_written_through_the_same_door(self) -> None:
        # `doctor` and `inspect.py` read the manifest, and half of one reads as
        # drift. Asserted rather than trusted, because it is a call and not a
        # shape: the value has to come out of `_dump_manifest`.
        with tempfile.TemporaryDirectory() as tmp:
            manifest = {"files": {"bin/harness": {"class": "owned"}}}
            path = _dump_manifest(Path(tmp), manifest)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), manifest)
            self.assertEqual([p.name for p in path.parent.iterdir()], [Path(MANIFEST_REL).name])


if __name__ == "__main__":
    unittest.main()
