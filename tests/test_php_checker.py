"""Behavioural tests for the PHP anti-tautology scanner.

The scanner is the gate that decides whether a test can fail, so it is one of
the few things in this repository whose correctness is verified by running it
rather than by reading it.

PHP is not installed on this host by design (DESIGN section 3 — everything runs
in DDEV). Where PHP is absent these tests skip; inside the container they run.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from harness import render as R

CHECKER = (
    Path(__file__).resolve().parent.parent
    / "sources/common/runtime/bin__check-test-antipatterns.php"
)

FACTS = {
    "HARNESS_VERSION": "0.0.0",
    "PROJECT_TEXT_DOMAIN": "fixture",
    "PROJECT_SLUG": "fixture",
}

PHP = shutil.which("php")


def _run(source: str) -> subprocess.CompletedProcess[str]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        checker = root / "check.php"
        checker.write_text(
            R.render_tokens(CHECKER.read_text(encoding="utf-8"), FACTS),
            encoding="utf-8",
        )
        target = root / "FixtureTest.php"
        target.write_text(source, encoding="utf-8")
        return subprocess.run(
            [PHP, str(checker), str(target)],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )


@unittest.skipUnless(PHP, "php not on PATH (host has none by design; run in DDEV)")
class CheckerBehaviourTest(unittest.TestCase):
    def assert_flagged(self, source: str, needle: str) -> None:
        result = _run(source)
        self.assertEqual(result.returncode, 1, f"expected a finding, got:\n{result.stdout}")
        self.assertIn(needle, result.stderr)

    def assert_clean(self, source: str) -> None:
        result = _run(source)
        self.assertEqual(
            result.returncode, 0, f"expected clean, got:\n{result.stderr}"
        )

    def test_flags_assert_true_on_a_literal(self) -> None:
        self.assert_flagged(
            "<?php\nclass T extends C { function x() { $this->assertTrue( true ); } }\n",
            "asserting on a literal",
        )

    def test_flags_assert_false_on_a_literal(self) -> None:
        self.assert_flagged(
            "<?php\nclass T extends C { function x() { $this->assertFalse( false ); } }\n",
            "asserting on a literal",
        )

    def test_flags_skip_without_a_reason(self) -> None:
        self.assert_flagged(
            "<?php\nclass T extends C { function x() { $this->markTestSkipped(); } }\n",
            "skipped test is not a passing test",
        )

    def test_flags_expect_exception_without_a_message(self) -> None:
        self.assert_flagged(
            "<?php\nclass T extends C { function x() { $this->expectException( E::class ); } }\n",
            "no message",
        )

    def test_flags_assertion_inside_catch(self) -> None:
        self.assert_flagged(
            "<?php\nclass T extends C {\n"
            "  function x() { try { $a = 1; } catch ( \\Throwable $e ) { $this->assertSame( 1, $a ); } }\n"
            "}\n",
            "inside a catch block",
        )

    def test_flags_assertion_nested_inside_catch(self) -> None:
        self.assert_flagged(
            "<?php\nclass T extends C {\n"
            "  function x() { try { y(); } catch ( \\Throwable $e ) { if ( true ) { $this->assertSame( 1, 2 ); } } }\n"
            "}\n",
            "inside a catch block",
        )

    def test_accepts_an_assertion_in_a_try_block(self) -> None:
        # A try block is where a real assertion often belongs: the assertion
        # itself must be able to throw.
        self.assert_clean(
            "<?php\nclass T extends C {\n"
            "  function x() { try { $this->assertSame( 1, f() ); } catch ( \\Throwable $e ) { throw $e; } }\n"
            "}\n",
        )

    def test_accepts_a_meaningful_assertion(self) -> None:
        self.assert_clean(
            "<?php\nclass T extends C { function x() { $this->assertSame( 3, add( 1, 2 ) ); } }\n",
        )

    def test_accepts_a_skip_with_a_reason(self) -> None:
        self.assert_clean(
            "<?php\nclass T extends C { function x() { $this->markTestSkipped( 'needs multisite' ); } }\n",
        )

    def test_reports_the_line_number(self) -> None:
        result = _run(
            "<?php\nclass T extends C {\n  function x() {\n    $this->assertTrue( true );\n  }\n}\n"
        )
        self.assertIn(":4", result.stderr)

    def test_clean_run_says_so(self) -> None:
        result = _run("<?php\nclass T extends C { function x() { $this->assertSame( 1, 1 ); } }\n")
        self.assertIn("clean", result.stdout)

    def test_scans_a_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checker = root / "check.php"
            checker.write_text(
                R.render_tokens(CHECKER.read_text(encoding="utf-8"), FACTS),
                encoding="utf-8",
            )
            tests = root / "tests"
            tests.mkdir()
            (tests / "BadTest.php").write_text(
                "<?php\nclass B extends C { function x() { $this->assertTrue( true ); } }\n",
                encoding="utf-8",
            )
            result = subprocess.run(
                [PHP, str(checker), str(tests)],
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            self.assertEqual(result.returncode, 1)


if __name__ == "__main__":
    unittest.main()
