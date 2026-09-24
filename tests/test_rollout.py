"""Tests for the rollout order.

The rollout exists because a rule that is only written down gets broken. It was
broken on the first full run of the generator, which synced all thirteen
projects at once. These tests keep the enforcement working.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.rollout import ROLLOUT_FILE, Rollout, RolloutError, load


class LoadTest(unittest.TestCase):
    def write(self, text: str) -> Path:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "rollout.toml"
        path.write_text(text, encoding="utf-8")
        return path

    def test_reads_stages_and_current(self) -> None:
        rollout = load(
            self.write('current = 2\n[stages]\n2 = ["a"]\n3 = ["b"]\n')
        )
        self.assertEqual(rollout.current, 2)
        self.assertEqual(rollout.stages[3], ("b",))

    def test_missing_file_raises(self) -> None:
        with self.assertRaises(RolloutError):
            load(Path("/nonexistent/rollout.toml"))

    def test_non_integer_current_raises(self) -> None:
        with self.assertRaises(RolloutError):
            load(self.write('current = "two"\n[stages]\n2 = ["a"]\n'))

    def test_non_list_stage_raises(self) -> None:
        with self.assertRaises(RolloutError):
            load(self.write('current = 2\n[stages]\n2 = "a"\n'))

    def test_broken_toml_raises(self) -> None:
        with self.assertRaises(RolloutError):
            load(self.write("current = = 2\n"))

    def test_the_real_file_parses(self) -> None:
        rollout = load()
        self.assertGreaterEqual(rollout.current, 1)
        self.assertTrue(rollout.adopted, "no project is allowed to sync")

    def test_the_real_file_puts_the_two_stage_two_projects_first(self) -> None:
        rollout = load()
        for slug in ("updatronix", "updatronix-pro"):
            self.assertIn(slug, rollout.adopted, slug)
        for slug in ("zenpress", "basecoat"):
            self.assertIn(slug, rollout.pending, slug)

    def test_no_slug_appears_twice(self) -> None:
        rollout = load()
        everything = [slug for slugs in rollout.stages.values() for slug in slugs]
        self.assertEqual(len(everything), len(set(everything)))

    def test_every_declared_stage_is_at_or_after_one(self) -> None:
        for stage in load().stages:
            self.assertGreaterEqual(stage, 1)


class SemanticsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.rollout = Rollout(
            current=2, stages={2: ("ready",), 3: ("later",), 4: ("much-later",)}
        )

    def test_adopted_collects_stages_up_to_current(self) -> None:
        self.assertEqual(self.rollout.adopted, ("ready",))

    def test_pending_collects_stages_after_current(self) -> None:
        self.assertEqual(self.rollout.pending, ("later", "much-later"))

    def test_a_scheduled_future_project_is_not_covered(self) -> None:
        self.assertFalse(self.rollout.covers("later"))

    def test_an_adopted_project_is_covered(self) -> None:
        self.assertTrue(self.rollout.covers("ready"))

    def test_an_unscheduled_project_is_covered(self) -> None:
        # New work must not need a rollout edit before it can use the harness.
        # Only a deliberate deferral stops a sync.
        self.assertTrue(self.rollout.covers("brand-new"))

    def test_stage_of_reports_the_stage_or_none(self) -> None:
        self.assertEqual(self.rollout.stage_of("ready"), 2)
        self.assertEqual(self.rollout.stage_of("much-later"), 4)
        self.assertIsNone(self.rollout.stage_of("brand-new"))


if __name__ == "__main__":
    unittest.main()
