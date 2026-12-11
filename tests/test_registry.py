"""The replica scan, and the cache in front of its `origin` lookups.

The scan walks every site under `~/_DDEV` for `.git` directories and asks each
one for its `origin`, which is one `git` process per candidate. The cache is
keyed on the set of checkouts found **and each one's HEAD**, and these drive
both halves of that:

- a replica that *appears* (a clone below a root) changes no cached HEAD of its
  own, so a set-only key would miss it;
- a replica that *moves* keeps its path and its set membership, so "root + HEAD"
  alone would keep reporting the commit it used to be at.

The repositories here are real, because the thing being checked is what `git`
answers.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness import registry
from harness.project import Project
from harness.rollout import Rollout

PLUGIN_MAIN = """<?php
/**
 * Plugin Name:       Fleet
 * Version:           1.0.0
 * Requires PHP:      8.1
 * Text Domain:       fleet
 */
"""

REMOTE = "git@example.invalid:fleet.git"


class ReplicaScanTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.site = self.root / "site"
        self.site.mkdir()
        self.project = self.repo(
            self.site / "wp-content/plugins/fleet", remote=REMOTE, with_main=True
        )
        self.search = self.root / "sites" / "another-site"
        self.search.mkdir(parents=True)
        # The scan's cache is this machine's state beside the package; point it
        # at the fixture so a test never touches the real one.
        self.cache = self.root / "replica-origins.json"
        patcher = mock.patch.object(registry, "REPLICA_CACHE", self.cache)
        patcher.start()
        self.addCleanup(patcher.stop)

    def repo(self, path: Path, remote: str, with_main: bool = False) -> Path:
        path.mkdir(parents=True)
        if with_main:
            (path / "fleet.php").write_text(PLUGIN_MAIN, encoding="utf-8")
        self.git(path, "init", "-q")
        self.git(path, "remote", "add", "origin", remote)
        self.git(path, "-c", "user.email=t@example.invalid", "-c", "user.name=t",
                 "commit", "-q", "--allow-empty", "-m", "one")
        return path

    def git(self, path: Path, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", str(path), *args],
            capture_output=True,
            text=True,
            check=True,
        )
        return result.stdout.strip()

    def scan(self) -> dict[Path, list[registry.Replica]]:
        return registry.find_replicas(
            [Project.load(self.project)], [self.search]
        )

    def test_a_replica_that_appears_is_reported(self) -> None:
        # Nothing cached yet: a first scan, then the clone appears below a root.
        self.assertEqual(self.scan(), {})
        fresh = self.repo(
            self.search / "wp-content/plugins/fleet", remote=REMOTE
        )
        found = self.scan()
        self.assertIn(self.project, found)
        self.assertEqual([replica.path for replica in found[self.project]], [fresh])
        self.assertEqual(found[self.project][0].commit, self.git(fresh, "rev-parse", "--short", "HEAD"))

    def test_a_checkout_under_a_cache_directory_is_not_a_replica(self) -> None:
        # `.cache/wp-tests/tmp` holds the WordPress test stack's own clones; they
        # share the remote URL and are not checkouts anyone maintains.
        self.repo(self.search / ".cache/wp-tests/tmp/fleet", remote=REMOTE)
        found = self.scan()
        self.assertNotIn(self.project, found)

    def test_a_replica_that_moves_reports_its_new_commit(self) -> None:
        # The stale-commit defect: the path and the set membership are unchanged,
        # so only a key holding the HEAD can notice.
        replica = self.repo(self.search / "wp-content/plugins/fleet", remote=REMOTE)
        before = self.scan()[self.project][0].commit
        self.git(replica, "-c", "user.email=t@example.invalid", "-c", "user.name=t",
                 "commit", "-q", "--allow-empty", "-m", "two")
        after = self.git(replica, "rev-parse", "--short", "HEAD")
        self.assertNotEqual(before, after, "the fixture did not move")
        self.assertEqual(self.scan()[self.project][0].commit, after)

    def test_a_hit_does_not_ask_again_for_the_origin(self) -> None:
        # What the cache is for: the walk and each HEAD still happen, and the
        # `remote get-url` for a checkout already known does not.
        self.repo(self.search / "wp-content/plugins/fleet", remote=REMOTE)
        self.scan()
        with mock.patch.object(registry, "_git", wraps=registry._git) as counted:
            self.scan()
        calls = [call.args[1:] for call in counted.call_args_list]
        self.assertNotIn(("remote", "get-url", "origin"), calls)
        self.assertIn(("rev-parse", "--short", "HEAD"), calls)

    def test_a_key_that_no_longer_matches_asks_again(self) -> None:
        replica = self.repo(self.search / "wp-content/plugins/fleet", remote=REMOTE)
        self.scan()
        cached = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertIn(str(replica), cached["key"])
        # A checkout that has gone: the key moves and the file stops remembering
        # it, so the cache cannot grow without bound.
        cached["origins"][str(self.root / "gone")] = REMOTE
        self.cache.write_text(json.dumps(cached), encoding="utf-8")
        self.scan()
        again = json.loads(self.cache.read_text(encoding="utf-8"))
        self.assertEqual(sorted(again["origins"]), [str(replica)])

    def test_site_copy_names_the_site_root_when_the_root_is_elsewhere(self) -> None:
        checkout = self.repo(
            self.root / "checkouts/fleet", remote=REMOTE, with_main=True
        )
        project = Project.load(checkout)
        copy = registry.site_copy(project, self.site)
        self.assertIsNotNone(copy)
        self.assertEqual(copy.path, self.project)
        self.assertEqual(
            copy.commit, self.git(self.project, "rev-parse", "--short", "HEAD")
        )

    def test_site_copy_is_none_when_the_site_root_is_authoritative(self) -> None:
        project = Project.load(self.project)
        self.assertIsNone(registry.site_copy(project, self.site))


class RetirementFilterTest(unittest.TestCase):
    """ADR 0039 — a retired slug leaves the registry without a report.

    The checkout is still a directory with a `.git` and a readable header, so
    only the rollout's word takes it out. It must leave as a non-fact rather
    than as a "skipped" line: `skipped` is for directories that could not be
    understood, and a retired project is understood perfectly — it is simply
    no longer managed.
    """

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.site = Path(tmp.name)
        for slug in ("gone", "live"):
            root = self.site / "wp-content/plugins" / slug
            root.mkdir(parents=True)
            (root / ".git").mkdir()
            (root / f"{slug}.php").write_text(
                PLUGIN_MAIN.replace("Fleet", slug.title()), encoding="utf-8"
            )
        rollout = Rollout(current=3, stages={3: ()}, retired=("gone",))
        patch = mock.patch("harness.registry.load_rollout", return_value=rollout)
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_retired_slug_is_not_discovered(self) -> None:
        projects, _ = registry.load_projects(self.site)
        self.assertEqual([project.slug for project in projects], ["live"])

    def test_a_retired_slug_is_not_reported_as_skipped(self) -> None:
        # `doctor` gives retirement its own section; `skipped` is the list a
        # reader treats as "broken or third-party", and a retired client
        # repository is neither.
        _, skipped = registry.load_projects(self.site)
        self.assertEqual(skipped, [])

    def test_the_filter_reads_the_rollout_not_the_caller(self) -> None:
        # The registry reads the rollout itself so that no caller can forget
        # to thread the filter through — the seam this exercises is the
        # module's own import, and `authoritative_roots` with no override
        # takes the same path `load_projects` does.
        roots = {root.name for root in registry.authoritative_roots(self.site)}
        self.assertEqual(roots, {"live"})


if __name__ == "__main__":
    unittest.main()
