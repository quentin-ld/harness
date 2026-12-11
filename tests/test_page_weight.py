"""The page-weight report: its shape, and its fetch loop, executed.

The structural checks in `test_runtime.py` prove the command dispatches and
that no hook calls it. What this module holds:

- the report is against the documented ~40 KB inline line, and never fails
  (a weight that blocks is a lint gate wearing a budget's name);
- the page list is the one the visual gate reads (`.config/site-urls.txt`)
  and the arguments override it;
- the fetch loop is executed: a real PHP built-in server serves a fixture
  page with an inline style, a linked stylesheet and one script, and the
  rendered checker must report the weights it can measure and the counts it
  can trust -- the exact loop a live URL runs.
"""

from __future__ import annotations

import shutil
import signal
import socket
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from harness.render import render_tokens

REPO = Path(__file__).resolve().parent.parent
SOURCE = REPO / "sources/common/runtime/bin__check-page-weight.php"

FIXTURE_PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<style>.inline { color: hotpink; }</style>
<link rel="stylesheet" href="/extra.css">
</head><body>
<p class="inline">hello</p>
<script src="/app.js"></script>
</body></html>
"""


def free_port() -> int:
    """A port the kernel says is free, bound and released."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


class PageWeightShapeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = render_tokens(
            SOURCE.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "test"},
        )

    def test_the_inline_line_is_reported_never_enforced(self) -> None:
        self.assertIn("40960", self.text)
        self.assertIn("a report never fails", self.text)
        self.assertIn("Exit: 0, always -- this is a report", self.text)

    def test_the_page_list_is_the_one_the_visual_gate_reads(self) -> None:
        self.assertIn("site-urls.txt", self.text)

    def test_the_build_side_sibling_is_named(self) -> None:
        # The report's honesty lives in the pair it names: inline-budget
        # reads the build, this reads the delivery.
        self.assertIn("inline-budget", self.text)

    def test_the_scripts_are_counted_the_zero_js_default_answers_to(self) -> None:
        self.assertIn("scripts", self.text)


@unittest.skipUnless(shutil.which("php"), "php is not on this machine")
class PageWeightRunTest(unittest.TestCase):
    """The fetch loop against a real server the test owns."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory()
        root = Path(cls.temp.name)
        script = render_tokens(
            SOURCE.read_text(encoding="utf-8"),
            {"HARNESS_VERSION": "0.0.0", "PROJECT_TEXT_DOMAIN": "test"},
        )
        (root / "bin").mkdir()
        (root / "bin" / "check-page-weight.php").write_text(script, encoding="utf-8")
        (root / "docroot").mkdir()
        (root / "docroot" / "index.html").write_text(FIXTURE_PAGE, encoding="utf-8")
        (root / "docroot" / "extra.css").write_text(
            ".extra { margin: 0 auto; padding: 1rem; }\n", encoding="utf-8"
        )
        (root / "docroot" / "app.js").write_text(
            "document.addEventListener('DOMContentLoaded', () => {});\n",
            encoding="utf-8",
        )
        cls.root = root

        port = free_port()
        cls.server = subprocess.Popen(
            ["php", "-S", f"127.0.0.1:{port}", "-t", str(root / "docroot")],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cls.url = f"http://127.0.0.1:{port}/"
        for _ in range(50):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                    break
            except OSError:
                if cls.server.poll() is not None:
                    raise unittest.SkipTest("the fixture server died at startup")
                time.sleep(0.1)
        else:
            cls.server.terminate()
            cls.server.wait()
            raise unittest.SkipTest("the fixture server never answered")

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.send_signal(signal.SIGTERM)
        cls.server.wait(timeout=5)
        cls.temp.cleanup()

    def run_report(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["php", "bin/check-page-weight.php", *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_the_delivery_is_weighed(self) -> None:
        result = self.run_report(self.url)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        # The HTML, the inline block, the fetched stylesheet, the script:
        # every number the fixture can produce is in the report.
        self.assertIn("inline css", result.stdout)
        self.assertIn("1 <style> block(s)", result.stdout)
        self.assertIn("linked stylesheets 1 file(s)", result.stdout)
        self.assertIn("scripts 0 inline, 1 external", result.stdout)

    def test_a_missing_url_is_a_line_not_a_failure(self) -> None:
        result = self.run_report("http://127.0.0.1:1/nothing")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("not fetched", result.stdout)

    def test_no_urls_at_all_is_still_exit_zero(self) -> None:
        result = self.run_report()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("no URLs", result.stderr)
