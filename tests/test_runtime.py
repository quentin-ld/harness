"""Invariants for the bash runtime template.

The runtime is the one artifact every developer actually calls, and until now it
had no tests at all: `test_sources.py` checked that it renders and starts with a
shebang. Everything else was verified by running it, which is fine for finding
bugs and useless for keeping them fixed.

These are structural checks on the template. They cannot prove the shell is
correct, but they catch the two classes of mistake that stay invisible until a
user hits them: a command that is documented but does not dispatch, and a call
to a function that does not exist.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from harness.project import Project
from harness.sync import sync_project

SOURCES_DIR = Path(__file__).resolve().parent.parent / "sources"
RUNTIME = SOURCES_DIR / "common/runtime/bin__harness"

USAGE_RE = re.compile(r"^  bin/harness ([a-z0-9:|_-]+)", re.MULTILINE)
CASE_RE = re.compile(r"^\t([A-Za-z0-9:| _-]+)\)\s", re.MULTILINE)
DEFINITION_RE = re.compile(r"^([a-z_][a-z0-9_]*)\(\)\s*\{", re.MULTILINE)
# Digits are allowed after the prefix, not just letters and underscores: the
# first command whose name contained one -- `cmd_e2e` -- was reported as
# "defined but never called" by a regex that could not see it.
CALL_RE = re.compile(r"\b(cmd_[a-z0-9_]+)\b")

# Case labels that are not user-facing commands.
NON_COMMANDS = {"-h", "--help", "help", "", "*"}


class RuntimeTemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")

    def documented_commands(self) -> set[str]:
        names: set[str] = set()
        for match in USAGE_RE.finditer(self.text):
            for part in match.group(1).split("|"):
                if part and part not in NON_COMMANDS:
                    names.add(part)
        return names

    def dispatched_commands(self) -> set[str]:
        """Command names from the case block in ``main()`` only.

        The file contains two other case blocks — the backend dispatch in
        ``run`` and ``run_sh`` — whose labels are `ddev` and `host`.
        Scanning the whole file picks those up and reports them as commands
        that lack documentation, which is a test bug, not a runtime bug.
        """
        main_start = self.text.index("main() {")
        body = self.text[main_start:]
        names: set[str] = set()
        for match in CASE_RE.finditer(body):
            for part in match.group(1).split("|"):
                part = part.strip()
                if part and part not in NON_COMMANDS:
                    names.add(part)
        return names

    def test_every_documented_command_dispatches(self) -> None:
        # A command listed in `help` that falls through to "unknown command" is
        # a lie in the one place a user looks first.
        missing = self.documented_commands() - self.dispatched_commands()
        self.assertEqual(missing, set(), f"documented but not dispatched: {sorted(missing)}")

    def test_every_dispatched_command_is_documented(self) -> None:
        missing = self.dispatched_commands() - self.documented_commands()
        self.assertEqual(missing, set(), f"dispatched but undocumented: {sorted(missing)}")

    def test_every_called_cmd_function_is_defined(self) -> None:
        defined = set(DEFINITION_RE.findall(self.text))
        called = set(CALL_RE.findall(self.text))
        self.assertEqual(
            called - defined, set(), f"called but never defined: {sorted(called - defined)}"
        )

    def test_every_defined_cmd_function_is_reachable(self) -> None:
        # Dead code in a runtime is a command someone thinks exists.
        defined = {name for name in DEFINITION_RE.findall(self.text) if name.startswith("cmd_")}
        called = set(CALL_RE.findall(self.text))
        self.assertEqual(
            defined - called, set(), f"defined but never called: {sorted(defined - called)}"
        )

    # The liveness probe throws its output away and runs `true`, so neither flag
    # has anything to do there: `-q` would suppress a banner nobody reads, and
    # `--raw` guards against DDEV re-parsing the command, which has nothing to
    # re-parse. Every *other* call site carries a command that matters.
    DDEV_EXEC_PROBE = "ddev exec -- true"

    def ddev_exec_payload_sites(self) -> list[str]:
        """Every `ddev exec` call site that runs a command of its own."""
        return [
            line
            for line in self.text.splitlines()
            if "ddev exec" in line
            and not line.lstrip().startswith("#")
            and self.DDEV_EXEC_PROBE not in line
        ]

    def test_ddev_exec_suppresses_its_failure_banner(self) -> None:
        # Without -q, every legitimate gate failure is preceded by
        # "Failed to execute command …", which reads as a broken environment
        # rather than a failing check. Every call site needs it, and the count
        # is pinned so that adding one is a decision rather than an accident.
        sites = self.ddev_exec_payload_sites()
        self.assertEqual(len(sites), 3, f"one more ddev exec call site: {sites}")
        for line in sites:
            self.assertIn("ddev exec -q", line)
        self.assertNotIn("ddev exec -- bash", self.text)

    def test_ddev_exec_does_not_reinterpret_the_command(self) -> None:
        # Without --raw, DDEV re-parses the command through its own bash, which
        # has nounset on: `echo "${UNSET}"` failed with "unbound variable", a
        # `$-` reported DDEV's shell options, and `set +u` had no effect because
        # the expansion had already happened. Every call site needs it.
        sites = self.ddev_exec_payload_sites()
        self.assertEqual(len(sites), 3, f"one more ddev exec call site: {sites}")
        for line in sites:
            self.assertIn("ddev exec -q --raw", line)
        self.assertNotIn("ddev exec -q -d", self.text)

    def test_container_dir_is_absolute(self) -> None:
        # DDEV's --dir rejects a relative path with "Cwd must be an absolute
        # path", so the runtime must build it from the docroot.
        self.assertIn('PROJECT_CONTAINER_DIR="/var/www/html/${PROJECT_REL}"', self.text)

    def test_project_paths_are_not_prefixed_with_the_wordpress_root(self) -> None:
        # Every backend lands with the project as its working directory, so a
        # command argument must use `.`, never PROJECT_REL. The first version
        # passed PROJECT_REL to `wp i18n make-pot` and `wp dist-archive`, which
        # resolved to wp-content/plugins/<slug>/wp-content/plugins/<slug>.
        offenders = [
            line.strip()
            for line in self.text.splitlines()
            if re.search(r'\brun \w+[^\n]*"\$PROJECT_REL', line)
        ]
        self.assertEqual(offenders, [], f"PROJECT_REL used as a command argument: {offenders}")

    def test_no_backend_command_is_handed_a_host_path(self) -> None:
        # `run` and `run_sh` execute with the project as their working directory
        # in every backend, so an argument has to be a path that exists there.
        # A host path is not: `_ddev_exec` runs inside `/var/www/html`, where
        # `/home/quentin/...` does not exist.
        #
        # Both `test:js` and `e2e` did it -- `--config "$PROJECT_ROOT/…"` -- and
        # both failed with a "does not exist" from the tool rather than from the
        # runner: Vite answered `Cannot resolve entry module ../../…`, and
        # Playwright `/home/…/tests/e2e/playwright.config.js does not exist`.
        # The fix is a path relative to the project, which is what every other
        # command already passes.
        offenders = [
            line.strip()
            for line in self.text.splitlines()
            if not line.lstrip().startswith("#")
            and re.search(r"\brun(_sh)?\b[^\n]*\$\{?PROJECT_ROOT", line)
        ]
        self.assertEqual(
            offenders, [], f"host paths handed to a backend command: {offenders}"
        )

    def test_mutation_does_not_rely_on_infection_running_the_tests(self) -> None:
        # This used to assert that `--initial-tests-php-options` was passed, so
        # that Infection's own initial run had a coverage driver. The report is
        # now produced by `cmd_mutation` itself, which makes that option both
        # unnecessary and actively harmful — see the test below.
        self.assertNotIn("--initial-tests-php-options=", self.text)

    def test_already_being_inside_the_container_is_detected(self) -> None:
        # `ddev` is on PATH inside the container, so a runner invoked from a
        # composer script — which is itself running inside the container —
        # nested a second `ddev exec`. DDEV answers that with
        # "You executed 'ddev exec …' inside the web container".
        self.assertIn("IS_DDEV_PROJECT", self.text)
        self.assertLess(
            self.text.index("IS_DDEV_PROJECT"),
            self.text.index("command -v ddev"),
            "the inside-the-container check must come before the ddev probe",
        )

    def test_the_localwp_backend_is_gone(self) -> None:
        # ADR 0037: DDEV is the only development backend. A surviving
        # `LOCAL_SITE_SHELL` or a `local` dispatch arm would be the old floor
        # returning without a test that notices.
        self.assertNotIn("LOCAL_SITE_SHELL", self.text)
        self.assertNotIn("_find_local_shell", self.text)
        self.assertNotIn("_local_exec", self.text)
        self.assertNotIn("local) _local_exec", self.text)

    def test_the_frontend_gate_covers_a_zero_script_theme(self) -> None:
        # ADR 0042: a theme with stylesheets and no JavaScript still builds
        # -- postcss -- and still lints its CSS. The runtime's frontend gate
        # keyed on `PROJECT_ASSET_DIRS` alone, the *JavaScript* roots, which
        # are deliberately empty for the theme: `bin/harness build` reported
        # "no front-end sources; skipping", `verify` never ran the style
        # lint, and every gate sat green on a theme whose CSS nobody had
        # built or linted. The gate takes either root set, and the npm
        # scripts the theme carries say the honest sentence for the half it
        # does not have.
        self.assertIn('PROJECT_STYLE_DIRS="{{PROJECT_STYLE_DIRS}}"', self.text)
        self.assertIn(
            '[[ -z "$PROJECT_ASSET_DIRS" && -z "$PROJECT_STYLE_DIRS" ]]', self.text
        )

    def test_every_project_fact_a_command_reads_is_defined(self) -> None:
        # The block-theme commands shipped referencing `$PROJECT_SHAPE`
        # without the fact block defining it: `bin/harness markup` died as
        # "PROJECT_SHAPE: unbound variable" on the first scaffolded theme,
        # which had passed every generator-side test -- the suite renders the
        # runtime as text and never *runs* it. Every `$PROJECT_*` the file
        # reads must appear in the fact block; a command that reads an
        # undefined fact is a crash the first honest run finds.
        defined = set(
            re.findall(r'^\s*(PROJECT_[A-Z_]+)="', self.text, re.MULTILINE)
        )
        read = set(re.findall(r"\$\{?(PROJECT_[A-Z_]+)[\"}\s]", self.text))
        self.assertEqual(
            sorted(read - defined),
            [],
            "the runtime reads a fact the fact block never defines",
        )

    def test_the_markup_scan_answers_to_files_not_to_a_shape(self) -> None:
        # A plugin that registers patterns has block markup to gate, and a
        # theme with none has nothing to report: the scan is about the files a
        # project carries, not about the shape that usually carries them.
        # `cmd_markup` refused every shape but `theme-block`, so a plugin's
        # patterns shipped with no structural scan at all.
        start = self.text.index("cmd_markup() {")
        body = self.text[start : self.text.index("\n}\n", start)]
        self.assertNotIn("PROJECT_SHAPE", body)
        self.assertNotIn("block markup applies to block themes", self.text)
        # The four roots, named once, so "nothing to scan" is a visible answer
        # rather than a silent pass.
        self.assertIn("templates parts patterns styles", body)
        self.assertIn("nothing to scan", body)

    def test_the_hooks_collect_markup_files_for_every_shape(self) -> None:
        # Same decision, from the hooks' side: the staged collector and the
        # tree scan are gated by the files, never by the rendered shape.
        pre_commit = (SOURCES_DIR / "common/hooks/pre-commit").read_text(encoding="utf-8")
        start = pre_commit.index("# The canonical-markup scan")
        block = pre_commit[start : pre_commit.index("# A plugin carries a test layer", start)]
        self.assertNotIn("PROJECT_SHAPE", block)
        self.assertIn("templates/* | parts/* | patterns/* | styles/*.json", block)

        pre_push = (SOURCES_DIR / "common/hooks/pre-push").read_text(encoding="utf-8")
        start = pre_push.index("# The canonical-markup scan")
        block = pre_push[start : pre_push.index("# A plugin carries a test layer", start)]
        self.assertNotIn("PROJECT_SHAPE", block)
        self.assertIn('"$ROOT/bin/harness" markup', block)

    def test_the_render_command_is_reachable_and_never_a_hook(self) -> None:
        # ADR 0069: `bin/harness render` is the in-memory preview --
        # parse_blocks, do_blocks, the HTML on stdout. On demand like the
        # round-trip (it needs WordPress), so no hook may call it.
        self.assertIn("cmd_render() {", self.text)
        self.assertIn("\trender) cmd_render \"$@\" ;;", self.text)
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            self.assertNotIn("render-blocks", body, f"{hook} must not run the render report")

    def test_the_roundtrip_gate_fails_on_a_silent_subject_count_drop(self) -> None:
        # H-4 (ADR 0068): a template removed from the tree shrinks the
        # gate's coverage, and the run cannot say so -- the count that is
        # gone cannot be re-derived from the files that are left. The gate
        # now keeps the last count in .cache/roundtrip-subject-count, prints
        # the trend, and exits 1 on a drop, with the deliberate accept
        # (delete the cache file) named in the message.
        gate = (
            SOURCES_DIR / "common/runtime/bin__check-block-roundtrip.php"
        ).read_text(encoding="utf-8")
        self.assertIn("roundtrip-subject-count", gate)
        self.assertIn("(DROPPED)", gate)
        self.assertIn("delete .cache/roundtrip-subject-count", gate)
        self.assertIn(
            "exit( $harness_drift > 0 || $harness_missing > 0 || $harness_dropped ? 1 : 0 );",
            gate,
        )

    def test_the_roundtrip_gate_is_reachable_and_never_a_hook(self) -> None:
        # ADR 0047: `bin/harness roundtrip` is on demand. It needs WordPress
        # and a database, the pre-commit budget is 10 s, and most of what it
        # finds is a report rather than a failure -- so no hook may call it,
        # and a hook that started calling it would be a budget regression
        # nobody would notice until a slow checkout.
        self.assertIn("cmd_roundtrip() {", self.text)
        self.assertIn("\troundtrip) cmd_roundtrip \"$@\" ;;", self.text)
        self.assertIn("bin/harness roundtrip", self.text)
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            self.assertNotIn("roundtrip", body, f"{hook} must not run the round-trip gate")

    def test_the_validity_gate_is_reachable_and_never_a_hook(self) -> None:
        # ADR 0054: `bin/harness validate` runs the editor's own save()
        # comparison, on demand. It needs no WordPress bootstrap -- it loads
        # the installed site's own dist scripts under jsdom -- but it needs a
        # Node process and a DOM, and the placement rule is the one the
        # round-trip gate set: a command a person runs before writing or
        # releasing content, never a hook a budget has to explain. A project
        # with no site above it skips with a sentence, and a gate wired into
        # `pre-push` would be a no-op on exactly the plugins that most need
        # their own suite -- which is worse than an honest on-demand command.
        self.assertIn("cmd_validate() {", self.text)
        self.assertIn("\tvalidate) cmd_validate \"$@\" ;;", self.text)
        self.assertIn("bin/harness validate", self.text)
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            self.assertNotIn("cmd_validate", body, f"{hook} must not run the validity gate")
            self.assertNotIn("check-block-validity", body, f"{hook} must not run the validity gate")

    def test_theme_check_installs_the_plugin_that_carries_the_command(self) -> None:
        # wp-cli/theme-check is gone -- its repository answers 404 -- and the
        # command lives in the WordPress.org Theme Check plugin, whose CLI
        # fires only while the plugin is active. The on-demand install is
        # the plugin's; installing a wp package would target one that no
        # longer exists, and the soft gate would report nothing, forever, on
        # every theme it was asked to check. The installed plugin registers
        # `theme-check` with a `run` subcommand -- `wp theme-check run
        # <slug>` -- verified against the plugin the site installed today.
        self.assertIn(
            'THEME_CHECK_PLUGIN="${HARNESS_THEME_CHECK:-theme-check}"', self.text
        )
        self.assertIn('run wp plugin install "$THEME_CHECK_PLUGIN" --activate', self.text)
        self.assertIn('run_sh \'wp help theme-check\'', self.text)
        self.assertIn('run wp theme-check run "$PROJECT_SLUG"', self.text)
        self.assertNotIn("wp package install \"$THEME_CHECK_PACKAGE\"", self.text)

    def test_theme_check_judges_what_ships_not_the_development_tree(self) -> None:
        # Theme Check walks the directory it is given, and the gate's
        # question is about what *ships*: `.distignore` is the project's own
        # declaration of that, and the fleet's never-ship list is its
        # rendering. Unpruned, the report spent its REQUIRED findings on
        # `exec` and `fwrite` inside the toolchain's own `bin/` and on the
        # release zip the packaging step had built moments earlier -- the
        # gate's first real run drowned its signal in its own artifacts.
        # The prune is the archive walk's machinery, with the restore by
        # the same trap; `.git` is the one entry left in place, because
        # nothing inside it is a theme file and a gate that moves a
        # repository's own directory is a gate one failed restore turns
        # into a disaster.
        self.assertIn("_prune_before_themecheck", self.text)
        body = self.text[self.text.index("_prune_before_themecheck") :]
        self.assertIn('_ARCHIVE_NEVER_AT_ROOT[@]', body)
        self.assertIn('_ARCHIVE_NEVER_ANYWHERE[@]', body)
        self.assertIn('== ".git" ]', body)
        self.assertIn("trap '_restore_after_packaging' EXIT INT TERM", body)

    def test_theme_check_leaves_the_site_as_it_found_it(self) -> None:
        # The gate installs the Theme Check plugin on demand (the test above),
        # and until ADR 0053 it left the plugin installed and active behind it.
        # The peashup site keeps a plugin-count invariant its agents rely on,
        # and the residue broke it twice -- the repair lived in a migration
        # runbook, which is one repair per future site instead of one repair in
        # the gate. The cleanup sits inside `cmd_themecheck`, after the walk,
        # and only when the gate itself did the installing: a site that came
        # with Theme Check keeps it, because the probe answered before the
        # install was ever reached.
        body = self.text[self.text.index("cmd_themecheck() {") :]
        body = body[: body.index("\n}\n")]
        self.assertIn("_harness_themecheck_cleanup", body)
        cleanup = self.text[self.text.index("_harness_themecheck_cleanup() {") :]
        cleanup = cleanup[: cleanup.index("\n}\n")]
        self.assertIn('run wp plugin deactivate "$THEME_CHECK_PLUGIN"', cleanup)
        self.assertIn('run wp plugin delete "$THEME_CHECK_PLUGIN"', cleanup)
        # Arming is the install's own decision: a site whose probe answered
        # keeps the plugin it came with, so the flag is set next to the
        # `wp plugin install` it explains, never in the command.
        ensure = self.text[self.text.index("_ensure_theme_check() {") :]
        ensure = ensure[: ensure.index("\n}\n")]
        self.assertIn("_HARNESS_INSTALLED_THEME_CHECK=1", ensure)
        self.assertIn('run wp plugin install "$THEME_CHECK_PLUGIN" --activate', ensure)

    def test_doctor_reports_the_site_not_only_the_tools(self) -> None:
        # `doctor` prints php/wp/node versions but none of the facts an agent
        # picks a tool path on: which WordPress this is, whether the Abilities
        # API is compiled in, whether the MCP Adapter plugin is present, how
        # many block types the registry holds, and whether this WP-CLI
        # registers `wp post block` (3.0+ does; the fleet runs 2.12). Each of
        # those was discovered by failing first -- the phase-3 lessons list is
        # four entries of exactly that shape -- and the report is one batched
        # `wp eval` crossing in the house style. Doctor reports and never
        # fails, and it does not act on what it finds: DDEV owns the
        # container's WP-CLI, and a runtime that upgrades its own backend
        # broke a fact-and-not-a-project rule it cannot repair.
        body = self.text[self.text.index("cmd_doctor() {") :]
        body = body[: body.index("\ncmd_readme() {")]
        self.assertIn("site capabilities", body)
        self.assertIn("wp_register_ability", body)
        self.assertIn("wp post block", body)
        self.assertIn("mcp-adapter", body)
        self.assertIn("WP_Block_Type_Registry", body)

    def test_blocks_catalog_index_mode_prints_sections_with_counts(self) -> None:
        # GP AI's discoverable contract serves the plan-side read (sections
        # with sizes); the harness answers with `blocks --index`: one line
        # per namespace, count and names, so a plan is written from names
        # that exist on THIS site. The flag lives in the catalog script the
        # runtime passes "$@" through to.
        catalog = (
            SOURCES_DIR / "common/runtime/bin__blocks-catalog.php"
        ).read_text(encoding="utf-8")
        self.assertIn("'--index'", catalog)
        self.assertIn("live block registry index", catalog)
        self.assertIn("section(s)", catalog)

    def test_blocks_catalog_is_a_command_and_writes_to_the_cache(self) -> None:
        # The distilled `gutenberg-content` skill says "ask the registry, not
        # the model", and nothing asked: the catalog is the dump an agent's
        # allowlist and the design-slice work read. It lands under
        # `.cache/` -- gitignored in every project, never shipped -- and the
        # engine is `wp eval-file`, the always-present transport ADR 0047
        # chose over `wp post block` for exactly the same reason.
        self.assertIn("blocks) cmd_blocks", self.text)
        body = self.text[self.text.index("cmd_blocks() {") :]
        body = body[: body.index("\n}\n")]
        self.assertIn("bin/blocks-catalog.php", body)
        self.assertIn(".cache/blocks-catalog.json", body)

    def test_the_slice_and_visual_commands_dispatch_on_demand(self) -> None:
        # The integration's two preparation commands: `slice` pre-cuts the
        # mockup into the correspondence table the plan column fills, and
        # `visual` pairs screenshots against a baseline. Both are on
        # demand, never hooks -- a slice is written when a mockup arrives
        # and a visual pair is compared when a template changed, and the
        # pre-commit budget would notice both. `visual` is additionally
        # host-side (the browser lives where the user is), which the
        # dedicated shape test in test_visual_gate.py holds.
        for command, checker in (
            ("slice", "bin/design-slice.php"),
            ("visual", "bin/visual-check.mjs"),
            ("perf", "bin/check-page-weight.php"),
        ):
            self.assertIn(f"cmd_{command}() {{", self.text)
            self.assertIn(f"\t{command}) cmd_{command} \"$@\" ;;", self.text)
            self.assertIn(f"bin/harness {command}", self.text)
            body = self.text[self.text.index(f"cmd_{command}() {{") :]
            body = body[: body.index("\n}\n")]
            self.assertIn(checker, body)
        for hook in ("pre-commit", "pre-push", "pre-release"):
            body = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            self.assertNotIn("cmd_slice", body, f"{hook} must not run the design slice")
            self.assertNotIn("cmd_visual", body, f"{hook} must not run the visual gate")
            self.assertNotIn("cmd_perf", body, f"{hook} must not run the page-weight report")


    def test_the_unit_guard_reads_the_config_not_the_whole_project(self) -> None:
        # Counting `*Test.php` across the whole project let a project satisfy
        # the guard with its integration tests while its unit config pointed at
        # a directory that does not exist. PHPUnit then died with "Test
        # directory not found", which reads as a broken setup rather than as
        # the empty suite it was. zenpress reproduced it exactly.
        #
        # Reading the declared directory was itself wrong until the path was
        # resolved from the config's own folder — see
        # `test_suite_directories_are_resolved_from_the_config` below.
        body = self.text[self.text.index("cmd_test()") :]
        self.assertIn("<directory", self.text)
        self.assertIn("_suite_dirs", body)

    def test_the_empty_suite_message_names_what_the_config_points_at(self) -> None:
        # The old message claimed the project "contains no *Test.php file",
        # which was untrue for the case that triggered it.
        self.assertIn("points at:", self.text)

    def mutation_body(self) -> str:
        start = self.text.index("cmd_mutation()")
        return self.text[start : self.text.index("\ncmd_build()", start)]

    def mutation_command(self) -> str:
        """`cmd_mutation` with its comments removed.

        The comments quote the flags they explain — `--skip-initial-tests` and
        `--initial-tests-php-options` both appear in prose — so an assertion
        about what is actually passed has to look past them.
        """
        return "\n".join(
            line
            for line in self.mutation_body().splitlines()
            if not line.strip().startswith("#")
        )

    def producer_body(self) -> str:
        """`_produce_gate_coverage`, where the one shared pass now lives.

        Both gates used to run their own coverage pass, so these assertions
        pointed at each command's body. There is one pass now, and it is here —
        the property is unchanged, its address is not.
        """
        start = self.text.index("_produce_gate_coverage()")
        return self.text[start : self.text.index("\ncmd_build()", start)]

    def test_mutation_makes_the_coverage_run_before_infection(self) -> None:
        # Infection's own initial run takes the config it finds in
        # `phpUnit.configDir`, which is the unit one whatever the project's
        # tests are. Producing the report here is what lets an
        # integration-only suite be mutated at all.
        body = self.mutation_command()
        # The report is produced by the shared pass now, so the flags live in
        # the producer and the ordering here is the call to it.
        self.assertIn('_gate_coverage "', body)
        self.assertIn("--coverage=", body)
        self.assertIn("--skip-initial-tests", body)
        producer = self.producer_body()
        self.assertIn("--coverage-xml=", producer)
        self.assertIn("--log-junit=", producer)
        self.assertLess(
            body.index('_gate_coverage "'),
            body.index("--skip-initial-tests"),
            "the report must be produced before Infection consumes it",
        )

    def test_the_coverage_driver_reaches_isolated_child_processes(self) -> None:
        # PHPUnit runs a test marked `@runInSeparateProcess` in a fresh `php`,
        # and `-d` reaches only the process it is passed to. updatronix-pro's
        # coverage run died with "No code coverage driver available" the moment
        # the diff touched one of its eight isolated test classes. The driver is
        # therefore also named in an `.ini` on PHP's scan path and
        # `PHP_INI_SCAN_DIR` is exported, which every child inherits.
        self.assertIn("_coverage_ini()", self.text)
        self.assertIn("_php_scan_dir()", self.text)
        self.assertIn("PHP_INI_SCAN_DIR=", self.text)
        # Every coverage invocation carries the export; `-d` alone is not enough.
        # Three call sites: the one shared pass, and `counterfactual`'s two
        # covering-subset proof runs. It was four while each gate ran its own
        # pass, and the count is pinned so a site added without the export is a
        # failing test rather than a coverage run that dies in a child process.
        coverage_calls = [
            line
            for line in self.text.splitlines()
            if "php ${COVERAGE_FLAGS[*]}" in line
        ]
        self.assertEqual(len(coverage_calls), 3, coverage_calls)
        for line in coverage_calls:
            self.assertIn("${COVERAGE_EXPORT}", line)
        # The extension is not named with `-d` as well: the ini loads it, and
        # naming a loaded extension twice is an error, not a no-op.
        self.assertIn("COVERAGE_FLAGS=(-d pcov.enabled=1)", self.text)
        self.assertNotIn("COVERAGE_FLAGS=(\n", self.text)

    def test_mutation_does_not_pass_initial_test_options_when_skipping_them(self) -> None:
        # The two are mutually exclusive. Passing both makes Infection reject
        # the whole command with `The "-d" option does not exist`, which points
        # at the flags rather than at the conflict.
        body = self.mutation_command()
        self.assertIn("--skip-initial-tests", body)
        self.assertNotIn("--initial-tests-php-options", body)

    def test_mutation_links_the_config_infection_can_find(self) -> None:
        # Infection searches `phpUnit.configDir` for `phpunit.xml`,
        # `phpunit.xml.dist` and a few other spellings, and refuses with
        # "Could not locate the files phpunit.xml, phpunit.yml, …" otherwise. A
        # plugin whose only suite is the integration one keeps
        # `phpunit.integration.xml.dist`, which is not one of them, so zenpress
        # could never finish its pre-push. The resolved config is linked beside
        # the original -- so relative `<directory>` paths keep their meaning --
        # and removed however the command exits.
        body = self.mutation_command()
        self.assertIn('ln -s "$(basename "$phpunit_config")"', body)
        self.assertIn("MUTATION_CONFIG_LINK", body)
        self.assertIn('rm -f "$MUTATION_CONFIG_LINK"', body)
        self.assertIn("EXIT INT TERM", body)

    def test_mutation_aborts_on_a_failing_suite(self) -> None:
        # Infection warns that skipping the initial run is dangerous unless
        # something has proved the tests pass. That something is the coverage
        # run above it: PHPUnit exits non-zero, `set -e` stops the command, and
        # Infection never starts — so no mutant is ever reported as caught by a
        # suite that was already failing.
        body = self.mutation_command()
        # `rindex` for Infection: the existence check near the top of the
        # function mentions the same path, and it is not the invocation.
        self.assertLess(
            body.index('_gate_coverage "'),
            body.rindex("vendor/bin/infection"),
            "the suite must be run, and must be able to fail, before Infection",
        )
        # The run, and the refusal it makes on a red suite, are the shared
        # pass's now; `mutation` inherits both rather than owning either.
        producer = self.producer_body()
        self.assertIn("vendor/bin/phpunit", producer)
        self.assertIn("the suite does not pass", producer)

    def test_mutation_reads_the_diff_before_running_the_coverage_pass(self) -> None:
        # A push that touches no PHP used to pay a whole coverage pass — 23.5 s
        # measured, 12 container crossings — for Infection to answer "Could not
        # find any modified files". The early exit is `counterfactual`'s; what
        # is new here is its *place*.
        body = self.mutation_command()
        early = body.index("_changed_lines")
        # After the two fail-fast checks: the infection binary and the
        # `<coverage>` section both exist so that a gate which cannot run at all
        # fails loudly, and above them a PHP-free push would report green on a
        # project whose mutation gate is broken.
        self.assertLess(
            body.index("vendor/bin/infection"),
            early,
            "a missing infection binary must fail before the diff is consulted",
        )
        self.assertLess(
            body.index("<coverage"),
            early,
            "a config with no coverage section must fail before the diff is read",
        )
        # And before the pass it exists to skip.
        self.assertLess(early, body.index('_gate_coverage "'))
        self.assertIn("nothing to mutate", body)

    def test_mutation_explains_a_run_with_nothing_to_mutate(self) -> None:
        # Infection fails the MSI threshold at 0% with "Improve your tests!"
        # when the diff touches no covered line. That blames the tests for a
        # gap they cannot express: mutants are generated only for lines the
        # coverage report marks as executed. zenpress is the case that found it.
        self.assertIn("_explain_no_mutants", self.text)
        self.assertIn("^Total: 0$", self.text)
        body = self.mutation_command()
        self.assertIn("if ! run_sh", body)
        self.assertLess(
            body.rindex("vendor/bin/infection"),
            body.index("_explain_no_mutants"),
            "the explanation has to survive Infection's non-zero exit, so it "
            "runs after the invocation rather than before it",
        )

    def test_mutation_names_the_structural_limit_of_the_gate(self) -> None:
        # A second reason to find nothing, and it is not a testing gap.
        # Infection builds mutants only for class methods: ReflectionVisitor
        # returns early when no class is in scope, so IS_INSIDE_FUNCTION_KEY is
        # never set for a plain function and ExcludeNonMutableCodeVisitor marks
        # everything inside it ineligible. Measured: updatronix's one covered
        # procedural file yields 0 mutants while six class files yield 820, and
        # zenpress declares a class in 4 of its 90 source files.
        self.assertIn("class methods only", self.text)
        self.assertIn("Infection mutates only", self.text)
        self.assertIn("invisible to this", self.text)

    def counterfactual_body(self) -> str:
        start = self.text.index("_counterfactual_patterns()")
        return self.text[start : self.text.index("\ncmd_build()", start)]

    def test_counterfactual_avoids_the_bare_angle_brackets(self) -> None:
        # `<` and `>` also occur in `=>` and `->`, so a substitution there
        # corrupts the file instead of changing its meaning. `>=` and `<=` are
        # unambiguous, which is why those are in and the bare ones are out.
        body = self.counterfactual_body()
        patterns = body[body.index("cat <<'EOF'") : body.index("EOF\n}")]
        self.assertIn(">=\n>", patterns)
        self.assertIn("<=\n<", patterns)
        for hazardous in ("\n>\n>=\n", "\n<\n<=\n"):
            self.assertNotIn(hazardous, patterns)

    def test_counterfactual_patterns_come_in_pairs(self) -> None:
        # The list is read two lines at a time: a stray entry would silently
        # pair a pattern with the wrong replacement.
        body = self.counterfactual_body()
        listing = body[body.index("cat <<'EOF'") + len("cat <<'EOF'") : body.index("EOF\n}")]
        lines = [line for line in listing.splitlines() if line.strip()]
        self.assertEqual(len(lines) % 2, 0, f"odd number of entries: {lines}")

    def test_counterfactual_restores_the_file_however_it_exits(self) -> None:
        # This command edits source files. `set -e` means any early exit would
        # leave a mutated file behind, so the restore cannot be a normal step.
        #
        # `trap "` and not `trap `: the three characters after the word are what
        # separate the statement from the prose that describes it, and a
        # comment explaining the trap sits above the substitution.
        body = self.counterfactual_body()
        self.assertIn('trap "', body)
        self.assertIn("cp ", body)
        self.assertLess(
            body.index('trap "'),
            body.index("sed -i"),
            "the safety net has to be in place before anything is mutated",
        )

    def test_counterfactual_does_not_let_children_eat_its_input(self) -> None:
        # It runs commands inside a `while read` loop fed by a here-string. A
        # child that reads stdin consumes the rest of the loop: the first
        # version checked exactly one line and reported it as the whole run.
        body = self.counterfactual_body()
        self.assertIn('"cmd_${suite}" </dev/null', body)
        self.assertIn("</dev/null", body)

    def test_counterfactual_says_what_the_cap_skipped(self) -> None:
        # A cap that quietly leaves work undone is the same trap as a skipped
        # test, and the warning has to print before the failure or it is never
        # read.
        body = self.counterfactual_body()
        self.assertIn("HARNESS_COUNTERFACTUAL_MAX", body)
        self.assertLess(
            body.rindex("HARNESS_COUNTERFACTUAL_MAX"),
            body.index("if [[ \"$survived\" -gt 0 ]]"),
            "the cap warning must precede the failure, not follow it",
        )

    def test_counterfactual_names_the_lines_the_cap_did_not_reach(self) -> None:
        # The cap is a cost decision — see DESIGN.md section 5 — and "12 of 32"
        # is a number nobody can act on: which lines it did not reach is what
        # says whether to raise it for this run or to go and read the code. The
        # warning names them, and names the cap that would cover the whole diff.
        body = self.counterfactual_body()
        self.assertIn("not asked about", body)
        self.assertIn("HARNESS_COUNTERFACTUAL_MAX=${total}", body)
        # It reads them out of the covered candidates the loop was given, past
        # the ones it reached — not out of the counters, which say how many.
        self.assertIn('done <<< "$covered_candidates"', body)
        self.assertIn("seen=$(( seen + 1 ))", body)

    def test_counterfactual_discards_mutations_that_do_not_parse(self) -> None:
        # A syntax error would make the suite fail for a reason unrelated to
        # any assertion, and would be reported as a kill — the opposite of the
        # truth. Those are discarded and counted separately.
        body = self.counterfactual_body()
        self.assertIn("php -l", body)
        self.assertIn("not valid PHP", body)

    def test_mutation_defers_instead_of_failing_when_it_has_nothing(self) -> None:
        # A gate that cannot be satisfied is not a gate. zenpress, whose code is
        # procedural and whose tests are all integration, generated zero
        # mutants and could therefore never pass pre-push. It now hands the
        # question to `counterfactual`, which asks it of the lines the suite
        # does execute — so the signal is moved, not dropped.
        body = self.mutation_command()
        self.assertIn("if _explain_no_mutants; then", body)
        self.assertIn("return 0", body)
        self.assertLess(
            body.index("if _explain_no_mutants; then"),
            body.rindex("exit 1"),
            "the deferral is the branch that returns; the plain failure is the fallback",
        )

    def test_explain_no_mutants_reports_whether_it_explained_anything(self) -> None:
        # It is used as a predicate, so `return 1` on "no summary" and on "the
        # summary does not say Total: 0" is the whole contract.
        start = self.text.index("_explain_no_mutants() {")
        body = self.text[start : self.text.index("\n}\n", start)]
        self.assertEqual(body.count("return 1"), 2)
        self.assertNotIn("return 0", body)

    def test_counterfactual_fails_when_the_diff_is_not_executed_at_all(self) -> None:
        # The degenerate case, and it is not a threshold anyone invented: the
        # diff changes substitutable lines and the suite runs none of them, so
        # there is no test to disagree. Without this the deferral above would
        # turn "nothing to judge" into "nothing to answer for".
        body = self.counterfactual_body()
        self.assertIn('if [[ "$covered_total" -eq 0 ]]', body)
        self.assertIn("the suite never runs", body)

    def test_counterfactual_only_asks_about_executed_lines(self) -> None:
        # A mutation on a line nothing runs is not a weak assertion, it is no
        # test at all, and reporting it as a survivor hides the difference
        # between "your suite is weak" and "your suite is absent". Before the
        # filter, zenpress reported 12 survivors out of 12 and the command was
        # unusable as a gate; after it, 2 of 2 killed.
        body = self.counterfactual_body()
        self.assertIn("_covered_lines", body)
        self.assertIn('_gate_coverage "', body)
        self.assertIn('done <<< "$covered_candidates"', body)
        # The mutation loop must terminate on the covered set, and it can only
        # do that after the report exists. The report is the shared pass's now,
        # so the marker is the call to it. (`done <<< "$candidates"` also
        # appears, in the loop that *builds* the covered set, so the assertion
        # is about order rather than absence.)
        self.assertLess(
            body.index('_gate_coverage "'),
            body.index('done <<< "$covered_candidates"'),
            "the report has to be produced before the mutations are chosen",
        )
        self.assertLess(
            body.index('done <<< "$candidates"'),
            body.index('done <<< "$covered_candidates"'),
            "the covered set is built from the substitutable one, not the reverse",
        )

    def test_counterfactual_refuses_a_failing_suite(self) -> None:
        # A red suite makes every mutation look killed, which is the one way
        # this gate could report something confidently and wrongly.
        #
        # The trap named here is the one that *restores* — the substitution's
        # safety net — and not simply the first `trap ` in the function: the
        # lock's own cleanup trap is installed earlier, on the way in, and it
        # mutates nothing.
        body = self.counterfactual_body()
        self.assertIn('_gate_coverage "', body)
        self.assertLess(
            body.index('_gate_coverage "'),
            body.index('trap "_counterfactual_recover'),
            "the suite has to be proved green before anything is mutated",
        )
        # The refusal itself lives in the shared pass, whose contract both gates
        # now share — which is the stricter half of this task: `mutation` used to
        # run the same PHPUnit with no bound and no diagnosis at all.
        self.assertIn("the suite does not pass", self.producer_body())

    def test_covered_lines_reads_the_report_without_a_parser(self) -> None:
        # PHPUnit writes a covered line as `<line nr="19">` with a child and an
        # uncovered one as a self-closing tag, so the distinction is whether
        # the tag closes on the same line. That avoids an XML parser in a
        # runtime that must run with no dependencies.
        self.assertIn("_covered_lines()", self.text)
        self.assertIn('$0 ~ /\\/>[[:space:]]*$/', self.text)

    def test_setup_ensures_the_toolchain_the_gates_need(self) -> None:
        # The gates belong to the harness, not the project: `lint:wpcs` cannot
        # run without WPCS. Discovering that from "vendor/bin/phpcs is missing"
        # and running `composer require` by hand, per project, is the copy-paste
        # the harness exists to remove — done by hand once for the stage 4
        # pilot, which was one theme too many.
        self.assertIn("_ensure_dev_toolchain", self.text)
        self.assertIn("HARNESS_DEV_REQUIREMENTS=(", self.text)
        for package in ("wp-coding-standards/wpcs", "phpunit/phpunit", "infection/infection"):
            self.assertIn(package, self.text, package)

    def test_the_toolchain_list_is_name_colon_version(self) -> None:
        # `${entry%%:*}` splits on the first colon, so an entry without one
        # would reach composer as a bare name and resolve to whatever is newest
        # — which is how a PHP 8.1 leg gets dropped.
        start = self.text.index("HARNESS_DEV_REQUIREMENTS=(")
        block = self.text[start : self.text.index("\n)", start)]
        entries = [line.strip().strip('"') for line in block.splitlines()[1:] if line.strip()]
        self.assertTrue(entries)
        for entry in entries:
            self.assertIn(":", entry, entry)

    def test_the_toolchain_is_installed_before_the_test_stack(self) -> None:
        # That step requires PHPUnit and fails outright without it, which is how
        # the pilot theme's first WPCS run ended in "vendor/bin/phpcs is
        # missing" rather than in a lint report. The requirement itself moved
        # into `_setup_wp_test_stack`, so the ordering that matters is now the
        # call to the toolchain before the call to that function.
        setup = self.text[self.text.index("cmd_setup()") :]
        self.assertLess(
            setup.index("_ensure_dev_toolchain"),
            setup.index("_setup_wp_test_stack"),
            "the toolchain has to arrive before the step that requires it",
        )
        stack = self.text[self.text.index("_setup_wp_test_stack() {") :]
        self.assertIn("_require_binary phpunit", stack[: stack.index("\n}\n")])

    def test_setup_does_not_build_a_test_stack_without_a_suite(self) -> None:
        # A project with no tests/ has nothing to point at a test database, and
        # the installer is a project file a theme does not carry: building one
        # anyway costs a WordPress download and then fails on
        # `bash: bin/install-wp-tests.sh: No such file or directory`, which
        # reads as a broken setup rather than an absent suite. Verified on
        # holdmywp-theme.
        setup = self.text[self.text.index("cmd_setup()") :]
        setup = setup[: setup.index("\n}\n")]
        self.assertIn("_config_with_tests .config/phpunit.integration.xml.dist", setup)
        self.assertIn("no integration suite declared", self.text)

    def test_the_composer_plugins_are_answered(self) -> None:
        # Composer refuses to finish an install while a package's plugin is
        # undecided, and the failure lands *after* the lock file is written — so
        # it reads as a broken dependency rather than as a missing answer.
        # Verified on holdmywp-theme, where the install stopped on
        # infection/extension-installer with a lock file already on disk.
        self.assertIn("HARNESS_ALLOW_PLUGINS=(", self.text)
        self.assertIn("dealerdirect/phpcodesniffer-composer-installer:true", self.text)
        self.assertIn("infection/extension-installer:false", self.text)
        # Built from the table, not written out: a second literal would drift
        # from the first the moment one of them changed.
        self.assertIn('"allow-plugins.${plugin}"', self.text)

    def test_declared_is_not_installed(self) -> None:
        # A `composer require` that fails after writing the lock leaves
        # composer.json listing packages the vendor tree does not have. The next
        # run then finds nothing missing, installs nothing, and the setup dies
        # further down on "vendor/bin/phpunit is missing" — which points at the
        # wrong thing entirely. Verified on holdmywp-theme.
        body = self.text[self.text.index("_ensure_dev_toolchain()") :]
        body = body[: body.index("\n}\n")]
        self.assertIn("vendor/bin/", body)
        self.assertIn("composer install", body)
        self.assertLess(
            body.index("vendor/bin/"),
            body.rindex("composer install"),
            "the install has to follow the check that found it wanting",
        )

    def test_the_bespoke_formatter_is_reported_not_removed(self) -> None:
        # D8 drops php-cs-fixer, but the project's own `lint:php` script calls
        # it. Removing the package without removing the script leaves a broken
        # script behind — a worse state than the one being fixed.
        self.assertIn("HARNESS_BESPOKE_TOOLS=(", self.text)
        self.assertIn("friendsofphp/php-cs-fixer", self.text)
        body = self.text[self.text.index("_ensure_dev_toolchain()") :]
        body = body[: body.index("\n}\n")]
        self.assertIn("composer remove --dev", body)
        self.assertNotIn("run composer remove", body)

    def test_hooks_run_the_suite_the_project_has(self) -> None:
        # `test` means the unit suite and `integration` means the other. A
        # project whose tests are all integration fails `test` on the
        # empty-suite guard, which is the guard doing its job — but it reported
        # a red build for a project whose tests are fine, and made the gate
        # impossible to satisfy. Both hooks ask instead of assuming.
        self.assertIn("cmd_suite()", self.text)
        self.assertIn('printf \'integration\\n\'', self.text)
        for hook in ("pre-commit", "pre-push"):
            text = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            self.assertIn('"$ROOT/bin/harness" suite', text, hook)
            self.assertNotIn('"$ROOT/bin/harness" test ||', text, hook)

    def function_body(self, signature: str) -> str:
        """The body of one shell function, from its signature to its close."""
        start = self.text.index(signature)
        body = self.text[start:]
        return body[: body.index("\n}\n")]

    def test_a_theme_carries_no_test_layer_and_one_guard_says_so(self) -> None:
        # ADR 0009. Eight commands ask the one guard, so the sentence that says
        # "a theme carries no test layer" lives in exactly one place. A gate
        # that failed for the sole reason that a decision removed its subject is
        # a gate people turn off, and it would read as a broken project rather
        # than a deliberate one.
        self.assertIn("_require_test_layer()", self.text)
        self.assertIn('[[ "$PROJECT_KIND" == "plugin" ]] && return 0', self.text)
        for signature in (
            "cmd_test() {",
            "cmd_integration() {",
            "cmd_suite() {",
            "cmd_coverage() {",
            "cmd_mutation() {",
            "cmd_counterfactual() {",
            "cmd_test_js() {",
            "cmd_e2e() {",
        ):
            with self.subTest(signature=signature):
                self.assertIn(
                    "_require_test_layer || return 0",
                    self.function_body(signature),
                )

    def test_verify_lints_a_theme_before_it_skips_the_layer(self) -> None:
        # A theme's verify is lint, lint:js, lint:css and the build — the guard
        # is after the build, not before it. Placed first it would have turned
        # the whole gate off for a theme, which is not the decision.
        body = self.function_body("cmd_verify() {")
        self.assertLess(
            body.index("cmd_build"),
            body.index("_require_test_layer || return 0"),
            "the guard belongs after the gates a theme still runs",
        )

    def test_setup_asks_the_test_layer_guard(self) -> None:
        # `setup` is the ninth caller, and the one the work order names as its
        # test-stack step. Asking the guard rather than testing for the config
        # is what keeps a theme from being told it is missing something.
        self.assertIn(
            "if _require_test_layer; then",
            self.function_body("cmd_setup() {"),
        )

    def test_the_hooks_branch_on_the_kind_not_on_the_runtime(self) -> None:
        # A hook that captured the guard's sentence into `$SUITE` and ran the
        # result would execute the sentence as a command, which is why the hooks
        # carry the kind instead of asking the runtime for the suite.
        for hook in ("pre-commit", "pre-push", "pre-release"):
            text = (SOURCES_DIR / "common/hooks" / hook).read_text(encoding="utf-8")
            with self.subTest(hook=hook):
                self.assertIn('"{{PROJECT_KIND}}" == "plugin"', text)

    def test_pre_commit_lints_only_the_projects_own_front_end(self) -> None:
        # `npm run lint` and `npm run lint:css` glob the asset roots, so a
        # vendored library under `assets/lib/`, an icon font under
        # `assets/fonts/`, or the theme `style.css` is never linted by the
        # project's own gate. The hook linted whatever was staged, so a
        # reformatted vendor file passed `lint:css` and failed the commit.
        #
        # The style roots are the JavaScript ones plus the theme's own
        # (ADR 0042), so the hook names the one fact that already contains
        # both. Rendering the two side by side put `assets/src assets/src`
        # in every plugin's hook: a fact declared twice, in a `case` that
        # then matched the same directory twice.
        hook = (SOURCES_DIR / "common/hooks/pre-commit").read_text(encoding="utf-8")
        self.assertIn("for dir in {{PROJECT_STYLE_DIRS}}; do", hook)
        self.assertNotIn("{{PROJECT_ASSET_DIRS}} {{PROJECT_STYLE_DIRS}}", hook)
        # The scope test gates both front-end types...
        self.assertIn(
            'if _in_front_end_scope "$file"; then JS_FILES+=("$file"); fi', hook
        )
        self.assertIn(
            'if _in_front_end_scope "$file"; then CSS_FILES+=("$file"); fi', hook
        )
        # ...and nothing reaches those arrays without it.
        self.assertNotIn('*.tsx) JS_FILES+=("$file")', hook)
        self.assertNotIn('*.css) CSS_FILES+=("$file")', hook)
        # Test sources stay in scope: nothing else lints them.
        self.assertIn("tests/*) return 0", hook)

    def test_the_ruleset_is_restricted_to_php(self) -> None:
        # PHP_CodeSniffer's default extension list includes `js` and `css`, so
        # without this the WordPress standard is applied to JavaScript and
        # stylesheets. It reports things that are not defects, against the wrong
        # standard: JavaScript belongs to ESLint and CSS to Stylelint, both of
        # which the project already runs through `lint:js` and `lint:css`.
        # Measured on holdmywp-theme: 180 of its 358 remaining violations were
        # in files PHP_CodeSniffer should never have opened.
        ruleset = (SOURCES_DIR / "php/config__phpcs.xml").read_text(encoding="utf-8")
        self.assertIn('<arg name="extensions" value="php"/>', ruleset)

    def test_suite_directories_are_resolved_from_the_config(self) -> None:        # `<directory>` is relative to the config file. Read from the project
        # root, `.config` + `../tests/Unit` becomes `wp-content/plugins/...`
        # and the guard counts zero tests in a suite that has 194.
        self.assertIn("_suite_dirs()", self.text)
        self.assertIn('config_dir="$(dirname "$1")"', self.text)
        self.assertIn('"${config_dir}/${dir}"', self.text)
        self.assertNotIn("-not -path './vendor/*'", self.text)

    def test_the_runtime_needs_no_interpreter_beyond_bash(self) -> None:
        # The runtime has to run with nothing installed; the LocalWP discovery
        # that once parsed sites.json with Python is gone (ADR 0037).
        self.assertNotIn("python3", self.text)
        self.assertNotIn("json.load", self.text)

    def test_health_probes_do_not_rely_on_exit_status(self) -> None:
        # A `grep -q` that finds nothing is not a failure, but ddev says it is.
        self.assertIn("|| true", self.text)
        self.assertNotIn("grep -qix pcov'", self.text)


class PhpcsInvocationTest(unittest.TestCase):
    """What the three lint entry points hand PHP_CodeSniffer.

    Both flags are load-bearing for a different reason. `--cache` is per file —
    PHPCS revalidates every entry against `md5_file` and the file's permissions
    on the way back in — so the three entry points sharing `.cache/phpcs.cache`
    is the design rather than an accident: the staged-file lint warms the full
    lint and back. `--parallel` is a flag on a checker, so what it must not do
    is change the answer, and equivalence is the whole of its risk.

    A structural test cannot show that either flag reaches the checker's argv on
    all three paths, or that the cache directory exists before PHPCS tries to
    write into it, so this renders the runtime into a fixture and puts a phpcs
    there that records what it was called with instead of linting.
    """

    CACHE_FLAG = "--cache=.cache/phpcs.cache"
    PARALLEL_FLAG = "--parallel=" + re.search(
        r"^PHPCS_PARALLEL=(\d+)", RUNTIME.read_text(encoding="utf-8"), re.MULTILINE
    ).group(1)

    COMMANDS = (("lint:wpcs",), ("lint",), ("lint:files", "lib/thing.php"))

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        site = Path(tmp.name)
        (site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        root = site / "wp-content/plugins/fixture"
        (root / "lib").mkdir(parents=True)
        (root / "fixture.php").write_text(
            "<?php\n/**\n * Plugin Name: Fixture\n * Requires PHP: 8.1\n"
            " * Text Domain: fixture\n */\n",
            encoding="utf-8",
        )
        (root / "lib/thing.php").write_text("<?php\n", encoding="utf-8")
        self.root = root
        sync_project(Project.load(root))
        self.run_harness("doctor")  # a synced tree first, so the fixture is sane

        # The rulesets the entry points insist on, and binaries that record
        # their argv instead of doing the work. The redirect fails if `.cache/`
        # is not there, so a green run is also the directory assertion.
        (root / ".config").mkdir(parents=True, exist_ok=True)
        (root / ".config/phpcs.xml").write_text(
            "<?xml version='1.0'?><ruleset name='fixture'/>", encoding="utf-8"
        )
        (root / ".config/phpstan.neon").write_text("parameters:\n", encoding="utf-8")
        for name in ("phpcs", "phpstan"):
            binary = root / "vendor/bin" / name
            binary.parent.mkdir(parents=True, exist_ok=True)
            binary.write_text(
                "#!/usr/bin/env bash\n"
                'printf "%s\\n" "$@" > ".cache/argv.$(basename "$0")"\n',
                encoding="utf-8",
            )
            binary.chmod(0o755)

    def run_harness(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, HARNESS_BACKEND="host")
        return subprocess.run(
            [str(self.root / "bin/harness"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )

    def recorded_argv(self, name: str) -> list[str]:
        return (self.root / f".cache/argv.{name}").read_text().splitlines()

    def test_every_entry_point_passes_the_shared_cache_flag(self) -> None:
        for args in self.COMMANDS:
            with self.subTest(command=" ".join(args)):
                # A fresh checkout has no `.cache/`, and PHPCS writes the file
                # but not the directory holding it.
                shutil.rmtree(self.root / ".cache", ignore_errors=True)
                result = self.run_harness(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(self.CACHE_FLAG, self.recorded_argv("phpcs"))

    def test_every_entry_point_passes_the_parallel_flag(self) -> None:
        for args in self.COMMANDS:
            with self.subTest(command=" ".join(args)):
                result = self.run_harness(*args)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(self.PARALLEL_FLAG, self.recorded_argv("phpcs"))


class ReadmeCheckTest(unittest.TestCase):
    """`bin/harness readme check` — the hand-typed facts, read back from the header.

    The `compat` region is generated and cannot drift. The badges and
    `readme.txt` are typed by a person, and nothing compared them until this
    command existed: `docs/TEXT-TASKS.md` found a version badge at 1.1.5 while
    the plugin was 1.2.0, and closed it by hand. This is the machine that keeps
    it closed on the push, in the runtime, with no dependency on the generator.
    """

    HEADER = (
        "<?php\n/**\n * Plugin Name: Fixture\n * Version: 1.2.0\n"
        " * Requires at least: 6.2\n * Tested up to: 7.1\n * Requires PHP: 8.1\n"
        " * License: GPL-2.0-or-later\n * Text Domain: fixture\n */\n"
    )

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        site = Path(tmp.name)
        (site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        self.root = site / "wp-content/plugins/fixture"
        self.root.mkdir(parents=True)
        (self.root / "fixture.php").write_text(self.HEADER, encoding="utf-8")
        (self.root / ".wordpress-org").mkdir()
        (self.root / ".wordpress-org/banner-1544x500.png").write_bytes(b"png")
        sync_project(Project.load(self.root))

    def run_harness(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, HARNESS_BACKEND="host")
        return subprocess.run(
            [str(self.root / "bin/harness"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=60,
            env=env,
        )

    def add_badge(
        self, slug: str, value: str, target: str = "https://example.test/"
    ) -> None:
        readme = self.root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8")
            + f"\n[![b](https://img.shields.io/badge/{slug}-{value}-21759b)]({target})\n",
            encoding="utf-8",
        )

    def append(self, text: str) -> None:
        readme = self.root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8") + text, encoding="utf-8"
        )

    def test_a_table_without_a_separator_row_is_a_finding(self) -> None:
        # The alignment row is what turns the pipes into cells. Without it the
        # reader gets the table as a paragraph.
        self.append("\n| Command | What it does |\n| npm run zip | the archive |\n")
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[ST5]", result.stderr)

    def test_the_generated_development_table_is_not_a_finding(self) -> None:
        # The synced skeleton carries a real table; `ST5` must not mistake it for
        # a defect. This is the green case the check needs to leave alone.
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_features_bullet_without_a_bold_lead_in_is_a_finding(self) -> None:
        self.append("\n## Features\n\n- Update Flow chains edits.\n")
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[PR2]", result.stderr)

    def test_an_image_that_does_not_resolve_is_a_finding(self) -> None:
        # A hero image and a badge are what this covers: a path that resolves to
        # nothing is a broken icon where the project's icon was meant to be.
        self.append('\n<img src="assets/img/icon-256x256.png" height="160" />\n')
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[LK1]", result.stderr)

    def test_an_image_that_resolves_is_silent(self) -> None:
        (self.root / "assets/img").mkdir(parents=True)
        (self.root / "assets/img/icon-256x256.png").write_bytes(b"png")
        self.append('\n<img src="assets/img/icon-256x256.png" height="160" />\n')
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_link_with_an_empty_target_is_a_finding(self) -> None:
        # A badge a reader can see and cannot follow: the defect that lived in
        # updatronix-pro's version badge until `[LK2]` was implemented.
        self.add_badge("version", "1.2.0", target="")
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[LK2]", result.stderr)

    def test_a_synced_project_has_no_findings(self) -> None:
        # The skeleton seeds the compat region and sync fills it from the
        # header, so a project with nothing hand-typed announces nothing wrong.
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("no findings", result.stdout)

    def test_a_version_badge_left_behind_is_a_finding(self) -> None:
        # The exact defect P11 found in updatronix. The synced skeleton already
        # carries the version badge, so the test moves it rather than appending
        # a second one -- the first match is the one the check reads.
        readme = self.root / "README.md"
        readme.write_text(
            readme.read_text(encoding="utf-8").replace(
                "badge/version-1.2.0", "badge/version-1.1.5"
            ),
            encoding="utf-8",
        )
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[DR5]", result.stderr)
        self.assertIn("1.1.5", result.stderr)

    def test_a_matching_badge_is_silent(self) -> None:
        self.add_badge("version", "1.2.0")
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_url_encoded_php_badge_compares(self) -> None:
        # shields.io writes `8.1+` as `8.1%2B`. A check that read that literally
        # would report drift on every project carrying a PHP badge.
        self.add_badge("PHP", "8.1%2B")
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_a_stable_tag_that_disagrees_is_a_finding(self) -> None:
        (self.root / "readme.txt").write_text(
            "=== Fixture ===\nStable tag: 1.1.0\nRequires at least: 6.2\n"
            "Tested up to: 7.1\nRequires PHP: 8.1\n",
            encoding="utf-8",
        )
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[DR7]", result.stderr)

    def test_a_readme_txt_without_a_stable_tag_is_a_finding(self) -> None:
        # The comparison above only sees what the file declares. Six themes
        # declared no tag at all, so it saw nothing; the tag is part of the
        # header block WordPress.org parses, and absence is a finding.
        (self.root / "readme.txt").write_text(
            "=== Fixture ===\nRequires at least: 6.2\nTested up to: 7.1\n"
            "Requires PHP: 8.1\n",
            encoding="utf-8",
        )
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[DR7]", result.stderr)
        self.assertIn("no 'Stable tag'", result.stderr)

    def test_a_missing_region_is_reported(self) -> None:
        (self.root / "README.md").write_text(
            "# Fixture\n\nNothing else.\n", encoding="utf-8"
        )
        result = self.run_harness("readme", "check")
        self.assertEqual(result.returncode, 1)
        self.assertIn("[ST3]", result.stderr)


class DoctorToolProbeTest(unittest.TestCase):
    """`doctor`'s tool table comes back from one crossing, `MISS` included.

    Twelve crossings became one, so what has to be shown is that the batch
    reports the same six facts — and in particular that a tool which is absent
    still prints `MISS` rather than an empty line, because "absent" and
    "answered nothing" would otherwise read the same.
    """

    TOOLS = ("php", "composer", "wp", "node", "npm", "git")

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        site = Path(tmp.name)
        (site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        root = site / "wp-content/plugins/fixture"
        root.mkdir(parents=True)
        (root / "fixture.php").write_text(
            "<?php\n/**\n * Plugin Name: Fixture\n * Requires PHP: 8.1\n"
            " * Text Domain: fixture\n */\n",
            encoding="utf-8",
        )
        self.root = root
        sync_project(Project.load(root))

    def tool_lines(self) -> list[str]:
        """The tool table from a real `doctor`, run on the host backend."""
        env = dict(os.environ, HARNESS_BACKEND="host")
        result = subprocess.run(
            [str(self.root / "bin/harness"), "doctor"],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        start = result.stdout.index("tools in the")
        end = result.stdout.find("==>", start + 1)
        block = result.stdout[start:end].splitlines()
        # The slice carries the next section's escape prefix, and the header its
        # own; take the lines that are a probe result and nothing else.
        return [line for line in block if re.match(r"^\s+(ok|MISS)\s+\S", line)]

    def test_the_batch_reports_all_six_tools_exactly_once(self) -> None:
        lines = self.tool_lines()
        self.assertEqual(len(lines), 6, lines)
        self.assertEqual([line.split()[1] for line in lines], list(self.TOOLS))

    def test_an_absent_tool_still_says_miss(self) -> None:
        lines = self.tool_lines()
        for line in lines:
            fields = line.split()
            if fields[0] == "ok":
                self.assertGreater(len(fields), 2, f"an 'ok' with no version: {line!r}")
        missing = [line for line in lines if line.split()[0] == "MISS"]
        if not missing:
            self.skipTest("every probe tool is installed on this host")
        for line in missing:
            self.assertIn(line.split()[1], self.TOOLS)


class ReEntryContractTest(unittest.TestCase):
    """The entry point's knob list, derived from the file rather than trusted.

    ADR 0031 forwards the `HARNESS_*` knobs explicitly, because `ddev exec` does
    not carry arbitrary host variables into the container. The failure that list
    exists to prevent is a knob *added later* and not named at the entry point:
    inside the container it would read as unset while the host still exports it,
    and the gate would quietly judge something else. So the list is checked
    against the file, not against a second copy of itself.
    """

    TOKEN_RE = re.compile(r"\bHARNESS_[A-Z0-9_]+\b")

    # Consumed on the outer side, and deliberately *not* forwarded: the inner
    # runtime has to resolve to `host`, and `IS_DDEV_PROJECT` is its signal.
    # Knobs the outer process owns alone. `HARNESS_BACKEND` decides whether
    # the runtime re-enters at all, so forwarding it would defeat the
    # mechanism. `HARNESS_WP_AUTH_COOKIE` is defined (never read) inside
    # `cmd_visual` -- the one host-side command that skips the re-entry --
    # as the cart fixture's minted session handed to the browser tool; the
    # container never sees it because the browser never runs there.
    OUTER_ONLY = {"HARNESS_BACKEND", "HARNESS_WP_AUTH_COOKIE"}

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")

    def forwarded(self) -> set[str]:
        # The list is the tokens between `for knob in` and that statement's
        # `; do`. Reading up to `\ndone\n` instead found the first *unindented*
        # `done` in the file — four thousand lines later — so the "forwarded"
        # set was the whole rest of the runtime, including the very knobs the
        # test exists to catch. The loop's own `done` is tab-indented, which is
        # what made the tautology invisible; the extraction is now pinned to
        # the one statement, and the assertion below keeps it there.
        block = self.text[self.text.index("for knob in ") :]
        return set(self.TOKEN_RE.findall(block[: block.index("; do")]))

    def test_the_forwarded_list_is_one_statement(self) -> None:
        # Anti-tautology (DESIGN 5): an extraction that swallows the rest of
        # the file makes every later assertion true. The forward list is a
        # single `for … in …; do` statement, a few hundred bytes at most.
        block = self.text[self.text.index("for knob in ") :]
        self.assertLess(block.index("; do"), 400)

    def test_every_knob_the_runtime_reads_is_forwarded(self) -> None:
        # Constants the runtime *defines* are not knobs anyone exports.
        constants = {
            match.group(1)
            for line in self.text.splitlines()
            if (match := re.match(r"^(HARNESS_[A-Z0-9_]+)=", line))
        }
        needed = set(self.TOKEN_RE.findall(self.text)) - constants - self.OUTER_ONLY
        self.assertEqual(
            needed - self.forwarded(),
            set(),
            "these are read inside the runtime but not forwarded into the "
            "container, so they would read as unset there",
        )

    def test_help_is_answered_without_crossing(self) -> None:
        # `help` crosses nothing, and needing DDEV up to print the usage text
        # would be a regression bought with a speedup.
        main = self.text[self.text.index("main() {") :]
        guard = main[: main.index("case \"$command\" in\n\t\"\") usage")]
        self.assertIn('"" | -h | --help | help) ;;', guard)
        self.assertIn('*) _reenter_in_container "$@" ;;', guard)


class ReEntryInvocationTest(unittest.TestCase):
    """What the re-entry hands `ddev`: the argument vector and the environment.

    The end-to-end proof is a real `doctor` against a real project (ADR 0031).
    This is the part a fixture can hold without a container: that the argv goes
    through unchanged — quotes and spaces included — and that the knobs arrive
    inside, by way of a `ddev` stub first on PATH that records both.
    """

    CONTAINER_DIR = "/var/www/html/probe"

    @classmethod
    def setUpClass(cls) -> None:
        body, _, _ = RUNTIME.read_text(encoding="utf-8").rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.lib = cls.root / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

        cls.bin = cls.root / "bin"
        cls.bin.mkdir()
        stub = cls.bin / "ddev"
        stub.write_text(
            "#!/usr/bin/env bash\n"
            'printf "%s\\n" "$@" > "$DDEV_ARGV"\n',
            encoding="utf-8",
        )
        stub.chmod(0o755)

        cls.wp_root = cls.root / "site"
        cls.wp_root.mkdir()
        (cls.wp_root / "wp-load.php").write_text("<?php\n", encoding="utf-8")

    def reenter(
        self, *args: str, backend: str = "ddev", extra: dict | None = None
    ) -> subprocess.CompletedProcess:
        script = (
            'source "$LIB"\n'
            'WP_ROOT="$WP_ROOT_DIR"\n'
            'PROJECT_CONTAINER_DIR="$CONTAINER_DIR"\n'
            'BACKEND="$BACKEND_KIND"\n'
            '_reenter_in_container "$@"\n'
            'printf "did not re-enter\\n"\n'
        )
        env = dict(
            os.environ,
            PATH=f"{self.bin}:{os.environ['PATH']}",
            LIB=str(self.lib),
            WP_ROOT_DIR=str(self.wp_root),
            CONTAINER_DIR=self.CONTAINER_DIR,
            BACKEND_KIND=backend,
            DDEV_ARGV=str(self.root / "ddev.argv"),
        )
        env["HARNESS_ZIP_KEEP"] = "1"
        env.update(extra or {})
        return subprocess.run(
            ["bash", "-c", script, "reenter", *args],
            capture_output=True,
            text=True,
            env=env,
            timeout=60,
        )

    def recorded(self, name: str) -> list[str]:
        path = self.root / name
        return path.read_text().splitlines() if path.exists() else []

    def test_the_argument_vector_goes_through_unchanged(self) -> None:
        args = ("lint:files", "a b.php", "it's.php", 'he"llo.php', "")
        result = self.reenter(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.recorded("ddev.argv")[-len(args) :], list(args))
        self.assertEqual(
            self.recorded("ddev.argv")[:-len(args)],
            [
                "exec",
                "-q",
                "--raw",
                "-d",
                self.CONTAINER_DIR,
                "--",
                "env",
                "IS_DDEV_PROJECT=true",
                "HARNESS_ZIP_KEEP=1",
                "bash",
                f"{self.CONTAINER_DIR}/bin/harness",
            ],
        )

    def test_every_forwarded_knob_reaches_the_argv(self) -> None:
        # `ddev exec` carries no arbitrary host variables into the container, so
        # the only way a knob gets in is by being named in the argv. That is the
        # whole reason the list exists.
        knobs = {
            "HARNESS_MUTATION_BASE": "base",
            "HARNESS_COVERAGE_TIMEOUT": "90",
            "HARNESS_COUNTERFACTUAL_MAX": "3",
            "HARNESS_COUNTERFACTUAL_LOCK_WAIT": "7",
            "HARNESS_DIST_ARCHIVE": "vendor/v",
            "HARNESS_ZIP_KEEP": "1",
            "WP_MULTISITE": "1",
        }
        result = self.reenter("doctor", extra=knobs)
        self.assertEqual(result.returncode, 0, result.stderr)
        argv = self.recorded("ddev.argv")
        for name, value in knobs.items():
            with self.subTest(knob=name):
                self.assertIn(f"{name}={value}", argv)
        self.assertIn("IS_DDEV_PROJECT=true", argv)

    def test_a_non_container_backend_never_re_enters(self) -> None:
        (self.root / "ddev.argv").unlink(missing_ok=True)
        result = self.reenter("doctor", backend="host")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("did not re-enter", result.stdout)
        self.assertEqual(self.recorded("ddev.argv"), [])


PHPUNIT_STUB = """#!/usr/bin/env bash
if [[ "${1:-}" == "--version" ]]; then printf 'PHPUnit 9.6.36\\n'; exit 0; fi
dir=""
for arg in "$@"; do
	case "$arg" in
		--coverage-xml=*) dir="${arg#--coverage-xml=}" ;;
	esac
