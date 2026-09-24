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

import re
import unittest
from pathlib import Path

SOURCES_DIR = Path(__file__).resolve().parent.parent / "sources"
RUNTIME = SOURCES_DIR / "common/runtime/bin__harness"

USAGE_RE = re.compile(r"^  bin/harness ([a-z0-9:|_-]+)", re.MULTILINE)
CASE_RE = re.compile(r"^\t([A-Za-z0-9:| _-]+)\)\s", re.MULTILINE)
DEFINITION_RE = re.compile(r"^([a-z_][a-z0-9_]*)\(\)\s*\{", re.MULTILINE)
CALL_RE = re.compile(r"\b(cmd_[a-z_]+)\b")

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
        ``run`` and ``run_sh`` — whose labels are `ddev`, `local` and `host`.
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

    def test_ddev_exec_suppresses_its_failure_banner(self) -> None:
        # Without -q, every legitimate gate failure is preceded by
        # "Failed to execute command …", which reads as a broken environment
        # rather than a failing check. Both call sites need it.
        self.assertEqual(
            self.text.count("ddev exec -q"),
            2,
            "both _ddev_exec and run_sh must pass -q to ddev exec",
        )
        self.assertNotIn("ddev exec -- bash", self.text)

    def test_ddev_exec_does_not_reinterpret_the_command(self) -> None:
        # Without --raw, DDEV re-parses the command through its own bash, which
        # has nounset on: `echo "${UNSET}"` failed with "unbound variable", a
        # `$-` reported DDEV's shell options, and `set +u` had no effect because
        # the expansion had already happened. Both call sites need it.
        self.assertEqual(
            self.text.count("ddev exec -q --raw"),
            2,
            "both _ddev_exec and run_sh must pass --raw to ddev exec",
        )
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

    def test_coverage_flags_are_passed_to_infection_children(self) -> None:
        # Infection spawns PHPUnit as a plain `php`, so -d flags on our own
        # invocation do not reach it.
        self.assertIn("--initial-tests-php-options=", self.text)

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

    def test_local_backend_is_discovered_not_assumed(self) -> None:
        # The fallback used to depend on LOCAL_SITE_SHELL being exported by
        # something. Nothing exported it, so the LocalWP path never activated
        # and every project silently fell through to the host.
        self.assertIn("_find_local_shell", self.text)
        self.assertIn("ssh-entry", self.text)
        self.assertIn('LOCAL_SITE_SHELL="$(_find_local_shell || true)"', self.text)

    def test_the_unit_guard_counts_the_configured_suites_directory(self) -> None:
        # Counting `*Test.php` across the whole project let a project satisfy
        # the guard with its integration tests while its unit config pointed at
        # a directory that does not exist. PHPUnit then died with "Test
        # directory not found", which reads as a broken setup rather than as
        # the empty suite it was. zenpress reproduced it exactly.
        self.assertIn("<directory", self.text)
        self.assertLess(
            self.text.index("<directory"),
            self.text.index("-not -path './vendor/*'"),
            "the declared directory must be tried before the project-wide fallback",
        )

    def test_the_empty_suite_message_names_what_the_config_points_at(self) -> None:
        # The old message claimed the project "contains no *Test.php file",
        # which was untrue for the case that triggered it.
        self.assertIn("points at:", self.text)

    def test_local_shell_is_filtered_not_sourced_raw(self) -> None:
        # The Site Shell file ends with `exec $SHELL`. Sourcing it raw replaced
        # the process with an interactive shell, so the LocalWP backend printed
        # its banner and then ran nothing at all.
        self.assertIn("_source_local_shell", self.text)
        self.assertIn("exec $SHELL", self.text)  # named in the comment explaining why
        self.assertNotIn('source "$LOCAL_SITE_SHELL"', self.text)

    def test_local_discovery_needs_no_interpreter_beyond_bash(self) -> None:
        # The hand-written `.config/local-wp-cli.sh` parsed sites.json with an
        # embedded Python helper. This runtime has to run with nothing installed.
        self.assertNotIn("python3", self.text)
        self.assertNotIn("json.load", self.text)

    def test_health_probes_do_not_rely_on_exit_status(self) -> None:
        # A `grep -q` that finds nothing is not a failure, but ddev says it is.
        self.assertIn("|| true", self.text)
        self.assertNotIn("grep -qix pcov'", self.text)


class PackagingTemplateTest(unittest.TestCase):
    """The packaging script must not grow a second exclusion list.

    It had one — a hardcoded array duplicating `.distignore` by hand — and the
    two had already diverged: `.githooks/`, `.harness/manifest.json` and
    `infection.json5` were shipping inside release archives.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.text = (
            SOURCES_DIR / "common/runtime/config__zip.js"
        ).read_text(encoding="utf-8")
        # The project's Prettier preset spaces inside parentheses, so a source
        # form written as `f( x )` breaks any assertion quoting `f(x)`. The
        # assertions that quote code compare against this instead.
        cls.flat = re.sub(r"\s+", "", cls.text)

    def test_reads_distignore(self) -> None:
        self.assertIn(".distignore", self.text)
        self.assertIn("loadPatterns", self.text)

    def test_carries_no_hardcoded_ignore_list(self) -> None:
        self.assertNotIn("const ignore = [", self.text)
        self.assertNotIn("'.agents/**'", self.text)

    def test_refuses_to_package_without_the_list(self) -> None:
        # Packaging a development checkout because a file went missing is worse
        # than failing.
        self.assertIn("Refusing to package", self.text)

    def test_refuses_a_pattern_it_cannot_honour(self) -> None:
        # Silent under-exclusion ships files; a loud failure does not.
        self.assertIn("Unsupported .distignore pattern", self.text)

    def test_anchors_a_separator_in_the_middle(self) -> None:
        # gitignore semantics: a separator anywhere anchors the pattern. Missing
        # this shipped 37 `assets/src/**` files (verified against the archive).
        self.assertIn("pattern.includes('/')", self.flat)


if __name__ == "__main__":
    unittest.main()
