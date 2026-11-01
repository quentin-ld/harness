"""Tests for the rollout order.

The rollout exists because a rule that is only written down gets broken. It was
broken on the first full run of the generator, which synced all thirteen
projects at once. These tests keep the enforcement working.
"""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from harness.registry import replica_standing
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

    def test_reads_a_checkout_table(self) -> None:
        rollout = load(
            self.write(
                'current = 2\n[stages]\n2 = ["a"]\n[checkouts]\na = "/tmp/a"\n'
            )
        )
        self.assertEqual(rollout.checkouts, {"a": Path("/tmp/a")})

    def test_checkouts_expand_home(self) -> None:
        rollout = load(
            self.write(
                'current = 2\n[stages]\n2 = ["a"]\n'
                '[checkouts]\na = "~/site/a"\n'
            )
        )
        self.assertEqual(rollout.checkouts["a"], Path.home() / "site/a")

    def test_a_relative_checkout_raises(self) -> None:
        with self.assertRaises(RolloutError):
            load(
                self.write(
                    'current = 2\n[stages]\n2 = ["a"]\n'
                    '[checkouts]\na = "relative/a"\n'
                )
            )

    def test_a_checkout_for_an_unknown_slug_raises(self) -> None:
        with self.assertRaises(RolloutError):
            load(
                self.write(
                    'current = 2\n[stages]\n2 = ["a"]\n'
                    '[checkouts]\nb = "/tmp/b"\n'
                )
            )

    def test_the_real_file_parses(self) -> None:
        rollout = load()
        self.assertGreaterEqual(rollout.current, 1)
        self.assertTrue(rollout.adopted, "no project is allowed to sync")

    def test_adoption_matches_the_declared_stages(self) -> None:
        # The invariant, rather than a hardcoded list: bumping `current` moves a
        # project from pending to adopted and nothing else needs editing.
        rollout = load()
        for stage, slugs in rollout.stages.items():
            for slug in slugs:
                with self.subTest(slug=slug, stage=stage):
                    self.assertEqual(rollout.covers(slug), stage <= rollout.current)

    def test_stage_two_still_names_the_first_projects(self) -> None:
        # The rollout exists because the first projects have to lead, so this
        # part is worth pinning even though the stage number may move.
        self.assertEqual(
            load().stages.get(2), ("updatronix", "updatronix-pro")
        )

    def test_the_stages_are_contiguous(self) -> None:
        # A gap means a stage nobody can reach, which reads as a typo rather
        # than an intention.
        stages = sorted(load().stages)
        self.assertEqual(stages, list(range(2, stages[-1] + 1)))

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


class ReplicaStandingTest(unittest.TestCase):
    """The sentence the replication report prints, against the real rollout.

    A3's Done-when has two halves: every `replicated` line names whether the
    generator owns the copy, and `rollout.toml` and the report agree on which
    projects have one. This is the second half — the sentence derives from
    `stage_of`, the same function `covers` reads, so a project the report calls
    staged is a project the rollout knows, and one it calls outside the rollout
    is one `stage_of` answers `None` for.
    """

    def test_every_project_in_the_rollout_is_named_with_its_stage(self) -> None:
        rollout = load()
        for stage, slugs in rollout.stages.items():
            for slug in slugs:
                with self.subTest(slug=slug):
                    self.assertIn(
                        f"stage {stage} of the rollout",
                        replica_standing(
                            slug, rollout.stage_of(slug), f"/checkouts/{slug}"
                        ),
                    )

    def test_a_repository_the_rollout_does_not_list_is_said_to_be_outside_it(self) -> None:
        # A replica of a repository the fleet was never told about is the case
        # with no stage to print, and it has to say so rather than print the
        # stage of something else.
        rollout = load()
        for slug in ("harness", "no-such-project"):
            with self.subTest(slug=slug):
                self.assertIsNone(rollout.stage_of(slug))
                self.assertIn(
                    "is not in the rollout",
                    replica_standing(
                        slug, rollout.stage_of(slug), f"/checkouts/{slug}"
                    ),
                )

    def test_the_report_never_claims_the_generator_owns_a_replica(self) -> None:
        # The rule in DESIGN.md section 0: one checkout is the generator's, and
        # a replica is by construction not it. Both answers have to say that, or
        # the line states a relationship it cannot promise.
        for stage in (2, None):
            with self.subTest(stage=stage):
                self.assertIn(
                    "owns no copy here",
                    replica_standing("updatronix", stage, "/checkouts/updatronix"),
                )


if __name__ == "__main__":
    unittest.main()
