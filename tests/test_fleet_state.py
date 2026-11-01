"""The fleet's own state, in the way of a commit — C5.

`doctor` is the only caller of `inspect.py`'s checks, `doctor` is typed by hand,
and the generator's gate ran a suite that cannot see a project at all. That is
what A1's twenty-one findings cost: three `tracked-but-ignored`, nine
`stale-lock` and nine `replicated`, sitting in a fleet whose last register called
itself finished.

This runs the checks whose subject is a *settled* fact over every project in the
registry, so a declaration that disagrees with reality is a failing commit rather
than a line nobody read. It is the register's second option and not the first
(`doctor` itself in `pre-commit`): it cannot be skipped, because a project's
`--no-verify` is about a project's hook and this runs in the generator's own
suite, which its own `pre-commit` runs.

Two checks are not gates and `harness/inspect.py` says why next to them: each
reports a moment rather than a state. Measured when this was written: the
eighteen gates report nothing on the thirteen projects, which is the state A1
and A2 left behind, and the two reports are silent too.
"""

from __future__ import annotations

import unittest
from pathlib import Path

from harness import inspect
from harness.project import ProjectError
from harness.registry import DEFAULT_SITE, load_projects, resolve_checkouts, site_copy
from harness.rollout import load as load_rollout


class FleetGateTest(unittest.TestCase):
    """The generator's gate, against the fleet it generates for."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.projects, _ = load_projects(DEFAULT_SITE)

    def require_a_fleet(self) -> None:
        if not self.projects:
            self.skipTest(
                f"no git repository under {DEFAULT_SITE}/wp-content — the gate "
                "is about a fleet that is not on this machine"
            )

    def test_no_project_has_a_finding_from_a_gate_check(self) -> None:
        self.require_a_fleet()
        findings: list[str] = []
        for project in self.projects:
            for check in inspect.GATE_CHECKS:
                for found in check(project):
                    findings.append(f"{project.slug}: {found}")
        self.assertEqual(
            findings,
            [],
            "the fleet's own gate disagrees with the fleet: each line below is a "
            "declaration in a project and its use in another file, with nothing "
            "comparing them. `./bin/harness sync` fixes the ones the generator "
            "owns; the rest are the project's, and the check's own comment says "
            "which",
        )

    def test_every_check_is_either_a_gate_or_a_named_report(self) -> None:
        # The two tuples and `CHECKS` are one partition, read rather than
        # inferred: a check added without being classified would otherwise be a
        # gate by accident or a report by accident, and both are silent.
        self.assertEqual(
            set(inspect.GATE_CHECKS) | set(inspect.REPORT_CHECKS),
            set(inspect.CHECKS),
        )
        self.assertTrue(set(inspect.GATE_CHECKS).isdisjoint(inspect.REPORT_CHECKS))
        self.assertTrue(inspect.GATE_CHECKS, "a gate that runs nothing")

    def test_the_gate_range_is_the_registry_and_not_a_list(self) -> None:
        # The same rule as the fleet count: what the gate covers has to come from
        # `load_projects`, or a project added tomorrow is gated by nothing.
        self.require_a_fleet()
        self.assertEqual(
            len(self.projects),
            len({project.slug for project in self.projects}),
            "two projects share a slug, so the gate would cover one of them",
        )
        for project in self.projects:
            with self.subTest(project=project.slug):
                self.assertTrue((project.root / ".harness/manifest.json").is_file(), project.slug)

    def test_a_declared_checkout_still_names_its_site_copy(self) -> None:
        # `doctor --project` reads the checkout the owner develops (ADR 0035).
        # The site-root copy is still a second checkout of the same repository,
        # and a report that stops naming it hides the copy that goes stale.
        self.require_a_fleet()
        rollout = load_rollout()
        try:
            declared = resolve_checkouts(self.projects, rollout.checkouts)
        except ProjectError as exc:
            self.skipTest(f"declared checkout unavailable: {exc}")
        checked = 0
        for project in declared:
            if project.slug not in rollout.checkouts:
                continue
            with self.subTest(project=project.slug):
                copy = site_copy(project, DEFAULT_SITE)
                self.assertIsNotNone(copy, project.slug)
                self.assertEqual(
                    copy.path,
                    DEFAULT_SITE
                    / "wp-content"
                    / ("plugins" if project.kind == "plugin" else "themes")
                    / project.slug,
                )
                checked += 1
        if not checked:
            self.skipTest("no declared checkout on this machine")


if __name__ == "__main__":
    unittest.main()