done
[[ -n "$dir" ]] || { printf 'no --coverage-xml\\n' >&2; exit 2; }
mkdir -p "$dir"
printf '<coverage/>' >"$dir/index.xml"
printf 'pass\\n' >>"$PHPUNIT_LOG"
exit 0
"""

# Just enough of `php` for the coverage machinery: `-m` answers "pcov is here"
# so the driver is chosen without an image, `-r` answers the version probe the
# key runs, and everything else is the project's PHPUnit. `-d k=v` is two argv
# entries, and dropping only the `-d` leaves `k=v` looking like the script.
PHP_STUB = """#!/usr/bin/env bash
case "${1:-}" in
	-m) printf 'pcov\\nxdebug\\n'; exit 0 ;;
	-r) printf '8.4.0|pcov\\n'; exit 0 ;;
esac
while [[ $# -gt 0 ]]; do
	case "$1" in
		-d) shift 2 ;;
		-*) shift ;;
		*) break ;;
	esac
done
[[ "${1:-}" == "vendor/bin/phpunit" ]] || exit 0
shift
exec "$PHPUNIT_STUB" "$@"
"""


class SharedCoveragePassTest(unittest.TestCase):
    """The two gates share one coverage pass, by key, with a fallback to their own.

    The end-to-end proof is on a real project — a `mutation` run that builds the
    report and a `counterfactual` run that prints "reusing the report already
    built for this tree" and runs no second pass. What a fixture can hold is the
    part that decides whether the reuse is *safe*: that the key moves when the
    tree does, that a reuse needs a marker naming that key, and that a gate with
    no valid artifact still runs its own pass.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        site = Path(tmp.name)
        (site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        root = site / "wp-content/plugins/fixture"
        (root / "inc").mkdir(parents=True)
        (root / "fixture.php").write_text(
            "<?php\n/**\n * Plugin Name: Fixture\n * Requires PHP: 8.1\n"
            " * Text Domain: fixture\n */\n",
            encoding="utf-8",
        )
        (root / "inc/thing.php").write_text("<?php\n", encoding="utf-8")
        (root / "tests/Unit").mkdir(parents=True)
        (root / "tests/Unit/ThingTest.php").write_text("<?php\n", encoding="utf-8")
        self.root = root
        sync_project(Project.load(root))
        self.run_harness("doctor")  # a synced tree first, so the fixture is sane

        (root / ".config").mkdir(parents=True, exist_ok=True)
        (root / ".config/phpunit.xml.dist").write_text(
            "<?xml version='1.0'?><phpunit><coverage><include>"
            "<directory suffix=\".php\">../inc</directory>"
            "</include></coverage></phpunit>",
            encoding="utf-8",
        )
        (root / "vendor/bin").mkdir(parents=True, exist_ok=True)
        self.phpunit = root / "vendor/bin/phpunit"
        self.phpunit.write_text(PHPUNIT_STUB, encoding="utf-8")
        self.phpunit.chmod(0o755)
        stub_bin = root / ".cache/stub-bin"
        stub_bin.mkdir(parents=True, exist_ok=True)
        (stub_bin / "php").write_text(PHP_STUB, encoding="utf-8")
        (stub_bin / "php").chmod(0o755)
        self.stub_bin = stub_bin

        # The runtime the project actually runs, not the template: the template
        # still carries `{{PROJECT_SOURCE_DIRS}}` and the rest, so `_code_paths`
        # answers nonsense and the fixtures above would pass for the wrong
        # reason.
        body, _, _ = (root / "bin/harness").read_text(encoding="utf-8").rpartition(
            'main "$@"'
        )
        self.lib = root / ".cache/runtime.bash"
        self.lib.write_text(body, encoding="utf-8")

    def run_harness(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, HARNESS_BACKEND="host")
        return subprocess.run(
            [str(self.root / "bin/harness"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )

    def gate_coverage(self) -> subprocess.CompletedProcess:
        """One `_gate_coverage` call, the way a gate makes it."""
        script = (
            'source "$LIB"\n'
            'PROJECT_ROOT="$ROOT"\n'
            '_init\n'
            '_coverage_driver\n'
            '_gate_coverage "HEAD" .config/phpunit.xml.dist key-none test ""\n'
            'printf "DIR=%s\\n" "$GATE_COVERAGE_DIR"\n'
        )
        env = dict(
            os.environ,
            HARNESS_BACKEND="host",
            PATH=f"{self.stub_bin}:{os.environ['PATH']}",
            LIB=str(self.lib),
            ROOT=str(self.root),
            PHPUNIT_STUB=str(self.phpunit),
            PHPUNIT_LOG=str(self.root / ".cache/phpunit.log"),
        )
        return subprocess.run(
            ["bash", "-c", script],
            cwd=self.root,
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
        )

    def passes(self) -> list[str]:
        log = self.root / ".cache/phpunit.log"
        return log.read_text().splitlines() if log.exists() else []

    def test_the_second_gate_reuses_the_first_pass(self) -> None:
        first = self.gate_coverage()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(len(self.passes()), 1, self.passes())
        second = self.gate_coverage()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertIn("reusing the report", second.stdout)
        self.assertEqual(len(self.passes()), 1, "the second gate ran PHPUnit again")
        self.assertEqual(
            second.stdout.split("DIR=")[1].strip(),
            first.stdout.split("DIR=")[1].strip(),
        )

    def test_a_changed_source_is_a_different_key(self) -> None:
        self.gate_coverage()
        (self.root / "inc/thing.php").write_text("<?php\n// probe\n", encoding="utf-8")
        again = self.gate_coverage()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("reusing the report", again.stdout)
        self.assertEqual(len(self.passes()), 2, "the edited source was not re-keyed")

    def test_a_changed_test_is_a_different_key(self) -> None:
        # The register's sharpest edge: the report says *which tests* covered
        # each line, so a key built only from the analysed sources would let the
        # second gate read a map from before a test existed.
        self.gate_coverage()
        (self.root / "tests/Unit/ThingTest.php").write_text(
            "<?php\n// probe\n", encoding="utf-8"
        )
        again = self.gate_coverage()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("reusing the report", again.stdout)
        self.assertEqual(len(self.passes()), 2, "the edited test was not re-keyed")

    def test_an_artifact_without_its_marker_is_not_reused(self) -> None:
        first = self.gate_coverage()
        artifact = self.root / str(first.stdout.split("DIR=")[1].strip())
        (artifact / "COMPLETE").unlink()
        again = self.gate_coverage()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("reusing the report", again.stdout)
        self.assertEqual(len(self.passes()), 2, "a markerless artifact was trusted")

    def test_a_marker_naming_another_key_is_not_reused(self) -> None:
        first = self.gate_coverage()
        artifact = self.root / str(first.stdout.split("DIR=")[1].strip())
        (artifact / "COMPLETE").write_text("some-other-key", encoding="utf-8")
        again = self.gate_coverage()
        self.assertEqual(again.returncode, 0, again.stderr)
        self.assertNotIn("reusing the report", again.stdout)
        self.assertEqual(len(self.passes()), 2)


class SharedCoverageContractTest(unittest.TestCase):
    """The properties a fixture cannot reach, read out of the runtime itself."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")

    def body(self, name: str) -> str:
        start = self.text.index(f"\n{name}() {{")
        return self.text[start : self.text.index("\n}\n", start)]

    def test_both_gates_read_the_shared_pass(self) -> None:
        for gate in ("cmd_mutation", "cmd_counterfactual"):
            with self.subTest(gate=gate):
                self.assertIn('_gate_coverage "', self.body(gate))

    def test_neither_gate_deletes_the_shared_location(self) -> None:
        # The cache is an optimisation with a fallback, never a hand-off, and
        # neither gate may remove what the other is about to read.
        for gate in ("cmd_mutation", "cmd_counterfactual"):
            with self.subTest(gate=gate):
                body = self.body(gate)
                self.assertNotIn("GATE_COVERAGE_ROOT", body)
                self.assertNotIn("GATE_COVERAGE_DIR=", body)

    def test_the_marker_is_written_before_the_artifact_is_moved_into_place(self) -> None:
        producer = self.body("_produce_gate_coverage")
        self.assertLess(
            producer.index('>"$staging/COMPLETE"'),
            producer.index('mv -T "$staging" "$shared"'),
            "the marker must exist inside the stage before the rename",
        )
        self.assertIn("mv -T", producer, "the move must not descend into a taken name")

    def test_the_key_names_every_input_the_report_depends_on(self) -> None:
        key = self.body("_gate_coverage_key")
        for needed in (
            "${COVERAGE_DRIVER@Q}",
            "${base@Q}",
            "${changed@Q}",
            "PHP_VERSION",
            "get_loaded_extensions",
            "phpunit --version",
            "md5sum bin/harness",
            "md5sum ${config@Q}",
            # The sources PHPUnit analyses, from the config rather than from
            # `_code_paths`, and the test tree.
            "<directory[^>]*>",
            "find ${scope} ${includes} tests",
        ):
            with self.subTest(input=needed):
                self.assertIn(needed, key)

    def test_the_shared_pass_is_the_stricter_invocation(self) -> None:
        # `counterfactual`'s contract, applied to both: bounded, stdin detached,
        # and the two failure modes told apart.
        producer = self.body("_produce_gate_coverage")
        self.assertIn("timeout ${coverage_timeout}", producer)
        self.assertIn("</dev/null", producer)
        self.assertIn('"$coverage_status" -eq 124', producer)
        self.assertIn('"$coverage_status" -ne 0', producer)

    def test_the_verdict_is_consulted_before_the_pass_it_would_skip(self) -> None:
        # A cached PASS replaces a run, so the check has to come before the run —
        # and the store has to come after it, or a gate would record a verdict it
        # had not reached yet.
        for gate in ("cmd_mutation", "cmd_counterfactual"):
            with self.subTest(gate=gate):
                body = self.body(gate)
                self.assertLess(
                    body.index("_gate_verdict_replay"),
                    body.index('_gate_coverage "'),
                    "a replay must come before the coverage pass it exists to skip",
                )
                self.assertLess(
                    body.index("_gate_verdict_replay"),
                    body.index("_gate_verdict_store"),
                    "the verdict must be read before it is written",
                )

    def test_a_fail_fast_check_still_fires_before_a_cached_verdict(self) -> None:
        # The place is the task: a gate that cannot run at all — no infection
        # binary, no `<coverage>` section — must fail loudly rather than replay a
        # verdict taken when it could.
        body = self.body("cmd_mutation")
        self.assertLess(body.index("vendor/bin/infection"), body.index("_gate_verdict_replay"))
        self.assertLess(body.index("<coverage"), body.index("_gate_verdict_replay"))

    def test_the_invalidation_is_named_where_a_human_reads_it(self) -> None:
        # A suspicious green gate has to be re-runnable without reading the
        # runtime: the command's own help names the one command that discards it.
        self.assertIn("rm -rf .cache/gate-results", self.text)
        self.assertIn("GATE_RESULTS_ROOT=", self.text)


class GateVerdictTest(unittest.TestCase):
    """A stored gate PASS replays — and only for the gate, tool and tree it was taken on.

    A cached PASS replaces a run, so the key is the whole of `_gate_coverage_key`
    plus the gate's name and its tool's version line. Each of those three is
    driven here as a negative: change one and the replay has to refuse. The
    components *inside* the coverage key are the ones `SharedCoveragePassTest`
    already drives — a changed source and a changed test both move it.
    """

    PLUGIN = (
        "<?php\n/**\n * Plugin Name: Fixture\n * Requires PHP: 8.1\n"
        " * Text Domain: fixture\n */\n"
    )

    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        site = Path(cls.tmp.name) / "site"
        site.mkdir(parents=True)
        (site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        project = site / "wp-content/plugins/fixture"
        project.mkdir(parents=True)
        (project / "fixture.php").write_text(cls.PLUGIN, encoding="utf-8")
        sync_project(Project.load(project))
        cls.project = project
        body, _, _ = (project / "bin/harness").read_text(encoding="utf-8").rpartition(
            'main "$@"'
        )
        (project / ".cache").mkdir(parents=True, exist_ok=True)
        cls.lib = project / ".cache/runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def bash(self, script: str) -> str:
        result = subprocess.run(
            ["bash", "-c", f'source "$LIB"; PROJECT_ROOT="$ROOT"; {script}'],
            cwd=self.project,
            capture_output=True,
            text=True,
            env=dict(os.environ, HARNESS_BACKEND="host", LIB=str(self.lib), ROOT=str(self.project)),
            timeout=60,
        )
        return result.stdout + result.stderr

    def replay(self, gate: str, version: str, key: str) -> str:
        return self.bash(
            f'GATE_COVERAGE_KEY={key}; _gate_verdict_replay {gate} "{version}" '
            f'&& echo REPLAYED || echo MISSED'
        )

    def store(self, gate: str, version: str, key: str) -> None:
        self.bash(f'GATE_COVERAGE_KEY={key}; _gate_verdict_store {gate} "{version}"')

    def test_a_stored_pass_replays(self) -> None:
        self.store("mutation", "Infection 0.29", "key-a")
        out = self.replay("mutation", "Infection 0.29", "key-a")
        self.assertIn("REPLAYED", out)
        self.assertIn("already passed on this exact tree", out)
        # And the invalidation is named where a human reads it.
        self.assertIn("rm -rf .cache/gate-results", out)

    def test_no_stored_pass_means_the_gate_runs(self) -> None:
        out = self.replay("mutation", "Infection 0.29", "key-never-stored")
        self.assertIn("MISSED", out)

    def test_another_gate_does_not_replay_it(self) -> None:
        self.store("mutation", "Infection 0.29", "key-b")
        self.assertIn("MISSED", self.replay("counterfactual", "Infection 0.29", "key-b"))

    def test_another_tool_version_does_not_replay_it(self) -> None:
        # The one input the tree does not carry, and the one that decides whether
        # the gate could have run at all.
        self.store("mutation", "Infection 0.29", "key-c")
        self.assertIn("MISSED", self.replay("mutation", "Infection 0.30", "key-c"))
        self.assertIn("MISSED", self.replay("mutation", "", "key-c"))

    def test_another_tree_does_not_replay_it(self) -> None:
        self.store("mutation", "Infection 0.29", "key-d")
        self.assertIn("MISSED", self.replay("mutation", "Infection 0.29", "key-e"))


class PackagingTest(unittest.TestCase):
    """Packaging uses `wp dist-archive`, and checks what it produced.

    It used a hand-written packager because `wp dist-archive` was believed
    uninstallable. That is true of v3, which requires WP-CLI ^3.0, and false of
    v2.0.1, which installs and runs on the 2.12.0 this environment ships — the
    constraint was checked against the wrong version and the conclusion was
    never revisited.

    The packager read `.distignore` so that the two would agree, which is a
    second mechanism that has to be kept in agreement, and it had no way to
    check the archive it had just written. The command does not check either,
    which is why the harness does.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = (
            SOURCES_DIR / "common/runtime/bin__harness"
        ).read_text(encoding="utf-8")
        # The project's Prettier preset spaces inside parentheses, so a source
        # form written as `f( x )` breaks any assertion quoting `f(x)`. The
        # assertions that quote code compare against this instead.
        cls.flat = re.sub(r"\s+", "", cls.text)

    def test_uses_the_official_command(self) -> None:
        self.assertIn("wp dist-archive", self.text)

    def test_installs_it_on_demand_rather_than_documenting_it(self) -> None:
        # The package lands in the container user's home, which `ddev restart`
        # does not preserve. A documented prerequisite is one that gets skipped
        # once and then fails confusingly.
        self.assertIn("wp package install", self.text)
        self.assertIn("DIST_ARCHIVE_PACKAGE", self.text)

    def test_the_hand_written_packager_is_gone(self) -> None:
        self.assertFalse((SOURCES_DIR / "common/runtime/config__zip.js").exists())

    def test_the_runtime_writes_no_packager_of_its_own(self) -> None:
        self.assertNotIn(".config/zip.js", self.text)

    def test_verifies_the_archive_after_building_it(self) -> None:
        # The command reports success over a leaking archive: a `.distignore`
        # line with a leading slash compiles to `*//build/*` and matches
        # nothing, and three Infection artefacts shipped that way.
        body = self.text.split("cmd_zip()", 1)[1].split("\n}", 1)[0]
        self.assertIn("_verify_archive", body)

    def test_plugin_check_excludes_the_directories_that_hang_it(self) -> None:
        # `.cache/` holds the WordPress test stack `setup` installs -- 219 MB
        # and 4774 files on updatronix -- and Plugin Check walks all of it, so
        # `bin/harness pcp` never returned on a provisioned project. The same
        # command with `.cache` excluded finishes in under two minutes and
        # passes. Playwright's `artifacts/` and `test-results/`, and the
        # archive `bin/harness zip` leaves at the project root, are the same
        # kind of development artefact.
        body = self.text.split("cmd_pcp()", 1)[1].split("\n}", 1)[0]
        for directory in (".cache", "artifacts", "test-results"):
            self.assertIn(directory, body, directory)
        # The archive the walk leaves at the project root, named by the same fact
        # `cmd_zip` names it with -- which is the project directory by default and
        # `.harness/archive` where a project declares one.
        self.assertIn("${PROJECT_ARCHIVE_NAME}.zip", body)

    def test_verification_is_anchored_to_the_archive_root(self) -> None:
        # The archive root is the project directory name. Without anchoring,
        # `<slug>/build/` and `<slug>/assets/build/` cannot be told apart --
        # the same defect that made the ignore list unreliable, so repeating it
        # in the check would prove nothing.
        self.assertIn('prefix="${PROJECT_ARCHIVE_NAME}/"', self.text)

    def test_refuses_an_empty_archive(self) -> None:
        self.assertIn("is empty or unreadable", self.text)

    def test_the_verifier_names_the_paths_it_checked(self) -> None:
        # W19: `test-results/` and `artifacts/` were absent from both lists, so
        # the archive shipped them while the success line still read "no
        # development files". Adding the entries is half the fix; the other half
        # is that the check says what it looked for, so the next missing entry is
        # visible instead of silent.
        self.assertIn("development paths checked", self.text)
        for entry in ("'test-results/'", "'artifacts/'", "'test-results'", "'artifacts'"):
            self.assertIn(entry, self.text)
        self.assertIn("_ARCHIVE_NEVER_AT_ROOT[*]", self.text)
        self.assertIn("_ARCHIVE_NEVER_ANYWHERE[*]", self.text)

    def test_the_verifier_names_the_stray_files_too(self) -> None:
        # The three tracked files the owner decided to keep in their repositories
        # and out of every archive are checked by name, not by extension.
        for entry in (
            "'screenshot-min.png'",
            "'generatepress-settings-all-2025-06-12.json'",
            "'generatepress-settings-all-2025-11-26.json'",
        ):
            self.assertIn(entry, self.text)

    # --- a project that ships its vendor tree ------------------------------
    #
    # `vendor/` was on the never-ship list because thirteen projects required
    # nothing but the platform, so `vendor/` was 176 MB of PHPStan, PHPCS and
    # PHPUnit. A project that requires a package is the opposite case: `vendor/`
    # is the dependency, and four behaviours flip with it. Each of the four was
    # measured to matter -- the prune alone is what made a theme's vendored
    # library ship only by accident, and the same accident dropped 17 entries of
    # that library from the archive on the `HARNESS_ZIP_KEEP=1` path the release
    # workflow used.

    def never_at_root(self) -> str:
        """The literal never-ship list, before the conditional append."""
        return self.text.split("_ARCHIVE_NEVER_AT_ROOT=(", 1)[1].split("\n)", 1)[0]

    def body_of(self, function: str) -> str:
        return self.text.split(f"{function}() {{", 1)[1].split("\n}\n", 1)[0]

    def test_the_token_is_rendered_into_the_runtime(self) -> None:
        # "1"/"0" rather than a word: four places compare it, and a template
        # that renders a phrase into a string the shell then compares is how
        # `_require_test_layer`'s sentence once got run as a command.
        self.assertIn('PROJECT_SHIPS_VENDOR="{{PROJECT_SHIPS_VENDOR}}"', self.text)

    def test_vendor_leaves_the_never_ship_list_when_the_project_ships_it(self) -> None:
        # In the literal it would refuse a correct archive for being correct,
        # which is how a check gets switched off.
        self.assertNotIn("'vendor/'", self.never_at_root())
        self.assertIn("_ARCHIVE_NEVER_AT_ROOT+=('vendor/')", self.flat)

    def test_the_prune_keeps_a_shipped_vendor(self) -> None:
        # The walk has to see it. An archive that omits a shipped dependency is
        # a broken release, and `dist-archive` cannot be told to include one
        # directory it was told to exclude.
        body = self.body_of("_prune_before_packaging")
        self.assertIn("candidates=(node_modules)", body)
        self.assertIn("candidates+=(vendor)", body)
        self.assertIn("PROJECT_SHIPS_VENDOR", body)

    def test_the_archive_stages_a_runtime_only_vendor(self) -> None:
        # `.distignore` cannot express this: the difference between the two
        # `vendor/` trees is not a path but Composer's `dev` flag inside a file
        # they share. So the tree is rebuilt rather than filtered.
        self.assertIn("_stage_runtime_vendor", self.body_of("cmd_zip"))

        stage = self.body_of("_stage_runtime_vendor")
        self.assertIn("composer install --no-dev", stage)
        self.assertIn("--classmap-authoritative", stage)
        # A project's Composer scripts are development commands, and `bin/harness`
        # calling them mid-`zip` is how a packaging step recurses into itself.
        self.assertIn("--no-scripts", stage)
        # The same escape hatch the prune honours, with the same meaning: the
        # caller has already prepared the tree.
        self.assertIn("HARNESS_ZIP_KEEP", stage)

    def test_the_staged_tree_is_removed_before_the_development_one_returns(self) -> None:
        # Order matters. The reverse leaves the development tree in the stash
        # behind a runtime one, and `bin/harness lint` fails afterwards because
        # `vendor/bin/phpcs` is gone -- a packaging command that breaks the
        # toolchain it was run from.
        restore = self.body_of("_restore_after_packaging")
        self.assertLess(
            restore.index('rm -rf "$PROJECT_ROOT/vendor"'),
            restore.index('mv "$_ZIP_STASH/$name"'),
        )

    def test_the_shipped_vendor_is_checked_against_composers_own_dev_flag(self) -> None:
        # On the `HARNESS_ZIP_KEEP=1` path nothing is staged, so the verifier is
        # the only thing between a development tree and a published archive.
        # `installed.json`'s `dev` flag comes from the decision that produced the
        # tree, so it cannot disagree with it, unlike a list of package names
        # kept here and reconciled against fourteen manifests.
        body = self.body_of("_verify_shipped_vendor")
        self.assertIn("vendor/autoload.php", body)
        self.assertIn("installed.json", body)
        self.assertIn('"dev"', body)
        self.assertIn("false", body)
        # A runtime dependency that ships a binary populates `vendor/bin` under
        # `--no-dev` too. Asserting its absence would fail a correct archive.
        self.assertNotIn("vendor/bin", body)

    def test_the_shipped_vendor_check_runs_only_for_a_project_that_ships_one(self) -> None:
        verifier = self.body_of("_verify_archive")
        self.assertIn("PROJECT_SHIPS_VENDOR", verifier)
        self.assertIn("_verify_shipped_vendor", verifier)
        # `if`, not `[[ … ]] && …`: the `&&` form returns 1 when the test fails,
        # and `set -e` turns that into an exit from the middle of an archive
        # verification that had found nothing wrong.
        self.assertNotIn('== "1" ]] && _verify_shipped_vendor', self.flat)

    def test_a_leak_says_when_nothing_was_pruned(self) -> None:
        # Removing the `.distignore` lines does not remove the protection for a
        # project that does not ship vendor -- it moves it from a silent
        # exclusion to a loud refusal, and only on the path where nothing was
        # moved aside. The message has to say which of the two did not happen.
        verifier = self.body_of("_verify_archive")
        self.assertIn("HARNESS_ZIP_KEEP", verifier)
        self.assertIn("nothing was moved aside", verifier)

    # --- the name of the artifact ------------------------------------------
    #
    # `wp dist-archive` roots the archive at `basename(realpath($path))` and has
    # no flag for it, so the archive's directory is the project's directory
    # unless the tree is staged under another name. One project needs that: the
    # deployed theme directory is `holdmywp` while the checkout here is
    # `holdmywp-theme`, and the updater's asset filter names `holdmywp.zip`.
    #
    # Every place the old hardcoded `${PROJECT_SLUG}` appears is a place that
    # would have gone on producing a correctly-built archive under the wrong
    # name, so each is asserted rather than assumed.

    def test_the_archive_name_is_rendered_into_the_runtime(self) -> None:
        self.assertIn('PROJECT_ARCHIVE_NAME="{{PROJECT_ARCHIVE_NAME}}"', self.text)
        self.assertIn("PROJECT_ARCHIVE_NAME", self.body_of("cmd_zip"))

    def test_the_archive_is_named_for_the_declaration_not_the_slug(self) -> None:
        body = self.body_of("cmd_zip")
        self.assertIn('local archive="${PROJECT_ARCHIVE_NAME}.zip"', body)
        self.assertNotIn('${PROJECT_SLUG}.zip', body)

    def test_the_verifier_anchors_to_the_archive_name(self) -> None:
        # The only check that inspects the archive's contents. Anchoring it to
        # the slug would make every entry below miss, and the verifier would
        # report "none of the development paths checked" over an archive it
        # never looked at.
        verifier = self.body_of("_verify_archive")
        self.assertIn('prefix="${PROJECT_ARCHIVE_NAME}/"', verifier)

    def test_the_walk_is_rooted_where_the_declaration_says(self) -> None:
        self.assertIn("_stage_archive_root", self.body_of("cmd_zip"))
        stage = self.body_of("_stage_archive_root")
        # Guarded on the names differing, so the ordinary path never copies.
        self.assertIn("PROJECT_ARCHIVE_NAME", stage)
        self.assertIn("PROJECT_SLUG", stage)
        # A hardlink farm: instant, no space, and nothing in the walk writes.
        self.assertIn("cp -al", stage)
        # Skipped by name rather than by `.distignore`, because the walk is what
        # these two are 2.2 GB of.
        for skipped in (".git", "node_modules"):
            self.assertIn(skipped, stage)
        self.assertIn("_ZIP_STAGED_ROOT=", stage)
        # It installs the trap itself. Under `HARNESS_ZIP_KEEP=1` the prune and
        # the vendor staging both return before setting one, and this can then be
        # the only thing that left a directory of hard links beside the project.
        self.assertIn("trap '_restore_after_packaging' EXIT INT TERM", stage)

    def test_the_staged_tree_is_handed_to_the_packager(self) -> None:
        body = self.body_of("cmd_zip")
        self.assertIn('local target="."', body)
        self.assertIn('target="$_ZIP_STAGED_TARGET"', body)
        self.assertIn('wp dist-archive "$target" "$archive"', body)

    def test_the_staged_tree_is_handed_over_by_a_relative_path(self) -> None:
        # Every backend lands with the project as its working directory, and a
        # host-absolute path is not a path the container has. The first version
        # of this handed `dist-archive` `/home/.../archive-root/holdmywp` and it
        # answered `Error: Provided path is not a directory.` from inside DDEV.
        stage = self.body_of("_stage_archive_root")
        self.assertIn('_ZIP_STAGED_TARGET="../', stage)
        # The host path is kept only for removing the farm.
        self.assertIn('_ZIP_STAGED_ROOT="$stage"', stage)
        self.assertIn('_ZIP_STAGED_TARGET=""', self.body_of("_restore_after_packaging"))

    def test_the_staged_tree_is_not_kept_by_the_keep_flag(self) -> None:
        # `HARNESS_ZIP_KEEP` means "the tree is already prepared". This is not
        # preparation: it is the name of the artifact, and skipping it would
        # build a correct archive under the wrong name.
        stage = self.body_of("_stage_archive_root")
        self.assertNotIn("HARNESS_ZIP_KEEP", stage)

    def test_the_pot_is_made_with_the_projects_own_slug(self) -> None:
        # `make-pot` defaults `--slug` to the source directory's basename, and
        # the POT's `Report-Msgid-Bugs-To` is built from it:
        # `https://wordpress.org/support/theme/<slug>`. This project's directory
        # is not the name it is distributed under, so the committed .pot could
        # not be reproduced from this checkout -- regenerating rewrote that URL to
        # the checkout's name, and regenerating on the other checkout rewrote it
        # back. One declaration, `.harness/archive`, three uses: the archive's
        # file name, its root directory, and this.
        body = self.body_of("cmd_pot")
        self.assertIn('--slug="$PROJECT_ARCHIVE_NAME"', body)

    def test_the_archive_is_read_through_the_backend(self) -> None:
        # `has_tool` resolves a tool through the backend, so the tool it gates has
        # to run there too. It read the archive with a local
        # `unzip -Z1 "$archive"` and gated it on a backend `has_tool unzip`: a
        # container with `unzip` and a host without one passed the guard and then
        # failed to read the file, and the failure read "the archive is empty or
        # unreadable" -- naming the artifact rather than the tool.
        verifier = self.body_of("_verify_archive")
        self.assertIn('run_sh "unzip -Z1', verifier)
        self.assertNotIn('$(unzip -Z1', verifier)
        # By name, not by host path: inside a container `$archive` names a file
        # that is not there. The host path stays for the existence test above it,
        # which does run locally.
        self.assertIn('archive_name="${archive##*/}"', verifier)
        self.assertIn('[[ -f "$archive" ]]', verifier)

        shipped = self.body_of("_verify_shipped_vendor")
        self.assertIn('run_sh "unzip -p', shipped)
        self.assertNotIn('$(unzip -p', shipped)

    def test_the_staged_tree_is_removed_before_the_pruned_dirs_return(self) -> None:
        # `node_modules` goes back into `PROJECT_ROOT`, and the staged tree
        # lives in the same stash. Removing the farm first keeps the two from
        # being confused for each other.
        restore = self.body_of("_restore_after_packaging")
        self.assertLess(
            restore.index('rm -rf "${_ZIP_STAGED_ROOT%/*}"'),
            restore.index('mv "$_ZIP_STASH/$name"'),
        )


TABLE_ROW_RE = re.compile(r"^\| (.*?) \| (.*?) \| (.*?) \|$")


def counterfactual_pairs(text: str) -> list[tuple[str, str]]:
    """The pattern/twin list, in the order the substitution uses it."""
    body = text[text.index("_counterfactual_patterns() {"):]
    listing = body[
        body.index("cat <<'EOF'") + len("cat <<'EOF'"):body.index("EOF\n}") + len("EOF")
    ]
    lines = [line for line in listing.splitlines() if line.strip()]
    return list(zip(lines[0::2], lines[1::2]))


class CounterfactualPatternTableTest(unittest.TestCase):
    """The substitution list is published where the code is written.

    `test-author` tells an author to classify every survivor, and an author
    cannot classify a substitution they have not seen. The table in the skill is
    the list; this is what keeps the two from drifting apart, because a pattern
    added to the runtime and not to the table is a mutation nobody was told
    about.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.pairs = counterfactual_pairs(RUNTIME.read_text(encoding="utf-8"))
        cls.skill = (SOURCES_DIR / "skills/test-author/SKILL.md").read_text(
            encoding="utf-8"
        )

    def table_rows(self) -> list[tuple[str, str, str]]:
        # The skill carries other tables (the step-five verdicts, the suite
        # choice), so the parse is anchored on its own heading and stops at the
        # next one.
        start = self.skill.index("## What `counterfactual` does to a changed line")
        section = self.skill[start:self.skill.index("\n## ", start + 1)]
        rows: list[tuple[str, str, str]] = []
        for line in section.splitlines():
            match = TABLE_ROW_RE.match(line.strip())
            if not match:
                continue
            # Cells escape a literal pipe as `\|`, which is how the `||`
            # pattern survives markdown's cell delimiter.
            cells = tuple(
                cell.replace("\\|", "|").strip().strip("`")
                for cell in match.groups()
            )
            if cells[0].startswith("---") or cells[0] == "the line contains":
                continue
            rows.append(cells)
        return rows

    def test_the_skill_publishes_every_pattern_in_the_order_they_apply(self) -> None:
        rows = self.table_rows()
        self.assertTrue(rows, "the substitution table is missing from the skill")
        published = [(row[0], row[1]) for row in rows]
        self.assertEqual(
            published,
            self.pairs,
            "the table in test-author/SKILL.md and _counterfactual_patterns disagree; "
            "the list is ordered and first match wins, so the order is part of it",
        )

    def test_every_row_names_a_shape_where_the_twin_differs(self) -> None:
        # A row whose twin is equivalent on every operand is the finding the
        # register G3 exists for, and it still has to say so rather than leave
        # the cell blank.
        for pattern, twin, shape in self.table_rows():
            self.assertTrue(
                shape.strip(),
                f"the row for {pattern!r} -> {twin!r} names no operand shape",
            )


if __name__ == "__main__":
    unittest.main()


class CounterfactualRecoveryBehaviourTest(unittest.TestCase):
    """The rendered runtime, run for real, against a seeded journal.

    Structural tests cannot show that the recovery works: it edits a file, and
    the only way to know is to let it. These render the runtime into a fixture
    project — no PHP, no PHPUnit, no WordPress — seed the state a killed run
    leaves behind, and run `bin/harness doctor` and `bin/harness counterfactual`
    as a subprocess. The counterfactual stops at "no PHPUnit config" long after
    the recovery it does first, which is the point: the repair cannot depend on
    the suite the killed run never finished.
    """

    PRE_IMAGE = "$x = ( (bool) $value ? 1 : 0 );"
    SUBSTITUTED = "$x = ( (int) $value ? 1 : 0 );"
    JOURNAL = ".cache/counterfactual-journal"
    SOURCE = "inc/core.php"

    @classmethod
    def setUpClass(cls) -> None:
        # The tree every test starts from, built and validated **once**.
        #
        # The fixture is identical for all thirteen tests until a test seeds it,
        # and `doctor` on the same tree is the same check however many times it
        # runs — so it ran thirteen times, thirteen `bash` starts each parsing
        # the 166 KB runtime, for nothing the first had not already said.
        # Building it once and copying it per test keeps the check and removes
        # the repetition.
        cls._template = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._template.cleanup)
        site = Path(cls._template.name)
        (site / "wp-load.php").write_text("<?php\n", encoding="utf-8")
        root = site / "wp-content/plugins/fixture"
        (root / "inc").mkdir(parents=True)
        (root / "fixture.php").write_text(
            "<?php\n/**\n * Plugin Name: Fixture\n * Requires PHP: 8.1\n"
            " * Text Domain: fixture\n */\n",
            encoding="utf-8",
        )
        sync_project(Project.load(root))
        # A synced tree first, so the fixture is sane.
        subprocess.run(
            [str(root / "bin/harness"), "doctor"],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=120,
            env=dict(os.environ, HARNESS_BACKEND="host"),
        )

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        shutil.copytree(
            Path(self._template.name) / "wp-content", self.site / "wp-content"
        )
        self.root = self.site / "wp-content/plugins/fixture"

    def run_harness(self, *args: str) -> subprocess.CompletedProcess:
        env = dict(os.environ, HARNESS_BACKEND="host")
        return subprocess.run(
            [str(self.root / "bin/harness"), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
        )

    def seed(
        self,
        *,
        current: str,
        mutated: str,
        original: str,
        path: str | None = None,
        at: int = 1,
    ) -> None:
        """A tree, and a journal, as a run killed mid-substitution leaves them."""
        source = self.root / (path or self.SOURCE)
        source.parent.mkdir(parents=True, exist_ok=True)
        source.write_text(current + "\n", encoding="utf-8")
        journal = self.root / self.JOURNAL
        journal.parent.mkdir(parents=True, exist_ok=True)
        journal.write_text(
            f"{path or self.SOURCE}\n{at}\n{mutated}\n{original}\n", encoding="utf-8"
        )

    def read(self, path: str | None = None) -> str:
        return (self.root / (path or self.SOURCE)).read_text(encoding="utf-8")

    def test_the_next_run_restores_what_a_killed_run_left(self) -> None:
        self.seed(
            current=self.SUBSTITUTED, mutated=self.SUBSTITUTED, original=self.PRE_IMAGE
        )
        result = self.run_harness("counterfactual")
        self.assertIn("restored", result.stdout + result.stderr)
        self.assertEqual(self.read(), self.PRE_IMAGE + "\n")
        self.assertFalse((self.root / self.JOURNAL).exists())

    def test_the_repair_is_idempotent(self) -> None:
        self.seed(
            current=self.SUBSTITUTED, mutated=self.SUBSTITUTED, original=self.PRE_IMAGE
        )
        self.run_harness("counterfactual")
        again = self.run_harness("counterfactual")
        self.assertNotIn("restored", again.stdout + again.stderr)
        self.assertEqual(self.read(), self.PRE_IMAGE + "\n")
        self.assertFalse((self.root / self.JOURNAL).exists())

    def test_a_run_that_put_the_line_back_is_not_an_alarm(self) -> None:
        # Killed after the restore and before the journal was removed — the
        # window the trap cannot close, because the trap is what was killed.
        self.seed(
            current=self.PRE_IMAGE, mutated=self.SUBSTITUTED, original=self.PRE_IMAGE
        )
        result = self.run_harness("counterfactual")
        self.assertIn("already the pre-image", result.stdout + result.stderr)
        self.assertEqual(self.read(), self.PRE_IMAGE + "\n")
        self.assertFalse((self.root / self.JOURNAL).exists())

    def test_a_line_edited_since_is_left_alone(self) -> None:
        # Guessing here would throw away someone's work, so it refuses and says
        # which file, which line, and where the pre-image is.
        self.seed(
            current="$x = 'someone edited this';",
            mutated=self.SUBSTITUTED,
            original=self.PRE_IMAGE,
        )
        result = self.run_harness("counterfactual")
        self.assertIn("neither the journal's pre-image nor its substitution", result.stderr)
        self.assertEqual(self.read(), "$x = 'someone edited this';\n")
        self.assertTrue((self.root / self.JOURNAL).exists())

    def test_a_file_that_gained_a_line_is_repaired_where_the_mutation_is(self) -> None:
        # R5. The journal records a line number, and the file gained a line
        # after the kill, so the number no longer holds the mutation. The number
        # is a hint; the substituted line is the identity, and it occurs exactly
        # once, so the tree can be put back without guessing — which is the cost
        # the journal exists to remove.
        self.seed(
            current="\n" + self.SUBSTITUTED,
            mutated=self.SUBSTITUTED,
            original=self.PRE_IMAGE,
        )
        result = self.run_harness("counterfactual")
        self.assertIn("which has moved", result.stdout + result.stderr)
        self.assertIn(f"{self.SOURCE}:2", result.stdout + result.stderr)
        self.assertEqual(self.read(), "\n" + self.PRE_IMAGE + "\n")
        self.assertFalse((self.root / self.JOURNAL).exists())

    def test_a_substitution_that_occurs_twice_is_refused(self) -> None:
        # Twice is not an identity: either one of them could be the mutation, and
        # repairing the wrong one throws away an edit. Refused, as it was before
        # the search — with the count, so the reader knows which case they are in.
        self.seed(
            current="\n" + self.SUBSTITUTED + "\n" + self.SUBSTITUTED,
            mutated=self.SUBSTITUTED,
            original=self.PRE_IMAGE,
        )
        result = self.run_harness("counterfactual")
        self.assertIn("occurs 2 time(s)", result.stdout + result.stderr)
        self.assertEqual(
            self.read(), "\n" + self.SUBSTITUTED + "\n" + self.SUBSTITUTED + "\n"
        )
        self.assertTrue((self.root / self.JOURNAL).exists())

    def test_a_journal_for_a_file_that_is_gone_is_dropped(self) -> None:
        self.seed(
            current=self.SUBSTITUTED,
            mutated=self.SUBSTITUTED,
            original=self.PRE_IMAGE,
            path="inc/gone.php",
        )
        (self.root / "inc/gone.php").unlink()
        result = self.run_harness("counterfactual")
        self.assertIn("not in this project any more", result.stderr)
        self.assertFalse((self.root / self.JOURNAL).exists())

    def test_doctor_reports_a_stale_journal_and_names_the_repair(self) -> None:
        self.seed(
            current=self.SUBSTITUTED, mutated=self.SUBSTITUTED, original=self.PRE_IMAGE
        )
        result = self.run_harness("doctor")
        output = result.stdout + result.stderr
        self.assertIn("STALE", output)
        self.assertIn(self.JOURNAL, output)
        self.assertIn("bin/harness counterfactual", output)
        # The file it names is the one from the journal, not a list of thirteen.
        self.assertIn("inc/core.php", output)

    def test_doctor_is_silent_without_a_journal(self) -> None:
        result = self.run_harness("doctor")
        self.assertNotIn("STALE", result.stdout + result.stderr)

    LOCK = ".cache/counterfactual-lock"

    def lock(self, pid: str) -> None:
        directory = self.root / self.LOCK
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "pid").write_text(pid + "\n", encoding="utf-8")

    def test_doctor_reports_a_held_lock(self) -> None:
        # S6. A *held* lock is another run in progress, and it read as nothing:
        # the journal is reported and the lock that guards it was not.
        self.lock(str(os.getpid()))
        result = self.run_harness("doctor")
        output = result.stdout + result.stderr
        self.assertIn("HELD", output)
        self.assertIn(self.LOCK, output)
        self.assertIn("is in progress", output)
        self.assertIn(str(os.getpid()), output)

    def test_doctor_reports_a_stale_lock_and_names_the_takeover(self) -> None:
        # And a *stale* one is what `kill -9` leaves: the next run takes it over
        # without a word, so the fact that a run died here was never said.
        self.lock("99999999")
        result = self.run_harness("doctor")
        output = result.stdout + result.stderr
        self.assertIn("STALE", output)
        self.assertIn(self.LOCK, output)
        self.assertIn("takes it over", output)
        self.assertIn("99999999", output)

    def test_doctor_is_silent_without_a_lock(self) -> None:
        result = self.run_harness("doctor")
        output = result.stdout + result.stderr
        self.assertNotIn("HELD", output)
        self.assertFalse((self.root / self.LOCK).exists())

    def test_a_stale_lock_does_not_wedge_the_next_run(self) -> None:
        # The repair half of S6's done-when: a killed run's lock is taken over,
        # not waited on. The command then stops at "no PHPUnit config" — the
        # fixture has no suite — which is past the lock, and that is the point.
        self.lock("99999999")
        result = self.run_harness("counterfactual")
        output = result.stdout + result.stderr
        self.assertNotIn("Waiting for it", output)
        self.assertNotIn("still holds", output)
        self.assertFalse((self.root / self.LOCK).exists())


if __name__ == "__main__":
    unittest.main()


def counterfactual_command(text: str) -> str:
    """`cmd_counterfactual` and the helpers it is the only caller of."""
    start = text.index("_counterfactual_patterns()")
    return text[start:text.index("\ncmd_build()", start)]


class CounterfactualJournalMechanismTest(unittest.TestCase):
    """The half of the crash safety a seeded journal cannot exercise.

    The behaviour tests above show the repair working; they cannot show that a
    journal is written *before* the project's file changes, or that the trap
    covers the three catchable signals. Those are the difference between
    "recoverable" and "recoverable only in the window the author happened to
    think about", and they are asserted here.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")
        cls.body = counterfactual_command(cls.text)

    def test_the_trap_covers_the_signals_and_the_restore(self) -> None:
        self.assertIn('trap "_counterfactual_recover; rm -rf', self.body)
        self.assertIn("EXIT INT TERM HUP", self.body)

    def test_the_journal_is_written_before_the_project_file_changes(self) -> None:
        # The whole difference between a recoverable kill and an unrecoverable
        # one. `kill -9` cannot be trapped, so the pre-image has to be on disk
        # before the substitution is.
        self.assertLess(
            self.body.index("_counterfactual_journal_write"),
            self.body.index('sed -i "${line}s|.*|${escaped}|"'),
            "the pre-image must reach the journal before the line is substituted",
        )

    def test_the_journal_carries_both_halves_of_the_substitution(self) -> None:
        # The next run has to tell its own edit from someone else's, which
        # needs the substituted line as well as the pre-image — and it cannot
        # be read back after the fact without leaving a window with no journal.
        loop = self.loop_body()
        self.assertIn('substituted="${pre_image:0:offset}', loop)
        self.assertLess(
            loop.index('substituted="${pre_image:0:offset}'),
            loop.index("_counterfactual_journal_write"),
        )

    def loop_body(self) -> str:
        """The substitution loop only — the helpers above it are not the loop."""
        start = self.body.index("while IFS=$'\\t' read -r target pattern replacement")
        return self.body[start: self.body.index('done <<< "$covered_candidates"', start)]

    def test_the_journal_is_cleared_after_the_line_is_put_back(self) -> None:
        loop = self.loop_body()
        # Three paths finish a substitution and every one clears the journal:
        # the `sed` that failed, the `php -l` that rejected the result, and the
        # restore at the end of the iteration. A journal left behind by a run
        # that ended normally is a false alarm on the next one.
        self.assertEqual(loop.count("_counterfactual_journal_clear"), 3)
        self.assertLess(
            loop.index('cp "$work/current" "$PROJECT_ROOT/$file"'),
            loop.rindex("_counterfactual_journal_clear"),
            "the journal outlives the restore, so a kill between the two still repairs",
        )

    def test_the_repair_runs_before_the_diff_is_read(self) -> None:
        command = self.text[self.text.index("cmd_counterfactual() {"):]
        command = command[: command.index("\n}\n")]
        self.assertLess(
            command.index("_counterfactual_recover"),
            command.index("_covered_lines") if "_covered_lines" in command else command.index("step "),
            "a substituted tree makes every check below it meaningless",
        )

    def test_the_failure_output_names_the_journal_and_the_marker(self) -> None:
        failure = self.body[self.body.index('if [[ "$survived" -gt 0 ]]'):]
        self.assertIn("COUNTERFACTUAL_JOURNAL_REL", failure)
        self.assertIn("counterfactual: equivalent", failure)

    def test_doctor_reports_a_journal_and_names_the_command(self) -> None:
        doctor = self.text[self.text.index("cmd_doctor() {"):]
        doctor = doctor[: doctor.index("\n}\n")]
        self.assertIn("COUNTERFACTUAL_JOURNAL_REL", doctor)
        self.assertIn("bin/harness counterfactual", doctor)


class CounterfactualLockTest(unittest.TestCase):
    """One writer at a time, because the tree is what two runs share.

    R4. The journal assumes one writer, and so does the file it protects: two
    runs substitute the same changed lines, so each reads the other's
    substitution as its pre-image and puts back a line it did not write. They
    also share `.cache/counterfactual-junit.xml`, so one run's "the filter
    selected nothing" can be read off the other's log, and they share
    `.cache/counterfactual-coverage`, which one run deletes while the other is
    reading it. Suffixing the two paths would fix who owns the journal and not
    who owns the line, so the lock is the honest form of the assumption.

    These run the two halves of it for real: one process holding the lock and
    another asking for it.
    """

    LOCK = ".cache/counterfactual-lock"

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.lib = cls.root / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def env(self) -> dict[str, str]:
        return dict(os.environ, LIB=str(self.lib), ROOT=str(self.root))

    def take(self, body: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["bash", "-c", f'source "$LIB"; PROJECT_ROOT="$ROOT"; {body}'],
            capture_output=True,
            text=True,
            env=self.env(),
            timeout=60,
        )

    def test_a_second_run_waits_for_the_first_and_then_has_the_lock(self) -> None:
        first = subprocess.Popen(
            ["bash", "-c",
             'source "$LIB"; PROJECT_ROOT="$ROOT"; _counterfactual_lock; '
             'touch "$ROOT/held"; sleep 3; _counterfactual_unlock; echo FIRST-DONE'],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=self.env(),
        )
        self.addCleanup(first.wait)
        lock = self.root / self.LOCK
        held = self.root / "held"
        # Poll for the state rather than sleeping a fixed time: this asserts the
        # lock is really held when the second run asks for it.
        for _ in range(200):
            if lock.exists() and held.exists():
                break
            time.sleep(0.05)
        self.assertTrue(lock.exists() and held.exists(), "the first run never took the lock")

        second = self.take('_counterfactual_lock; echo SECOND-GOT-IT; _counterfactual_unlock')
        # `communicate` rather than `wait`: it closes the pipes, and a test that
        # leaks a file descriptor per run is noise in the next session's output.
        first_out, first_err = first.communicate(timeout=60)
        self.assertIn("FIRST-DONE", first_out, first_err)
        self.assertIn("SECOND-GOT-IT", second.stdout)
        self.assertIn("another counterfactual run is in progress", second.stderr)
        self.assertFalse(lock.exists(), "the lock outlived the runs that held it")

    def test_a_lock_left_by_a_killed_run_is_taken_over(self) -> None:
        # `kill -9` cannot be trapped, so the state a killed run leaves is one
        # the next run has to recognise rather than wait on: the pid it names is
        # gone. Waited on, a project whose run was killed would be wedged.
        lock = self.root / self.LOCK
        lock.mkdir(parents=True, exist_ok=True)
        (lock / "pid").write_text("99999999\n", encoding="utf-8")
        result = self.take('_counterfactual_lock; echo GOT-IT; _counterfactual_unlock')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("GOT-IT", result.stdout)
        self.assertNotIn("Waiting for it", result.stderr)
        self.assertFalse(lock.exists())

    def test_the_command_takes_the_lock_before_it_repairs_or_reads_anything(self) -> None:
        command = self.text[self.text.index("cmd_counterfactual() {"):]
        command = command[: command.index("\n}\n")]
        self.assertLess(
            command.index("_counterfactual_lock"),
            command.index("_counterfactual_recover"),
            "recovery is an edit to the same file the other run may be substituting",
        )
        self.assertIn('trap "_counterfactual_unlock" EXIT INT TERM HUP', command)
        # And the trap that restores the file releases it too, and last, so a run
        # that was waiting wakes to a restored tree rather than to a mutation.
        restore = self.text[self.text.index('trap "_counterfactual_recover'):]
        self.assertIn("_counterfactual_unlock", restore[: restore.index("\n")])


if __name__ == "__main__":
    unittest.main()


class CounterfactualMarkerBehaviourTest(unittest.TestCase):
    """The classification marker, executed rather than read.

    `test-author` requires every survivor to be classified, and until now
    recording the classification changed nothing: the gate failed on a
    correctly classified equivalent and the classification went nowhere. What
    the gate reads is now a marker on the line, and the two parts of reading it
    are worth running rather than grepping for:

    - the pattern is chosen from the **code**, so a reason containing a token
      the substitution list knows ("false in the reason") cannot decide which
      substitution is applied;
    - the `//` has to sit immediately before `counterfactual:`, so a
      `https://` in a string is not read as the comment.

    The functions are sourced from the template with the dispatcher removed:
    the last line is what makes it a program, and this is not running it.
    """

    MARKED = "if ( (bool) $x ) { // counterfactual: equivalent — the operand is an int"
    GAP = "if ( false === $x ) { // counterfactual: a gap — nothing reaches this"
    BLOCK = "if ( (bool) $x ) { /* counterfactual: equivalent — false is in the reason */"
    IN_STRING = "$s = '// counterfactual: equivalent'; if ( (bool) $x ) {"

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        assert body, "the runtime no longer ends with main \"$@\""
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def parse(self, line: str) -> tuple[str, str]:
        script = 'source "$LIB"; ' \
                 'printf "code:%s\\n" "$(_counterfactual_code "$LINE")"; ' \
                 'printf "marker:%s\\n" "$(_counterfactual_marker "$LINE" || true)"'
        result = subprocess.run(
            ["bash", "-c", script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), LINE=line),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        out = dict(
            line.split(":", 1) for line in result.stdout.splitlines() if ":" in line
        )
        return out["code"], out["marker"]

    def comment_only(self, line: str) -> str:
        result = subprocess.run(
            ["bash", "-c",
             'source "$LIB"; printf "%s" "$(_counterfactual_comment_only "$LINE")"'],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), LINE=line),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_a_marked_line_reports_equivalent_and_the_reason(self) -> None:
        code, marker = self.parse(self.MARKED)
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        self.assertIn("the operand is an int", marker)
        # The comment is not code: the pattern has to be chosen without it.
        self.assertEqual(code, "if ( (bool) $x ) { ")
        self.assertNotIn("counterfactual", code)

    def test_an_unmarked_line_has_no_marker(self) -> None:
        code, marker = self.parse("if ( (bool) $x ) {")
        self.assertEqual(marker, "")
        self.assertEqual(code, "if ( (bool) $x ) {")

    def test_only_equivalent_is_accepted(self) -> None:
        # A `gap` is a missing test and must keep failing; `unreachable` is what
        # the coverage filter already answers for. Anything else is prose.
        for line in (self.GAP, "if ( (bool) $x ) { // counterfactual: unreachable — dead"):
            with self.subTest(line=line):
                _, marker = self.parse(line)
                self.assertEqual(marker, "")

    def test_a_reason_cannot_decide_the_substitution(self) -> None:
        # `false` is in the substitution list before `(bool)`. If the comment
        # were part of the code the gate read, this line would be mutated at
        # `false` — a different mutation from the one it is classified for.
        _, marker = self.parse(
            "if ( (bool) $x ) { // counterfactual: equivalent — false in the reason"
        )
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        code, _ = self.parse(
            "if ( (bool) $x ) { // counterfactual: equivalent — false in the reason"
        )
        self.assertIn("(bool)", code)
        self.assertNotIn("false", code)

    def test_a_url_in_the_line_is_not_read_as_the_comment(self) -> None:
        code, marker = self.parse(
            "$u = 'https://example.com/a'; // counterfactual: equivalent — a URL"
        )
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        self.assertIn("https://example.com/a", code)

    def test_the_dash_is_optional_and_not_part_of_the_reason(self) -> None:
        for line, reason in (
            ("if ( $a ) { // counterfactual: equivalent — why", "why"),
            ("if ( $a ) { // counterfactual: equivalent - why", "why"),
            ("if ( $a ) { // counterfactual: equivalent why", "why"),
            ("if ( $a ) { // counterfactual:equivalent  why", "why"),
        ):
            with self.subTest(line=line):
                _, marker = self.parse(line)
                self.assertEqual(marker, f"equivalent\t{reason}")

    def test_a_marker_on_its_own_line_has_nothing_to_substitute(self) -> None:
        # Documented, and worth pinning: the substitution happens on the changed
        # line, so the marker has to be on that same line.
        code, marker = self.parse("// counterfactual: equivalent — a whole-line marker")
        self.assertEqual(code, "")
        self.assertTrue(marker.startswith("equivalent\t"))

    def test_the_gate_fails_on_survivors_and_not_on_classifications(self) -> None:
        # The two halves of the rule: an unclassified survivor is still the
        # finding the gate exists to produce, and a classified one is not a
        # failure. The condition names `survived` alone — the message below it
        # tells the reader about the marker, and that is prose, not the test.
        body = counterfactual_command(self.text)
        tail = body[body.index('if [[ "$survived" -gt 0 ]]'):]
        self.assertEqual(
            tail.split("\n", 1)[0].strip(), 'if [[ "$survived" -gt 0 ]]; then'
        )

    def test_the_summary_counts_classifications_apart(self) -> None:
        body = counterfactual_command(self.text)
        self.assertIn("classified equivalent", body)
        self.assertIn('[[ "$classified" -gt 0 ]]', body)
        # The count is initialised, or the comparison would be against nothing.
        self.assertIn("classified=0", body)

    def test_a_classified_line_is_not_printed_as_a_survivor(self) -> None:
        body = counterfactual_command(self.text)
        self.assertIn('"CLASSIFIED equivalent"', body)
        # And a marker the suite contradicted is reported, not silently dropped:
        # a classification the next reader will believe is worth a line.
        self.assertIn("the marker claims equivalent", body)

    def test_a_block_comment_is_a_marker_and_its_reason_is_not_code(self) -> None:
        # R2, by probe. Read from a `/* … */`, the marker used to be found while
        # the reason stayed inside the "code", so the pattern list matched
        # `false` → `true` — a word in the sentence — ahead of the `(bool)` the
        # line actually carried. The gate then applied one mutation while the
        # classification spoke about another.
        code, marker = self.parse(self.BLOCK)
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        self.assertIn("false is in the reason", marker)
        self.assertNotIn("*/", marker, "the comment's terminator is not the reason")
        self.assertEqual(code, "if ( (bool) $x ) { ")
        self.assertIn("(bool)", code)
        self.assertNotIn("false", code)

    def test_a_block_comment_leaves_the_code_after_it_alone(self) -> None:
        # The code is what surrounds the comment, not what precedes it: dropping
        # the tail would be the R3 defect one turn further along, and the
        # `(bool)` it hides here is the only substitutable thing on the line.
        code, marker = self.parse(
            "/* counterfactual: equivalent — two comments' worth on one line */"
            " if ( (bool) $x ) {"
        )
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        self.assertEqual(code, " if ( (bool) $x ) {")

    def test_a_marker_inside_a_string_literal_is_not_the_comment(self) -> None:
        # R3, by probe. The `//` the stripper found was inside a string literal,
        # so everything after it — including the `(bool)` the line had been
        # changed for — was discarded and the line was silently not substituted.
        # A substitution expected and not seen reads exactly like a kill.
        code, marker = self.parse(self.IN_STRING)
        self.assertEqual(marker, "")
        self.assertEqual(code, self.IN_STRING)
        self.assertIn("(bool)", code, "the token after the string is still code")

    def test_an_escaped_quote_does_not_end_the_string(self) -> None:
        # `\'` inside a single-quoted PHP string is an escape. A scan that ended
        # the string at the backslash would read the rest of the line as code
        # and find a `//` that is not there.
        code, marker = self.parse(
            r"$s = 'it\'s'; // counterfactual: equivalent — an escaped quote"
        )
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        self.assertEqual(code, r"$s = 'it\'s'; ")

    def test_an_apostrophe_in_a_double_quoted_string_is_not_a_string(self) -> None:
        # The other half of the same reading, and the one a quote-counting
        # heuristic gets wrong.
        code, marker = self.parse(
            """$x = "it's fine"; // counterfactual: equivalent — an apostrophe"""
        )
        self.assertTrue(marker.startswith("equivalent\t"), marker)
        self.assertEqual(code, """$x = "it's fine"; """)

    def test_a_token_that_only_the_comment_carries_is_counted(self) -> None:
        # R3's third answer, kept because the first two cannot cover everything:
        # the reason is prose, and prose can name a token the substitution list
        # knows. Nothing is substituted on such a line — and it is a number in
        # the report rather than an absence, because an absence reads exactly
        # like a line that was asked about and answered.
        self.assertEqual(
            self.comment_only(
                "if ( $x ) { // counterfactual: equivalent — the (bool) case"
            ),
            "(bool)",
        )

    def test_a_line_whose_code_carries_the_token_is_not_counted(self) -> None:
        self.assertEqual(
            self.comment_only(
                "if ( (bool) $x ) { // counterfactual: equivalent — false in the reason"
            ),
            "",
        )

    def test_an_unmarked_line_is_not_counted(self) -> None:
        self.assertEqual(self.comment_only("if ( false === $x ) {"), "")


class CounterfactualSubstitutionSiteTest(unittest.TestCase):
    """Where the substitution lands — S1, by probe.

    `sed s|pattern|twin|` substitutes the **first** occurrence on the line,
    wherever it is, so a token carried by a string literal before the real one
    was mutated inside the quotes — a change no assertion can observe, reported
    as a survivor, with the token the diff was about never asked. `$s =
    '(bool) is not it'; $x = (bool) $v;` is the measured case.

    The functions under test are sourced from the template with the dispatcher
    removed, the way the marker tests above do.
    """

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def bash(self, script: str, **env: str) -> str:
        result = subprocess.run(
            ["bash", "-c", 'source "$LIB"; ' + script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), ROOT=str(self.tmp.name), **env),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def substitute(self, line: str, pattern: str, replacement: str) -> str:
        """The line a substitution would produce, or `NO-MATCH` when there is none."""
        return self.bash(
            'off="$(_counterfactual_find "$LINE" "$PAT" || true)"; '
            'if [[ -z "$off" ]]; then printf %s "NO-MATCH"; '
            'else printf %s "${LINE:0:off}${REP}${LINE:off+${#PAT}}"; fi',
            LINE=line,
            PAT=pattern,
            REP=replacement,
        )

    def test_a_token_inside_a_string_is_passed_over_and_the_real_one_is_substituted(self) -> None:
        # S1, by probe. Before the fix this produced `$s = '(int) is not it'; …`
        # — the token inside the quotes — and reported the line as a survivor.
        line = "$s = '(bool) is not it'; $x = (bool) $v;"
        self.assertEqual(
            self.substitute(line, "(bool)", "(int)"),
            "$s = '(bool) is not it'; $x = (int) $v;",
        )

    def test_a_token_only_inside_a_string_has_nowhere_to_substitute(self) -> None:
        line = "$s = '(bool) is not it';"
        self.assertEqual(self.substitute(line, "(bool)", "(int)"), "NO-MATCH")

    def test_a_line_whose_only_token_is_inside_a_string_is_counted(self) -> None:
        # The other half of S1's done-when: a line the gate did not ask about
        # has to be a number in the report, not an absence.
        out = self.bash(
            'printf "x=%s\n" "$(_counterfactual_outside_code "$LINE")"',
            LINE="$s = '(bool) is not it';",
        )
        self.assertEqual(out.strip(), "x=(bool)")

    def test_a_line_the_gate_can_substitute_is_not_counted(self) -> None:
        out = self.bash(
            'printf "x=%s\n" "$(_counterfactual_outside_code "$LINE")"',
            LINE="$x = (bool) $v;",
        )
        self.assertEqual(out.strip(), "x=")

    def test_an_escaped_quote_does_not_end_the_string(self) -> None:
        # `\'` inside a single-quoted PHP string is an escape: a scan that ended
        # the string at the backslash would read `(bool)` outside it and mutate
        # the wrong thing.
        line = r"$s = 'it\'s (bool)'; $x = (bool) $v;"
        self.assertEqual(
            self.substitute(line, "(bool)", "(int)"),
            r"$s = 'it\'s (bool)'; $x = (int) $v;",
        )

    def test_an_apostrophe_in_a_double_quoted_string_is_not_a_string(self) -> None:
        line = """$s = "it's (bool)"; $x = (bool) $v;"""
        self.assertEqual(
            self.substitute(line, "(bool)", "(int)"),
            """$s = "it's (bool)"; $x = (int) $v;""",
        )

    def test_a_token_the_line_comment_carries_is_not_substituted(self) -> None:
        line = "$x = (bool) $v; // was (bool)"
        self.assertEqual(
            self.substitute(line, "(bool)", "(int)"),
            "$x = (int) $v; // was (bool)",
        )

    def test_the_substitution_is_made_where_the_pattern_was_found(self) -> None:
        # The candidate pass and the substitution ask the same function, so the
        # location the pair was chosen at and the location it is replaced at
        # cannot drift. This is the structural half of the probe above.
        body = counterfactual_command(self.text)
        self.assertIn('offset="$(_counterfactual_find "$pre_image" "$pattern" || true)"', body)
        self.assertIn('sed -i "${line}s|.*|${escaped}|"', body)


class CounterfactualClassificationScopeTest(unittest.TestCase):
    """What a classification covers — S2, by probe.

    The marker is per *line* and the substitution is per *pattern*, so a bare
    `equivalent` on a line carrying two substitution tokens excused whichever
    pair the gate happened to apply — including a killable one. A line that
    offers more than one substitution is therefore classified only by a marker
    that names the pair it speaks about.
    """

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def bash(self, script: str, **env: str) -> str:
        result = subprocess.run(
            ["bash", "-c", 'source "$LIB"; ' + script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), ROOT=str(self.tmp.name), **env),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def pairs(self) -> str:
        return 'printf "p=%s\n" "$(_counterfactual_pairs_on_line "$LINE")"'

    def test_a_bare_marker_covers_a_line_with_one_pair(self) -> None:
        line = "if ( (bool) $x ) { // counterfactual: equivalent — the operand is an int"
        out = self.bash(
            '_counterfactual_covers "$LINE" "(bool)" "(int)" && printf yes || printf no',
            LINE=line,
        )
        self.assertEqual(out, "yes")
        self.assertEqual(self.bash(self.pairs(), LINE=line).strip(), "p=1")

    def test_a_bare_marker_does_not_cover_a_line_with_two_pairs(self) -> None:
        # S2's fixture: the line carries a classifiable pair and a killable one,
        # and the gate applies the killable one (first match wins). The marker
        # names neither, so it cannot excuse the pair that is applied.
        line = "$x = (int) $a; $y = (bool) $b; // counterfactual: equivalent — both fine"
        self.assertEqual(self.bash(self.pairs(), LINE=line).strip(), "p=2")
        out = self.bash(
            '_counterfactual_covers "$LINE" "(int)" "(string)" && printf yes || printf no',
            LINE=line,
        )
        self.assertEqual(out, "no")

    def test_a_named_pair_covers_exactly_the_pair_it_names(self) -> None:
        line = (
            "$x = (int) $a; $y = (bool) $b; "
            "// counterfactual: equivalent (bool) -> (int) — the operand is an int"
        )
        out = self.bash(
            'printf "named=%s\n" "$(_counterfactual_marker_pair "$LINE")"; '
            'printf "killable=%s\n" "$(_counterfactual_covers "$LINE" "(int)" "(string)" && echo yes || echo no)"; '
            'printf "namedpair=%s\n" "$(_counterfactual_covers "$LINE" "(bool)" "(int)" && echo yes || echo no)"',
            LINE=line,
        )
        self.assertIn("named=(bool) -> (int)", out)
        self.assertIn("killable=no", out)
        self.assertIn("namedpair=yes", out)

    def test_the_marker_pair_is_read_from_a_block_comment_too(self) -> None:
        # R2 made a block comment a marker; the pair has to come out of one the
        # same way, reason and terminator included.
        line = (
            "if ( (bool) $x ) { /* counterfactual: equivalent (bool) -> (int) "
            "— an int */"
        )
        out = self.bash(
            'printf %s "$(_counterfactual_marker_pair "$LINE")"', LINE=line
        )
        self.assertEqual(out, "(bool) -> (int)")

    def test_the_gate_checks_the_pair_it_applies(self) -> None:
        body = counterfactual_command(self.text)
        self.assertIn(
            '_counterfactual_covers "$pre_image" "$pattern" "$replacement"', body
        )
        self.assertIn("the classification does not name this pair", body)


# A PHPUnit XML coverage report, cut to the two sections that matter. The
# `<source>` half is the trap: it is a second `<line …>` vocabulary, one element
# per token of the file, and it closes with the same `</line>`.
COVERAGE_REPORT = """<?xml version="1.0"?>
<phpunit xmlns="https://schema.phpunit.de/coverage/1.0">
  <file name="class-demo.php" path="/inc">
    <coverage>
      <line nr="8">
        <covered by="AlphaTest::test_one"/>
        <covered by="BetaTest::test_two"/>
      </line>
      <line nr="9"/>
      <line nr="11">
        <covered by="Foo\\Bar\\Baz::test_namespaced"/>
      </line>
    </coverage>
    <source>
      <line no="1">
        <token name="T_OPEN_TAG">&lt;?php</token>
      </line>
      <line no="2">
        <token name="T_WHITESPACE"> </token>
      </line>
    </source>
  </file>
</phpunit>
"""


class CoveringTestsReportTest(unittest.TestCase):
    """`_covering_tests` reads the half of the report nothing used.

    Which tests cover a line is what makes running the whole suite for every
    substitution unnecessary, and the report has said it all along. The format
    is what makes it easy to get wrong: `<source>` is a second `<line …>`
    vocabulary that closes with the same `</line>`, and a reader that ignores
    the section boundary emits the last coverage line's tests over again. That
    was measured on the real report — 4678 rows for 1152 covered lines — and
    this fixture is that bug, pinned.
    """

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.lib = cls.root / "runtime.bash"
        # `PROJECT_ROOT` is set *after* sourcing: the template assigns it from
        # its own location, so setting it first is silently ignored.
        cls.lib.write_text(body, encoding="utf-8")
        report = cls.root / ".cache/coverage/inc/class-demo.php.xml"
        report.parent.mkdir(parents=True)
        report.write_text(COVERAGE_REPORT, encoding="utf-8")

    def cover(self, function: str) -> list[str]:
        script = (
            'source "$LIB"; PROJECT_ROOT="$ROOT"; '
            f'{function} .cache/coverage'
        )
        result = subprocess.run(
            ["bash", "-c", script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), ROOT=str(self.root)),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return [line for line in result.stdout.splitlines() if line.strip()]

    def test_each_covered_line_carries_the_tests_that_ran_it(self) -> None:
        rows = self.cover("_covering_tests")
        self.assertEqual(
            rows,
            [
                "inc/class-demo.php:8\tAlphaTest::test_one|BetaTest::test_two",
                "inc/class-demo.php:11\tFoo\\\\Bar\\\\Baz::test_namespaced",
            ],
            rows,
        )

    def test_the_source_section_does_not_repeat_a_coverage_line(self) -> None:
        # The defect: `<line no="…">` in `<source>`, closed by `</line>`, read
        # as another emission of line 8's tests.
        rows = self.cover("_covering_tests")
        self.assertEqual(len(rows), 2)
        self.assertFalse([row for row in rows if row.startswith("inc/class-demo.php:8\t")][1:])

    def test_an_uncovered_line_is_not_listed(self) -> None:
        # `<line nr="9"/>` closes on its own line and names no test.
        self.assertNotIn(
            "inc/class-demo.php:9", "\n".join(self.cover("_covering_tests"))
        )

    def test_it_agrees_with_the_covered_line_count(self) -> None:
        # Two readers of one report. When they disagree the gate asks a
        # different set of lines than the one it decided to ask about.
        self.assertEqual(
            [row.split("\t")[0] for row in self.cover("_covering_tests")],
            self.cover("_covered_lines"),
        )

    def test_a_namespaced_test_name_is_escaped_for_the_filter(self) -> None:
        # `--filter` is a PCRE. An unescaped backslash is a different regex, and
        # one that matches nothing makes PHPUnit exit non-zero — which this
        # command reads as a *killed* mutant.
        rows = self.cover("_covering_tests")
        namespaced = [row for row in rows if "Baz" in row][0]
        self.assertIn("Foo\\\\Bar\\\\Baz::test_namespaced", namespaced)


class CoveringTestsFallbackTest(unittest.TestCase):
    """What happens when the filter PHPUnit is handed selects nothing.

    The dangerous half of the optimisation. `_run_covering_tests` decides "the
    mutation was killed" from a non-zero exit, and PHPUnit exits non-zero when a
    `--filter` matches no test at all — so a mis-built filter would report the
    gate as satisfied while asking no test anything. The JUnit log is read back
    for exactly that reason, and this runs the two outcomes against a stubbed
    PHPUnit rather than trusting the reading.

    R1 is the same shape one step further in: since G9 the run that answers is a
    *subset*, and a subset can fail on its own for a reason that has nothing to
    do with the mutation. The proof the whole-suite path relies on is a proof
    about the whole suite, so the subset is proved separately, before the
    substitution is in the tree — and these tests drive the two helpers in that
    order, which is the order `cmd_counterfactual` calls them in.
    """

    TARGET = "inc/a.php:1"
    PRE_IMAGE = "$x = ( (bool) $value ? 1 : 0 );"
    SUBSTITUTED = "$x = ( (int) $value ? 1 : 0 );"

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.lib = cls.root / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def env(self, **extra: str) -> dict[str, str]:
        return dict(os.environ, LIB=str(self.lib), ROOT=str(self.root), **extra)

    def run_script(self, script: str, **extra: str) -> str:
        result = subprocess.run(
            ["bash", "-c", script],
            capture_output=True,
            text=True,
            env=self.env(**extra),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout + result.stderr

    def run_path(self, tests_in_log: str, full_suite_status: int = 0) -> str:
        """Drive `_run_covering_tests` with PHPUnit replaced by a stub."""
        script = """
set -u
source "$LIB"
PROJECT_ROOT="$ROOT"
ROOT_DIR="$ROOT"

# The stub stands in for PHPUnit: it writes the JUnit log the runtime reads
# back, and fails when the log is empty — which is what PHPUnit does.
run_sh() {
	if [[ "$1" == *--filter=* ]]; then
		mkdir -p "$ROOT_DIR/.cache"
		printf '<testsuites><testsuite name="" tests="%s" failures="0"/></testsuites>\n' \
			"$STUB_TESTS" > "$ROOT_DIR/.cache/counterfactual-junit.xml"
		[[ "$STUB_TESTS" != "0" ]] && return 0
		return 1
	fi
	return 0
}
cmd_test() { printf 'FULL-SUITE\n'; return "$FULL_STATUS"; }

declare -A covered_by=( ["inc/a.php:1"]="AlphaTest::test_one" )
suite=test config=.config/phpunit.xml.dist prefix=""
narrow=0 wide=0 fallbacks=0 ungreen=0
# Declared by `cmd_counterfactual` and read by both helpers: which subsets have
# been proved green on their own.
declare -A subset_green=()

if _run_covering_tests "inc/a.php:1" "$config" "$prefix"; then
	printf 'status=0\n'
else
	printf 'status=%s\n' "$?"
fi
printf 'narrow=%s wide=%s fallbacks=%s\n' "$narrow" "$wide" "$fallbacks"
"""
        result = subprocess.run(
            ["bash", "-c", script],
            capture_output=True,
            text=True,
            env=dict(
                os.environ,
                LIB=str(self.lib),
                ROOT=str(self.root),
                STUB_TESTS=tests_in_log,
                FULL_STATUS=str(full_suite_status),
            ),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_the_covering_tests_run_the_substitution_when_the_filter_matched(self) -> None:
        out = self.run_path("1")
        self.assertIn("status=0", out)
        self.assertIn("narrow=1 wide=0 fallbacks=0", out)
        self.assertNotIn("FULL-SUITE", out)

    def test_a_filter_that_matched_nothing_falls_back_to_the_whole_suite(self) -> None:
        # `wide` is the whole suite and `fallbacks` says why it was needed —
        # the suite's own output is swallowed, so the counters are the evidence.
        out = self.run_path("0")
        self.assertIn("narrow=0 wide=1 fallbacks=1", out)
        # And the suite's own verdict is what comes back, not the empty run's.
        self.assertIn("status=0", out)

    def test_a_failing_suite_is_still_reported_as_a_kill(self) -> None:
        out = self.run_path("0", full_suite_status=1)
        self.assertIn("narrow=0 wide=1 fallbacks=1", out)
        self.assertIn("status=1", out)

    def test_the_covering_run_s_own_failure_is_returned(self) -> None:
        # A filtered run that failed and *did* execute tests is a kill, and its
        # status is the answer — not a fallback.
        out = self.run_path("3")
        self.assertIn("status=0", out)
        self.assertIn("narrow=1", out)

    def test_a_target_the_report_says_nothing_about_runs_the_whole_suite(self) -> None:
        script = """
set -u
source "$LIB"
PROJECT_ROOT="$ROOT"
run_sh() { return 0; }
cmd_test() { printf 'FULL-SUITE\n'; return 0; }
declare -A covered_by=()
declare -A subset_green=()
suite=test config=.config/phpunit.xml.dist prefix=""
narrow=0 wide=0 fallbacks=0
_run_covering_tests "inc/a.php:1" "$config" "$prefix" && printf 'status=0\n'
printf 'narrow=%s wide=%s fallbacks=%s\n' "$narrow" "$wide" "$fallbacks"
"""
        result = subprocess.run(
            ["bash", "-c", script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), ROOT=str(self.root)),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        # No filter was built, so this is not a fallback: it is the path the
        # report's silence leaves.
        self.assertIn("narrow=0 wide=1 fallbacks=0", result.stdout)

    def run_proved_path(self, subset_failures: str, full_suite_status: int = 0) -> str:
        """The command's order: prove the subset, substitute, then ask.

        The stub records the first line of the source file every time it is
        asked to run PHPUnit, so the log says what the tree looked like when
        each run started. That is the whole of R1: the proof has to see the tree
        as it stands, and the run that answers has to see the substitution.
        """
        script = """
set -u
source "$LIB"
PROJECT_ROOT="$ROOT"
ROOT_DIR="$ROOT"
mkdir -p "$ROOT_DIR/.cache" "$ROOT_DIR/inc"
printf '%s\n' "$PRE_IMAGE" > "$ROOT_DIR/inc/a.php"
: > "$ROOT_DIR/.cache/seen"

# The stub stands in for PHPUnit and answers the same way both times: the
# difference between the two runs is the tree, not the command.
run_sh() {
	if [[ "$1" == *--filter=* ]]; then
		sed -n 1p "$ROOT_DIR/inc/a.php" >> "$ROOT_DIR/.cache/seen"
		printf '<testsuites><testsuite name="" tests="1" failures="%s"/></testsuites>\\n' \\
			"$SUBSET_FAILURES" > "$ROOT_DIR/.cache/counterfactual-junit.xml"
		[[ "$SUBSET_FAILURES" == "0" ]] && return 0
		return 1
	fi
	return 0
}
cmd_test() { printf 'FULL-SUITE\\n'; return "$FULL_STATUS"; }

declare -A covered_by=( ["inc/a.php:1"]="AlphaTest::test_one" )
declare -A subset_green=()
suite=test config=.config/phpunit.xml.dist prefix=""
narrow=0 wide=0 fallbacks=0 ungreen=0
proofs_run=0 proofs_cached=0
declare -a ungreen_subsets=()

_prove_covering_subset "inc/a.php:1" "$config" "$prefix" || true
sed -i '1s/(bool)/(int)/' "$ROOT_DIR/inc/a.php"
if _run_covering_tests "inc/a.php:1" "$config" "$prefix"; then
	printf 'status=0\\n'
else
	printf 'status=%s\\n' "$?"
fi
printf 'narrow=%s wide=%s fallbacks=%s ungreen=%s\\n' "$narrow" "$wide" "$fallbacks" "$ungreen"
printf 'seen:\\n'
cat "$ROOT_DIR/.cache/seen"
"""
        return self.run_script(
            script,
            SUBSET_FAILURES=subset_failures,
            FULL_STATUS=str(full_suite_status),
            PRE_IMAGE=self.PRE_IMAGE,
        )

    def test_a_subset_that_fails_on_its_own_is_not_reported_as_a_kill(self) -> None:
        # R1. The subset fails with the tree exactly as it stands, so its
        # failure says nothing about a substitution — and a non-zero exit is
        # read as a *kill*, which is a pass, so the gate would be satisfied by a
        # fact about the test order.
        out = self.run_proved_path("1")
        self.assertIn("status=0", out)
        self.assertIn("narrow=0 wide=1 fallbacks=0 ungreen=1", out)
        self.assertIn("do not pass on their own", out)

    def test_the_subset_is_proved_before_the_substitution_is_in_the_tree(self) -> None:
        # The order is the point: a proof taken after the substitution would be
        # a proof about the mutated tree, which is the tree it exists to
        # distrust.
        out = self.run_proved_path("0")
        seen = out.split("seen:", 1)[1].strip().splitlines()
        self.assertEqual(seen, [self.PRE_IMAGE, self.SUBSTITUTED], seen)
        # And a subset proved green is still the one that answers.
        self.assertIn("narrow=1 wide=0 fallbacks=0 ungreen=0", out)

    def test_one_proof_covers_every_line_that_shares_the_subset(self) -> None:
        # The cache is keyed on the filter string, which *is* the subset: eleven
        # more lines covered by the same tests pay nothing, which is what makes
        # the proof affordable on a twelve-line diff. R1 built the cache; S7 is
        # the *cost* of it in the report — one proof run, one request the cache
        # answered, one run saved — against the three runs the stub recorded.
        script = """
set -u
source "$LIB"
PROJECT_ROOT="$ROOT"
ROOT_DIR="$ROOT"
mkdir -p "$ROOT_DIR/.cache"
: > "$ROOT_DIR/.cache/seen"
run_sh() {
	if [[ "$1" == *--filter=* ]]; then
		printf 'run\\n' >> "$ROOT_DIR/.cache/seen"
		printf '<testsuites><testsuite name="" tests="1"/></testsuites>\\n' \\
			> "$ROOT_DIR/.cache/counterfactual-junit.xml"
		return 0
	fi
	return 0
}
cmd_test() { return 0; }
declare -A covered_by=(
	["inc/a.php:1"]="AlphaTest::test_one"
	["inc/a.php:2"]="AlphaTest::test_one"
)
declare -A subset_green=()
suite=test config=.config/phpunit.xml.dist prefix=""
narrow=0 wide=0 fallbacks=0 ungreen=0
proofs_run=0 proofs_cached=0
declare -a ungreen_subsets=()
_prove_covering_subset "inc/a.php:1" "$config" "$prefix" || true
_prove_covering_subset "inc/a.php:2" "$config" "$prefix" || true
_run_covering_tests "inc/a.php:1" "$config" "$prefix" || true
_run_covering_tests "inc/a.php:2" "$config" "$prefix" || true
printf 'runs=%s narrow=%s ungreen=%s\\n' "$(grep -c . "$ROOT_DIR/.cache/seen")" "$narrow" "$ungreen"
printf 'proofs_run=%s proofs_cached=%s\\n' "$proofs_run" "$proofs_cached"
"""
        out = self.run_script(script)
        # One proof and two substitutions. Without the cache it is four runs.
        self.assertIn("runs=3 narrow=2 ungreen=0", out)
        # S7: one real proof, one request the cache answered — so one run saved,
        # and the two agree with the three the stub recorded.
        self.assertIn("proofs_run=1 proofs_cached=1", out)

    def test_a_red_subset_is_named_and_not_only_counted(self) -> None:
        # The cap names the lines it did not reach; the fallback names the
        # subsets it fell back for, for the same reason — "one subset is red"
        # does not say which test group to go and look at.
        script = """
set -u
source "$LIB"
PROJECT_ROOT="$ROOT"
ROOT_DIR="$ROOT"
mkdir -p "$ROOT_DIR/.cache"
run_sh() {
	if [[ "$1" == *--filter=* ]]; then
		printf '<testsuites><testsuite name="" tests="1" failures="1"/></testsuites>\\n' \\
			> "$ROOT_DIR/.cache/counterfactual-junit.xml"
		return 1
	fi
	return 0
}
cmd_test() { return 0; }
declare -A covered_by=( ["inc/a.php:1"]="AlphaTest::test_one" )
declare -A subset_green=()
suite=test config=.config/phpunit.xml.dist prefix=""
narrow=0 wide=0 fallbacks=0 ungreen=0
proofs_run=0 proofs_cached=0
declare -a ungreen_subsets=()
_prove_covering_subset "inc/a.php:1" "$config" "$prefix" || true
printf 'ungreen=%s\\n' "$ungreen"
printf 'named=%s\\n' "${ungreen_subsets[*]}"
"""
        out = self.run_script(script)
        self.assertIn("ungreen=1", out)
        self.assertIn("named=AlphaTest::test_one", out)

    def test_the_proof_s_cost_is_in_the_command_s_report(self) -> None:
        body = counterfactual_command(RUNTIME.read_text(encoding="utf-8"))
        self.assertIn("covering subset(s) proved green on their own", body)
        self.assertIn('"$proofs_run" "$proofs_cached"', body)
        # And the falling-back subsets are listed, not only counted.
        self.assertIn("fell back for: ${subset}", body)


if __name__ == "__main__":
    unittest.main()


class CounterfactualCoveringSuiteMechanismTest(unittest.TestCase):
    """The loop asks for the covering tests, not the suite."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = RUNTIME.read_text(encoding="utf-8")
        cls.body = counterfactual_command(cls.text)

    def test_the_substitution_is_asked_of_the_covering_tests(self) -> None:
        loop = self.body[self.body.index("while IFS=$'\\t' read -r target pattern replacement"):]
        loop = loop[: loop.index('done <<< "$covered_candidates"')]
        self.assertIn('_run_covering_tests "$target" "$config" "$prefix"', loop)
        # The whole-suite call is still there, and now only inside the helper.
        self.assertNotIn('"cmd_${suite}"', loop)
        self.assertIn('"cmd_${suite}"', self.body)

    def test_the_covered_by_map_is_built_from_the_report(self) -> None:
        self.assertIn('_covering_tests "$coverage_dir"', self.body)
        self.assertIn('covered_by["$pair"]="$tests"', self.body)

    def test_the_optimisation_is_reported(self) -> None:
        # A saving nobody can see is a saving that quietly stops happening.
        self.assertIn("ran the covering tests alone", self.body)
        self.assertIn("fell back to the whole suite", self.body)


if __name__ == "__main__":
    unittest.main()


class PrePushBudgetTest(unittest.TestCase):
    """The hook reports what it cost, against a target it can justify.

    The header read `budget < 90 s` for as long as the hook existed and nothing
    measured it: `pre-commit` prints its overrun and its failure, `pre-push`
    printed nothing at all. A target nobody measures is decoration, and this one
    was wrong besides — the fleet's slowest project spends several minutes on a
    diff that touches one line, because Infection runs its suite once per mutant
    and the counterfactual runs the covering tests once per substitution.
    """

    HOOK = SOURCES_DIR / "common/hooks/pre-push"

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = cls.HOOK.read_text(encoding="utf-8")
        cls.header = cls.text[: cls.text.index("\nBUDGET=")]
        cls.budget = int(re.search(r"^BUDGET=(\d+)$", cls.text, re.MULTILINE).group(1))

    def test_the_header_states_a_number_the_hook_then_uses(self) -> None:
        self.assertIn('"$SECONDS" "$BUDGET"', self.text)
        self.assertIn("BUDGET=%d" % self.budget, self.text)

    def test_every_way_out_reports_the_elapsed_time(self) -> None:
        # Failing, over target, and passing inside it. `pre-commit` stays quiet
        # on the last one; this hook does not, because a budget nobody ever
        # sees is how "< 90 s" survived here while the fleet spent four times
        # it, and the print is deliberately the whole measurement.
        self.assertIn("pre-push failed after %ss (target %ss)", self.text)
        self.assertIn("pre-push passed in %ss, over the %ss target", self.text)
        self.assertIn("pre-push passed in %ss (target %ss)", self.text)

    def test_the_header_carries_the_measurement_the_target_came_from(self) -> None:
        self.assertIn("Measured by running this hook", self.header)
        self.assertIn("updatronix-pro", self.header)

    def test_the_latest_measured_slowest_project_fits_inside_the_target(self) -> None:
        # The header states what the hook cost in the two slowest projects, and
        # keeps its earlier measurements as history — that history is half of
        # what the header is for. The target is derived from the *latest* pair,
        # so that is the one this checks: if the slowest of it is at or above the
        # budget, the header contradicts itself and the number is an aspiration
        # again.
        measured = re.findall(
            # The two lines are comment lines, so the separator is `#` and
            # whitespace, not only whitespace.
            r"updatronix\s+(\d+) s[\s#]+updatronix-pro\s+(\d+) s",
            self.header,
        )
        self.assertTrue(measured, "the header no longer states the timings")
        slowest = max(int(value) for value in measured[-1])
        self.assertLess(slowest, self.budget)
        self.assertGreater(
            slowest, self.budget / 2, "the target is no longer close to the measurement"
        )


if __name__ == "__main__":
    unittest.main()


class MutationBaseTest(unittest.TestCase):
    """Which diff the two scoped gates judge, and the fact that both agree.

    `origin/HEAD` is `origin/main` in every project of this fleet, so the base
    the gates resolved before this made a one-line edit read as the whole
    `major/harness` migration: `counterfactual` reported 94 substitutable
    changed lines for it and the two plugins' pre-push cost 130 s and 421 s.

    The base is the branch's upstream now, with `HARNESS_MUTATION_BASE` as the
    override and `HEAD` for a branch that has no upstream. This drives the
    resolution, including the two ways it can find nothing to compare against.
    """

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def base(self, upstream: str = "origin/major/harness", resolves: str = "0", **env: str) -> tuple[str, str]:
        """What `_mutation_base` answers, and what it said about it.

        `run_sh` is stubbed on the two questions the resolution asks git: what
        the branch's upstream is, and whether the ref it was answered with
        resolves. The upstream is the first, because both commands are
        `git rev-parse …`.
        """
        script = """
source "$LIB"
run_sh() {
	if [[ "$1" == *"@{upstream}"* ]]; then
		printf '%s\\n' "$UPSTREAM"
		[[ -n "$UPSTREAM" ]] && return 0
		return 1
	fi
	if [[ "$1" == *"rev-parse --verify"* ]]; then return "$RESOLVES"; fi
	return 0
}
printf 'base=[%s]\\n' "$(_mutation_base)"
"""
        result = subprocess.run(
            ["bash", "-c", script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), UPSTREAM=upstream, RESOLVES=resolves, **env),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout.strip(), result.stderr

    def test_the_base_is_the_branch_s_upstream(self) -> None:
        out, err = self.base()
        self.assertIn("base=[origin/major/harness]", out)
        self.assertNotIn("no upstream", err)

    def test_the_override_still_wins(self) -> None:
        out, err = self.base(HARNESS_MUTATION_BASE="HEAD")
        self.assertIn("base=[HEAD]", out)
        self.assertNotIn("no upstream", err)

    def test_a_branch_without_an_upstream_judges_the_working_tree(self) -> None:
        # Nothing to diff against, so the honest answer is the tree itself — and
        # it is said out loud, because a gate that changes what it judges when a
        # branch is created is worth knowing about.
        out, err = self.base(upstream="")
        self.assertIn("base=[HEAD]", out)
        self.assertIn("no upstream", err)

    def test_a_base_that_does_not_resolve_falls_back_to_head_and_says_so(self) -> None:
        out, err = self.base(upstream="origin/gone", resolves="1")
        self.assertIn("base=[HEAD]", out)
        self.assertIn("does not resolve", err)

    def test_both_scoped_gates_resolve_it_through_the_same_helper(self) -> None:
        # One helper or the two disagree: `mutation` judging one diff and
        # `counterfactual` another is a pair of gates answering different
        # questions under one name.
        for command in ("cmd_mutation", "cmd_counterfactual"):
            body = self.text[self.text.index(f"{command}() {{"):]
            body = body[: body.index("\n}\n")]
            with self.subTest(command=command):
                self.assertIn('base="$(_mutation_base)"', body)
        helper = self.text[self.text.index("_mutation_base() {"):]
        self.assertIn("HARNESS_MUTATION_BASE", helper)
        self.assertIn("@{upstream}", helper)
        # And neither command still carries the default this replaced.
        self.assertNotIn("HARNESS_MUTATION_BASE:-origin/HEAD", self.text)


class CounterfactualSpaceshipTest(unittest.TestCase):
    """A `<=` that is half of a `<=>` — C1, by probe.

    `<=` is in the substitution list because `$a <= $b` is a comparison worth
    substituting. `<=>` is a different operator, and substituting its first `<=`
    produces `<>`: it parses, and it compares differently. Measured on
    `updatronix/inc/classes/class-updatronix-security.php:190`, whose line
    carries only a spaceship — the gate substituted it, `php -l` accepted the
    mutant, and the line came out of the run as a survivor, a finding that is
    not one. `updatronix-pro` has no spaceship operator, which is why it was
    invisible there.

    The functions are sourced from the template with the dispatcher removed, as
    the marker and substitution-site tests above do.
    """

    SPACESHIP = (
        "usort( $path_prefixes, static fn ( string $a, string $b ): int => "
        "strlen( $b ) <=> strlen( $a ) );"
    )
    COMPARISON_THEN_SPACESHIP = "if ( $a <= $b ) { return $c <=> $d; }"
    SPACESHIP_THEN_COMPARISON = "return $a <=> $b <= $c;"

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.lib = Path(cls.tmp.name) / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def bash(self, script: str, **env: str) -> str:
        result = subprocess.run(
            ["bash", "-c", 'source "$LIB"; ' + script],
            capture_output=True,
            text=True,
            env=dict(os.environ, LIB=str(self.lib), ROOT=str(self.tmp.name), **env),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def substituted(self, line: str, pattern: str = "<=", replacement: str = "<") -> str:
        """The line a substitution would produce, or `NO-MATCH` when there is none."""
        return self.bash(
            'off="$(_counterfactual_find "$LINE" "$PAT" || true)"; '
            'if [[ -z "$off" ]]; then printf %s "NO-MATCH"; '
            'else printf %s "${LINE:0:off}${REP}${LINE:off+${#PAT}}"; fi',
            LINE=line,
            PAT=pattern,
            REP=replacement,
        )

    def refused_token(self, line: str) -> str:
        return self.bash(
            'printf %s "$(_counterfactual_spaceship_only "$LINE")"', LINE=line
        )

    def test_a_line_carrying_only_a_spaceship_is_not_asked_about(self) -> None:
        self.assertEqual(self.substituted(self.SPACESHIP), "NO-MATCH")

    def test_a_line_carrying_only_a_spaceship_is_counted(self) -> None:
        # A line the gate did not ask about has to be a number in the report,
        # not an absence that reads like a line which was asked about.
        self.assertEqual(self.refused_token(self.SPACESHIP), "<=")

    def test_a_real_comparison_beside_a_spaceship_is_substituted_at_the_real_one(self) -> None:
        # Both orders, because "the first `<=` on the line" is what the defect
        # was: the substitution happens at the offset `_counterfactual_find`
        # chooses, so the spaceship has to be passed over rather than picked.
        self.assertEqual(
            self.substituted(self.COMPARISON_THEN_SPACESHIP),
            "if ( $a < $b ) { return $c <=> $d; }",
        )
        self.assertEqual(
            self.substituted(self.SPACESHIP_THEN_COMPARISON),
            "return $a <=> $b < $c;",
        )

    def test_a_line_with_a_real_comparison_is_not_counted_as_refused(self) -> None:
        for line in (self.COMPARISON_THEN_SPACESHIP, self.SPACESHIP_THEN_COMPARISON):
            with self.subTest(line=line):
                self.assertEqual(self.refused_token(line), "")

    def test_a_real_comparison_is_still_substituted(self) -> None:
        # The `<=` -> `<` pair stays: it is the right substitution for a real
        # comparison, and `updatronix` carries both, on different lines.
        self.assertEqual(self.substituted("if ( $a <= $b ) {"), "if ( $a < $b ) {")

    def test_the_run_counts_it_and_says_what_the_count_is(self) -> None:
        # A count nobody prints is the same as no count, and the sentence is
        # what tells a reader the gate refused rather than missed.
        command = self.text[self.text.index("cmd_counterfactual() {"):]
        command = command[: command.index("\n}\n")]
        self.assertIn("spaceship_only=0", command)
        self.assertIn('if [[ "$spaceship_only" -gt 0 ]]', command)
        self.assertIn("the spaceship operator, not a comparison", command)


class CounterfactualOtherGateTest(unittest.TestCase):
    """The two classifications, and the run that only ran one — C2, by fixture.

    The `// counterfactual: equivalent` marker is this gate's claim and
    `@infection-ignore-all` is Infection's. Measured when S3 was first pushed:
    `mutation` had 11 escaped mutants, every one a twin on a line the
    counterfactual had just classified. The run names the other gate now, and
    the three answers are a fixture apiece: a line with the annotation, a line
    without it in a project that has an Infection config, and a project that has
    none.
    """

    LINE = "if ( (bool) $x ) {"

    @classmethod
    def setUpClass(cls) -> None:
        text = RUNTIME.read_text(encoding="utf-8")
        cls.text = text
        body, _, _ = text.rpartition('main "$@"')
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name)
        cls.lib = cls.root / "runtime.bash"
        cls.lib.write_text(body, encoding="utf-8")

    def note(self, line: str, previous: str = "") -> str:
        result = subprocess.run(
            # `PROJECT_ROOT` is set *after* the source: the runtime derives it
            # from its own location, which here is the temporary library.
            ["bash", "-c",
             'source "$LIB"; PROJECT_ROOT="$ROOT"; '
             'printf %s "$(_counterfactual_other_gate_note "$LINE" "$PREVIOUS")"'],
            capture_output=True,
            text=True,
            env=dict(
                os.environ,
                LIB=str(self.lib),
                ROOT=str(self.root),
                LINE=line,
                PREVIOUS=previous,
            ),
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def with_infection(self, present: bool) -> None:
        config = self.root / "infection.json5"
        if present:
            config.write_text("{}\n", encoding="utf-8")
        elif config.exists():
            config.unlink()

    def test_a_classified_line_without_the_annotation_names_the_other_gate(self) -> None:
        self.with_infection(True)
        note = self.note(self.LINE + " // counterfactual: equivalent — the operand is an int")
        self.assertIn("@infection-ignore-all", note)
        self.assertIn("bin/harness mutation", note)
        # The note used to close with `(DESIGN.md section 5)`. The citation went
        # in the round that widened the leak guard — a project carries no
        # `docs/adr/` and no `DESIGN.md`, and naming a gate is what this test is
        # for, so the two assertions above are the whole subject.

    def test_a_line_carrying_the_annotation_gets_no_note(self) -> None:
        self.with_infection(True)
        annotated = self.LINE + " // @infection-ignore-all. counterfactual: equivalent — the operand is an int"
        self.assertEqual(self.note(annotated), "")

    def test_the_annotation_on_the_line_above_is_read_too(self) -> None:
        # Measured on updatronix's class-updatronix-export-body-builder.php: the
        # statement on 627 is annotated by `// @infection-ignore-all.` on 626,
        # which is where a sweep writes it and where Infection reads it. A note
        # asked only about 627 told the reader an annotated statement was not
        # annotated, and Infection generated no mutant for it.
        self.with_infection(True)
        marked = self.LINE + " // counterfactual: equivalent — the operand is an int"
        self.assertNotEqual(self.note(marked), "", "the note must fire without an annotation")
        self.assertEqual(self.note(marked, "	// @infection-ignore-all."), "")

    def test_a_previous_line_without_the_annotation_does_not_silence_it(self) -> None:
        self.with_infection(True)
        marked = self.LINE + " // counterfactual: equivalent — the operand is an int"
        self.assertNotEqual(self.note(marked, "$seen[ $label ] = true;"), "")

    def test_a_project_with_no_infection_config_gets_no_note(self) -> None:
        # The other gate is not there to run, so naming it would be noise.
        self.with_infection(False)
        self.assertEqual(self.note(self.LINE), "")

    def test_the_command_prints_the_note_only_where_it_prints_a_classification(self) -> None:
        command = self.text[self.text.index("cmd_counterfactual() {"):]
        command = command[: command.index("\n}\n")]
        # The *call*, not the name: the comment beside it names the helper too,
        # and a claim about where a call sits is the claim worth making. On the
        # classification branch and not on the survivor one -- the note is about
        # a claim, and a plain survivor has not made one.
        call = '_counterfactual_other_gate_note "$pre_image" "$previous_line"'
        self.assertIn(call, command)
        self.assertLess(command.index('"CLASSIFIED equivalent"'), command.index(call))

    def test_one_answer_for_whether_the_project_has_an_infection_config(self) -> None:
        # `cmd_mutation` needs the file to run and the report needs to know
        # whether it is there: two spellings of the list would be two
        # declarations to keep in agreement.
        self.assertEqual(self.text.count("infection.json5.dist"), 1)
        mutation = self.text[self.text.index("cmd_mutation() {"):]
        mutation = mutation[: mutation.index("\n}\n")]
        self.assertIn('config="$(_infection_config)"', mutation)
